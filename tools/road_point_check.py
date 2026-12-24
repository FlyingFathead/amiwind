#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Every road point of the macros against a build's ground (GOTO-ROAD-POINT-UNDERFOOT-NOT-REACHED-76): each
`call quests/main/seg_road_point X Y Z` line of tests/macros (X Y Z the original's global units, as the debug HUD and
tools/walk_route.py give them), and each escort's `call quests/side/seg_follower_road_point X Y Z FOLLOWER` (the same
point walked with a follower, ESCORT-FOLLOW-QUESTS-IN-PLAY-74), read against the baked standing hull of a build's CHIM world (--world: the build run
folder or its chim-world; read through tools/walk_route.py Baked, the clipnodes the engine traces the player's box
through), and judged as the engine judges a walker standing there.

WHAT IS JUDGED, AT EACH POINT (the walker standing at its x y, on the level 0 from it: the strictest place he can
arrive at, where the surface probe's tolerance is AW_PF_SURF_SAME_Z alone):
  - THE FLOORS of its column: the player's box dropped from REACH above the point to REACH below it, and again from
    the space under each floor found (under the land only as deep as the engine's probe reaches: a passage under the
    land, a gate's arch); each with its height (the feet's), what it is (the land, a chunk, or the reference of a
    placed model: a bridge, a dock, a rock's top) and how upright it is;
  - THE ENGINE'S CHECKS for a walker standing on each of those floors (aw_pathfind.h AW_RoutePointCredit, as
    aw_interact.c point_credit gathers them for dbg goto point, its Z a box middle's height: MIDDLE 1):
      HEIGHT  the point's Z within AW_PF_POINT_FLOOR (the player's height) of his box's middle;
      FLOOR   the engine's surface probe at the point (aw_pathfind.c AW_PathfindPointSurface, its first part: the box
              dropped at its x y from AW_LR_STEP_HEIGHT + AW_LR_RISE_MARGIN + a half height over it to AW_PF_POINT_FLOOR
              + a half height under it, again from its own height when that start is inside a solid) finds the floor
              he stands on, within AW_PF_SURF_SAME_Z: not a deck over it or a floor under it; none is a warning that
              counts;
      STATE   the floor walkable (AW_LR_WALKABLE_Z);
    the numbers read from the engine's headers, never copied. Its GROUND is the floor it COUNTS on (all its checks
    pass), the nearest to its Z when it counts on more than one; when it counts on none, the nearest floor. A point
    whose nearest floor is under the sea's line is a swim's, judged by the swim's rules, not here.
WHAT IS LISTED: every point that does not count (with the check that refuses it), every point more than a step
(AW_LR_STEP_HEIGHT) from its ground (and whether its Z is that floor's box middle, a place copied off the HUD), every
one in the water or with no floor, every one whose ground is a placed model's top, and every one counted on a floor
other than the nearest to its Z; then the counts. One line per macro line (file:line), the same point traced once.

  python3 -B tools/road_point_check.py --world BUILD [--macros tests/macros] [--report FILE]

Exit 0 when no point is NOT COUNTED (the water's are not judged), 1 when one is, 2 on a bad input. The test of its rules on made-up ground:
tests/test_road_point_world.py (and, on a build's ground, its world test at leg 6 of the main quest's first rung).
Docs: docs/FS-UAE-DEVELOPMENT.md "Go to and use"."""
import argparse
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):          # src first: the package mwad, before tools/mwad.py
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from player_hull import MINS  # noqa: E402

SCALE = 0.25            # map units per original unit
SEA = 0.0               # the water line of the open world (map units)
REACH = 256.0           # map units above and below the point a column's floors are looked for
CALL = re.compile(r'^\s*call\s+quests/main/seg_road_point\s+(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+'
                  r'(-?\d+(?:\.\d+)?)\s*(?:#.*)?$')
# an escort's road point: the same X Y Z, then the follower's record id (quoted when it has a space)
FOLLOWER_CALL = re.compile(r'^\s*call\s+quests/side/seg_follower_road_point\s+(-?\d+(?:\.\d+)?)\s+'
                           r'(-?\d+(?:\.\d+)?)\s+(-?\d+(?:\.\d+)?)\s+(?:"[^"]*"|[^\s#"]+)\s*(?:#.*)?$')
HEADERS = {'AW_PF_POINT_FLOOR': 'aw_pathfind.h', 'AW_PF_SURF_SAME_Z': 'aw_pathfind.h',
           'AW_LR_STEP_HEIGHT': 'aw_localroute.h', 'AW_LR_RISE_MARGIN': 'aw_localroute.h',
           'AW_LR_WALKABLE_Z': 'aw_localroute.h'}


def engine_numbers(src=ROOT / 'engine' / 'aga' / 'src'):
    """The engine's numbers the checks use, by name, from its headers"""
    out = {}
    for name, header in HEADERS.items():
        m = re.search(r'#define\s+%s\s+(-?[\d.]+)f?\b' % name, (Path(src) / header).read_text(encoding='latin-1'))
        if not m:
            raise SystemExit('road_point_check.py: %s not found in %s' % (name, header))
        out[name] = float(m.group(1))
    out['half'] = -MINS[2]
    return out


def road_points(macros):
    """[(path, line number, (x, y, z))] of every seg_road_point and seg_follower_road_point call under MACROS, in
    file and line order"""
    out = []
    for path in sorted(Path(macros).rglob('*.awdbg')):
        for i, line in enumerate(path.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
            m = CALL.match(line) or FOLLOWER_CALL.match(line)
            if m:
                out.append((path, i, tuple(float(v) for v in m.groups())))
    return out


def floors(trace, x, y, top, bottom, half, land_bottom=None):
    """Every floor of the column at X Y (map units) from TOP down to BOTTOM: [(feet z, reference, upright)], top
    first; under the land (a chunk) only down to LAND_BOTTOM when given (a passage under the land: a tunnel, a gate's
    arch); TRACE(a, b) answers as walk_route.Baked.trace (None: nothing met; fraction 0: the start inside a solid)"""
    out, z = [], top
    while z > bottom and len(out) < 16:
        hit = trace((x, y, z), (x, y, bottom))
        if hit is None:
            break
        if hit['fraction'] <= 0:          # inside a solid (a deck's body, the land): lower, to the space under it
            z -= 2.0
            continue
        mid = z + (bottom - z) * hit['fraction']
        out.append((mid - half, str(hit['reference']), float(hit['normal'][2])))
        if out[-1][1].startswith('chunk') and land_bottom is not None:
            bottom = max(bottom, land_bottom)  # under the land: only as deep as the engine's probe reaches
        z = mid - 0.5
    return out


def probe(trace, x, y, z, n):
    """aw_pathfind.c AW_PathfindPointSurface's first part at the point (MIDDLE 1, Z a box middle's height, map units):
    (kind, the floor's feet z or None): 'open', 'solid', 'drop'"""
    half = n['half']
    top = z + n['AW_LR_STEP_HEIGHT'] + n['AW_LR_RISE_MARGIN'] + half
    bottom = z - n['AW_PF_POINT_FLOOR'] - half
    for start in (top, z):                     # a low ceiling over it: from the point's own height
        hit = trace((x, y, start), (x, y, bottom))
        if hit is None:
            return 'drop', None, 0.0
        if hit['fraction'] > 0:
            mid = start + (bottom - start) * hit['fraction']
            return 'open', mid - half, float(hit['normal'][2])
    return 'solid', z - half, 1.0


def standing(feet, upright, z, surface, n):
    """The engine's checks for a walker standing at the point's x y on a floor at FEET (map units) of UPRIGHT, the
    point's Z (a box middle's height) and the surface probe's SURFACE (kind, its floor's feet, its upright): the
    reasons it is not counted, the warnings it counts with"""
    half, refused, warned = n['half'], [], []
    if upright < n['AW_LR_WALKABLE_Z']:
        refused.append('STATE: the floor too steep to stand on (upright %.3f)' % upright)
    middle = feet + half
    if abs(z - middle) > n['AW_PF_POINT_FLOOR']:
        refused.append('HEIGHT: %.0f %s the box\'s middle (the check: within %.0f)' % (
            abs(z - middle) / SCALE, 'over' if z > middle else 'under', n['AW_PF_POINT_FLOOR'] / SCALE))
    kind, found, found_up = surface
    if kind == 'drop' or (kind == 'open' and found_up < n['AW_LR_WALKABLE_Z']):
        warned.append('FLOOR: the surface probe finds no floor at its height (a warning, counted)')
    elif abs(found - feet) > n['AW_PF_SURF_SAME_Z']:
        refused.append('FLOOR: the surface probe finds another floor, %.0f %s it' % (
            abs(found - feet) / SCALE, 'over' if found > feet else 'under'))
    return refused, warned


def judge(trace, point, n):
    """The verdict at POINT (original units) over TRACE: a dict (counts, why, ground, d, floors, flags). Its ground is
    the floor of its column the walker standing there is counted on, the nearest to its Z when more than one is (a
    bridge over the road: the road under it, the deck when the point is on it); none counted: the nearest floor"""
    x, y, z = (v * SCALE for v in point)
    half, step = n['half'], n['AW_LR_STEP_HEIGHT']
    col = floors(trace, x, y, z + REACH, z - REACH, half,
                 land_bottom=z - n['AW_PF_POINT_FLOOR'] - half - step)
    out = {'point': point, 'floors': col, 'flags': []}
    if not col:
        out.update(counts=False, why='no floor in its column', ground=None, d=None)
        out['flags'].append('no floor')
        return out
    nearest = min(col, key=lambda f: abs(f[0] - z))
    if nearest[0] + half < SEA:
        out.update(counts=None, ground=nearest, d=(z - nearest[0]) / SCALE,
                   why='its ground is under the water: a swim, judged by the swim\'s rules, not here')
        out['flags'].append('in the water')
        return out
    surface = probe(trace, x, y, z, n)
    verdicts = [(f, standing(f[0], f[2], z, surface, n)) for f in col if f[0] + half >= SEA]
    counted = [v for v in verdicts if not v[1][0]]
    (feet, ref, upright), (refused, warned) = min(counted or verdicts, key=lambda v: abs(v[0][0] - z))
    out.update(ground=(feet, ref, upright), d=(z - feet) / SCALE, counts=not refused,
               why='; '.join(refused + warned) or 'counts')
    if abs(z - feet) > step:
        out['flags'].append('off a step')
        if abs(z - feet - half) <= n['AW_PF_SURF_SAME_Z']:
            out['flags'].append('its Z a box middle (a place off the HUD), not the floor')
    if not ref.startswith('chunk'):
        out['flags'].append('on a placed model (%s)' % ref)
    if warned:
        out['flags'].append('probe: none')
    if counted and min(verdicts, key=lambda v: abs(v[0][0] - z)) not in counted:
        out['flags'].append('the floor nearest its Z is not the one it counts on')
    return out


def line_of(path, number, r, root):
    rel = Path(path).relative_to(root) if Path(path).is_relative_to(root) else Path(path)
    g = r['ground']
    ground = 'no floor' if g is None else 'ground %.0f on %s (upright %.2f), the point %+.0f' % (
        g[0] / SCALE, g[1], g[2], r['d'])
    more = '' if len(r['floors']) < 2 else '; %d floors in its column' % len(r['floors'])
    verdict = {True: 'COUNTS', False: 'NOT COUNTED', None: 'NOT JUDGED'}[r['counts']]
    return '%s:%d %d %d %d: %s; %s; %s%s%s' % (rel, number, *r['point'], verdict, ground, r['why'], more,
                                              ''.join(' [%s]' % f for f in r['flags']))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--world', type=Path, required=True, help='a build run folder or its chim-world')
    ap.add_argument('--macros', type=Path, default=ROOT / 'tests' / 'macros')
    ap.add_argument('--report', type=Path, help='write the report here too')
    ap.add_argument('--all', action='store_true', help='list every point, not only the ones flagged')
    a = ap.parse_args(argv)
    from walk_route import Baked, world_folder
    t0 = time.time()
    print('=== PHASE 1/3: the road points of %s ===' % a.macros, flush=True)
    calls = road_points(a.macros)
    distinct = sorted({p for _, _, p in calls})
    print('%d calls in %d macros, %d distinct points' % (len(calls), len({c[0] for c in calls}), len(distinct)),
          flush=True)
    if not calls:
        print('road_point_check.py: no seg_road_point call under %s' % a.macros)
        return 2
    print('=== PHASE 2/3: the engine\'s numbers and the world ===', flush=True)
    n = engine_numbers()
    print('  ' + ', '.join('%s %g' % kv for kv in n.items()), flush=True)
    baked = Baked(world_folder(a.world))
    print('  world %s: %d frames' % (world_folder(a.world), len(baked.frames)), flush=True)
    print('=== PHASE 3/3: each point against its ground ===', flush=True)

    def frame_of(p):
        try:
            return baked.frame(p[0] * SCALE, p[1] * SCALE)
        except SystemExit:
            return -1
    order = sorted(distinct, key=lambda p: (frame_of(p), p))   # a frame read once, its points together
    verdicts, last = {}, time.time()
    for i, p in enumerate(order, 1):
        if frame_of(p) < 0:
            verdicts[p] = {'point': p, 'floors': [], 'flags': ['no frame'], 'counts': False,
                           'why': 'no frame of the world holds its cell', 'ground': None, 'd': None}
        else:
            verdicts[p] = judge(baked.trace, p, n)
        if time.time() - last >= 5 or i == len(order):
            el = time.time() - t0
            print('  %d / %d points, %.1f a second, %.0f s in, about %.0f s left' % (
                i, len(order), i / max(el, 1e-9), el, (len(order) - i) * el / i), flush=True)
            last = time.time()
    out = []
    for path, number, p in calls:
        r = verdicts[p]
        if a.all or r['counts'] is not True or [f for f in r['flags'] if not f.startswith('on a placed model')]:
            out.append(line_of(path, number, r, ROOT))

    def having(word):
        return [c for c in calls if any(f.startswith(word) for f in verdicts[c[2]]['flags'])]
    bad = [c for c in calls if verdicts[c[2]]['counts'] is False]
    good = [c for c in calls if verdicts[c[2]]['counts'] is True]
    out.append('%d calls (%d distinct points) in %d macros: %d count stood on, %d not counted, %d in the water (a '
               'swim, not judged here); %d more than a step (%.0f) from their ground (%d of them its box middle), %d '
               'counted on a floor other than the nearest to their Z, %d on a placed model\'s top, %d with the probe '
               'finding no floor; world %s; %.0f s' % (
                   len(calls), len(distinct), len({c[0] for c in calls}), len(good), len(bad),
                   len(having('in the water')), len(having('off a step')), n['AW_LR_STEP_HEIGHT'] / SCALE,
                   len(having('its Z a box middle')), len(having('the floor nearest')),
                   len(having('on a placed model')), len(having('probe: none')), world_folder(a.world),
                   time.time() - t0))
    text = '\n'.join(out)
    print(text, flush=True)
    if a.report:
        a.report.write_text(text + '\n', encoding='utf-8', newline='\n')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
