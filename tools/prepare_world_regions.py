#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Compile private terrain BSPs using the measured Vvardenfell polygon splits.

The original survey remains immutable. Scenery residency estimates select the
partition even though this first pass adds only terrain/water outside the towns.
"""
from coord_range import bound as coord_bound
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import time
from functools import lru_cache

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import numpy as np
from PIL import Image
from mwad.audit import load_esm
from mwad.archives import layered_bsa
from mwad.paths import ensure_external, child_ci
from mwad.masters import master_path
from npc_geometry import Assets
from prepare_quake import brush, box, miptex, wad
from player_hull import lumps, rebuild_world_hull
from deduplicate_bsp import deduplicate
from build_jobs import add_jobs, resolve_jobs
from build_parallel import ordered_map
from vis_options import add_vis_option, light_args, map_threads, vis_args

SCALE = .25
STEP = 128
SHORE_TOLERANCE = 8.0   # a refined tile's ground keeps every interior sample to within this (map units, 1/4 sample step)
OVERLAP = 896
_terrain = None
ROOT = Path(__file__).resolve().parents[1]
# Per-map cache across builds (--cache DIR, development builds; docs/BUILD_PROFILE.md).
UNIT_CACHE_FORMAT = 'AmiWind world terrain cache 1'
UNIT_CACHE_FILES = ('scene.bsp', 'compile.log', 'hull.log')
UNIT_CACHE_PACKAGES = ('numpy', 'Pillow')


def town_handoffs(report, root=None):
    """Use ground coverage, not the larger sea/enclosure or render bounds."""
    root = Path(root or Path(__file__).resolve().parents[1])
    towns = []
    for name, filename in [('Seyda Neen', 'seyda_area.json'), ('Balmora', 'balmora.json')]:
        area = next(a for a in report['areas'] if a['name'] == name)
        config = json.loads((root / 'config' / filename).read_text())
        if config['centre'] != area['centre'] or config['scale'] != area['scale'] or config['scale'] != SCALE:
            raise ValueError('Town ground transform differs from the survey: ' + name)
        bounds = config['bounds']
        if len(bounds) != 2 or any(len(p) != 2 for p in bounds):
            raise ValueError('Expected rectangular town ground coverage: ' + name)
        from town_config import handoff_core, frame_ground_bounds
        lo, hi = handoff_core(config)
        if 'owned_cells' in config:
            from town_grid import owned_bounds
            owned_bounds(config)
        for k in range(2):
            covered_lo = min(r['core'][0][k] for r in area['regions']) * SCALE - config['centre'][k] * SCALE
            covered_hi = max(r['core'][1][k] for r in area['regions']) * SCALE - config['centre'][k] * SCALE
            # the build's coordinate bound (coord_range: 4,000 narrow, 32,000 wide; engine aw_world.c)
            if not (-coord_bound() < covered_lo <= bounds[0][k] <= lo[k] < hi[k] <= bounds[1][k] <= covered_hi < coord_bound()):
                raise ValueError('Town handoff is outside converted ground/regions: ' + name)
        towns.append(dict(name=name, origin=[v * SCALE for v in config['centre']] + [0],
                          core=[lo, hi], ground_bounds=frame_ground_bounds(config),
                          owned_bounds=bounds, exit_margin=32))
    return towns


def region_directory(report, entries):
    packet = bytearray(b'AWR2' + struct.pack('<I', len(entries)))
    for town in town_handoffs(report):
        packet.extend(struct.pack('<7f', *town['origin'], *town['core'][0], *town['core'][1]))
    for entry in entries:
        packet.extend(struct.pack('<8s11f', entry['name'].encode(), *entry['origin'],
            *entry['core'][0], *entry['core'][1], *entry['coverage'][0], *entry['coverage'][1]))
    return bytes(packet)


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()



def refine_entries(entries, refinements):
    """Keep existing map indices; replace a parent slot and append its siblings.

    Cores tile the same global area. Coverage retains the full original apron;
    source scenery is selected again by full transformed bounds, never clipped
    out of the census. Original survey and completed output stay immutable.
    """
    import copy
    result=copy.deepcopy(entries)
    if [e['name'] for e in result] != [f'vf{i:04d}' for i in range(len(result))]:
        raise ValueError('Refinement requires sequential world map indices')
    for rule in refinements:
        matches=[i for i,e in enumerate(result) if e['cell']==rule['cell']]
        if not matches:continue  # Synthetic surveys can omit this source cell.
        parent_divisions=rule.get('parent_divisions',1)
        if parent_divisions==1 and (len(matches)!=1 or result[matches[0]]['divisions']!=1):
            raise ValueError('Refinement parent must be an unsplit cell: cell %s is split into %d regions by the survey'
                             %(rule['cell'],len(matches)))
        if parent_divisions not in (1,2,4):raise ValueError('Invalid refinement parent divisions')
        selected=[i for i in matches if result[i]['name']==rule['parent']]
        if len(selected)!=1:raise ValueError('Refinement parent differs from measured layout: '+rule['parent'])
        slot=selected[0];parent=result[slot]
        if parent['divisions']!=parent_divisions:
            raise ValueError('Refinement parent divisions differ from measured layout')
        if parent['name']!=rule['parent']:
            raise ValueError('Refinement parent differs from measured layout: cell %s is %s, expected %s'
                             %(rule['cell'],parent['name'],rule['parent']))
        n=rule['divisions']
        if n not in (2,4,8) or n<=parent_divisions:raise ValueError('Invalid refinement divisions')
        ratio=n//parent_divisions
        parent_size=2048//parent_divisions
        if parent['core']!=[[-parent_size//2]*2,[parent_size//2]*2]:
            raise ValueError('Refinement parent core differs from measured layout')
        size=2048//n;children=[]
        for y in range(ratio):
            for x in range(ratio):
                child=copy.deepcopy(parent)
                for field in ('converted','input_sha256','storage'):child.pop(field,None)
                child.update(name=parent['name'] if not children else f'vf{len(result)+len(children)-1:04d}',
                    divisions=n,subcell=[parent['subcell'][0]*ratio+x,parent['subcell'][1]*ratio+y],
                    origin=[parent['origin'][0]-parent_size/2+size*(x+.5),parent['origin'][1]-parent_size/2+size*(y+.5),parent['origin'][2]],
                    core=[[-size//2,-size//2],[size//2,size//2]],
                    coverage=[[-size//2-OVERLAP,-size//2-OVERLAP],[size//2+OVERLAP,size//2+OVERLAP]],
                    refinement={'parent':parent['name'],'reason':rule['reason'],
                                'source_content_policy':'original membership; unchanged mesh profiles and collision; no reserve reduction'})
                children.append(child)
        result[slot]=children[0];result.extend(children[1:])
    if len(result)>8192:raise ValueError('World directory exceeds bounded runtime capacity')
    return result

def layout_refinements():
    """The recorded world layout: survey ceiling plus refinements (BUILD-WORLD-LAYOUT-DRIFT-32)."""
    return json.loads((Path(__file__).resolve().parents[1]/'config/world-region-refinements.json').read_text(encoding='utf-8'))


def plan(survey):
    report = json.loads((survey / 'world-survey.json').read_text())
    if report['format'] != 'AmiWind world survey 1' or report['terrain']['height_seams']:
        raise ValueError('Expected a complete, seam-checked world survey')
    if report['settings']['overlap_runtime'] != OVERLAP:
        raise ValueError('Survey overlap differs from the compiled region profile')
    refinements=layout_refinements()
    ceiling=report['settings'].get('source_triangle_limit')
    if ceiling!=refinements['survey_source_triangle_limit']:
        raise ValueError('Survey ceiling %s differs from the recorded world layout ceiling %d '
                         '(config/world-region-refinements.json); run the survey with --triangle-limit %d'
                         %(ceiling,refinements['survey_source_triangle_limit'],refinements['survey_source_triangle_limit']))
    entries = []
    for cell in sorted(report['cells'], key=lambda c: tuple(c['cell'])):
        n = cell['screen']['candidate']
        if n not in (1, 2, 4, 8) or cell['unresolved_placements']:
            raise ValueError('Unresolved subdivision candidate: ' + str(cell['cell']))
        size = 2048 // n
        for y in range(n):
            for x in range(n):
                lo = [cell['cell'][0] * 2048 + x * size, cell['cell'][1] * 2048 + y * size]
                origin = [lo[0] + size // 2, lo[1] + size // 2, 0]
                core = [[-size // 2, -size // 2], [size // 2, size // 2]]
                coverage = [[v - OVERLAP for v in core[0]], [v + OVERLAP for v in core[1]]]
                entries.append(dict(name=f'vf{len(entries):04d}', cell=cell['cell'],
                    divisions=n, subcell=[x, y], source_label=cell['name'],
                    source_region=cell['region'], origin=origin, core=core, coverage=coverage,
                    geometry_screen=cell['screen']))
    if len(entries) > 8192:
        raise ValueError('World directory exceeds bounded runtime capacity')
    refinements=json.loads((Path(__file__).resolve().parents[1]/'config/world-region-refinements.json').read_text(encoding='utf-8'))
    return report, refine_entries(entries,refinements['regions'])


class Terrain:
    def __init__(self, survey):
        with np.load(survey / 'terrain-source.npz', allow_pickle=False) as data:
            self.cells = {tuple(c): i for i, c in enumerate(data['cells'])}
            self.heights = data['heights'].copy()
            self.materials = data['materials'].copy()
            if int(data['spacing']) != 128 or self.heights.shape != (len(self.cells), 65, 65):
                raise ValueError('Unexpected full-resolution terrain packet')
            if not np.isfinite(self.heights).all() or np.any(data['water'] != 0):
                raise ValueError('Nonfinite height or unsupported water levels')
        repairs = json.loads((Path(__file__).resolve().parents[1] / 'config/balmora.json').read_text())
        for repair in repairs.get('terrain_material_repairs', []):
            index = self.cells[tuple(repair['cell'])]
            x, y = repair['tile']
            if self.materials[index, y, x] != repair['source_material']:
                raise ValueError('Terrain repair no longer matches the surveyed source')
            self.materials[index, y, x] = repair['material']

    def sample(self, x, y):
        # Input is global runtime units. Grid vertices remain source-aligned,
        # including at negative cells and across unlike subdivision sizes.
        cx, cy = math.floor(x / 2048), math.floor(y / 2048)
        ix, iy = (x - cx * 2048) / 32, (y - cy * 2048) / 32
        key = (cx, cy)
        if key not in self.cells:
            for other, xx, yy in [((cx-1, cy), 64, iy), ((cx, cy-1), ix, 64), ((cx-1, cy-1), 64, 64)]:
                if other in self.cells and (xx != 64 or ix == 0) and (yy != 64 or iy == 0):
                    key, ix, iy = other, xx, yy
                    break
        if key not in self.cells:
            return -512., 0  # Explicit ocean-only cells have no authored LAND.
        index = self.cells[key]
        return float(self.heights[index, round(iy), round(ix)]) * SCALE, int(self.materials[index, min(15, int(iy)//4), min(15, int(ix)//4)])

    @lru_cache(maxsize=524288)
    def shoreline_detail(self, x, y):
        """Keep original samples where stride four changes land/water identity."""
        a, b, c, d = [self.sample(x+dx, y+dy)[0]
                      for dx, dy in ((0,0),(STEP,0),(STEP,STEP),(0,STEP))]
        for dy in range(0, STEP+1, 32):
            for dx in range(0, STEP+1, 32):
                u, v = dx/STEP, dy/STEP
                coarse = a+(b-a)*u+(c-b)*v if v<=u else a+(c-d)*u+(d-a)*v
                actual = self.sample(x+dx, y+dy)[0]
                if (actual >= 0) != (coarse >= 0):
                    return True
        return False


def terrain_triangles(terrain, x, y, required_edge_samples=(), full_detail=False, grid_origin=(0.,0.), land_fit=None):
    """Insert shoreline samples and required coarse/fine boundary samples.

    Required edges are south (0), east (1), north (2), and west (3).
    Their original intermediate heights are kept even on entirely dry ground.

    Shared edges are decided solely from their original heights, independently
    of either tile's interior. This keeps neighbouring and overlapping meshes
    watertight without uniformly multiplying the BSP/collision workload.

    land_fit: a tolerance (sampler units; chim.land_fit.TOLERANCE), None for
    the method before. A tile whose coarse ground stands more than it off the
    original surface on walkable dry land (over it, or under it on a slope too
    steep to stand on; chim.land_fit.tile_over) takes original samples: an
    edge's that lie on walkable dry land more than it under the edge
    (land_fit_edge: decided from the edge alone, as the shoreline edges), then
    interior samples, the furthest from the ground at the worst point first
    (TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75). grid_origin places the
    original's diagonals, as for full detail.
    """
    required_edge_samples = frozenset(required_edge_samples)
    if any(type(edge) is not int or edge not in range(4) for edge in required_edge_samples):
        raise ValueError("Required terrain edges must be integers from 0 through 3")
    point = lambda xx, yy: [xx, yy, terrain.sample(xx, yy)[0]]
    if full_detail:
        # CHIM-TERRAIN-DIAGONAL-40: original-spacing terrain uses the OpenMW
        # diamond indices (even global grid parity AC, odd BD), for render
        # and collision from these same triangles. Coarse/adaptive policy
        # below is unchanged. grid_origin translates frame-local samplers.
        if len(grid_origin)!=2 or any(not math.isfinite(v) for v in grid_origin):
            raise ValueError('LAND detail requires a finite two-coordinate grid origin')
        if any(abs(v/32-round(v/32))>1e-8 for v in (x+grid_origin[0],y+grid_origin[1])):
            raise ValueError('LAND detail must align to the original sample grid')
        # Keep original LAND samples locally around elevated liquids. Sea-level
        # identity alone cannot protect a lava depression from coarse terrain.
        for dy in range(0, STEP, 32):
            for dx in range(0, STEP, 32):
                q = [point(x+dx+u, y+dy+v) for u,v in ((0,0),(32,0),(32,32),(0,32))]
                ix=round((x+dx+grid_origin[0])/32)
                iy=round((y+dy+grid_origin[1])/32)
                faces=((0,1,2),(0,2,3)) if (ix+iy)%2==0 else ((0,1,3),(1,2,3))
                for ids in faces:
                    yield [q[i] for i in ids]
        return
    corners = [point(x+dx, y+dy) for dx, dy in ((0,0),(STEP,0),(STEP,STEP),(0,STEP))]
    triangles = [[corners[i] for i in ids] for ids in ((0,1,2),(0,2,3))]
    shore = terrain.shoreline_detail(x, y)
    fit = None
    if land_fit is not None:
        from chim.land_fit import Original, tile_over
        fit = Original(lambda xx, yy: terrain.sample(xx, yy)[0], x, y, STEP, grid_origin)
        sag = [land_fit_edge(fit, i, land_fit) for i in range(4)]
        over = tile_over(fit, triangles)
        if not any(sag) and (over is None or over[0] <= land_fit):
            fit = None
    if not required_edge_samples and not shore and fit is None:
        yield from triangles
        return

    def weights(p, tri):
        a, b, c = tri
        den = (b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        u = ((b[1]-c[1])*(p[0]-c[0])+(c[0]-b[0])*(p[1]-c[1]))/den
        v = ((c[1]-a[1])*(p[0]-c[0])+(a[0]-c[0])*(p[1]-c[1]))/den
        return u, v, 1-u-v

    def insert(p):
        nonlocal triangles
        out = []
        for tri in triangles:
            w = weights(p, tri)
            if min(w)<-1e-8:
                out.append(tri)
                continue
            for i in range(3):
                a, b = tri[i], tri[(i+1)%3]
                area = (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
                if area>1e-8:
                    out.append([a,b,p])
        triangles = out

    # Either side of an edge sees identical endpoints and original samples.
    for i in range(4):
        a, b = corners[i], corners[(i+1)%4]
        edge = [point(a[0]+(b[0]-a[0])*j/4, a[1]+(b[1]-a[1])*j/4) for j in (1,2,3)]
        if i in required_edge_samples or any((p[2]>=0)!=(a[2]+(b[2]-a[2])*j/4>=0) for j,p in enumerate(edge,1)):
            for p in edge:
                insert(p)
        elif fit is not None:
            for j in sag[i]:          # the land fit's samples of this edge (land_fit_edge)
                insert(edge[j-1])
    pending = [point(x+dx,y+dy) for dy in (32,64,96) for dx in (32,64,96)]
    while pending:
        added = False
        for p in pending[:]:
            for tri in triangles:
                w = weights(p,tri)
                if min(w)<-1e-8:
                    continue
                height = sum(w[i]*tri[i][2] for i in range(3))
                if (p[2]>=0)!=(height>=-1e-7):
                    insert(p);pending.remove(p);added=True
                break
        if not added:
            break
    # BALMORA-GROUND-DENTS-51: the samples above keep land and water apart, but between two of them on a steep bank
    # the ground fell back to the coarse plane, notching V-shaped dents into the bank top (Balmora's canal). Interior
    # samples further than SHORE_TOLERANCE from the ground are added, the furthest first; the edges keep their own rule
    # above, decided from the edge's heights alone, so both tiles of an edge still agree. Only in a shoreline tile: a
    # tile here for a neighbour's required edge keeps its interior as before.
    def ground_error(p):
        for tri in triangles:
            w = weights(p, tri)
            if min(w) >= -1e-8:
                return abs(p[2] - sum(w[i]*tri[i][2] for i in range(3)))
        return 0.0
    interior = [point(x+dx,y+dy) for dy in (32,64,96) for dx in (32,64,96)]
    while shore:
        worst = max(interior, key=ground_error)
        if ground_error(worst) <= SHORE_TOLERANCE:
            break
        insert(worst)
    # TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75: the land fit's interior samples. While the ground stands more than
    # the tolerance off walkable dry land (measured exactly, chim.land_fit.tile_over) at a point inside the tile, the
    # sample of the original's quad under the worst point that lies furthest from the ground on the worst point's side
    # goes in (else the nearest such sample); a worst point on the tile's border is left to that edge's samples
    # (chim.build.shoreline_ground takes them on both tiles). Outside a shoreline tile the samples in are triangulated as a Delaunay triangulation inside the tile
    # (its edges and their samples kept, so the neighbours still meet it), a quad whose four corners are all in on the
    # original's own diagonal: inserting by splitting alone leaves triangles across the whole tile over the land
    if fit is not None:
        from chim.land_fit import tile_over

        def ground_at(p):
            for tri in triangles:
                w = weights(p, tri)
                if min(w) >= -1e-8:
                    return sum(w[i]*tri[i][2] for i in range(3))
            return None

        def relax():
            if not shore:
                triangles[:] = delaunay_flips(triangles)
                original_diagonals(triangles, fit, x, y, STEP)

        left = {(round(p[0], 6), round(p[1], 6)): p for p in interior}
        relax()
        while True:
            over = tile_over(fit, triangles)
            if over is None or over[0] <= land_fit:
                break
            if min(abs(over[1] - x), abs(over[1] - x - STEP), abs(over[2] - y), abs(over[2] - y - STEP)) < 1e-6:
                break       # on the tile's border: that edge's samples decide it (chim.build.shoreline_ground)
            present = {(round(p[0], 6), round(p[1], 6)) for tri in triangles for p in tri}
            for k in [k for k in left if k in present]:
                del left[k]
            # the worst point stands over the land (samples under the ground pull it down) or under it on a slope
            # too steep to stand on (samples over the ground lift it)
            gw, hw = ground_at((over[1], over[2])), fit.at(over[1], over[2])[0]
            sign = 1.0 if gw is None or hw is None or gw >= hw else -1.0
            off = {}
            for k, p in left.items():
                g = ground_at(p)
                if g is not None and sign * (g - p[2]) > 1e-6:
                    off[k] = sign * (g - p[2])
            if not off:
                break
            qa = min(max(int(math.floor((over[1] - x) / 32)), 0), 3)
            qb = min(max(int(math.floor((over[2] - y) / 32)), 0), 3)
            near = [k for k in off if qa*32 <= k[0]-x <= qa*32+32 and qb*32 <= k[1]-y <= qb*32+32]
            if near:
                pick = max(near, key=lambda k: off[k])
            else:
                pick = min(off, key=lambda k: ((k[0]-over[1])**2 + (k[1]-over[2])**2, -off[k]))
            insert(left.pop(pick))
            relax()
    yield from triangles


def _ccw(t):
    """The triangle with its corners counter-clockwise in plan (the order the tiles lay them)."""
    (ax, ay, _), (bx, by, _), (cx, cy, _) = t
    return [t[0], t[1], t[2]] if (bx-ax)*(cy-ay)-(by-ay)*(cx-ax) > 0 else [t[0], t[2], t[1]]


def delaunay_flips(triangles):
    """The triangles (one tile's, counter-clockwise) flipped edge by edge until every inner edge is locally Delaunay
    (Lawson's flips; exact on the integer sample grid: a point on the circle is not inside). Edges with one triangle
    (the tile's edges) never flip, so the tile keeps its boundary vertices."""
    tris = [_ccw(t) for t in triangles]
    key = lambda p: (p[0], p[1])

    def incircle(a, b, c, d):
        adx, ady, bdx, bdy, cdx, cdy = a[0]-d[0], a[1]-d[1], b[0]-d[0], b[1]-d[1], c[0]-d[0], c[1]-d[1]
        return ((adx*adx+ady*ady)*(bdx*cdy-cdx*bdy) - (bdx*bdx+bdy*bdy)*(adx*cdy-cdx*ady)
                + (cdx*cdx+cdy*cdy)*(adx*bdy-bdx*ady))

    def side(a, b, p):
        return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])

    for _ in range(4 * len(tris) * len(tris) + 16):
        edges = {}
        for ti, t in enumerate(tris):
            for k in range(3):
                edges.setdefault(frozenset((key(t[k]), key(t[(k+1) % 3]))), []).append((ti, k))
        flip = None
        for e, sides in edges.items():
            if len(sides) != 2:
                continue
            (t1, k1), (t2, k2) = sides
            a, b, c = tris[t1][k1], tris[t1][(k1+1) % 3], tris[t1][(k1+2) % 3]
            d = tris[t2][(k2+2) % 3]
            if incircle(a, b, c, d) > 0 and side(c, d, a) * side(c, d, b) < 0:
                flip = (t1, t2, a, b, c, d)
                break
        if flip is None:
            return tris
        t1, t2, a, b, c, d = flip
        tris[t1], tris[t2] = _ccw([c, d, a]), _ccw([d, c, b])
    raise ValueError('Delaunay flips did not settle')


def original_diagonals(triangles, original, x, y, step):
    """In place: every 32-unit quad of the tile whose four corners are vertices of TRIANGLES and that two of them
    split along the other diagonal takes the original's own diagonal (chim.land_fit.faces). Returns the count."""
    from chim.land_fit import faces
    flipped = 0
    key = lambda p: (round(p[0], 6), round(p[1], 6))
    for b in range(int(step // 32)):
        for a in range(int(step // 32)):
            X, Y = x + a * 32, y + b * 32
            q = [(X, Y), (X + 32, Y), (X + 32, Y + 32), (X, Y + 32)]
            ids = faces(original.gx + a, original.gy + b)
            keep = {q[ids[0][0]], q[ids[0][2]]} if ids[0] == (0, 1, 2) else {q[1], q[3]}
            other = {q[0], q[2]} if keep == {q[1], q[3]} else {q[1], q[3]}
            other = {(round(v[0], 6), round(v[1], 6)) for v in other}
            pair = [t for t in triangles if other <= {key(p) for p in t}]
            if len(pair) != 2:
                continue
            corners = {key(p): p for t in pair for p in t}
            if set(corners) != {(round(v[0], 6), round(v[1], 6)) for v in q}:
                continue
            pts = [corners[(round(v[0], 6), round(v[1], 6))] for v in q]
            for t in pair:
                triangles.remove(t)
            triangles.extend([pts[i] for i in f] for f in ids)
            flipped += 1
    return flipped


def land_fit_edge(original, edge, tolerance):
    """The intermediate samples (1 to n - 1, from the edge's first corner) edge EDGE (south 0, east 1, north 2, west
    3) of the tile of ORIGINAL (chim.land_fit.Original) takes for the land fit, [] for none: while a sample on walkable
    dry land (a walkable dry original triangle of the four quads around it) lies more than TOLERANCE under the edge
    through the corners and the samples taken, or more than TOLERANCE over a piece of it steeper along the edge than
    the walkable slope (every triangle on that piece is then too steep to stand on: a slope under the walkable land),
    the one furthest off goes in. Along a tile edge the original is straight between its samples, so the edge then
    stands within TOLERANCE over the walkable land, and under it only on pieces a box can stand on or that the
    triangles beside it decide. Decided from the edge's own samples and the quads beside it, in the edge's global
    order (the same arithmetic from either side), so the tiles on either side take the same samples."""
    n = original.n
    (a0, b0), (a1, b1) = (((0, 0), (n, 0)), ((n, 0), (n, n)), ((n, n), (0, n)), ((0, n), (0, 0)))[edge]
    pts = [(a0 + (a1 - a0) * k // n, b0 + (b1 - b0) * k // n) for k in range(n + 1)]
    order = sorted(range(n + 1), key=lambda k: (original.gx + pts[k][0], original.gy + pts[k][1]))
    z = [original.z[pts[k][1]][pts[k][0]] for k in order]
    walk = [original.walkable_around(*pts[k]) for k in order]
    from player_hull import WALKABLE_Z
    spacing = original.step / n
    climb = math.sqrt(1.0 - WALKABLE_Z * WALKABLE_Z) / WALKABLE_Z      # the walkable slope's rise per unit
    taken = {0, n}
    while True:
        worst, at = tolerance, None
        for m in range(1, n):
            if m in taken or not walk[m]:
                continue
            lo, hi = max(v for v in taken if v < m), min(v for v in taken if v > m)
            off = z[lo] + (z[hi] - z[lo]) * (m - lo) / (hi - lo) - z[m]
            if off < 0 and abs(z[hi] - z[lo]) <= climb * spacing * (hi - lo):
                continue                # under the land on a piece a box can stand on: the triangles decide
            if abs(off) > worst:
                worst, at = abs(off), m
        if at is None:
            return sorted(order[m] for m in taken if 0 < m < n)
        taken.add(at)


def ground_miptex(master, assets, key, pal):
    """The 32 x 32 miptex 'gKEY' of one LAND material (0: the default land texture)."""
    im = (Image.fromarray(assets.texture(master['textures'][key]['texture'])).convert('RGB')
          if key else Image.fromarray(assets.texture('_land_default.tga')).convert('RGB'))
    im = im.resize((32, 32), Image.Resampling.BOX).quantize(palette=pal, dither=Image.Dither.NONE)
    return miptex('g'+str(key), im)


def ground_textures(data, keys, palette):
    """{'gKEY': miptex} for the given LAND materials, made as terrain_wad makes them."""
    master = load_esm(master_path(data))
    assets = Assets(data, layered_bsa(data))
    pal = Image.new('P', (1, 1)); pal.putpalette(palette)
    return {'g'+str(key): ground_miptex(master, assets, key, pal) for key in sorted(keys)}


def terrain_wad(data, survey, palette, pools=()):
    master = load_esm(master_path(data))
    assets = Assets(data, layered_bsa(data))
    pal = Image.new('P', (1, 1)); pal.putpalette(palette)
    with np.load(survey / 'terrain-source.npz', allow_pickle=False) as packet:
        used = sorted(set(packet['materials'].flatten().tolist()) | {0})
    textures = [('g'+str(key), 68, ground_miptex(master, assets, key, pal)) for key in used]
    for name, color, size in [('stone', (80, 79, 70), (64, 64)), ('*water', (65, 87, 91), (64, 64)), ('sky', (102, 119, 136), (256, 128))]:
        im = (Image.fromarray(assets.texture('water/water00.tga')).convert('RGB').resize(size, Image.Resampling.BOX)
              if name == '*water' else Image.new('RGB', size, color))
        im = im.quantize(palette=pal, dither=Image.Dither.NONE)
        textures.append((name, 68, miptex(name, im)))
    if pools:
        import lava
        textures.extend(lava.wad_entries(assets.texture, pools[0]['layers'], pal))
    return wad(textures)


def region_lava(entry, pools):
    """World-space pools clipped to this map's apron, including neighbouring-cell pools.

    Reuse the CHIM polygon clipper and shared Quake liquid conversion. A reference
    may have apron copies in adjacent maps; the directory still owns the cell once.
    """
    from chim.terrain import clip_convex_xy, clean_xy
    low, high = entry['coverage']; ox, oy = entry['origin'][:2]
    x0, y0 = (low[0]+ox)/SCALE, (low[1]+oy)/SCALE
    x1, y1 = (high[0]+ox)/SCALE, (high[1]+oy)/SCALE
    rect = [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]
    out = []
    for p in pools:
        hull = clean_xy(clip_convex_xy(p['hull'], rect))
        if len(hull) >= 3:
            out.append(dict(p, hull=[list(v) for v in hull]))
    return out


def region_terrain_triangles(entry, terrain):
    """Original detail at lava, with matching edges and unchanged distant terrain."""
    low, high = entry['coverage']; ox, oy, _ = entry['origin']
    detailed = set()
    for pool in entry.get('lava_pools', ()):
        xs, ys = zip(*pool['hull'])
        for y in range(math.floor(min(ys)*SCALE/STEP)*STEP,
                       math.floor(max(ys)*SCALE/STEP)*STEP+STEP, STEP):
            for x in range(math.floor(min(xs)*SCALE/STEP)*STEP,
                           math.floor(max(xs)*SCALE/STEP)*STEP+STEP, STEP):
                detailed.add((x,y))
    for y in range(low[1], high[1], STEP):
        for x in range(low[0], high[0], STEP):
            gx, gy = x+ox, y+oy
            neighbours = ((gx,gy-STEP),(gx+STEP,gy),(gx,gy+STEP),(gx-STEP,gy))
            edges = [i for i,p in enumerate(neighbours) if p in detailed]
            yield from terrain_triangles(terrain,gx,gy,edges,(gx,gy) in detailed)


def map_text(entry, terrain):
    low, high = entry['coverage']; ox, oy, _ = entry['origin']
    triangles = list(region_terrain_triangles(entry, terrain))
    zmin = min(p[2] for tri in triangles for p in tri)
    zmax = max(p[2] for tri in triangles for p in tri)
    pools = entry.get('lava_pools', ())
    if pools:
        import lava
        zmin = min(zmin, min(p['top']*SCALE-lava.LIQUID_DEPTH-lava.BED_THICKNESS for p in pools))
        zmax = max(zmax, max(p['top']*SCALE for p in pools))
    oz = round((zmin+zmax)/256)*128
    entry['origin'][2] = oz
    bottom = zmin-oz-64; top = max(zmax,0)-oz+256
    if max(abs(bottom-32), abs(top+32), abs(-oz)) >= coord_bound():   # the build's coordinate bound (coord_range)
        raise ValueError('Local coordinate budget requires a finer region: '+entry['name'])
    brushes = []
    lava_entities = []
    if pools:
        centre = [ox/SCALE, oy/SCALE, oz/SCALE]
        lava_brushes, lava_entities, _ = lava.map_parts(pools, centre, SCALE)
        brushes.extend(lava_brushes)
        lava_entities.extend(lava.loop_entities(pools, centre, SCALE, entry.get('lava_volumes', {})))
    for source_tri in triangles:
        cx, cy = [sum(p[k] for p in source_tri)/3 for k in (0,1)]
        material = terrain.sample(cx, cy)[1]
        tri = [[p[0]-ox, p[1]-oy, p[2]-oz] for p in source_tri]
        brushes.append(brush(tri+[[p[0],p[1],bottom] for p in tri],
            [(0,1,2),(3,4,5),(0,1,4),(1,2,5),(2,0,3)], 'g'+str(material)))
    x0,y0=low; x1,y1=high
    if bottom < -oz:
        brushes.append(box([x0,y0,bottom],[x1,y1,-oz],'*water'))
    brushes.extend([
        box([x0-32,y0-32,bottom-32],[x1+32,y1+32,bottom],'stone'),
        box([x0-32,y0-32,top],[x1+32,y1+32,top+32],'sky'),
        box([x0-32,y0-32,bottom],[x0,y1+32,top],'sky'),
        box([x1,y0-32,bottom],[x1+32,y1+32,top],'sky'),
        box([x0,y0-32,bottom],[x1,y0,top],'sky'),
        box([x0,y1,bottom],[x1,y1+32,top],'sky')])
    spawn = terrain.sample(ox,oy)[0]-oz+24
    return ('{\n"classname" "worldspawn"\n"wad" "terrain.wad"\n"message" "Vvardenfell"\n'
            +'\n'.join(brushes)+'\n}\n{\n"classname" "info_player_start"\n'
            +f'"origin" "0 0 {spawn}"\n"angle" "90"\n}}\n'
            +'{\n"classname" "info_null"\n'+f'"origin" "0 0 {max(zmax,0)-oz+96}"\n'+ '}\n'
            +'\n'.join(lava_entities))


def unit_cache_identity(bindir):
    """What every cached map depends on besides its own map text and texture WAD.

    This converter's code and the data files it names (the code a stage can reach, as
    the stage fingerprints count it), the map compilers, Python and the packages.
    """
    import importlib.metadata
    import platform
    from build_cache import SourceIndex, digest_json, sha256_file
    code, _, uncertain = SourceIndex(ROOT).digest(Path(__file__).resolve())
    return digest_json({'format': UNIT_CACHE_FORMAT, 'code': code, 'uncertain': uncertain,
                        'tools': {name: sha256_file(Path(bindir) / name) for name in ('qbsp', 'vis', 'light')},
                        'python': sys.version, 'machine': platform.machine(),
                        'packages': {name: importlib.metadata.version(name) for name in UNIT_CACHE_PACKAGES}})


def unit_cache_folder(cache, unit):
    return Path(cache) / unit[:2] / unit


def unit_cache_lookup(cache, unit, root, entry, key):
    """The map from the cache, verified, installed into ROOT; None on a miss or any doubt."""
    folder = unit_cache_folder(cache, unit)
    try:
        record = json.loads((folder / 'conversion.json').read_text())
    except (OSError, ValueError):
        return None
    if record.get('format') != UNIT_CACHE_FORMAT or record.get('unit') != unit:
        return None
    expected = (record.get('converted') or {}).get('sha256')
    try:
        if not expected or digest(folder / 'scene.bsp') != expected:
            return None
        for name in UNIT_CACHE_FILES:
            if (folder / name).is_file():
                shutil.copyfile(folder / name, root / name)
        if digest(root / 'scene.bsp') != expected:
            (root / 'scene.bsp').unlink()
            return None
    except OSError:
        return None
    result = dict(entry, converted=record['converted'], input_sha256=key, storage=record['storage'])
    (root / 'conversion.json').write_text(json.dumps(result, indent=2) + '\n')
    import cache_provenance
    cache_provenance.reused(cache, 'world-terrain', unit)
    return result


def unit_cache_store(cache, unit, root, result):
    """Add a converted map to the cache (whole entry or nothing; never fails the build)."""
    folder = unit_cache_folder(cache, unit)
    if folder.exists():
        return
    temporary = folder.with_name(f'{unit}.tmp-{os.getpid()}')
    try:
        shutil.rmtree(temporary, ignore_errors=True)
        temporary.mkdir(parents=True)
        for name in UNIT_CACHE_FILES:
            if (root / name).is_file():
                shutil.copyfile(root / name, temporary / name)
        record = {'format': UNIT_CACHE_FORMAT, 'unit': unit, 'converted': result['converted'],
                  'storage': result['storage']}
        import cache_provenance
        cache_provenance.attach_terrain(record, temporary, unit, result)
        (temporary / 'conversion.json').write_text(json.dumps(record, indent=2) + '\n')
        os.rename(temporary, folder)
    except OSError as exc:
        shutil.rmtree(temporary, ignore_errors=True)
        if not folder.exists():
            print(f"[warning] world terrain cache: {result.get('name')} not stored: {exc}", flush=True)


def chim_region(entry, cells):
    """True for an open-world map of a CHIM region cell (docs/BUILD_MANIFEST.md step 2): its cell is one of CELLS.
    Every map of a divided cell (2 x 2 or 4 x 4 maps) counts: the cell's one CHIM frame owns all of it
    (merge_chim_rows, CHIM-REGION-DIVIDED-CELLS-36)."""
    return bool(cells) and tuple(entry.get('cell') or ()) in cells


CELL_SIZE = 2048            # map units per exterior cell (the survey's cell grid; every map core lies in one cell)


def merge_chim_rows(rows):
    """The directory rows of ONE CHIM region cell (its maps' chim_region_row results, any order) made into one
    owner: the cell's first map (lowest index) gets the whole cell as its core (origin the cell centre, coverage
    core +- OVERLAP, origin z its own), and every other map of the cell becomes an alias of it with the same
    origin, core and coverage. The engine takes the FIRST directory row whose core holds a point
    (aw_world.c AW_WorldDestination, AW_WorldMapTarget), so every point of the cell resolves to the first map's
    name, where the image installs the cell's CHIM frame map; the alias rows keep the runtime's sequential names
    (vf0000 ...) and are never a destination. A one-map cell is returned unchanged (its core is already the cell).
    Returns the rows in index order."""
    rows = sorted(rows, key=lambda r: int(r['name'][2:]))
    cells = {tuple(r['cell']) for r in rows}
    if len(cells) != 1:
        raise ValueError('CHIM region rows of more than one cell: %s' % sorted(cells))
    (cx, cy), = cells
    half = CELL_SIZE // 2
    origin = [cx * CELL_SIZE + half, cy * CELL_SIZE + half]
    core = [[-half, -half], [half, half]]
    covered = sum((r['core'][1][0] - r['core'][0][0]) * (r['core'][1][1] - r['core'][0][1]) for r in rows)
    for r in rows:
        lo = [r['origin'][k] + r['core'][0][k] for k in range(2)]
        hi = [r['origin'][k] + r['core'][1][k] for k in range(2)]
        if any(lo[k] < origin[k] - half or hi[k] > origin[k] + half for k in range(2)):
            raise ValueError('Map %s of CHIM region cell %d,%d reaches past its cell' % (r['name'], cx, cy))
    if covered != CELL_SIZE * CELL_SIZE:
        raise ValueError('The maps of CHIM region cell %d,%d do not tile the cell (%d of %d square units)'
                         % (cx, cy, covered, CELL_SIZE * CELL_SIZE))
    if len(rows) == 1:
        return rows
    first = rows[0]
    owner = dict(first, origin=origin + [first['origin'][2]], core=core,
                 coverage=[[-half - OVERLAP, -half - OVERLAP], [half + OVERLAP, half + OVERLAP]],
                 chim_region_maps=[r['name'] for r in rows])
    out = [owner]
    for r in rows[1:]:
        out.append(dict(r, origin=list(owner['origin']), core=owner['core'], coverage=owner['coverage'],
                        chim_region_alias=first['name']))
    return out


def chim_region_row(task):
    """Worker: the directory row of a CHIM region cell's map without the map: map_text sets the row's origin z from
    the terrain exactly as for a compiled map (the directory keeps the row: the engine finds the cell's CHIM frame
    map under its name), but nothing is compiled or written."""
    global _terrain
    survey, out, entry = task[:3]
    if _terrain is None:
        _terrain = Terrain(survey)
    map_text(entry, _terrain)
    return dict(entry, converted=None, chim_region=True)


def compile_region(task):
    global _terrain
    survey, out, entry, bindir = task[:4]
    # Optional (vis threads, vis mode); 4-field tasks keep -threads 1 -fast.
    threads, vis_mode = task[4:6] if len(task) > 4 else (1, 'fast')
    # Optional per-map cache across builds: (folder, identity digest).
    cache, identity = task[6:8] if len(task) > 6 else (None, None)
    if _terrain is None:
        _terrain = Terrain(survey)
    started = time.monotonic(); root=out/entry['name']; root.mkdir(exist_ok=True)
    source=root/'terrain.map'; content=map_text(entry, _terrain)
    key=hashlib.sha256(b'world-terrain-hull-v5-adaptive-shoreline'+content.encode()+(out/'terrain.wad').read_bytes()+
                       (b'' if vis_mode=='fast' else b'vis-'+vis_mode.encode())).hexdigest()
    receipt=root/'conversion.json'
    if receipt.exists():
        previous=json.loads(receipt.read_text())
        if previous.get('input_sha256')==key and (root/'scene.bsp').exists() and digest(root/'scene.bsp')==previous['converted']['sha256']:
            return previous
    unit = hashlib.sha256((identity + key).encode()).hexdigest() if cache else None
    if unit:
        cached = unit_cache_lookup(cache, unit, root, entry, key)
        if cached is not None:
            return dict(cached, _unit_cache='hit')
    shutil.copyfile(out/'terrain.wad', root/'terrain.wad')
    source.write_text(content)
    with (root/'compile.log').open('w') as log:
        for name,args in [('qbsp',['-nopercent', 'terrain.map']), ('vis',vis_args('terrain.bsp',threads,vis_mode)), ('light',light_args('-minlight','24','terrain.bsp'))]:
            subprocess.run([str(bindir/name),*args],cwd=root,stdout=log,stderr=subprocess.STDOUT,check=True)
    target=root/'scene.bsp'
    shutil.copyfile(root/'terrain.bsp', target)
    # These terrain-only maps have no large actors. Keep point collision and
    # graft the actual standing hull; discard unused stock Quake actor hulls.
    # Detailed town hulls are built separately and remain intact.
    # Same standing humanoid hull path as every other converted map.
    with (root/'hull.log').open('w') as log:
        rebuild_world_hull(target, source, bindir/'qbsp', discard_stock_hulls=True, log=log,
                           records=lambda found: [e for e in found if e.get('classname')!='info_null'])
    packed,storage=deduplicate(target.read_bytes());target.write_bytes(packed)
    data=lumps(packed)
    metrics=dict(bytes=target.stat().st_size,faces=len(data[7])//20,clipnodes=len(data[9])//8,
                 vertices=len(data[3])//12,sha256=digest(target))
    # No wall time in the region receipt: a stage output is byte-reproducible (BUILD-OUTPUTS-NOT-REPRODUCIBLE-33).
    print(f"Region {entry['name']}: {time.monotonic()-started:.1f} s",flush=True)
    limits=dict(bytes=4*1024*1024,faces=30000,clipnodes=32767)
    over=[f'{k} {metrics[k]:,} > {v:,}' for k,v in limits.items() if metrics[k]>v]
    if over:
        # Name the unit, its cell and every exceeded limit (verbose logs: every failure names its unit).
        raise ValueError('Converted terrain budget exceeded: %s (cell %s, divisions %d, subcell %s): %s, sha256 %s; '
                         'split it in config/world-region-refinements.json (BUILD-LAVA-TERRAIN-BUDGET-38)'
                         %(entry['name'],entry['cell'],entry.get('divisions',1),entry.get('subcell'),'; '.join(over),metrics['sha256']))
    result=dict(entry,converted=metrics,input_sha256=key,storage=storage)
    (root/'conversion.json').write_text(json.dumps(result,indent=2)+'\n')
    for path in root.iterdir():
        if path.is_file() and path.name not in ('scene.bsp','conversion.json','compile.log','hull.log'):path.unlink()
    if unit:
        unit_cache_store(cache, unit, root, result)
        return dict(result, _unit_cache='miss')
    return result


def prepare(survey,data,scene,out,bindir,jobs,only=None,vis_mode='fast',cache=None,chim_cells=None,exterior_plan=None,ocean_cells=None,
            appended=None):
    survey=survey.resolve();out=ensure_external(out,'world terrain').resolve();out.mkdir(parents=True,exist_ok=True)
    scene=ensure_external(scene,'private scene').resolve();bindir=bindir.resolve()
    report, entries=plan(survey)
    from exterior_plan import read as read_checklist, classify_regions
    checklist = read_checklist(exterior_plan) if exterior_plan else None
    ownership = classify_regions(checklist, entries, report['master_sha256'], set(chim_cells or ()),
                                 before_ocean_routing=True) if checklist else {}
    routing_only = {name for name, kind in ownership.items() if kind == 'routing-only'}
    if digest(master_path(data))!=report['master_sha256'] or digest(child_ci(data,'Morrowind.bsa'))!=report['bsa_sha256']:
        raise ValueError('Original inputs differ from the measured survey')
    if (out/'world-regions.json').exists():
        raise ValueError('Completed conversion is immutable; choose a fresh directory')
    import lava
    pools = lava.exterior_pools(data) if lava.lava_mode() == 'quake' else []
    volumes, sound_receipts = lava.convert_sounds(data, pools, scene/'id1/sound') if pools else ({}, [])
    (out/'terrain.wad').write_bytes(terrain_wad(data,survey,(scene/'id1/gfx/palette.lmp').read_bytes(),pools))
    if only:
        entries=[e for e in entries if e['name'] in only]
        if len(entries)!=len(set(only)):raise ValueError('Unknown diagnostic region')
    results=[]
    # Maps compile side by side: divide the job budget between them.
    threads=map_threads(jobs,min(jobs,max(1,len(entries))))
    extra=()
    if cache:
        cache=Path(cache).resolve();cache.mkdir(parents=True,exist_ok=True)
        extra=(str(cache),unit_cache_identity(bindir))
    counts={'hit':0,'miss':0}
    # Longest first (build_costs): history, else the survey's source triangles per region.
    from build_costs import costed_map
    cells={tuple(c['cell']):c for c in report['cells']}
    triangles={e['name']:1+(cells.get(tuple(e['cell']),{}).get('spatial_source_triangles',0) or 0)/e.get('divisions',1)**2
               for e in entries}
    # CHIM region cells (--chim-regions-cells): no map is made for them, only their directory row
    # (docs/BUILD_MANIFEST.md step 2: a cell has one owner, its CHIM frame).
    cells=set(chim_cells or ())
    skipped={e['name'] for e in entries if chim_region(e,cells)}
    found={tuple(e['cell']) for e in entries if e['name'] in skipped}
    # One rule with the exterior checklist and the regions preflight (exterior_plan.ocean_routing): an ocean cell
    # (no LAND) whose CELL record gave it an open-world map is replaced in place like any land region cell (it is in
    # skipped); only ocean cells without a map get routing rows (CHIM-OCEAN-CELL-RECORD-ROUTING-43).
    from exterior_plan import ocean_routing
    # the CHIM region cells outside the base game's grid (the exterior checklist's layer_cells: an expansion's own
    # cells, a presented interior's): no survey entry and no map; each gets a row appended after the ocean rows
    layer_cells = sorted(tuple(c) for c in (checklist or {}).get('layer_cells', ()))
    routing, problems = ocean_routing(cells, ocean_cells or (), {tuple(e['cell']) for e in entries}, layer_cells)
    if problems:
        # every failure names its unit (CHIM-OCEAN-ROUTING-UNNAMED-41)
        raise ValueError('CHIM region cells do not match the open-world directory: ' + '; '.join(problems))
    replaced = sorted(set(ocean_cells or ()) & found)
    if replaced:
        print('World terrain: %d open-sea cell(s) with a CELL record replace their classic map in place (%s); '
              '%d get a routing row' % (len(replaced), ' '.join('%d,%d' % c for c in replaced), len(routing)), flush=True)
    ocean_cells = set(routing)
    from chim.ocean_runtime import append_routing_rows
    # the recordless open sea of the map's box (APPENDED, SOL-SEA-CROSSING-68): rows after the other ocean rows
    entries, ocean_rows = append_routing_rows(entries, ocean_cells, data, after=appended or ())
    layer_rows = []
    if layer_cells:
        from chim.ocean_runtime import append_layer_rows
        entries, layer_rows = append_layer_rows(entries, layer_cells)
        print('World terrain: %d CHIM region cell(s) outside the base game\'s grid get a directory row of their own, '
              'after every existing row (%s)' % (len(layer_rows), ' '.join('%d,%d' % c for c in layer_cells)),
              flush=True)
        ocean_rows = ocean_rows + layer_rows       # from here on handled alike: rows without a map or a survey entry
    compiled=[e for e in entries if e['name'] not in skipped | routing_only | {r['name'] for r in ocean_rows}]
    for e in compiled:
        local = region_lava(e, pools)
        if local:
            e['lava_pools'] = local
            e['lava_volumes'] = volumes
    rows={e['name']: e for e in ocean_rows}
    for result in costed_map('world-terrain-regions',compile_region,[(survey,out,e,bindir,threads,vis_mode,*extra) for e in compiled],
                             [e['name'] for e in compiled],jobs,fallback=triangles.get):
        action=result.pop('_unit_cache',None)
        if action:counts[action]+=1
        rows[result['name']]=result
        print(result['name'],result['converted'],flush=True)
    from build_parallel import ordered_map
    by_cell={}
    for result in ordered_map(chim_region_row,[(survey,out,e) for e in entries if e['name'] in skipped],jobs):
        by_cell.setdefault(tuple(result['cell']),[]).append(result)
    divided=0
    for cell in sorted(by_cell):
        divided+=len(by_cell[cell])>1
        for result in merge_chim_rows(by_cell[cell]):
            rows[result['name']]=result
    # Fully town-owned cores are directory metadata only. Their BSP compiler is
    # never invoked. Interiors are not part of this exterior region inventory.
    for e in entries:
        if e['name'] in routing_only:
            rows[e['name']] = dict(e, converted=None, routing_only=True)
    if skipped:
        print('World terrain: %d maps of %d CHIM region cells not made (their CHIM frames own the cells; %d divided '
              'cells: one directory row owns each, the other rows are its aliases)'%(len(skipped),len(by_cell),divided),
              flush=True)
    results=[rows[e['name']] for e in entries]
    if cache:
        print(f"World terrain cache: {counts['hit']} maps reused (verified), {counts['miss']} converted.",flush=True)
        (out/'world-terrain-cache.json').write_text(json.dumps(dict(format=UNIT_CACHE_FORMAT,**counts),indent=2)+'\n')
    receipt=dict(format='AmiWind playable terrain regions 1',master_sha256=report['master_sha256'],
        survey_sha256=digest(survey/'world-survey.json'),terrain_sha256=digest(survey/'terrain-source.npz'),
        scale=SCALE,sample_stride=4,overlap=OVERLAP,draw_distance=540,
        scope='Terrain, water and molten lava; existing town geometry remains separate. Other scenery and actors are not converted.',
        lava=dict(mode=lava.lava_mode(), source_pools=len(pools), sounds=sound_receipts,
                  references=sorted({p['reference'] for e in compiled for p in e.get('lava_pools',())})),
        diagnostic_subset=bool(only),regions=results)
    if checklist:
        receipt['exterior_checklist'] = checklist
        receipt['routing_only_maps_not_made'] = sorted(routing_only)
    if [e for e in ocean_rows if not e.get('layer_cell')]:
        receipt['ocean_routing_rows'] = [dict(e) for e in ocean_rows if not e.get('layer_cell')]
    if layer_rows:
        receipt['layer_rows'] = [dict(e) for e in layer_rows]
    if skipped or ocean_rows:
        receipt['chim_region_cells']=sorted([list(c) for c in cells])
    if not only:
        receipt['town_handoffs'] = town_handoffs(report)
        packet = region_directory(report, results)
        for e in results:
            if e.get('chim_region') or e.get('routing_only'):
                continue
            shutil.copyfile(out/e['name']/'scene.bsp',scene/'id1/maps'/f"{e['name']}.bsp")
        (scene/'id1/world').mkdir(parents=True,exist_ok=True)
        (scene/'id1/world/regions.awr').write_bytes(packet)
    (out/'world-regions.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--exterior-plan', type=Path)
    for name in ('survey','data-files','scene','out','bindir'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--only',nargs='+',help='Diagnostic subset; never publishes a partial world directory')
    p.add_argument('--cache',type=Path,help='Verified per-map cache across builds (development builds); '
                   'keyed by each map\'s text, the texture WAD, this converter\'s code, the map tools and Python')
    from scenery_reduce import add_options, apply_options
    add_options(p)
    p.add_argument('--chim-regions-cells',metavar='CELLS',
                   help='CHIM region cells ("x,y:k ...", tools/build.py): their open-world maps are not made, only '
                        'their directory rows (docs/BUILD_MANIFEST.md)')
    add_jobs(p);add_vis_option(p);a=p.parse_args();apply_options(a)
    import build_profile;build_profile.instrument('world-terrain')
    cells=None;appended=None
    if a.chim_regions_cells:
        from chim.regions import decode_after, decode_cells
        kinds=decode_cells(a.chim_regions_cells)
        cells=set(kinds);appended=decode_after(a.chim_regions_cells)
    prepare(a.survey,a.data_files,a.scene,a.out,a.bindir,resolve_jobs(a.jobs),a.only,a.vis_mode,a.cache,cells,a.exterior_plan,
            {c for c,k in kinds.items() if k=='ocean'} if a.chim_regions_cells else None,appended)
