# SPDX-License-Identifier: GPL-3.0-only
"""The local route search on a build's real ground (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75): engine/aga/src/aw_localroute.c
driven over the baked standing hull of a build's CHIM world (the clipnodes the engine traces the player's box through,
read as tools/walk_route.py reads them), on the walk of the main quest's first rung that stopped at a rock: from the
signpost by the road south of Balmora (reference 6130) to the signpost west of the town (reference 363568), cell
-1,-7's path grid between them; and on leg 2 without its road points, from Seyda Neen past the big rock east of it to
the signpost east of the town (FirstRungLegTwo, GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: the land before an object's top);
and the last stretch to the Foreign Quarter's Lower Waistworks door in Vivec (WaistworksDoor,
INTERACT-WAISTWORKS-DOOR-NO-WAY-76: the local route's end within the use reach of a door's use box behind its doorway).

Skipped unless AW_LOCALROUTE_WORLD names a build run folder or its chim-world (the build's world is read only; the
game's own data is not needed: the two signposts, the grid's end points and the rock are the master's numbers, below).
AW_LOCALROUTE_WORLD_REPORT names a file for the report. Run in a container that has the build's volume:

  AW_LOCALROUTE_WORLD=/vol/ws8/build/RUN PYTHONPATH=src:tools:tests python3 -B tools/run_tests.py -p test_local_route_world.py

What it does, as the engine's path run does it (aw_interact.c plan_route, lr_planned, last_leg): the grid route's
estimate (to its first point, along it, on to the target) weighed against the first local plan over the whole way
left; the way the choice takes, plan after plan (each from the last one's end, the next lattice when one has no way);
the last stretch from the grid's last point to the signpost by the local route (the stretch 5247ee961 walked untested);
and at the stop of that walk on v0.0.75-dev11 (global -1300 -53242), what the box meets on the straight line on, both
sides walked by the ground (the side check) and by one level sweep (5247ee961's). The plans are assumed walked as
planned: the walk itself is the coordinator's run in the game. DrawnRouteStops (GOTO-LOCAL-SEARCH-PROBE-CAP-77): the
plans from where three walks of the maintainer's drawn routes stopped on v0.0.77-dev2 with every plan at its probe
limit (r010 beside Balmora's strider port, r017 on a hillside, r014 at the Ghostgate).

HallOfFyrDrop (GOTO-NO-DROP-TO-LOWER-FLOOR-76), skipped unless AW_LOCALROUTE_ROOM names a build run folder: the main
quest's walk from Divayth Fyr's floor down to the Onyx Hall's door in the Hall of Fyr, on the room's own installed map
and placements (traced as the engine traces a room placement: tools/chim/placed_clip.py RoomTableScene), without drops
(as up to v0.0.76-dev2: it ends above the door), with drops (down to the door's floor, then on to the door from where he
lands) and with a fall shorter than every way down (refused by name). CentrifugeRamp (ROOM-SCENE-TRACES-HULL-NOT-TABLE-76),
skipped the same way: on the tilted ramp of Arkngthand, Hall of Centrifuge, the probes' floor is where the engine's own
table trace (chim_placed_clip.c, compiled from the tree) stands the box. CentrifugeLedge (WALK-FALLS-OFF-RAMP-EDGE-78),
skipped the same way: the plan down that ramp round the corner of a strip too steep to stand on, over nothing."""
import ctypes
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
for _p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

SCALE = 0.25                                       # map units per original unit
START_REF = (6130, (-1741.0, -57208.0, 1297.0))    # the signpost the walk starts at (the master's place)
GOAL_REF = (363568, (-4653.0, -52320.0, 970.0))    # the signpost it walks to
GRID_FIRST = (-932.0, -53839.0, 585.0)             # cell -1,-7 point 11, the grid route's first point
GRID_LAST = (-1115.0, -53202.0, 656.0)             # cell -1,-7 point 14, its last (11 -> 10 -> 14)
GRID_LENGTH = 167.39                               # map units along the grid's links
ROCK = (341620, 'terrain_rock_ai_08', (-1459.0, -53165.0))
STOP = (-1300.0, -53242.0)                         # where the dev11 walk stopped (the console's global place)
STOP_REACH = 32.0                                  # the walk's stop from an object (aw_interact.c stop_distance, most)
SEA = 0.0
PLANS_MAX = 60
OPEN, SOLID, STEEP, DROP, RISE, WATER, UNLOADED, FAILED, CORNER, FALL, CORRIDOR = range(11)
KINDS = 11                                         # aw_localroute.h AW_LR_KINDS (the corridor's, since v0.0.77-dev5)
POINTS = 64

FLOOR_FN = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_float, ctypes.c_float, ctypes.c_float,
                            ctypes.c_float, ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                            ctypes.POINTER(ctypes.c_int))
SWEEP_FN = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_float),
                            ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_int))
F3 = ctypes.c_float * 3
F2 = ctypes.c_float * 2


def m(p):
    """Original global units to map units"""
    return tuple(v * SCALE for v in p)


def flat(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


class World:
    """The probes over the build's baked standing hull (walk_route.Baked), the blockers by their source reference"""

    def __init__(self, folder, ring=None):
        from walk_route import Baked, world_folder
        self.baked = Baked(world_folder(folder))
        self.points = None                          # the same world for a ray, opened when one is asked for
        self.names, self.probes = {}, 0
        self.ring, self.centre = ring, (0.0, 0.0)   # RING: the ground loaded that far round each plan's start only

    def ray(self, a, b):
        """A point's trace from A to B (hull 0), where trace() is the standing box's"""
        if self.points is None:
            self.points = self.open_points()
        return self.points.trace(a, b)

    def open_points(self):
        from walk_route import Baked
        return Baked(self.baked.world, hull=0)

    def loaded(self, x, y):
        return self.ring is None or math.hypot(x - self.centre[0], y - self.centre[1]) <= self.ring

    def code(self, ref):
        if isinstance(ref, int):
            return ref
        text = str(ref)
        if text.startswith('chunk'):
            return 0
        try:
            return int(text)
        except ValueError:
            k = 1000000000 + len(self.names)
            self.names.setdefault(text, k)
            return self.names[text]

    def name(self, code):
        if code < 0:
            return 'nothing'
        if code == 0:
            return 'the ground (a chunk)'
        for text, k in self.names.items():
            if k == code:
                return text
        return 'reference %d%s' % (code, ' (%s)' % ROCK[1] if code == ROCK[0] else '')

    def trace(self, a, b):
        self.probes += 1
        return self.baked.trace(a, b)

    def floor(self, _ctx, x, y, top, bottom, z, nz, blocker):
        blocker[0] = -1
        if not self.loaded(x, y):
            return UNLOADED
        try:
            hit = self.trace((x, y, top), (x, y, bottom))
        except SystemExit:
            return UNLOADED
        if hit is None:
            return DROP
        if hit['fraction'] <= 0:
            blocker[0] = self.code(hit['reference'])
            return SOLID
        z[0] = top + (bottom - top) * hit['fraction']
        nz[0] = hit['normal'][2]
        if z[0] < SEA:
            return WATER
        if not str(hit['reference']).startswith('chunk'):
            blocker[0] = self.code(hit['reference'])   # on an object's top, not the land (aw_pathfind.c lr_floor)
        return OPEN

    def sweep(self, _ctx, a, b, blocker):
        try:
            hit = self.trace((a[0], a[1], a[2]), (b[0], b[1], b[2]))
        except SystemExit:
            blocker[0] = -1
            return 0
        if hit is None:
            return 1
        blocker[0] = self.code(hit['reference'])
        return 0

    def stand(self, x, y, near_z):
        """The box's middle standing at X Y, dropped from above NEAR_Z (map units), or None"""
        hit = self.trace((x, y, near_z + 64), (x, y, near_z - 128))
        if not hit or hit['fraction'] <= 0:
            return None
        return near_z + 64 - 192 * hit['fraction']


def build(tmp):
    lib = Path(tmp) / 'liblrw.so'
    cmd = ['cc', '-std=gnu89', '-O1', '-fPIC', '-shared', '-Wall', '-Wextra', '-Wno-unused-parameter', '-I' + str(SRC),
           str(ROOT / 'tests' / 'aga_localroute_world.c'), str(SRC / 'aw_localroute.c'), '-lm', '-o', str(lib)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(r.stdout + r.stderr)
    return ctypes.CDLL(str(lib))


class Planner:
    def __init__(self, lib, world, out):
        self.lib, self.world, self.out = lib, world, out
        self.floor_cb, self.sweep_cb = FLOOR_FN(world.floor), SWEEP_FN(world.sweep)
        lib.lrw_probes(self.floor_cb, self.sweep_cb)
        lib.lrw_fails_clear()
        lib.lrw_kind.restype = ctypes.c_char_p
        lib.lrw_prefer_grid.argtypes = [ctypes.c_float] * 3
        lib.lrw_drops.argtypes = [ctypes.c_float] * 4
        lib.lrw_last.restype = ctypes.c_long
        self.plans = self.probes = self.frames = 0
        self.fmt, self.last_drop = fmt, None
        # each plan's lattice and its (limit, spent, edge met, goal inside); budget: the last plan's
        self.lattices, self.budgets, self.budget = [], [], None

    def plan(self, start, goal, k, reach, why):
        self.world.centre = (start[0], start[1])   # the ground loaded round the player as the plan starts
        route = (ctypes.c_float * (POINTS * 3))()
        points, size = ctypes.c_int(), ctypes.c_int()
        length, left, step = ctypes.c_float(), ctypes.c_float(), ctypes.c_float()
        traces, frames, expanded = ctypes.c_long(), ctypes.c_long(), ctypes.c_long()
        closed, blockers, nb = (ctypes.c_long * KINDS)(), (ctypes.c_int * 4)(), ctypes.c_int()
        st = self.lib.lrw_plan(F3(*start), F3(*goal), k, ctypes.c_float(reach), 0, ctypes.c_double(0), route,
                               ctypes.byref(points), ctypes.byref(length), ctypes.byref(left), ctypes.byref(traces),
                               ctypes.byref(frames), ctypes.byref(expanded), closed, blockers, ctypes.byref(nb),
                               ctypes.byref(size), ctypes.byref(step))
        self.plans += 1
        self.probes += traces.value
        self.frames += frames.value
        pts = [tuple(route[i * 3:i * 3 + 3]) for i in range(points.value)]
        shut = ', '.join('%s %d' % (self.lib.lrw_kind(i).decode(), closed[i]) for i in range(1, KINDS) if closed[i])
        met = ', '.join(self.world.name(blockers[i]) for i in range(nb.value))
        # GOTO-NO-DROP-TO-LOWER-FLOOR-76: the plan's drop (its top's index in the route, -1 none), its steps and refusals
        top, land, steps, least = F3(), F3(), ctypes.c_long(), ctypes.c_float()
        at = self.lib.lrw_drop(top, land, ctypes.byref(steps), ctypes.byref(least))
        self.last_drop = (at, tuple(top), tuple(land), steps.value, least.value, closed[FALL])
        if at >= 0 or steps.value or least.value > 0:
            shut += '; drop steps open %d%s%s' % (steps.value, ', the route drops from %s to %s, %.1f down' % (
                local(top), local(land), top[2] - land[2]) if at >= 0 else '', ', the shallowest too deep %.1f' %
                least.value if least.value > 0 else '')
        # GOTO-LOCAL-SEARCH-PROBE-CAP-77: the plan's probe limit and whether it was spent (aw_localroute.h THE BUDGET)
        spent, edge, inside = ctypes.c_int(), ctypes.c_int(), ctypes.c_int()
        limit = self.lib.lrw_last(ctypes.byref(spent), ctypes.byref(edge), ctypes.byref(inside))
        self.budget = (limit, bool(spent.value), bool(edge.value), bool(inside.value))
        self.lattices.append(k)
        self.budgets.append(self.budget)
        self.out.append('plan %d (%s): lattice %d by %d, %g apart, from %s toward %s: %s, %d points, %.0f checked, '
                        '%.0f left; %d probes in %d frames (its limit %d%s), %d expanded; closed: %s; met: %s' % (
                            self.plans, why, size.value, size.value, step.value, self.fmt(start), self.fmt(goal),
                            ('running', 'found', 'part of the way', 'no way')[st], points.value, length.value,
                            left.value, traces.value, frames.value, limit, ', SPENT' if spent.value else '',
                            expanded.value, shut or 'none', met or 'nothing'))
        return st, pts, length.value, left.value, [blockers[i] for i in range(nb.value)]

    def next_lattice(self, k):
        """The lattice the LOCAL stage plans on after lattice K's plan with no way, -1 none (aw_interact.c lr_planned:
        AW_LocalNextLattice on the plan just made)"""
        return self.lib.lrw_next(k)

    def journey(self, start, goal, reach, why):
        """Plans one after the other as the LOCAL stage makes them (the next lattice on no way, in the engine's order;
        part of the way: the next from its end): (reached, where it ended, the blockers met, the way's points)"""
        at, way, met, k = start, [start], set(), 0
        while self.plans < PLANS_MAX:
            st, pts, _, _, blockers = self.plan(at, goal, k, reach, why)
            met.update(blockers)
            if st == 3:
                k = self.next_lattice(k)
                if k >= 0:
                    continue
                return False, at, met, way
            k = 0
            way += pts[1:]
            at = pts[-1]
            if st == 1:
                return True, at, met, way
        return False, at, met, way


def fmt(p):
    return 'global %d %d %d' % (p[0] / SCALE, p[1] / SCALE, p[2] / SCALE)


def local(p):
    return 'local %.0f %.0f %.0f' % (p[0], p[1], p[2])


def near_line(p, a, b):
    """Level distance of P from the segment A B"""
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    t = ((p[0] - ax) * (bx - ax) + (p[1] - ay) * (by - ay)) / max(1e-9, (bx - ax) ** 2 + (by - ay) ** 2)
    t = max(0.0, min(1.0, t))
    return math.hypot(p[0] - ax - t * (bx - ax), p[1] - ay - t * (by - ay))


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_WORLD'), 'AW_LOCALROUTE_WORLD names no build (its CHIM world)')
class FirstRungLegFive(unittest.TestCase):
    def test_the_walk_between_the_two_signposts(self):
        out = []
        world = World(os.environ['AW_LOCALROUTE_WORLD'])
        with tempfile.TemporaryDirectory() as tmp:
            lib = build(tmp)
            pl = Planner(lib, world, out)
            sign, goal_sign = m(START_REF[1]), m(GOAL_REF[1])
            # the player beside the start signpost, as the leg before ends: the first place round it he stands on
            start = None
            for deg in range(0, 360, 45):
                x = sign[0] + STOP_REACH * math.cos(math.radians(deg))
                y = sign[1] + STOP_REACH * math.sin(math.radians(deg))
                z = world.stand(x, y, sign[2])
                if z is not None:
                    start = (x, y, z)
                    break
            self.assertIsNotNone(start, 'no place to stand beside reference %d' % START_REF[0])
            goal = (goal_sign[0], goal_sign[1], (world.stand(goal_sign[0] + STOP_REACH, goal_sign[1], goal_sign[2]) or
                                                 goal_sign[2]))
            first, last = m(GRID_FIRST), m(GRID_LAST)
            grid = flat(start, first) + GRID_LENGTH + flat(last, goal)
            out.append('start %s (beside reference %d), goal %s (reference %d), %.0f apart on the level' % (
                fmt(start), START_REF[0], fmt(goal), GOAL_REF[0], flat(start, goal)))
            out.append('the grid route by estimate: %.0f to point 11 + %.2f along 11, 10, 14 + %.0f on = %.0f' % (
                flat(start, first), GRID_LENGTH, flat(last, goal), grid))
            st, pts, checked, left, _ = pl.plan(start, goal, 0, STOP_REACH, 'weighed against the grid route')
            choice = st == 3 or lib.lrw_prefer_grid(checked, left, grid)
            out.append('weighed: the %s (checked %.0f + left %.0f against the grid\'s %.0f)' % (
                'grid route' if choice else 'local route', checked, left, grid))
            pl.plans -= 1    # the journey plans again from the start (the engine follows the weighed plan itself)
            if choice:
                ok1, end1, met1, _ = pl.journey(start, (first[0], first[1], first[2] + 16.625), 8.0,
                                                'to the grid route\'s first point')
                out.append('to point 11: %s at %s' % ('reached' if ok1 else 'not reached', fmt(end1)))
                start_last = (last[0], last[1], (world.stand(last[0], last[1], last[2]) or last[2] + 16.625))
                ok, end, met, way = pl.journey(start_last, goal, STOP_REACH, 'from the grid route\'s last point')
                met |= met1
            else:
                ok, end, met, way = pl.journey(start, goal, STOP_REACH, 'toward the target')
            out.append('the walk: %s at %s, %.0f from the signpost; %d plans, %d probes, %d frames; met: %s' % (
                'reached' if ok else 'NOT reached', fmt(end), flat(end, goal), pl.plans, pl.probes, pl.frames,
                ', '.join(sorted(world.name(b) for b in met)) or 'nothing'))
            rock = m(ROCK[2])
            out.append('the way passes the rock %d (%s) at %.1f on the level from its placed point (its hull reaches '
                       'about 81 from it)' % (ROCK[0], ROCK[1], min(near_line(rock, way[i], way[i + 1])
                                                                     for i in range(len(way) - 1)) if len(way) > 1 else
                                              flat(rock, way[0])))
            # the untested line of 5247ee961: from the grid's last point straight to the signpost
            a = (last[0], last[1], (world.stand(last[0], last[1], last[2]) or last[2] + 16.625))
            d = flat(a, goal)
            dirv = F2((goal[0] - a[0]) / d, (goal[1] - a[1]) / d)
            endp, blocker, traces = F3(), ctypes.c_int(-1), ctypes.c_long()
            kind = lib.lrw_walk(F3(*a), dirv, ctypes.c_float(d), ctypes.c_float(8.0), endp, ctypes.byref(blocker),
                                ctypes.byref(traces))
            out.append('the straight line from point 14 to the signpost, walked by the step rule: %s after %.0f (at %s), '
                       'met %s' % (lib.lrw_kind(kind).decode(), flat(a, endp), fmt(tuple(endp)),
                                   world.name(blocker.value)))
            # at the dev11 stop: straight on, and both sides (the ground followed; one level sweep as before)
            s = m(STOP)
            z = world.stand(s[0], s[1], a[2])
            if z is not None:
                at = (s[0], s[1], z)
                d = flat(at, goal)
                on = F2((goal[0] - at[0]) / d, (goal[1] - at[1]) / d)
                for name, v in (('on toward the signpost', on), ('right', F2(on[1], -on[0])), ('left', F2(-on[1], on[0]))):
                    look = 32.0 if name != 'on toward the signpost' else 64.0
                    endp, blocker = F3(), ctypes.c_int(-1)
                    kind = lib.lrw_walk(F3(*at), v, ctypes.c_float(look), ctypes.c_float(8.0), endp,
                                        ctypes.byref(blocker), None)
                    hit = world.trace(at, (at[0] + v[0] * look, at[1] + v[1] * look, at[2]))
                    out.append('at the dev11 stop %s, %s %g: by the ground %s (met %s); one level sweep %s%s' % (
                        fmt(at), name, look, lib.lrw_kind(kind).decode(), world.name(blocker.value),
                        'open' if hit is None else 'shut at %.0f' % (hit['fraction'] * look),
                        '' if hit is None else ' by %s' % world.name(world.code(hit['reference']))))
                pl.plans = 0
                ok2, end2, met2, _ = pl.journey(at, goal, STOP_REACH, 'from the dev11 stop')
                out.append('from the dev11 stop: %s at %s, %d plans; met: %s' % (
                    'reached' if ok2 else 'NOT reached', fmt(end2), pl.plans,
                    ', '.join(sorted(world.name(b) for b in met2)) or 'nothing'))
            else:
                out.append('at the dev11 stop %s: no place to stand found' % fmt((s[0], s[1], a[2])))
            out.append('probes traced in all: %d' % world.probes)
        report = '\n'.join(out)
        print(report)
        if os.environ.get('AW_LOCALROUTE_WORLD_REPORT'):
            Path(os.environ['AW_LOCALROUTE_WORLD_REPORT']).write_text(report + '\n', encoding='utf-8')
        self.assertTrue(ok, report)


SEYDA_SIGN = (363698, (-11425.5, -67150.6, 283.3))      # the Balmora signpost of Seyda Neen (leg 1's end)
CROSSROADS_SIGN = (363600, (-1944.0, -69915.5, 1057.3))  # the Balmora signpost east of the town (leg 2's)
SEYDA_RING = 350.0       # map units of ground loaded round each plan's start (the engine's ring: about 400 at least)


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_WORLD'), 'AW_LOCALROUTE_WORLD names no build (its CHIM world)')
class FirstRungLegTwo(unittest.TestCase):
    """GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: the main quest's first rung, leg 2 without its road points: from beside the
    signpost of Seyda Neen (reference 363698) to the signpost east of the town (363600), 9353 original units east
    across cells -2,-9 and -1,-9, the town's path grid behind and none past it; the plans one after the other, the
    ground loaded SEYDA_RING round each plan's start. Before the land came before an object's top the walk went up the
    west side of the big rock east of the town (terrain_rock_bc_18, reference 251586) and ended on its top at global
    -7425 -67822 761 with no way on any lattice (with 400 loaded, its widest lattice got down after two with no way).
    Now: reached, no plan with no way, no way point on an object's top past the first."""

    def test_the_walk_round_the_rock(self):
        out = []
        world = World(os.environ['AW_LOCALROUTE_WORLD'], ring=SEYDA_RING)
        with tempfile.TemporaryDirectory() as tmp:
            lib = build(tmp)
            pl = Planner(lib, world, out)
            sign, goal_sign = m(SEYDA_SIGN[1]), m(CROSSROADS_SIGN[1])
            start = None
            for deg in range(0, 360, 45):
                x = sign[0] + STOP_REACH * math.cos(math.radians(deg))
                y = sign[1] + STOP_REACH * math.sin(math.radians(deg))
                world.centre = (x, y)
                z = world.stand(x, y, sign[2] + 16.625)
                if z is not None:
                    start = (x, y, z)
                    break
            self.assertIsNotNone(start, 'no place to stand beside reference %d' % SEYDA_SIGN[0])
            world.centre = goal_sign[:2]
            gz = world.stand(goal_sign[0] + STOP_REACH, goal_sign[1], 854 * SCALE + 16.625)
            goal = (goal_sign[0], goal_sign[1], gz if gz is not None else 854 * SCALE + 16.625)
            ok, end, met, way = pl.journey(start, goal, STOP_REACH, 'toward the target')

            def on_object(p):
                hit = world.baked.trace((p[0], p[1], p[2] + 8), (p[0], p[1], p[2] - 40))
                return hit is not None and not str(hit['reference']).startswith('chunk')
            tops = [p for p in way[1:] if on_object(p)]
            nones = [line for line in out if ': no way,' in line]
            out.append('the walk: %s at %s, %.0f from the signpost; %d plans (%d with no way), %d probes, %d frames; '
                       '%d of %d way points on an object\'s top%s' % (
                           'reached' if ok else 'NOT reached', fmt(end), flat(end, goal), pl.plans, len(nones),
                           pl.probes, pl.frames, len(tops), len(way) - 1,
                           ''.join(' %s' % fmt(p) for p in tops)))
            out.append('way: ' + ' '.join(fmt(p)[7:].replace(' ', ',') for p in way))
        report = '\n'.join(out)
        print(report)
        if os.environ.get('AW_LOCALROUTE_WORLD_REPORT'):
            with open(os.environ['AW_LOCALROUTE_WORLD_REPORT'], 'a', encoding='utf-8') as f:
                f.write(report + '\n')
        self.assertTrue(ok, report)
        self.assertEqual(nones, [], report)
        self.assertEqual(tops, [], report)


# GOTO-LOCAL-SEARCH-PROBE-CAP-77: where three walks of the maintainer's drawn routes stopped on v0.0.77-dev2 (read back
# with tools/route_walks.py walked): the player's place and the next point as the console gave them (original global
# units) and the walk's reach to the point
DRAWN_STOPS = {
    'r010': ((-21510.0, -18156.0, 480.0), (-21382.0, -18156.0, 435.0), 16.0),
    'r017': ((-27836.0, 33095.0, 1290.0), (-27959.0, 33529.0, 1378.0), 19.0),
    'r014': ((20744.0, 39338.0, 1330.0), (20792.0, 42003.0, 1684.0), 37.0),
}


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_WORLD'), 'AW_LOCALROUTE_WORLD names no build (its CHIM world)')
class DrawnRouteStops(unittest.TestCase):
    """GOTO-LOCAL-SEARCH-PROBE-CAP-77: the plans from where three walks of the maintainer's drawn routes stopped on
    v0.0.77-dev2, every plan at 3000 probes and "no way": up to then each plan stopped at AW_LR_PLAN_TRACES, about 300
    of a lattice's points expanded, and the 72 by 72 lattice repeated the 48 by 48 one's plan probe for probe.
    r010 (From Balmora to Ghostgate, point 1 of 109; map balmora, Exterior, cell -3,-3, local -257 -1467 120, facing N
    000, tilt 0): the player on the ground west of the strider port (ex_hlaalu_striderport_01), the point 32 east on the
    port's top (his points 1 to 7 are on the port and its raised walkway, their heights the ground's under them, the walk
    following X and Y): the way goes round the port's foot and up its ramp, about 1000 units, found on the widest
    lattice, the 72 by 72 one skipped. r017 (Caldera to Ald'ruhn, point 30 of 76; map vf0870, Exterior, cell -4,4, local
    -3887 3153 322, facing S 181, tilt 0): 113 away up a hillside, found on the widest lattice. r014 (Ghostgate to Dagoth
    Ur, point 2 of 54; map vf1184, Exterior, cell 2,4, local 66 618 332, facing N 359, tilt 0): 666 away through the
    Ghostgate, whose portcullis (ex_gg_portcullis_01, reference 248226) is shut until its switch is pressed
    (ex_gg_gateswitch_01, script GG_OpenGate1, about 130 units from the stop; his route's note says so): the widest
    lattice searched to its end with no way, its budget not spent (the shut gate, not the search's limit;
    ROUTE-SWITCH-PRESS-77 presses the switch)."""

    def walk(self, name):
        out = []
        start_g, goal_g, reach = DRAWN_STOPS[name]
        world = World(os.environ['AW_LOCALROUTE_WORLD'])
        with tempfile.TemporaryDirectory() as tmp:
            lib = build(tmp)
            pl = Planner(lib, world, out)
            s = m(start_g)
            world.centre = (s[0], s[1])
            z = world.stand(s[0], s[1], s[2] + 8)   # under an arch (r014's gate) none: the console's own height
            start, goal = (s[0], s[1], z if z is not None else s[2]), m(goal_g)
            ok, end, _, way = pl.journey(start, goal, reach, 'toward %s\'s point' % name)
            out.append('%s: %s at %s, %.0f from the point (reach %g); %d plans on the lattices %s, %d probes, %d frames'
                       % (name, 'reached' if ok else 'NOT reached', fmt(end), flat(end, goal), reach, pl.plans,
                          ' '.join(str(k) for k in pl.lattices), pl.probes, pl.frames))
        report = '\n'.join(out)
        print(report)
        if os.environ.get('AW_LOCALROUTE_WORLD_REPORT'):
            with open(os.environ['AW_LOCALROUTE_WORLD_REPORT'], 'a', encoding='utf-8') as f:
                f.write(report + '\n')
        return ok, start, end, goal, reach, pl, report

    def test_r010_onto_the_strider_port(self):
        ok, start, end, goal, reach, pl, report = self.walk('r010')
        self.assertTrue(ok, report)
        self.assertLessEqual(flat(end, goal), reach + 0.01, report)
        self.assertGreater(end[2], start[2] + 100, report)   # on the port's top, not the ground under it
        self.assertEqual(pl.lattices, [0, 2], report)          # the 72 by 72 lattice's repeat skipped
        self.assertTrue(pl.budgets[0][1] and not pl.budgets[0][2], report)   # the quick plan spent, its edge not met
        self.assertFalse(pl.budgets[-1][1], report)

    def test_r017_up_the_hillside(self):
        ok, _, end, goal, reach, _, report = self.walk('r017')
        self.assertTrue(ok, report)
        self.assertLessEqual(flat(end, goal), reach + 0.01, report)

    def test_r014_searched_to_its_end(self):
        ok, _, _, _, _, pl, report = self.walk('r014')
        if not ok:   # no way: the widest lattice searched to its end, never its budget spent
            self.assertEqual(pl.lattices[-1], 2, report)
            self.assertFalse(pl.budgets[-1][1], report)


WAIST_DOOR = (186512, 'ex_velothi_loaddoor_01', (32343.95, -80134.375, 1887.08))   # the master's place (Morrowind.esm)
WAIST_POINT = (157, (32536.0, -80100.0, 1792.0))   # cell 3,-10's path grid point the grid route ends at (the master)
WAIST_WALL = 196228                                # ex_vivec_ent_b_01, the canton's entrance piece round the door
VIVEC_TOWN = (8192.0, -23040.0)                    # the town map's local = map units less this (frame 4,-12's centre)


def rules_lib(tmp):
    """aw_interact_rules.c with what it links (as tests/test_goto_interact.py compiles it), for its rule functions"""
    lib, stub = Path(tmp) / 'librules.so', Path(tmp) / 'sys_stub.c'
    stub.write_text('#include <stdlib.h>\nvoid Sys_Error(char *error,...){(void)error;abort();}\n', encoding='utf-8')
    cmd = ['cc', '-std=gnu89', '-O1', '-fPIC', '-shared', '-Wl,--no-undefined', '-I' + str(SRC)] + [
        str(SRC / n) for n in ('aw_interact_rules.c', 'aw_listbox_rules.c', 'mathlib.c', 'aw_pathfind_rules.c',
                               'aw_aimpoint_rules.c')] + [str(stub), '-lm', '-o', str(lib)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(r.stdout + r.stderr)
    return ctypes.CDLL(str(lib))


def door_box(folder, ref):
    """The use box of load door REF from the build's Vivec door bank (town-local map units), or None"""
    for base in (Path(folder), Path(folder).parent):
        bank = base / 'chim-town-vivec_city' / 'door-bank.txt'
        if bank.is_file():
            for line in bank.read_text(encoding='utf-8', errors='replace').splitlines():
                f = line.split()
                if len(f) > 9 and f[2] == str(ref):
                    return tuple(float(v) for v in f[3:6]), tuple(float(v) for v in f[6:9])
    return None


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_WORLD'), 'AW_LOCALROUTE_WORLD names no build (its CHIM world)')
class WaistworksDoor(unittest.TestCase):
    """INTERACT-WAISTWORKS-DOOR-NO-WAY-76: the main quest's walk to the Lower Waistworks door of the Foreign Quarter
    (reference 186512), from the grid route's last point (cell 3,-10 point 157) to the door's use box (its middle: the
    plan's goal, aw_interact.c plan_route). The use box (the build's door bank) lies behind the canton's entrance piece
    (reference 196228), which stops the player's box about 35 short of it. Since 548ca76b9 that stretch is a local route
    (last_leg, lr_target): planned to within the walk's stop (32) of the middle, no lattice had a way, and the walk
    ended blocked (v0.0.76-dev2 image, map vivec_city, Exterior, cell 3,-10, local -59 3004 464, facing N 006, tilt 0).
    Now its end is the use reach less its margin at the box's height over the eye (aw_interact_rules.c
    AW_InteractLocalReach): a way, and the straight walk on from its end stops within that reach of the box, where the
    WALK stage takes it (stalled within the reach with a clear line: used 34 from the eye on the v0.0.75-dev2 image)."""

    def test_the_last_stretch_to_the_door(self):
        out = []
        folder = os.environ['AW_LOCALROUTE_WORLD']
        box = door_box(folder, WAIST_DOOR[0])
        if box is None:
            self.skipTest('no Vivec door bank with reference %d beside %s' % (WAIST_DOOR[0], folder))
        lo = (box[0][0] + VIVEC_TOWN[0], box[0][1] + VIVEC_TOWN[1], box[0][2])
        hi = (box[1][0] + VIVEC_TOWN[0], box[1][1] + VIVEC_TOWN[1], box[1][2])
        mid = tuple((a + b) * .5 for a, b in zip(lo, hi))

        def town(p):
            return 'local %.1f %.1f %.1f' % (p[0] - VIVEC_TOWN[0], p[1] - VIVEC_TOWN[1], p[2])

        def to_box(p):   # level distance from P to the use box
            dx = max(lo[0] - p[0], 0.0, p[0] - hi[0])
            dy = max(lo[1] - p[1], 0.0, p[1] - hi[1])
            return math.hypot(dx, dy)
        world = World(folder)
        with tempfile.TemporaryDirectory() as tmp:
            lib, rules = build(tmp), rules_lib(tmp)
            rules.AW_InteractLocalReach.restype = ctypes.c_float
            rules.AW_InteractLocalReach.argtypes = [ctypes.c_float] * 3
            rules.AW_InteractUseReach.restype = ctypes.c_float
            rules.AW_InteractUseReach.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_float]
            pl = Planner(lib, world, out)
            pt = m(WAIST_POINT[1])
            z = world.stand(pt[0], pt[1], pt[2] + 16.625)
            self.assertIsNotNone(z, 'no place to stand at point %d' % WAIST_POINT[0])
            start = (pt[0], pt[1], z)
            feet = z - 16.625
            # the box's point nearest the eye is at the eye's height for any eye 8 to 40 over the feet: DZ 0
            self.assertTrue(lo[2] <= feet + 8 and hi[2] >= feet + 40, (lo, hi, feet))
            use = rules.AW_InteractUseReach(0, 1, 48.0)
            reach = rules.AW_InteractLocalReach(0.0, use, STOP_REACH)
            out.append('door %d (%s) placed at %s; its use box %s to %s; point %d stood at %s, %.1f from the box\'s '
                       'middle and %.1f from the box on the level; the use reach %g, the local route\'s end within %g' % (
                           WAIST_DOOR[0], WAIST_DOOR[1], fmt(m(WAIST_DOOR[2])), town(lo), town(hi), WAIST_POINT[0],
                           town(start), flat(start, mid), to_box(start), use, reach))
            goal = (mid[0], mid[1], z)
            # up to this fix: within the stop of the middle, no way on any lattice
            old = [pl.plan(start, goal, k, STOP_REACH, 'within the stop, as since 548ca76b9')[0] for k in range(3)]
            # now: within the reach the use measures
            st, pts, checked, left, met = pl.plan(start, goal, 0, reach, 'within the use reach less its margin')
            end = pts[-1] if pts else start
            out.append('the plan\'s end: %s, %.1f from the middle, %.1f from the box' % (
                town(end), flat(end, mid), to_box(end)))
            # the WALK stage on from its end: straight toward the box's point nearest it, by the step rule
            near = (min(max(end[0], lo[0]), hi[0]), min(max(end[1], lo[1]), hi[1]))
            d = flat(end, near)
            endp, blocker = F3(), ctypes.c_int(-1)
            kind = lib.lrw_walk(F3(*end), F2((near[0] - end[0]) / d, (near[1] - end[1]) / d), ctypes.c_float(d),
                                ctypes.c_float(8.0), endp, ctypes.byref(blocker), None)
            stop = tuple(endp)
            out.append('the straight walk on toward the box: %s at %s after %.1f, met %s; %.1f from the box on the level '
                       '(the use reach less its margin: %g)' % (
                           lib.lrw_kind(kind).decode(), town(stop), flat(end, stop), world.name(blocker.value),
                           to_box(stop), use - 8))
        report = '\n'.join(out)
        print(report)
        if os.environ.get('AW_LOCALROUTE_WORLD_REPORT'):
            with open(os.environ['AW_LOCALROUTE_WORLD_REPORT'], 'a', encoding='utf-8') as f:
                f.write(report + '\n')
        self.assertEqual(old, [3, 3, 3], report)
        self.assertAlmostEqual(reach, 48.0, places=3)
        self.assertEqual(st, 1, report)
        self.assertLessEqual(flat(end, mid), reach + 0.01, report)
        self.assertLessEqual(to_box(stop), use - 8, report)
        self.assertEqual(blocker.value, WAIST_WALL, report)


# GOTO-NO-DROP-TO-LOWER-FLOOR-76: the main quest's walk down from Divayth Fyr's floor to the door to the Onyx Hall
ROOM = 'ri7f818982ea'                              # "Tower of Tel Fyr, Hall of Fyr", Interior, base game
DOOR = (370712, (962.45366, 964.90014, 3582.52469), (965.41413, 995.09986, 3613.47532))   # its use box (the door row)
# where the v0.0.76-dev2 walk began, beside Divayth Fyr (its first line, the box's middle), and where it stopped "out of
# reach" with every interact run of the leg after it (their lines: local 972 1005 3729, facing S 201). The upper floor's
# walkways leave the box 7 to 18 units of headroom (low beams over it)
ROOM_START = (1033.0, 1183.0, 3724.0)
DOOR_REACH, DOOR_STOP = 56.0, 32.0                 # the use reach of a door and the walk's stop (aw_interact.c)
# the eye heights from which a place can use that box (aw_interact.h AW_InteractDropWindow, HALF 0; tests/aga_goto_test.c
# checks these two numbers), less the eye over the box's middle in that run (its aim point 144 below the eye at 3729)
EYE_LO, EYE_HI, EYE_OVER = 3537.42, 3660.75, 28.5
LAND = (EYE_LO - EYE_OVER, EYE_HI - EYE_OVER)
# the falls: one past the overhang's 129 (the way straight down, or by the middle ledge: 80, then 51); one short of
# every way down here (the ledge's 80 the shallowest)
FALL_SURVIVED, FALL_NOT = 200.0, 70.0


class RoomWorld(World):
    """The probes over a build's installed room map ROOM and its placements, the standing box traced as the engine
    traces a room (tools/chim/placed_clip.py RoomTableScene: each placement by its piece table, the box world-aligned;
    the stored hull turned with the model only where the engine falls back to it), read only: the map and its store
    linked side by side into a scratch id1 (the room map names its record in the store beside it). SCENE, the scene
    class, is the one thing a check of the old way changes (chim.room_scene.RoomScene: every placement by its stored
    hull turned with the model, the box turned with it)."""

    SCENE = None

    def __init__(self, folder, tmp, room=ROOM):
        build = Path(folder)
        id1 = Path(tmp) / 'id1'
        (id1 / 'maps').mkdir(parents=True)
        source = build / 'image' / 'boot' / 'id1' / 'maps' / (room + '.chim')
        store = build / 'chim-interiors' / 'chimi'
        if not source.is_file() or not store.is_dir():
            raise unittest.SkipTest('%s holds no room map %s and its store' % (folder, room))
        (id1 / 'maps' / source.name).symlink_to(source)
        (id1 / 'chimi').symlink_to(store)
        self.map = id1 / 'maps' / source.name
        scene = self.SCENE
        if scene is None:
            from chim.placed_clip import RoomTableScene as scene
        self.baked, self.points, self.scene_class = scene(self.map, hull=1), None, scene
        self.names, self.probes = {}, 0

    def open_points(self):
        return self.scene_class(self.map, hull=0)

    def floor(self, _ctx, x, y, top, bottom, z, nz, blocker):
        blocker[0] = -1
        hit = self.trace((x, y, top), (x, y, bottom))
        if hit is None:
            return DROP
        if hit['fraction'] <= 0:
            blocker[0] = self.code(hit['reference'])
            return SOLID
        z[0] = top + (bottom - top) * hit['fraction']
        nz[0] = hit['normal'][2]
        return OPEN

    def sweep(self, _ctx, a, b, blocker):
        hit = self.trace((a[0], a[1], a[2]), (b[0], b[1], b[2]))
        if hit is None:
            return 1
        blocker[0] = self.code(hit['reference'])
        return 0

    def stand(self, x, y, near_z):
        """The box's middle standing at X Y from just over NEAR_Z (the floor under a low ceiling, not the ceiling's
        top), or None"""
        hit = self.trace((x, y, near_z + 4), (x, y, near_z - 60))
        if not hit or hit['fraction'] <= 0:
            return None
        return near_z + 4 - 64 * hit['fraction']


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_ROOM'), 'AW_LOCALROUTE_ROOM names no build (its room map)')
class HallOfFyrDrop(unittest.TestCase):
    """The way down from Divayth Fyr's floor to the door to the Onyx Hall (reference 370712), 129 units below: as the
    walk plans it (aw_interact.c lr_target): toward the use box's middle at its bottom (the box's middle there), within
    the walk's stop; without drops (as up to v0.0.76-dev2) the plans end on the floor above the door; with drops the
    walk steps off a ledge (or two: the middle ledge on the way) to the door's floor, each plan after a drop from where
    he lands, and the plan from the last landing reaches the door; a fall shorter than every way down is refused by
    name. AW_LOCALROUTE_ROOM names a build run folder (image/boot/id1/maps and chim-interiors):

      AW_LOCALROUTE_ROOM=/vol/ws8/build/RUN PYTHONPATH=src:tools:tests python3 -B tools/run_tests.py -p test_local_route_world.py
    """

    def journey(self, pl, start, goal, reach, why):
        """Plans one after the other as the walk makes them (the next lattice on no way; part of the way: the next from
        its end; a route with a drop: walked to its first drop, the next plan from where he lands); a landing on the
        door's floor ends it. (reached, where it ended, the drops taken); self.least the shallowest landing refused as
        too deep (0 none)"""
        at, k, drops, self.least = start, 0, [], 0.0
        while pl.plans < PLANS_MAX:
            st, pts, _, _, _ = pl.plan(at, goal, k, reach, why)
            if pl.last_drop[4] > 0 and (not self.least or pl.last_drop[4] < self.least):
                self.least = pl.last_drop[4]
            if st == 3:
                k = pl.next_lattice(k)
                if k >= 0:
                    continue
                return False, at, drops
            k = 0
            if pl.last_drop[0] >= 0:
                drops.append(pl.last_drop)
                at = pl.last_drop[2]
                if LAND[0] <= at[2] <= LAND[1]:
                    return True, at, drops
                continue
            at = pts[-1]
            if st == 1:
                return True, at, drops
        return False, at, drops

    def test_the_way_down_to_the_door(self):
        out = []
        with tempfile.TemporaryDirectory() as tmp:
            world = RoomWorld(os.environ['AW_LOCALROUTE_ROOM'], tmp)
            lib = build(tmp)
            pl = Planner(lib, world, out)
            pl.fmt = local
            lo, hi = DOOR[1], DOOR[2]
            goal = ((lo[0] + hi[0]) * .5, (lo[1] + hi[1]) * .5, lo[2] + 16.625)
            z = world.stand(ROOM_START[0], ROOM_START[1], ROOM_START[2])
            self.assertIsNotNone(z, 'no floor under the start')
            start = (ROOM_START[0], ROOM_START[1], z)
            out.append('map %s, start %s (the box\'s middle), goal %s (door %d: its use box\'s middle at its bottom), '
                       '%.0f below; the floor it is used from: the box\'s middle %.1f to %.1f' % (
                           ROOM, local(start), local(goal), DOOR[0], start[2] - goal[2], LAND[0], LAND[1]))
            # 1. as up to v0.0.76-dev2: no drops
            lib.lrw_drops(0, 0, 0, 0)
            ok0, end0, _ = self.journey(pl, start, goal, DOOR_STOP, 'no drops')
            out.append('without drops: %s at %s, %.0f above the door\'s floor; %d plans, %d probes, %d frames' % (
                'ended' if ok0 else 'no way', local(end0), end0[2] - goal[2], pl.plans, pl.probes, pl.frames))
            self.assertFalse(LAND[0] <= end0[2] <= LAND[1], '\n'.join(out))
            # 2. drops: down to the door's floor, then on from where he lands
            pl.plans = pl.probes = pl.frames = 0
            lib.lrw_drops(FALL_SURVIVED, 512.0, LAND[0], LAND[1])
            ok, end, drops = self.journey(pl, start, goal, DOOR_STOP, 'drops of %g at most' % FALL_SURVIVED)
            cost = (pl.plans, pl.probes, pl.frames)
            out.append('with drops: %s at %s; %d plans, %d probes, %d frames' % (
                'landed' if ok else 'NOT down', local(end), cost[0], cost[1], cost[2]))
            for d in drops:
                out.append('  the drop: from %s to %s, %.1f down (%.0f original units)' % (
                    local(d[1]), local(d[2]), d[1][2] - d[2][2], (d[1][2] - d[2][2]) / SCALE))
            self.assertTrue(ok and LAND[0] <= end[2] <= LAND[1], '\n'.join(out))
            self.assertTrue(drops, '\n'.join(out))
            self.assertTrue(all(0 < d[1][2] - d[2][2] <= FALL_SURVIVED for d in drops), '\n'.join(out))
            self.assertTrue(120 < drops[0][1][2] - drops[-1][2][2] < 135, '\n'.join(out))   # the overhang's 129 in all
            self.assertLess(abs(drops[-1][2][2] - goal[2]), 4, '\n'.join(out))             # onto the door's own floor
            lib.lrw_drops(0, 0, 0, 0)
            pl.plans = pl.probes = pl.frames = 0
            ok2, end2, _ = self.journey(pl, end, goal, DOOR_STOP, 'from where he lands')
            out.append('from the landing: %s at %s, %.0f from the door\'s middle on the level, %.1f over its floor; %d '
                       'plans, %d probes, %d frames' % ('reached' if ok2 else 'NOT reached', local(end2),
                                                       flat(end2, goal), end2[2] - goal[2], pl.plans, pl.probes,
                                                       pl.frames))
            self.assertTrue(ok2 and flat(end2, goal) <= DOOR_STOP + 1 and abs(end2[2] - goal[2]) < 8, '\n'.join(out))
            # 3. a fall short of every way down: refused, the shallowest landing named
            pl.plans = pl.probes = pl.frames = 0
            lib.lrw_drops(FALL_NOT, 512.0, LAND[0], LAND[1])
            ok4, end4, d4 = self.journey(pl, start, goal, DOOR_STOP, 'drops of %g at most' % FALL_NOT)
            least = self.least
            out.append('drops of %g at most: %s at %s; the shallowest drop refused as too deep: %.1f; %d plans' % (
                FALL_NOT, 'landed' if ok4 and LAND[0] <= end4[2] <= LAND[1] else 'not down', local(end4), least,
                pl.plans))
            self.assertFalse(LAND[0] <= end4[2] <= LAND[1] or d4, '\n'.join(out))
            self.assertGreater(least, FALL_NOT, '\n'.join(out))
        report = '\n'.join(out)
        print(report)
        if os.environ.get('AW_LOCALROUTE_WORLD_REPORT'):
            Path(os.environ['AW_LOCALROUTE_WORLD_REPORT']).write_text(report + '\n', encoding='utf-8')


# ROOM-SCENE-TRACES-HULL-NOT-TABLE-76: the tilted ramp up to the bridge in the Hall of Centrifuge, on the main quest's way
# through it (the walk's grid point 57 at local -250 661 373); local map units (a quarter of the original's)
CENTRIFUGE = 'ri0affe0bf72'                        # "Arkngthand, Hall of Centrifuge", Interior, base game
RAMP = (468521, 'ex_dwrv_wall40')                  # scale 2, angles pitch -84.27 yaw -90 roll -90, origin -248 564 316
BRIDGE = (468519, 'ex_dwrv_bridge10')              # origin -200 728 368, yaw only
# the section: the standing box dropped from z 460 to 280 at x -254, -250, -246 and y 650 to 662. On v0.0.76-dev2 the
# box's middle at -250 656 stands at 374.97 as the engine traces it and at 366.11 on the stored hull turned with the ramp
RAMP_XS, RAMP_YS, RAMP_TOP, RAMP_BOTTOM = (-254.0, -250.0, -246.0), range(650, 663), 460.0, 280.0
RAMP_SAME = 0.01                                   # the engine's crossing (its contact margin added back) and the probes'


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_ROOM'), 'AW_LOCALROUTE_ROOM names no build (its room map)')
class CentrifugeRamp(unittest.TestCase):
    """The probes' floor on a tilted placement is where the engine stands the box: across the ramp (reference 468521)
    and on to the bridge (468519), RoomWorld's floor against the engine's own trace of the room's placements
    (chim_placed_clip.c ChimPlaced_TableLoad, ChimPlaced_AnglesMatrix and ChimPlaced_TraceTable compiled from the tree,
    tests/aga_placed_table.c; the room map's own world by its hull, as both trace it). With the placements traced by
    their stored hulls turned with the model (chim.room_scene.RoomScene, the probes up to v0.0.76-dev3) the box stands
    8.8 lower on the ramp and 2.4 to 3.1 higher on the bridge's slope (v0.0.76-dev2). AW_LOCALROUTE_ROOM as for
    HallOfFyrDrop."""

    def test_the_ramp_where_the_engine_stands_the_box(self):
        from chim import format as F
        from chim.cut import source_ref
        from chim.room_records import installed_room, store_model_images
        from chim.room_scene import RoomScene
        from player_hull import MINS, MAXS
        from test_chim_placed_trace import engine
        out = []
        with tempfile.TemporaryDirectory() as tmp:
            world = RoomWorld(os.environ['AW_LOCALROUTE_ROOM'], tmp, CENTRIFUGE)
            turned = RoomScene(world.map, hull=1)
            lib = engine(tmp)
            room = installed_room(world.map)
            places = room['placements']
            images = store_model_images(world.map.parent.parent, room['store'], [p['model'] for p in places])
            keys = []
            for p in places:
                table = bytes(F.read_brush_image(images[p['model']])[4])
                keys.append(lib.pt_add(table, len(table), F3(*p['angles']), F3(*p['origin'])))
            # every placement of this room has a table the engine takes (no stored hull on the engine's side)
            self.assertTrue(all(k >= 0 for k in keys))
            refs = {source_ref(p['ref']): p for p in places}
            self.assertTrue(RAMP[0] in refs and BRIDGE[0] in refs)
            # the room map's own world and clip models (RoomScene's brushes before the placements')
            whole = turned.brushes
            shell = whole[:len(whole) - len(places)]
            hits = set()
            for x in RAMP_XS:
                for y in RAMP_YS:
                    a, b = (x, float(y), RAMP_TOP), (x, float(y), RAMP_BOTTOM)
                    # the engine: the room map's world by its hull, then every placement by its table, the first hit
                    turned.brushes = shell
                    try:
                        hit = turned.trace(a, b)
                    finally:
                        turned.brushes = whole
                    best, ref = (1.0, None) if hit is None else (hit['fraction'], hit['reference'])
                    margin = 0.0
                    for k, p in zip(keys, places):
                        got = (ctypes.c_float * 6)()
                        if not lib.pt_trace(k, F3(*a), F3(*b), F3(*MINS), F3(*MAXS), got):
                            self.fail('over the engine\'s scratch at %s' % (a,))
                        f = 0.0 if got[4] else got[0]
                        if f < best:
                            best, ref = f, source_ref(p['ref'])
                            # the engine's contact margin (0.03125 along the normal) back on: the exact crossing
                            speed = abs((RAMP_BOTTOM - RAMP_TOP) * got[3])
                            margin = 0.03125 / speed if f > 0 and speed > 0 else 0.0
                    mine = world.trace(a, b)
                    old = turned.trace(a, b)
                    z = [None if h is None else RAMP_TOP + (RAMP_BOTTOM - RAMP_TOP) * h['fraction'] for h in (mine, old)]
                    ze = RAMP_TOP + (RAMP_BOTTOM - RAMP_TOP) * (best + margin)
                    out.append('local %.0f %.0f: the box\'s middle %s (reference %s), the engine %.3f (reference %s), '
                               'the turned hull %s' % (x, y, '-' if z[0] is None else '%.3f' % z[0],
                                                       mine and mine['reference'], ze, ref,
                                                       '-' if z[1] is None else '%.2f' % z[1]))
                    hits.add(ref)
                    self.assertIsNotNone(z[0], out[-1])
                    self.assertEqual(str(mine['reference']), str(ref), out[-1])
                    self.assertLess(abs(z[0] - ze), RAMP_SAME, '\n'.join(out))
            self.assertIn(RAMP[0], hits)
            self.assertIn(BRIDGE[0], hits)
        report = '\n'.join(['map %s, the standing box dropped from %g to %g (local units)' % (
            CENTRIFUGE, RAMP_TOP, RAMP_BOTTOM)] + out)
        print(report)
        if os.environ.get('AW_LOCALROUTE_WORLD_REPORT'):
            with open(os.environ['AW_LOCALROUTE_WORLD_REPORT'], 'a', encoding='utf-8') as f:
                f.write(report + '\n')


# WALK-FALLS-OFF-RAMP-EDGE-78: the ramp's lower turn (local map units): the walk's points before and after it
LEDGE_FROM, LEDGE_TO = (-249.0, 660.0, 385.0), (-105.0, 556.0, 272.0)
OLD_ROUTE = ((-249.0, 660.0, 385.0), (-225.125, 635.875, 357.125), (-209.125, 515.875, 330.4775),
             (-121.125, 539.875, 284.5))           # v0.0.78's plan there, on which three walks of four fell


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_ROOM'), 'AW_LOCALROUTE_ROOM names no build (its room map)')
class PocketDrop(unittest.TestCase):
    """The pocket beside the Hall of Centrifuge's ramp (local 32 692 178), on the room's own placements: no lattice leads out of
    it on foot and none meets its edge; with drops a plan steps off its side, under the 100 units a fall begins to hurt from,
    and ends at the point -19 616 55 below. On the way into it, west from the ramp at 55 695, the floor falls by more than
    he can climb back (AW_LocalOneWay). AW_LOCALROUTE_ROOM as for HallOfFyrDrop."""

    def test_out_of_the_pocket(self):
        out = []
        with tempfile.TemporaryDirectory() as tmp:
            world = RoomWorld(os.environ['AW_LOCALROUTE_ROOM'], tmp, CENTRIFUGE)
            lib = build(tmp)
            pl = Planner(lib, world, out)
            pl.fmt = local
            start, goal = (32.0, 692.0, world.stand(32.0, 692.0, 178.0)), (-19.0, 616.0, 55.0)
            lib.lrw_drops(0, 0, 0, 0)
            for k in (0, 2):
                st, *_ = pl.plan(start, goal, k, 12.0, 'on foot')
                spent, edge, inside = ctypes.c_int(), ctypes.c_int(), ctypes.c_int()
                lib.lrw_last(ctypes.byref(spent), ctypes.byref(edge), ctypes.byref(inside))
                self.assertEqual((st, spent.value, edge.value), (3, 0, 0), '\n'.join(out))
            lib.lrw_drops(140.0, 512.0, goal[2] - 8.5, goal[2] + 8.5)
            st, pts, *_ = pl.plan(start, goal, 0, 12.0, 'with drops')
            lib.lrw_drops(0, 0, 0, 0)
            self.assertEqual(st, 1, '\n'.join(out))
            self.assertGreaterEqual(pl.last_drop[0], 0, '\n'.join(out))
            self.assertLess(pl.last_drop[1][2] - pl.last_drop[2][2], 100, '\n'.join(out))
            self.assertLess(flat(pts[-1], goal), 13, '\n'.join(out))
            falls, was, z = [], 207.5, ctypes.c_float()
            for i in range(1, 12):
                x, y = 55 - 2.0 * i, 695 - 0.3 * i
                self.assertEqual(lib.lrw_floor(ctypes.c_float(x), ctypes.c_float(y), ctypes.c_float(207.5),
                                               ctypes.byref(z)), 0, (x, y))
                if lib.lrw_one_way(ctypes.c_float(was), z, ctypes.c_float(2.0)):
                    falls.append((round(x), round(was - z.value)))
                was = z.value
            self.assertEqual(len(falls), 1, falls)
            self.assertTrue(43 <= falls[0][0] <= 48 and falls[0][1] > 12, falls)


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_ROOM'), 'AW_LOCALROUTE_ROOM names no build (its room map)')
class CentrifugeLedge(unittest.TestCase):
    """The plan down the Hall of Centrifuge's ramp round its lower turn, on the room's own placements: v0.0.78's route
    lies over a ledge (a strip too steep to stand on, nothing past it) and its walk's cut lies over it too; the plan made
    now has no place on it that is one, and its bends walked at 2 to 4 units a frame come at most a quarter of a unit
    over the strip's edge. AW_LOCALROUTE_ROOM as for HallOfFyrDrop."""

    def ledges(self, lib, places):
        """The places of PLACES (x, y, the floor's height before it) that are a ledge, the floor followed"""
        bad, z, at = [], ctypes.c_float(), places[0][2]
        for x, y, near in places:
            if abs(at - near) > 24:
                at = near
            if lib.lrw_ledge(ctypes.c_float(x), ctypes.c_float(y), ctypes.c_float(at), ctypes.byref(z)):
                bad.append((x, y, at))
            else:
                at = z.value
        return bad

    def past_the_edge(self, lib, places):
        """Those of PLACES' ledges with no place that is none within a quarter of a unit"""
        z, r = ctypes.c_float(), 0.25
        return [p for p in self.ledges(lib, places)
                if all(lib.lrw_ledge(ctypes.c_float(p[0] + dx), ctypes.c_float(p[1] + dy), ctypes.c_float(p[2]),
                                     ctypes.byref(z)) for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r)))]

    def along(self, route, apart=1.0):
        out = []
        for a, b in zip(route, route[1:]):
            n = max(1, int(flat(a, b) / apart))
            out += [tuple(a[k] + (b[k] - a[k]) * i / n for k in range(3)) for i in range(n)]
        return out

    def walked(self, lib, route, speed, bend):
        flatr = (ctypes.c_float * (len(route) * 3))(*[v for p in route for v in p])
        places = (ctypes.c_float * (1000 * 3))()
        n = lib.lrw_walked(flatr, len(route), ctypes.c_float(speed), bend, places, 1000)
        self.assertGreater(n, 0)
        return [tuple(places[i * 3:i * 3 + 3]) for i in range(n)]

    def test_the_turn_at_the_foot_of_the_ramp(self):
        out = []
        with tempfile.TemporaryDirectory() as tmp:
            world = RoomWorld(os.environ['AW_LOCALROUTE_ROOM'], tmp, CENTRIFUGE)
            lib = build(tmp)
            pl = Planner(lib, world, out)
            pl.fmt = local
            old = self.ledges(lib, self.along(OLD_ROUTE))
            old_cut = self.past_the_edge(lib, self.walked(lib, OLD_ROUTE, 3, 0))
            out.append("v0.0.78's route: %d places over a ledge along it, %d walked at 3 a frame: %s" % (
                len(old), len(old_cut), [local(p)[6:] for p in old[:3]]))
            self.assertTrue(old_cut, '\n'.join(out))
            start = (LEDGE_FROM[0], LEDGE_FROM[1], world.stand(*LEDGE_FROM))
            goal = (LEDGE_TO[0], LEDGE_TO[1], world.stand(*LEDGE_TO))
            again, kept, traces = ctypes.c_int(), ctypes.c_int(), ctypes.c_long()
            for dx in (0.0, 2.5, 5.0):               # where he starts moves the whole lattice
                for dy in (0.0, 3.5):
                    at = (start[0] + dx, start[1] - dy, world.stand(start[0] + dx, start[1] - dy, start[2] + 4))
                    st, pts, *_ = pl.plan(at, goal, 0, 8.0, 'round the turn')
                    lib.lrw_ledges(ctypes.byref(again), ctypes.byref(kept), ctypes.byref(traces))
                    out.append('  its route: %s; %d steps closed, %d kept over a ledge, %d probes' % (
                        ' > '.join(local(p)[6:] for p in pts), again.value, kept.value, traces.value))
                    self.assertEqual((st, kept.value), (1, 0), '\n'.join(out))
                    self.assertEqual(self.ledges(lib, self.along(pts)), [], '\n'.join(out))
                    for speed in (2, 3, 4):
                        places = self.walked(lib, pts, speed, 1)
                        past = self.past_the_edge(lib, places)
                        out.append('  walked at %d a frame: %d places, %d over a ledge, %d of them more than a quarter '
                                   'of a unit' % (speed, len(places), len(self.ledges(lib, places)), len(past)))
                        self.assertEqual(past, [], '\n'.join(out))
        report = '\n'.join(out)
        print(report)
        if os.environ.get('AW_LOCALROUTE_WORLD_REPORT'):
            with open(os.environ['AW_LOCALROUTE_WORLD_REPORT'], 'a', encoding='utf-8') as f:
                f.write(report + '\n')


class PastTheEdge(unittest.TestCase):
    """CentrifugeLedge.past_the_edge asks round the very place, never a rounded one"""

    class Edge:
        @staticmethod
        def lrw_ledge(x, y, at, z):
            z._obj.value = at.value
            return int(y.value > 517.97)

    def test_a_quarter_of_a_unit(self):
        c = CentrifugeLedge('test_the_turn_at_the_foot_of_the_ramp')
        for y, past in ((517.9, 0), (518.20, 0), (518.24, 1), (518.40, 1)):
            self.assertEqual(len(c.past_the_edge(self.Edge, [(-209.66, y, 332.4)])), past, y)


if __name__ == '__main__':
    unittest.main()
