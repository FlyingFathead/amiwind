# SPDX-License-Identifier: GPL-3.0-only
"""A frame's visibility units keyed by what their sight lines read (BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76).

chim.world.chunk_visibility splits a frame's visibility rows into PVS_BLOCKS blocks: one unit of chunk pairs per block
of source chunks (chim.visibility.pvs_unit) and one unit of placement rows per block of viewer chunks (pvl_unit). Up to
v0.0.76-dev3 every unit's key held the whole frame (every ground tile, the whole occluder grid, every chunk's top), and
a block took every 32nd chunk of the pack order, so its sight lines crossed the whole frame anyway: a ground change
anywhere in a frame made every unit of it again. After the land fit of v0.0.76-dev3 (tools/chim/land_fit.py) that
build made all 64 units of 1,010 of its 1,893 frames again (64,620 units; its visibility rows had run 5 h 25 min on
24 workers when its last region frame was done, against 11 minutes for the build before, which reused every unit).

WHAT A UNIT READS (chim/visibility.py, chim/ground.py; the reach form keys exactly that, KEY_ENV 'reach', the default):
- a chunk-pair unit of the sources S (cluster_pvs, visibility.py 198-250) tests, for every a in S and every ring offset
  o (asset_census.ring_offsets of the draw distance and hysteresis) with b = a + o inside the frame (the frame's chunk
  counts), b > a (tuple order) and b not one of a's eight neighbours (those are visible without a test), sight lines
  between the eye points of one chunk and the target points of the other (chunk_points, 181-188: the chunk box at
  FRACTIONS, from the frame corner and the grain; targets also at the chunk's top, 217-219). Every point a line samples
  (sight_clear, 165-178: P + (Q - P) t, 0 < t < 1) lies in the plan rectangle of the two chunks' sample points, where
  it reads the ground (Ground.__call__ 94-105: the four corner heights of the tile that holds the point;
  TriangleGround.__call__ / _exact, ground.py 181-216: the triangles of that tile, in their order; a point outside
  the grid reads its edge tile, np.clip) and the occluder grid (Occluders.blocks 156-159: lo and hi of the 16-unit
  cell that holds it, clamped the same way). Read: the tops of a and of every tested b, the ground tiles and the
  occluder cells of those rectangles, and the frame's chunk counts, grain, corner and ring.
- a placement unit of the viewers V (placement_visibility, 267-299) reads, for every viewer c, the ground at its eye
  points and, for every candidate placement not in c's near set, the ground and the occluder cells in the plan
  rectangle of c's eye points and the placement's drawn box (box_points 255-264: the box's corners and edges). Its
  candidates, near sets and boxes were already in its key (BUILD-CHIM-VIS-RECOMPUTED-48); the chunk tops it does not
  read.
The reach key holds the frame's globals (chunk counts, grain and corner; the ground's form, step, corner and size; the
occluder grid's corner and size; the ring for the chunk pairs), the unit's own chunks, and the bytes of exactly those
tiles, cells and tops, with their positions. Not in it, because no sight line reads them: the ground triangles'
materials, the tiles and cells outside the rectangles, the other chunks' tops. A change that reaches none of a unit's
rectangles leaves its key; one that does moves it. tests/test_chim_pvs_reach_key.py follows every reader call of every
unit and fails when one reads a tile or cell its key does not hold.

THE BLOCKS: runs of the pack order (the sectors and their chunks in Hilbert order), so a block is a compact patch of
the frame and its rectangles stay near it; the same block count as before (results never depend on the worker count).

THE FIRST BUILD WITH THIS KEY: a unit not found under its reach key is put together from the units of the form before
(the whole-frame key over the strided blocks) when every one of the frame's earlier units is in the cache. A chunk pair
is tested in exactly one unit, the one that holds its lower chunk, and a placement row is its viewer's own, so a new
block's rows are the earlier units' rows of its chunks; its counts are worked out from the same rule and the sums are
checked against the earlier units' counts (any difference: the unit is made). So that build makes no unit of a frame
whose inputs are unchanged, and stores the units under the new keys.

AMIWIND_CHIM_PVS_KEY=frame keeps the method before (the whole-frame key, strided blocks) for an A/B.

Light: numpy and the standard library; no converter imports.
"""
import hashlib
import math
import os
import struct

import numpy as np

KEY_ENV = 'AMIWIND_CHIM_PVS_KEY'
KEY_FORMS = ('reach', 'frame')
REACH_FORM = 1          # what a reach key holds; a change of it is a new number (every unit of every frame once)
MARGIN = 0.01           # plan units around each rectangle: a rounded sample point may lie a little past its end
OCCLUDER_CELL = 16.0    # chim.visibility.CELL (Occluders.blocks)


def key_form():
    """'reach' (the default) or 'frame' (the whole-frame key over strided blocks, the method before)."""
    form = os.environ.get(KEY_ENV, 'reach')
    if form not in KEY_FORMS:
        raise ValueError('%s=%s: choose %s' % (KEY_ENV, form, ' or '.join(KEY_FORMS)))
    return form


def contiguous_blocks(order, count):
    """COUNT runs of ORDER (the pack order), as even as they come."""
    n = len(order)
    return [order[k * n // count:(k + 1) * n // count] for k in range(count)]


def strided_blocks(order, count):
    """The blocks of the method before: every COUNT-th chunk of ORDER."""
    return [order[k::count] for k in range(count)]


def _span(lo, hi, origin, step, count):
    """(first, last) cell index of a reader on a grid (ORIGIN, STEP, COUNT cells) for every point in [LO, HI]: the
    readers' floor and clip, which keep the order of the points."""
    first = int(math.floor((lo - MARGIN - origin) / step))
    last = int(math.floor((hi + MARGIN - origin) / step))
    return min(max(first, 0), count - 1), min(max(last, 0), count - 1)


class Reach:
    """What a frame's visibility units read: the parts of their keys (pvs_parts, pvl_parts)."""

    def __init__(self, world, ground, occluders, tops):
        from chim.visibility import FRACTIONS
        self.nx, self.ny = world.nx, world.ny
        self.grain = world.settings['grain']
        self.low = world.frame['low']
        self.ground, self.occ, self.tops = ground, occluders, tops
        self.fractions = FRACTIONS
        self.triangles = hasattr(ground, 'tiles')
        if self.triangles:
            self.size = (int(ground.size[0]), int(ground.size[1]))          # tiles across (x), along (y)
            shape = None
        else:
            shape = list(ground.h.shape)
            self.size = (shape[1] - 1, shape[0] - 1)
        self.step = float(ground.step)
        self.glow = (float(ground.low[0]), float(ground.low[1]))
        self.olow = (float(occluders.low[0]), float(occluders.low[1]))
        self.globals = ['frame', self.nx, self.ny, self.grain, [float(self.low[0]), float(self.low[1])],
                        'ground', 'triangles' if self.triangles else 'heights', self.step, list(self.glow),
                        list(self.size), shape, 'occluders', list(self.olow), occluders.nx, occluders.ny,
                        OCCLUDER_CELL]
        self._tile_bytes = {}
        self._extent = {}

    # ------------------------------------------------------------ geometry

    def extent(self, c):
        """(x0, x1, y0, y1): the plan extent of chunk C's sample points (chunk_points, as cluster_pvs places them)."""
        if c not in self._extent:
            low, grain = self.low, self.grain
            box = (low[0] + c[0] * grain, low[1] + c[1] * grain, low[0] + (c[0] + 1) * grain,
                   low[1] + (c[1] + 1) * grain)
            xs = [box[0] + f * (box[2] - box[0]) for f in self.fractions]
            ys = [box[1] + f * (box[3] - box[1]) for f in self.fractions]
            self._extent[c] = (min(xs), max(xs), min(ys), max(ys))
        return self._extent[c]

    def _new_masks(self):
        return (np.zeros((self.size[1], self.size[0]), bool), np.zeros((self.occ.ny, self.occ.nx), bool))

    def _mark(self, masks, x0, x1, y0, y1):
        tiles, cells = masks
        i0, i1 = _span(x0, x1, self.glow[0], self.step, self.size[0])
        j0, j1 = _span(y0, y1, self.glow[1], self.step, self.size[1])
        tiles[j0:j1 + 1, i0:i1 + 1] = True
        i0, i1 = _span(x0, x1, self.olow[0], OCCLUDER_CELL, self.occ.nx)
        j0, j1 = _span(y0, y1, self.olow[1], OCCLUDER_CELL, self.occ.ny)
        cells[j0:j1 + 1, i0:i1 + 1] = True

    # ------------------------------------------------------------ what the marked tiles and cells hold

    def _tile(self, i, j):
        """The bytes of tile (I, J) of a triangle ground: its triangles' corners, in their order (no materials)."""
        key = (i, j)
        if key not in self._tile_bytes:
            items = self.ground.tiles[key]
            self._tile_bytes[key] = struct.pack('<i', len(items)) + b''.join(
                struct.pack('<9d', *(float(v) for p in tri for v in p)) for tri, _ in items)
        return self._tile_bytes[key]

    def ground_part(self, tiles):
        """The digest of what the ground holds at the marked TILES (and where they are)."""
        h = hashlib.sha256()
        where = np.flatnonzero(tiles)
        h.update(where.astype('<i8').tobytes())
        if self.triangles:
            nx = tiles.shape[1]
            for k in where.tolist():
                h.update(self._tile(k % nx, k // nx))
        else:
            corners = np.zeros((tiles.shape[0] + 1, tiles.shape[1] + 1), bool)
            corners[:-1, :-1] |= tiles
            corners[1:, :-1] |= tiles
            corners[:-1, 1:] |= tiles
            corners[1:, 1:] |= tiles
            h.update(np.ascontiguousarray(np.asarray(self.ground.h, '<f8')[corners]).tobytes())
        return h.hexdigest()

    def occluder_part(self, cells):
        """The digest of the occluder grid's solid intervals in the marked CELLS (and where they are)."""
        h = hashlib.sha256()
        h.update(np.flatnonzero(cells).astype('<i8').tobytes())
        h.update(np.ascontiguousarray(np.asarray(self.occ.lo, '<f8')[cells]).tobytes())
        h.update(np.ascontiguousarray(np.asarray(self.occ.hi, '<f8')[cells]).tobytes())
        return h.hexdigest()

    # ------------------------------------------------------------ the two unit kinds

    def pvs_region(self, sources, offsets):
        """((ground tiles, occluder cells) masks, chunks whose tops are read) of the chunk-pair unit of SOURCES."""
        masks = self._new_masks()
        read = set()
        for a in sources:
            a = tuple(a)
            read.add(a)
            ea = self.extent(a)
            for dx, dy in offsets:
                b = (a[0] + dx, a[1] + dy)
                if not (0 <= b[0] < self.nx and 0 <= b[1] < self.ny) or b <= a or max(abs(dx), abs(dy)) <= 1:
                    continue
                read.add(b)
                eb = self.extent(b)
                self._mark(masks, min(ea[0], eb[0]), max(ea[1], eb[1]), min(ea[2], eb[2]), max(ea[3], eb[3]))
        return masks, read

    def pvl_region(self, viewers, candidates, near, boxes):
        """(ground tiles, occluder cells) masks of the placement unit of VIEWERS."""
        masks = self._new_masks()
        for c in viewers:
            c = tuple(c)
            e = self.extent(c)
            self._mark(masks, *e)
            skip = set(near.get(c, ()))
            for p in candidates.get(c, ()):
                if p in skip:
                    continue
                (x0, y0, _), (x1, y1, _) = boxes[p]
                self._mark(masks, min(e[0], x0, x1), max(e[1], x0, x1), min(e[2], y0, y1), max(e[3], y0, y1))
        return masks

    def pvs_parts(self, sources, offsets):
        """The reach key parts of the chunk-pair unit of SOURCES (cluster_pvs with sources=SOURCES)."""
        masks, read = self.pvs_region(sources, offsets)
        tops = [[c[0], c[1], self.tops[c]] for c in sorted(read)]
        return ['pvs reach', REACH_FORM, self.globals, [list(o) for o in offsets], [list(c) for c in sources], tops,
                self.ground_part(masks[0]), self.occluder_part(masks[1])]

    def pvl_parts(self, viewers, candidates, near, boxes):
        """The reach key parts of the placement unit of VIEWERS (placement_visibility with the unit's own candidates,
        near sets and boxes, in any numbering; those stay in the key beside these parts)."""
        masks = self.pvl_region(viewers, candidates, near, boxes)
        return ['pvl reach', REACH_FORM, self.globals, self.ground_part(masks[0]), self.occluder_part(masks[1])]


# ---------------------------------------------------------------- the first build with the reach key

def lookup(cache, kind, fp):
    """A stored unit under FP or the older forms chim.units.run_units looks it up under (reader_code, previous), or
    None (no cache, or a stored error)."""
    return _lookup(cache, kind, fp)[0]


def _lookup(cache, kind, fp):
    """(lookup's unit, the form it was found under: 'key', 'reader_code', 'previous' or None)."""
    from chim.units import SoftError
    if cache is None:
        return None, None
    for form, key in (('key', fp), ('reader_code', getattr(fp, 'reader_code', None)),
                      ('previous', getattr(fp, 'previous', None))):
        if key:
            hit = cache.get(kind, key)
            if hit is not None:
                return (None, None) if isinstance(hit, SoftError) else (hit, form)
    return None, None


def tested_pairs(a, offsets, nx, ny):
    """How many chunk pairs cluster_pvs tests from source A (b > a inside the frame, not a neighbour)."""
    n = 0
    for dx, dy in offsets:
        b = (a[0] + dx, a[1] + dy)
        if not (0 <= b[0] < nx and 0 <= b[1] < ny) or b <= a or max(abs(dx), abs(dy)) <= 1:
            continue
        n += 1
    return n


def assemble_pairs(blocks, earlier, offsets, nx, ny):
    """[pvs_unit result] of every block of BLOCKS (all the frame's blocks) from EARLIER (every earlier unit's result
    of the frame, over other blocks): each pair (a, b), a < b, comes from the earlier unit that held a; pairs_tested
    by the same rule as cluster_pvs, pairs_blocked the tested ones not among the pairs. None when the sums differ
    from the earlier units' counts."""
    by_source = {}
    for result in earlier:
        for pair in result['pairs']:
            by_source.setdefault(tuple(pair[0]), []).append(pair)
    out, pairs_total = [], 0
    for src in blocks:
        pairs, tested, visible = [], 0, 0
        for a in src:
            a = tuple(a)
            got = by_source.get(a, ())
            pairs.extend(got)
            tested += tested_pairs(a, offsets, nx, ny)
            visible += sum(1 for p, q in got if max(abs(q[0] - p[0]), abs(q[1] - p[1])) > 1)
        pairs_total += len(pairs)
        out.append({'pairs': sorted(pairs), 'stats': {'pairs_tested': tested, 'pairs_blocked': tested - visible}})
    sums = [sum(r['stats'][k] for r in earlier) for k in ('pairs_tested', 'pairs_blocked')]
    if pairs_total != sum(len(r['pairs']) for r in earlier) or sums != [
            sum(r['stats'][k] for r in out) for k in ('pairs_tested', 'pairs_blocked')]:
        return None
    return out


def assemble_rows(tasks, earlier):
    """[pvl_unit result] of every task of TASKS (all the frame's placement units: viewers, candidates and near sets,
    local ids) from EARLIER (every earlier unit's result of the frame, local ids): a viewer's row is its own;
    placements_tested by the same rule as placement_visibility, placements_blocked the tested ones not in the row.
    None when a viewer has no earlier row or the sums differ from the earlier units' counts."""
    rows = {}
    for result in earlier:
        rows.update(result['visible'])
    out = []
    for task in tasks:
        visible, tested, blocked = {}, 0, 0
        for c in task['viewers']:
            key = '%d,%d' % tuple(c)
            if key not in rows:
                return None
            row = rows[key]
            skip = set(task['near'].get(c, ()))
            todo = sum(1 for p in task['candidates'].get(c, ()) if p not in skip)
            seen = sum(1 for p in row if p not in skip)
            visible[key] = row
            tested += todo
            blocked += todo - seen
        out.append({'visible': visible, 'stats': {'placements_tested': tested, 'placements_blocked': blocked}})
    for k in ('placements_tested', 'placements_blocked'):
        if sum(r['stats'][k] for r in earlier) != sum(r['stats'][k] for r in out):
            return None
    if sum(len(r['visible']) for r in earlier) != sum(len(r['visible']) for r in out):
        return None
    return out


def run_with_earlier(kind, items, worker, jobs, cache, earlier):
    """chim.units.run_units of ITEMS, where the units missing from the cache are first asked of EARLIER(missing
    indices) -> {index: result} (the form before, put together; stored under the item's key and counted as reused,
    'reused_earlier_key'); the rest are made. Results in order."""
    from chim.units import run_units
    results, todo = [None] * len(items), []
    for i, (fp, _) in enumerate(items):
        hit, form = _lookup(cache, kind, fp)
        if hit is None:
            todo.append(i)
        else:
            if form == 'reader_code':
                cache.put(kind, fp, hit)        # as run_units: kept under the current key too
            results[i] = hit
    taken = len(items) - len(todo)
    if todo and cache is not None:
        made = earlier(todo) or {}
        for i, value in made.items():
            cache.put(kind, items[i][0], value)
            results[i] = value
        if made:
            counts = cache.stats.setdefault(kind, {})
            counts['reused_earlier_key'] = counts.get('reused_earlier_key', 0) + len(made)
            taken += len(made)
            todo = [i for i in todo if i not in made]
    if taken and cache is not None:
        cache.count(kind, 0, taken)
    if todo:
        for i, value in zip(todo, run_units(kind, [items[i] for i in todo], worker, jobs, cache)):
            results[i] = value
    return results
