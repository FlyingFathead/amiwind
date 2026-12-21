#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The points of a walk over the open world where the original's cells have no path grid (GOTO-GRIDLESS-STRAIGHT-OFF-
ROAD-75), computed offline for `dbg goto point X Y Z` in a macro (quests/main/seg_road_point). The walk itself
stays the player's own (his forward key, no teleport, no forced position); only the choice of its points is made here,
so the game spends no memory on a navigator for a debug walk.

WHAT IT WALKS AGAINST: the baked standing hull of a build's CHIM world (--world: the build run's chim-world folder),
the clipnodes the engine traces the player's box through (chim.collision.FrameScene: each chunk's terrain and every
placed model's hull, moved by its origin and yaw), never the source meshes: a model's collision there is what the
builder made of it (tools/collision_source.py: the authored RootCollisionNode, else the drawn triangles; NC models
none), grown by the player's box. Each place is traced in the frame of the nearest frame cell whose ground holds its
exterior cell (the frames of the open world overlap and hold the same chunks and placements where they do). The master
(--data-files) gives the rest: the land's heights (where a floor is looked for), the references' places (--from-ref,
--to-ref), the path grids and the cells' regions.

The plan, on a lattice of LATTICE original units (32: 8 map units) over the stretch and MARGIN round it:
  - a node is stood on when the box, dropped from two steps above the land there, comes to rest on ground no steeper
    than the walk takes (player_hull WALKABLE_Z 0.69, the engine's AW_WALKABLE_Z, about 46.4 degrees); where the land
    lies below WATER, when it comes to rest above the water dropped from DECK over it (a bridge, a dock), else it is
    water, not walked; where the drop starts inside a hull, the box is dropped again from DECK above the land: a floor
    found there is stood on (a stair, a bridge's end; a rock's or a roof's top too, which the rise rule leaves out of
    reach), else the node is 'blocked' (a rock, a tree, a fence in the body). A deck high over dry ground (a bridge
    over a gully, a ramp round a tower) is seen only where that first drop starts inside it, unless --levels;
  - FLOORS ABOVE THE GROUND, with --levels (or an end given with its Z): each lattice column holds besides its first
    floor the floors found by dropping the box from UPPER above the land down to where that first drop starts, again
    from below each floor found (a ramp, a deck, a balcony over the land; the ground under it is still walked), each a
    node of its own; a step leads between floors of neighbouring columns by the same rule as on the ground, a straight
    line keeps to the floor of each column nearest the height it comes at, and a floor's node beside its edge (no
    floor of the neighbouring column within a step or the walkable slope) counts as next to a blocked node. The ends
    are taken at the floors nearest their height (--from X Y Z, --to X Y Z, or the reference's own place in the
    master), up to END_RISE farther from it than the nearest;
  - SWIMMING, only with --swim and only when no dry way exists: the water is then swum at its line (SURFACE), the box
    clear there, at SWIM_COST a unit so the way swims as little as it can; never silent: the way line says SWIMS, and
    each stretch that swims is named with its length in the water, from and to where, and the creatures the master
    places within SWIM_NEAR of it (CREA records and leveled creature lists), or that none is, on the screen and as
    comment lines before its point in the macro;
  - GOING DOWN, only with --descend UNITS: besides the steps below, from a node stood on the way may go DOWN what is
    not walked up: along each of the eight ways, over up to DESCEND_REACH - 1 nodes of ground too steep to stand on
    (slid down) or off a ledge, to the first node stood on, lower by at most UNITS (under FALL_DAMAGE_MIN, where a
    fall starts to hurt), with nothing in the way at the top's height (Plan.descents_from); one way only, at the cost
    of a step steeper than the walk takes; never silent: the way line says DESCENDS, and each such stretch is named
    with its height lost and its ends on the screen and as a comment line before its point in the macro (rung 77 of
    the main quest's ladder: the valley from the Ghostgate Shrine meets Citadel Vemynal's only over such a band);
  - a node leads to a neighbour (eight, no corner cut) when both are stood on, the rise between them is at most a step
    (STEP_HEIGHT, 8.5 map units) or the walkable slope over their distance, and the box moves clear at the higher of
    the two heights (the same two traces as audit_walkability.scan);
  - the cheapest way (A*: length, height climbed or dropped, NEAR_COST next to a blocked node, GRID_COST along a path
    grid link where a cell has one, up to STEEP_COST more on a step steeper than 35 degrees, so the walk keeps off the
    slope limit where it can), from any node stood on within ESCAPE of the start to one within ESCAPE of a
    --to-ref reference from which the straight walk toward it is stopped by nothing but the reference itself (within
    a lattice cell of a --to point);
  - then thinned to the points where it turns: a point is dropped while the straight line past it crosses only nodes
    stood on, steps that lead on, no new node next to a blocked one, at most SEGMENT a stretch;
  - then each stretch judged as the ENGINE walks it (engine_route, aw_pathfind_rules.c AW_RoutePlan over the master's
    path grids, the same the build's id1/path-grids.lut holds): `dbg goto point ... path` leaves the line for the grid
    of the cells it crosses whenever the line is no shorter than the way to the grid's nearest point, so a stretch
    whose grid route starts more than DETOUR_FIRST away (and DETOUR_SHARE of the line) is cut at a walked point of its
    line until the engine walks each part straight (engine_split; GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: on v0.0.75-dev11
    rung 1's leg 5, 5699 units in cell -1,-7, went 3537 units east to the grid by Pelagiad's west side and 4280 back);
    a stretch no point splits is named on an 'engine: DETOUR' line.

It prints each point (global X Y Z, Z the ground under it; its cell; the stretch's length, its steepest step or slope,
its stops and its nodes next to a blocked one) and, with --macro, the lines for a macro: a `#% place:` line per point
and `call quests/main/seg_road_point X Y Z` (with --to-ref the macro's `dbg goto ref` walks on from the last one).
--compare X Y ... judges another way between the same ends (hand points) by the same measures. With --from X Y (where
the walk before it ended, from a run's `goto: done` line) the way starts within two lattice cells of it; with --from-ref
it starts within ESCAPE of the reference, and that first node is a point of the walk too (the player stands somewhere
by the reference). Run where the game's data and the build are (a container with them mounted):

  python3 -B tools/walk_route.py --data-files DIR --world BUILD/chim-world (--from X Y [Z] | --from-ref REF)
                                 (--to X Y [Z] | --to-ref REF) [--lattice 32] [--margin 1024] [--segment 4096]
                                 [--macro] [--compare X Y X Y ...] [--swim] [--levels] [--descend UNITS]

Docs: docs/FS-UAE-DEVELOPMENT.md "Go to and use", tests/macros/README.md "Quest runs"."""
import argparse
import heapq
import math
import struct
import sys
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):          # src first: the package mwad, before tools/mwad.py
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from player_hull import MAXS, MINS, STEP_HEIGHT, WALKABLE_Z  # noqa: E402

CELL = 8192.0
SCALE = 0.25            # frame-local map units per original unit (chim.validate.frame_of_point)
SQUARE = 128.0          # the land's vertex spacing
LATTICE = 32.0
MARGIN = 1024.0
SEGMENT = 4096.0
ESCAPE = 192.0
SHORT = 128.0           # a stretch shorter than it is dropped where the line past its point is walked
WATER = -32.0           # land below it (original units) is water the walk would swim; the sea is at 0
DECK = 768.0            # over water a floor is looked for from this high above it down to it (a bridge, a dock)
SURFACE = 0.0           # the water line of the open world (original units), where a swim is traced
SWIM_COST = 4.0         # each unit swum (--swim: only when no dry way exists, and then as little as it can)
SWIM_NEAR = 2048.0      # the creatures placed within it of a swum stretch are named with it
UPPER = 4096.0          # --levels: floors over dry land are looked for from this high above it (original units)
END_RISE = 96.0         # --levels: an end's nodes lie at most this much farther from its height than the nearest
LEVEL_PROBES = 160      # --levels: the drops a column is searched with, at most
STOOD = ('supported', 'raised', 'swim')
DROP = 24.0             # map units a floor may lie below the land's bilinear height (the baked tiles are triangles)
SLOPE_RISE = math.sqrt(1 - WALKABLE_Z * WALKABLE_Z) / WALKABLE_Z   # rise per run on the steepest walkable ground
EASY_RISE = math.tan(math.radians(35))   # steeper than it, a step costs more, up to STEEP_COST more at the limit
THIN_RISE = math.tan(math.radians(40))   # a straightened stretch is no steeper than it, or the way it replaces: the
#                                          ground is sampled every LATTICE units, so a margin under the limit
GRID_COST = 0.9         # along a path grid link
NEAR_COST = 1.5         # next to a blocked node
CLIMB_COST = 1.0        # each unit climbed or dropped
STEEP_COST = 2.0
EXPAND_MAX = 400000
ENGINE_CELLS = 4        # engine/aga/src/aw_pathfind.h AW_PF_CELLS_SIDE: an outdoor route covers at most 4 x 4 cells
ENGINE_SEAM = 256.0     # AW_PF_SEAM: two neighbouring cells' grid points this near (flat) are joined
ENGINE_SEAM_Z = 128.0   # AW_PF_SEAM_Z: ... and this near in height
DETOUR_FIRST = 1024.0   # a grid route whose first point lies farther than it from the walker
DETOUR_SHARE = 0.25     # ... and farther than this share of the line is a detour (engine_detour)
SEG_POINT = 'call quests/main/seg_road_point %d %d %d'
NEIGHBOURS = ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1))
DESCEND_REACH = 16      # --descend: a slide or a drop is looked for this many lattice steps along each of the 8 ways
FALL_DAMAGE_MIN = 400.0  # the game's fall damage starts at this drop (Morrowind.esm GMST fFallDamageDistanceMin)


class Ground:
    """The walk's ground on a lattice over BOX (x0, y0, x1, y1, original units): SCENE is traced (floor() and trace()
    as an audit_walkability.Scene answers them, in map units: the original's global units times SCALE; a build's world
    through Baked); LAND(x, y) is the land's height there (original units) or None. Nodes (i, j) are found lazily and
    kept; with LEVELS, (i, j, k) too: the k-th floor above column (i, j)'s first (uppers)."""

    def __init__(self, scene, land, box, step=LATTICE, swim=False, levels=False):
        self.scene, self.land, self.step, self.swim, self.levels_on = scene, land, float(step), swim, levels
        self.ups = {}
        self.x0, self.y0 = math.floor(box[0] / step) * step, math.floor(box[1] / step) * step
        self.nx = int(math.ceil((box[2] - self.x0) / step))
        self.ny = int(math.ceil((box[3] - self.y0) / step))
        self.nodes, self.edges, self.traces = {}, {}, 0
        self.slopes = {}

    def slope_top(self, n):
        """--descend: the box's height (map units) on node N's ground where that is too steep to stand on (slid down):
        node() 'steep', or 'blocked' inside the terrain itself (the hull's ground lies over the master's land there,
        so the first drop starts in it), the first surface met dropping the box from DECK above the land, when that is
        steep; else None. On the v0.0.75-dev11 hull north-west of Red Mountain's crater (about -3000 74700) the
        terrain's hull lies 90 to 140 units over the master's land and is steep there."""
        if n in self.slopes:
            return self.slopes[n]
        got = None
        status, _, ref = self.node(n)
        if status == 'steep' or status == 'blocked' and str(ref).startswith('chunk'):
            x, y = self.at(n)
            land = self.land(x, y)
            if land is not None:
                top = (land + DECK) * SCALE - MINS[2]
                f = self.scene.floor((*self.local(x, y), top), DECK * SCALE + 2 * STEP_HEIGHT + DROP)
                self.traces += 1
                if f['status'] == 'steep' and f.get('height') is not None:
                    got = f['height']
        self.slopes[n] = got
        return got

    @staticmethod
    def local(x, y):
        return x * SCALE, y * SCALE

    def at(self, n):
        return self.x0 + (n[0] + 0.5) * self.step, self.y0 + (n[1] + 0.5) * self.step

    def index(self, x, y):
        return int(math.floor((x - self.x0) / self.step)), int(math.floor((y - self.y0) / self.step))

    def inside(self, n):
        return 0 <= n[0] < self.nx and 0 <= n[1] < self.ny

    def node(self, n):
        """(status, the box's origin z in map units when stood on, the reference of the hull that blocks it):
        status 'supported', 'raised' (where the drop from two steps above the land starts inside a hull, the floor
        found dropping from DECK above it: a stair, a bridge's end; a wall's, a rock's or a roof's top too, which no
        step leads onto from the ground), 'swim' (water swum at its line: a Ground made with SWIM only), 'steep',
        'blocked', 'unsupported', 'water' or 'outside'; a floor above the column's first (i, j, k): uppers."""
        if len(n) == 3:
            return self.uppers(n[:2])[n[2] - 1]
        got = self.nodes.get(n)
        if got is None:
            got = self.nodes[n] = self._floor(n)
        return got

    def _floor(self, n):
        if not self.inside(n):
            return 'outside', None, None
        x, y = self.at(n)
        land = self.land(x, y)
        if land is None:
            return 'unsupported', None, None
        if land < WATER:                       # a deck over the water (a bridge, a dock), else water (swum or not)
            f = self.scene.floor((*self.local(x, y), DECK * SCALE - MINS[2]), DECK * SCALE)
            self.traces += 1
            if f['status'] == 'supported' and f['height'] + MINS[2] >= 0:
                return 'supported', f['height'], None
            if f['status'] == 'blocked':
                return 'blocked', None, f.get('reference')
            if not self.swim:
                return 'water', None, None
            if f['status'] == 'steep' and f.get('height') is not None and f['height'] + MINS[2] >= 0:
                return 'steep', None, None     # a slope out of the water, not swum through
            top = SURFACE * SCALE - MINS[2]    # the box at the water line, swimming
            f = self.scene.floor((*self.local(x, y), top + STEP_HEIGHT), STEP_HEIGHT)
            self.traces += 1
            if f['status'] == 'blocked':
                return 'blocked', None, f.get('reference')
            return 'swim', top, None
        top = land * SCALE - MINS[2] + 2 * STEP_HEIGHT
        f = self.scene.floor((*self.local(x, y), top), 2 * STEP_HEIGHT + DROP)
        self.traces += 1
        if f['status'] == 'blocked':           # inside a hull: a stair, a bridge's end, or a rock, a wall, a house
            hi = self.scene.floor((*self.local(x, y), top + (DECK - 2 * STEP_HEIGHT / SCALE) * SCALE),
                                  (DECK - 2 * STEP_HEIGHT / SCALE) * SCALE)
            self.traces += 1
            if hi['status'] == 'supported' and hi.get('fraction', 0) > 0:
                return 'raised', hi['height'], f.get('reference')
        return f['status'], f['height'] if f['status'] == 'supported' else None, \
            f.get('reference') if f['status'] == 'blocked' else None

    def uppers(self, c):
        """With --levels, the floors over column C above its first (node(C)), lowest first, each ('supported', the
        box's origin z in map units, None): the box dropped from UPPER above the land down to where node(C)'s drop
        starts, and again from below each floor found (stepped down while the start is inside a hull); a floor is kept
        a box's height from node(C)'s and from every other. None over water, outside the box or where no land is."""
        got = self.ups.get(c)
        if got is not None:
            return got
        got = self.ups[c] = []
        status, h0, _ = self.node(c)
        if not self.levels_on or status in ('outside', 'unsupported', 'water', 'swim'):
            return got
        x, y = self.at(c)
        land = self.land(x, y)
        end = land * SCALE - MINS[2] + 2 * STEP_HEIGHT
        z, tall, found = (land + UPPER) * SCALE - MINS[2], MAXS[2] - MINS[2], []
        for _ in range(LEVEL_PROBES):
            if z <= end:
                break
            f = self.scene.floor((*self.local(x, y), z), z - end)
            self.traces += 1
            if f['status'] == 'blocked':
                z -= STEP_HEIGHT
                continue
            if f['status'] == 'unsupported':
                break
            if f['status'] == 'supported' and (h0 is None or abs(f['height'] - h0) >= tall) and \
                    all(abs(f['height'] - h) >= tall for h in found):
                found.append(f['height'])
            z = f['height'] - 0.25
        got.extend(('supported', h, None) for h in sorted(found))
        return got

    def levels(self, c):
        """The nodes of column C: C itself (its first floor) and, with --levels, (i, j, k) for each floor above it."""
        if not self.levels_on:
            return [c]
        return [c] + [(c[0], c[1], k) for k in range(1, len(self.uppers(c)) + 1)]

    def nearest(self, c, h):
        """The node of column C stood on whose height is nearest H (map units), else C."""
        best, got = None, c
        for n in self.levels(c):
            hn = self.node(n)[1]
            if h is not None and hn is not None and self.stood(n) and (best is None or abs(hn - h) < best):
                best, got = abs(hn - h), n
        return got

    def line(self, a, b, to_end=True):
        """line_nodes from node A to node B; with --levels each column's node is the floor nearest the height the
        line comes at (a corner's: the one beside it before it), and with TO_END the last is B itself (edge() then
        says whether the line leads onto it: B's column at another floor is no step)."""
        if not self.levels_on:
            return line_nodes(a, b)
        cols, corners = line_nodes(a[:2], b[:2])
        out, h = [a], self.node(a)[1]
        for c in cols[1:]:
            n = self.nearest(c, h)
            out.append(n)
            h = self.node(n)[1] if self.node(n)[1] is not None else h
        if to_end and b != a:
            if len(out) > 1:
                out[-1] = b
            else:
                out.append(b)
        floors = []
        for c in corners:
            by = next(n for n in out if max(abs(n[0] - c[0]), abs(n[1] - c[1])) == 1)
            floors.append(self.nearest(c, self.node(by)[1]))
        return out, floors

    def stood(self, n):
        return self.node(n)[0] in STOOD

    def near_block(self, n):
        """True when a neighbour of node N is blocked, or raised a step or more above or below it (a wall's top, a
        rock's, a roof: not a stair's next step). A floor above the ground (--levels): when a neighbouring column has
        no floor stood on within a step or the walkable slope of it (its edge, a wall)."""
        h = self.node(n)[1]
        if len(n) == 3:
            for di, dj in NEIGHBOURS:
                lim = max(STEP_HEIGHT, math.hypot(di, dj) * self.step * SCALE * SLOPE_RISE)
                if not any(self.stood(m) and abs(self.node(m)[1] - h) <= lim
                           for m in self.levels((n[0] + di, n[1] + dj))):
                    return True
            return False
        for di, dj in NEIGHBOURS:
            s, hm, _ = self.node((n[0] + di, n[1] + dj))
            if s == 'blocked' or s == 'raised' and (h is None or abs(hm - h) > STEP_HEIGHT):
                return True
        return False

    def feet(self, n):
        """The ground under node N in original units (the box's origin less its half height)."""
        return (self.node(n)[1] + MINS[2]) / SCALE

    def edge(self, a, b):
        """None when the player walks from node A to its neighbour B, else what stops him: a reference number (or a
        chunk's name for the terrain) in the way, in a blocked node or under a raised one too high to step onto,
        'rise', or the status of a node not stood on."""
        key = (a, b) if a < b else (b, a)
        if key not in self.edges:
            self.edges[key] = self._edge(*key)
        return self.edges[key]

    def _edge(self, a, b):
        for n in (a, b):
            status, _, blocker = self.node(n)
            if status not in STOOD:
                return blocker if blocker is not None else status
        ha, hb = self.node(a)[1], self.node(b)[1]
        run = math.hypot(a[0] - b[0], a[1] - b[1]) * self.step * SCALE
        if abs(hb - ha) > max(STEP_HEIGHT, run * SLOPE_RISE) + 1e-6:
            status, _, blocker = self.node(b if hb > ha else a)
            return blocker if status == 'raised' and blocker is not None else 'rise'   # the hull it stands on
        low, high = (a, b) if ha <= hb else (b, a)
        z = max(ha, hb) + 0.125
        pl, ph = self.local(*self.at(low)), self.local(*self.at(high))
        for s, e in (((*pl, min(ha, hb) + 0.125), (*pl, z)), ((*pl, z), (*ph, z))):
            if s == e:
                continue
            self.traces += 1
            hit = self.scene.trace(s, e)
            if hit:
                return hit.get('reference', 'solid')
        return None

    def reaches(self, n, goal, goal_ref):
        """True when the straight walk from node N toward GOAL (x y) is stopped by nothing but the reference GOAL_REF
        (or reaches it)."""
        if not self.stood(n):
            return False
        line, corners = self.line(n, self.index(*goal), to_end=False)
        for p, q in zip(line, line[1:]):
            why = self.edge(p, q)
            if why is not None:
                return why == goal_ref
        return True


def line_nodes(a, b):
    """(the nodes a straight line from node A's centre to node B's centre crosses, each a side neighbour of the one
    before; the nodes it touches at a corner only, which must be stood on too)."""
    (i, j), (i1, j1) = a, b
    si, sj = (i1 > i) - (i1 < i), (j1 > j) - (j1 < j)
    ni, nj = abs(i1 - i), abs(j1 - j)
    out, corners, ki, kj = [a], [], 0, 0
    while ki < ni or kj < nj:
        ti, tj = (1 + 2 * ki) * nj, (1 + 2 * kj) * ni          # the crossings, scaled by 2 ni nj
        if kj == nj or (ki < ni and ti < tj):
            i, ki = i + si, ki + 1
        elif ki == ni or tj < ti:
            j, kj = j + sj, kj + 1
        else:                                                  # through a corner: both sides
            corners.append((i, j + sj))
            i, ki = i + si, ki + 1
            out.append((i, j))
            j, kj = j + sj, kj + 1
        out.append((i, j))
    return out, corners


class Plan:
    """A walk planned over GROUND from START to GOAL (x y, original units); GOAL_REF the reference walked to at the
    end (None: a point); GRID: the nodes on a path grid link, or {column: the links' heights over it, original units}
    (on_grid); START_Z, GOAL_Z: the ends' heights (original units), whose floors are taken (--levels)."""

    def __init__(self, ground, start, goal, goal_ref=None, grid=(), escape=ESCAPE, start_radius=None, start_z=None,
                 goal_z=None, descend=0.0):
        self.g, self.start, self.goal, self.goal_ref = ground, start, goal, goal_ref
        self.grid, self.escape = grid if isinstance(grid, dict) else set(grid), escape
        self.start_radius = start_radius or escape
        self.start_z, self.goal_z, self.goals = start_z, goal_z, None
        self.expanded, self.why = 0, ''
        # --descend (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, rung 77): the most height (original units) one slide or drop
        # may lose; 0, none. {(top node, bottom node): (height lost, steep nodes slid over)} of the way's descents
        self.descend, self.descents = descend, {}

    def descents_from(self, n):
        """[(node, height lost, steep nodes slid over)]: where the player goes DOWN from node N (ground, stood on) by
        what he could not walk up, with --descend: along each of the eight ways, over at most DESCEND_REACH - 1 nodes
        too steep to stand on (Ground.slope_top), each no higher than the one before it by more than a step (he slides
        down them; a rock or a hump that rises across the slope ends the way there), the first node stood on, no
        higher than the last slid over by more than a step and lower than N by at most self.descend, when the step to
        it is no ordinary one (Ground.edge) and nothing stands in the way at N's height (a trace from N's box to over
        it). Never up: the search takes no such step the other way. MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: on the
        v0.0.75-dev11 hull the walk from the Ghostgate Shrine reaches Citadel Vemynal only so: north-west of the
        crater (about -3000 74700, cell -1,9) the valley from the south ends over a band of steep ground above the
        valley north of it, the citadel's, walked up from neither side (planned in stretches for rung 77, the
        stretch from -16 71664 and every target round -1408 73216: no way within the lattice)."""
        g, out = self.g, []
        if not self.descend or len(n) != 2 or not g.stood(n):
            return out
        hn = g.node(n)[1]
        for di, dj in NEIGHBOURS:
            slid, h = 0, hn
            for k in range(1, DESCEND_REACH + 1):
                m = (n[0] + k * di, n[1] + k * dj)
                if not g.inside(m):
                    break
                status = g.node(m)[0]
                if status in STOOD:
                    hm = g.node(m)[1]
                    lost = (hn - hm) / SCALE
                    if status != 'swim' and (k > 1 or g.edge(n, m) is not None) and 0 < lost <= self.descend \
                            and hm <= h + STEP_HEIGHT:
                        z = hn + 0.125
                        g.traces += 1
                        if not g.scene.trace((*g.local(*g.at(n)), z), (*g.local(*g.at(m)), z)):
                            out.append((m, lost, slid))
                    break
                top = g.slope_top(m)
                if top is None or top > h + STEP_HEIGHT:
                    break
                slid, h = slid + 1, top
        return out

    def on_grid(self, m):
        """True when node M lies on a path grid link: in GRID's nodes, or (heights given) M's column has a link over
        it and M is the floor of that column stood on nearest one of the links' heights."""
        if not isinstance(self.grid, dict):
            return m in self.grid
        zs = self.grid.get(m[:2])
        floors = [n for n in self.g.levels(m[:2]) if self.g.stood(n)] if zs else []
        return bool(floors) and min(floors, key=lambda n: min(abs(self.g.feet(n) - z) for z in zs)) == m

    def near_end(self, n):
        x, y = self.g.at(n)
        return math.hypot(x - self.start[0], y - self.start[1]) <= self.escape or \
            math.hypot(x - self.goal[0], y - self.goal[1]) <= self.escape

    def _around(self, point, radius, z=None):
        """[(node stood on within RADIUS of POINT, its distance)]; with Z (original units) only those whose ground
        lies at most END_RISE farther from it than the nearest's."""
        g, got = self.g, []
        lo, hi = g.index(point[0] - radius, point[1] - radius), g.index(point[0] + radius, point[1] + radius)
        for i in range(lo[0], hi[0] + 1):
            for j in range(lo[1], hi[1] + 1):
                x, y = g.at((i, j))
                if math.hypot(x - point[0], y - point[1]) <= radius and g.inside((i, j)):
                    got += [(n, math.hypot(x - point[0], y - point[1])) for n in g.levels((i, j)) if g.stood(n)]
        if z is not None and got:
            near = min(abs(g.feet(n) - z) for n, _ in got)
            got = [(n, d) for n, d in got if abs(g.feet(n) - z) <= near + END_RISE]
        return got

    def is_goal(self, n):
        if self.goal_z is not None:
            if self.goals is None:
                self.goals = {m for m, _ in self._around(
                    self.goal, self.g.step if self.goal_ref is None else self.escape, self.goal_z)}
            if n not in self.goals:
                return False
        x, y = self.g.at(n)
        d = math.hypot(x - self.goal[0], y - self.goal[1])
        if self.goal_ref is None:
            return d <= self.g.step and self.g.stood(n)
        return d <= self.escape and self.g.reaches(n, self.goal, self.goal_ref)

    def way(self, limit=EXPAND_MAX):
        """The nodes of the cheapest way, or None (self.why says why)."""
        g = self.g
        heap, best, back, done, seq = [], {}, {}, set(), 0
        for n, d in self._around(self.start, self.start_radius, self.start_z):
            best[n] = d
            heapq.heappush(heap, (d + self._h(n), seq, n))
            seq += 1
        if not heap:
            self.why = 'no ground stood on within %d of the start' % self.start_radius
            return None
        while heap:
            _, _, n = heapq.heappop(heap)
            if n in done:
                continue
            done.add(n)
            self.expanded += 1
            if self.is_goal(n):
                nodes = [n]
                while nodes[-1] in back:
                    nodes.append(back[nodes[-1]])
                return nodes[::-1]
            if self.expanded > limit:
                break
            for di, dj in NEIGHBOURS:
                for m in g.levels((n[0] + di, n[1] + dj)):
                    if m in done or g.edge(n, m) is not None:
                        continue
                    if di and dj and not self.open(n, m, near=False):
                        continue                               # no corner cut: the side steps a straight line takes
                    factor = SWIM_COST if g.node(m)[0] == 'swim' else GRID_COST if self.on_grid(m) else \
                        NEAR_COST if g.near_block(m) else 1.0
                    run, rise = math.hypot(di, dj) * g.step, abs(g.node(m)[1] - g.node(n)[1]) / SCALE
                    factor += STEEP_COST * min(1.0, max(0.0, rise / run - EASY_RISE) / (SLOPE_RISE - EASY_RISE))
                    cost = best[n] + factor * run + CLIMB_COST * rise
                    if cost < best.get(m, math.inf):
                        best[m], back[m] = cost, n
                        heapq.heappush(heap, (cost + self._h(m), seq, m))
                        seq += 1
            for m, lost, slid in self.descents_from(n):     # --descend: down what is not walked up, one way
                if m in done:
                    continue
                run = math.hypot(m[0] - n[0], m[1] - n[1]) * g.step
                cost = best[n] + (1.0 + STEEP_COST) * run + CLIMB_COST * lost
                if cost < best.get(m, math.inf):
                    best[m], back[m] = cost, n
                    self.descents[(n, m)] = (lost, slid)
                    heapq.heappush(heap, (cost + self._h(m), seq, m))
                    seq += 1
        self.why = 'no way within the lattice (%d nodes tried%s); a larger --margin or a point between' % (
            self.expanded, ', the limit' if self.expanded > limit else '')
        return None

    def _h(self, n):
        x, y = self.g.at(n)
        return GRID_COST * max(0.0, math.hypot(self.goal[0] - x, self.goal[1] - y) - self.escape)

    def open(self, a, b, along=(), near=True, rise=None):
        """True when the straight line from node A to node B is walked: every node on it stood on, every step on it
        leads on, no step steeper than RISE (rise per run) when given, and (NEAR) no node on it next to a blocked one
        unless it is on ALONG (the way) or near an end."""
        g = self.g
        nodes, corners = g.line(a, b)
        if any(not g.stood(c) for c in corners):
            return False
        for p, q in zip(nodes, nodes[1:]):
            if g.edge(p, q) is not None:
                return False
        if rise is not None and self.line_steepest(nodes) > rise + 1e-9:
            return False
        return not near or all(n in along or self.near_end(n) or not g.near_block(n) for n in nodes)

    def steepest(self, nodes):
        """The steepest step between neighbouring NODES (a way) stood on, as rise per run."""
        g, out = self.g, 0.0
        for p, q in zip(nodes, nodes[1:]):
            hp, hq = g.node(p)[1], g.node(q)[1]
            if hp is not None and hq is not None:
                out = max(out, abs(hq - hp) / (math.hypot(q[0] - p[0], q[1] - p[1]) * g.step * SCALE))
        return out

    def line_steepest(self, nodes):
        """The steepest slope along the straight line through NODES (line_nodes: side steps), as rise per run, each
        rise taken over at least one lattice step ALONG the line, as the walk goes: a diagonal over a ramp is as
        steep as the walk up it, not as its staircase of side steps."""
        g, a, b = self.g, nodes[0], nodes[-1]
        d = math.hypot(b[0] - a[0], b[1] - a[1])
        if d == 0:
            return 0.0
        ux, uy = (b[0] - a[0]) / d, (b[1] - a[1]) / d
        at = [((n[0] - a[0]) * ux + (n[1] - a[1]) * uy, g.node(n)[1]) for n in nodes if g.node(n)[1] is not None]
        out, j = 0.0, 0
        for i, (t, h) in enumerate(at):
            j = max(j, i + 1)
            while j < len(at) and at[j][0] - t < 1.0 - 1e-9:
                j += 1
            if j < len(at):
                out = max(out, abs(at[j][1] - h) / ((at[j][0] - t) * g.step * SCALE))
        return out

    def thin(self, nodes, segment=SEGMENT):
        """The way's turning points: from each kept node the farthest node of the way whose straight line is walked
        (open), at most SEGMENT away and no steeper than the way it replaces or THIN_RISE; the next node when none.
        Then a point a SHORT stretch from the one before is dropped where the line past it is walked as steep at most
        and runs next to no more blocked nodes than the two stretches it replaces (a lattice step round a rock)."""
        along, out, k = set(nodes), [nodes[0]], 0
        while k < len(nodes) - 1:
            j, way = k + 1, self.steepest(nodes[k:k + 2])
            while j + 1 < len(nodes) and \
                    math.hypot(nodes[j + 1][0] - nodes[k][0], nodes[j + 1][1] - nodes[k][1]) * self.g.step <= segment:
                way = max(way, self.steepest(nodes[j:j + 2]))
                if not self.open(nodes[k], nodes[j + 1], along, rise=max(THIN_RISE, way)):
                    break
                j += 1
            out.append(nodes[j])
            k = j
        k = 1
        while k < len(out) - 1:
            a, b, c = out[k - 1], out[k], out[k + 1]
            rise = max(THIN_RISE, self.line_steepest(self.g.line(a, b)[0]), self.line_steepest(self.g.line(b, c)[0]))
            if math.hypot(b[0] - a[0], b[1] - a[1]) * self.g.step < SHORT and \
                    math.hypot(c[0] - a[0], c[1] - a[1]) * self.g.step <= segment and \
                    self.open(a, c, near=False, rise=rise) \
                    and self._beside(a, c) <= self._beside(a, b) + self._beside(b, c):
                del out[k]
            else:
                k += 1
        return out

    def _beside(self, a, b):
        """The nodes of the line from A to B next to a blocked node, not near an end."""
        return sum(1 for n in self.g.line(a, b)[0] if not self.near_end(n) and self.g.near_block(n))

    def judge(self, nodes):
        """Per stretch between NODES: (length, steepest step or slope in degrees, steps that do not lead on and
        corners not stood on, nodes next to a blocked one, the units swum; the stops and the nodes next to a blocked
        one not counted near an end)."""
        g, out = self.g, []
        for a, b in zip(nodes, nodes[1:]):
            line, corners = g.line(a, b)
            stops = sum(not g.stood(c) and not self.near_end(c) for c in corners)
            for p, q in zip(line, line[1:]):
                if g.edge(p, q) is not None:
                    stops += not (self.near_end(p) and self.near_end(q))
            if (a, b) in self.descents:       # a slide or a drop of the way (--descend): no stop, named apart
                stops = 0
            steep = math.degrees(math.atan(self.line_steepest(line)))
            near = sum(1 for n in line if not self.near_end(n) and g.near_block(n))
            length = math.hypot(b[0] - a[0], b[1] - a[1]) * g.step
            swum = length * sum(1 for n in line if g.node(n)[0] == 'swim') / len(line)
            out.append((length, steep, stops, near, swum))
        return out


def swim_notes(ground, kept, rows, creatures, near=SWIM_NEAR):
    """{index of the stretch's end in KEPT: the line naming its swim} for each stretch of ROWS (Plan.judge) that
    swims: its length in the water, from and to where, and the creatures of CREATURES ({ref: (id, (x, y, z), kind)},
    read_master) placed within NEAR of it, or that none is."""
    out = {}
    for k, r in enumerate(rows):
        if r[4] <= 0:
            continue
        a, b = ground.at(kept[k]), ground.at(kept[k + 1])
        wet = [ground.at(n) for n in ground.line(kept[k], kept[k + 1])[0] if ground.node(n)[0] == 'swim']
        names = sorted('%s %s %d at %.0f %.0f %.0f' % (kind, cid, ref, *pos)
                       for ref, (cid, pos, kind) in creatures.items() if seg_dist(pos[:2], a, b) <= near)
        out[k + 1] = 'SWIM %.0f units of this stretch in the water, from %.0f %.0f to %.0f %.0f; %s within %d of ' \
            'it in the master%s' % (r[4], *wet[0], *wet[-1], 'creatures' if names else 'no creature placed', near,
                              ': ' + '; '.join(names) if names else '')
    return out


def descent_notes(plan, kept):
    """{index of the stretch's end in KEPT: the line naming its descent} for each stretch of KEPT that is a slide or a
    drop of the way (--descend, Plan.descents): the height lost, over how far, the steep nodes slid over, from and to
    where, and the game's fall damage line it stays under."""
    g, out = plan.g, {}
    for k, (a, b) in enumerate(zip(kept, kept[1:])):
        if (a, b) not in plan.descents:
            continue
        lost, slid = plan.descents[(a, b)]
        out[k + 1] = 'DESCENT %.0f units down over %.0f units, %s, from %.0f %.0f %.0f to %.0f %.0f %.0f; not walked ' \
            'up, so the way is one way; under the %.0f units a fall starts to hurt at' % (
                lost, math.hypot(b[0] - a[0], b[1] - a[1]) * g.step,
                'slid down %d lattice cells of ground too steep to stand on' % slid if slid else 'dropped off a ledge',
                *g.at(a), g.feet(a), *g.at(b), g.feet(b), FALL_DAMAGE_MIN)
    return out


def dry_first(planned, swim):
    """(ground, plan, nodes, what it says): PLANNED(swim) gives (ground, plan, its way or None); the dry way first,
    one that swims only when SWIM is asked and no dry way exists."""
    ground, plan, nodes = planned(False)
    if nodes is not None or not swim:
        return ground, plan, nodes, '--swim: not needed, a dry way exists' if swim and nodes is not None else ''
    why = plan.why
    ground, plan, nodes = planned(True)
    return ground, plan, nodes, 'no dry way (%s); planned one that swims' % why


# ---------------------------------------------------------------------- the engine's own choice of route (GOTO-AVOIDANCE-
# ONE-SIDE-ONLY-75): a `dbg goto point ... path` walks straight or along the path grids by aw_pathfind_rules.c's rules,
# whatever this plan's line was; a stretch the engine would leave for a grid far off its line is cut shorter here
def engine_route(grids, a, b):
    """The route engine/aga/src/aw_pathfind.c plans for a walk from A to B (original global x, y, z) over GRIDS
    ({cell: ([global points], [[links]]}, read_master's GRIDS_OUT): the grids of the rectangle of cells from A's to
    B's (AW_RouteCellRows; wider or taller than ENGINE_CELLS cells: 'window', walked a window at a time), joined at
    their seams (AW_RouteSeams: points within ENGINE_SEAM flat and ENGINE_SEAM_Z high across a shared side, both ways),
    the start at the point nearest A (AW_RouteNearest), the cheapest ways from it (AW_RouteSearch), the end at the
    reached point nearest B (AW_RouteNearestReached), then AW_RouteStraightRule: straight when the line is shorter
    than the way to the first point or from the last. Distances in three dimensions, as the engine's dist2.
    (kind 'straight', 'grid' or 'window', the route's length, the way to its first point, its grid points)."""
    line = math.dist(a, b)
    (cx, cy), (gx, gy) = [(math.floor(p[0] / CELL), math.floor(p[1] / CELL)) for p in (a, b)]
    x0, x1, y0, y1 = min(cx, gx), max(cx, gx), min(cy, gy), max(cy, gy)
    if x1 - x0 >= ENGINE_CELLS or y1 - y0 >= ENGINE_CELLS:
        return 'window', line, 0.0, 0
    pts, adj, base = [], [], {}
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            if (x, y) in grids:
                base[(x, y)] = len(pts)
                own, links = grids[(x, y)]
                pts += own
                adj += [[base[(x, y)] + t for t in to] for to in links]
    if not pts:
        return 'straight', line, 0.0, 0
    for (ax, ay), ba in base.items():
        for (bx, by), bb in base.items():
            if abs(ax - bx) + abs(ay - by) != 1:
                continue
            axis = 0 if ax != bx else 1
            border = max((ax, ay)[axis], (bx, by)[axis]) * CELL
            for i, p in enumerate(grids[(ax, ay)][0]):
                if abs(p[axis] - border) > ENGINE_SEAM:
                    continue
                for j, q in enumerate(grids[(bx, by)][0]):
                    if abs(q[axis] - border) <= ENGINE_SEAM and math.hypot(p[0] - q[0], p[1] - q[1]) <= ENGINE_SEAM \
                            and abs(p[2] - q[2]) <= ENGINE_SEAM_Z:
                        adj[ba + i].append(bb + j)
    start = min(range(len(pts)), key=lambda i: (math.dist(pts[i], a), i))
    cost, back, heap = {start: 0.0}, {start: None}, [(0.0, start)]
    while heap:
        c, u = heapq.heappop(heap)
        if c > cost[u]:
            continue
        for v in adj[u]:
            nc = c + math.dist(pts[u], pts[v])
            if nc < cost.get(v, math.inf):
                cost[v], back[v] = nc, u
                heapq.heappush(heap, (nc, v))
    end = min(cost, key=lambda i: (math.dist(pts[i], b), i))
    first, last = math.dist(pts[start], a), math.dist(pts[end], b)
    if line < first or line < last:
        return 'straight', line, first, 0
    n, u = 0, end
    while u is not None:
        n, u = n + 1, back[u]
    return 'grid', first + cost[end] + last, first, n


def engine_detour(grids, a, b):
    """None, or the words for the detour the engine walks from A to B: a grid route whose first point lies more than
    DETOUR_FIRST away and more than DETOUR_SHARE of the line (rung 1's leg 5 on v0.0.75-dev11: from the signpost west
    of Pelagiad, cell -1,-7, 5699 units to the next, the grid's first point 3537 away to the east, by the town, and
    from its last 4280 back west: 7883 units where the line is 5699)."""
    kind, length, first, n = engine_route(grids, a, b)
    line = math.dist(a, b)
    if kind == 'grid' and first > DETOUR_FIRST and first > DETOUR_SHARE * line:
        return 'the engine would walk %.0f units by %d grid points where the line is %.0f, its first point %.0f ' \
               'away' % (length, n, line, first)
    return None


def engine_split(plan, kept, grids, along=(), limit=64):
    """KEPT with a point added on each stretch the engine would leave for a far grid (engine_detour), until none would:
    the walked node of the stretch's straight line nearest its middle from which both halves are walked (Plan.open, no
    steeper than THIN_RISE or the stretch), so the engine walks each half straight. (the points, the stretches cut,
    the words of each detour left: a stretch no point of whose line splits it)."""
    g, out, cut, left, k = plan.g, list(kept), 0, [], 0

    def at(n):
        return (*g.at(n), g.feet(n))
    while k < len(out) - 1 and cut < limit:
        a, b = out[k], out[k + 1]
        why = engine_detour(grids, at(a), at(b))
        if why is None:
            k += 1
            continue
        line = g.line(a, b)[0]
        rise = max(THIN_RISE, plan.line_steepest(line))
        mid = len(line) // 2
        order = sorted(range(1, len(line) - 1), key=lambda i: abs(i - mid))
        m = next((line[i] for i in order if g.stood(line[i]) and plan.open(a, line[i], along, rise=rise) and
                  plan.open(line[i], b, along, rise=rise)), None)
        if m is None:
            left.append('%.0f %.0f to %.0f %.0f: %s' % (*g.at(a), *g.at(b), why))
            k += 1
            continue
        out.insert(k + 1, m)
        cut += 1
    return out, cut, left


def seg_dist(p, a, b):
    """The distance on the level from P to the segment A B."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def macro_lines(points, place=None, notes=None):
    """The macro's lines for POINTS (x, y, z): a `#% place:` line each (PLACE(point) its words; none without PLACE)
    and the calls of quests/main/seg_road_point, each after a comment line of NOTES ({index in POINTS: text}: a swim
    to that point)."""
    heads = ['#% place: ' + place(p) for p in points] if place else []
    calls = []
    for k, p in enumerate(points):
        if notes and k in notes:
            calls += ['# ' + t for t in textwrap.wrap(notes[k], 116, break_on_hyphens=False)]
        calls.append(SEG_POINT % (round(p[0]), round(p[1]), round(p[2])))
    return heads + calls


# ---------------------------------------------------------------------------------------------------- the master
class MasterLand:
    """The master's LAND heights, {(cell x, cell y): 65 x 65 rows, [y][x]}; called with (x, y): the height there,
    bilinear between the vertices, or None."""

    def __init__(self, cells):
        self.cells = cells

    def corner(self, ix, iy):
        cx, cy = ix // 64, iy // 64
        rows = self.cells.get((cx, cy))
        return None if rows is None else rows[iy - cy * 64][ix - cx * 64]

    def __call__(self, x, y):
        u, v = x / SQUARE, y / SQUARE
        i, j = math.floor(u), math.floor(v)
        a, b = u - i, v - j
        h = (self.corner(i, j), self.corner(i + 1, j), self.corner(i, j + 1), self.corner(i + 1, j + 1))
        if None in h:
            return None
        return h[0] * (1 - a) * (1 - b) + h[1] * a * (1 - b) + h[2] * (1 - a) * b + h[3] * a * b


def read_master(data_files, box, refs=(), grids_out=None):
    """(MasterLand, [(global x y z, global x y z)] path grid links, {cell: region name}, {ref: position}, {ref: (object
    id, position, 'creature' or 'leveled creature')}) of the exterior cells over BOX (and one round it): the last the
    creatures placed there (CREA records and leveled creature lists, LEVC); the positions of the references REFS
    wherever they stand outdoors. The selected masters are read (mwad.masters.master_bytes: the base game alone unless
    AMIWIND_MASTERS names the expansions too, as the build that made the world). GRIDS_OUT, a dict when given, gets
    each of those cells' grids as the engine reads them, {cell: ([global (x, y, z)], [[the points each links to]])}
    (engine_route)."""
    from mwad.audit import cell_data, decode_heights, records, subrecords
    from mwad.masters import master_bytes
    want = {(cx, cy) for cx in range(math.floor(box[0] / CELL) - 1, math.floor(box[2] / CELL) + 2)
            for cy in range(math.floor(box[1] / CELL) - 1, math.floor(box[3] / CELL) + 2)}
    lands, regions, cell_region, grids, places, kinds, placed = {}, {}, {}, {}, {}, {}, []
    for tag, flags, payload in records(master_bytes(data_files)):
        if tag in ('CREA', 'LEVC'):
            f = dict(subrecords(payload))
            kinds[f.get('NAME', b'').rstrip(b'\0').decode('latin-1').lower()] = \
                'creature' if tag == 'CREA' else 'leveled creature'
        elif tag == 'REGN':
            f = dict(subrecords(payload))
            regions[f.get('NAME', b'').rstrip(b'\0').decode('latin-1').lower()] = \
                f.get('FNAM', b'').rstrip(b'\0').decode('latin-1')
        elif tag == 'LAND':
            f = dict(subrecords(payload))
            if len(f.get('INTV', b'')) == 8 and len(f.get('VHGT', b'')) == 4232:
                key = struct.unpack('<ii', f['INTV'])
                if key in want:
                    lands[key] = decode_heights(f['VHGT'])
        elif tag == 'CELL':
            c = cell_data(list(subrecords(payload)))
            if c['flags'] & 1:
                continue
            if (c['x'], c['y']) in want:
                cell_region[c['x'], c['y']] = c['region']
                placed += [r for r in c['refs'] if 'position' in r and not r.get('deleted')]
            for r in c['refs']:
                if r['number'] in refs and 'position' in r and not r.get('deleted'):
                    places[r['number']] = r['position']
        elif tag == 'PGRD':
            f = dict(subrecords(payload))
            key = struct.unpack('<ii', f.get('DATA', b'\0' * 8)[:8])
            if key in want and (key != (0, 0) or not f.get('NAME', b'').rstrip(b'\0')):   # a room's grid: 0 0, named
                grids[key] = (f.get('PGRP', b''), f.get('PGRC', b''))
    links = []
    for (gx, gy), (pts, conns) in sorted(grids.items()):
        points = [struct.unpack_from('<iii', pts, k * 16) for k in range(len(pts) // 16)]
        to = struct.unpack('<%dI' % (len(conns) // 4), conns)
        at, each = 0, []
        for k, p in enumerate(points):
            n = pts[k * 16 + 13]
            each.append([m for m in to[at:at + n] if m < len(points)])
            for m in each[-1]:
                links.append(((gx * CELL + p[0], gy * CELL + p[1], p[2]),
                              (gx * CELL + points[m][0], gy * CELL + points[m][1], points[m][2])))
            at += n
        if grids_out is not None and points:
            grids_out[(gx, gy)] = ([(gx * CELL + p[0], gy * CELL + p[1], float(p[2])) for p in points], each)
    names = {k: regions.get(v.lower(), v) for k, v in cell_region.items()}
    creatures = {r['number']: (r.get('id', ''), tuple(r['position']), kinds[r.get('id', '').lower()])
                 for r in placed if r.get('id', '').lower() in kinds}
    return MasterLand(lands), links, names, places, creatures


# ---------------------------------------------------------------------------------------------------- the build
def world_folder(path):
    """The CHIM world folder chim.validate.load_frame reads (the one holding chim/world.cwi) for PATH: that folder,
    its chim folder or a build run folder (its chim-world)."""
    path = Path(path)
    for cand in (path, path.parent, path / 'chim-world'):
        if (cand / 'chim' / 'world.cwi').is_file():
            return cand
    raise SystemExit('walk_route.py: no CHIM world (chim/world.cwi) at %s' % path)


class Baked:
    """The standing hull of the CHIM world WORLD (world_folder), traced in map units (the original's global units times
    SCALE): each place in the frame of the nearest frame cell whose ground holds it with EDGE map units to spare (the
    frames overlap), the frame's own standing hull (chim.collision.FrameScene of chim.validate.load_frame), at most
    KEEP frames held at once."""
    EDGE = 256.0

    def __init__(self, world, keep=6):
        from chim import format as F
        from chim import placed, placement_light, reach, room_records, terc, thgt  # noqa: F401  (the format versions)
        from chim.validate import _world_file
        self.F, self.world, self.keep = F, Path(world), keep
        self.root = self.world / 'chim'
        self._file = _world_file
        files = F.read_index(_world_file(self.root, 'world.cwi'))[1]
        self.frames = [(tuple(f['cell']), f['path']) for f in files if f['kind'] == b'FRAM']
        self.heads, self.by_cell, self.held, self.used = {}, {}, {}, []

    def _head(self, k):
        if k not in self.heads:
            self.heads[k] = self.F.read_frame(self._file(self.root, self.frames[k][1]))[0]
        return self.heads[k]

    def _holds(self, k, cell):
        """True when frame K's ground holds the whole exterior CELL with EDGE to spare."""
        f = self._head(k)
        (lx, ly), g, (cx, cy) = f['low'], f['grain'], f['centre']
        u0, v0 = (cell[0] * CELL - cx) * SCALE, (cell[1] * CELL - cy) * SCALE
        u1, v1 = u0 + CELL * SCALE, v0 + CELL * SCALE
        return lx + self.EDGE <= u0 and u1 <= lx + f['nx'] * g - self.EDGE and \
            ly + self.EDGE <= v0 and v1 <= ly + f['ny'] * g - self.EDGE

    def frame(self, x, y):
        """The frame index for the map-unit place (x, y): of the frame whose ground holds its exterior cell, the
        nearest frame cell first. Every frame is asked, not only the nearest few: a big frame's cell can lie far from
        cells its ground holds (cell 1,-9 lies inside the Vivec frame 4,-12, whose ground spans cells 0.62 to 7.38
        and -14.38 to -7.62, 4.24 cells from its centre, outside the 25 nearest that were asked before:
        WALK-ROUTE-FRAME-LOOKUP-NEAREST-25-75). A frame's head is read only when the frames nearer have not held it."""
        cell = (math.floor(x / SCALE / CELL), math.floor(y / SCALE / CELL))
        if cell not in self.by_cell:
            order = sorted(range(len(self.frames)), key=lambda k: (self.frames[k][0][0] - cell[0]) ** 2 +
                           (self.frames[k][0][1] - cell[1]) ** 2)
            self.by_cell[cell] = next((k for k in order if self._holds(k, cell)), None)
        k = self.by_cell[cell]
        if k is None:
            raise SystemExit('walk_route.py: no frame of %s holds cell %d,%d' % (self.world, *cell))
        return k

    def scene(self, k):
        """(FrameScene, its centre in map units) of frame K."""
        if k not in self.held:
            from chim.collision import FrameScene
            from chim.validate import load_frame
            while len(self.held) >= self.keep:
                self.held.pop(self.used.pop(0))
            row, models = load_frame(self.world, k)
            c = self._head(k)['centre']
            self.held[k] = (FrameScene({'frames': [row], 'models': models}, 0), (c[0] * SCALE, c[1] * SCALE))
        if k in self.used:
            self.used.remove(k)
        self.used.append(k)
        return self.held[k]

    def floor(self, point, drop):
        scene, (cx, cy) = self.scene(self.frame(point[0], point[1]))
        return scene.floor((point[0] - cx, point[1] - cy, point[2]), drop)

    def trace(self, start, end):
        scene, (cx, cy) = self.scene(self.frame(start[0], start[1]))
        return scene.trace((start[0] - cx, start[1] - cy, start[2]), (end[0] - cx, end[1] - cy, end[2]))

    def names(self):
        """The paths of the frames read."""
        return sorted({self.frames[k][1] for k in self.by_cell.values() if k is not None})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--data-files', type=Path, required=True)
    ap.add_argument('--world', type=Path, required=True)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument('--from', dest='start', nargs='+', type=float, metavar='X Y [Z]')
    src.add_argument('--from-ref', type=int)
    dst = ap.add_mutually_exclusive_group(required=True)
    dst.add_argument('--to', dest='goal', nargs='+', type=float, metavar='X Y [Z]')
    dst.add_argument('--to-ref', type=int)
    ap.add_argument('--lattice', type=float, default=LATTICE)
    ap.add_argument('--margin', type=float, default=MARGIN)
    ap.add_argument('--segment', type=float, default=SEGMENT)
    ap.add_argument('--macro', action='store_true')
    ap.add_argument('--compare', nargs='+', type=float, metavar='XY')
    ap.add_argument('--swim', action='store_true', help='when no dry way exists (no bridge or dock over the water), '
                    'plan one that swims, as little as it can, each swim named with its length and the creatures '
                    'placed near it')
    ap.add_argument('--levels', action='store_true', help='walk floors above the ground too (a ramp, a deck or a '
                    'balcony over the land), the ends at the floors nearest their heights; on when --from or --to '
                    'gives a Z')
    ap.add_argument('--descend', type=float, default=0.0, metavar='UNITS',
                    help='go down what is not walked up as well, one way: ground too steep to stand on slid down, a '
                    'ledge dropped off, at most UNITS lost in one (original units; a fall hurts from %d, the master\'s '
                    'fFallDamageDistanceMin), each named with a DESCENT line' % FALL_DAMAGE_MIN)
    a = ap.parse_args(argv)
    if a.descend < 0 or a.descend >= FALL_DAMAGE_MIN:
        ap.error('--descend takes 0 (none) up to under %d, where a fall starts to hurt' % FALL_DAMAGE_MIN)
    for name, v in (('--from', a.start), ('--to', a.goal)):
        if v is not None and len(v) not in (2, 3):
            ap.error('%s takes X Y or X Y Z' % name)
    zs = [v[2] for v in (a.start, a.goal) if v is not None and len(v) == 3]
    levels = a.levels or bool(zs)
    if zs and not a.levels:
        print('walk_route.py: --levels, an end given with its Z')
    from mwad.paths import resolve_data_files
    data = resolve_data_files(a.data_files)
    refs, places = {r for r in (a.from_ref, a.to_ref) if r}, {}
    if refs:
        places = read_master(data, (0, 0, 0, 0), refs)[3]
        if refs - set(places):
            raise SystemExit('walk_route.py: reference %s stands in no exterior cell of the master' %
                             sorted(refs - set(places)))
    start = tuple(a.start[:2]) if a.start else tuple(places[a.from_ref][:2])
    goal = tuple(a.goal[:2]) if a.goal else tuple(places[a.to_ref][:2])

    def height(v, ref):
        if not levels:
            return None
        return v[2] if v is not None and len(v) == 3 else places[ref][2] if ref else None
    start_z, goal_z = height(a.start, a.from_ref), height(a.goal, a.to_ref)
    hand = [(a.compare[i], a.compare[i + 1]) for i in range(0, len(a.compare or ()) - 1, 2)]
    xs, ys = [p[0] for p in [start, goal] + hand], [p[1] for p in [start, goal] + hand]
    box = (min(xs) - a.margin, min(ys) - a.margin, max(xs) + a.margin, max(ys) + a.margin)
    grids = {}
    land, links, region, _, creatures = read_master(data, box, grids_out=grids)
    world = world_folder(a.world)
    baked = Baked(world)

    def planned(swim):
        ground = Ground(baked, land, box, a.lattice, swim=swim, levels=levels)
        grid = {} if levels else set()
        for p, q in links:
            i, j = ground.index(*p[:2]), ground.index(*q[:2])
            if ground.inside(i) and ground.inside(j):
                cols = line_nodes(i, j)[0]
                if not levels:
                    grid.update(cols)
                    continue
                for k, c in enumerate(cols):
                    grid.setdefault(c, []).append(p[2] + (q[2] - p[2]) * k / max(1, len(cols) - 1))
        plan = Plan(ground, start, goal, a.to_ref, grid, start_radius=2 * a.lattice if a.start else ESCAPE,
                    start_z=start_z, goal_z=goal_z, descend=a.descend)
        return ground, plan, plan.way()
    ground, plan, nodes, said = dry_first(planned, a.swim)
    if said:
        print('walk_route.py: ' + said)
    if nodes is None:
        print('walk_route.py: %s%s%s' % (plan.why, '' if a.swim else '; or --swim, a way that swims where no bridge '
                                         'or dock crosses the water', '' if levels else '; or --levels (or the ends '
                                         'with their Z), the floors above the ground: a ramp, a deck over the land'))
        return 1
    kept = plan.thin(nodes, a.segment)
    # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: each stretch as the engine walks it (engine_route), cut where it would detour
    kept, cut, left = engine_split(plan, kept, grids, set(nodes))
    if a.to_ref:
        last = (*ground.at(kept[-1]), ground.feet(kept[-1]))
        why = engine_detour(grids, last, tuple(places[a.to_ref][:3]))
        if why:
            left.append('the last point to the reference %d: %s' % (a.to_ref, why))
    rows = plan.judge(kept)
    swum = [r[4] for r in rows if r[4] > 0]
    ups = sum(1 for n in kept if len(n) == 3)
    down = descent_notes(plan, kept)
    print('way: %d points, %.0f units (%.0f straight)%s%s%s; the standing hull of %s, frames %s; %d nodes tried, %d '
          'traces; %d path grid links' % (
              len(kept), sum(r[0] for r in rows), math.dist(start, goal),
              ', SWIMS %.0f units in %d stretches' % (sum(swum), len(swum)) if swum else '',
              ', %d on floors above the ground' % ups if ups else '',
              ', DESCENDS in %d stretch%s' % (len(down), '' if len(down) == 1 else 'es') if down else '', world,
              ' '.join(baked.names()), plan.expanded, ground.traces, len(links)))
    print('engine: %s by the engine\'s own route rules%s' % (
        '%d stretch%s still DETOUR' % (len(left), '' if len(left) == 1 else 'es') if left else
        'each stretch walked straight or along a near path grid',
        '; %d cut where it would leave the line for a grid far off it' % cut if cut else ''))
    for words in left:
        print('engine: DETOUR %s' % words)
    notes = swim_notes(ground, kept, rows, creatures)
    for k, words in down.items():
        notes[k] = notes[k] + '; ' + words if k in notes else words
    points = [(*ground.at(n), ground.feet(n)) for n in kept]
    print('  %7.0f %7.0f %6.0f  cell %d,%d  the start, within %d of %.0f %.0f%s' % (
        *points[0], math.floor(points[0][0] / CELL), math.floor(points[0][1] / CELL), plan.start_radius, *start,
        ' (a point of the walk: the player stands somewhere by the reference)' if a.from_ref else ''))
    for k, (p, r) in enumerate(zip(points[1:], rows)):
        print('  %7.0f %7.0f %6.0f  cell %d,%d  %5.0f units, steepest %2.0f deg, stops %d, next to a blocked node %d' % (
            p[0], p[1], p[2], math.floor(p[0] / CELL), math.floor(p[1] / CELL), *r[:4]))
        if k + 1 in notes:
            print('      ' + notes[k + 1])
    if hand:
        hand = [kept[0]] + [ground.index(x, y) for x, y in hand] + [kept[-1]]
        rows = plan.judge(hand)
        print('compare: %d points, %.0f units, steepest %.0f deg, stops %d, next to a blocked node %d, swum %.0f' % (
            len(hand), sum(r[0] for r in rows), max(r[1] for r in rows), sum(r[2] for r in rows),
            sum(r[3] for r in rows), sum(r[4] for r in rows)))
        for n, r in zip(hand[1:], rows):
            print('  %7.0f %7.0f  %5.0f units, steepest %2.0f deg, stops %d, next to a blocked node %d' % (
                *ground.at(n), *r[:4]))
    if a.macro:
        def place(p):
            cell = (math.floor(p[0] / CELL), math.floor(p[1] / CELL))
            words = 'exterior base cell "%d,%d"' % cell
            if region.get(cell):
                words += ' region "%s"' % region[cell]
            return words + ' global %d %d %d' % (round(p[0]), round(p[1]), round(p[2]))
        shown = points if a.from_ref else points[1:]
        print('\n'.join(macro_lines(shown, place, {k if a.from_ref else k - 1: t for k, t in notes.items()})))
    return 0


if __name__ == '__main__':
    sys.exit(main())
