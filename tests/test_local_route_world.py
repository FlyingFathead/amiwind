# SPDX-License-Identifier: GPL-3.0-only
"""The local route search on a build's real ground (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75): engine/aga/src/aw_localroute.c
driven over the baked standing hull of a build's CHIM world (the clipnodes the engine traces the player's box through,
read as tools/walk_route.py reads them), on the walk of the main quest's first rung that stopped at a rock: from the
signpost by the road south of Balmora (reference 6130) to the signpost west of the town (reference 363568), cell
-1,-7's path grid between them.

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
planned: the walk itself is the coordinator's run in the game."""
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
for _p in (ROOT / 'tools', ROOT / 'src'):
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
OPEN, SOLID, STEEP, DROP, RISE, WATER, UNLOADED = range(7)
KINDS = 9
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

    def __init__(self, folder):
        from walk_route import Baked, world_folder
        self.baked = Baked(world_folder(folder))
        self.names, self.probes = {}, 0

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
        return WATER if z[0] < SEA else OPEN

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
        self.plans = self.probes = self.frames = 0

    def plan(self, start, goal, k, reach, why):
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
        self.out.append('plan %d (%s): lattice %d by %d, %g apart, from %s toward %s: %s, %d points, %.0f checked, '
                        '%.0f left; %d probes in %d frames, %d expanded; closed: %s; met: %s' % (
                            self.plans, why, size.value, size.value, step.value, fmt(start), fmt(goal),
                            ('running', 'found', 'part of the way', 'no way')[st], points.value, length.value,
                            left.value, traces.value, frames.value, expanded.value, shut or 'none', met or 'nothing'))
        return st, pts, length.value, left.value, [blockers[i] for i in range(nb.value)]

    def journey(self, start, goal, reach, why):
        """Plans one after the other as the LOCAL stage makes them (the next lattice on no way; part of the way: the
        next from its end): (reached, where it ended, the blockers met, the way's points)"""
        at, way, met, k = start, [start], set(), 0
        while self.plans < PLANS_MAX:
            st, pts, _, _, blockers = self.plan(at, goal, k, reach, why)
            met.update(blockers)
            if st == 3:
                if k + 1 < 3:
                    k += 1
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


if __name__ == '__main__':
    unittest.main()
