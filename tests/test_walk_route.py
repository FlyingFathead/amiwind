# SPDX-License-Identifier: GPL-3.0-only
"""The walk's points over cells with no path grid (tools/walk_route.py; GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75), on made-up
ground: a test scene that answers floor() and trace() as audit_walkability.Scene does (frame-local map units, the
player's box already grown into its solids, as in the baked standing hull). Both walkers (ROUTE-CLEARANCE-COST-77):
the classes of the ways run walker v1 (the planner as it was) and again walker v2 (the default), and v1's routes on
the scenes below are compared with the ones kept in walk_route_v1_fixture.json, made by the planner before v2."""
import json
import math
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):          # src first: the package mwad, before tools/mwad.py
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import walk_route as W  # noqa: E402
from player_hull import MINS, STEP_HEIGHT, WALKABLE_Z  # noqa: E402


class Scene:
    """GROUND(x, y): the land's height (map units); BOXES: solids (x0, y0, x1, y1, z0, z1, reference), map units, the
    box already grown in; traced by quarter-unit steps."""

    def __init__(self, ground=lambda x, y: 0.0, boxes=()):
        self.ground, self.boxes = ground, list(boxes)

    def solid(self, p):
        for b in self.boxes:
            if b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3] and b[4] <= p[2] <= b[5]:
                return b
        if p[2] < self.ground(p[0], p[1]) - MINS[2] - 1e-9:
            return 'chunk 0,0'
        return None

    def normal(self, p, what, before):
        if what != 'chunk 0,0':                # a box: its top when the trace came from above it, else a side
            return (0.0, 0.0, 1.0) if before is not None and before[2] > what[5] else (1.0, 0.0, 0.0)
        e = 0.25
        gx = (self.ground(p[0] + e, p[1]) - self.ground(p[0] - e, p[1])) / (2 * e)
        gy = (self.ground(p[0], p[1] + e) - self.ground(p[0], p[1] - e)) / (2 * e)
        n = math.sqrt(gx * gx + gy * gy + 1)
        return (-gx / n, -gy / n, 1 / n)

    def trace(self, s, e):
        n, before = max(1, int(math.dist(s, e) / 0.25)), None
        for k in range(n + 1):
            p = tuple(s[i] + (e[i] - s[i]) * k / n for i in range(3))
            what = self.solid(p)
            if what is not None:
                return {'fraction': (k - 1) / n if k else 0.0, 'normal': self.normal(p, what, before),
                        'reference': what if what == 'chunk 0,0' else what[6]}
            before = p
        return None

    def floor(self, point, drop):
        hit = self.trace(point, (point[0], point[1], point[2] - drop))
        out = {'point': list(point), 'status': 'unsupported'}
        if hit:
            out.update(hit)
            out['height'] = point[2] - drop * hit['fraction']
            out['status'] = 'blocked' if hit['fraction'] == 0 else \
                'supported' if hit['normal'][2] >= WALKABLE_Z else 'steep'
        return out


def wall(x0, y0, x1, y1, ref):
    """A solid from original-unit corners, through the body (map units)."""
    return (x0 * W.SCALE, y0 * W.SCALE, x1 * W.SCALE, y1 * W.SCALE, -100.0, 400.0, ref)


class Decks(Scene):
    """A Scene whose floor() is worked out, not stepped: the first top a straight drop meets, as Scene.floor finds it
    (the long drops of --levels from UPPER over the land)."""

    def floor(self, point, drop):
        out = {'point': list(point), 'status': 'unsupported'}
        what = self.solid(point)
        if what is not None:
            out.update(fraction=0.0, height=point[2], status='blocked',
                        reference=what if what == 'chunk 0,0' else what[6])
            return out
        x, y, z = point
        tops = [(b[5], b) for b in self.boxes if b[0] <= x <= b[2] and b[1] <= y <= b[3] and z - drop <= b[5] < z]
        land = self.ground(x, y) - MINS[2]
        if z - drop <= land < z:
            tops.append((land, 'chunk 0,0'))
        if not tops:
            return out
        top, what = max(tops, key=lambda t: t[0])
        normal = (0.0, 0.0, 1.0) if what != 'chunk 0,0' else self.normal((x, y, top), what, None)
        out.update(fraction=(z - top) / drop, height=top, normal=normal,
                   reference=what if what == 'chunk 0,0' else what[6],
                   status='supported' if normal[2] >= WALKABLE_Z else 'steep')
        return out


def planned(scene, start, goal, box, goal_ref=None, land=None, grid=(), segment=W.SEGMENT, walker=None):
    land = land or (lambda x, y: scene.ground(x * W.SCALE, y * W.SCALE) / W.SCALE)
    g = W.Ground(scene, land, box)
    plan = W.Plan(g, start, goal, goal_ref, grid, walker=walker)
    nodes = plan.way()
    return g, plan, nodes, (plan.thin(nodes, segment) if nodes else None)


class WalkerCase(unittest.TestCase):
    """A class of tests run with WALKER as the plans' default walker (W.DEFAULT_WALKER for the test, then back)."""
    WALKER = 'v1'

    def setUp(self):
        self.default = W.DEFAULT_WALKER
        W.DEFAULT_WALKER = self.WALKER

    def tearDown(self):
        W.DEFAULT_WALKER = self.default


class Lines(unittest.TestCase):
    def test_a_line_crosses_side_neighbours_and_names_its_corners(self):
        nodes, corners = W.line_nodes((0, 0), (3, 2))
        self.assertEqual(nodes, [(0, 0), (1, 0), (1, 1), (2, 1), (2, 2), (3, 2)])
        self.assertEqual(corners, [])
        nodes, corners = W.line_nodes((0, 0), (3, 1))     # through the corner of (1, 0), (2, 0), (1, 1), (2, 1)
        self.assertEqual(nodes, [(0, 0), (1, 0), (2, 0), (2, 1), (3, 1)])
        self.assertEqual(corners, [(1, 1)])
        nodes, corners = W.line_nodes((0, 0), (2, 2))
        self.assertEqual(nodes, [(0, 0), (1, 0), (1, 1), (2, 1), (2, 2)])
        self.assertEqual(corners, [(0, 1), (1, 2)])
        self.assertEqual(W.line_nodes((4, 4), (1, 4))[0], [(4, 4), (3, 4), (2, 4), (1, 4)])
        self.assertEqual(W.line_nodes((2, 2), (2, 2)), ([(2, 2)], []))
        for a, b in (((0, 0), (5, -3)), ((-2, 7), (6, 1)), ((3, 3), (-4, -9))):
            nodes = W.line_nodes(a, b)[0]
            self.assertEqual((nodes[0], nodes[-1]), (a, b))
            self.assertTrue(all(abs(p[0] - q[0]) + abs(p[1] - q[1]) == 1 for p, q in zip(nodes, nodes[1:])))

    def test_the_walks_limits_are_the_engines(self):
        quakedef = (ROOT / 'engine/aga/src/quakedef.h').read_text(encoding='utf-8', errors='replace')
        self.assertEqual(float(re.search(r'#define\s+AW_WALKABLE_Z\s+([0-9.]+)', quakedef).group(1)), WALKABLE_Z)
        self.assertAlmostEqual(W.SLOPE_RISE, math.tan(math.acos(WALKABLE_Z)))
        self.assertEqual(STEP_HEIGHT, 8.5)
        import inspect
        from chim.validate import frame_of_point
        self.assertIn('0.25', inspect.getsource(frame_of_point))          # the frame's local units: SCALE
        self.assertEqual(W.SCALE, 0.25)
        from chim.collision import FrameScene
        self.assertTrue(callable(FrameScene.floor) and callable(FrameScene.trace))


class Ways(WalkerCase):
    def test_open_ground_is_one_straight_stretch(self):
        g, plan, nodes, kept = planned(Scene(), (0, 0), (1024, 0), (-256, -256, 1280, 256))
        self.assertEqual(len(kept), 2)
        self.assertEqual(plan.judge(kept)[0][2:], (0, 0, 0))                  # no stop, none beside, none swum
        self.assertLess(abs(g.at(kept[-1])[0] - 1024), W.LATTICE)

    def test_a_wall_across_the_line_is_gone_round_through_its_gap(self):
        scene = Scene(boxes=[wall(480, -1024, 544, 160, 7)])
        g, plan, nodes, kept = planned(scene, (0, 0), (1024, 0), (-256, -1024, 1280, 1024))
        self.assertIsNotNone(kept)
        self.assertTrue(all(r[2] == 0 for r in plan.judge(kept)), plan.judge(kept))
        self.assertGreater(max(g.at(n)[1] for n in kept), 160)                 # round its north end
        straight = plan.judge([kept[0], kept[-1]])
        self.assertGreater(straight[0][2], 0)                                  # the straight line stops at it
        self.assertEqual(g.edge(g.index(464, 0), g.index(496, 0)), 7)          # and names it

    def test_no_corner_cut_between_two_solids_meeting_at_a_corner(self):
        # two blocks meet at a corner on the diagonal; the box cannot pass between them
        scene = Scene(boxes=[wall(0, 64, 256, 512, 1), wall(256, -512, 512, 64, 2)])
        g, plan, nodes, kept = planned(scene, (128, -256), (384, 256), (-128, -768, 768, 768))
        for p, q in zip(nodes, nodes[1:]):
            self.assertIsNone(g.edge(p, q))
        self.assertTrue(all(r[2] == 0 for r in plan.judge(kept)))
        self.assertFalse(plan.open(g.index(240, 48), g.index(272, 80), near=False))

    def test_steep_ground_is_gone_round_and_a_walkable_slope_is_walked(self):
        def cone(x, y):                       # a hill steeper than the walk takes (52 degrees), map units
            return max(0.0, 1.3 * (60.0 - math.hypot(x - 128.0, y)))
        g, plan, nodes, kept = planned(Scene(cone), (0, 0), (1024, 0), (-256, -768, 1280, 768))
        self.assertTrue(all(r[2] == 0 and r[1] < 46.4 for r in plan.judge(kept)), plan.judge(kept))
        self.assertEqual(g.node(g.index(512, 0))[0], 'steep')
        self.assertGreater(plan.judge([kept[0], kept[-1]])[0][2], 0)

        def bump(x, y):                       # a hill the walk takes (44 degrees), with flat ground round it
            return max(0.0, 0.966 * (60.0 - math.hypot(x - 128.0, y)))
        g, plan, nodes, kept = planned(Scene(bump), (0, 0), (1024, 0), (-256, -768, 1280, 768))
        self.assertLess(math.degrees(math.atan(plan.steepest(nodes))), 40)     # the search goes round it
        self.assertGreater(len(kept), 2)                                        # and thinning keeps it round
        self.assertTrue(all(r[1] <= 40 for r in plan.judge(kept)), plan.judge(kept))
        self.assertGreater(plan.judge([kept[0], kept[-1]])[0][1], 41)           # the straight line: over the hill
        self.assertFalse(plan.open(kept[0], kept[-1], rise=W.THIN_RISE))

        def ramp(x, y):                       # 38 degrees, walked straight up
            return 0.78 * min(max(x - 32.0, 0.0), 128.0)
        g, plan, nodes, kept = planned(Scene(ramp), (0, 0), (1024, 0), (-256, -256, 1280, 256))
        self.assertEqual(len(kept), 2)
        self.assertGreater(plan.judge(kept)[0][1], 36)

        def wall_ramp(x, y):                  # 42 degrees: walkable, climbed in turns no steeper than the margin
            return 0.9 * min(max(x - 32.0, 0.0), 128.0)
        g, plan, nodes, kept = planned(Scene(wall_ramp), (0, 0), (1024, 0), (-256, -256, 1280, 256))
        rows = plan.judge(kept)
        self.assertGreater(len(kept), 2)
        self.assertTrue(all(r[1] <= 40 and r[2] == 0 for r in rows), rows)
        self.assertAlmostEqual(g.feet(kept[-1]), 0.9 * 128 / W.SCALE, delta=2)  # up on the top

    def test_water_is_not_walked(self):
        scene = Scene()
        def land(x, y):                       # a pond on the line, below the water line
            return -200.0 if math.hypot(x - 512, y) < 256 else 0.0
        g, plan, nodes, kept = planned(scene, (0, 0), (1024, 0), (-256, -768, 1280, 768), land=land)
        self.assertTrue(all(r[2] == 0 for r in plan.judge(kept)))
        self.assertEqual(g.node(g.index(512, 0))[0], 'water')
        self.assertTrue(all(math.hypot(g.at(n)[0] - 512, g.at(n)[1]) >= 256 for n in nodes))

    def test_a_deck_over_the_water_is_walked(self):
        def land(x, y):                       # a river across the whole box, below the water line
            return -200.0 if 384 < x < 640 else 0.0
        box = (-256, -768, 1280, 768)
        self.assertIsNone(planned(Scene(), (0, 0), (1024, 0), box, land=land)[2])         # no bridge, no way
        # a bridge 96 wide over it, its deck 16 above the banks (4 map units: a step on), its ends on the banks
        deck = (320 * W.SCALE, -48 * W.SCALE, 704 * W.SCALE, 48 * W.SCALE, -100.0, -MINS[2] + 4.0, 11)
        g, plan, nodes, kept = planned(Scene(boxes=[deck]), (0, -400), (1024, -400), box, land=land)
        self.assertIsNotNone(nodes, plan.why)
        over = [n for n in nodes if 384 < g.at(n)[0] < 640]
        self.assertTrue(over and all(abs(g.at(n)[1]) <= 48 for n in over))
        self.assertTrue(all(abs(g.feet(n) - 16) <= 2 for n in over), [g.feet(n) for n in over])   # on the deck
        self.assertEqual(g.node(g.index(512, 400))[0], 'water')
        self.assertTrue(all(r[2] == 0 for r in plan.judge(kept)))

    def test_a_stair_over_a_wall_is_climbed_and_the_walls_top_stays_out_of_reach(self):
        # a wall across the whole box (map units: x 120-136, its top 45), a stair of 6-unit steps up over it and down
        # again (x 88-168, y -40..40); the steps from the third on start the first drop inside their hull
        tops = [(88, 22.625), (96, 28.625), (104, 34.625), (112, 40.625), (120, 46.625), (128, 46.625), (136, 40.625),
                (144, 34.625), (152, 28.625), (160, 22.625)]
        stair = [(x, -40.0, x + 8.0, 40.0, -100.0, z, 30 + k) for k, (x, z) in enumerate(tops)]
        wall = (120.0, -400.0, 136.0, 400.0, -100.0, 45.0, 7)
        box = (-256, -768, 1280, 768)
        land = lambda x, y: 0.0                                                # noqa: E731
        g = W.Ground(Scene(boxes=stair + [wall]), land, box)
        plan = W.Plan(g, (0, 0), (1024, 0))
        nodes = plan.way()
        self.assertIsNotNone(nodes, plan.why)
        self.assertEqual(g.node(g.index(512, 0))[0], 'raised')                # the top step, over the wall
        self.assertAlmostEqual(max(g.feet(n) for n in nodes), 120, delta=2)
        self.assertTrue(all(r[2] == 0 for r in plan.judge(plan.thin(nodes))))
        self.assertEqual(g.node(g.index(512, 600))[0], 'raised')              # the wall's top, away from the stair
        self.assertIsNotNone(g.edge(g.index(448, 600), g.index(480, 600)))     # out of reach from the ground
        self.assertTrue(g.near_block(g.index(448, 600)))                       # and a wall beside the ground
        self.assertFalse(g.near_block(g.index(432, 0)))                        # a stair's next step is not
        # the same wall with no stair: no way over it
        g = W.Ground(Scene(boxes=[wall]), land, box)
        self.assertIsNone(W.Plan(g, (0, 0), (1024, 0)).way())

    def test_a_bridge_s_ramp_that_ends_a_step_above_the_road_is_walked(self):
        # WALK-ROUTE-RAMP-END-STEP-78: the Hlaalu bridge south of Balmora (reference 32836, cell -3,-3): its ramp comes
        # down at 29 degrees and ends 20 units above the road, 36 units over one lattice step of 32, more than a step
        # (34) and the walkable slope over it (33.6): no step of the walk is higher than 20 units
        half, bank = -MINS[2], 5.0                                             # map units; a river x 100-200, a bank each side

        def bridge(end):
            # a deck x 96-204, 30 over the banks, a ramp each side falling 0.56 a unit, its end END above the bank
            top = lambda x: 30.0 - 0.56 * max(0.0, 96.0 - x, x - 204.0)        # noqa: E731

            class Bridge(Decks):
                def ramp(self, x, y):
                    return bank + top(x) if abs(y) <= 24.0 and top(x) >= end else None

                def solid(self, p):
                    t = self.ramp(p[0], p[1])
                    if t is not None and t - 12.0 - half <= p[2] < t + half - 1e-9:
                        return (0, 0, 0, 0, 0, 0, 77)
                    return super().solid(p)

                def floor(self, point, drop):
                    x, y, z = point
                    t = self.ramp(x, y)
                    if t is None or not z - drop <= t + half <= z or self.solid(point):
                        return super().floor(point, drop)
                    return {'point': list(point), 'status': 'supported', 'height': t + half, 'reference': 77,
                            'fraction': (z - t - half) / drop, 'normal': (0.49, 0.0, 0.87)}
            return Bridge(ground=lambda x, y: bank if not 100 < x < 200 else -40.0)
        box = (-512, -512, 1712, 512)
        land = lambda x, y: bank / W.SCALE if not 400 < x < 800 else -160.0    # noqa: E731
        g = W.Ground(bridge(5.5), land, box)
        rises = [(abs(g.feet(n) - g.feet((n[0] + 1, n[1]))), n) for n in (g.index(x, 0) for x in range(160, 1040, 32))]
        most, n = max(rises)
        self.assertGreater(most, max(STEP_HEIGHT / W.SCALE, 32 * W.SLOPE_RISE))   # the lattice step over the ramp's end
        self.assertIsNone(g.edge(n, (n[0] + 1, n[1])))
        for start, goal in (((0, 0), (1200, 0)), ((1200, 0), (0, 0))):
            plan = W.Plan(g, start, goal)
            nodes = plan.way()
            self.assertIsNotNone(nodes, plan.why)
            self.assertTrue(all(r[2] == 0 for r in plan.judge(plan.thin(nodes))))
        # the same bridge with its ramp cut off 9 map units up, 36 units: more than a step, no way over it
        g = W.Ground(bridge(9.0), land, box)
        self.assertIsNone(W.Plan(g, (0, 0), (1200, 0)).way())

    def test_a_ledge_and_a_slope_over_the_limits_stay_closed(self):
        # what the closer look must not open: a sheer ledge of 40 units, and ground at 50 degrees (38 units a step)
        box = (-512, -256, 1024, 256)
        for ground in (lambda x, y: 0.0 if x < 60 else 10.0,
                       lambda x, y: min(100.0, max(0.0, (x - 60) * math.tan(math.radians(50))))):
            land = lambda x, y, at=ground: at(x * W.SCALE, y * W.SCALE) / W.SCALE    # noqa: E731
            g = W.Ground(Scene(ground=ground), land, box)
            self.assertIsNone(W.Plan(g, (0, 0), (800, 0)).way())

    def test_a_ramp_over_the_ground_is_walked_with_levels(self):
        # a deck high over flat ground (map units: x 200-300, y -40..40, its top 100 over the ground), the ground walked
        # under it; a ramp of slabs up to it from x 40, 5 units up a slab of 8 (32 degrees), each 4 thick, open ground
        # under the higher ones (the solids grown by the box's half height)
        half = -MINS[2]
        slabs = [(40.0 + 8 * k, -40.0, 48.0 + 8 * k, 40.0, 5.0 * (k + 1) - 4 - half, 5.0 * (k + 1) + half, 40 + k)
                 for k in range(20)]
        deck = (200.0, -40.0, 300.0, 40.0, 100.0 - 4 - half, 100.0 + half, 9)
        box = (-256, -384, 1280, 384)
        land = lambda x, y: 0.0                                                # noqa: E731
        scene = Decks(boxes=slabs + [deck])
        g = W.Ground(scene, land, box, levels=True)
        plan = W.Plan(g, (0, 0), (1024, 0), start_z=0.0, goal_z=400.0)
        nodes = plan.way()
        self.assertIsNotNone(nodes, plan.why)
        self.assertAlmostEqual(g.feet(nodes[-1]), 400, delta=2)               # on the deck, not under it
        self.assertTrue(any(len(n) == 3 for n in nodes))
        kept = plan.thin(nodes)
        rows = plan.judge(kept)
        self.assertTrue(all(r[2] == 0 for r in rows), rows)
        self.assertLessEqual(max(r[1] for r in rows), 40)
        self.assertAlmostEqual(g.feet(kept[-1]), 400, delta=2)
        under = g.index(688, 0)                                                # the ramp's 17th slab, over open ground
        self.assertEqual(g.levels(under), [under, (*under, 1)])
        self.assertEqual(g.node(under)[0], 'supported')
        self.assertAlmostEqual(g.feet(under), 0, delta=1)                      # the ground under it, still walked
        self.assertAlmostEqual(g.feet((*under, 1)), 340, delta=2)              # and the ramp over it
        self.assertFalse(plan.open(under, (*under, 1), near=False))           # no step between them
        side, off = g.index(1024, 144), g.index(1024, 176)                    # the deck's edge and the ground beside
        self.assertIsNotNone(g.edge((*side, 1), off))                         # not stepped off
        self.assertTrue(g.near_block((*side, 1)))
        self.assertFalse(g.near_block((*g.index(1024, 0), 1)))
        # without --levels: the ground only, under the deck
        g = W.Ground(scene, land, box)
        nodes = W.Plan(g, (0, 0), (1024, 0)).way()
        self.assertIsNotNone(nodes)
        self.assertFalse(any(len(n) == 3 for n in nodes))
        self.assertAlmostEqual(g.feet(nodes[-1]), 0, delta=1)
        self.assertEqual(g.levels(under), [under])
        # with --levels, the goal at the ground's height: under the deck
        g = W.Ground(scene, land, box, levels=True)
        nodes = W.Plan(g, (0, 0), (1024, 0), start_z=0.0, goal_z=0.0).way()
        self.assertAlmostEqual(g.feet(nodes[-1]), 0, delta=1)

    def test_a_swim_only_when_asked_and_no_dry_way_and_never_silent(self):
        def land(x, y):                       # a river across the whole box, no bridge
            return -200.0 if 384 < x < 640 else 0.0
        box = (-256, -768, 1280, 768)
        pier = (480 * W.SCALE, 96 * W.SCALE, 544 * W.SCALE, 160 * W.SCALE, -100.0, 400.0, 12)   # a post in it

        def planned(swim, boxes=(pier,)):
            g = W.Ground(Scene(boxes=list(boxes)), land, box, swim=swim)
            plan = W.Plan(g, (0, 0), (1024, 0))
            return g, plan, plan.way()
        g, plan, nodes, said = W.dry_first(planned, False)
        self.assertIsNone(nodes)                                               # not asked: no way, no swim
        self.assertEqual(g.node(g.index(512, 0))[0], 'water')
        g, plan, nodes, said = W.dry_first(planned, True)
        self.assertIn('planned one that swims', said)
        self.assertIn('no dry way', said)
        self.assertEqual(g.node(g.index(512, 0))[0], 'swim')
        self.assertEqual(g.node(g.index(512, 128))[0], 'blocked')            # the post, at the water line
        kept = plan.thin(nodes)
        rows = plan.judge(kept)
        self.assertAlmostEqual(sum(r[4] for r in rows), 256, delta=2 * W.LATTICE)   # straight across, no more
        self.assertTrue(all(r[2] == 0 for r in rows))
        fish = {5: ('slaughterfish_small', (512.0, 300.0, -60.0), 'creature'),
                6: ('kagouti', (512.0, 5000.0, 0.0), 'creature'),
                7: ('ex_level_fish', (600.0, -900.0, -80.0), 'leveled creature')}
        notes = W.swim_notes(g, kept, rows, fish)
        self.assertEqual(len(notes), sum(1 for r in rows if r[4] > 0))
        text = ' '.join(notes.values())
        self.assertIn('SWIM', text)
        self.assertIn('creature slaughterfish_small 5 at 512 300 -60', text)
        self.assertIn('leveled creature ex_level_fish 7', text)
        self.assertNotIn('kagouti', text)                                      # far from the line
        self.assertIn('no creature placed', ' '.join(W.swim_notes(g, kept, rows, {}).values()))
        k = min(notes)
        lines = W.macro_lines([g.at(n) + (0.0,) for n in kept], None, {k: notes[k]})
        at = lines.index(W.SEG_POINT % (*[round(v) for v in g.at(kept[k])], 0))
        self.assertTrue(lines[at - 1].startswith('# ') and all(len(t) <= 118 for t in lines))
        self.assertIn('# SWIM', '\n'.join(lines))
        # a bridge over it: the dry way, and the swim not needed
        deck = (320 * W.SCALE, -48 * W.SCALE, 704 * W.SCALE, 48 * W.SCALE, -100.0, -MINS[2] + 4.0, 11)
        g, plan, nodes, said = W.dry_first(lambda swim: planned(swim, (deck,)), True)
        self.assertIsNotNone(nodes)
        self.assertIn('not needed', said)
        self.assertEqual(sum(r[4] for r in plan.judge(plan.thin(nodes))), 0)

    def test_a_known_start_starts_by_it_and_a_reference_within_the_escape(self):
        scene = Scene()
        land = lambda x, y: 0.0                                                # noqa: E731
        g = W.Ground(scene, land, (-256, -256, 1280, 256))
        near = W.Plan(g, (0, 0), (1024, 0), start_radius=64).way()
        self.assertLessEqual(math.hypot(*g.at(near[0])), 64)
        far = W.Plan(g, (0, 0), (1024, 0)).way()
        self.assertLessEqual(math.hypot(*g.at(far[0])), W.ESCAPE)
        self.assertGreater(math.hypot(*g.at(far[0])), 64)                     # the nearest the goal it may

    def test_long_stretches_are_cut_at_the_segment(self):
        g, plan, nodes, kept = planned(Scene(), (0, 0), (3000, 0), (-256, -256, 3300, 256), segment=1024)
        rows = plan.judge(kept)
        self.assertGreaterEqual(len(rows), 3)
        self.assertTrue(all(r[0] <= 1024 for r in rows))

    def test_the_way_ends_where_the_straight_walk_meets_only_the_reference(self):
        # a sign (reference 363600) at the goal, a fence (9) west of it: the way ends east, past the fence's end
        scene = Scene(boxes=[wall(1008, -16, 1040, 16, 363600), wall(944, -160, 960, 160, 9)])
        g, plan, nodes, kept = planned(scene, (0, 0), (1024, 0), (-256, -768, 1600, 768), goal_ref=363600)
        end = g.at(kept[-1])
        self.assertLessEqual(math.hypot(end[0] - 1024, end[1]), W.ESCAPE)
        self.assertTrue(g.reaches(kept[-1], (1024, 0), 363600))
        self.assertFalse(g.reaches(g.index(912, 0), (1024, 0), 363600))      # behind the fence

    def test_a_low_reference_with_a_top_is_still_the_way_s_end(self):
        # a house front (363600) 400 units high: its top is a floor the second drop finds, out of reach from the
        # ground, and the edge onto it names the house, so the way still ends at it
        house = (1008 * W.SCALE, -64 * W.SCALE, 1104 * W.SCALE, 64 * W.SCALE, -100.0, 100.0, 363600)
        g, plan, nodes, kept = planned(Scene(boxes=[house]), (0, 0), (1040, 0), (-256, -768, 1600, 768),
                                       goal_ref=363600)
        self.assertEqual(g.node(g.index(1040, 0))[0], 'raised')
        self.assertEqual(g.edge(g.index(976, 0), g.index(1008, 0)), 363600)
        self.assertTrue(g.reaches(kept[-1], (1040, 0), 363600))

    def test_a_path_grid_link_is_preferred(self):
        # a block on the line, the same way round either side; a grid link along the side the plan without it left
        scene = Scene(boxes=[wall(448, -192, 576, 192, 5)])
        box = (-256, -768, 1280, 768)
        land = lambda x, y: 0.0                                                # noqa: E731
        g = W.Ground(scene, land, box)
        side = 1 if min(g.at(n)[1] for n in W.Plan(g, (0, 0), (1024, 0)).way()) < -192 else -1
        grid = set(W.line_nodes(g.index(0, side * 240), g.index(1024, side * 240))[0])
        nodes = W.Plan(g, (0, 0), (1024, 0), None, grid).way()
        self.assertGreater(max(side * g.at(n)[1] for n in nodes), 192)        # round the grid's side
        self.assertGreater(sum(1 for n in nodes if n in grid), 10)

    def test_no_way_says_so(self):
        scene = Scene(boxes=[wall(480, -2000, 544, 2000, 7)])
        g, plan, nodes, kept = planned(scene, (0, 0), (1024, 0), (-256, -512, 1280, 512))
        self.assertIsNone(nodes)
        self.assertIn('no way', plan.why)


class Descend(WalkerCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (rung 77): --descend, the way DOWN what the walk does not go up (a ledge
    dropped off, ground too steep to stand on slid down), one way only, within the height asked for and under the
    game's fall damage line, each named. On the v0.0.75-dev11 hull the valley from the Ghostgate Shrine meets Citadel
    Vemynal's valley only over such a band (about -3000 74700, cell -1,9)."""

    @staticmethod
    def plan(ground, start, goal, descend):
        scene = Scene(ground)
        g = W.Ground(scene, lambda x, y: ground(x * W.SCALE, y * W.SCALE) / W.SCALE, (-256, -256, 1280, 256))
        plan = W.Plan(g, start, goal, descend=descend)
        return g, plan, plan.way()

    def test_a_ledge_is_dropped_off_one_way_and_only_when_asked(self):
        def ledge(x, y):                      # a cliff across the whole box, 240 units down, map units, over the water
            return 200.0 if x < 128.0 else 140.0
        g, plan, nodes = self.plan(ledge, (0, 0), (1024, 0), 0.0)
        self.assertIsNone(nodes)                                               # not asked: no way, as before
        self.assertEqual(g.edge(g.index(496, 0), g.index(528, 0)), 'rise')
        g, plan, nodes = self.plan(ledge, (0, 0), (1024, 0), 300.0)
        self.assertIsNotNone(nodes)
        kept = plan.thin(nodes)
        down = [(a, b) for a, b in zip(kept, kept[1:]) if (a, b) in plan.descents]
        self.assertEqual(len(down), 1)
        lost, slid = plan.descents[down[0]]
        self.assertAlmostEqual(lost, 240.0, delta=1.0)
        self.assertEqual(slid, 0)
        self.assertTrue(all(r[2] == 0 for r in plan.judge(kept)), plan.judge(kept))
        notes = W.descent_notes(plan, kept)
        text = ' '.join(notes.values())
        self.assertIn('DESCENT 240 units down', text)
        self.assertIn('dropped off a ledge', text)
        self.assertIn('one way', text)
        k = min(notes)
        lines = W.macro_lines([g.at(n) + (g.feet(n),) for n in kept], None, {k: notes[k]})
        at = lines.index(W.SEG_POINT % (*[round(v) for v in g.at(kept[k])], round(g.feet(kept[k]))))
        self.assertTrue(lines[at - 1].startswith('# ') and all(len(t) <= 118 for t in lines))
        self.assertIn('# DESCENT 240', '\n'.join(lines[:at]))
        self.assertIsNone(self.plan(ledge, (0, 0), (1024, 0), 200.0)[2])      # more than asked for
        self.assertIsNone(self.plan(ledge, (1024, 0), (0, 0), 300.0)[2])      # never up it

    def test_steep_ground_is_slid_down_but_not_over_a_hump_across_it(self):
        def slope(x, y, hump=0.0):            # 60 degrees down from x 128 to 168 (map units), 277 units in all
            h = 200.0 - 1.732 * min(max(x - 128.0, 0.0), 40.0)
            if 140.0 <= x <= 164.0:           # a hump across the slope, rising over the slid ground before it but
                h += hump * (1.0 - abs(x - 152.0) / 12.0)   # its crest still under the top's height
            return h
        g, plan, nodes = self.plan(slope, (0, 0), (1024, 0), 0.0)
        self.assertIsNone(nodes)
        self.assertEqual(g.node(g.index(560, 0))[0], 'steep')
        g, plan, nodes = self.plan(slope, (0, 0), (1024, 0), 300.0)
        self.assertIsNotNone(nodes)
        kept = plan.thin(nodes)
        down = [plan.descents[(a, b)] for a, b in zip(kept, kept[1:]) if (a, b) in plan.descents]
        self.assertEqual(len(down), 1)
        self.assertAlmostEqual(down[0][0], 277.0, delta=2.0)
        self.assertGreaterEqual(down[0][1], 4)                                 # slid over the steep nodes
        self.assertIn('slid down', ' '.join(W.descent_notes(plan, kept).values()))
        self.assertIsNone(self.plan(slope, (1024, 0), (0, 0), 300.0)[2])      # never up it
        humped = lambda x, y: slope(x, y, 38.0)                                # noqa: E731
        self.assertLess(humped(152.0, 0.0), 200.0)                             # under the top's height
        g, plan, nodes = self.plan(humped, (0, 0), (1024, 0), 300.0)
        self.assertIsNone(nodes)                                               # the hump stops the slide

    def test_the_drop_is_held_under_the_fall_damage_line(self):
        import contextlib
        import io
        self.assertEqual(W.FALL_DAMAGE_MIN, 400.0)
        for bad in ('400', '-1'):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                W.main(['--data-files', 'x', '--world', 'y', '--from', '0', '0', '--to', '1', '1', '--descend', bad])


class EngineRoute(WalkerCase):
    """GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the route the engine itself plans for a walk (aw_pathfind_rules.c AW_RoutePlan,
    engine_route), and the stretches cut where it would leave the line for a grid far off it (engine_split)."""
    # a grid by a town east of a long walk north: three points in a row, linked both ways (rung 1's leg 5 in cell
    # -1,-7 on v0.0.75-dev11: its grid's first point 3537 from the walk's start, its last 4280 from its end)
    TOWN = {(0, 0): ([(4000.0, 4000.0, 0.0), (4000.0, 4200.0, 0.0), (4000.0, 4400.0, 0.0)], [[1], [0, 2], [1]])}

    def test_straight_when_the_line_is_shorter_than_the_way_to_the_grid(self):
        kind, length, first, n = W.engine_route(self.TOWN, (1000, 1000, 0), (1000, 2000, 0))
        self.assertEqual((kind, round(length), n), ('straight', 1000, 0))
        self.assertIsNone(W.engine_detour(self.TOWN, (1000, 1000, 0), (1000, 2000, 0)))
        # no grid in the cells of the walk: straight, whatever its length
        self.assertEqual(W.engine_route({}, (0, 0, 0), (0, 7000, 0))[0], 'straight')
        self.assertEqual(W.engine_route(self.TOWN, (-9000, 100, 0), (-9000, 7000, 0))[0], 'straight')

    def test_a_far_grid_is_walked_to_and_back_and_named_a_detour(self):
        a, b = (1000, 1000, 0), (1000, 6000, 0)
        kind, length, first, n = W.engine_route(self.TOWN, a, b)
        self.assertEqual((kind, n), ('grid', 3))
        self.assertAlmostEqual(first, math.dist(a, (4000, 4000, 0)))
        self.assertAlmostEqual(length, first + 400 + math.dist((4000, 4400, 0), b))
        why = W.engine_detour(self.TOWN, a, b)
        self.assertIn('by 3 grid points where the line is 5000, its first point 4243 away', why)
        # a grid beside the walker is a road, not a detour: the town's streets from its gate
        self.assertIsNone(W.engine_detour(self.TOWN, (3900, 3900, 0), (4100, 5500, 0)))
        self.assertEqual(W.engine_route(self.TOWN, (3900, 3900, 0), (4100, 5500, 0))[0], 'grid')

    def test_the_cells_of_a_route_and_their_seams(self):
        # two cells' grids whose points meet across their border: joined, the route ends in the far one
        two = {(0, 0): ([(7000.0, 100.0, 0.0), (8100.0, 100.0, 0.0)], [[1], [0]]),
               (1, 0): ([(8250.0, 100.0, 50.0), (9500.0, 100.0, 0.0)], [[1], [0]])}
        a, b = (6900, 200, 0), (9600, 200, 0)
        self.assertEqual(W.engine_route(two, a, b)[3], 4)
        # 200 apart in height: no seam, the route stops at the border and the rest is straight
        high = dict(two)
        high[(1, 0)] = ([(8250.0, 100.0, 200.0), (9500.0, 100.0, 0.0)], [[1], [0]])
        self.assertEqual(W.engine_route(high, a, b)[3], 2)
        # only the cells of the rectangle from the walker's to the target's are read
        self.assertEqual(W.engine_route(two, (6900, 200, 0), (7900, 200, 0))[3], 2)
        # wider than four cells: a window at a time
        self.assertEqual(W.engine_route(two, (100, 100, 0), (4 * 8192 + 100, 100, 0))[0], 'window')

    def test_a_detour_is_cut_at_a_walked_point_of_its_line(self):
        # open ground in cell 0,0, a walk 3000 north; a grid 1600 east of it (the engine reads the grids of the
        # rectangle of cells from the walker's to the target's: the walk and the grid in the same cell)
        grids = {(0, 0): ([(2600.0, 200.0, 0.0), (2600.0, 2800.0, 0.0)], [[1], [0]])}
        g, plan, nodes, kept = planned(Scene(), (1000, 0), (1000, 3000), (744, -256, 1256, 3256))
        self.assertEqual(len(kept), 2)
        at = [(*g.at(n), g.feet(n)) for n in kept]
        self.assertIsNotNone(W.engine_detour(grids, *at))
        out, cut, left = W.engine_split(plan, kept, grids, set(nodes))
        self.assertEqual((len(out), cut, left), (3, 1, []))
        self.assertLess(abs(g.at(out[1])[1] - (at[0][1] + at[1][1]) / 2), 64)   # by the middle of the line
        self.assertLess(abs(g.at(out[1])[0] - 1000), 64)
        for p, q in zip(out, out[1:]):
            self.assertEqual(W.engine_route(grids, (*g.at(p), g.feet(p)), (*g.at(q), g.feet(q)))[0], 'straight')
            self.assertTrue(plan.open(p, q, set(nodes)))
        # with no grid there, nothing is cut
        self.assertEqual(W.engine_split(plan, kept, {}, set(nodes))[1:], (0, []))


class Output(unittest.TestCase):
    def test_macro_lines_and_their_place_words(self):
        from macro_library import parse_place
        lines = W.macro_lines([(-6300.4, -69250.6, 86.2)], lambda p: 'exterior base cell "-1,-9" region '
                              '"Bitter Coast Region" global %d %d %d' % (round(p[0]), round(p[1]), round(p[2])))
        self.assertEqual(lines[-1], 'call quests/main/seg_road_point -6300 -69251 86')
        place = parse_place(lines[0][len('#% place: '):])
        self.assertEqual((place['cell'], place['region'], place['global'], place['type'], place['game']),
                         ('-1,-9', 'Bitter Coast Region', [-6300, -69251, 86], 'exterior', 'base'))
        self.assertEqual(W.macro_lines([(1, 2, 3)]), ['call quests/main/seg_road_point 1 2 3'])
        self.assertEqual(W.macro_lines([(1, 2, 3), (4, 5, 6)], notes={1: 'SWIM 40 units'}),
                         ['call quests/main/seg_road_point 1 2 3', '# SWIM 40 units',
                          'call quests/main/seg_road_point 4 5 6'])

    def test_the_masters_land_is_bilinear_over_its_cells(self):
        rows = [[float(x * 10 + y) for x in range(65)] for y in range(65)]
        land = W.MasterLand({(0, 0): rows, (1, 0): [[640.0 + x * 10 + y for x in range(65)] for y in range(65)]})
        self.assertEqual(land(0, 0), 0.0)
        self.assertEqual(land(128, 256), 12.0)
        self.assertAlmostEqual(land(64, 64), 5.5)
        self.assertEqual(land(8192 + 128, 0), 650.0)                          # the next cell
        self.assertIsNone(land(-1, 0))

    def test_a_place_is_traced_in_the_nearest_frame_that_holds_its_cell(self):
        baked = W.Baked.__new__(W.Baked)
        baked.world, baked.by_cell = Path('world'), {}
        baked.frames = [((0, 0), 'frames/x+00/y+00/frame.ccf'), ((3, 0), 'frames/x+03/y+00/frame.ccf')]
        span = 2048 * 3                       # map units: three cells each way of the frame's centre
        baked.heads = {k: {'low': (-span, -span), 'grain': 256, 'nx': 2 * span // 256, 'ny': 2 * span // 256,
                           'centre': (cell[0] * 8192.0 + 4096, cell[1] * 8192.0 + 4096)}
                       for k, (cell, _) in enumerate(baked.frames)}
        at = lambda cx, cy: ((cx * 8192 + 100) * W.SCALE, (cy * 8192 + 100) * W.SCALE)   # noqa: E731
        self.assertEqual(baked.frame(*at(0, 0)), 0)
        self.assertEqual(baked.frame(*at(1, 0)), 0)
        self.assertEqual(baked.frame(*at(2, 0)), 1)       # nearer the second frame's cell
        self.assertEqual(baked.frame(*at(4, 0)), 1)
        with self.assertRaises(SystemExit):
            baked.frame(*at(9, 0))                        # outside both, with the edge kept
        self.assertEqual(baked.names(), ['frames/x+00/y+00/frame.ccf', 'frames/x+03/y+00/frame.ccf'])

    def test_a_big_frame_holds_a_cell_beyond_the_25_nearest_frame_cells(self):
        # WALK-ROUTE-FRAME-LOOKUP-NEAREST-25-75: cell 1,-9 lies inside the Vivec frame 4,-12 (its ground spans cells
        # 0.62 to 7.38 and -14.38 to -7.62), whose cell is farther than 25 others; those hold nothing here
        baked = W.Baked.__new__(W.Baked)
        baked.world, baked.by_cell = Path('world'), {}
        near = [(cx, cy) for cx in range(-4, 7) for cy in range(-14, -3)
                if (cx - 1) ** 2 + (cy + 9) ** 2 < 18]
        self.assertGreaterEqual(len(near), 25)
        baked.frames = [(c, 'frames/small/%d_%d.ccf' % c) for c in near] + [((4, -12), 'frames/x+04/y-12/frame.ccf')]
        half = 3.38 * 8192 * W.SCALE
        baked.heads = {k: {'low': (0.0, 0.0), 'grain': 256, 'nx': 1, 'ny': 1, 'centre': (c[0] * 8192.0, c[1] * 8192.0)}
                       for k, (c, _) in enumerate(baked.frames)}
        baked.heads[len(near)] = {'low': (-half, -half), 'grain': 256, 'nx': math.ceil(2 * half / 256),
                                  'ny': math.ceil(2 * half / 256), 'centre': (4 * 8192.0, -11 * 8192.0)}
        self.assertEqual(baked.frame((1 * 8192 + 100) * W.SCALE, (-9 * 8192 + 100) * W.SCALE), len(near))
        self.assertEqual(baked.names(), ['frames/x+04/y-12/frame.ccf'])

    @unittest.skipUnless(os.environ.get('AMIWIND_WALK_ROUTE_WORLD'),
                         'AMIWIND_WALK_ROUTE_WORLD names no built CHIM world (a build run, its chim-world or its chim)')
    def test_cell_1_minus_9_is_traced_in_the_vivec_frame_of_a_built_world(self):
        # WALK-ROUTE-FRAME-LOOKUP-NEAREST-25-75 on the real index: cells 1-2, -9 to -14 west of Vivec
        baked = W.Baked(W.world_folder(os.environ['AMIWIND_WALK_ROUTE_WORLD']))
        for cell in ((1, -9), (2, -14)):
            k = baked.frame((cell[0] * 8192 + 4096) * W.SCALE, (cell[1] * 8192 + 4096) * W.SCALE)
            self.assertEqual(baked.frames[k][0], (4, -12), cell)

    def test_the_world_folder_is_found_from_a_run_its_world_or_its_chim(self):
        with tempfile.TemporaryDirectory() as d:
            run = Path(d)
            (run / 'chim-world' / 'chim').mkdir(parents=True)
            (run / 'chim-world' / 'chim' / 'world.cwi').write_bytes(b'')
            want = run / 'chim-world'
            for given in (run, want, want / 'chim'):
                self.assertEqual(W.world_folder(given), want)
            with self.assertRaises(SystemExit):
                W.world_folder(run / 'nothing')


class WaysV2(Ways):
    """The same ways with walker v2 (ROUTE-CLEARANCE-COST-77): every rule of the walk holds; two tests differ, where
    v2's one cost model chooses otherwise than v1 did."""
    WALKER = 'v2'

    def test_steep_ground_is_gone_round_and_a_walkable_slope_is_walked(self):
        def cone(x, y):
            return max(0.0, 1.3 * (60.0 - math.hypot(x - 128.0, y)))
        g, plan, nodes, kept = planned(Scene(cone), (0, 0), (1024, 0), (-256, -768, 1280, 768))
        self.assertTrue(all(r[2] == 0 and r[1] < 46.4 for r in plan.judge(kept)), plan.judge(kept))
        self.assertGreater(plan.judge([kept[0], kept[-1]])[0][2], 0)
        # 38 degrees: v1's thinning straightened the search's way into one climb straight up (no steeper than the
        # 40-degree line); in v2 a line replaces the way only when it costs no more, and the climb straight up costs
        # more (STEEP_COST over 35 degrees) than the search's diagonal way across the slope, so the diagonal is kept
        def ramp(x, y):
            return 0.78 * min(max(x - 32.0, 0.0), 128.0)
        g, plan, nodes, kept = planned(Scene(ramp), (0, 0), (1024, 0), (-256, -256, 1280, 256))
        rows = plan.judge(kept)
        self.assertTrue(all(r[1] <= 40 and r[2] == 0 for r in rows), rows)
        self.assertLess(plan.cost.path(kept), plan.cost.stretch(kept[0], kept[-1]))
        self.assertAlmostEqual(g.feet(kept[-1]), 0.78 * 128 / W.SCALE, delta=2)

    def test_a_path_grid_link_is_preferred(self):
        # on open ground a grid link beside the line is walked (GRID_COST under the line's cost); the clearance
        # penalty holds on a link too, so a link hugging a block is not followed for its own sake
        land = lambda x, y: 0.0                                                # noqa: E731
        g = W.Ground(Scene(), land, (-256, -768, 1280, 768))
        grid = set(W.line_nodes(g.index(0, 96), g.index(1024, 96))[0])
        nodes = W.Plan(g, (0, 0), (1024, 0), None, grid).way()
        self.assertGreater(sum(1 for n in nodes if n in grid), 10)
        g = W.Ground(Scene(boxes=[wall(448, -192, 576, 192, 5)]), land, (-256, -768, 1280, 768))
        grid = set(W.line_nodes(g.index(0, 240), g.index(1024, 240))[0])
        plan = W.Plan(g, (0, 0), (1024, 0), None, grid)
        self.assertIsNotNone(plan.way())
        n, m = g.index(512, 240), g.index(544, 240)                           # a link 48 from the block
        self.assertTrue(plan.on_grid(m))
        self.assertEqual(plan.cost.clearance.room(m), 48.0)
        self.assertAlmostEqual(plan.cost.step(n, m), W.LATTICE * (W.GRID_COST + W.clearance_penalty(48.0)))


class DescendV2(Descend):
    WALKER = 'v2'


class EngineRouteV2(EngineRoute):
    WALKER = 'v2'

    def test_a_detour_is_cut_within_the_way_s_cost(self):
        grids = {(0, 0): ([(2600.0, 200.0, 0.0), (2600.0, 2800.0, 0.0)], [[1], [0]])}
        g, plan, nodes, kept = planned(Scene(), (1000, 0), (1000, 3000), (744, -256, 1256, 3256))
        out, cut, left = W.engine_split(plan, kept, grids, set(nodes))
        self.assertEqual((cut, left), (1, []))
        way = plan.way_costs(nodes)[-1]
        self.assertLessEqual(plan.cost.path(out), way * (1 + W.COST_EPS))
        self.assertAlmostEqual(sum(plan.budget[(a, b)] for a, b in zip(out, out[1:])), way, places=6)


def lane(walker=None):
    """A building front along the line (original units: y 64-128, x 128-896) with the ends 64 from it."""
    g = W.Ground(Scene(boxes=[wall(128, 64, 896, 128, 22544)]), lambda x, y: 0.0, (-256, -768, 1280, 768))
    plan = W.Plan(g, (0, 0), (1024, 0), start_radius=2 * W.LATTICE, walker=walker)
    nodes = plan.way()
    return g, plan, nodes, plan.thin(nodes)


class Room(unittest.TestCase):
    """Walker v2's clearance field (W.Clearance) and its one cost model (W.Cost): ROUTE-CLEARANCE-COST-77."""

    def test_the_room_grows_a_step_at_a_time_from_a_wall_and_stops_at_the_preferred(self):
        g = W.Ground(Scene(boxes=[wall(480, -1024, 544, 1024, 7)]), lambda x, y: 0.0, (-256, -256, 1280, 256))
        f = W.Clearance(g)
        self.assertEqual(g.node(g.index(496, 16))[0], 'blocked')
        self.assertEqual([f.room(g.index(x, 16)) for x in (464, 432, 400, 368, 336, 304, 272)],
                         [16.0, 48.0, 80.0, 112.0, 144.0, 160.0, 160.0])
        self.assertEqual(f.by(g.index(400, 16)), 7)                           # measured to the wall
        self.assertEqual(f.room(g.index(496, 16)), 0.0)                       # no room in it
        # the lattice's own edge is no wall: unknown, the room not cut by it
        edge = g.index(272, -240)
        self.assertEqual((f.room(edge), f.unknown(edge)), (160.0, True))
        self.assertFalse(f.unknown(g.index(272, 16)))

    def test_tiles_meet_without_a_seam(self):
        scene = Scene(boxes=[wall(0, 64, 256, 512, 1), wall(256, -512, 512, 64, 2), wall(700, -100, 760, 300, 3)])
        g = W.Ground(scene, lambda x, y: 0.0, (-128, -768, 1280, 768))
        small, whole = W.Clearance(g, tile=4), W.Clearance(g, tile=1000)
        for i in range(g.nx):
            for j in range(g.ny):
                self.assertEqual(small.room((i, j)), whole.room((i, j)), (i, j))
                self.assertEqual(small.unknown((i, j)), whole.unknown((i, j)), (i, j))

    def test_each_floor_has_its_own_room(self):
        # a deck high over flat ground (map units: x 200-300, y -40..40, its top 100 over the ground) on a pillar
        # (x 240-256, y -8..8): the pillar is a wall for the ground round it, not for the deck over it
        half = -MINS[2]
        deck = (200.0, -40.0, 300.0, 40.0, 100.0 - 4 - half, 100.0 + half, 9)
        pillar = (240.0, -8.0, 256.0, 8.0, -100.0, 100.0 - 4 - half, 10)
        g = W.Ground(Decks(boxes=[deck, pillar]), lambda x, y: 0.0, (-256, -384, 1600, 384), levels=True)
        f = W.Clearance(g)
        beside = g.index(944, 16)                                             # the ground west of the pillar
        self.assertEqual(g.node(g.index(976, 16))[0], 'raised')               # the pillar's column: the deck
        self.assertEqual((f.room(beside), f.by(beside)), (16.0, 10))
        over = (*beside, 1)                                                   # the deck over that ground
        self.assertAlmostEqual(g.feet(over), 400, delta=2)
        self.assertEqual(f.room(over), 144.0)                                 # to the deck's edge, 160 away
        self.assertEqual(f.by(over), 'rise')

    def test_the_penalty_and_the_cost_of_a_step_and_a_line(self):
        self.assertEqual([round(1 + W.clearance_penalty(c), 2) for c in range(0, 161, 16)],
                         [3.0, 2.62, 2.28, 1.98, 1.72, 1.5, 1.32, 1.18, 1.08, 1.02, 1.0])
        self.assertEqual(W.clearance_penalty(400), 0.0)
        g, plan, nodes, kept = lane()
        c = plan.cost
        n = g.index(400, 16)
        for di, dj in W.NEIGHBOURS:                                           # a step is a line of one piece
            m = (n[0] + di, n[1] + dj)
            self.assertAlmostEqual(c.step(n, m), c.stretch(n, m))
        a, b = g.index(-200, -400), g.index(1200, -200)                       # in the open: its length, no more
        self.assertAlmostEqual(c.stretch(a, b), math.hypot(*(p - q for p, q in zip(g.at(b), g.at(a)))))
        a, b = g.index(0, 16), g.index(1024, 16)                              # by the front: dearer
        self.assertGreater(c.stretch(a, b), 1.5 * math.hypot(*(p - q for p, q in zip(g.at(b), g.at(a)))))

    def test_the_heuristic_stays_a_lower_bound(self):
        g, plan, nodes, kept = lane()
        acc = plan.way_costs(nodes)
        for k, n in enumerate(nodes):
            self.assertLessEqual(plan._h(n), acc[-1] - acc[k] + 1e-9)

    def test_a_way_keeps_its_room_by_a_building_and_the_thinning_keeps_it(self):
        # the design's section 8: the search keeps off the front, and no straight line beside the wall replaces it
        g1, plan1, nodes1, kept1 = lane('v1')
        g2, plan2, nodes2, kept2 = lane('v2')
        self.assertEqual(len(kept1), 2)                                       # v1: straight along the front
        old, new = plan2.measure(kept1), plan2.measure(kept2)
        self.assertGreater(len(kept2), 2)
        self.assertGreater(new['room_min'], old['room_min'])                # v1 80 from the front, v2 144
        self.assertGreater(new['room_mean'], old['room_mean'] + 32)
        self.assertLess(new['cost'], old['cost'])
        self.assertLessEqual(new['cost'], plan2.way_costs(nodes2)[-1] * (1 + W.COST_EPS))
        self.assertGreater(plan2.cost.stretch(kept2[0], kept2[-1]), new['cost'])   # the straight line: refused
        self.assertIn(22544, old['near'])

    def test_a_narrow_doorway_stays_walkable(self):
        walls = [wall(480, -768, 544, -32, 1), wall(480, 32, 544, 768, 2)]   # a gap of 64 through a wall across
        g = W.Ground(Scene(boxes=walls), lambda x, y: 0.0, (-256, -768, 1280, 768))
        plan = W.Plan(g, (0, -300), (1024, 300))
        nodes = plan.way()
        self.assertIsNotNone(nodes, plan.why)
        self.assertTrue(any(abs(g.at(n)[1]) < 32 and 480 <= g.at(n)[0] <= 544 for n in nodes))
        self.assertEqual(plan.measure(nodes)['room_min'], 16.0)

    def test_the_default_walker_is_v2_and_v1_is_kept(self):
        g = W.Ground(Scene(), lambda x, y: 0.0, (-256, -256, 1280, 256))
        self.assertEqual((W.DEFAULT_WALKER, W.Plan(g, (0, 0), (1024, 0)).walker), ('v2', 'v2'))
        self.assertEqual(W.Plan(g, (0, 0), (1024, 0), walker='v1').walker, 'v1')
        with self.assertRaises(ValueError):
            W.Plan(g, (0, 0), (1024, 0), walker='v3')
        self.assertEqual(W.macro_lines([(1, 2, 3)], walker='v2'),
                         ['# walker: v2', 'call quests/main/seg_road_point 1 2 3'])
        import contextlib
        import io
        ends = ['--data-files', 'x', '--world', 'y', '--from', '0', '0', '--to', '1', '1']
        self.assertEqual(W.parser().parse_args(ends).walker, 'v2')
        self.assertEqual(W.parser().parse_args(ends + ['--walker', 'v1']).walker, 'v1')
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            W.main(ends + ['--walker', 'v3'])


class MapRouteCheck(unittest.TestCase):
    """The Map page's route check (tools/map_route_check.py): the request's walker, v2 when it names none."""

    def test_the_request_s_walker_plans_the_assisted_legs(self):
        import map_route_check as M
        self.assertEqual([M.request_walker(r) for r in ({}, {'walker': 'v1'}, {'walker': 'v2'})], ['v2', 'v1', 'v2'])
        with self.assertRaises(ValueError):
            M.request_walker({'walker': 'v3'})
        scene = Scene(boxes=[wall(128, 64, 896, 128, 22544)])
        legs = {w: M.run('assisted', [[0.0, 0.0, None], [1024.0, 0.0, None]], False, scene,
                         lambda box, grids: (lambda x, y: 0.0, []), w) for w in ('v1', 'v2', None)}
        self.assertTrue(all(leg[0]['ok'] for leg in legs.values()))
        self.assertEqual(len(legs['v1'][0]['points']), 2)                     # straight along the front
        self.assertGreater(len(legs['v2'][0]['points']), 2)                   # off it
        self.assertEqual(legs[None], legs['v2'])

    def test_an_assisted_leg_carries_its_measure_for_the_map_page(self):
        # the Map page compares the two walkers' ways by these numbers (map-core.js planLine): walk_route's own
        # Plan.measure of the way, by v2's model whichever walker planned it
        import map_route_check as M
        scene = Scene(boxes=[wall(128, 64, 896, 128, 22544)])
        legs = {w: M.run('assisted', [[0.0, 0.0, None], [1024.0, 0.0, None]], False, scene,
                         lambda box, grids: (lambda x, y: 0.0, []), w)[0] for w in ('v1', 'v2')}
        for w, leg in legs.items():
            self.assertEqual(sorted(leg['measure']), sorted(M.MEASURED), w)
            self.assertGreater(leg['measure']['length'], 900.0, w)          # 1024 apart, the ends found near them
            self.assertIsNotNone(leg['measure']['room_min'], w)
        # v2 keeps off the wall's front: more room at its narrowest than v1's straight line along it, and longer
        self.assertGreater(legs['v2']['measure']['room_min'], legs['v1']['measure']['room_min'])
        self.assertGreater(legs['v2']['measure']['length'], legs['v1']['measure']['length'])
        blocked = M.run('assisted', [[0.0, 0.0, None], [1024.0, 0.0, None]], False,
                        Scene(boxes=[wall(480, -4096, 544, 4096, 7)]), lambda box, grids: (lambda x, y: 0.0, []), 'v2')[0]
        self.assertFalse(blocked['ok'])
        self.assertNotIn('measure', blocked)                                   # no way, nothing measured


# ---- walker v1's routes as the planner made them before walker v2 (walk_route_v1_fixture.json)
FIXTURE = ROOT / 'tests' / 'walk_route_v1_fixture.json'


def v1_scenes():
    """{name: () -> (ground, start, goal, plan options, segment, grids for engine_split or None)}: the scenes of the
    tests above."""
    flat = lambda x, y: 0.0                                                    # noqa: E731

    def by_scene(scene, box, **ground):
        return W.Ground(scene, lambda x, y: scene.ground(x * W.SCALE, y * W.SCALE) / W.SCALE, box, **ground)

    def river(x, y):
        return -200.0 if 384 < x < 640 else 0.0
    deck = (320 * W.SCALE, -48 * W.SCALE, 704 * W.SCALE, 48 * W.SCALE, -100.0, -MINS[2] + 4.0, 11)
    pier = (480 * W.SCALE, 96 * W.SCALE, 544 * W.SCALE, 160 * W.SCALE, -100.0, 400.0, 12)
    tops = [(88, 22.625), (96, 28.625), (104, 34.625), (112, 40.625), (120, 46.625), (128, 46.625), (136, 40.625),
            (144, 34.625), (152, 28.625), (160, 22.625)]
    stair = [(x, -40.0, x + 8.0, 40.0, -100.0, z, 30 + k) for k, (x, z) in enumerate(tops)]
    half = -MINS[2]
    slabs = [(40.0 + 8 * k, -40.0, 48.0 + 8 * k, 40.0, 5.0 * (k + 1) - 4 - half, 5.0 * (k + 1) + half, 40 + k)
             for k in range(20)]
    high = (200.0, -40.0, 300.0, 40.0, 100.0 - 4 - half, 100.0 + half, 9)
    house = (1008 * W.SCALE, -64 * W.SCALE, 1104 * W.SCALE, 64 * W.SCALE, -100.0, 100.0, 363600)
    wide, narrow = (-256, -768, 1280, 768), (-256, -256, 1280, 256)
    out = {
        'open': lambda: (by_scene(Scene(), narrow), (0, 0), (1024, 0), {}, W.SEGMENT, None),
        'wall_gap': lambda: (by_scene(Scene(boxes=[wall(480, -1024, 544, 160, 7)]), (-256, -1024, 1280, 1024)),
                             (0, 0), (1024, 0), {}, W.SEGMENT, None),
        'corner': lambda: (by_scene(Scene(boxes=[wall(0, 64, 256, 512, 1), wall(256, -512, 512, 64, 2)]),
                                    (-128, -768, 768, 768)), (128, -256), (384, 256), {}, W.SEGMENT, None),
        'cone': lambda: (by_scene(Scene(lambda x, y: max(0.0, 1.3 * (60.0 - math.hypot(x - 128.0, y)))), wide),
                         (0, 0), (1024, 0), {}, W.SEGMENT, None),
        'bump': lambda: (by_scene(Scene(lambda x, y: max(0.0, 0.966 * (60.0 - math.hypot(x - 128.0, y)))), wide),
                         (0, 0), (1024, 0), {}, W.SEGMENT, None),
        'ramp': lambda: (by_scene(Scene(lambda x, y: 0.78 * min(max(x - 32.0, 0.0), 128.0)), narrow),
                         (0, 0), (1024, 0), {}, W.SEGMENT, None),
        'wall_ramp': lambda: (by_scene(Scene(lambda x, y: 0.9 * min(max(x - 32.0, 0.0), 128.0)), narrow),
                              (0, 0), (1024, 0), {}, W.SEGMENT, None),
        'pond': lambda: (W.Ground(Scene(), lambda x, y: -200.0 if math.hypot(x - 512, y) < 256 else 0.0, wide),
                         (0, 0), (1024, 0), {}, W.SEGMENT, None),
        'deck': lambda: (W.Ground(Scene(boxes=[deck]), river, wide), (0, -400), (1024, -400), {}, W.SEGMENT, None),
        'stair': lambda: (W.Ground(Scene(boxes=stair + [(120.0, -400.0, 136.0, 400.0, -100.0, 45.0, 7)]), flat,
                                   wide), (0, 0), (1024, 0), {}, W.SEGMENT, None),
        'levels': lambda: (W.Ground(Decks(boxes=slabs + [high]), flat, (-256, -384, 1280, 384), levels=True),
                           (0, 0), (1024, 0), {'start_z': 0.0, 'goal_z': 400.0}, W.SEGMENT, None),
        'swim': lambda: (W.Ground(Scene(boxes=[pier]), river, wide, swim=True), (0, 0), (1024, 0), {}, W.SEGMENT,
                         None),
        'known_start': lambda: (W.Ground(Scene(), flat, narrow), (0, 0), (1024, 0), {'start_radius': 64},
                                W.SEGMENT, None),
        'segment': lambda: (by_scene(Scene(), (-256, -256, 3300, 256)), (0, 0), (3000, 0), {}, 1024, None),
        'sign': lambda: (by_scene(Scene(boxes=[wall(1008, -16, 1040, 16, 363600), wall(944, -160, 960, 160, 9)]),
                                  (-256, -768, 1600, 768)), (0, 0), (1024, 0), {'goal_ref': 363600}, W.SEGMENT, None),
        'house': lambda: (by_scene(Scene(boxes=[house]), (-256, -768, 1600, 768)), (0, 0), (1040, 0),
                          {'goal_ref': 363600}, W.SEGMENT, None),
        'ledge': lambda: (by_scene(Scene(lambda x, y: 200.0 if x < 128.0 else 140.0), narrow), (0, 0), (1024, 0),
                          {'descend': 300.0}, W.SEGMENT, None),
        'slope': lambda: (by_scene(Scene(lambda x, y: 200.0 - 1.732 * min(max(x - 128.0, 0.0), 40.0)), narrow),
                          (0, 0), (1024, 0), {'descend': 300.0}, W.SEGMENT, None),
        'detour': lambda: (by_scene(Scene(), (744, -256, 1256, 3256)), (1000, 0), (1000, 3000), {}, W.SEGMENT,
                           {(0, 0): ([(2600.0, 200.0, 0.0), (2600.0, 2800.0, 0.0)], [[1], [0]])}),
    }

    def grid_scene():
        g = by_scene(Scene(boxes=[wall(448, -192, 576, 192, 5)]), wide)
        return g, (0, 0), (1024, 0), {'grid': set(W.line_nodes(g.index(0, 240), g.index(1024, 240))[0])}, \
            W.SEGMENT, None
    out['grid'] = grid_scene
    return out


def v1_routes(walker=None):
    """{name: {way, kept, split}} of every v1_scenes scene: the search's nodes, the thinned points and (with grids)
    the points engine_split leaves, as lists; WALKER passed to the Plan only when given (the planner before v2 had
    none)."""
    out = {}
    for name, make in sorted(v1_scenes().items()):
        g, start, goal, options, segment, grids = make()
        plan = W.Plan(g, start, goal, **options, **({'walker': walker} if walker else {}))
        nodes = plan.way()
        kept = plan.thin(nodes, segment) if nodes else None
        row = {'way': [list(n) for n in nodes] if nodes else None, 'kept': [list(n) for n in kept] if kept else None}
        if grids and kept:
            row['split'] = [list(n) for n in W.engine_split(plan, kept, grids, set(nodes))[0]]
        out[name] = row
    return out


class TodayV1(unittest.TestCase):
    def test_walker_v1_gives_the_routes_the_planner_gave_before_v2(self):
        kept = json.loads(FIXTURE.read_text(encoding='utf-8'))
        self.assertEqual(kept['format'], 'aw-walk-route-v1-fixture-1')
        got = v1_routes('v1')
        self.assertEqual(sorted(got), sorted(kept['routes']))
        for name in sorted(got):
            self.assertEqual(got[name], kept['routes'][name], name)


if __name__ == '__main__':
    unittest.main()
