# SPDX-License-Identifier: GPL-3.0-only
"""The land fit of the CHIM frame ground: on the original LAND wherever the original is walkable
(TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75).

The frame ground takes the original LAND height at every fourth vertex (the 128-unit coarse tiles, two triangles
0-1-2 and 0-2-3 each; 512 original units). Over a hollow, or a road cut along a slope, a coarse triangle is the chord
of the original surface: it stands over the original ground, and over a road below a cliff it is the cliff's slope
laid over the road. The drawn ground and the standing hull are the same triangles (chim.terrain.chunk_terrain lays
both from the tile's triangles), so the player meets a slope too steep to climb, or a wall, where the original walks.

THE RULE: wherever the original is walkable dry land, the frame ground stands no more than TOLERANCE over the
original surface, and no more than TOLERANCE under it where only ground too steep to stand on holds the point (the
other half of the same chord: below the cliff the coarse plane stands over the road, above it the plane runs under
the road as a slope a box slides down). The original surface is the 32-unit LAND samples with the original's own
diagonals (OpenMW's diamond parity: even global sample parity 0-2, odd 1-3; CHIM-TERRAIN-DIAGONAL-40, as a
full-detail tile lays them). Walkable dry land is an original triangle whose normal is at least
player_hull.WALKABLE_Z and whose corners all lie at or over the water level. TOLERANCE is one step
(player_hull.STEP_HEIGHT, 8.5 map units, 34 original units): a box on the original's ground steps up at most that
much, so ground higher over it is a wall to everything placed at the original's heights (the path grids, the actors,
a walk along the original's ground). The door detail tiles keep the same line at the load doors
(chim.build.door_detail_tiles, DOOR-USE-COLLISION-FILLED-53).

How a tile meets it (prepare_world_regions.terrain_triangles, land_fit): an edge takes the samples that lie on
walkable dry land (an original triangle of the four quads around it) more than TOLERANCE under it, the furthest
first, until none does (prepare_world_regions.land_fit_edge); that is decided from the edge's own samples, so both
tiles of the edge agree and the ground stays closed. Then interior samples go in, the one of the original's quad
under the worst point furthest from the ground first, laid in the Delaunay order with the original's own diagonal on
every whole quad. A tile still off the land keeps every original sample (full detail), and its neighbours take the
shared edge's samples (chim.build.shoreline_ground). The measure (tile_over, failures) is exact: the most the ground
stands off the original surface on walkable dry land is taken at every vertex of the overlay of the two
triangulations (the samples, the ground's vertices and the crossings of the ground's edges with the original's
edges).

Light: plain Python, no converter imports.
"""
import math

from player_hull import STEP_HEIGHT, WALKABLE_Z

MODES = ('on', 'off')
TOLERANCE = STEP_HEIGHT     # map units (34 original units): one step of the standing box
SAMPLE = 32                 # the original LAND vertex spacing, map units (128 original units)
WATER_LEVEL = 0.0           # the frame ground's sea level (land is at or over it, as the shoreline rule reads it)
EPS = 1e-7


def land_fit_on(settings_override):
    """True unless the build's settings select 'terrain_land_fit': 'off' (the coarse tiles: the method before)."""
    mode = (settings_override or {}).get('terrain_land_fit', 'on')
    if mode not in MODES:
        raise ValueError('Unknown terrain land fit mode: %s' % mode)
    return mode == 'on'


def faces(ix, iy):
    """The original's two triangles of the 32-unit quad whose low corner is global sample (ix, iy), as corner
    indices 0 (low), 1 (+x), 2 (+x +y), 3 (+y): even parity 0-1-2 and 0-2-3, odd 0-1-3 and 1-2-3."""
    return ((0, 1, 2), (0, 2, 3)) if (ix + iy) % 2 == 0 else ((0, 1, 3), (1, 2, 3))


def walkable_dry(tri):
    """An original triangle a standing box walks on: its normal at least WALKABLE_Z, every corner at or over the
    water level."""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    norm = math.sqrt(nx * nx + ny * ny + nz * nz)
    return norm > 0 and abs(nz) / norm >= WALKABLE_Z and min(az, bz, cz) >= WATER_LEVEL


def _grid(x, y, grid_origin):
    gx, gy = (x + grid_origin[0]) / SAMPLE, (y + grid_origin[1]) / SAMPLE
    if len(grid_origin) != 2 or any(not math.isfinite(v) for v in grid_origin) or \
            abs(gx - round(gx)) > 1e-6 or abs(gy - round(gy)) > 1e-6:
        raise ValueError('The land fit needs tiles on the original sample grid (%s, %s)' % (x, y))
    return int(round(gx)), int(round(gy))


class Original:
    """The original LAND surface over one tile (low corner x, y; STEP across), frame-local map units: its samples
    every SAMPLE units (height(x, y) -> z), the original's triangles and which of them are walkable dry land."""

    def __init__(self, height, x, y, step, grid_origin=(0., 0.)):
        n = int(round(step / SAMPLE))
        if n < 1 or n * SAMPLE != step:
            raise ValueError('The land fit needs tiles of whole original samples (step %s)' % step)
        self.x, self.y, self.n, self.step = float(x), float(y), n, float(step)
        self.gx, self.gy = _grid(x, y, grid_origin)
        self.height = height
        self.z = [[float(height(x + a * SAMPLE, y + b * SAMPLE)) for a in range(n + 1)] for b in range(n + 1)]
        self.walk = {}
        for b in range(n):
            for a in range(n):
                q = self.corners(a, b)
                for f, ids in enumerate(faces(self.gx + a, self.gy + b)):
                    self.walk[(a, b, f)] = walkable_dry([q[i] for i in ids])
        self.any_walk = any(self.walk.values())
        self._around = {}

    def corners(self, a, b):
        X, Y = self.x + a * SAMPLE, self.y + b * SAMPLE
        return [(X, Y, self.z[b][a]), (X + SAMPLE, Y, self.z[b][a + 1]),
                (X + SAMPLE, Y + SAMPLE, self.z[b + 1][a + 1]), (X, Y + SAMPLE, self.z[b + 1][a])]

    def point(self, a, b):
        return (self.x + a * SAMPLE, self.y + b * SAMPLE, self.z[b][a])

    def at(self, px, py):
        """(height, walkable): the original surface at a point of the tile, and whether a walkable dry original
        triangle of the tile holds it (a point on a shared edge or corner: any triangle holding it)."""
        u, v = (px - self.x) / SAMPLE, (py - self.y) / SAMPLE
        height, walk = None, False
        quads_a = {min(max(int(math.floor(u + e)), 0), self.n - 1) for e in (-1e-6, 1e-6)}
        quads_b = {min(max(int(math.floor(v + e)), 0), self.n - 1) for e in (-1e-6, 1e-6)}
        for b in quads_b:
            for a in quads_a:
                fu, fv = u - a, v - b
                if fu < -1e-6 or fu > 1 + 1e-6 or fv < -1e-6 or fv > 1 + 1e-6:
                    continue
                z0, z1, z2, z3 = self.z[b][a], self.z[b][a + 1], self.z[b + 1][a + 1], self.z[b + 1][a]
                if (self.gx + a + self.gy + b) % 2 == 0:
                    hold = ((0, fu >= fv - 1e-6, lambda: z0 + (z1 - z0) * fu + (z2 - z1) * fv),
                            (1, fu <= fv + 1e-6, lambda: z0 + (z2 - z3) * fu + (z3 - z0) * fv))
                else:
                    hold = ((0, fu + fv <= 1 + 1e-6, lambda: z0 + (z1 - z0) * fu + (z3 - z0) * fv),
                            (1, fu + fv >= 1 - 1e-6, lambda: z2 + (z3 - z2) * (1 - fu) + (z1 - z2) * (1 - fv)))
                for f, inside, h in hold:
                    if inside:
                        if height is None:
                            height = h()
                        walk = walk or self.walk[(a, b, f)]
        return height, walk

    def walkable_around(self, a, b):
        """True when a walkable dry original triangle of the four quads around sample (a, b) holds it; quads
        outside the tile are read through the sampler (a point it cannot read counts as no walkable land)."""
        key = (a, b)
        if key not in self._around:
            found = False
            for qb in (b - 1, b):
                for qa in (a - 1, a):
                    if 0 <= qa < self.n and 0 <= qb < self.n:
                        found = found or any(self.walk[(qa, qb, f)] for f in (0, 1))
                        continue
                    X, Y = self.x + qa * SAMPLE, self.y + qb * SAMPLE
                    try:
                        q = [(X, Y, self.height(X, Y)), (X + SAMPLE, Y, self.height(X + SAMPLE, Y)),
                             (X + SAMPLE, Y + SAMPLE, self.height(X + SAMPLE, Y + SAMPLE)),
                             (X, Y + SAMPLE, self.height(X, Y + SAMPLE))]
                    except (KeyError, IndexError):
                        continue
                    found = found or any(walkable_dry([q[i] for i in ids])
                                         for ids in faces(self.gx + qa, self.gy + qb))
            self._around[key] = found
        return self._around[key]


def _bary(tri, x, y):
    (ax, ay, _), (bx, by, _), (cx, cy, _) = tri
    den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(den) < 1e-12:
        return -1.0, -1.0, -1.0
    u = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / den
    v = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / den
    return u, v, 1.0 - u - v


def ground_height(triangles, x, y):
    """The height of the triangles (one tile's) at a point, or None when none holds it."""
    best, best_w = None, -1e-6
    for tri in triangles:
        w = _bary(tri, x, y)
        if min(w) >= best_w:
            best, best_w = (tri, w), min(w)
    if best is None:
        return None
    tri, (u, v, t) = best
    return u * tri[0][2] + v * tri[1][2] + t * tri[2][2]


def _crossings(o, p, q):
    """The points of segment P-Q (a ground edge) where it crosses an edge of the original's triangles: the sample
    lines every SAMPLE units and each quad's diagonal; with the ground's height there (along the edge)."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    ts = {0.0, 1.0}
    for start, d, base in ((p[0], dx, o.x), (p[1], dy, o.y)):
        if abs(d) <= EPS:
            continue
        lo, hi = sorted((start, start + d))
        for k in range(int(math.ceil((lo - base) / SAMPLE - 1e-9)), int(math.floor((hi - base) / SAMPLE + 1e-9)) + 1):
            t = (base + k * SAMPLE - start) / d
            if EPS < t < 1 - EPS:
                ts.add(t)
    cuts = sorted(ts)
    out = list(cuts)
    for t0, t1 in zip(cuts, cuts[1:]):
        tm = (t0 + t1) / 2
        a = int(math.floor((p[0] + dx * tm - o.x) / SAMPLE))
        b = int(math.floor((p[1] + dy * tm - o.y) / SAMPLE))
        if not (0 <= a < o.n and 0 <= b < o.n):
            continue
        X, Y = o.x + a * SAMPLE, o.y + b * SAMPLE
        if (o.gx + a + o.gy + b) % 2 == 0:          # the diagonal 0-2: (x - X) - (y - Y) = 0
            f0, fd = (p[0] - X) - (p[1] - Y), dx - dy
        else:                                        # the diagonal 1-3: (x - X) + (y - Y) - SAMPLE = 0
            f0, fd = (p[0] - X) + (p[1] - Y) - SAMPLE, dx + dy
        if abs(fd) > EPS:
            t = -f0 / fd
            if t0 + EPS < t < t1 - EPS:
                out.append(t)
    return [(p[0] + dx * t, p[1] + dy * t, p[2] + (q[2] - p[2]) * t) for t in out]


def steep(tri):
    """A ground triangle too steep to stand on (its normal under WALKABLE_Z), or one with no area."""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    norm = math.sqrt(nx * nx + ny * ny + nz * nz)
    return norm <= 0 or abs(nz) / norm < WALKABLE_Z


def tile_over(original, triangles):
    """(off, x, y): the most the TRIANGLES (one tile's ground, frame-local) stand off the ORIGINAL surface on its
    walkable dry land, and where: over it, or under it where only ground too steep to stand on holds the point (a box
    there slides away under the original's walkable ground: a cliff's slope laid under the road along it; on the edge
    of a triangle a box can stand on, it stands); None when the tile holds no walkable dry land. Exact: both surfaces
    are planar on every face of their overlay, so the most is taken at one of its vertices (the original samples, the
    ground's vertices, and the crossings of the ground's edges with the original's edges)."""
    if not original.any_walk:
        return None
    o = original
    x0, y0, x1, y1 = o.x - 1e-6, o.y - 1e-6, o.x + o.step + 1e-6, o.y + o.step + 1e-6
    best = [None]
    boxes = [(t, steep(t), min(p[0] for p in t) - 1e-6, max(p[0] for p in t) + 1e-6, min(p[1] for p in t) - 1e-6,
              max(p[1] for p in t) + 1e-6) for t in triangles]

    def slides(px, py):
        holding = [s for t, s, ax, bx, ay, by in boxes
                   if ax <= px <= bx and ay <= py <= by and min(_bary(t, px, py)) >= -1e-6]
        return bool(holding) and all(holding)

    def consider(px, py, gz):
        if not (x0 <= px <= x1 and y0 <= py <= y1):
            return
        oz, walk = o.at(px, py)
        if not walk or oz is None:
            return
        off = gz - oz
        if off < 0 and slides(px, py):
            off = -off
        if best[0] is None or off > best[0][0]:
            best[0] = (off, px, py)

    for b in range(o.n + 1):
        for a in range(o.n + 1):
            px, py, _ = o.point(a, b)
            gz = ground_height(triangles, px, py)
            if gz is not None:
                consider(px, py, gz)
    seen = set()
    for tri in triangles:
        for k in range(3):
            p, q = tri[k], tri[(k + 1) % 3]
            key = (tuple(p), tuple(q)) if tuple(p) <= tuple(q) else (tuple(q), tuple(p))
            if key in seen:
                continue
            seen.add(key)
            for px, py, gz in _crossings(o, key[0], key[1]):
                consider(px, py, gz)
    return best[0]


def plain_tile(heights, i, j, low, step):
    """The two coarse triangles 0-1-2, 0-2-3 of tile (i, j) of a corner grid (rows by y)."""
    x, y = low[0] + i * step, low[1] + j * step
    c = [(x, y, heights[j][i]), (x + step, y, heights[j][i + 1]), (x + step, y + step, heights[j + 1][i + 1]),
         (x, y + step, heights[j + 1][i])]
    return [[c[0], c[1], c[2]], [c[0], c[2], c[3]]]


def failures(height, low, high, step, ground=None, heights=None, grid_origin=(0., 0.), tolerance=TOLERANCE):
    """[(off, i, j, x, y)], worst first: the tiles whose ground stands more than TOLERANCE off the original LAND
    (height(x, y), frame-local) on walkable dry land (tile_over: over it, or under it on ground too steep to stand
    on). The ground is a chim.ground.TriangleGround, else the corner HEIGHTS (rows by y, every STEP from LOW) of a
    plain grid."""
    out = []
    nx, ny = int((high[0] - low[0]) // step), int((high[1] - low[1]) // step)
    for j in range(ny):
        for i in range(nx):
            x, y = low[0] + i * step, low[1] + j * step
            tris = ([t for t, _ in ground.tile_list(i, j)] if ground is not None
                    else plain_tile(heights, i, j, low, step))
            over = tile_over(Original(height, x, y, step, grid_origin), tris)
            if over is not None and over[0] > tolerance:
                out.append((over[0], i, j, over[1], over[2]))
    out.sort(key=lambda f: -f[0])
    return out


def failure_text(name, misses, scale, tolerance=TOLERANCE, centre=(0., 0.), shown=5):
    """One line naming the frame, the line and its reason, the count and the worst tiles (frame-local and global
    original units)."""
    worst = '; '.join('tile %d,%d %.1f units off at %.1f %.1f (global %.0f %.0f)' % (
        i, j, off, x, y, centre[0] + x / scale, centre[1] + y / scale) for off, i, j, x, y in misses[:shown])
    return ('%s: the terrain stands more than %.1f units (one step, %.0f original units) off the original LAND on '
            'walkable ground in %d tiles, over it or under it on a slope too steep to stand on (a box on the '
            'original ground cannot step onto it, or slides off it; TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75): %s'
            % (name, tolerance, tolerance / scale, len(misses), worst))
