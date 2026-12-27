#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The Map page's route check against a build's world: the walk planner tools/walk_route.py on the baked standing hull
of the build's CHIM world (the clipnodes the engine traces the player's box through), run by the Toolkit's server in
a throwaway container (tools/toolkit_serve.py --map-route-image, one check at a time, with a time limit).

  map_route_check.py --data-files DIR --world BUILD/chim-world --request FILE.json   (or --request - for stdin)

THE REQUEST (JSON): {"mode": "assisted" | "validate", "points": [[x, y, z or null], ...], "swim": false, "walker":
"v2" | "v1" (optional: walk_route's walker that plans an assisted leg, v2 when not given)}, the points
in the original's global units (the debug HUD's GLOBAL); a point's z is its own height (a bridge deck, a recorded
floor) or null when it has none (a pin dropped on the map: its floor is the one at the land).
  ASSISTED: between each pair of neighbouring points (the destinations) the planner finds a way the player walks
    (walk_route's own steps: the lattice over the land and the hull, the floors above the ground when an end has its
    height, a dry way first, the way thinned to its turning points, each stretch as the engine walks it), and the
    answer is that way's points with the floor's height under each: the verified walkable points to export.
  VALIDATE: each drawn stretch is walked straight as drawn, node by node on the lattice, each node on the floor
    nearest the height the walk comes at (a bridge stays on its deck; the land is never taken as the floor under a
    deck), and judged as walk_route judges a step: walked, or what stops it (a placed object's reference, a rise too
    high to step and too steep to walk, ground too steep to stand on, water, no floor), with where.
THE ANSWER (stdout, one JSON line, format aw-map-route-check-1): its "walker", and per leg {i, ok, why, at, steepest
(degrees), rise
(the floors' height gained or lost), swum, walked: [[x, y, floor z, status], ...] (the floors found, at most 400 a
leg), points (assisted: the way), measure (assisted, a way found: walk_route Plan.measure of the way, by walker v2's
model whichever walker planned it, so the Map page compares the two walkers' ways on one scale: MEASURED)}. Nothing is
written anywhere.
"""
import argparse
import contextlib
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):      # src first: tools/mwad.py is not the mwad package
    if str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

import walk_route as W  # noqa: E402

FORMAT = 'aw-map-route-check-1'
MAX_POINTS = 64
MAX_LEG = 32768.0          # units of one leg at most (four cells): a longer one is split on the page
WALKED_MAX = 400
WORDS = {
    'rise': 'a rise too high to step onto and too steep to walk',
    'blocked': 'a solid in the way',
    'solid': 'a solid in the way',
    'unsupported': 'no floor to stand on',
    'water': 'water with no bridge or dock over it (a swim)',
    'swim': 'a swim',
    'steep': 'ground too steep to stand on',
    'raised': 'a raised floor too high to step onto',
    'outside': 'outside the build\'s world',
}


def describe(why):
    if why is None:
        return None
    if isinstance(why, int) and not isinstance(why, bool):
        return 'blocked by the placed object of reference %d' % why
    return WORDS.get(str(why), 'blocked by %s' % why)


def map_height(z):
    """A floor's height (the feet, original units) as walk_route's node height (the box's origin, map units)."""
    return None if z is None else z * W.SCALE - W.MINS[2]


def node_at(ground, point):
    c = ground.index(point[0], point[1])
    return ground.nearest(c, map_height(point[2])) if ground.levels_on else c


def feet(ground, n):
    h = ground.node(n)[1]
    return None if h is None else (h + W.MINS[2]) / W.SCALE


def line_steepest(ground, nodes):
    """walk_route Plan.line_steepest on a ground: the steepest rise per run along a straight line of nodes, each rise
    over at least one lattice step along the line."""
    a, b = nodes[0], nodes[-1]
    d = math.hypot(b[0] - a[0], b[1] - a[1])
    if d == 0:
        return 0.0
    ux, uy = (b[0] - a[0]) / d, (b[1] - a[1]) / d
    at = [((n[0] - a[0]) * ux + (n[1] - a[1]) * uy, ground.node(n)[1]) for n in nodes if ground.node(n)[1] is not None]
    out, j = 0.0, 0
    for i, (t, h) in enumerate(at):
        j = max(j, i + 1)
        while j < len(at) and at[j][0] - t < 1.0 - 1e-9:
            j += 1
        if j < len(at):
            out = max(out, abs(at[j][1] - h) / ((at[j][0] - t) * ground.step * W.SCALE))
    return out


def _walked(ground, nodes):
    rows = []
    for n in nodes:
        x, y = ground.at(n)
        z = feet(ground, n)
        rows.append([round(x), round(y), None if z is None else round(z, 1), ground.node(n)[0]])
    if len(rows) > WALKED_MAX:
        step = len(rows) / WALKED_MAX
        rows = [rows[int(k * step)] for k in range(WALKED_MAX)] + rows[-1:]
    return rows


def leg_box(a, b, margin=W.MARGIN):
    return (min(a[0], b[0]) - margin, min(a[1], b[1]) - margin, max(a[0], b[0]) + margin, max(a[1], b[1]) + margin)


def validate_leg(scene, land, a, b, swim=False, levels=True, lattice=W.LATTICE):
    """One drawn stretch A to B ([x, y, z or None]) walked straight as drawn: {ok, why, at, steepest, rise, swum,
    walked}."""
    ground = W.Ground(scene, land, leg_box(a, b), lattice, swim=swim, levels=levels)
    na, nb = node_at(ground, a), node_at(ground, b)
    nodes, corners = ground.line(na, nb)
    out = {'ok': True, 'why': None, 'at': None}
    for c in corners:
        if not ground.stood(c):
            status, _, blocker = ground.node(c)
            x, y = ground.at(c)
            out.update(ok=False, why=describe(blocker if blocker is not None else status), at=[round(x), round(y)])
            break
    if out['ok']:
        for p, q in zip(nodes, nodes[1:]):
            why = ground.edge(p, q)
            if why is not None:
                x, y = ground.at(q)
                z = feet(ground, p)
                out.update(ok=False, why=describe(why), at=[round(x), round(y), None if z is None else round(z)])
                break
    zs = [feet(ground, n) for n in nodes]
    zs = [z for z in zs if z is not None]
    swum = sum(1 for n in nodes if ground.node(n)[0] == 'swim')
    if out['ok'] and swum and not swim:
        out.update(ok=False, why=describe('water'))
    out.update(steepest=round(math.degrees(math.atan(line_steepest(ground, nodes))), 1),
               rise=round(zs[-1] - zs[0], 1) if zs else None, swum=swum * ground.step / max(1, len(nodes)),
               walked=_walked(ground, nodes))
    return out


MEASURED =('length', 'cost', 'room_min', 'room_mean', 'under_32', 'under_64', 'unknown', 'rise', 'fall')


def measured(m):
    """The numbers of walk_route Plan.measure M the Map page shows (MEASURED), rounded to a tenth (a room not measured
    stays None): the units walked, the cost, the least and the mean room round the player along the way, the units
    walked with less than 32 and 64 units of room, by unknown ground, climbed and dropped."""
    return {k: None if m.get(k) is None else round(float(m[k]), 1) for k in MEASURED}


def assist_leg(scene, land, links, grids, a, b, swim=False, lattice=W.LATTICE, walker=None):
    """The planner's way from destination A to destination B ([x, y, z or None]), as tools/walk_route.py main plans
    it with WALKER (None: walk_route.DEFAULT_WALKER): {ok, why, points: [[x, y, floor z], ...], rows: walk_route
    judge rows, detours, said}."""
    zs = [p[2] for p in (a, b) if p[2] is not None]
    levels = bool(zs)
    box = leg_box(a, b)

    def planned(swim_now):
        ground = W.Ground(scene, land, box, lattice, swim=swim_now, levels=levels)
        grid = {} if levels else set()
        for p, q in links:
            i, j = ground.index(*p[:2]), ground.index(*q[:2])
            if ground.inside(i) and ground.inside(j):
                cols = W.line_nodes(i, j)[0]
                if not levels:
                    grid.update(cols)
                    continue
                for k, c in enumerate(cols):
                    grid.setdefault(c, []).append(p[2] + (q[2] - p[2]) * k / max(1, len(cols) - 1))
        plan = W.Plan(ground, tuple(a[:2]), tuple(b[:2]), None, grid, start_radius=2 * lattice,
                      start_z=a[2] if levels else None, goal_z=b[2] if levels else None, walker=walker)
        return ground, plan, plan.way()
    ground, plan, nodes, said = W.dry_first(planned, swim)
    if nodes is None:
        return {'ok': False, 'why': plan.why or 'no way', 'said': said, 'points': []}
    kept = plan.thin(nodes, W.SEGMENT)
    kept, cut, left = W.engine_split(plan, kept, grids, set(nodes))
    rows = plan.judge(kept)
    points = [[round(v) for v in ground.at(n)] + [round(ground.feet(n))] for n in kept]
    swum = sum(r[4] for r in rows)
    out = {'ok': True, 'why': None, 'said': said, 'points': points,
           'rows': [[round(r[0]), round(r[1], 1), r[2], r[3], round(r[4])] for r in rows], 'detours': left,
           'steepest': round(max([r[1] for r in rows] or [0.0]), 1), 'swum': round(swum),
           'rise': points[-1][2] - points[0][2] if points else None,
           'walked': _walked(ground, kept), 'measure': measured(plan.measure(kept))}
    if swum and not swim:
        out.update(ok=False, why=describe('water'))
    return out


def check_request(req):
    if not isinstance(req, dict) or req.get('mode') not in ('assisted', 'validate'):
        raise ValueError('mode is assisted or validate')
    pts = req.get('points')
    if not isinstance(pts, list) or not 2 <= len(pts) <= MAX_POINTS:
        raise ValueError('2 to %d points' % MAX_POINTS)
    out = []
    for p in pts:
        if not isinstance(p, list) or len(p) != 3:
            raise ValueError('a point is [x, y, z or null]')
        x, y, z = p
        for v in (x, y) + (() if z is None else (z,)):
            if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or abs(v) > 1e7:
                raise ValueError('a coordinate is a finite number')
        out.append([float(x), float(y), None if z is None else float(z)])
    for a, b in zip(out, out[1:]):
        if math.hypot(b[0] - a[0], b[1] - a[1]) > MAX_LEG:
            raise ValueError('a leg is at most %d units (split it with a point between)' % MAX_LEG)
    return req['mode'], out, bool(req.get('swim'))


def request_walker(req):
    """The request's walker (walk_route.WALKERS; DEFAULT_WALKER when it names none), or a ValueError."""
    return W.walker_name(req.get('walker'))


def run(mode, points, swim, scene, master, walker=None):
    """Every leg of the request: MASTER(box, grids) gives (land, links) for a box (walk_route.read_master); an
    assisted leg planned by WALKER."""
    legs = []
    for i, (a, b) in enumerate(zip(points, points[1:])):
        grids = {}
        land, links = master(leg_box(a, b), grids)
        leg = assist_leg(scene, land, links, grids, a, b, swim, walker=walker) if mode == 'assisted' else \
            validate_leg(scene, land, a, b, swim)
        leg['i'] = i
        legs.append(leg)
    return legs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--data-files', type=Path, required=True)
    ap.add_argument('--world', type=Path, required=True, help='a build run folder or its chim-world')
    ap.add_argument('--request', required=True, help='the request JSON file, or - for stdin')
    a = ap.parse_args(argv)
    t0 = time.time()
    try:
        text = sys.stdin.read(1 << 20) if a.request == '-' else Path(a.request).read_text(encoding='utf-8')
        req = json.loads(text)
        mode, points, swim = check_request(req)
        walker = request_walker(req)
    except (OSError, ValueError) as error:
        print(json.dumps({'format': FORMAT, 'ok': False, 'error': 'the request: %s' % error}))
        return 2
    try:
        world = W.world_folder(a.world)
    except (OSError, ValueError, SystemExit) as error:
        print(json.dumps({'format': FORMAT, 'ok': False, 'error': 'no build world at %s: %s' % (a.world, error)}))
        return 3
    from mwad.paths import resolve_data_files
    data = resolve_data_files(a.data_files)
    with contextlib.redirect_stdout(sys.stderr):
        baked = W.Baked(world)

        def master(box, grids):
            land, links = W.read_master(data, box, grids_out=grids)[:2]
            return land, links
        legs = run(mode, points, swim, baked, master, walker)
        names = list(baked.names())
    print(json.dumps({'format': FORMAT, 'ok': all(leg['ok'] for leg in legs), 'mode': mode, 'walker': walker,
                      'world': str(world), 'frames': names, 'legs': legs, 'seconds': round(time.time() - t0, 1)}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
