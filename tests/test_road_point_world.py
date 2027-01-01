# SPDX-License-Identifier: GPL-3.0-only
"""A road point stood on counts as reached (GOTO-ROAD-POINT-UNDERFOOT-NOT-REACHED-76), judged on a build's real ground,
and every road point of the macros read against it (tools/road_point_check.py).

Leg 6 of the main quest's first rung (tests/macros/quests/main/chain_to_puzzle_box.awdbg, its fourth road point,
`call quests/main/seg_road_point -5648 -45488 323`): on the v0.0.76-dev1 and v0.0.76-dev2 images the walk stood on the
point and stopped "0 from it, in the way: nothing (it is overhead or underfoot)" four times, the last at map vf0930,
Exterior, cell -1,-6 (Ascadian Isles Region), local -388 1939 97, global -5648 -45489 389, facing S 190, tilt 0 (the
four places are STOPS below, from the run's done lines). The streamed
crossing before it had brought the frame of cell -1,-6 into the CHIM window and kept the running map vf0930, whose
terrain ends 44 map units short of the point: the walk read the map's terrain alone, took the point for one of another
map, and a walk toward another map had no arrival but a map border. f42029e1e (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75) made the
place in play the map's terrain OR a cell whose frame the window holds (aw_pathfind_rules.c AW_RouteInPlay) and gave
the far walk the point's four checks (aw_interact_rules.c AW_InteractFarAtPoint); the v0.0.76-dev2 image (84e7854)
was built without it.

LegSixRoadPoint, on the build's baked standing hull (the clipnodes the engine traces the player's box through, read as
tools/walk_route.py reads them) and with the engine's own rules (tests/aga_road_point_world.c, linked so that a tree
without them does not build): the map's terrain alone does not hold the point; the window's cell of it is -1,-6, a
frame of the build's world; with the window holding it the point is in play; under the point there is one floor, the
land, at the point's own height (the road point's Z is the ground the road is on: tools/walk_route.py writes the floor
under each point); at each of the four places the run stopped the player stood on that land, GROUND, and the point's
four checks (aw_pathfind_rules.c AW_RoutePointCredit: its height over his box's middle, his state, its floor by the
engine's surface probe, at it) count it, and the far walk's arrival takes it. On the dev2 tree's rules this module does
not build (no AW_RouteInPlay, no AW_InteractFarAtPoint): there the walk had no arrival at this point. Then the rung's
every road point judged twice, by tools/road_point_check.py and by the engine's rules for a walker standing on it: the
same verdict.

GatepassLegFour (MACRO-ROAD-POINT-UNDER-LAND-GHOSTGATE-76): the sweep's one point that would not count on the
v0.0.76-dev2 build, the last road point of the walk through Ghostgate in rungs 76 and 80 (cell 2,5), typed off the
master's land record and so 40 under the build's ground there (on that slope the floor the player's box rests on stands
44 over the record's height). On the build its point now stands on the land, the only floor of its column, and both
the sweep and the engine's rules count it; a height as far under the build's ground as the old one was, both refuse.
The ground itself came down there in v0.0.76-dev3 (TERRAIN-COLLISION-ABOVE-LAND-STEEP-BAND-75: the converted ground
follows the original land more closely, 1355.8 to 1348.2), so the old height, 1316, lies within a step of it since.

The units: the macro's (the original's global units, the debug HUD's) and the map's (a quarter of them; vf0930's origin
z is 0). The point's Z is a floor's height; dbg goto point takes it as the HUD gives a place, the box's middle
(aw_interact.c point_credit MIDDLE 1), so standing on it the point lies the box's half height (16.625 map units, 66.5
of the original's) under his middle: "17 above it" in the done line, inside the height check's 33.25.

The world tests are skipped unless AW_LOCALROUTE_WORLD names a build run folder or its chim-world (read only; the run
folder also gives the region table, image/boot/id1/world/regions.awr). AW_LOCALROUTE_WORLD_REPORT names a file for
the report:

  AW_LOCALROUTE_WORLD=/vol/ws8/build/RUN PYTHONPATH=src:tools:tests python3 -B tools/run_tests.py -p test_road_point_world.py

The rest runs everywhere: rpw_surface held to the engine's AW_PathfindPointSurface line by line, both ways; the sweep's
rules on made-up ground (a point on its ground, a step over it, under it past the probe's reach, a bridge over the road,
a point on the bridge, the water, no floor) and its reading of the macros and of the engine's numbers."""
import ctypes
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
for _p in (ROOT / 'tools', ROOT / 'src'):          # src first: the package mwad, before tools/mwad.py
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import awpoint  # noqa: E402
import road_point_check as R  # noqa: E402
from player_hull import MAXS, MINS  # noqa: E402

SCALE = 0.25                                   # map units per original unit
CELL = 8192.0                                  # an exterior cell, original units
MACRO = ROOT / 'tests' / 'macros' / 'quests' / 'main' / 'chain_to_puzzle_box.awdbg'
POINT = (-5648.0, -45488.0, 323.0)             # MACRO's leg 6, its fourth road point
LEG = 'echo ladder road: leg %d of 9,'         # the line MACRO's legs of the road from Seyda Neen to Balmora begin with
LEG6 = tuple((float(x), float(y), float(z)) for x, y, z in (   # leg 6's road points, in its order
    (-4720, -52144, 889), (-5136, -51088, 1119), (-5520, -48048, 419), (-5648, -45488, 323), (-6576, -41520, 375),
    (-6576, -37424, 434), (-5904, -35280, 694), (-5840, -34000, 518), (-5776, -33904, 495), (-5648, -33488, 536),
    (-5616, -33328, 571), (-5296, -32592, 666), (-5360, -29840, 1695), (-5296, -28464, 2042), (-5488, -28208, 1892),
    (-5552, -28144, 1841), (-5552, -27632, 1555), (-5648, -27632, 1481), (-5872, -27376, 1268), (-5904, -27344, 1239),
    (-5904, -26768, 876), (-5968, -26768, 831), (-5968, -26672, 765), (-6000, -26672, 742), (-6000, -26608, 698),
    (-6064, -26608, 653), (-6064, -26512, 589), (-6320, -26256, 389), (-6320, -26000, 362), (-6256, -25936, 367),
    (-6000, -25936, 422), (-5968, -25968, 441)))
# the waypoint file that took 77 road points' place in MACRO in v0.0.78-dev6
ARK_ROUTE = 'guild_to_arkngthand'
MAP = ('vf0930', 930)                          # the running map (its row in world/regions.awr)
WINDOW_HELD = True                             # the run: "Scene ready: vf0931, 0 ms, streamed crossing (type 1),
#                                                CHIM frame -1 -6" before the leg's walk (its console line 959)
STOPS = (('try 1', (-5645.0, -45490.0, 388.0)), ('try 2', (-5649.0, -45486.0, 390.0)),
         ('try 3', (-5646.0, -45489.0, 389.0)), ('try 4', (-5648.0, -45489.0, 389.0)))   # the run's done lines
RUN_REACH = 43.0                               # the run's "within 43": AW_RoutePointReach at its speed and frame
COVER_MARGIN = 24.0                            # aw_world.c AW_WorldContains: the cover less 24
MARGIN_PAST = 44.0                             # the run's image: the point 44 past vf0930's terrain
HALF_W, HALF_D = MAXS[:2]                      # the box's half widths (p->v.maxs): x and y differ
HALF = -MINS[2]                                # its half height
GATEPASS_MACROS = tuple(ROOT / 'tests' / 'macros' / 'quests' / 'main' / (name + '.awdbg') for name in (
    'from_ghostgate_blessed_to_ghostfence', 'from_ghostgate_blessed_to_ghostfence_unmarked',
    'from_keening_sold_to_facility'))          # rung 76, its fallback without the Mark, rung 80
GATEPASS_LEG4 = (20848.0, 41290.0)             # their stage gatepass's leg 4 end, x y (MACRO-ROAD-POINT-UNDER-LAND-...)
GATEPASS_LEG4_WAS = 1316.0                     # its height until v0.0.76-dev3
GATEPASS_LEG4_UNDER = 40.0                     # how far that lay under the ground of the v0.0.76-dev2 build there
GATEPASS_CELL = (2, 5)                         # north of Ghostgate, inside the Ghostfence (Red Mountain Region)


def region_row(run, index):
    """(name, origin xyz, core, cover) of row INDEX of RUN's world/regions.awr (AWR2, 52-byte rows from 64)"""
    for cand in (Path(run) / 'image' / 'boot' / 'id1' / 'world' / 'regions.awr',
                 Path(run).parent / 'image' / 'boot' / 'id1' / 'world' / 'regions.awr'):
        if cand.is_file():
            raw = cand.read_bytes()
            break
    else:
        raise unittest.SkipTest('no image/boot/id1/world/regions.awr beside %s' % run)
    if raw[:4] != b'AWR2' or index >= struct.unpack_from('<I', raw, 4)[0]:
        raise AssertionError('not a region table with row %d' % index)
    off = 64 + index * 52
    v = struct.unpack_from('<11f', raw, off + 8)
    return raw[off:off + 8].rstrip(b'\0').decode('ascii'), v[0:3], v[3:7], v[7:11]


FLOOR_FN = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_float, ctypes.c_float, ctypes.c_float,
                            ctypes.c_float, ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                            ctypes.POINTER(ctypes.c_int))
SWEEP_FN = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_float),
                            ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_int))

LAND_FN = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_float, ctypes.c_float, ctypes.c_float,
                           ctypes.c_float, ctypes.c_int, ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float))
WIDE = (ctypes.c_float * 2)(HALF_W, HALF_D)


def land_over(box_trace, ray_trace):
    """aw_lr_land_t over two traces (start, end) -> None or {fraction, normal}: the standing box's and a point's"""
    def land(_ctx, x, y, top, bottom, box, z, n):
        hit = (box_trace if box else ray_trace)((x, y, top), (x, y, bottom))
        if hit is None:
            return -1
        if hit['fraction'] <= 0:
            return 0
        z[0] = top + (bottom - top) * hit['fraction']
        for k in range(3):
            n[k] = hit['normal'][k]
        return 1
    return LAND_FN(land)


def leg_points(text, leg):
    """The road points TEXT (MACRO's) calls in leg LEG of the road, in its order"""
    lines = text.splitlines()
    first = next(i for i, line in enumerate(lines) if line.startswith(LEG % leg))
    out = []
    for line in lines[first + 1:]:
        if line.startswith('echo ladder '):
            break
        m = R.CALL.match(line)
        if m:
            out.append(tuple(float(v) for v in m.groups()))
    return out


def walked_files(text):
    """[(waypoint file, the points TEXT's walk of it goes to)] of every quests/main/seg_waypoint call of TEXT: all of
    them, or the stretch its options name ("run path to 88", "run path from 89 to 137")"""
    out = []
    for m in re.finditer(r'^call quests/main/seg_waypoint (\S+) "([^"]*)"', text, re.M):
        points = awpoint.read_file(ROOT / 'tests' / 'macros' / 'waypoints' / (m.group(1) + '.awpoint')).points
        first, last = re.search(r'\bfrom (\d+)', m.group(2)), re.search(r'\bto (\d+)', m.group(2))
        out.append((m.group(1), [tuple(float(v) for v in p) for p in points[
            int(first.group(1)) - 1 if first else 0:int(last.group(1)) if last else len(points)]]))
    return out


def build(tmp):
    lib = Path(tmp) / 'librpw.so'
    cmd = ['cc', '-std=gnu89', '-O1', '-fPIC', '-shared', '-Wall', '-Wextra', '-Wno-unused-parameter', '-I' + str(SRC),
           str(ROOT / 'tests' / 'aga_road_point_world.c'), str(SRC / 'aw_localroute.c'),
           str(SRC / 'aw_pathfind_rules.c'), str(SRC / 'aw_interact_rules.c'), str(SRC / 'aw_listbox_rules.c'),
           str(SRC / 'aw_aimpoint_rules.c'), str(SRC / 'mathlib.c'), '-lm', '-Wl,--no-undefined', '-o', str(lib)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise AssertionError('the rules this judges by do not build here (a tree before f42029e1e has no '
                             'AW_RouteInPlay and no AW_InteractFarAtPoint):\n' + r.stdout + r.stderr)
    lib = ctypes.CDLL(str(lib))
    lib.rpw_number.restype = ctypes.c_float
    lib.rpw_number.argtypes = [ctypes.c_char_p]
    lib.rpw_enum.argtypes = [ctypes.c_char_p]
    lib.rpw_state.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_float]
    lib.rpw_credit.argtypes = [ctypes.c_float] * 5 + [ctypes.c_int] * 4
    for f in (lib.rpw_state_name, lib.rpw_credit_name, lib.rpw_surface_name):
        f.restype = ctypes.c_char_p
    lib.rpw_reach.restype = lib.rpw_at.restype = ctypes.c_float
    lib.rpw_reach.argtypes = [ctypes.c_float] * 3
    lib.rpw_at.argtypes = [ctypes.c_float]
    lib.rpw_far_at_point.argtypes = [ctypes.c_int, ctypes.c_float, ctypes.c_float, ctypes.c_int]
    lib.rpw_surface.argtypes = [ctypes.POINTER(ctypes.c_float), ctypes.c_float, ctypes.POINTER(ctypes.c_float),
                                ctypes.POINTER(ctypes.c_float), ctypes.c_int, ctypes.POINTER(ctypes.c_float),
                                ctypes.POINTER(ctypes.c_int)]
    lib.AW_LocalSlopeFloor.argtypes = [ctypes.c_void_p, LAND_FN, ctypes.POINTER(ctypes.c_float), ctypes.c_float,
                                       ctypes.c_float, ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float)]
    lib.rpw_land.argtypes = [LAND_FN]
    lib.rpw_land.restype = None
    lib.rpw_land(LAND_FN())
    return lib


class Judge:
    """The engine's verdict for a walker whose box's middle stands at STAND (map units) on a floor of upright NZ, the
    point at POINT (map units, a box middle's height as dbg goto point takes it): (state, first, surface, verdict,
    far) as aw_interact.c point_credit and far_at_point reach them"""

    def __init__(self, lib):
        self.lib = lib
        self.at = lib.rpw_at(HALF_W)
        self.walkable, self.any_valid = lib.rpw_enum(b'expect_walkable'), lib.rpw_enum(b'expect_any_valid')

    def __call__(self, stand, nz, point):
        lib = self.lib
        state = lib.rpw_state(1, 0, nz)
        flat = math.hypot(point[0] - stand[0], point[1] - stand[1])
        dz = point[2] - stand[2]                               # aw_interact.c point_credit, MIDDLE 1
        expect = self.walkable if point[2] > R.SEA else self.any_valid   # place_expect: its middle in the water
        first = lib.rpw_credit(flat, flat, dz, RUN_REACH, self.at, 1, state, expect, lib.rpw_enum(b'surf_unprobed'))
        floor_z, kind = ctypes.c_float(), ctypes.c_int()
        surface = lib.rpw_surface((ctypes.c_float * 3)(*stand), HALF, WIDE, (ctypes.c_float * 3)(*point), 1,
                                  ctypes.byref(floor_z), ctypes.byref(kind))
        verdict = lib.rpw_credit(flat, flat, dz, RUN_REACH, self.at, 1, state, expect, surface)
        far = lib.rpw_far_at_point(1, flat, RUN_REACH, lib.rpw_counts(verdict))
        return dict(state=lib.rpw_state_name(state).decode(), first=first, surface=surface, verdict=verdict, far=far,
                    flat=flat, dz=dz, floor=floor_z.value, counts=bool(lib.rpw_counts(verdict)),
                    words='%s; %.1f from it on the level (at %.2f), %.1f %s it; first %s; the surface probe: %s (its '
                          'floor %.1f original); the four checks: %s; the far walk\'s arrival: %s' % (
                              lib.rpw_state_name(state).decode(), flat, self.at, abs(dz),
                              'above' if dz < 0 else 'below', lib.rpw_credit_name(first).decode(),
                              lib.rpw_surface_name(surface).decode(), floor_z.value / SCALE,
                              lib.rpw_credit_name(verdict).decode(), 'reached' if far else 'no'))


class WorldCase(unittest.TestCase):
    """The build's world (AW_LOCALROUTE_WORLD) and the engine's rules over it, read once per class; the class's report
    printed at its end and written to AW_LOCALROUTE_WORLD_REPORT (the second class's after the first's). No tests of
    its own: the world classes below take it"""
    reported = []

    @classmethod
    def setUpClass(cls):
        from test_local_route_world import World
        from walk_route import world_folder
        cls.run_folder = os.environ['AW_LOCALROUTE_WORLD']
        cls.world = World(cls.run_folder)
        cls.folder = Path(world_folder(cls.run_folder))
        cls.tmp = tempfile.TemporaryDirectory()
        cls.lib = build(cls.tmp.name)
        cls.callbacks = (FLOOR_FN(cls.world.floor), SWEEP_FN(cls.world.sweep))
        cls.lib.rpw_probes(*cls.callbacks)
        cls.land = land_over(cls.world.trace, cls.world.ray)
        cls.lib.rpw_land(cls.land)
        cls.judge = Judge(cls.lib)
        cls.out = []

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
        report = '\n'.join(cls.out)
        print(report)
        if os.environ.get('AW_LOCALROUTE_WORLD_REPORT'):
            with open(os.environ['AW_LOCALROUTE_WORLD_REPORT'], 'a' if WorldCase.reported else 'w',
                      encoding='utf-8') as f:
                f.write(report + '\n')
            WorldCase.reported.append(cls.__name__)


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_WORLD'), 'AW_LOCALROUTE_WORLD names no build (its CHIM world)')
class LegSixRoadPoint(WorldCase):
    def test_1_stood_on_it_counts(self):
        lib, world, out, n = self.lib, self.world, self.out, self.lib.rpw_number
        self.assertAlmostEqual(n(b'point_floor'), 2 * HALF, places=3)   # the engine's height is the hull's
        # 1. the place in play: the running map's terrain alone, then the window's cell
        name, origin, _core, cover = region_row(self.folder, MAP[1])
        self.assertEqual(name, MAP[0])
        local = [POINT[k] * SCALE - origin[k] for k in range(3)]
        in_map = all(cover[k] + COVER_MARGIN <= local[k] < cover[k + 2] - COVER_MARGIN for k in range(2))
        past = max(cover[0] + COVER_MARGIN - local[0], local[0] - (cover[2] - COVER_MARGIN),
                   cover[1] + COVER_MARGIN - local[1], local[1] - (cover[3] - COVER_MARGIN))
        home = (math.floor(origin[0] / SCALE / CELL), math.floor(origin[1] / SCALE / CELL))
        unit = CELL * SCALE                     # chim_chunks.c ChimChunks_WindowCell: CHIM_CELL_UNITS
        cell = (home[0] + math.floor((local[0] + unit / 2) / unit), home[1] + math.floor((local[1] + unit / 2) / unit))
        frames = {c for c, _ in world.baked.frames}
        in_play = lib.rpw_in_play(int(in_map), 1, int(WINDOW_HELD))
        out.append('the point global %d %d %d: %s local %.0f %.0f %.0f, %.0f past its terrain (the cover less %g); '
                   'the window\'s cell of it %d,%d (home %d,%d), a frame of the world: %s; in play: %s' % (
                       *POINT, MAP[0], *local, past, COVER_MARGIN, *cell, *home, cell in frames,
                       'yes' if in_play else 'no'))
        self.assertFalse(in_map, 'the map\'s terrain holds the point: not the run\'s case')
        self.assertAlmostEqual(past, MARGIN_PAST, delta=1.0)
        self.assertEqual(cell, (-1, -6))
        self.assertIn(cell, frames)
        self.assertEqual(in_play, 1, 'the point is not in play: the walk to it is a walk toward another map')
        # 2. the ground under the point: one floor, the land, at its height
        x, y, z = (v * SCALE for v in POINT)
        col = R.floors(world.baked.trace, x, y, z + R.REACH, z - R.REACH, HALF)
        out.append('floors under the point (feet, original units): %s' % '; '.join(
            '%.1f on %s, upright %.3f' % (f[0] / SCALE, f[1], f[2]) for f in col))
        self.assertEqual(len(col), 1, out[-1])
        feet, ref, nz = col[0]
        self.assertTrue(ref.startswith('chunk'), 'the floor under it is no land: %s' % ref)
        self.assertGreaterEqual(nz, n(b'walkable_z'))
        self.assertLessEqual(abs(feet - z), n(b'step_height'), 'the road point\'s Z is more than a step off its ground')
        # 3. at each place the run stopped: standing there, his state, the four checks, the far walk's arrival
        for label, stop in STOPS:
            sx, sy = stop[0] * SCALE, stop[1] * SCALE
            mid = world.stand(sx, sy, stop[2] * SCALE)
            self.assertIsNotNone(mid, '%s: no place to stand' % label)
            zz, nn, bb = [0.0], [0.0], [0]
            kind = world.floor(None, sx, sy, mid + 1, mid - 8, zz, nn, bb)
            self.assertEqual(kind, lib.rpw_enum(b'lr_open'), '%s: not standing on a floor' % label)
            self.assertEqual(bb[0], -1, '%s: standing on an object, not the land' % label)
            j = self.judge((sx, sy, mid), nn[0], (x, y, z))
            out.append('%s, global %d %d (his middle %.1f, feet %.1f original): %s' % (
                label, stop[0], stop[1], mid / SCALE, (mid - HALF) / SCALE, j['words']))
            self.assertEqual(j['state'], 'GROUND', out[-1])
            self.assertEqual(j['first'], lib.rpw_enum(b'credit_probe'), out[-1])
            self.assertEqual(lib.rpw_surface_name(j['surface']).decode(), 'its floor', out[-1])
            self.assertEqual(j['verdict'], lib.rpw_enum(b'credit_reached'), out[-1])
            self.assertEqual(j['far'], 1, out[-1])
        # 4. the sweep's verdict at the point is the engine's
        r = R.judge(world.baked.trace, POINT, R.engine_numbers())
        out.append('tools/road_point_check.py at it: %s (%s)' % ('counts' if r['counts'] else 'NOT COUNTED', r['why']))
        self.assertTrue(r['counts'], out[-1])

    def test_2_the_rungs_points_judged_as_the_engine_does(self):
        """Every road point of the rung (AW_ROAD_POINT_MACROS: of every macro under that folder) and every point of the
        waypoint files the rung walks: the sweep's verdict against the engine's for a walker standing on its ground at
        its x y (his middle a half height over the floor the sweep takes as its ground). Leg 6's own points
        (LEG6: SweepRules.test_the_rungs_macro_gives_leg_six_and_the_files_it_walks holds the macro to them) each have
        ground here and each count.

        Until v0.0.79 this read the road points alone and asked for more than 100 of them, before it compared any. The
        macro had 149 up to v0.0.78-dev5 and has 72 since v0.0.78-dev6, whose walk to Arkngthand goes along a waypoint
        file in place of 77 of them: the number had gone out of date, and the 77 points' ground was no longer judged"""
        n, text = R.engine_numbers(), MACRO.read_text(encoding='utf-8')
        if os.environ.get('AW_ROAD_POINT_MACROS'):
            points = [p for _, _, p in R.road_points(os.environ['AW_ROAD_POINT_MACROS'])]
            leg = ()
        else:
            points = [p for path, _, p in R.road_points(MACRO.parent) if path == MACRO]
            points += [p for _, walked in walked_files(text) for p in walked]
            leg = LEG6
        self.assertGreater(len(points), 0)
        self.assertLessEqual(set(leg), set(points))
        differ, counted, on_leg = [], 0, []
        for p in sorted(set(points)):
            r = R.judge(self.world.baked.trace, p, n)
            if r['ground'] is None or r['counts'] is None:
                continue
            x, y, z = (v * SCALE for v in p)
            feet, _ref, nz = r['ground']
            j = self.judge((x, y, feet + HALF), nz, (x, y, z))
            counted += j['counts']
            if p in leg and j['counts'] and r['counts']:
                on_leg.append(p)
            if j['counts'] != r['counts']:
                differ.append('%d %d %d: the sweep %s (%s), the engine %s' % (
                    *p, r['counts'], r['why'], j['words']))
        self.out.append('%s: %d points (%d distinct): %d counted by the engine\'s rules standing on their ground, %d of '
                        'leg 6\'s %d among them; %d judged otherwise by the sweep%s' % (
                            os.environ.get('AW_ROAD_POINT_MACROS') or 'the rung', len(points), len(set(points)),
                            counted, len(on_leg), len(leg), len(differ), ''.join('\n  ' + d for d in differ)))
        self.assertEqual(differ, [], self.out[-1])
        self.assertEqual(sorted(on_leg), sorted(leg), self.out[-1])


@unittest.skipUnless(os.environ.get('AW_LOCALROUTE_WORLD'), 'AW_LOCALROUTE_WORLD names no build (its CHIM world)')
class GatepassLegFour(WorldCase):
    """MACRO-ROAD-POINT-UNDER-LAND-GHOSTGATE-76 on a build: the last road point of the walk through Ghostgate (stage
    gatepass, leg 4 of 4, out north of the gate building: map vf1185, Exterior, cell 2,5, Red Mountain Region) in rung
    76, its fallback without the Mark and rung 80 is one point; under it the land is the only floor, within a step of
    it; the sweep and the engine's rules for a walker standing there count it. The height it had until then (1316,
    typed off the master's land record, 1312 there) lay 40 under that ground on the v0.0.76-dev2 build. A height 40
    under the ground of the build at hand neither counts (the surface probe from it finds another floor), so the rule
    this test leans on still refuses such a point. 1316 itself is judged by where that build's ground lies: refused past
    a step under it, counted within one, by the sweep and the engine alike.

    Until v0.0.79 this asked that 1316 be refused on every build. The ground there came down by 7.5 in v0.0.76-dev3
    (the land fit), which put 1316 32 under it, less than a step (34): counted since, and rightly.

    Which of the engine's three looks answers is read off the trace. A height within a step under its ground: the first
    one, from a step over it, is free and finds that ground. A height past a step: that one and the one from the height
    itself both start in the land, and then the engine looks for a slope the box rests on (AW_LocalSlopeFloor), which
    tools/road_point_check.py does not do. It finds none here, so both keep the point's own height and refuse it."""

    def looks(self, x, y, z, n):
        """The engine's looks at the place X Y Z (map units; aw_pathfind.c AW_PathfindPointSurface): the feet of the floor
        found from a step over it and from its own height, 'solid' for one that starts in the land, and the look for a
        slope, None when it finds none"""
        said, bottom = [], z - n['AW_PF_POINT_FLOOR'] - HALF
        for start in (z + n['AW_LR_STEP_HEIGHT'] + n['AW_LR_RISE_MARGIN'] + HALF, z):
            hit = self.world.trace((x, y, start), (x, y, bottom))
            said.append(None if hit is None else 'solid' if hit['fraction'] <= 0 else
                        start + (bottom - start) * hit['fraction'] - HALF)
        found = ctypes.c_float()
        slope = self.lib.AW_LocalSlopeFloor(None, self.land, (ctypes.c_float * 2)(x, y), z, HALF, WIDE,
                                            ctypes.byref(found))
        return said + [found.value - HALF if slope else None]

    def test_the_point_counts_stood_on_and_one_as_far_under_it_as_before_does_not(self):
        n, out = R.engine_numbers(), self.out
        step = n['AW_LR_STEP_HEIGHT']
        calls = [(path, i, p) for path, i, p in R.road_points(GATEPASS_MACROS[0].parent)
                 if path in GATEPASS_MACROS and p[:2] == GATEPASS_LEG4]
        self.assertEqual(sorted(path.name for path, _, _ in calls), sorted(m.name for m in GATEPASS_MACROS),
                         'one call of the point in each of the three macros')
        points = {p for _, _, p in calls}
        self.assertEqual(len(points), 1, 'the three macros give the point different heights: %s' % sorted(points))
        point = points.pop()
        x, y, z = (v * SCALE for v in point)
        cell = (math.floor(point[0] / CELL), math.floor(point[1] / CELL))
        self.assertEqual(cell, GATEPASS_CELL)
        self.assertIn(cell, {c for c, _ in self.world.baked.frames})
        col = R.floors(self.world.baked.trace, x, y, z + R.REACH, z - R.REACH, HALF)
        out.append('gatepass leg 4 end, global %d %d %d (%s): floors under it (feet, original units): %s' % (
            *point, ', '.join('%s:%d' % (path.name, i) for path, i, _ in calls),
            '; '.join('%.1f on %s, upright %.3f' % (f[0] / SCALE, f[1], f[2]) for f in col)))
        self.assertEqual(len(col), 1, out[-1])
        feet, ref, nz = col[0]
        self.assertTrue(ref.startswith('chunk'), 'the floor under it is no land: %s' % ref)
        self.assertLessEqual(abs(feet - z), step, 'the point is more than a step off its ground: ' + out[-1])
        r = R.judge(self.world.baked.trace, point, n)
        j = self.judge((x, y, feet + HALF), nz, (x, y, z))
        out.append('  the sweep: %s (%s); the engine standing on it: %s' % (
            'counts' if r['counts'] else 'NOT COUNTED', r['why'], j['words']))
        self.assertTrue(r['counts'], out[-1])
        self.assertTrue(j['counts'], out[-1])
        for label, height in (('a height as far under it as before', feet / SCALE - GATEPASS_LEG4_UNDER),
                              ('its old height', GATEPASS_LEG4_WAS)):
            old = point[:2] + (height,)
            r = R.judge(self.world.baked.trace, old, n)
            j = self.judge((x, y, feet + HALF), nz, (x, y, height * SCALE))
            out.append('  %s, %d, %.1f under that ground: the sweep %s (%s); the engine: %s' % (
                label, height, feet / SCALE - height, 'counts' if r['counts'] else 'NOT COUNTED', r['why'], j['words']))
            within = feet - height * SCALE <= step
            self.assertEqual((bool(r['counts']), j['counts']), (within, within), out[-1])
            above, own, slope = self.looks(x, y, height * SCALE, n)
            out.append('    from a step over it: %s; from itself: %s; a slope under the box: %s' % tuple(
                '%.1f' % (v / SCALE) if isinstance(v, float) else v or 'none' for v in (above, own, slope)))
            self.assertEqual(own, 'solid', out[-1])
            if within:
                self.assertAlmostEqual(above, feet, delta=.05, msg=out[-1])
            else:
                self.assertEqual((above, slope), ('solid', None), out[-1])
            if not within:
                self.assertIn('FLOOR: the surface probe finds another floor', r['why'])
        self.assertGreater(GATEPASS_LEG4_UNDER * SCALE, step)     # the first of the two is always past a step


def body(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start) + 3]


class SurfaceMirror(unittest.TestCase):
    """rpw_surface is the engine's AW_PathfindPointSurface over the probes: the same lines, both ways (a change on
    either side fails here until the other follows); and the sweep's probe takes the same numbers"""
    MAP = (('lr_floor(&lr_who,', 'io.floor(io.context,'), ('&lr_io,', '&io,'), ('p->v.origin', 'origin'),
           ('&lr_who,lr_land,', 'NULL,land,'), ('p->v.maxs', 'maxs'), ('VectorCopy(origin,end);', 'memcpy(end,origin,sizeof(end));'))

    @staticmethod
    def lines(text):
        keep = []
        for line in re.sub(r'/\*.*?\*/', '', text, flags=re.S).splitlines():
            line = line.strip()
            if line and not line.startswith(('int ', 'float ', '{', '}')) and 'lr_scene_now' not in line and \
                    'lr_probes' not in line:
                keep.append(line)
        return keep

    def test_the_probe_is_the_engines(self):
        engine = body((SRC / 'aw_pathfind.c').read_text(encoding='latin-1'), 'int AW_PathfindPointSurface(')
        shim = body((ROOT / 'tests' / 'aga_road_point_world.c').read_text(encoding='utf-8'), 'int rpw_surface(')
        mine = self.lines(engine)
        for a, b in self.MAP:
            mine = [line.replace(a, b) for line in mine]
        self.assertEqual(mine, self.lines(shim))
        # the sweep's first part of it (tools/road_point_check.py probe): the same range at the point (MIDDLE 1)
        self.assertIn('top=o+AW_LR_STEP_HEIGHT+AW_LR_RISE_MARGIN+(middle?half:0);', mine)
        self.assertIn('bottom=o-AW_PF_POINT_FLOOR-(middle?half:0);', mine)
        self.assertIn('if(k==AW_LR_SOLID)k=io.floor(io.context,point[0],point[1],o,bottom,&z,&nz,&blocker);', mine)
        self.assertIn('if(k==AW_LR_SOLID){have=1;z=o;}', mine)
        # GRID-POINT-IN-SLOPE-NOT-COUNTED-78: then, and only then, the slope the point lies in
        self.assertLess(mine.index('if(k==AW_LR_SOLID)k=io.floor(io.context,point[0],point[1],o,bottom,&z,&nz,&blocker);'),
                        mine.index('if(k==AW_LR_SOLID && AW_LocalSlopeFloor(NULL,land,point,o,half,maxs,&z)){k=AW_LR_OPEN;nz=1;}'))
        tool = (ROOT / 'tools' / 'road_point_check.py').read_text(encoding='utf-8')
        self.assertIn("top = z + n['AW_LR_STEP_HEIGHT'] + n['AW_LR_RISE_MARGIN'] + half", tool)
        self.assertIn("bottom = z - n['AW_PF_POINT_FLOOR'] - half", tool)
        self.assertIn('for start in (top, z):', tool)
        # a goto point is judged as a box middle's height (point_credit MIDDLE 1 in spot_frame and far_at_point, and
        # where the assisted teleport ends); a waypoint walk's point that follows the ground at the player's own
        # height, every other point at its own (ground_at, AWPOINT-FOLLOWGROUND-77)
        glue = (SRC / 'aw_interact.c').read_text(encoding='latin-1')
        self.assertEqual(glue.count('credit=point_credit(p,ix.aim,1,NULL,IX_SPOT_KEY,'), 1)
        self.assertEqual(glue.count('credit=point_credit(p,ground_at(p,ix.aim,level),1,NULL,IX_SPOT_KEY,'), 1)
        self.assertEqual(glue.count('credit=point_credit(p,ground_at(p,at,level),1,NULL,IX_SPOT_KEY,'), 1)
        self.assertEqual(glue.count('credit=point_credit(p,at,1,NULL,IX_SPOT_KEY,'), 0)
        ground = glue[glue.index('static const float *ground_at('):]
        self.assertIn('if(!ix.ground)return at;', ground[:ground.index('\n}')])


class Faces:
    """Made-up ground of faces, each a plane (its height at the point X0 Y0, its rise to the east and to the north) over
    the ground where every edge holds (a x + b y >= c, from X0 Y0), the last face there on top (a face that ends where
    the next begins is cut there): a ray meets the ground under it, the player's box (its two half widths) rests on the
    highest of what is under its footprint. Worked out from the footprint's own corners, not by the rule under test.
    CEILING: the free height over the standing box, under a ceiling that follows the ground (None: none)"""

    def __init__(self, x0, y0, faces, ceiling=None):
        self.x0, self.y0, self.faces, self.ceiling = x0, y0, faces, ceiling

    @staticmethod
    def normal(east, north):
        up = 1 / math.sqrt(1 + east * east + north * north)
        return -east * up, -north * up, up

    def ground(self, x, y):
        x, y, found = x - self.x0, y - self.y0, None
        for z, east, north, edges in self.faces:
            if all(a * x + b * y >= c for a, b, c in edges):
                found = z + east * x + north * y, self.normal(east, north)
        return found

    def rest(self, x, y):
        """(the box's middle standing at X Y, what it rests on) or None"""
        x, y, best = x - self.x0, y - self.y0, None
        corners = [(x + i * HALF_W, y + j * HALF_D) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for z, east, north, edges in self.faces:
            shape = corners
            for a, b, c in edges:                      # the footprint cut to the face's own ground
                kept = []
                for p, q in zip(shape, shape[1:] + shape[:1]):
                    dp, dq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
                    if dp >= 0:
                        kept.append(p)
                    if (dp >= 0) != (dq >= 0):
                        t = dp / (dp - dq)
                        kept.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
                shape = kept
            for p in shape:
                h = z + east * p[0] + north * p[1]
                if best is None or h > best[0] + 1e-9:
                    # by the box's own corner on the face; by an edge of the ground the box's level underside
                    best = h, self.normal(east, north) if p in corners else (0.0, 0.0, 1.0)
        return best and (best[0] + HALF, best[1])


class PointInSlope(unittest.TestCase):
    """GRID-POINT-IN-SLOPE-NOT-COUNTED-78: the engine's surface rule (rpw_surface, held to it above) over made-up ground
    (Faces). The numbers are the Balmora Guild of Fighters' stairs (map bmfighters, Interior, cell "Balmora, Guild of
    Fighters"), traced in the room as it is installed: the grid's point 30 at local 248 66 -62, the stairs 0.7071 upright
    and 7.53 over it, the box's middle there at -30.52. A route point is a feet's height (MIDDLE 0)"""
    X, Y, Z = POINT = (248.0, 66.0, -62.0)

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.lib = build(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.lib.rpw_land(LAND_FN())
        cls.tmp.cleanup()

    def surface(self, faces, x=0.0, y=0.0):
        """The rule's answer for the walker standing X Y off the point, and the height it gives the point's floor over
        the point"""
        self.probes = self.rays = 0

        def drop(at, top, bottom, box):
            if at is None or at[0] < bottom:
                return -1
            if at[0] > top or (box and faces.ceiling is not None and top > at[0] + faces.ceiling):
                return 0
            return 1

        def floor(_ctx, fx, fy, top, bottom, z, nz, blocker):
            self.probes += 1
            blocker[0] = -1
            at = faces.rest(fx, fy)
            k = drop(at, top, bottom, 1)
            if k == 1:
                z[0], nz[0] = at[0], at[1][2]
            return self.lib.rpw_enum({1: b'lr_open', 0: b'lr_solid', -1: b'lr_drop'}[k])

        def land(_ctx, fx, fy, top, bottom, box, z, n):
            self.probes += 1
            self.rays += not box
            at = faces.rest(fx, fy) if box else faces.ground(fx, fy)
            k = drop(at, top, bottom, box)
            if k == 1:
                z[0] = at[0]
                n[0], n[1], n[2] = at[1]
            return k

        def sweep(_ctx, _a, _b, blocker):
            blocker[0] = -1
            return 1
        keep = (FLOOR_FN(floor), SWEEP_FN(sweep), LAND_FN(land))
        self.lib.rpw_probes(*keep[:2])
        self.lib.rpw_land(keep[2])
        stand = (ctypes.c_float * 3)(self.X + x, self.Y + y, faces.rest(self.X + x, self.Y + y)[0])
        found, kind = ctypes.c_float(), ctypes.c_int()
        got = self.lib.rpw_surface(stand, HALF, WIDE, (ctypes.c_float * 3)(*self.POINT), 0, ctypes.byref(found),
                                   ctypes.byref(kind))
        return self.lib.rpw_surface_name(got).decode(), found.value - self.Z

    @classmethod
    def ground(cls, *faces, **more):
        """FACES with their heights over the point's own"""
        return Faces(cls.X, cls.Y, [(cls.Z + z, east, north, edges) for z, east, north, edges in faces], **more)

    @classmethod
    def slope(cls, over, rise=1.0, turn=0.0, **more):
        """Ground OVER the point under it, falling to the east (TURN degrees round) by RISE a unit"""
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        return cls.ground((over, -rise * c, -rise * s, ()), **more)

    def test_the_made_up_stairs_are_the_rooms(self):
        self.assertAlmostEqual(self.slope(7.53).rest(self.X, self.Y)[0], -30.52, delta=.01)
        self.assertAlmostEqual(self.slope(7.53).ground(self.X, self.Y)[0], self.Z + 7.53, delta=.01)

    def test_on_the_stairs_at_the_point_and_short_of_it(self):
        for x in (0.0, -1.0, 1.0, 3.0, -7.0):
            name, over = self.surface(self.slope(7.53), x)
            self.assertEqual(name, 'its floor', x)
            self.assertAlmostEqual(over, 7.53 + HALF_W, delta=.1)

    def test_a_slope_that_falls_any_way(self):
        for turn in range(0, 360, 15):
            for over in (0.0, 4.0, 7.53):
                self.assertEqual(self.surface(self.slope(over, turn=turn))[0], 'its floor', (turn, over))

    def test_a_raised_ramp_only_the_side_touches(self):
        # a level floor at the point's height, a ramp beginning 6.82 to the east of it, 14.9 over the floor there
        ledge = self.ground((0, 0, 0, ()), (8.055, 1, 0, [(1, 0, 6.82)]))
        for x in (-1.0, -4.0, -8.0):
            self.assertEqual(self.surface(ledge, x)[0], 'its floor', x)     # beside it, on the point's own floor
        for x in (1.0, 3.0):
            self.assertEqual(self.surface(ledge, x)[0], 'another floor', x)
        self.assertAlmostEqual(self.surface(ledge, -1.0)[1], 0, delta=.01)

    def test_a_raised_ramp_across_the_corner(self):
        # it begins across the box's north-east corner: the box moved half a width west, or south, still touches it
        ledge = self.ground((0, 0, 0, ()), (8, math.sqrt(.5), math.sqrt(.5), [(1, 1, 6.5)]))
        self.assertAlmostEqual(ledge.rest(self.X, self.Y)[0] - HALF - self.Z, 18.2106, places=3)
        self.assertAlmostEqual(ledge.ground(self.X, self.Y)[0], self.Z)
        self.assertEqual(self.surface(ledge, -4.25, -4.25)[0], 'its floor')
        self.assertEqual(self.surface(ledge, 1.0)[0], 'another floor')

    def test_a_raised_ramp_under_the_corner_alone(self):
        # a level floor 4 over the point, a ramp of 45 degrees whose plane goes through the ground under the middle and that
        # begins at the corner: the slope would explain the box's height, the ramp's end is a jump of over a step
        t = math.sqrt(.5)
        for i, j in ((1, 1), (1, -1), (-1, 1), (-1, -1)):
            for begins in (12.1, 12.5, 13.0, 13.5, 14.0, 14.2, 14.4):
                self.assertGreater(begins * t, self.lib.rpw_number(b'step_height'))
                ledge = self.ground((4, 0, 0, ()), (4, i * t, j * t, [(i, j, begins)]))
                self.assertGreater(ledge.rest(self.X, self.Y)[0] - HALF - self.Z, 14)
                self.assertEqual(self.surface(ledge)[0], 'another floor', (i, j, begins))
        ledge = self.ground((4, 0, 0, ()), (4, t, t, [(1, 1, 13.5)]))
        self.assertEqual(self.surface(ledge, 1.0)[0], 'another floor')
        self.assertEqual(self.surface(ledge, -1.0)[0], 'its floor')
        # the same slope from the middle on, or from anywhere on the way without a jump: the place's own floor
        for begins in (0.0, 3.0, 6.0, 9.0, 12.0):
            ramp = self.ground((4, 0, 0, ()), (4 - begins * t, t, t, [(1, 1, begins)]))
            self.assertEqual(self.surface(ramp)[0], 'its floor', begins)

    def test_a_crate_beside_the_point(self):
        # a level floor 2 over the point, a level top 8 over that floor from 3 east of it on: less than a step, and no slope
        crate = self.ground((2, 0, 0, ()), (10, 0, 0, [(1, 0, 3)]))
        self.assertAlmostEqual(crate.rest(self.X, self.Y)[0] - HALF - self.Z, 10)
        self.assertEqual(self.surface(crate)[0], 'another floor')

    def test_a_bank_too_steep_between_the_point_and_the_boxs_side(self):
        # stairs under the middle, a bank too steep to walk from 1 to 5 east of it, the level the box stands on above it
        for rise, name in ((1.5, 'another floor'), (1.0, 'its floor')):
            bank = self.ground((4, 1, 0, [(-1, 0, -1)]), (5 - rise, rise, 0, [(1, 0, 1), (-1, 0, -5)]),
                               (5 + 4 * rise, 0, 0, [(1, 0, 5)]))
            self.assertEqual(self.surface(bank)[0], name, rise)

    def test_the_boxs_two_widths(self):
        # the ground under the point a step over it at most, whichever way it falls: x and y are not alike
        self.assertNotEqual(HALF_W, HALF_D)
        step = self.lib.rpw_number(b'step_height')
        for turn in (0, 45, 90, 135, 180, 270):
            self.assertEqual(self.surface(self.slope(step - .1, turn=turn))[0], 'its floor', turn)
            self.assertEqual(self.surface(self.slope(step + .1, turn=turn))[0], 'another floor', turn)

    def test_a_turn_of_the_stairs(self):
        # two faces under the box, as at the point 113 of ri2eb8679f5b (local -51 51 -116): the ground 6.345 over the
        # point, the box carried by the other face 4.0 over that
        turn = self.ground((6.345, -.5712, 0, ()), (6.345 + .0128, -.5712, -.5712, [(0, -1, 7.0)]))
        self.assertAlmostEqual(self.slope(6.345, .5712).rest(self.X, self.Y)[0] - HALF - self.Z, 10.526, places=2)
        self.assertGreater(turn.rest(self.X, self.Y)[0], self.slope(6.345, .5712).rest(self.X, self.Y)[0])
        self.assertEqual(self.surface(turn)[0], 'its floor')

    @classmethod
    def upto(cls, over, rise, edge):
        """A slope rising to the east by RISE a unit, OVER the point at it, up to a level floor from EDGE on"""
        return cls.ground((over, rise, 0, [(-1, 0, -edge)]), (over + rise * edge, 0, 0, [(1, 0, edge)]))

    @classmethod
    def foot(cls, over, rise, edge):
        """A level floor OVER the point, a slope rising to the east by RISE a unit from EDGE on"""
        return cls.ground((over, 0, 0, [(-1, 0, -edge)]), (over - rise * edge, rise, 0, [(1, 0, edge)]))

    def test_the_top_and_the_foot_of_the_stairs(self):
        # the box carried by the floor the stairs run up to, or by the stairs that begin beside the point
        for over in (0.0, 4.0, 8.0):
            for edge in (1.0, 4.0, 7.0):
                for ground in (self.upto(over, 1, edge), self.foot(over, 1, edge)):
                    for x in (0.0, -2.0, 2.0):
                        self.assertEqual(self.surface(ground, x)[0], 'its floor', (over, edge, x))
        self.assertAlmostEqual(self.surface(self.upto(8, 1, 7))[1], 15, delta=.01)
        self.assertAlmostEqual(self.surface(self.foot(8, 1, 1))[1], 8 + HALF_W - 1, delta=.01)

    def test_a_slope_too_steep_under_the_box_or_under_the_point(self):
        self.assertEqual(self.surface(self.upto(8, 1.3, 5))[0], 'another floor')
        self.assertEqual(self.surface(self.foot(8, 1.3, 1))[0], 'another floor')
        self.assertEqual(self.surface(self.upto(8, 1.3, 1))[0], 'another floor')     # under the point's own middle alone
        self.assertEqual(self.surface(self.upto(8, 1.0, 1))[0], 'its floor')

    def test_a_tilted_top_over_the_point_is_another_floor(self):
        # a face 20 degrees from level that carries the box 12.5 over the point's height, whichever way it falls
        rise = math.tan(math.radians(20))
        for turn in (0, 45, 90, 200):
            c, s = abs(math.cos(math.radians(turn))), abs(math.sin(math.radians(turn)))
            top = self.slope(12.5 - (HALF_W * c + HALF_D * s) * rise, rise, turn)
            self.assertAlmostEqual(top.rest(self.X, self.Y)[0] - self.Z - HALF, 12.5, places=3)
            self.assertEqual(self.surface(top)[0], 'another floor', turn)

    def test_a_level_top_over_the_point_is_another_floor(self):
        self.assertEqual(self.surface(self.ground((15.4, 0, 0, ())))[0], 'another floor')

    def test_no_ground_straight_under_it(self):
        # a slope with a hole where the point is: nothing under the box's middle
        hole = self.ground((7.53, -1, 0, [(-1, 0, 3.0)]))
        self.assertIsNone(hole.ground(self.X, self.Y))
        self.assertEqual(self.surface(hole)[1], 0)

    def test_a_slope_too_steep_to_walk_is_not_taken(self):
        self.assertEqual(self.surface(self.slope(5.0, 1.3))[0], 'another floor')
        self.assertEqual(self.rays, 0)                       # seen on the slope he would rest on: no ray for it

    def test_the_stairs_under_a_low_ceiling(self):
        for room in (8.0, 4.0, 2.0):
            self.assertEqual(self.surface(self.slope(7.53, ceiling=room))[0], 'its floor', room)
        # no room to stand there: the point keeps its own height, as one by a counter does
        self.assertEqual(self.surface(self.slope(7.53, ceiling=-1.0))[1], 0)

    def test_the_most_probes(self):
        most = int(self.lib.rpw_number(b'slope_probes'))
        self.surface(self.slope(7.53, ceiling=-1.0))         # every start tried, none free: no ray
        self.assertEqual((self.probes - 2, self.rays), (most - 9, 0))
        self.surface(self.slope(7.53))                       # open stairs: two drops, one start, a ray and four on
        self.assertEqual((self.probes, self.rays), (8, 5))
        for turn in range(0, 360, 15):
            for room in (8.0, 4.0, 2.0):
                self.surface(self.slope(7.53, turn=turn, ceiling=room))
                self.assertLessEqual(self.probes - 2, most, (turn, room))
        self.surface(self.ground((0, 0, 0, ())))
        self.assertEqual(self.probes, 1)                     # a point he can stand on: its one drop, as before

    def test_a_point_on_a_level_floor_as_before(self):
        self.assertEqual(self.surface(self.ground((0, 0, 0, ())))[0], 'its floor')


class Ground:
    """Made-up ground for the sweep (map units, the box already grown in, as the baked standing hull is): the land at
    LAND under a box middle's HALF, and SOLIDS (x0, y0, x1, y1, z0, z1, reference) in the box middle's space; traced by
    quarter-unit steps as tests/test_walk_route.py's Scene"""

    def __init__(self, land=80.0, solids=()):
        self.land, self.solids = land, list(solids)

    def solid(self, p):
        for b in self.solids:
            if b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3] and b[4] <= p[2] <= b[5]:
                return b
        return 'chunk 0,0' if p[2] < self.land + HALF else None

    def trace(self, s, e):
        n = max(1, int(math.dist(s, e) / 0.25))
        for k in range(n + 1):
            p = tuple(s[i] + (e[i] - s[i]) * k / n for i in range(3))
            what = self.solid(p)
            if what is not None:
                return {'fraction': (k - 1) / n if k else 0.0, 'normal': (0.0, 0.0, 1.0),
                        'reference': what if what == 'chunk 0,0' else what[6]}
        return None


class SweepRules(unittest.TestCase):
    N = R.engine_numbers()

    def verdict(self, ground, z_original):
        return R.judge(ground.trace, (0.0, 0.0, z_original), self.N)

    def test_the_engines_numbers(self):
        self.assertAlmostEqual(self.N['AW_PF_POINT_FLOOR'], 2 * HALF, places=3)
        self.assertEqual(self.N['AW_LR_STEP_HEIGHT'], 8.5)
        self.assertEqual(self.N['AW_LR_WALKABLE_Z'], 0.69)
        self.assertEqual(self.N['AW_PF_SURF_SAME_Z'], 2.0)
        self.assertEqual(self.N['AW_LR_RISE_MARGIN'], 0.5)

    def test_on_its_ground_counts(self):
        r = self.verdict(Ground(), 320)
        self.assertTrue(r['counts'], r['why'])
        self.assertEqual(r['flags'], [])
        self.assertLess(abs(r['d']), 1.5)
        self.assertEqual(r['ground'][1], 'chunk 0,0')

    def test_a_step_over_it_counts_and_is_listed(self):
        r = self.verdict(Ground(), 360)       # 40 over its ground: past a step (34), within the height check
        self.assertTrue(r['counts'], r['why'])
        self.assertEqual(r['flags'], ['off a step'])
        r = self.verdict(Ground(), 386)       # its Z the box's middle standing there (a place off the HUD)
        self.assertTrue(r['counts'], r['why'])
        self.assertEqual(r['flags'], ['off a step', 'its Z a box middle (a place off the HUD), not the floor'])

    def test_a_passage_under_the_land(self):
        """A floor under the land within the probe's reach (a tunnel, a gate's arch): the point on it counts there,
        and is listed as counted on a floor other than the nearest to its Z"""
        cave = (-64.0, -64.0, 64.0, 64.0, 60.0, 90.0, None)    # free space, carved out of the land below
        g = Ground()
        land = g.solid

        def solid(p):
            if cave[0] <= p[0] <= cave[2] and cave[1] <= p[1] <= cave[3] and cave[4] <= p[2] <= cave[5]:
                return None
            return land(p)
        g.solid = solid
        # 60 under the land, 87 over the passage's floor (60 - 16.625 map units): the probe's start over it is in the
        # land, from its own height it finds the passage; standing on the land it would find another floor
        r = self.verdict(g, 260)
        self.assertEqual(len(r['floors']), 2)
        for got, want in zip([f[0] for f in r['floors']], [80.0, 60.0 - HALF]):
            self.assertAlmostEqual(got, want, delta=0.3)      # the made-up trace's quarter-unit steps
        self.assertTrue(r['counts'], r['why'])
        self.assertAlmostEqual(r['ground'][0], 60.0 - HALF, delta=0.3)
        self.assertEqual(r['flags'], ['off a step', 'the floor nearest its Z is not the one it counts on'])

    def test_under_it_within_the_probes_reach_counts(self):
        r = self.verdict(Ground(), 290)       # 30 under: the probe starts over his middle (9 map units' slack)
        self.assertTrue(r['counts'], r['why'])
        self.assertEqual(r['flags'], [])

    def test_under_it_past_the_probes_reach_is_not_counted(self):
        r = self.verdict(Ground(), 260)       # 60 under: the probe starts inside the land, from the point: solid
        self.assertFalse(r['counts'])
        self.assertIn('FLOOR: the surface probe finds another floor', r['why'])
        self.assertIn('off a step', r['flags'])

    def test_a_bridge_over_the_road(self):
        bridge = (-64.0, -64.0, 64.0, 64.0, 133.375, 171.625, 'bridge 1')   # its deck 150 to 155, 70 over the land
        r = self.verdict(Ground(solids=[bridge]), 320)
        self.assertTrue(r['counts'], r['why'])
        self.assertEqual([f[1] for f in r['floors']], ['bridge 1', 'chunk 0,0'])
        self.assertEqual(r['ground'][1], 'chunk 0,0')
        on = self.verdict(Ground(solids=[bridge]), 620)   # a point on the deck: counts, on a placed model
        self.assertTrue(on['counts'], on['why'])
        self.assertIn('on a placed model (bridge 1)', on['flags'])

    def test_the_water_and_no_floor(self):
        r = self.verdict(Ground(land=-40.0), -160)
        self.assertIsNone(r['counts'])                  # a swim's: not judged by the walk's rules
        self.assertIn('in the water', r['flags'])
        r = self.verdict(Ground(land=-5000.0), 320)
        self.assertFalse(r['counts'])
        self.assertIn('no floor', r['flags'])

    def test_shipped_with_the_builder(self):
        listed = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('tools/road_point_check.py', 'tests/test_road_point_world.py', 'tests/aga_road_point_world.c'):
            self.assertIn('"%s"' % name, listed, '%s is not in tools/release-files.json' % name)
        docs = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('`tools/road_point_check.py --world BUILD`', docs)

    def test_the_macros_calls(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / 'quests'
            d.mkdir()
            (d / 'a.awdbg').write_text('# call quests/main/seg_road_point 1 2 3\ncall quests/main/seg_road_point 304 '
                                       '-60496 1086\n  call quests/main/seg_road_point -5648 -45488 323  # leg 6\n'
                                       'call quests/main/seg_road_point 1 2\ndbg goto point 1 2 3 run path\n'
                                       # an escort's point (ESCORT-FOLLOW-QUESTS-IN-PLAY-74): the follower named after
                                       # it, quoted when it has a space; without one it is no call
                                       'call quests/side/seg_follower_road_point -1552 -57200 1149 itermerel\n'
                                       'call quests/side/seg_follower_road_point 5 6 7 "sinnammu mirpal"  # a leg\n'
                                       'call quests/side/seg_follower_road_point 1 2 3\n',
                                       encoding='utf-8')
            got = R.road_points(tmp)
        self.assertEqual([(p.name, i, xyz) for p, i, xyz in got],
                         [('a.awdbg', 2, (304.0, -60496.0, 1086.0)), ('a.awdbg', 3, (-5648.0, -45488.0, 323.0)),
                          ('a.awdbg', 6, (-1552.0, -57200.0, 1149.0)), ('a.awdbg', 7, (5.0, 6.0, 7.0))])
        # the library's own: the rung's leg 6 point among them (line 259 in the dev2 image, 260 since a menu row), and
        # every road point of the Mages Guild's escort of Itermerel to Pelagiad
        lib = R.road_points(ROOT / 'tests' / 'macros')
        self.assertIn(POINT, [p for path, _, p in lib if path == MACRO])
        escort = ROOT / 'tests' / 'macros' / 'quests' / 'guilds' / 'itermerel_to_pelagiad.awdbg'
        said = [x for x in escort.read_text(encoding='utf-8').splitlines()
                if x.startswith(('call quests/side/seg_follower_road_point ', 'call quests/main/seg_road_point '))]
        self.assertEqual(len([p for path, _, p in lib if path == escort]), len(said))
        self.assertGreater(sum(1 for x in said if 'seg_follower_road_point' in x), 70)

    def test_the_rungs_macro_gives_leg_six_and_the_files_it_walks(self):
        """What the world test above compares, held here where it runs without a build: leg 6 is LEG6, POINT its fourth;
        each of the road's legs 2 to 8 has points; every road point of the macro is one of theirs; and the waypoint
        files it walks are read, the one to Arkngthand to its last walked point, 137"""
        text = MACRO.read_text(encoding='utf-8')
        self.assertEqual(leg_points(text, 6), list(LEG6))
        self.assertEqual(LEG6[3], POINT)
        legs = [leg_points(text, leg) for leg in range(2, 9)]
        self.assertTrue(all(legs), [len(x) for x in legs])
        self.assertEqual([p for leg in legs for p in leg],
                         [p for path, _, p in R.road_points(MACRO.parent) if path == MACRO])
        files = walked_files(text)
        self.assertEqual(len(files), text.count('\ncall quests/main/seg_waypoint '))
        self.assertTrue(all(points for _, points in files), [(name, len(points)) for name, points in files])
        self.assertEqual([len(points) for name, points in files if name == ARK_ROUTE], [88, 49])


if __name__ == '__main__':
    unittest.main()
