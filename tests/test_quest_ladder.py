# SPDX-License-Identifier: GPL-3.0-only
"""The quest run's verdict (tools/quest_ladder.py; DBG-PLAYTHROUGH-73).

The logs here are made: the quest macro's own steps (tests/macros/quests/main/opening_seyda_to_caius.awdbg, read as
the game reads it: if, until with its tries, the handlers of on) are played against a small model of the game that
prints the lines the game prints (the step lines of the script executor, dbg goto and dbg interact, dbg autodialogue
and the Event lines of dbg events), in the forms of engine/aga/src/aw_exec.c, aw_interact.c, aw_autodial_rules.c and
aw_events.c. One run passes; the broken ones fail at each rung of the ladder, and the first rung without its evidence
is the one named. The same opening as a chain of segments (quests/main/opening_chain_to_hasphat, its calls expanded as
the executor expands them) is played the same way, with its next rung, Hasphat Antabolis's favor.

Its tables, run models and helpers are in tests/quest_ladder_data.py, imported whole here (so that from
test_quest_ladder import NAME and tql.NAME keep reaching them); the later rungs' test cases are in
tests/test_quest_ladder_prophecies.py (from the Ministry of Truth's key to the trials' orders) and
tests/test_quest_ladder_hortator.py (from Athyn Sarethi's orders to the end, with the ladder-wide checks). All three
were one module until 2026-12-20, when it reached the release's text limit (tools/release.py TEXT_LIMIT).
"""
import io
import math
import re
import shlex
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'tools', 'src')]
from quest_ladder_data import *  # noqa: E402,F401,F403 (the tables, models and helpers, whole)
import quest_ladder_data as qld  # noqa: E402

# the opening's quicksave loads in the model's run (its image has no console saves, so each named save is a quicksave
# and its load, mechanics/saves/console_named_save): the road's two stops (WALK-WEDGED-BALMORA-CAIUS-77), the named
# save caius_orders, then the kept stage's own (mechanics/saves/console_quickload), the fourth
KEPT_QUICKLOAD = 4


def rung_only(path):
    """The top-level lines of the opening's PATH that are marks of that rung alone, which its chains of segments do
    not carry (WALK-WEDGED-BALMORA-CAIUS-77): each named save it writes (call mechanics/saves/console_named_save NAME)
    and, at a stop on the road, the reads after its load, up to the next marker or save call."""
    top = script_lines(path)
    out = set()
    for i, (no, t) in enumerate(top):
        if t.startswith('call mechanics/saves/console_named_save '):
            out.add(no)
            for n2, t2 in top[i + 1:]:
                if t2.startswith(('echo ladder ', 'call mechanics/saves/')):
                    break
                out.add(n2)
    return out


class LadderTests(unittest.TestCase):
    def assertFails(self, lines, rung, stage, *words):
        v, line = judge(lines)
        self.assertIsNotNone(v, 'no run read')
        prefix = 'QUEST RESULT FAIL evidence step %d %s (stage %s): ' % (rung, ql.RUNGS[rung], stage)
        self.assertTrue(line.startswith(prefix), '%s\nexpected: %s' % ('\n'.join(v.lines()), prefix))
        for w in words:
            self.assertIn(w, line)
        return v

    def test_the_macros_stages_are_the_verdicts(self):
        # the calls expanded: the stage armdagger is the segment quests/main/seg_arm_dagger
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in chain_lines(MACRO)
                 if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[QUEST]['stages']])
        legs = [t for _, t in script_lines(MACRO) if t.startswith('echo ladder road: leg ')]
        self.assertEqual(len(legs), next(s for s in ql.QUESTS[QUEST]['stages'] if s['id'] == 'road')['legs'])

    def test_the_census_dagger_is_put_on_before_the_road(self):
        # DBG-FIGHT-FISTS-WEAPON-CARRIED-76: the dagger rung 0 takes in the census office is carried, never worn (the
        # original leaves it to the player); every entry that walks rung 1's road from the census office puts it on
        # with the inventory window's own keys and readies it before its first leg
        for quest in (QUEST, CHAIN, BOX):
            with self.subTest(quest=quest):
                texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (quest + '.awdbg'))]
                arm = texts.index('dbg inventory equip "chargen dagger"')
                road = next(i for i, t in enumerate(texts) if t.startswith('echo ladder road: leg 1 of '))
                self.assertLess(arm, road)
                self.assertEqual(texts[arm + 1:arm + 4], ['waitfor line "inventory: equip: done: 1 chargen dagger " '
                                                         'timeout 10', 'dbg ready weapon',
                                                         'waitfor line "weapon: OK" timeout 30'])
                self.assertIn('armdagger', [s['id'] for s in ql.QUESTS[quest]['stages']])
        # a save without it fails the stage by name, before the road
        items = {k: n for k, n in SEYDA_RELEASED['items'].items() if k != 'chargen dagger'}
        v, line = judge(MadeRun(saved=dict(SEYDA_RELEASED, items=items)).log())
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage armdagger, outside the ladder): step failed: '
                                        'assert item "chargen dagger" >= 1'), line)
        self.assertEqual(v.legs, [])

    def test_a_good_run_passes(self):
        lines = MadeRun().log()
        v, line = judge(lines)
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: every road leg walked, four of them over a map border, from rung 0's save
        # (up to v0.0.74 the character preset at the start held it as INTERVENED): a played pass; the census office's
        # dagger put on before the road (DBG-FIGHT-FISTS-WEAPON-CARRIED-76)
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 9 legs, 9 without a teleport'
                         '; items used played: armdagger (equip 1 chargen dagger)', '\n'.join(v.lines()))
        self.assertEqual([lg['outcome'] for lg in v.legs], ['reached'] * 8 + ['door used'])
        self.assertEqual([lg['kind'] for lg in v.legs], ['waypoint-assisted'] * 9)
        self.assertEqual([lg['route'].split(', 2 plans, ')[-1] for lg in v.legs if ' map border' in lg['route']], [
            '1 map border walked over (seyda to vf0930)', '1 map border walked over (vf0930 to vf0939)',
            '1 map border walked over (vf0939 to vf0940)', '1 map border walked over (vf0940 to balmora)'])
        self.assertEqual(len(v.infos), 6)
        self.assertIn('topic:report to caius cosades: topic "Report to Caius Cosades", INFO entry 4101',
                      v.infos[0]['picked'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('road', 2), ('report', 1), ('report', 8), ('orders', 6), ('hasphat', 7),
                            ('kept', 9)):
            self.assertIn((stage, rung), rungs)
        self.assertEqual(v.as_json()['result'], 'PASS')

    def test_the_run_starts_from_rung_0s_save(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: no preset character in rung 1 (the chains of segments keep it)
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(QUEST)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'seyda_released',
                                                'from': 'quests/main/opening_restart_to_seyda'})
        self.assertNotIn('character-preset', e['header']['shortcuts'])
        texts = [x for _, x in chain_lines(MACRO)]
        self.assertNotIn('dbg aw hors', texts)
        self.assertIn('dbg aw hors', [x for _, x in chain_lines(ROOT / 'tests/macros' / (CHAIN + '.awdbg'))])

    def test_the_command_line(self):
        with tempfile.TemporaryDirectory() as d:
            good, bad, none = Path(d) / 'good.log', Path(d) / 'bad.log', Path(d) / 'none.log'
            good.write_text('\n'.join(MadeRun().log()) + '\n', encoding='utf-8')
            bad.write_text('\n'.join(MadeRun(change={('aw_quickload', KEPT_QUICKLOAD): {
                'game': {'journal': {'A1_2_AntabolisInformant': 0}}}}).log()) + '\n', encoding='utf-8')
            none.write_text('Created Hors: Nord, Barbarian, The Steed; walked out of the census office.\n',
                            encoding='utf-8')
            # the opening's run starts from rung 0's save since v0.0.75: a played pass, exit 0
            for path, code, word in ((good, 0, 'QUEST RESULT PASS'), (bad, 1, 'QUEST RESULT FAIL evidence step 9'),
                                     (none, 2, 'QUEST RESULT NONE')):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(ql.main([str(path)]), code)
                self.assertIn(word, out.getvalue())
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(ql.main([str(bad), '--json']), 1)
            self.assertIn('"rung": 9', out.getvalue())

    def test_a_retried_leg_and_a_fight_still_pass(self):
        lines = MadeRun(hostile=[363600], change={
            ('dbg goto ref 341492 run path', 1): {'out': goto(341492, 'failed: blocked')}}).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        # legs 2, 3 and 4: their road points (GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75; legs 3 and 4 since v0.0.75-dev12,
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75), then the signpost: leg 3's tried twice
        n2, n3, n4 = [len(road_points(QUEST, *ROAD[k][:2])) for k in (0, 1, 2)]
        self.assertEqual([(lg['fights'], lg['tries']) for lg in v.legs[:4]],
                         [(0, 1), (1, n2 + 1), (0, n3 + 2), (0, n4 + 1)])
        self.assertIn('leg 3: reached, waypoint-assisted', '\n'.join(v.lines()))

    def test_leg_5_walks_its_points_straight_where_the_engine_took_pelagiads_grid(self):
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: on v0.0.75-dev11 leg 5 (from the signpost west of Pelagiad, 6130, to the one
        # north-west of it, 363568, both cell -1,-7) went east uphill and stalled on the slope at global -1362 -53376
        # 869, then stopped blocked at a roped fence post at global -4017 -52474 995. The engine's own route rules
        # (tools/walk_route.py engine_route, aw_pathfind_rules.c AW_RoutePlan) send a walk to a path grid's nearest
        # point when the line is no shorter than the way there, and cell -1,-7's grid lies by Pelagiad's west side,
        # east of both signposts (stood in for by three of its points, as the build's path grid table places them)
        import walk_route as W
        grid = {(-1, -7): ([(-655.0, -53846.0, 550.0), (-292.0, -53739.0, 475.0), (-98.0, -52782.0, 523.0)],
                           [[1], [0, 2], [1]])}
        west, north_west = (-1740.8, -57208.0, 1297.0), (-4652.8, -52319.5, 970.3)
        self.assertIsNotNone(W.engine_detour(grid, west, north_west))           # the walk straight to the post: a detour
        points = [tuple(float(v) for v in x.split()[3:6]) for x in road_points(QUEST, 6130, 363568)]
        self.assertGreaterEqual(len(points), 3)
        for a, b in zip([west] + points, points + [north_west]):
            self.assertEqual(W.engine_route(grid, a, b)[0], 'straight', (a, b))
            self.assertIsNone(W.engine_detour(grid, a, b))
        # and the line of the walk passes the fence post's place on the west, as the plan put it, not by it
        post = (-4017.0, -52474.0)
        self.assertGreater(min(W.seg_dist(post, a, b) for a, b in zip(points, points[1:] + [north_west])), 256)

    def test_leg_5_starts_north_of_the_rock_its_signposts_stand_on(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (v0.0.76): leg 4's walk to the signpost west of Pelagiad (6130) comes from
        # its last road point east of it and stops within the use's reach, on the east side of the rock the signposts
        # stand on (terrain_rock_ai_03, reference 67240, its middle at global -1752 -57144; its high top about 64 units
        # wide, x -1792 to -1728 on tools/walk_route.py's lattice). Leg 5's first point was -1872 -57072, west of the
        # rock, planned from the post itself: from the east the line there crosses the rock's high middle, and
        # walk_route.py judges it on the v0.0.76-dev1 hull with 2 stops and a step of 79 degrees from 40 units east of
        # the post (3 stops from global -1630 -57225). The planner's own first point from there is -1680 -57008, north of
        # the rock (0 stops, steepest 21 to 30 degrees), and the leg's other points stay as they were
        import walk_route as W
        post, rock = (-1740.8, -57208.0), (-1752.0, -57144.0)
        last = tuple(float(v) for v in road_points(QUEST, 341492, 6130)[-1].split()[3:5])
        first = tuple(float(v) for v in road_points(QUEST, 6130, 363568)[0].split()[3:5])
        way = (last[0] - post[0], last[1] - post[1])
        for far in (40.0, 80.0, 140.0):   # where the walk to the post stops: within its reach, the side it came from
            end = (post[0] + far * way[0] / math.hypot(*way), post[1] + far * way[1] / math.hypot(*way))
            self.assertGreater(W.seg_dist(rock, end, first), 48, (far, end, first))

    def test_legs_2_to_9_run_the_road_points_before_their_signposts(self):
        # GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: the cells of legs 2 (-1,-9) and 6 and 7 (-1,-6 to -1,-4) have no path grid
        # and the straight line to their signposts meets rocks and steep hillsides (v0.0.75-dev8: leg 2 stopped 462
        # from its post at global -3624 -69280 578); each runs the points tools/walk_route.py planned first, by dbg goto
        # point (a real walk, the run key), the same in the opening, its two chains and the route. Legs 3, 4, 5, 8 and 9
        # too since v0.0.75-dev12, and leg 7's last stretch cut in three (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75): planned on
        # the v0.0.75-dev11 hull, each stretch judged by the engine's own route rules (walk_route.engine_split). Leg 9's
        # four points on the stairs into Balmora, where no walk could stand (v0.0.76), gave way to one on the ground
        # below them in v0.0.77 (12 points before, 9 after); since WALK-WEDGED-BALMORA-CAIUS-77 the leg walks the
        # library's waypoint file signpost_to_caius instead (LEG9, test_leg_9_walks_balmoras_streets)
        legs = [road_points(QUEST, after, to) for after, to, _ in ROAD]
        self.assertEqual([len(x) for x in legs], [11, 3, 8, 4, 32, 9, 5])
        for entry in (QUEST, CHAIN, BOX, 'routes/walk_seyda_to_balmora'):
            texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg'))]
            self.assertEqual([road_points(entry, after, to) for after, to, _ in ROAD], legs, entry)
            points = [x for x in texts if x.startswith('dbg goto point ')]
            self.assertEqual(points[:len(sum(legs, []))], sum(legs, []), entry)
            if entry != BOX:   # the box chain runs the ark road's after them (PuzzleBoxTests, the ark road's points)
                self.assertEqual(len(points), len(sum(legs, [])), entry)
        for points, (after, to, cells) in zip(legs, ROAD):
            self.assertTrue(points, (after, to))
            for x in points:
                self.assertTrue(POINT.match(x) and x.endswith(' run path'), x)
                # each point in the leg's own cells, never past its signpost's cell
                self.assertIn(tuple(int(v) // 8192 for v in x.split()[3:5]), cells, x)
        # every point has its place row in the opening's header
        heads = MACRO.read_text(encoding='utf-8')
        for x in sum(legs, []):
            self.assertIn(' global %s %s %s' % tuple(x.split()[3:6]), heads, x)
        # a point the run cannot reach fails the road at leg 2 with its reason, never a teleport
        stuck = legs[0][5]
        at = ' '.join(stuck.split()[3:6])
        v = self.assertFails(MadeRun(change={(stuck, i): {'out': [
            'goto: start: point %s, Exterior, global units; by run over the path grid' % at,
            'goto: done: failed: blocked: point %s the walk to the point stopped 300 from it, in the way: '
            'terrain_rock_bc_18; at map seyda, Exterior, cell -1,-9 (Bitter Coast Region), local 1900 120 60, global '
            '-3664 -71200 240, facing E; waypoint-assisted; route straight' % at]} for i in range(1, 5)}).log(),
            2, 'road', 'leg 2 of 9', 'not true after 4 tries', 'goto: done: failed: blocked: point %s' % at)
        self.assertEqual(v.legs[1]['tries'], 5 + 4)       # five points walked, the sixth tried four times

    def test_leg_9_walks_balmoras_streets(self):
        """WALK-WEDGED-BALMORA-CAIUS-77: on the v0.0.76 release image leg 9's fifth road point led the walk up the
        hillside above Balmora (global -15920 -17296 1129, 750 units above the road) and down beside a house, where
        the walk was held between the house's wall and the slope (map balmora, Exterior, cell -2,-2, local 1071 -989
        139, global -16193 -16244 558, facing E 105, tilt 0) and the run ended blocked. Since v0.0.77 the leg walks
        a waypoint file of the library by the town's streets, in the opening, its two chains, the route and the road
        back of the rung after the tomb, then uses the door as before; since v0.0.78 the file is signpost_to_caius
        (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75), every leg checked on the collision, its end a step before the door."""
        import awpoint
        after, to, name, cells = LEG9
        f = awpoint.read_file(ROOT / 'tests' / 'macros' / 'waypoints' / (name + '.awpoint'))
        self.assertEqual(f.find_words(), 'door ref %d' % to)   # the walk ends at the door; the rung uses it
        self.assertFalse(f.interior)
        # it starts by the signpost leg 8 ends at (reference 323901); none of its points is the hillside's
        self.assertEqual(f.points[0], (-10480, -18832, 611))
        self.assertNotIn((-15920, -17296, 1129), f.points)
        # every point in Balmora's streets' cells, none above where the walk starts by the signpost east of the town
        # (611; the hillside's point was 1129), the last on the double steps a step before the door: the end of the
        # file before it, global -15253 -12653 565, lies inside the door's own box
        self.assertEqual(f.points[-1], (-15248, -12720, 456))
        self.assertNotIn((-15253, -12653, 565), f.points)
        for x, y, z in f.points:
            self.assertIn((x // 8192, y // 8192), cells, (x, y, z))
            self.assertLessEqual(z, f.points[0][2], (x, y, z))
        self.assertEqual(f.points[0][2], 611)
        heads = MACRO.read_text(encoding='utf-8')
        for entry in (QUEST, CHAIN, BOX, 'routes/walk_seyda_to_balmora', CULT):
            # the leg: no road point, the file walked once and resumed where it ended (seg_waypoint), nothing else
            self.assertEqual(leg_walks(entry, after, to), ['dbg goto waypoint %s run path' % name,
                                                           'dbg goto waypoint %s run path resume' % name], entry)
            self.assertEqual(road_points(entry, after, to), [], entry)
            # and the map read after it: the walk ended on Balmora's map, before the door
            texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg'))]
            walked = texts.index('dbg goto waypoint %s run path resume' % name)
            self.assertEqual(texts[walked + 1:walked + 8], [
                'waitfor line "goto: done" timeout 1800', 'if line "goto: done: failed"', 'assert line "resume walks"',
                'end', 'end', 'end', 'assert map balmora'], entry)
            text = (ROOT / 'tests' / 'macros' / (entry + '.awdbg')).read_text(encoding='utf-8')
            self.assertNotIn('-15920 -17296 1129', '\n'.join(t for t in text.split('\n') if not t.startswith('#')))
        # the opening's place rows: the route's start, its bridges, the gate, the canal, the stairs and its end
        for g in ('-10480 -18832 611', '-14448 -19056 340', '-18064 -19824 289', '-22736 -17904 407',
                  '-19952 -12976 180', '-16848 -13008 168', '-15248 -12720 456'):
            self.assertIn(' global %s\n' % g, heads, g)
            self.assertIn(tuple(int(v) for v in g.split()), f.points, g)
        self.assertNotIn(' global -15920 -17296 1129\n', heads)
        # the model walks it to the door and the rung goes on through it (the road's ninth leg: the door used)
        v, line = judge(MadeRun().log())
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertEqual((v.legs[8]['leg'], v.legs[8]['outcome'], v.legs[8]['kind']),
                         (9, 'door used', 'waypoint-assisted'))
        # a walk of the file that ends failed is walked on from where it ended (resume), a fight first, 8 times; then
        # the road fails at leg 9 with its reason, never a teleport
        k, total = f.points.index((-22736, -17904, 407)) + 1, len(f.points)   # the point before the west gate
        stop = ('goto: done: failed: blocked: point -22736 -17904 407 (waypoint %d of %d) the walk to the point stopped '
                '120 from it; at map balmora, Exterior, cell -3,-3 (West Gash Region), local -564 -1404 102, global '
                '-22736 -17904 407, facing N; waypoint-assisted; route grid, waypoint route "%s" (%s.awpoint), points 1 '
                'to %d, find door ref %d, from %d or resume walks on from there' % (k, total, f.title, name, total, to,
                                                                                    k))
        change = {('dbg goto waypoint %s run path' % name, 1): {'out': [stop]}}
        change.update({('dbg goto waypoint %s run path resume' % name, i): {'out': [stop]} for i in range(1, 9)})
        v = self.assertFails(MadeRun(change=change).log(), 2, 'road', 'leg 9 of 9', 'not true after 8 tries',
                             'goto: done: failed: blocked: point -22736 -17904 407')
        self.assertEqual(v.legs[8]['tries'], 1 + 8)
        # one failed walk resumed to its end: the leg goes on to the door
        v, line = judge(MadeRun(change={('dbg goto waypoint %s run path' % name, 1): {'out': [stop]}}).log())
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertEqual(v.legs[8]['tries'], 1 + 1 + 1)   # the walk, its resume and the door's use

    def test_rung_0_the_start_state(self):
        # the save's state, read after its load (rung 1 starts from rung 0's save seyda_released since v0.0.75)
        self.assertFails(MadeRun(saved=dict(SEYDA_RELEASED, journal={'A1_1_FindSpymaster': 0})).log(),
                         0, 'start', 'assert journal A1_1_FindSpymaster = 1', 'stage 0')
        self.assertFails(MadeRun(saved=dict(SEYDA_RELEASED, map='bmcaius')).log(), 0, 'start', 'assert map seyda')
        # a log that ends before the state checks after the load fails rung 0 naming what was not checked
        # (DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74)
        self.assertFails(MadeRun(cut=3).log(), 0, 'start', 'no completed check after the load of the journal '
                         'A1_1_FindSpymaster at 1, the package bk_a1_1_caiuspackage carried')
        # (6: the screen read after the load, MWSCRIPT-ONDEATH-AGAIN-AFTER-LOAD-76, comes before the state's checks)
        self.assertFails(MadeRun(cut=6).log(), 0, 'start', 'no completed check after the load of the package '
                         'bk_a1_1_caiuspackage carried')

    def test_rung_1_the_npc_present_in_its_cell(self):
        self.assertFails(MadeRun(change={('dbg interact ref 32637 walk path', 1): {'game': {'alive': False}}}).log(),
                         1, 'report', 'waitfor alive "caius cosades"', 'dead')
        self.assertFails(MadeRun(change={('dbg interact ref 67647 walk path', 1): {'out': [
            'interact: done: failed: missing reference: caius cosades is not alive in its scene now (dead, disabled or '
            'not placed); at map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local 40 -57 64, facing E; '
            'full gameplay; route none']}}).log(), 1, 'report', 'failed: missing reference')

    def test_rung_2_the_approach(self):
        v = self.assertFails(MadeRun(change={('dbg goto ref 6130 run path', i): {'out': goto(6130, 'failed: no route')}
                                             for i in range(1, 5)}).log(),
                             2, 'road', 'leg 4 of 9', 'not true after 4 tries', 'goto: done: failed: no route')
        self.assertEqual(v.legs[3]['tries'], len(road_points(QUEST, 341492, 6130)) + 4)   # its points, the post 4 times
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the opening's road is walked from its first leg: a leg that came by
        # teleport fails the road, never held as an intervention
        self.assertFails(MadeRun(change={('dbg goto ref 6130 run path', 1): {
            'out': goto(6130, 'reached', 'teleport-assisted')}}).log(),
            2, 'road', 'leg 4 teleported where the walk is played (legs 1 to 9)')
        self.assertFails(MadeRun(change={('waitfor line "goto: done" timeout 900', 6): {'event': 'death'}}).log(),
                         2, 'road', 'leg 6 of 9', 'interrupted by death')
        self.assertFails(MadeRun(change={('dbg interact ref 67647 walk path', 1): {'out': [
            'interact: done: failed: not reached: caius cosades 120 units away after 30 s; at map bmcaius, Interior, '
            'cell "Balmora, Caius Cosades\' House", local 40 -57 64, facing E; waypoint-assisted; route grid, 2 of 5 '
            'points walked, 0 seams, 0 side steps, 2 times round']}}).log(), 2, 'report', 'failed: not reached')
        self.assertFails(MadeRun(cut=60).log(), 2, 'road', 'of 9 legs')

    def test_rung_3_the_dialogue_window(self):
        self.assertFails(MadeRun(change={('dbg interact ref 67647 walk path', 1): {'out': [
            'interact: done: nothing happened: caius cosades (reference 67647); at map bmcaius, Interior, cell '
            '"Balmora, Caius Cosades\' House", local 40 -57 64, facing E; full gameplay; route straight']}}).log(),
            3, 'report', 'interact: done: nothing happened')
        # the form the engine prints (aw_interact.c fail()): the use reached the speaker and opened no window, so
        # the approach held and the window is the rung that failed
        self.assertFails(MadeRun(change={('dbg interact ref 67647 walk path', 1): {'out': [
            'interact: done: failed: nothing happened: caius cosades no window, other scene, item, mover or door '
            'changed in 4 s after the use; at map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local '
            '40 -57 64, facing E; full gameplay; route straight']}}).log(),
            3, 'report', 'interact: done: failed: nothing happened')
        # a use that never got there is still the approach
        self.assertFails(MadeRun(change={('dbg interact ref 67647 walk path', 1): {'out': [
            'interact: done: failed: not reached: caius cosades (reference 67647); at map bmcaius, Interior, cell '
            '"Balmora, Caius Cosades\' House", local 40 -57 64, facing E; full gameplay; route straight']}}).log(),
            2, 'report', 'interact: done: failed: not reached')
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:orders', 1): {'out': [
            'Autodialogue: REFUSED: no conversation open (talk to someone first, or give id and the speaker)']}}).log(),
            3, 'orders', 'no conversation open')

    def test_rung_4_the_topic_offered(self):
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:report_to_caius_cosades', 1): {'out': [
            'Autodialogue: guided, 1 step: topic:report to caius cosades',
            'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue: done: FAILED step 1/1 topic:report to caius cosades: TARGET NOT FOUND: expected topic:report '
            'to caius cosades, not in the conversation\'s targets (lit: nothing) (generation 1, pointer 160 100)']}}
        ).log(), 4, 'report', 'TARGET NOT FOUND')

    def test_rung_5_the_info_picked(self):
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 1): {'out': [
            'Autodialogue: guided, 1 step: choice:1',
            'Autodialogue: conversation open (Caius Cosades), generation 2',
            'Autodialogue: done: FAILED step 1/1 choice:1: HOVER FAILED: choice:1 not lit under the pointer at 210 '
            '120 (generation 2, pointer 210 120)']}}).log(), 5, 'report', 'HOVER FAILED')
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 3): {'out': [
            'Autodialogue: guided, 1 step: choice:1',
            'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue: done: FAILED step 1/1 choice:1: TARGET NOT FOUND: expected choice:1, not in the '
            'conversation\'s targets (lit: nothing) (generation 1, pointer 160 100)']}}).log(), 5, 'hasphat',
            'TARGET NOT FOUND')

    def test_rung_6_its_script_run(self):
        talk = ['Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Caius Cosades), generation 2',
                'Autodialogue step 1/1 choice:1: OK: topic "Report to Caius Cosades", INFO entry 4102, generation 3',
                'Autodialogue: done: OK (1 step, Caius Cosades)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 1): {'out': talk}}).log(),
                         6, 'report', 'waitfor item bk_a1_1_caiuspackage = 0')
        # the answer that sets the journal also joins the Blades: neither happened, so its script did not run
        talk2 = ['Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Caius Cosades), generation 3',
                 'Autodialogue step 1/1 choice:1: OK: topic "Report to Caius Cosades", INFO entry 4104, generation 4',
                 'Autodialogue: done: OK (1 step, Caius Cosades)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided choice:1', 2): {'out': talk2}}).log(),
                         6, 'report', 'the Blades joined')

    def test_rung_7_the_journal_index(self):
        talk = [
            'Autodialogue: guided, 1 step: topic:orders', 'Autodialogue: conversation open (Caius Cosades), generation 1',
            'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
            'Autodialogue: done: OK (1 step, Caius Cosades)',
            'Event: Item added (id: gold_001, count 200, now 287)']
        self.assertFails(MadeRun(change={('dbg autodialogue guided topic:orders', 1): {'out': talk}}).log(),
                         7, 'orders', 'waitfor journal A1_1_FindSpymaster = 18', 'stage 14')

    def test_rung_8_the_notice(self):
        talk = [x for x in ['Autodialogue: guided, 1 step: topic:orders',
                            'Autodialogue: conversation open (Caius Cosades), generation 1',
                            'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
                            'Autodialogue: done: OK (1 step, Caius Cosades)'] + TALKS[3][2]
                if not x.startswith('Event: Journal notice')]
        lines = MadeRun(change={('dbg autodialogue guided topic:orders', 1): {
            'out': talk, 'game': {'journal': {'A1_1_FindSpymaster': 18}, 'items': {'gold_001': 287}}}}).log()
        self.assertIn('dbgscript %s done: completed' % ORIGIN, lines[-1])
        self.assertFails(lines, 8, 'orders', 'no Journal notice line with')

    def test_rung_8_the_notice_before_its_journal_line(self):
        """The engine's own order (aw_events.c): the notice, then the journal line and its entry; seen on the first run
        of the chain on the v0.0.74-dev4 image, where the notice before the journal line was judged missing."""
        events = [x for x in TALKS[3][2] if not x.startswith('Event: Journal notice')]
        events.insert(0, 'Event: Journal notice (text: Your journal has been updated., shown)')
        talk = ['Autodialogue: guided, 1 step: topic:orders',
                'Autodialogue: conversation open (Caius Cosades), generation 1',
                'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
                'Autodialogue: done: OK (1 step, Caius Cosades)'] + events
        lines = MadeRun(change={('dbg autodialogue guided topic:orders', 1): {
            'out': talk, 'game': {'journal': {'A1_1_FindSpymaster': 18}, 'items': {'gold_001': 287}}}}).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        rung8 = [why for s, r, ok, why in v.report if s == 'orders' and r == 8 and ok]
        self.assertEqual(rung8, ['Event: Journal notice (text: Your journal has been updated., shown)'])

    def test_rung_8_a_notice_of_an_earlier_update_does_not_count(self):
        """A notice before an EARLIER journal line belongs to that line, not to this one."""
        events = [x for x in TALKS[3][2] if not x.startswith('Event: Journal notice')]
        events = ['Event: Journal notice (text: Your journal has been updated., shown)',
                  'Event: Journal updated (id: A1_1_FindSpymaster, index 15)'] + events
        talk = ['Autodialogue: guided, 1 step: topic:orders',
                'Autodialogue: conversation open (Caius Cosades), generation 1',
                'Autodialogue step 1/1 topic:orders: OK: topic "orders", INFO entry 4210, generation 2',
                'Autodialogue: done: OK (1 step, Caius Cosades)'] + events
        lines = MadeRun(change={('dbg autodialogue guided topic:orders', 1): {
            'out': talk, 'game': {'journal': {'A1_1_FindSpymaster': 18}, 'items': {'gold_001': 287}}}}).log()
        self.assertFails(lines, 8, 'orders', 'no Journal notice line with')

    def test_rung_9_kept_over_a_save(self):
        self.assertFails(MadeRun(change={('aw_quickload', KEPT_QUICKLOAD): {
            'game': {'journal': {'A1_2_AntabolisInformant': 0}}}}).log(),
            9, 'kept', 'assert journal A1_2_AntabolisInformant = 1')
        self.assertFails(MadeRun(change={('aw_quickload', KEPT_QUICKLOAD): {'out': ['Load refused: no quicksave']}}).log(),
                         9, 'kept', 'Game restored')

    def test_the_road_stops_are_kept_over_their_saves(self):
        # WALK-WEDGED-BALMORA-CAIUS-77: the road's two stops (road_pelagiad after leg 5, road_moonmoth after leg 7),
        # each over a named save and its load (the model's image has no console saves: a quicksave and its load), the
        # journal and the package read after it; a load that fails or a state it does not keep fails the road there
        for n, leg in ((1, 5), (2, 7)):
            self.assertFails(MadeRun(change={('aw_quickload', n): {'out': ['Load refused: no quicksave']}}).log(),
                             2, 'road', 'leg %d of 9: step failed' % leg, 'Game restored')
            self.assertFails(MadeRun(change={('aw_quickload', n): {
                'game': {'journal': {'A1_1_FindSpymaster': 0}}}}).log(),
                2, 'road', 'leg %d of 9: step failed' % leg, 'assert journal A1_1_FindSpymaster = 1')
        texts = [t for _, t in chain_lines(MACRO)]
        self.assertEqual(sum(1 for t in texts if t == 'aw_quickload'), KEPT_QUICKLOAD)

    def test_no_run_and_another_run_after_it(self):
        self.assertIsNone(ql.verdict(['batch x step 1/1 completed in 0.1 s: echo ladder start: x']))
        lines = MadeRun(saved=dict(SEYDA_RELEASED, journal={'A1_1_FindSpymaster': 0})).log()
        v, line = judge(lines + MadeRun().log())
        # the last run in the log is judged
        self.assertTrue(line.startswith('QUEST RESULT PASS'), line)

    def test_the_chain_is_the_opening_cut_at_its_rungs(self):
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CHAIN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CHAIN]['stages']])
        # the segments hold the opening's own lines in its order; the next rung goes in before the end
        texts, opening = [t for _, t in steps], [t for _, t in chain_lines(MACRO)]   # its save calls expanded
        # the opening's save and load equivalence point and end (SAVE-LOAD-EQUIVALENCE-REGRESSION-76) are one echo
        # line each in a run of the library, a mark of that rung alone: the chain does not carry them; nor its named
        # saves, the road's stops that its resumes start from (WALK-WEDGED-BALMORA-CAIUS-77)
        own = rung_only(MACRO)
        self.assertEqual(len(own), 13)   # two stops of a call and five reads each, and the named save caius_orders
        opening = [t for at, t in chain_lines(MACRO) if at not in own]
        opening = [t for t in opening if not t.startswith('echo save equivalence ')]
        # (from the road on: the chain starts from the preset character, quests/main/seg_start, the opening from rung
        # 0's save seyda_released since v0.0.75)
        ra = next(i for i, t in enumerate(texts) if t.startswith('echo ladder road:'))
        ro = next(i for i, t in enumerate(opening) if t.startswith('echo ladder road:'))
        self.assertIn('dbg aw hors', texts[:ra])
        self.assertNotIn('dbg aw hors', opening[:ro])
        a = next(i for i, t in enumerate(texts) if t.startswith('echo ladder guild:'))
        b = next(i for i, t in enumerate(texts) if t.startswith('echo ladder end:'))
        self.assertEqual(texts[ra:a], opening[ro:ro + a - ra])
        self.assertTrue(opening[ro + a - ra].startswith('echo ladder end:'))
        self.assertEqual(texts[b + 1:], opening[ro + a - ra + 1:])

    def test_the_chain_and_its_next_rung(self):
        v, line = judge(MadeRun(quest=CHAIN, total=CHAIN_STEPS).log())
        # the guild's road walked too (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the door out of Caius's house, the guild's
        # door and Hasphat, none teleported
        self.assertEqual(line, held_by(OPENING_HELD, 'the road 12 legs, 12 without a teleport; items used played: '
                                                     'armdagger (equip 1 chargen dagger)'),
                         '\n'.join(v.lines()))
        self.assertEqual([(lg['what'][:30], lg['outcome'], lg['kind']) for lg in v.legs[9:]], [
            ('leg 1 of 3, the door out of th', 'door used', 'waypoint-assisted'),
            ('leg 2 of 3, the door of the Ba', 'door used', 'waypoint-assisted'),
            ('leg 3 of 3, Hasphat Antabolis ', 'reached', 'waypoint-assisted')])
        self.assertEqual(v.run['name'], CHAIN)
        self.assertEqual(len(v.infos), 7)
        self.assertIn('topic:favor: topic "Favor", INFO entry 4301', v.infos[-1]['picked'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('kept', 9), ('guild', 2), ('favor', 1), ('favor', 3), ('favor', 7), ('favor', 8)):
            self.assertIn((stage, rung), rungs)
        talk = ['Autodialogue: guided, 1 step: topic:favor',
                'Autodialogue: conversation open (Hasphat Antabolis), generation 1',
                'Autodialogue step 1/1 topic:favor: OK: topic "Favor", INFO entry 4301, generation 2',
                'Autodialogue: done: OK (1 step, Hasphat Antabolis)']
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg autodialogue guided topic:favor', 1): {'out': talk}}).log(),
            7, 'favor', 'waitfor journal A1_2_AntabolisInformant = 5', 'stage 1')
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg goto ref 67614 walk path', i): {'out': goto(67614, 'failed: no route')} for i in range(1, 5)}).log(),
            2, 'guild', 'leg 3 of 3', 'goto: done: failed: no route')
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg goto ref 67614 walk path', 1): {'game': {'alive': False}}}).log(),
            1, 'favor', 'waitfor alive "hasphat antabolis"', 'dead')
        # a guild leg that came by teleport fails the road: the guild's road is walked from its first leg
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg goto ref 67614 walk path', 1): {'out': goto(67614, 'reached', 'teleport-assisted')}}).log(),
            2, 'guild', 'leg 3 teleported where the walk is played (legs 1 to 3)')
        # the guild's door not reached: the walk ends there by name after its four tries, never a teleport
        self.assertFails(MadeRun(quest=CHAIN, total=CHAIN_STEPS, change={
            ('dbg interact ref 32809 walk path', i): {'out': [
                'interact: done: failed: blocked: hlaalu_loaddoor_ 02 (reference 32809) no nearer after going round; '
                'at map balmora, Exterior, cell -3,-2 (West Gash Region), local -200 -300 150, facing W; '
                'waypoint-assisted; route grid, 6 of 14 points walked, 0 seams, 2 side steps, 2 times round'],
                'game': {'map': 'balmora'}} for i in range(1, 5)}).log(),
            2, 'guild', 'leg 2 of 3')


class PuzzleBoxTests(unittest.TestCase):
    """The chain one rung further (quests/main/chain_to_puzzle_box): the road into Arkngthand, Cells of Hollow Hand, the
    puzzle box taken there (a take stage) and the journal kept over a quicksave, the waypoint save puzzle_box."""

    # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: what stands in for the player in the box's run as the model plays it
    HELD = [bypass('start', 'character-preset', 0, START_NEEDS)]   # the kit bought and put on since v0.0.75

    def run_box(self, **kw):
        return MadeRun(quest=BOX, total=BOX_STEPS, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_chain_is_the_hasphat_chain_and_the_box(self):
        steps = chain_lines(ROOT / 'tests' / 'macros' / (BOX + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[BOX]['stages']])
        texts = [t for _, t in steps]
        before = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (CHAIN + '.awdbg'))]
        a = next(i for i, t in enumerate(texts) if t.startswith('echo ladder shoproad:'))
        # the Hasphat chain's own lines, up to its end; its level-up handler answers the box instead (a rest on the ark
        # road may open it, quests/main/seg_rest_when_low, since v0.0.78)
        due = 'on levelup call quests/main/seg_levelup_due'
        self.assertEqual(texts[3], due)
        self.assertEqual([x if x != due else before[3] for x in texts[:a]], before[:a])
        self.assertTrue(before[a].startswith('echo ladder end:'))
        self.assertEqual(texts[-3:], before[-3:])         # its end
        self.assertIn('aw_quicksave', texts[a:])          # the waypoint save, after the box
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): the axe and the potions bought with the gold carried, the
        # axe put on with the inventory window's own keys (DBG-WINDOW-KEYS-75); up to v0.0.74 given and put on by the
        # console, a declared debug intervention
        arm = texts[a:next(i for i, t in enumerate(texts) if t.startswith('echo ladder ark:'))]
        self.assertLess(arm.index('dbg barter buy "iron battle axe" 1'), arm.index('dbg barter buy p_restore_health_s 1'))
        self.assertLess(arm.index('dbg barter buy p_restore_health_s 1'), arm.index('dbg inventory equip "iron battle axe"'))
        self.assertLess(arm.index('dbg inventory equip "iron battle axe"'), arm.index('dbg ready weapon'))
        self.assertFalse([t for t in texts if '->additem' in t or '->equip' in t or t.startswith('aw_inventory ')])
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        self.assertFalse({'give-items', 'console-equip'} & set(ml.Library(ROOT).get(BOX)['header']['shortcuts']))

    def test_the_box_rung_passes(self):
        v, line = judge(self.run_box(hostile=[369136]))
        self.assertEqual(line, held_by(self.HELD, 'the road 21 legs, 21 without a teleport; %s; items used played: '
                                                  'armdagger (equip 1 chargen dagger), arm (equip 1 iron battle axe)'
                                       % BOX_PURCHASES), '\n'.join(v.lines()))
        self.assertIn(('arm', None, True), [(s, r, ok) for s, r, ok, _ in v.report])
        self.assertEqual(v.legs[-1]['fights'], 1)
        # the ark road walked (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): out of the guild, the run to Arkngthand's door over
        # the map border, the door used, the Hall of Centrifuge crossed to the cells' door, the box
        self.assertEqual([(lg['what'][:11], lg['outcome'], lg['kind']) for lg in v.legs[-5:]], [
            ('leg 1 of 5,', 'door used', 'waypoint-assisted'), ('leg 2 of 5,', 'reached', 'waypoint-assisted'),
            ('leg 3 of 5,', 'door used', 'waypoint-assisted'), ('leg 4 of 5,', 'door used', 'waypoint-assisted'),
            ('leg 5 of 5,', 'reached', 'waypoint-assisted')])
        self.assertIn('1 map border walked over (balmora to vf1025)', v.legs[-4]['route'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('favor', 8), ('ark', 2), ('box', 1), ('box', 2), ('box', 6), ('box', 7), ('box', 8),
                            ('boxkept', 9)):
            self.assertIn((stage, rung), rungs)
        self.assertNotIn(('box', 3), rungs)               # no conversation in a take stage
        kept = [why for s, r, ok, why in v.report if s == 'boxkept' and ok][0]
        self.assertIn('assert journal A1_2_AntabolisInformant = 7', kept)

    def test_the_ark_road_walks_the_librarys_route_to_the_crank_and_opens_the_gate(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.78): the cells east of Balmora have no path grid and
        # Arkngthand's door stands behind a gate its crank opens (Morrowind.esm, script Arkn_doors); leg 2 walks the
        # library's route guild_to_arkngthand in two stretches, the player's health looked at before the bridge and by
        # the crank; leg 3 turns the crank, runs round to the gate's front by the route's own points and uses the door,
        # in one until loop, so a try that finds the gate shut turns the crank again. The bridge entry of the whole main
        # quest (from_caius_orders_to_puzzle_box) walks the same lines
        import awpoint
        name = 'guild_to_arkngthand'
        f = awpoint.read_file(ROOT / 'tests' / 'macros' / 'waypoints' / (name + '.awpoint'))
        self.assertEqual((len(f.points), f.find_words()), (150, 'door ref 83130'))
        self.assertEqual([u[:2] for u in f.uses], [(138, 210972)])   # the crank's own USE: outside every stretch below
        # point 88: before the bridge (it begins at point 90), farther from the bandit beyond it (reference 83144, the
        # master's place) than the 3000 units inside which his Fight term refuses a rest
        self.assertEqual(f.points[87], (-4720, -14448, 2146))
        self.assertEqual(f.points[89], (-3888, -13584, 2436))
        self.assertGreater(math.dist(f.points[87][:2], (539, -13474)), 5000)
        self.assertLess(math.dist(f.points[136], (3184, -14484, 3564)), 150)     # point 137: by the crank
        ways = []
        for entry in (BOX, 'quests/main/from_caius_orders_to_puzzle_box'):
            texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (entry + '.awdbg'))]
            a, b, c = (next(i for i, t in enumerate(texts) if t.startswith('echo ladder ark: leg %d of 5' % n))
                       for n in (2, 3, 4))
            ways.append(texts[a:c])
            moves = [x for x in texts[a:b] if x.startswith(('dbg goto ', 'dbg interact ', 'dbg rest '))]
            rest = ['dbg rest healed']     # asked until the window has nothing left to heal (seg_rest_when_low)
            walk, again = 'dbg goto waypoint %s run path ' % name, 'dbg goto waypoint %s run path resume' % name
            # by the crank (seg_rest_by_crank) asked twice, then back down the road, rested there and up again
            self.assertEqual(moves, [walk + 'to 88', again] + rest + [walk + 'from 89 to 137', again] + rest * 2 + [
                self.DOWN, self.LOWER] + rest + [walk + 'from 128 to 137', again], entry)
            self.assertEqual(f.points[127], (2384, -13968, 3062))            # the place down the road, point 128
            heads = (ROOT / 'tests/macros' / (entry + '.awdbg')).read_text(encoding='utf-8')
            for k in (1, 63, 88, 106, 137):   # the start, the signpost, before the bridge, on it, by the crank
                self.assertIn(' global %d %d %d\n' % f.points[k - 1], heads, (entry, k))
            loop = texts[texts.index('until map ri0affe0bf72 tries 6', b):c]
            self.assertEqual([x for x in loop if x.startswith(('dbg interact ', 'dbg goto ', 'dbg rest ', 'sleep 23'))],
                             ['dbg rest healed', 'sleep 23', self.CRANK, walk + 'from 139 to 149', self.DOOR], entry)
            # each of them behind what must be seen first, in the same try, else the try ends with nothing more used:
            # the rest window's word and the gate at rest before the crank, the gate turning before the run, the gate's
            # front reached before the door
            rest, moves = 'if line "local 1 = 0 / 0"', 'waitfor line "reference 210972)" timeout 10'
            i, j, k = (loop.index(x) for x in (self.CRANK, walk + 'from 139 to 149', self.DOOR))
            self.assertEqual(loop[i - 3:i], [self.LOCALS, moves, rest], entry)
            self.assertEqual(loop[i + 2:i + 6], [self.LOCALS, moves, 'assert line "local 1 = "', rest], entry)
            self.assertEqual((loop[j - 1], loop[k - 1]), ('else', 'if line "goto: done: reached"'), entry)
            self.assertLess(loop.index('if line "%s"' % self.FULL), i, entry)
        self.assertEqual(ways[0], ways[1])
        self.assertEqual({(x // 8192, y // 8192) for x, y, _ in f.points[138:149]}, {(0, -2)})

    # Arkngthand's crank, its script's own values read (Arkn_doors: local 1 is start), the door behind its gate
    CRANK = 'dbg interact ref 210972 walk path'
    LOCALS = '"in_dwrv_crank_arkn"->showvars'
    DOOR = 'dbg interact ref 83130 walk path'
    ROUND = 'dbg goto waypoint guild_to_arkngthand run path from 139 to 149'
    # the walk up to the bridge, after which the health is asked; the road on over it; the Hall's door to the cells
    BRIDGE = 'dbg goto waypoint guild_to_arkngthand run path to 88'
    OVER = 'dbg goto waypoint guild_to_arkngthand run path from 89 to 137'
    CELLS = 'dbg interact ref 369436 walk path'
    FULL = 'nothing to heal: health and magicka are full'
    OPERATOR = 'OPERATOR health not verified here no rest is offered compare health with its maximum before going on'

    def asked(self, log, step):
        """What the rest window said last before each run of STEP in LOG (the model prints a command's lines, then its
        step line): the numbers of its health, "nothing to heal" before each one, else the test fails."""
        said, out = None, []
        for x in log:
            if x.startswith(('dbg rest: ', 'dbg rest healed: ')):
                said = x
            elif x.startswith('batch q1 step ') and ' completed in ' in x and (': %s at ' % step in x):
                self.assertIn(self.FULL, said or '', step)
                out.append(re.search(r'; health (\d+/\d+),', said).group(1))
        return out

    def test_the_health_is_asked_of_the_window_before_the_bridge_and_before_the_cells(self):
        # quests/main/seg_rest_when_low and seg_health_ask (since v0.0.78): no number stands for the maximum; the
        # player goes on only when the rest window has said that nothing is left to heal, his health full
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (BOX + '.awdbg'))]
        self.assertEqual({x for x in texts if re.match(r'^(if|until|waitfor|assert) health ', x)}, {'assert health > 0'})
        plain = self.run_box()
        self.assertEqual(sum(self.FULL in x for x in plain if x.startswith('dbg rest: OK: ')), 5)     # by the crank twice
        self.assertEqual([x for x in plain if x.startswith('dbg rest healed: resting ')], [])
        for step in (self.OVER, self.CRANK, self.CELLS):
            self.assertEqual(self.asked(plain, step), ['80/80'], step)
        # a wound, the smallest too, of a character with another maximum: rested off before the bridge
        for have, full, hours in ((40, 55, 3), (54, 55, 1), (1, 55, 11), (79, 80, 1), (30, 80, 10), (56, 92, 8)):
            log = self.run_box(change={(self.BRIDGE, 1): {'game': {'health': have, 'health_max': full}}})
            first = [x for x in log if x.startswith('dbg rest healed: resting ')]
            self.assertEqual(len(first), 1, (have, full))
            self.assertIn('resting %d hours' % hours, first[0])
            self.assertIn('before: health %d/%d,' % (have, full), first[0])
            self.assertEqual(self.asked(log, self.OVER), ['%d/%d' % (full, full)])
            self.assertEqual(judge(log)[1], judge(plain)[1], (have, full))
            self.assertFalse([x for x in log if x.startswith('inventory: use: done: 1 p_restore_health_s')])
        # in the Hall of Centrifuge the same, the bandits' blows taken on its floor
        log = self.run_box(change={('dbg goto ref 369436 walk path', 1): {'game': {'health': 27, 'health_max': 55}}})
        self.assertEqual(self.asked(log, self.CELLS), ['55/55'])
        a = next(i for i, t in enumerate(texts) if t.startswith('echo ladder ark: leg 4 of 5'))
        b = next(i for i, t in enumerate(texts) if t.startswith('echo ladder ark: leg 5 of 5'))
        # its bandits met on its floor, a stop before the walk to the door, whose loop fights whoever has come first
        self.assertEqual([x for x in texts[a:b] if x.startswith(('dbg goto ', 'dbg interact ', 'dbg rest '))],
                         [self.FLOOR, self.RAMP, self.LEDGE, 'dbg goto ref 369436 walk path', 'dbg rest healed', self.CELLS])

    REFUSED = ['goto: done: failed: refused: waypoint guild_to_arkngthand.awpoint: no file '
               'awdbg/waypoints/guild_to_arkngthand.awpoint in the remote folder or the game folder; nothing walked']

    def ran(self, log, *steps):
        """The steps of STEPS as LOG ran them, in order (a skipped one is not run)."""
        found = (re.search(r'^batch q1 step \S+ completed in \S+ s: (?:try \d+/\d+: )?(.*) at \S+$', x) for x in log)
        return [m.group(1) for m in found if m and m.group(1) in steps]

    def test_a_walk_refused_before_its_start_stops_and_is_not_resumed(self):
        # a resume with nothing kept is the whole route, points 1 to 150 with its USE line of the crank: never walked
        # after a refusal, neither the stretch's first walk's nor a resumed one's
        again = 'dbg goto waypoint guild_to_arkngthand run path resume'
        log = self.run_box(change={(self.OVER, 1): {'instead': self.REFUSED}})
        self.assertFails(log, 2, 'ark', 'leg 2 of 5', 'assert line "resume walks"')
        self.assertEqual(self.ran(log, self.OVER, again, self.CRANK, self.DOOR), [self.OVER])
        self.assertFalse([x for x in log if x.startswith('goto: use: ') or 'points 1 to 150' in x])
        failed = {'instead': [
            'goto: done: failed: blocked: point -464 -13456 2497 (waypoint 106 of 150) the walk to the point stopped 90 '
            'from it; at map vf0944, Exterior, cell -1,-2 (West Gash Region), local unknown, facing E; waypoint-assisted; '
            'route grid, 9 of 20 points walked, 0 seams, 3 side steps, 1 time round, 3 plans, waypoint route "Balmora '
            'Guild of Mages to Arkngthand by the south bridge" (guild_to_arkngthand.awpoint), points 89 to 137, from 106 '
            'or resume walks on from there']}
        log = self.run_box(change={(self.OVER, 1): failed, (again, 1): {'instead': self.REFUSED}})
        self.assertFails(log, 2, 'ark', 'leg 2 of 5', 'assert line "resume walks"')
        self.assertEqual(self.ran(log, self.OVER, again, self.CRANK, self.DOOR), [self.OVER, again])
        # the model walks what the engine walks: a resume with nothing kept is the whole route, and its USE line turns
        # the crank before point 138, so a macro that resumed after a refusal shows it here
        run = MadeRun(quest=BOX, total=BOX_STEPS)
        run.game['map'] = 'balmora'
        out = run.command(again, 1)
        self.assertIn('points 1 to 150 of its 150, nothing to resume: from its first', out[0])
        self.assertEqual(sum(x.startswith('goto: use: done: ref 210972: lever moved: ') for x in out), 1)
        self.assertNotEqual(run.gate()[0], 0)

    def test_the_run_and_the_door_only_behind_a_gate_seen_turning(self):
        plain = judge(self.run_box())[1]
        steps = (self.CRANK, self.ROUND, self.DOOR)
        self.assertEqual(self.ran(self.run_box(), *steps), list(steps))
        # the crank not reached, or a use the script did not take (its value still 0 after it, whatever the use's own
        # line says): no run and no door in that try; the next one uses the crank again
        away = {'instead': ['interact: done: failed: not reached: in_dwrv_crank_arkn (reference 210972) no nearer after '
                            'going round; at map vf1025, Exterior, cell 0,-2 (Molag Amur Region), local unknown, global '
                            '3300 -14600 3600, facing W; waypoint-assisted; route grid, 1 of 2 points walked, 0 seams, 0 '
                            'side steps, 1 time round']}
        false = {'instead': ['interact: done: lever moved: in_dwrv_crank_arkn (reference 210972) (scripted movers away '
                             'from their start: 3, were 2); at map vf1025, Exterior, cell 0,-2 (Molag Amur Region), local '
                             'unknown, global 3150 -14500 3564, facing E; waypoint-assisted; route grid, 1 of 1 points '
                             'walked, 0 seams, 0 side steps, 0 times round']}
        for bad in (away, false):
            log = self.run_box(change={(self.CRANK, 1): bad})
            self.assertEqual(self.ran(log, *steps), [self.CRANK] + list(steps))
            self.assertEqual(judge(log)[1], plain)
            log = self.run_box(change={(self.CRANK, k): bad for k in range(1, 7)})
            self.assertFails(log, 2, 'ark', 'leg 3 of 5', 'until map ri0affe0bf72', 'not true after 6 tries')
            self.assertEqual(self.ran(log, *steps), [self.CRANK] * 6)
        # the run round ended short: too late for the open leaves, so the door is not tried
        short = {'out': ['goto: done: failed: blocked: point 3312 -15312 3693 (waypoint 145 of 150) the walk to the point '
                         'stopped 80 from it; at map vf1025, Exterior, cell 0,-2 (Molag Amur Region), local unknown, '
                         'facing S; waypoint-assisted; route grid, 6 of 11 points walked, 0 seams, 1 side step, 1 time '
                         'round, 2 plans, waypoint route "Balmora Guild of Mages to Arkngthand by the south bridge" '
                         '(guild_to_arkngthand.awpoint), points 139 to 149, from 145 or resume walks on from there']}
        log = self.run_box(change={(self.ROUND, 1): short})
        self.assertEqual(self.ran(log, *steps), [self.CRANK, self.ROUND] + list(steps))
        self.assertEqual(judge(log)[1], plain)
        # a fight at the door: fought and slept off before the crank is used again
        log = self.run_box(change={(self.DOOR, 1): {'instead': [
            'interact: done: failed: interrupted: door_dwrv_double00 (reference 83130) someone fights the player; at map '
            'vf1025, Exterior, cell 0,-2 (Molag Amur Region), local unknown, facing S; waypoint-assisted; route grid'],
            'game': {'hostile': True, 'fight_cost': 30}}})
        self.assertEqual(self.asked(log, self.CRANK), ['80/80'] * 2)
        self.assertEqual([re.search(r'before: health (\S+),', x).group(1) for x in log
                          if x.startswith('dbg rest healed: resting ')], ['50/80'])
        self.assertEqual(judge(log)[1], plain)

    def test_the_crank_is_used_only_when_its_gate_is_at_rest(self):
        # a try that fails fast leaves the gate turning for the rest of its 23 seconds, and a use then does nothing: the
        # script's own value is read before every use, 23 seconds waited where it is not 0, and read again. No use of
        # the crank falls into a cycle, whichever step of a try fails and however early
        fast = {'instead': ['goto: done: failed: refused: waypoint guild_to_arkngthand.awpoint: line 9: a point is X Y Z; '
                            'nothing walked']}
        for change in ({(self.ROUND, 1): fast}, {(self.ROUND, 1): fast, (self.ROUND, 2): fast},
                       {(self.DOOR, 1): {'instead': ['interact: done: failed: out of reach: door_dwrv_double00 is 70 '
                                                     'from the eye, the use reach 48; at map vf1025, Exterior, cell '
                                                     '0,-2 (Molag Amur Region), local unknown, facing S; full gameplay; '
                                                     'route straight']}}):
            log = self.run_box(change=change)
            self.assertFalse([x for x in log if 'nothing happened: in_dwrv_crank_arkn' in x])
            uses = [i for i, x in enumerate(log) if x.startswith('interact: done: lever moved: in_dwrv_crank_arkn')]
            self.assertEqual(len(uses), len(change) + 1)
            for i in uses:
                self.assertEqual([x for x in log[:i] if x.startswith('  local 1 = ')][-1], '  local 1 = 0 / 0')
            waits = [x for x in log if re.search(r' completed in 23\.0 s: (?:try \d+/\d+: )?sleep 23 ', x)]
            self.assertEqual(len(waits), len(change))
            self.assertEqual(judge(log)[1], judge(self.run_box())[1])
        # still turning after the 23 seconds (another use): this try uses nothing
        turning = {'out': ['ShowVars: script 311, 2 locals (Arkn_doors, reference 210972)', '  local 0 = 1 / 2.5',
                           '  local 1 = 2 / 2.8026e-45']}
        log = self.run_box(change={(self.LOCALS, 1): turning, (self.LOCALS, 2): turning})
        self.assertEqual(self.ran(log, self.LOCALS, self.CRANK)[:5], [self.LOCALS] * 4 + [self.CRANK])
        # its values not to be read (the crank not in the scene): the run stops there by name, the crank not used
        none = {'out': ['ShowVars: reference 210972 has no script locals here (no script attached or parked, or one with '
                        'none)']}
        log = self.run_box(change={(self.LOCALS, 1): none})
        self.assertFails(log, 2, 'ark', 'leg 3 of 5', 'waitfor line "reference 210972)" timeout 10')
        self.assertEqual(self.ran(log, self.CRANK), [])
        # after a use that failed, the script named and its second value not: no word of a gate that turns, so no run
        # round and no door, and the run stops there by name
        away = {'instead': ['interact: done: failed: not reached: in_dwrv_crank_arkn (reference 210972) no nearer after '
                            'going round; at map vf1025, Exterior, cell 0,-2 (Molag Amur Region), local unknown, facing '
                            'W; waypoint-assisted; route grid']}
        header = {'out': ['ShowVars: script 311, 2 locals (Arkn_doors, reference 210972)', '  local 0 = 0 / 0']}
        log = self.run_box(change={(self.CRANK, 1): away, (self.LOCALS, 3): header})
        self.assertFails(log, 2, 'ark', 'leg 3 of 5', 'assert line "local 1 = "')
        self.assertEqual(self.ran(log, self.CRANK, self.ROUND, self.DOOR), [self.CRANK])

    # where he goes when an enemy keeps every rest by the crank refused (seg_rest_by_crank), and what the window says
    DOWN = 'dbg goto point 2960 -14224 3316 run path'
    LOWER = 'dbg goto point 2384 -13968 3062 run path'
    UP = 'dbg goto waypoint guild_to_arkngthand run path from 128 to 137'
    RACER = 'Cliff Racer (reference 392217, Fight term 101 at 1825 units)'

    def test_a_rest_refused_by_the_crank_is_taken_down_the_road(self):
        # the run of 31 December 2026: a cliff racer 1825 units off, near enough to refuse the rest, too far to fight
        steps = (self.DOWN, self.LOWER, self.UP, self.CRANK)
        self.assertEqual(self.ran(self.run_box(), *steps), [self.CRANK])          # not refused: no way back
        hurt = {'game': {'health': 40, 'health_max': 55, 'enemies': self.RACER}}
        log = self.run_box(change={(self.OVER, 1): hurt, (self.LOWER, 1): {'game': {'enemies': None}}})
        self.assertEqual(self.ran(log, *steps), list(steps))
        self.assertEqual(self.asked(log, self.UP), ['55/55'])
        self.assertEqual(judge(log)[1], judge(self.run_box())[1])
        # it comes to him on the way down: fought first, then the rest
        log = self.run_box(change={(self.OVER, 1): hurt, (self.DOWN, 1): {'game': {'enemies': None, 'hostile': True}}})
        self.assertEqual(self.ran(log, self.DOWN, 'dbg fightallhostiles once', self.LOWER, self.UP)[-4:],
                         [self.DOWN, 'dbg fightallhostiles once', self.LOWER, self.UP])
        # refused there too: the run stops by name, the crank not used
        log = self.run_box(change={(self.OVER, 1): hurt})
        self.assertFails(log, 2, 'ark', 'leg 2 of 5', self.FULL, 'not true after 8 tries')
        self.assertEqual(self.ran(log, *steps), [self.DOWN, self.LOWER])

    BOX_USE = 'dbg interact ref 369136 walk path'
    BOX_BACK = 'dbg goto point 812 716 3688 walk path'

    def both_uses(self, what):
        """A failed use of the box is made once more (seg_ark_box): WHAT for the first and the second."""
        return {(self.BOX_USE, 1): what, (self.BOX_USE, 2): what}

    def test_a_box_hidden_by_its_shelf_is_tried_once_more_from_a_stretch_back(self):
        hidden = {'instead': ['interact: done: failed: blocked: misc_dwrv_ark_cube00 the straight walk stopped 26 from it, '
                              'in the way: the map (a wall or a fixed shape); at map ri273ed45816, Interior, cell '
                              '"Arkngthand, Cells of Hollow Hand", local 862 695 3688, facing E 092 P:0; full gameplay; '
                              'route local']}
        self.assertEqual(self.ran(self.run_box(), self.BOX_USE, self.BOX_BACK), [self.BOX_USE])
        log = self.run_box(change={(self.BOX_USE, 1): hidden})
        self.assertEqual(self.ran(log, self.BOX_USE, self.BOX_BACK), [self.BOX_USE, self.BOX_BACK, self.BOX_USE])
        self.assertEqual(judge(log)[1], judge(self.run_box())[1])
        # hidden from there too: the box not carried, the run fails there
        log = self.run_box(change={(self.BOX_USE, 1): hidden, (self.BOX_USE, 2): hidden})
        self.assertEqual(judge(log)[0].as_json()['result'], 'FAIL')

    # the ramp's end and the ledge above it, crossed at y 612, where the ramp comes nearest to the ledge
    RAMP = 'dbg goto point -240 612 156 walk path'
    LEDGE = 'dbg goto point -284 612 169 walk path'
    # the stop on the Hall's floor, the path grid's point 34, where its bandits are met on the level
    FLOOR = 'dbg goto point -19 616 55 walk path'
    SHORT = {'out': ['goto: done: failed: blocked: point -19 616 55 the walk to the point stopped 180 from it; at map '
                     'ri0affe0bf72, Interior, cell "Arkngthand, Hall of Centrifuge", local -150 700 140, facing SE; '
                     'waypoint-assisted; route grid, 5 of 9 points walked, 0 seams, 3 side steps, 2 times round'],
             'game': {'map': 'ri0affe0bf72', 'hostile': True}}

    def test_the_halls_floor_is_reached_before_the_rest_and_the_door(self):
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (BOX + '.awdbg'))]
        i = texts.index(self.FLOOR)
        self.assertEqual(texts[i - 5:i + 7], [
            'until line "goto: done: reached" tries 4', 'if hostile', 'dbg fightallhostiles once',
            'waitfor line "killed, " timeout 300', 'end', self.FLOOR, 'waitfor line "goto: done" timeout 900', 'end',
            'sleep 3', 'until line "goto: done: reached" tries 4', 'if hostile', 'dbg fightallhostiles once'])
        # stopped once on the way down, someone on him: fought, the stop reached by the second walk, then the leg as ever
        log = self.run_box(change={(self.FLOOR, 1): self.SHORT})
        ran = [m.group(1) for m in (re.search(r' completed in \S+ s: (?:try \d+/\d+: )?(dbg .*?) at ', x) for x in log) if m]
        k = ran.index(self.FLOOR)
        self.assertEqual(ran[k:k + 6], [self.FLOOR, 'dbg fightallhostiles once', self.FLOOR, self.RAMP, self.LEDGE,
                                        'dbg goto ref 369436 walk path'])
        self.assertEqual(self.asked(log, self.CELLS), ['80/80'])
        self.assertEqual(judge(log)[1], judge(self.run_box())[1])
        # never reached: the leg ends there by name after its four walks, no step toward the door and no rest after it
        log = self.run_box(change={(self.FLOOR, k): self.SHORT for k in range(1, 5)})
        v = self.assertFails(log, 2, 'ark', 'leg 4 of 5', 'until line "goto: done: reached"', 'not true after 4 tries')
        self.assertEqual(v.as_json()['result'], 'FAIL')
        after = log[next(k for k, x in enumerate(log) if 'point -19 616 55 the walk to the point stopped' in x):]
        self.assertFalse([x for x in after if ' ref 369436 ' in x or 'dbg rest' in x])

    def test_a_health_the_window_refuses_to_compare_stops_before_the_bridge(self):
        # someone who would attack stands near: every rest refused. One health of 55, no potion: the bridge is not
        # walked; nor is it at a full health, which nothing has compared with its maximum there
        near = 'snowy granius, fight 85, 2400 units away'
        for have in (1, 55):
            log = self.run_box(change={(self.BRIDGE, 1): {'game': {
                'health': have, 'health_max': 55, 'enemies': near, 'items': {'p_restore_health_s': 0}}}})
            v = self.assertFails(log, 2, 'ark', 'leg 2 of 5', self.FULL, 'not true after 8 tries')
            self.assertEqual(v.as_json()['result'], 'FAIL')
            self.assertEqual(sum(x == echo_printed(self.OPERATOR) for x in log), 8)
            self.assertEqual(sum(x == 'Rest refused: enemies near: ' + near for x in log), 8)
            self.assertFalse([x for x in log if self.OVER in x or 'inventory: use: ' in x], have)
        # the same in the Hall: its door to the cells is not used
        log = self.run_box(change={('dbg goto ref 369436 walk path', 1): {'game': {'health': 27, 'enemies': near}}})
        self.assertFails(log, 2, 'ark', 'leg 4 of 5', 'until map ri273ed45816', 'not true after 8 tries')
        self.assertEqual(sum(x == echo_printed(self.OPERATOR) for x in log), 8)
        self.assertEqual(self.asked(log, self.CELLS), [])     # no use of it, asked or not
        # he comes while the run waits and is fought: the wounds are slept off, then the bridge
        log = self.run_box(change={
            (self.BRIDGE, 1): {'game': {'health': 30, 'enemies': near, 'fight_cost': 12}},
            ('echo ' + self.OPERATOR, 2): {'game': {'enemies': None, 'hostile': True}}})
        self.assertEqual(sum(x == echo_printed(self.OPERATOR) for x in log), 2)
        self.assertEqual([re.search(r'before: health (\S+),', x).group(1) for x in log
                          if x.startswith('dbg rest healed: resting ')], ['18/80'])
        self.assertEqual(self.asked(log, self.OVER), ['80/80'])
        self.assertEqual(judge(log)[1], judge(self.run_box())[1])

    def test_a_rest_cut_short_or_a_level_gained_is_asked_again(self):
        # an attacker breaks the sleep after its first hour: fought, then the rest is asked again
        log = self.run_box(change={(self.BRIDGE, 1): {'game': {'health': 40, 'health_max': 55, 'woken': True,
                                                               'fight_cost': 5}}})
        self.assertEqual(sum('; NOT healed: health 45/55, below its maximum' in x for x in log), 1)
        self.assertEqual([re.search(r'before: health (\S+),', x).group(1) for x in log
                          if x.startswith('dbg rest healed: resting ')], ['40/55', '40/55'])
        self.assertEqual(self.asked(log, self.OVER), ['55/55'])
        self.assertEqual(judge(log)[1], judge(self.run_box())[1])
        # the rest opens the level-up box, answered by the run's handler, and the maximum is higher after it: the next
        # ask reads the maximum as it is then
        log = self.run_box(change={(self.BRIDGE, 1): {'game': {'health': 40, 'health_max': 55, 'level_up': 61}}})
        self.assertIn('Level up: level 2, health 55/61.', log)
        self.assertEqual(sum('; health 55/55 before the level-up box\'s choices: not judged here' in x for x in log), 1)
        self.assertEqual([re.search(r'before: health (\S+),', x).group(1) for x in log
                          if x.startswith('dbg rest healed: resting ')], ['40/55', '55/61'])
        self.assertEqual(self.asked(log, self.OVER), ['61/61'])
        self.assertEqual(judge(log)[1], judge(self.run_box())[1])

    def test_a_fight_at_the_halls_door_is_followed_by_another_ask(self):
        # the door's first use ends short, someone on him: the next try fights, sleeps the wounds off and uses nothing;
        # the one after it has the window's word and goes through. Every use has the word right before it
        short = {'out': ['interact: done: failed: not reached: door_dwrv_load00 (reference 369436) no nearer after going '
                         'round; at map ri0affe0bf72, Interior, cell "Arkngthand, Hall of Centrifuge", local -300 560 '
                         '176, facing W; waypoint-assisted; route grid, 2 of 3 points walked, 0 seams, 1 side step, 1 '
                         'time round'], 'game': {'map': 'ri0affe0bf72', 'hostile': True, 'fight_cost': 30}}
        log = self.run_box(change={(self.CELLS, 1): short})
        self.assertEqual(self.asked(log, self.CELLS), ['80/80', '80/80'])
        self.assertEqual([re.search(r'before: health (\S+),', x).group(1) for x in log
                          if x.startswith('dbg rest healed: resting ')], ['50/80'])
        self.assertEqual(judge(log)[1], judge(self.run_box())[1])
        # someone stays near who does not come: no further use of the door, the leg ends there by name
        stay = {'out': short['out'], 'game': {'map': 'ri0affe0bf72', 'enemies': 'frink ruuz, fight 90, 700 units away'}}
        log = self.run_box(change={(self.CELLS, 1): stay})
        self.assertFails(log, 2, 'ark', 'leg 4 of 5', 'until map ri273ed45816', 'not true after 8 tries')
        self.assertEqual(self.asked(log, self.CELLS), ['80/80'])

    def test_the_arm_failing_fails_the_run_outside_the_ladder(self):
        # the run's first ready is the census office's dagger's (stage armdagger), its second the axe's (stage arm):
        # each failing fails its own stage by its wait
        for k, stage in ((1, 'armdagger'), (2, 'arm')):
            v, line = judge(self.run_box(change={('dbg ready weapon', k): {'out': [
                'dbg ready: weapon: FAILED: the game never had the keys (the console or a window stayed open)']}}))
            self.assertTrue(line.startswith('QUEST RESULT FAIL (stage %s, outside the ladder): step failed: waitfor '
                                            'line "weapon: OK"' % stage), '\n'.join(v.lines()))
        # the window's equip refused (the console had the keys): the arm stage fails by its wait, nothing put on
        v, line = judge(self.run_box(change={('dbg inventory equip "iron battle axe"', 1): {'out': [
            'inventory: equip: FAILED: the console has the keys (shut it first)']}}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage arm, outside the ladder): step failed: waitfor line '
                                        '"inventory: equip: done: 1 iron battle axe "'), line)
        self.assertIn('inventory: equip: FAILED: the console has the keys', line)

    def test_the_shops_fail_by_name(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: too little gold on Thorek's page, or no axe there, fails the purchase there
        poor = {'out': ['barter: buy: REFUSED: not enough gold: iron battle axe "Iron Battle Axe" costs 59 gold, the '
                        'player has 40 (the page\'s own refusal); 0 of 1 bought for 0 gold, gold 40 -> 40, carried 0 -> '
                        '0; the Barter page closed']}
        v, line = judge(self.run_box(change={('dbg barter buy "iron battle axe" 1', 1): poor}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage axebuy, outside the ladder): step failed: waitfor '
                                        'line "barter: buy: done: 1 iron battle axe "'), line)
        self.assertIn('not enough gold', line)
        # the potions' shop not reached: the walk into the Guild of Mages fails its road by name
        self.assertFails(self.run_box(change={('dbg interact ref 41147 walk path', k): {'out': [
            'interact: done: failed: not reached: hlaalu_loaddoor_ 02 no nearer after going round; at map balmora, '
            'Exterior, cell -3,-2 (West Gash Region), local -360 -400 160, facing S; waypoint-assisted; route grid']}
            for k in range(1, 5)}), 2, 'healroad', 'leg 2 ended failed: not reached')

    def test_box_rung_1_the_item_in_its_room(self):
        self.assertFails(self.run_box(change={('dbg goto ref 369136 walk path', 1): {'game': {'map': 'bmfighters'}}}),
                         1, 'box', 'assert map ri273ed45816')
        self.assertFails(self.run_box(change=self.both_uses({'out': [
            'interact: done: failed: missing reference: misc_dwrv_ark_cube00 is not in its scene now (taken, disabled '
            'or not placed); at map ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, '
            'facing E; full gameplay; route none']})), 1, 'box', 'failed: missing reference')

    def test_box_rung_2_the_approach_and_its_fight(self):
        self.assertFails(self.run_box(change=self.both_uses({'out': [
            'interact: done: failed: not reached: misc_dwrv_ark_cube00 90 units away after 30 s; at map ri273ed45816, '
            'Interior, cell "Arkngthand, Cells of Hollow Hand", local 40 -64 30, facing E; waypoint-assisted; route '
            'grid, 2 of 5 points walked, 0 seams, 0 side steps, 2 times round']})), 2, 'box', 'failed: not reached')
        # a death on the way in (the second goto wait of 600 s: the guild's last leg, then the ark's last, to the box;
        # the eight road legs and the run to Arkngthand wait 900 s)
        # and at the box, while the use waits (the bandits beside it), before any done line
        self.assertFails(self.run_box(change={('waitfor line "goto: done" timeout 600', 2): {'event': 'death'}}),
                         2, 'ark', 'leg 5 of 5', 'interrupted by death')
        # the walk over the bridge that cannot go on: walked again from where it ended eight times, then it ends there by
        # name, never a teleport
        stop = {'out': [
            'goto: done: failed: blocked: point -464 -13456 2497 (waypoint 106 of 150) the walk to the point stopped 90 '
            'from it; at map vf0944, Exterior, cell -1,-2 (West Gash Region), local unknown, facing E; '
            'waypoint-assisted; route grid, 9 of 20 points walked, 0 seams, 3 side steps, 1 time round, 3 plans, '
            'waypoint route "Balmora Guild of Mages to Arkngthand by the south bridge" (guild_to_arkngthand.awpoint), '
            'points 89 to 137, from 106 or resume walks on from there']}
        over = 'dbg goto waypoint guild_to_arkngthand run path '
        change = {(over + 'from 89 to 137', 1): stop}
        change.update({(over + 'resume', i): stop for i in range(1, 9)})
        v = self.assertFails(self.run_box(change=change), 2, 'ark', 'leg 2 of 5', 'not true after 8 tries')
        self.assertEqual(v.as_json()['result'], 'FAIL')
        # stopped once: walked on to the stretch's own end by the crank, then the gate
        log = self.run_box(change={(over + 'from 89 to 137', 1): stop})
        v, line = judge(log)
        self.assertEqual((v.legs[-4]['outcome'], v.legs[-4]['tries']), ('reached', 3))
        self.assertIn('points 106 to 137', v.legs[-4]['route'])
        self.assertEqual(line, judge(self.run_box())[1])
        self.assertEqual(sum('32 points from waypoints/guild_to_arkngthand.awpoint: points 106 to 137 of its 150, '
                             'resumed where its last walk ended' in x for x in log), 1)
        self.assertFalse([x for x in log if x.startswith('goto: use: ')])   # the route's own USE of the crank not walked
        # the gate shut: the door's walk stopped at its leaves; every try of leg 3 turns the crank again before the run
        # to the door, and a door never reached ends the leg there by name after its six tries
        shut = {'out': [
            'interact: done: failed: not reached: door_dwrv_double00 (reference 83130) no nearer after going round, in '
            'the way: arkn_door00 (reference 210967); at map vf1025, Exterior, cell 0,-2 (Molag Amur Region), local '
            'unknown, global 3440 -15530 3672, facing S; waypoint-assisted; route grid, 2 of 3 points walked, 0 seams, '
            '1 side step, 1 time round'], 'game': {'map': 'vf1025'}}
        v = self.assertFails(self.run_box(change={('dbg interact ref 83130 walk path', i): shut for i in range(1, 7)}),
                             2, 'ark', 'leg 3 of 5', 'not true after 6 tries')
        self.assertEqual(v.as_json()['result'], 'FAIL')
        # shut on the first try only: the second turns the crank again and goes through
        v, line = judge(self.run_box(hostile=[369136], change={('dbg interact ref 83130 walk path', 1): shut}))
        self.assertEqual(line, held_by(self.HELD, 'the road 21 legs, 21 without a teleport; %s; items used played: '
                                                  'armdagger (equip 1 chargen dagger), arm (equip 1 iron battle axe)'
                                       % BOX_PURCHASES), '\n'.join(v.lines()))
        self.assertEqual([(lg['what'][:11], lg['outcome'], lg['tries']) for lg in v.legs[-3:-2]],
                         [('leg 3 of 5,', 'door used', 6)])   # crank, run, door, twice each
        # a leg of the ark road that came by teleport fails the road: it is walked from its first leg
        self.assertFails(self.run_box(change={('dbg goto ref 369136 walk path', 1): {
            'out': [x.replace('; waypoint-assisted; route grid', '; teleport-assisted; route grid') for x in [
                'goto: done: reached: misc_dwrv_ark_cube00 faced, 40 from the eye (use reach 48); at map ri273ed45816, '
                'Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, facing E; waypoint-assisted; route '
                'grid, 3 of 3 points walked, 0 seams, 0 side steps, 0 times round']]}}),
            2, 'ark', 'leg 5 teleported where the walk is played (legs 1 to 5)')
        self.assertFails(self.run_box(change={
            ('dbg interact ref 369136 walk path', 1): {'out': [
                'interact: start: item misc_dwrv_ark_cube00, reference 369136, base, map ri273ed45816 (Interior) at '
                '120 -64 30; by auto, over the path grid']},
            ('waitfor line "interact: done" timeout 300', INTERACT_WAITS): {'event': 'death'}}),
            2, 'box', 'no interact done line', 'interrupted by death')

    def test_box_rung_6_the_box_not_taken(self):
        self.assertFails(self.run_box(change=self.both_uses({'out': [
            'interact: done: failed: nothing happened: misc_dwrv_ark_cube00 no window, other scene, item, mover or door '
            'changed in 10 s after the use; at map ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", '
            'local 120 -64 30, facing E; full gameplay; route straight']})), 6, 'box', 'failed: nothing happened')
        # taken, but the Event line of the item never came
        out = [x for x in USES[369136] if not x.startswith('Event: Item added')] + [
            'interact: done: item taken: misc_dwrv_ark_cube00 (misc_dwrv_ark_cube00 carried 1, was 0); at map '
            'ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, facing E; full '
            'gameplay; route straight']
        self.assertFails(self.run_box(change={('dbg interact ref 369136 walk path', 1): {
            'out': out, 'game': {'items': {'misc_dwrv_ark_cube00': 1}}}}), 6, 'box', 'no Event line for the box carried')

    def test_box_rung_7_and_8_the_journal_and_its_notice(self):
        taken = ('interact: done: item taken: misc_dwrv_ark_cube00 (misc_dwrv_ark_cube00 carried 1, was 0); at map '
                 'ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, facing E; full '
                 'gameplay; route straight')
        self.assertFails(self.run_box(change={('dbg interact ref 369136 walk path', 1): {'out': [
            'Event: Item added (id: misc_dwrv_ark_cube00, count 1, now 1)', taken]}}),
            7, 'box', 'waitfor journal A1_2_AntabolisInformant = 7', 'stage 5')
        quiet = [x for x in USES[369136] if not x.startswith('Event: Journal notice')] + [taken]
        self.assertFails(self.run_box(change={('dbg interact ref 369136 walk path', 1): {'out': quiet}}),
                         8, 'box', 'no Journal notice line with')

    BLOCKED = ['interact: start: item misc_dwrv_ark_cube00, reference 369136, base, map ri273ed45816 (Interior) at '
               '120 -64 30; by auto, over the path grid',
               'interact: done: failed: blocked: misc_dwrv_ark_cube00 the line from the eye meets the map (a wall, a '
               'floor or a fixed shape) 11 short of it; the focus is nothing; 5 aim points over its box tried; at map '
               'ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 850 682 3688, facing NE 067 '
               'P:36; waypoint-assisted; route grid, 3 of 3 points walked, 0 seams, 0 side steps, 0 times round']

    def test_the_box_blocked_fails_the_box_by_name(self):
        """ARK-PUZZLE-BOX-NO-FOCUS-74: where the use ends "failed: blocked" the box's stage fails there by name. Since
        v0.0.75 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) no console activate stands in for the player's use (up to v0.0.74
        seg_ark_box's declared fallback took the box, its rungs 2 and 6 INTERVENED)."""
        lines = self.run_box(change=self.both_uses({'out': self.BLOCKED}))
        self.assertFails(lines, 2, 'box', 'failed: blocked')
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (BOX + '.awdbg'))]
        self.assertFalse([x for x in texts if re.search(r'->activate\b|^activate\b|^dbg aim ', x)])
        self.assertFalse([x for x in lines if '->activate' in x])

    def test_any_other_end_of_the_use_fails_the_box(self):
        """Every end of the use but the take fails the box's stage, never a fallback."""
        lines = self.run_box(change=self.both_uses({'out': [
            'interact: done: failed: out of reach: misc_dwrv_ark_cube00 is 70 from the eye, the use reach 48; the focus '
            'is nothing; at map ri273ed45816, Interior, cell "Arkngthand, Cells of Hollow Hand", local 120 -64 30, '
            'facing E; full gameplay; route straight']}))
        v = self.assertFails(lines, 2, 'box', 'failed: out of reach')
        self.assertEqual([(s, sc) for s, _, sc, _ in v.intervened], [])

    def test_box_rung_9_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_box(change={('aw_quickload', 2): {
            'game': {'journal': {'A1_2_AntabolisInformant': 5}}}}),
            9, 'boxkept', 'assert journal A1_2_AntabolisInformant = 7')
        self.assertFails(self.run_box(change={('dbg quest A1_1_FindSpymaster', 1): {'out': [
            'Report to Caius Cosades (A1_1_FindSpymaster): stage 18 now, active; 6 stages']}}),
            9, 'boxkept', 'waitfor line "stage 18 now, finished"')
        self.assertFails(self.run_box(change={('aw_quickload', 2): {'game': {'items': {'misc_dwrv_ark_cube00': 0}}}}),
                         9, 'boxkept', 'assert item misc_dwrv_ark_cube00 = 1')


class WaypointTests(unittest.TestCase):
    """The next rung as a waypoint entry (quests/main/from_puzzle_box_to_hasphat_notes): it starts from the save
    puzzle_box that the box chain leaves (loaded before the script runs), gives the box to Hasphat Antabolis, takes his
    notes on the Sixth House and keeps the journal over the next waypoint save, hasphat_notes."""

    def run_notes(self, **kw):
        return MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=NOTES_TALKS, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_box_chain_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e, box = lib.get(NOTES), lib.get(BOX)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'puzzle_box', 'from': BOX})
        self.assertEqual(box['header']['saves'], ['puzzle_box'])
        self.assertEqual(e['header']['saves'], ['hasphat_notes'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (NOTES + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[NOTES]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), NOTES_STEPS)
        # the state the waypoint's start checks is the state the box chain's kept rung checks after its load
        box_kept = {t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (BOX + '.awdbg'))[-30:]
                    if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_puzzle_box.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(set(start) <= box_kept, set(start) - box_kept)

    def test_the_road_back_walks_the_librarys_road_before_the_guilds_door(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.79): the cells between Arkngthand and Balmora have no path grid;
        # leg 3 walks the library's road arkngthand_to_fighters, then to the door. Up to v0.0.78 it ran 66 points of its
        # own; two of them (1360 -13296 2463 and 1360 -12912 2234) lie on slopes of today's ground too steep to stand on
        import awpoint
        name = 'arkngthand_to_fighters'
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (NOTES + '.awdbg'))]
        a, b = (next(i for i, t in enumerate(texts) if t.startswith('echo ladder back: leg %d of 5' % n)) for n in (3, 4))
        self.assertEqual([x for x in texts[a:b] if x.startswith(('dbg goto ', 'dbg interact'))],
                         ['dbg goto waypoint %s run path' % name, 'dbg goto waypoint %s run path resume' % name,
                          'dbg goto ref 32809 run path'])
        self.assertFalse([x for x in texts if x.startswith('dbg goto point ')])
        f = awpoint.read_file(ROOT / 'tests' / 'macros' / 'waypoints' / (name + '.awpoint'))
        self.assertEqual((f.find_words(), f.uses, bool(f.interior)), ('door ref 32809', [], False))
        self.assertNotIn((1360, -13296, 2463), f.points)
        self.assertNotIn((1360, -12912, 2234), f.points)
        # it is the way out's road the other way: every point of it between the ruin's hill and Balmora's west wall is
        # one of guild_to_arkngthand's, in the opposite order, but for the three round the object 43159
        out = awpoint.read_file(ROOT / 'tests' / 'macros' / 'waypoints' / 'guild_to_arkngthand.awpoint').points
        shared = [out.index(p) for p in f.points if p in out]
        self.assertEqual(shared, sorted(shared, reverse=True))
        self.assertEqual((shared[0], shared[-1]), (121, 3))
        self.assertEqual([p for p in f.points[1:-4] if p not in out],
                         [(-2576, -13456, 2536), (-2704, -13584, 2507), (-2800, -13552, 2483)])
        heads = (ROOT / 'tests' / 'macros' / (NOTES + '.awdbg')).read_text(encoding='utf-8')
        n = len(f.points)
        for k in (0, n // 4, n // 2, 3 * n // 4, n - 1):     # its start, three on the way and its end by the guild
            self.assertIn(' global %d %d %d\n' % f.points[k], heads, k)
        for x, y, _ in f.points:                             # from cell 0,-2 west to Balmora's
            self.assertIn((x // 8192, y // 8192), ((-3, -2), (-3, -3), (-2, -2), (-2, -3), (-1, -2), (0, -2)), (x, y))

    def test_the_waypoint_rung_passes(self):
        v, line = judge(self.run_notes())
        # the road back walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): nothing stands in for the player, a pass
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 5 legs, 5 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([(lg['what'][:11], lg['outcome'], lg['kind']) for lg in v.legs], [
            ('leg 1 of 5,', 'door used', 'waypoint-assisted'), ('leg 2 of 5,', 'door used', 'waypoint-assisted'),
            ('leg 3 of 5,', 'reached', 'waypoint-assisted'), ('leg 4 of 5,', 'door used', 'waypoint-assisted'),
            ('leg 5 of 5,', 'reached', 'waypoint-assisted')])
        self.assertIn('1 map border walked over (vf1025 to balmora)', v.legs[2]['route'])
        self.assertEqual(v.run['name'], NOTES)
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:favor: topic "Favor", INFO entry 4302',
                          'topic:sixth house: topic "Sixth House", INFO entry 4310'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('back', 2), ('boxgiven', 1), ('boxgiven', 3), ('boxgiven', 6),
                            ('boxgiven', 7), ('boxgiven', 8), ('notes', 4), ('notes', 6), ('notes', 7), ('notes', 8),
                            ('noteskept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_0_a_save_that_does_not_hold_the_box(self):
        saved = dict(PUZZLE_BOX, items={'misc_dwrv_ark_cube00': 0})
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=saved, talks=NOTES_TALKS).log()
        self.assertFails(lines, 0, 'start', 'assert item misc_dwrv_ark_cube00 = 1')
        saved = dict(PUZZLE_BOX, map='bmfighters')
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=saved, talks=NOTES_TALKS).log()
        self.assertFails(lines, 0, 'start', 'assert map ri273ed45816')

    def test_rungs_of_the_box_given(self):
        self.assertFails(self.run_notes(change={('dbg goto ref 67614 walk path', i): {
            'out': goto(67614, 'failed: no route')} for i in range(1, 5)}), 2, 'back', 'leg 5 of 5')
        self.assertFails(self.run_notes(change={('dbg goto ref 67614 walk path', 1): {'game': {'alive': False}}}),
                         1, 'boxgiven', 'waitfor alive "hasphat antabolis"')
        # the run to the guild's door that cannot go on: it ends there after its four tries, never a teleport
        self.assertFails(self.run_notes(change={('dbg goto ref 32809 run path', i): {'out': [
            'goto: done: failed: blocked: hlaalu_loaddoor_ 02 no nearer after going round; at map vf0940, Exterior, '
            'cell -1,-3 (West Gash Region), local unknown, facing W; waypoint-assisted; route grid, 9 of 20 points '
            'walked, 0 seams, 3 side steps, 1 time round, 3 plans, 1 map border walked over (vf1025 to vf0940)'],
            'game': {'map': 'vf0940'}} for i in range(1, 5)}), 2, 'back', 'leg 3 of 5', 'not true after 4 tries')
        # the library's road that cannot go on: walked again from where it ended eight times, then leg 3 ends there by
        # name, never a teleport; stopped once, it is walked on to its end and the rung passes
        road = 'dbg goto waypoint arkngthand_to_fighters run path'
        stop = {'out': [
            'goto: done: failed: blocked: point -2704 -13584 2507 (waypoint 27 of 124) the walk to the point stopped 90 '
            'from it; at map vf0944, Exterior, cell -1,-2 (West Gash Region), local unknown, facing W; '
            'waypoint-assisted; route grid, 9 of 20 points walked, 0 seams, 3 side steps, 1 time round, 3 plans, '
            'waypoint route "Arkngthand to the Balmora Guild of Fighters by the south bridge" '
            '(arkngthand_to_fighters.awpoint), points 1 to 124, from 27 or resume walks on from there']}
        change = {(road, 1): stop}
        change.update({(road + ' resume', i): stop for i in range(1, 9)})
        self.assertFails(self.run_notes(change=change), 2, 'back', 'leg 3 of 5', 'not true after 8 tries')
        self.assertEqual(judge(self.run_notes(change={(road, 1): stop}))[1], judge(self.run_notes())[1])
        # a leg that came by teleport fails the road: it is walked from its first leg
        self.assertFails(self.run_notes(change={('dbg goto ref 32809 run path', 1): {'out': [
            'goto: done: reached: hlaalu_loaddoor_ 02 faced, 40 from the eye (use reach 48); at map balmora, Exterior, '
            'cell -3,-2 (West Gash Region), local -351 -357 165, facing E; teleport-assisted; route teleport fallback '
            '(the target is in map balmora)'], 'game': {'map': 'balmora'}}}),
            2, 'back', 'leg 3 teleported where the walk is played (legs 1 to 5)')
        # the cells' door that does not open: leg 1 ends there by name
        self.assertFails(self.run_notes(change={('dbg interact ref 369138 walk path', i): {'out': [
            'interact: done: failed: blocked: door_dwrv_load00 no nearer after going round; at map ri273ed45816, '
            'Interior, cell "Arkngthand, Cells of Hollow Hand", local 700 700 3696, facing N; waypoint-assisted; route '
            'grid, 2 of 3 points walked, 0 seams, 2 side steps, 1 time round'], 'game': {'map': 'ri273ed45816'}}
            for i in range(1, 5)}), 2, 'back', 'leg 1 of 5')
        # the favor answer without the box (the entry before it): its script never ran, no RemoveItem, no index 10
        talks = (('Favor', 4303, []),) + NOTES_TALKS[1:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 6, 'boxgiven', 'no Event line for the box taken')
        # the box taken, the index not set
        talks = (('Favor', 4302, NOTES_TALKS[0][2][3:]),) + NOTES_TALKS[1:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 7, 'boxgiven', 'waitfor journal A1_2_AntabolisInformant = 10', 'stage 7')
        # the index set, the box kept (its RemoveItem line missing, the box still carried)
        talks = (('Favor', 4302, NOTES_TALKS[0][2][:3]),) + NOTES_TALKS[1:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 6, 'boxgiven', 'waitfor item misc_dwrv_ark_cube00 = 0', '1 carried')

    def test_rungs_of_the_notes(self):
        miss = ['Autodialogue: guided, 1 step: topic:sixth house',
                'Autodialogue: conversation open (Hasphat Antabolis), generation 1',
                'Autodialogue: done: FAILED step 1/1 topic:sixth house: TARGET NOT FOUND: no row "sixth house" in the '
                'topic list']
        self.assertFails(self.run_notes(change={('dbg autodialogue guided topic:sixth_house', 1): {'out': miss}}),
                         4, 'notes', 'TARGET NOT FOUND')
        talks = NOTES_TALKS[:1] + (('Sixth House', 4310, [x for x in NOTES_TALKS[1][2]
                                                          if not x.startswith('Event: Journal notice')]),) + NOTES_TALKS[2:]
        lines = MadeRun(quest=NOTES, total=NOTES_STEPS, saved=PUZZLE_BOX, talks=talks).log()
        self.assertFails(lines, 8, 'notes', 'no Journal notice line with')

    def test_rung_9_the_notes_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_notes(change={('aw_quickload', 1): {
            'game': {'items': {'bk_a1_2_antabolistocosades': 0}}}}),
            9, 'noteskept', 'assert item bk_a1_2_antabolistocosades = 1')
        self.assertFails(self.run_notes(change={('dbg quest A1_2_AntabolisInformant', 1): {'out': [
            'Antabolis Informant (A1_2_AntabolisInformant): stage 15 now, finished; 6 stages']}}),
            9, 'noteskept', 'waitfor line "stage 15 now, active"')


class SharnOrdersTests(unittest.TestCase):
    """The rung after the notes as a waypoint entry (quests/main/from_hasphat_notes_to_sharn_orders): from the save
    hasphat_notes, the notes given to Caius Cosades under orders, his orders to see Sharn gra-Muzgob, and the journal
    kept over the next waypoint save, sharn_orders."""

    def run_sharn(self, talks=SHARN_TALKS, saved=HASPHAT_NOTES, **kw):
        return MadeRun(quest=SHARN, total=SHARN_STEPS, saved=saved, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_notes_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(SHARN)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'hasphat_notes', 'from': NOTES})
        self.assertEqual(lib.get(NOTES)['header']['saves'], ['hasphat_notes'])
        self.assertEqual(e['header']['saves'], ['sharn_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SHARN + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SHARN]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SHARN_STEPS)
        notes_kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_notes.awdbg')
                      if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_hasphat_notes.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= notes_kept, set(start) - notes_kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_sharn())
        # the road to Caius walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): nothing stands in for the player
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 3 legs, 3 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([(lg['what'][:11], lg['outcome'], lg['kind']) for lg in v.legs], [
            ('leg 1 of 3,', 'door used', 'waypoint-assisted'), ('leg 2 of 3,', 'door used', 'waypoint-assisted'),
            ('leg 3 of 3,', 'reached', 'waypoint-assisted')])
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:orders: topic "orders", INFO entry 4216',
                          'topic:orders: topic "orders", INFO entry 4214'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('caius', 2), ('notesgiven', 1), ('notesgiven', 6), ('notesgiven', 7),
                            ('sharn', 5), ('sharn', 7), ('sharn', 8), ('sharnkept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_2_the_road_to_caius_walked(self):
        # the library's road between the guild's door and Caius's (ROUTE-PIECES-NETWORK-77): the leg it opens is leg 2,
        # so a road the game refuses is said there, never on the door leg before it
        self.assertFails(self.run_sharn(change={('dbg goto waypoint fighters_to_caius run path', 1): {'out': [
            'goto: done: failed: refused: no waypoint file fighters_to_caius; nothing walked; at map balmora, Exterior, '
            'cell -3,-2 (West Gash Region), local -100 -300 150, facing E; waypoint-assisted; route none']}}),
            2, 'caius', 'leg 2 of 3', 'resume walks')
        # Caius's door that the walk cannot reach: leg 2 ends there after its four tries, never a teleport
        self.assertFails(self.run_sharn(change={('dbg interact ref 32637 walk path', i): {'out': [
            'interact: done: failed: blocked: hlaalu_loaddoor_ 02 no nearer after going round; at map balmora, '
            'Exterior, cell -3,-2 (West Gash Region), local -100 -300 150, facing E; waypoint-assisted; route grid, 6 '
            'of 14 points walked, 0 seams, 2 side steps, 2 times round'], 'game': {'map': 'balmora'}}
            for i in range(1, 5)}), 2, 'caius', 'leg 2 of 3', 'not true after 4 tries')
        # a leg that came by teleport fails the road: it is walked from its first leg
        self.assertFails(self.run_sharn(change={('dbg goto ref 67647 walk path', 1): {'out': [
            'goto: done: reached: caius cosades faced, 60 from the eye (talk reach 128); at map bmcaius, Interior, cell '
            '"Balmora, Caius Cosades\' House", local -8 -40 18, facing S; teleport-assisted; route teleport fallback '
            '(the target is in map bmcaius)']}}), 2, 'caius', 'leg 3 teleported where the walk is played (legs 1 to 3)')
        # Caius dead on the way: the conversation's stage fails at its first check
        self.assertFails(self.run_sharn(change={('dbg goto ref 67647 walk path', 1): {'game': {'alive': False}}}),
                         1, 'notesgiven', 'waitfor alive "caius cosades"')

    def test_rung_0_and_the_notes_given(self):
        self.assertFails(self.run_sharn(saved=dict(HASPHAT_NOTES, items={'bk_a1_2_antabolistocosades': 0})),
                         0, 'start', 'assert item bk_a1_2_antabolistocosades = 1')
        # the answer for notes not carried (no RemoveItem, no index 20)
        self.assertFails(self.run_sharn(talks=(('orders', 4217, []),) + SHARN_TALKS[1:]),
                         6, 'notesgiven', 'no Event line for the notes taken')

    def test_rungs_of_the_orders_and_the_kept_save(self):
        talks = SHARN_TALKS[:1] + (('orders', 4215, []),) + SHARN_TALKS[2:]
        self.assertFails(self.run_sharn(talks=talks), 7, 'sharn', 'waitfor journal A1_4_MuzgobInformant = 1')
        self.assertFails(self.run_sharn(change={('aw_quickload', 1): {
            'game': {'journal': {'A1_4_MuzgobInformant': 0}}}}),
            9, 'sharnkept', 'assert journal A1_4_MuzgobInformant = 1')
        self.assertFails(self.run_sharn(change={('dbg quest A1_2_AntabolisInformant', 1): {'out': [
            'Antabolis Informant (A1_2_AntabolisInformant): stage 20 now, active; 6 stages']}}),
            9, 'sharnkept', 'waitfor line "stage 20 now, finished"')


class SharnErrandTests(unittest.TestCase):
    """The rung after Caius's orders as a waypoint entry (quests/main/from_sharn_orders_to_sharn_errand): from the save
    sharn_orders, Sharn gra-Muzgob's errand and her directions to Andrano Ancestral Tomb with Fireblade, and the journal
    kept over the next waypoint save, sharn_errand."""

    def run_errand(self, talks=ERRAND_TALKS, saved=SHARN_ORDERS, **kw):
        return MadeRun(quest=ERRAND, total=ERRAND_STEPS, saved=saved, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_orders_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(ERRAND)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_orders', 'from': SHARN})
        self.assertEqual(lib.get(SHARN)['header']['saves'], ['sharn_orders'])
        self.assertEqual(e['header']['saves'], ['sharn_errand'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ERRAND + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ERRAND]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ERRAND_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sharn.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sharn_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_errand())
        # the road to Sharn walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): nothing stands in for the player
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 3 legs, 3 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([(lg['what'][:11], lg['outcome'], lg['kind']) for lg in v.legs], [
            ('leg 1 of 3,', 'door used', 'waypoint-assisted'), ('leg 2 of 3,', 'door used', 'waypoint-assisted'),
            ('leg 3 of 3,', 'reached', 'waypoint-assisted')])
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:errand: topic "Errand", INFO entry 4401',
                          'topic:andrano ancestral tomb: topic "Andrano Ancestral Tomb", INFO entry 4410'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('mages', 2), ('errand', 1), ('errand', 7), ('errand', 8), ('tomb', 4),
                            ('tomb', 6), ('tomb', 7), ('errandkept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_2_the_way_across_balmora_is_the_librarys_road(self):
        # GOTO-PARTIAL-WAY-BEATS-GRID-79 (since v0.0.79): the walk's own way ended in the canal; the library's road
        # from Caius's door goes over the bridges, every leg checked, then the guild's door is used
        import awpoint
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (ERRAND + '.awdbg'))]
        a = next(i for i, t in enumerate(texts) if t.startswith('echo ladder mages: leg 2 of 3'))
        self.assertEqual([x for x in texts[a:] if x.startswith(('dbg goto ', 'dbg interact'))][:3],
                         ['dbg goto waypoint caius_to_mages run path', 'dbg goto waypoint caius_to_mages run path resume',
                          'dbg interact ref 41147 walk path'])
        f = awpoint.read_file(ROOT / 'tests' / 'macros' / 'waypoints' / 'caius_to_mages.awpoint')
        self.assertEqual((f.find_words(), f.uses), ('door ref 41147', []))
        # ROUTE-PIECES-NETWORK-77: joined out of the Map page's routes that passed their walk in the game, from the
        # step outside Caius's door (it leads to -15263 -12790) over the bridge to the street before the guild's door
        words = (ROOT / 'tests/macros/waypoints/caius_to_mages.awpoint').read_text(encoding='utf-8')
        self.assertIn('\n# pieces: r', words)
        near = [((p[0] - x) ** 2 + (p[1] - y) ** 2) ** 0.5
                for p, (x, y) in ((f.points[0], (-15263, -12790)), (f.points[-1], (-21879.8, -14022.9)))]
        self.assertLess(near[0], 100)
        self.assertLess(near[1], 600)
        # over the canal the points stand on the bridge (its walking surface), never on the ground under it (168)
        over = [p[2] for p in f.points if -19600 < p[0] < -18800 and p[1] > -13100]
        self.assertTrue(over and min(over) >= 230, over)

    def test_rung_2_the_road_to_sharn_walked(self):
        # the guild's street door that the walk cannot reach: leg 2 ends there after its four tries, never a teleport
        self.assertFails(self.run_errand(change={('dbg interact ref 41147 walk path', i): {'out': [
            'interact: done: failed: blocked: hlaalu_loaddoor_ 02 no nearer after going round; at map balmora, '
            'Exterior, cell -2,-2 (West Gash Region), local 900 -200 150, facing W; waypoint-assisted; route grid, 6 '
            'of 14 points walked, 0 seams, 2 side steps, 2 times round'], 'game': {'map': 'balmora'}}
            for i in range(1, 5)}), 2, 'mages', 'leg 2 of 3', 'not true after 4 tries')
        # a leg that came by teleport fails the road: it is walked from its first leg
        self.assertFails(self.run_errand(change={('dbg goto ref 67617 walk path', 1): {'out': [
            'goto: done: reached: sharn gra-muzgob faced, 60 from the eye (talk reach 128); at map bmmages, Interior, '
            'cell "Balmora, Guild of Mages", local 81 -418 -173, facing E; teleport-assisted; route teleport fallback '
            '(the target is in map bmmages)']}}), 2, 'mages', 'leg 3 teleported where the walk is played (legs 1 to 3)')

    def test_rungs_of_the_errand_and_the_tomb(self):
        self.assertFails(self.run_errand(change={('dbg goto ref 67617 walk path', 1): {'game': {'alive': False}}}),
                         1, 'errand', 'waitfor alive "sharn gra-muzgob"')
        miss = ['Autodialogue: guided, 1 step: topic:andrano ancestral tomb',
                'Autodialogue: conversation open (Sharn Gra-Muzgob), generation 1',
                'Autodialogue: done: FAILED step 1/1 topic:andrano ancestral tomb: TARGET NOT FOUND: no row '
                '"andrano ancestral tomb" in the topic list']
        self.assertFails(self.run_errand(change={('dbg autodialogue guided topic:andrano_ancestral_tomb', 1): {
            'out': miss}}), 4, 'tomb', 'TARGET NOT FOUND')
        # her gifts never given (the entry for index 12 or more): no Fireblade, no index 12
        self.assertFails(self.run_errand(talks=ERRAND_TALKS[:1] + (('Andrano Ancestral Tomb', 4409, []),)
                                         + ERRAND_TALKS[2:]), 6, 'tomb', 'no Event line for Fireblade carried')

    def test_rung_9_the_errand_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_errand(change={('aw_quickload', 1): {'game': {'items': {'fireblade': 0}}}}),
                         9, 'errandkept', 'assert item fireblade = 1')


class SkullTests(unittest.TestCase):
    """The tomb rung as a waypoint entry (quests/main/from_sharn_errand_to_llevule_skull): from the save sharn_errand,
    the road into Andrano Ancestral Tomb, the undead fought, the skull of Llevule Andrano taken (an item without a
    script: no journal index of its own), the state kept over the next waypoint save, llevule_skull."""

    def run_skull(self, saved=SHARN_ERRAND, **kw):
        return MadeRun(quest=SKULL, total=SKULL_STEPS, saved=saved, talks=((None, -1, []),), **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_errand_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(SKULL)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_errand', 'from': ERRAND})
        self.assertEqual(lib.get(ERRAND)['header']['saves'], ['sharn_errand'])
        self.assertEqual(e['header']['saves'], ['llevule_skull'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SKULL + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SKULL]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SKULL_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_errand.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sharn_errand.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes_with_the_undead_fought(self):
        v, line = judge(self.run_skull(hostile=[376620]))
        self.assertEqual(line, held_by([flown('tombroad')], 'the road 1 legs, 0 without a teleport'),
                         '\n'.join(v.lines()))
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('tombroad', 2), ('skull', 1), ('skull', 2), ('skull', 6),
                            ('skullkept', 9)):
            self.assertIn((stage, rung), rungs)
        # no journal rungs in the stage of an item without a script
        self.assertFalse([r for s, r, _, _ in v.report if s == 'skull' and r in (7, 8)])

    def test_rungs_of_the_skull(self):
        self.assertFails(self.run_skull(change={('dbg interact ref 376620 auto path', 1): {'out': [
            'interact: done: failed: not found: no reference 376620 in map ri8c361151ce']}}),
            1, 'skull', 'not found')
        self.assertFails(self.run_skull(change={('dbg interact ref 376620 auto path', 1): {'out': [
            'interact: done: item taken: misc_skull_llevule (misc_skull_llevule carried 0, was 0)']}}),
            6, 'skull', 'waitfor item misc_skull_llevule = 1')

    def test_rung_9_the_skull_kept_over_the_waypoint_save(self):
        self.assertFails(self.run_skull(change={('aw_quickload', 1): {'game': {'items': {'misc_skull_llevule': 0}}}}),
                         9, 'skullkept', 'assert item misc_skull_llevule = 1')


class SharnNotesTests(unittest.TestCase):
    """The rung after the tomb as a waypoint entry (quests/main/from_llevule_skull_to_sharn_notes): from the save
    llevule_skull, the skull given to Sharn gra-Muzgob under errand, her notes on the Nerevarine cult, and the journal
    kept over the next waypoint save, sharn_notes."""

    def run_cult(self, talks=CULT_TALKS, saved=LLEVULE_SKULL, **kw):
        return MadeRun(quest=CULT, total=CULT_STEPS, saved=saved, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_tomb_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(CULT)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'llevule_skull', 'from': TOMB})   # the walked tomb since v0.0.75
        self.assertEqual(e['header']['saves'], ['sharn_notes'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CULT + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CULT]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CULT_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_skull.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_llevule_skull.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_cult())
        # the road back walked and run, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): nothing stands in for the player
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 10 legs, 10 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] + ['reached'] * 7 + ['door used', 'reached'])
        self.assertEqual({lg['kind'] for lg in v.legs}, {'waypoint-assisted'})
        self.assertEqual([lg['route'].split('map border walked over ')[-1] for lg in v.legs if 'map border' in lg['route']],
                         ['(seyda to vf0930)', '(vf0930 to vf0939)', '(vf0939 to vf0940)', '(vf0940 to balmora)'])
        self.assertEqual([i['picked'] for i in v.infos],
                         ['topic:errand: topic "Errand", INFO entry 4402',
                          'topic:nerevarine cult: topic "Nerevarine cult", INFO entry 4420'])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('sharnback', 2), ('skullgiven', 6), ('skullgiven', 7), ('cult', 6),
                            ('cult', 7), ('cult', 8), ('cultkept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_2_the_road_back_played(self):
        # the tomb's way out that the walk cannot reach: leg 1 ends there after its four tries, never a teleport
        self.assertFails(self.run_cult(change={('dbg interact ref 322676 walk path', i): {'out': [
            'interact: done: failed: blocked: in_velothismall_ndoor_01 no nearer after going round; at map '
            'ri8c361151ce, Interior, cell "Andrano Ancestral Tomb", local 646 1244 3328, facing S; waypoint-assisted; '
            'route grid, 4 of 21 points walked, 0 seams, 1 side steps, 1 times round'], 'game': {'map': 'ri8c361151ce'}}
            for i in range(1, 5)}), 2, 'sharnback', 'leg 1 of 10', 'not true after 4 tries')
        # a signpost reached by a teleport fails the road: it is played from its first leg
        self.assertFails(self.run_cult(change={('dbg goto ref 363253 run path', 1): {'out': [
            'goto: done: reached: active_sign_balmora_01 faced, 40 from the eye (use reach 48); at map vf0940, Exterior, '
            'cell -1,-3 (West Gash Region), local -760 376 242, global -7137 -18972 971, facing N; teleport-assisted; '
            'route teleport fallback (the target is in map vf0940)'], 'game': {'map': 'vf0940'}}}),
            2, 'sharnback', 'leg 6 teleported where the walk is played (legs 1 to 10)')

    def test_the_road_back_walks_rung_1s_points_the_same_way(self):
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 (since v0.0.75-dev12): legs 3 to 8 of the road back are rung 1's legs 4 to 9,
        # the same signposts the same way, so they run rung 1's road points (planned on the v0.0.75-dev11 hull and
        # judged by the engine's own route rules), leg 8 to the door of Caius's house by the run key instead of its use;
        # leg 2, from the tomb's way out to the crossroads, its own (the straight line to the post is closed there).
        # Leg 8 walks rung 1's leg 9's waypoint file by Balmora's streets since v0.0.77 (WALK-WEDGED-BALMORA-CAIUS-77)
        for after, to in ((341492, 6130), (6130, 363568), (363568, 341563), (341563, 363253), (363253, 323901)):
            points = road_points(CULT, after, to)
            self.assertTrue(points, (after, to))
            self.assertEqual(points, road_points(QUEST, after, to), (after, to))
        self.assertEqual(leg_walks(CULT, *LEG9[:2]), leg_walks(QUEST, *LEG9[:2]))
        self.assertEqual(road_points(CULT, *LEG9[:2]), [])
        two = leg_points(CULT, 'sharnback', 2)
        self.assertGreaterEqual(len(two), 3)
        heads = (ROOT / 'tests/macros' / (CULT + '.awdbg')).read_text(encoding='utf-8')
        for x in two + sum((road_points(CULT, a, b) for a, b in ((341492, 6130), (6130, 363568), (363253, 323901))),
                           []):
            self.assertTrue(POINT.match(x) and x.endswith(' run path'), x)
            self.assertIn(' global %s %s %s' % tuple(x.split()[3:6]), heads, x)
        for x in two:
            self.assertIn(tuple(int(v) // 8192 for v in x.split()[3:5]), ((-1, -9), (0, -9)), x)

    def test_rungs_of_the_skull_given_and_the_notes(self):
        # the answer for no skull carried (no RemoveItem, no index 15)
        self.assertFails(self.run_cult(talks=(('Errand', 4403, []),) + CULT_TALKS[1:]),
                         6, 'skullgiven', 'no Event line for the skull taken')
        talks = CULT_TALKS[:1] + (('Nerevarine cult', 4421, []),) + CULT_TALKS[2:]
        self.assertFails(self.run_cult(talks=talks), 6, 'cult', 'no Event line for her notes carried')
        self.assertFails(self.run_cult(change={('aw_quickload', 1): {'game': {'items': {'bk_a1_4_sharnsnotes': 0}}}}),
                         9, 'cultkept', 'assert item bk_a1_4_sharnsnotes = 1')


class ApprenticeTests(unittest.TestCase):
    """The rung after Sharn's notes as a waypoint entry (quests/main/from_sharn_notes_to_blades_apprentice): from the
    save sharn_notes, the notes given to Caius Cosades under orders (index 25 and the rank of Blades Apprentice), his
    scrolls under Blades Apprentice (55) and the journal kept over the next waypoint save, blades_apprentice."""

    SAVED = {'map': 'bmmages', 'journal': dict(LLEVULE_SKULL['journal'], A1_4_MuzgobInformant=20),
             'items': dict(LLEVULE_SKULL['items'], misc_skull_llevule=0, bk_a1_4_sharnsnotes=1)}

    def run_apprentice(self, talks=APPRENTICE_TALKS, **kw):
        return MadeRun(quest=APPRENTICE, total=APPRENTICE_STEPS, saved=self.SAVED, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_notes_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(APPRENTICE)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_notes', 'from': CULT})
        self.assertEqual(e['header']['saves'], ['blades_apprentice'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (APPRENTICE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[APPRENTICE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), APPRENTICE_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_cult.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sharn_notes.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_apprentice())
        # the road to Caius walked, every leg (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): nothing stands in for the player
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 3 legs, 3 without a teleport',
                         '\n'.join(v.lines()))
        self.assertEqual([(lg['outcome'], lg['kind']) for lg in v.legs], [
            ('door used', 'waypoint-assisted'), ('door used', 'waypoint-assisted'), ('reached', 'waypoint-assisted')])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok is not False]   # held: yes, or INTERVENED as named above
        for stage, rung in (('start', 0), ('caiusagain', 2), ('promoted', 6), ('promoted', 7), ('apprentice', 6),
                            ('apprentice', 7), ('apprenticekept', 9)):
            self.assertIn((stage, rung), rungs)

    def test_rung_2_the_road_to_caius_walked(self):
        # the guild's door that the walk cannot reach: leg 1 ends there after its four tries, never a teleport
        self.assertFails(self.run_apprentice(change={('dbg interact ref 41910 walk path', i): {'out': [
            'interact: done: failed: blocked: in_hlaalu_loaddoor_01 no nearer after going round; at map bmmages, '
            'Interior, cell "Balmora, Guild of Mages", local 60 -300 -150, facing W; waypoint-assisted; route grid, 5 '
            'of 14 points walked, 0 seams, 1 side steps, 1 times round'], 'game': {'map': 'bmmages'}}
            for i in range(1, 5)}), 2, 'caiusagain', 'leg 1 of 3', 'not true after 4 tries')
        # Caius reached by a teleport fails the road
        self.assertFails(self.run_apprentice(change={('dbg goto ref 67647 walk path', 1): {'out': [
            'goto: done: reached: caius cosades faced, 60 from the eye (talk reach 128); at map bmcaius, Interior, cell '
            '"Balmora, Caius Cosades\' House", local -8 -48 18, facing E; teleport-assisted; route teleport fallback (the '
            'target is in map bmcaius)']}}), 2, 'caiusagain', 'leg 3 teleported where the walk is played (legs 1 to 3)')

    def test_rungs_of_the_promotion(self):
        # the notes taken without the rank (PCRaiseRank's Event line missing)
        talks = (('orders', 4230, APPRENTICE_TALKS[0][2][:4]),) + APPRENTICE_TALKS[1:]
        self.assertFails(self.run_apprentice(talks=talks), 6, 'promoted', 'no Event line for the rank of Blades')
        # at level 3 the master's other entry sets 30: the stage waits for 25 in vain
        talks = (('orders', 4231, [x.replace('index 25', 'index 30') for x in APPRENTICE_TALKS[0][2]]),) \
            + APPRENTICE_TALKS[1:]
        self.assertFails(self.run_apprentice(talks=talks), 7, 'promoted', 'waitfor journal A1_4_MuzgobInformant = 25')
        self.assertFails(self.run_apprentice(change={('dbg quest A1_4_MuzgobInformant', 1): {'out': [
            'Gra-Muzgob Informant (A1_4_MuzgobInformant): stage 55 now, active; 8 stages']}}),
            9, 'apprenticekept', 'waitfor line "stage 55 now, finished"')


class InformantsTests(unittest.TestCase):
    """Rung 8 as a waypoint entry (quests/main/from_blades_apprentice_to_vivec_informants): from the save
    blades_apprentice at level 1, Acrobatics trained by the player's own jump key held in place in Caius's house
    until a level-up is due (since v0.0.75; up to v0.0.74 two declared gym visits trained Axe at the ring), each
    level-up played (a full rest in Caius's bed, the level-up box's coins and OK placed with the pointer), then Caius's
    orders at level 3 (A1_V_VivecInformants 1, 200 gold, his note) and the journal kept over vivec_informants."""

    SAVED = {'map': 'bmcaius', 'journal': dict(ApprenticeTests.SAVED['journal'], A1_4_MuzgobInformant=55),
             'items': dict(ApprenticeTests.SAVED['items'], bk_a1_4_sharnsnotes=0, sc_divineintervention=1,
                           sc_almsiviintervention=1)}
    # the model's training: five tries of held jumps a level (LevelRun: 2 points of level progress and 40 jumps a try),
    # each try 42.3 s of steps (the forty seconds held, the two to land, the key's and the read's steps)
    JUMPED = ('skills trained in play: jumptwo (Acrobatics 15 to 25, 200 jumps, level progress 10/10, 3.6 min), '
              'jumpthree (Acrobatics 25 to 35, 200 jumps, level progress 10/10, 3.6 min)')

    def run_informants(self, talks=INFORMANTS_TALKS, **kw):
        return LevelRun(quest=INFORMANTS, total=INFORMANTS_STEPS, saved=self.SAVED, talks=talks, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_box_clicks_hit_three_coins_and_ok(self):
        g = box_geometry()
        self.assertTrue(g['tests'], 'box_key\'s hit tests are no longer written as this model plays them')
        points = [tuple(int(v) for v in t.split()[3:5]) for _, t in
                  script_lines(ROOT / 'tests/macros/quests/main/seg_levelup_coins.awdbg')
                  if t.startswith('dbg pointer to ')]
        box = [box_hit(g, x, y) for x, y in points]
        self.assertEqual(box, [0, 5, 3, 'ok'])     # Strength, Endurance, Agility, then OK

    def test_the_message_box_scan_reaches_its_button_wherever_the_text_puts_it(self):
        # seg_box_ok, the chain's message box handler: the pointer down the middle column from its start, a step at a
        # time, the screen report read after each; every one-button box's button (48 x 22, under its text, the box
        # round the screen's middle) is met by a step: the one-line box of docs/DEBUG_SCREEN_REPORT.md and the dream's
        # seven lines on v0.0.74-dev5
        # (OPENING-PLAYED-FROM-RESTART-75: since v0.0.75 one loop over every box until the game screen is back, the
        # column walked round: at its bottom the pointer goes back to the top; a new box's pointer starts at 100)
        steps = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_box_ok.awdbg')]
        x, top = (int(v) for v in next(t for t in steps if t.startswith('dbg pointer to ')).split()[3:5])
        dy = int(next(t for t in steps if t.startswith('dbg pointer move ')).split()[4])
        self.assertIn('until screen game tries 99', steps)
        wrap = steps.index('if line "Pointer at 160 199 ("')
        self.assertEqual(steps[wrap - 1], 'dbg pointer move 0 %d' % dy)
        self.assertEqual(steps[wrap + 1:wrap + 4], ['dbg pointer to 160 %d' % top, 'end', 'dbg screen'])
        self.assertLess(dy, 22)
        self.assertEqual(x, 160)
        for start in range(0, 200):   # wherever the pointer stands when the loop starts, or a new box puts it
            met, p = [], start
            for _ in range(2 * 200 // dy):   # two rounds of reads at most
                p = min(199, p + dy)
                p = top if p == 199 else p   # the wrap comes before the read
                met.append(p)
            for by in range(top - 21, 179):   # every 22-high button whose top is from just above 70 to 178
                self.assertTrue(any(by <= q < by + 22 for q in met[:200 // dy + 2]), (start, by, met))
        for by in (96, 119, 139):   # one line, seven lines (the dream), the magic menu's box of v0.0.75-dev8
            self.assertTrue(any(by <= top + dy * k < by + 22 for k in range(1, (199 - top) // dy + 1)), by)
        # played against the model: the dream box answered by the step that hovers its button, then rested again
        lines = self.run_informants(woken=['dream'])
        v, line = judge(lines)
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertIn('batch q1 event messagebox: handler quests/main/seg_box_ok.awdbg', lines)
        # the box's Ok once, then three coins and OK in each level-up box
        self.assertEqual(sum(1 for x in lines if x.startswith('Pointer injected press')), 1 + 4 * 2)

    # seg_box_ok up to v0.0.75-dev8 (OPENING-PLAYED-FROM-RESTART-75): one box's Ok, then a wait for the game screen
    OLD_BOX_OK = ['echo a script\'s message box over the game: its Ok button found under the pointer by the screen '
                  'report, then pressed', 'dbg pointer to 160 84',
                  'until line "label":"Ok","rec":null,"on":true,"hover":true tries 9', 'dbg pointer move 0 14',
                  'dbg screen', 'end', 'dbg pointer down', 'dbg pointer up', 'waitfor screen game timeout 10']

    def test_a_box_that_follows_a_box_is_answered_before_the_step_goes_on(self):
        # OPENING-PLAYED-FROM-RESTART-75: CharGen_ring_keley shows a second box as its first closes (v0.0.75-dev8,
        # Seyda Neen, cell -2,-9, local 97 -45 58, the barrel chargen barrel fatigue, reference 172851). The handler
        # answers each box, the next one's Ok wherever its text puts it (a one-line box's at 96; one above the
        # pointer's start in the middle, met after the column's round), and ends only on the game screen
        for chain in ([(136, 96, 48, 22)], [(136, 96, 48, 22), (136, 60, 48, 22)]):
            lines = self.run_informants(woken=['dream'], chain=chain)
            v, line = judge(lines)
            self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
            # each box's Ok once, then three coins and OK in each level-up box
            self.assertEqual(sum(1 for x in lines if x.startswith('Pointer injected press')), 1 + len(chain) + 4 * 2)
            self.assertEqual(sum(1 for x in lines if x.startswith('batch q1 event messagebox: handler ')), 1)
            self.assertTrue(any(x.startswith('batch q1.on-messagebox-1 step ') and
                                'end (true after ' in x and ': screen game)' in x for x in lines))
        # nothing is moved or pressed once the game screen is back: every move of the handler is over a box
        a = next(i for i, x in enumerate(lines) if x.startswith('batch q1.on-messagebox-1 accepted'))
        b = next(i for i, x in enumerate(lines) if x.startswith('batch q1.on-messagebox-1 done'))
        moves = [x for x in lines[a:b] if x.startswith('Pointer at ')]
        self.assertTrue(moves and all('(window messagebox' in x for x in moves), moves)
        self.assertIn('Pointer at 160 199 (window messagebox, key_dest 0)', lines[a:b])   # the round, for the third

    def test_the_old_handler_fails_at_a_box_that_follows_a_box(self):
        # the handler of v0.0.75-dev8 played against the same model: the second box stands while it waits for the game
        # screen, and the waiting step fails with it, as the opening did on dev5 and dev8
        real = script_lines
        box_ok = ROOT / 'tests' / 'macros' / 'quests' / 'main' / 'seg_box_ok.awdbg'

        def old_lines(path):
            return list(enumerate(self.OLD_BOX_OK, 1)) if Path(path) == box_ok else real(path)

        with mock.patch.object(qld, 'script_lines', old_lines):
            lines = self.run_informants(woken=['dream'], chain=[(136, 96, 48, 22)])
            single = self.run_informants(woken=['dream'])
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: waitfor '
                                        'line "dbg rest: " timeout 300 (handler quests/main/seg_box_ok.awdbg step '),
                        line)
        self.assertIn('waitfor screen game timeout 10', line)
        self.assertEqual(judge(single)[0].result(), 'PASS')   # one box alone: the old handler answered it

    def test_the_waypoint_starts_where_the_apprentice_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        lib = ml.Library(ROOT)
        e = lib.get(INFORMANTS)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'blades_apprentice', 'from': APPRENTICE})
        self.assertEqual(e['header']['saves'], ['vivec_informants'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (INFORMANTS + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[INFORMANTS]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), INFORMANTS_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_apprentice.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_blades_apprentice.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # no handler for the level-up box (the expected screen here); a message box (a dream that woke a rest) is
        # answered by its Ok button, and the rest loop that needs it is in the chain
        self.assertEqual([t.split()[1:] for _, t in steps if t.startswith('on ')],
                         [['death', 'call', 'quests/main/stop_on_event', 'death'],
                          ['arrest', 'call', 'quests/main/stop_on_event', 'arrest'],
                          ['messagebox', 'call', 'quests/main/seg_box_ok']])
        self.assertEqual(sum(1 for _, t in steps if t.startswith('until line "8 of 8 hours passed" tries ')), 2)
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the bed and Caius walked to on the house's path grid, never the auto way;
        # the bed twice for each level-up box: before its rests, and in seg_rest_bed after a fight (v0.0.76-dev1: the
        # rest asks the use key's reach)
        texts = [t for _, t in steps]
        self.assertEqual(texts.count('dbg goto ref %d walk path' % BED), 4)
        self.assertIn('dbg interact ref 67647 walk path', texts)
        self.assertEqual([t for t in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', t)], [])

    def test_the_levels_are_earned_by_the_players_own_jumps(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: no step of the rung is a shortcut the checker counts but its walks
        # (waypoint, the kind's own), the stats gym is never entered, and each level's loop is the jump key held and
        # let go, ended by the game's own level progress (dbg levelup's "(level-up due: rest)"), never a typed count
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (INFORMANTS + '.awdbg'))]
        used = set().union(*ml.line_shortcuts([t for t in steps if not t.startswith(('on ', 'echo ', 'waitfor ',
                                                                                       'assert ', 'until ', 'sleep ',
                                                                                       'end'))]))
        self.assertEqual(used, {'waypoint'})
        self.assertEqual(ml.Library(ROOT).get(INFORMANTS)['header']['shortcuts'], ['waypoint'])
        self.assertEqual(ml.Library(ROOT).get(INFORMANTS)['header']['kind'], 'waypoint-assisted')
        self.assertEqual([t for t in steps if re.match(r'^(dbg gym|dbg give|dbg spawn|dbg despawn|dbg levelup '
                                                       r'(use|raise|setlevel|max|restore|book|rest))\b', t)], [])
        self.assertEqual(steps.count('until line "(level-up due: rest)" tries 99'), 2)
        self.assertEqual(steps.count('+jump'), 2)
        self.assertEqual(steps.count('-jump'), 2)
        loop = [l.strip() for l in (ROOT / 'tests/macros/quests/main/seg_jump_level.awdbg').read_text(
            encoding='utf-8').split('until line "(level-up due: rest)" tries 99\n')[1].split('\nend\n')[0].split('\n')]
        self.assertEqual(loop, ['+jump', 'sleep 40', '-jump', 'sleep 2', 'dbg levelup'])

    def test_the_playthrough_never_calls_the_gym(self):
        # the gym's ring segment stays for the gym's own checks; no rung of the main quest's ladder, from rung 1 to
        # the last rung the ladder knows, calls it or enters the gym
        last = [q for q in ql.QUESTS if q.startswith('quests/main/')]
        for name in last:
            for path, line, t in chain_sources(ROOT / 'tests' / 'macros' / (name + '.awdbg')):
                self.assertFalse(t.startswith(('call quests/main/seg_gym_level', 'call gym/', 'dbg gym')) or
                                 'seg_gym_level' in str(path) or '/gym/' in str(path).replace('\\', '/'),
                                 '%s: %s line %d: %s' % (name, path, line, t))

    def test_the_rung_passes(self):
        v, line = judge(self.run_informants())
        self.assertEqual(line, held_by([], 'the road 0 legs, 0 without a teleport; %s; level-ups played: boxtwo (level '
                                           '2), boxthree (level 3)' % self.JUMPED), '\n'.join(v.lines()))
        self.assertEqual(v.as_json()['trained'], [
            {'stage': 'jumptwo', 'trained': 'Acrobatics 15 to 25, 200 jumps, level progress 10/10, 3.6 min'},
            {'stage': 'jumpthree', 'trained': 'Acrobatics 25 to 35, 200 jumps, level progress 10/10, 3.6 min'}])
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage, rung in (('start', 0), ('informants', 1), ('informants', 2), ('informants', 6),
                            ('informants', 7), ('informantskept', 9)):
            self.assertIn((stage, rung), rungs)
        self.assertEqual(v.as_json()['levelups'], [{'stage': 'boxtwo', 'level': 2, 'woken': 0},
                                                   {'stage': 'boxthree', 'level': 3, 'woken': 0}])

    def test_a_woken_rest_is_answered_and_rested_again(self):
        v, line = judge(self.run_informants(woken=1))
        self.assertTrue(line.endswith('level-ups played: boxtwo (level 2, 1 woken first), boxthree (level 3)'),
                        '\n'.join(v.lines()))
        self.assertEqual(v.result(), 'PASS')

    def test_three_interruptions_in_a_row_are_answered_and_rested_again(self):
        # v0.0.74-dev5, boxtwo: an assassin, the first dream, an assassin, each waking the rest; up to then the segment
        # wrote out three rests, and the box never came. The loop fights, presses and rests until a full night passes.
        lines = self.run_informants(woken=['assassin', 'dream', 'assassin'])
        v, line = judge(lines)
        self.assertEqual(line, held_by([], 'the road 0 legs, 0 without a teleport; %s; level-ups played: boxtwo (level '
                                           '2, 3 woken first), boxthree (level 3)' % self.JUMPED), '\n'.join(v.lines()))
        rests = [x for x in lines if x.startswith('dbg rest: after: ')]
        self.assertEqual(len(rests), 5)   # four in boxtwo (the last a full night), one in boxthree
        # PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: what ended each rest, in the verdict's lines and its JSON, stage by stage
        ended = [(h['stage'], h['kind'], h['line'].split('; at ')[0]) for h in v.as_json()['happened']]
        self.assertEqual(ended, [
            ('boxtwo', 'rest', 'rest: ended: woken by a WakeUpPC from global script dbattackScript after 2 of 8 hours; '
                               'placed during the rest: ex_assassin (reference 9300) by PlaceAtPC from global script '
                               'dbattackScript'),
            ('boxtwo', 'rest', 'rest: ended: woken by a WakeUpPC from global script ex_dream after 2 of 8 hours'),
            ('boxtwo', 'rest', 'rest: ended: woken by a WakeUpPC from global script dbattackScript after 2 of 8 hours; '
                               'placed during the rest: ex_assassin (reference 9300) by PlaceAtPC from global script '
                               'dbattackScript'),
            ('boxtwo', 'rest', 'rest: ended: the level-up box after a full rest of 8 hours'),
            ('boxthree', 'rest', 'rest: ended: the level-up box after a full rest of 8 hours')])
        self.assertTrue(all(h['place'] == BED_PLACE for h in v.as_json()['happened']))
        self.assertIn('happened in stage boxtwo: rest: ended: the level-up box after a full rest of 8 hours; at %s'
                      % BED_PLACE, v.lines())
        self.assertEqual(sum(1 for x in lines if x.startswith('dbg fightallhostiles: OK: ')), 2)
        self.assertEqual(sum(1 for x in lines if x.startswith('batch q1 event messagebox: handler ')), 1)
        self.assertEqual(sum(1 for x in lines if x.startswith('batch q1 resume step ')), 1)
        # each fight comes before the next rest, and the box is pressed before the rest after it
        order = [x.split(':')[0] for x in lines if x.startswith(('dbg rest 8:', 'dbg fightallhostiles: OK',
                                                                 'Pointer injected press'))][:7]
        self.assertEqual(order, ['dbg rest 8', 'dbg fightallhostiles', 'dbg rest 8', 'Pointer injected press',
                                 'dbg rest 8', 'dbg fightallhostiles', 'dbg rest 8'])

    def test_the_rest_loop_stops_at_its_cap_and_says_why(self):
        # every rest woken (six dreams cannot come in the game: four, each once; the cap is the macro's): the until of
        # seg_rest_bed runs out, in the level-up stage, and the verdict names the cap and what woke each rest
        v, line = judge(self.run_informants(woken=['dream', 'assassin'] * 3))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: end (until '
                                        'line "8 of 8 hours passed" tries 6: not true after 6 tries: '), line)
        self.assertTrue(line.endswith('; the rest loop\'s cap of 6 rests reached, none a full night; 6 rests in the '
                                      'bed, 6 woken by a script (3 by an assassin, 3 with a message box); ended by: 3 a '
                                      'WakeUpPC from global script ex_dream, 3 a WakeUpPC from global script '
                                      'dbattackScript'), line)
        # a box the handler cannot answer (its Ok never closes it): the handler's loop runs out its tries and the
        # rest's wait fails, naming the handler
        lines = self.run_informants(woken=['dream'], change={('dbg pointer down', k): {'game': {'screen': 'messagebox'}}
                                                             for k in range(1, 100)})
        v, line = judge(lines)
        self.assertIn('end (until screen game tries 99: not true after 99 tries: screen messagebox)', '\n'.join(lines))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: waitfor '
                                        'line "dbg rest: " timeout 300 (handler quests/main/seg_box_ok.awdbg step '), line)
        self.assertIn('interrupted by messagebox, whose handler quests/main/seg_box_ok.awdbg did not complete', line)

    def test_a_missed_coin_fails_outside_the_ladder(self):
        # the pointer lands below the box's rows: two coins, so OK does nothing and the level-up line never comes
        lines = self.run_informants(change={('dbg pointer to 100 179', 1): {'game': {'pointer': (100, 190)}}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: '
                                        'waitfor line "Level up: level 2, health "'), '\n'.join(v.lines()))

    def test_a_level_up_never_due_or_never_boxed_fails_outside_the_ladder(self):
        # the jumps never make a level-up due: the loop ends after its 99 tries, in the training stage, which names what
        # the log shows of it (the jump count needs dbg jump after the loop, which a failed loop never reaches)
        v, line = judge(self.run_informants(gain=0))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage jumptwo, outside the ladder): step failed: end (until '
                                        'line "(level-up due: rest)" tries 99: not true after 99 tries: '), line)
        self.assertTrue(line.endswith('; trained so far: Acrobatics 15 to 15, level progress 0/10, 70.0 min'), line)
        # a stage whose loop ended without dbg levelup's level-up due line in the log (cut from it)
        lines = [x for x in self.run_informants() if not ql.LEVEL_DUE.match(x)]
        v, line = judge(lines)
        self.assertEqual(line, 'QUEST RESULT FAIL (stage jumptwo, outside the ladder): no line for the level-up due '
                               '(dbg levelup: "(level-up due: rest)")')
        # each of the four rests ends without the box (a cell where the box does not open, say)
        shut = {'game': {'screen': 'game', 'box': None}}
        v, line = judge(self.run_informants(change={('dbg rest 8 bed %d' % BED, k): shut for k in range(1, 5)}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): step failed: '), line)
        # the box's line missing from a stage that otherwise passed
        lines = self.run_informants()
        cut = [x for x in lines if not x.startswith('dbg rest: after: ') or 'level-up box' not in x]
        v, line = judge(cut)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage boxtwo, outside the ladder): no line for a full '
                                        'rest that opened the level-up box'), line)

    def test_rungs_of_the_orders(self):
        # below level 3 the master's other entry answers: no gold, no note, no journal
        talks = (('orders', 4251, []),) + INFORMANTS_TALKS[1:]
        self.assertFails(self.run_informants(talks=talks), 6, 'informants', 'no Event line for 200 gold')
        self.assertFails(self.run_informants(change={('dbg quest A1_V_VivecInformants', 1): {'out': [
            'Vivec Informants (A1_V_VivecInformants): stage 0 now, active; 6 stages']}}),
            9, 'informantskept', 'waitfor line "stage 1 now, active"')
        # the level read back after the load is not 3 (the last dbg levelup of the run)
        last = sum(1 for x in self.run_informants()
                   if re.search(r' completed in [0-9.]+ s: (?:try \d+/\d+: )?dbg levelup at ', x))
        self.assertFails(self.run_informants(change={('dbg levelup', last): {'out': [
            'Level 2, level progress 0/10']}}), 9, 'informantskept', 'waitfor line "Level 3, level progress "')


class HappeningsTests(unittest.TestCase):
    """PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: the rest's end lines (engine/aga/src/aw_rest.h) and the box, dialogue and
    attack lines of dbg events (engine/aga/src/aw_events.h), read in the forms the engine prints them
    (tests/aga_wait_test.c, tests/aga_events_lines_test.c)."""

    LINES = [
        'rest: ended: woken by a WakeUpPC from global script dbattackScript after 4 of 8 hours; placed during the rest: '
        'db_assassin1b (reference 9301) by PlaceAtPC from global script dbattackScript; at ' + BED_PLACE,
        'rest: ended: the wilderness roll after 9 of 12 hours: sleep list ex_bittercoast_sleep, roll 1 of 0..11, a cut '
        'below 3; creature: ex_mudcrab (reference 77); at map seyda, Exterior, cell -2,-9 (Bitter Coast Region), local '
        '266 36 74, global -10198 -71534 232, facing NE 45 P:0',
        'rest: ended: the window closed by other code after 3 of 8 hours, not a WakeUpPC; at ' + BED_PLACE,
        'rest: ended: the level-up box after a full rest of 8 hours; at ' + BED_PLACE,
        'rest: ended: a full rest of 8 hours, no level-up box; at ' + BED_PLACE,
        'rest: ended: a full wait of 1 hour; at ' + BED_PLACE,
        'rest: ended: no clock after 2 of 8 hours; at ' + BED_PLACE,
        'rest: ended: the game ended or was left after 2 of 8 hours; at no game',
        'Event: Message box (by global script ex_dream; buttons 1: [Ok]; at %s; text: You had a disturbing dream. (and '
        'more); at the end)' % BED_PLACE,
        'Event: Message box notice (by the engine\'s rest interruption; no buttons, a timed notice; at %s; text: Your '
        'rest has been interrupted.)' % BED_PLACE,
        'Event: Message box button (by global script ex_dream; pressed 1 of 1: [Ok]; at %s)' % BED_PLACE,
        'Event: Dialogue opened (by a script\'s ForceGreeting from script ex_follower on reference 4410; speaker: '
        'caius cosades, reference 4410; greeting: INFO entry 12, topic greeting 1; at %s)' % BED_PLACE,
        'Event: Dialogue topic (speaker: caius cosades, reference 4410; topic: orders; answer: INFO entry 40; at %s)'
        % BED_PLACE,
        'Event: Dialogue choice (speaker: caius cosades, reference 4410; choice 1: Yes.; answer: none; at %s)' % BED_PLACE,
        'Event: Attack (attacker: db_assassin1b, reference 9301, at local 10 -20 34; cause: script dbattackScript\'s '
        'StartCombat (run on ref 0, the actor ref 9301); placed by PlaceAtPC from global script dbattackScript; at %s)'
        % BED_PLACE,
        'Event: Journal updated (id: A1_Dreams, index 1)',
        'dbg rest: after: health 55/55; woken after 4 of 8 hours (a script\'s WakeUpPC); now 7 p.m.',
    ]

    def test_each_line_its_kind_and_place(self):
        got = ql.happenings(list(enumerate(self.LINES)))
        self.assertEqual([k for _, k, _, _ in got], ['rest'] * 8 + ['box', 'notice', 'button', 'dialogue', 'topic',
                                                                  'choice', 'attack'])
        self.assertEqual([no for no, _, _, _ in got], list(range(15)))      # neither the journal nor dbg rest's line
        places = [p for _, _, _, p in got]
        self.assertEqual(places[1], 'map seyda, Exterior, cell -2,-9 (Bitter Coast Region), local 266 36 74, global '
                                    '-10198 -71534 232, facing NE 45 P:0')
        self.assertEqual(places[7], 'no game')
        self.assertTrue(all(p == BED_PLACE for i, p in enumerate(places) if i not in (1, 7)), places)

    def test_each_rest_its_one_cause(self):
        self.assertEqual([ql.rest_cause(t) for t in self.LINES[:8]], [
            'a WakeUpPC from global script dbattackScript', 'the wilderness roll', 'the window closed by other code',
            'the level-up box', 'a full rest', 'a full wait', 'no clock', 'the game left'])
        self.assertEqual(ql.rest_cause(self.LINES[-1]), '')
        self.assertEqual(ql.rest_cause('rest: ended: woken by a WakeUpPC from an unnamed caller after 2 of 8 hours; at '
                                       'no game'), 'a WakeUpPC from an unnamed caller')


class TombWalkTests(unittest.TestCase):
    """Rung 5 with the tomb walked (quests/main/tomb_walk_to_llevule_skull): from the save sharn_errand, the road
    from the Balmora Mages Guild run over the map borders to the crossroads east of Seyda Neen (stage tombway), the
    tomb's door outside run to, then on foot: through it, two hinged doors opened, the skull reached, the undead fought;
    the skull taken and kept over llevule_skull. MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: no leg teleports; the kit (given
    and equipped by the console) keeps the result INTERVENED."""

    SAVED = {'map': 'bmmages', 'journal': SHARN_ERRAND['journal'], 'items': SHARN_ERRAND['items']}
    FIGHTS = (332331, 332329, 376620)   # a fight on the first try of these legs

    def run_tomb(self, hostile=FIGHTS, **kw):
        return TombRun(quest=TOMB, total=TOMB_STEPS, saved=self.SAVED, talks=((None, -1, []),), hostile=hostile,
                       **kw).log()

    assertFails = LadderTests.assertFails

    def test_a_kit_that_leaves_the_normal_weapon_readied_fails_before_the_tomb(self):
        # the r3 run: the iron battle axe readied, which the ancestor ghost resists; the r4 run: Fireblade, a short blade
        # Hors has at 5, missed 398 swings at a chance of -10; the kit must ready the silver war axe (Axe, a major skill)
        # since v0.0.75 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the axe bought in Pelagiad, put on with the inventory
        # window's own keys (DBG-WINDOW-KEYS-75), never given or put on by the console
        kit = script_lines(ROOT / 'tests/macros/quests/main/seg_tomb_kit.awdbg')
        texts = [t for _, t in kit]
        self.assertLess(texts.index('dbg inventory equip "silver war axe"'), texts.index('dbg ready weapon'))
        self.assertEqual(texts[texts.index('dbg inventory equip "silver war axe"') + 1],
                         'waitfor line "inventory: equip: done: 1 silver war axe " timeout 10')
        self.assertEqual(texts[texts.index('dbg ready weapon') + 1], 'waitfor line "(silver war axe)" timeout 30')
        self.assertFalse([t for t in texts if '->additem' in t or '->equip' in t])
        self.assertIn('assert item fireblade = 1', texts)   # Sharn's gift stays carried
        # the equip refused (the axe not bought, the hand keeps the iron axe or Fireblade): the kit fails there
        for kept, game in (('iron battle axe', {'right': 'iron battle axe'}), ('fireblade', {'right': 'fireblade'})):
            lines = self.run_tomb(change={('dbg inventory equip "silver war axe"', 1): {
                'out': ['inventory: equip: REFUSED: not carried: silver war axe; the inventory window closed'],
                'game': game}})
            v, line = judge(lines)
            self.assertTrue(line.startswith('QUEST RESULT FAIL (stage tombkit, outside the ladder): step failed: waitfor '
                                            'line "inventory: equip: done: 1 silver war axe "'), (kept, line))
        # too little gold on Mebestian Ence's page: the purchase fails there by name, before the kit
        poor = {'out': ['barter: buy: REFUSED: not enough gold: silver war axe "Silver War Axe" costs 141 gold, the '
                        'player has 90 (the page\'s own refusal); 0 of 1 bought for 0 gold, gold 90 -> 90, carried 0 -> '
                        '0; the Barter page closed']}
        v, line = judge(self.run_tomb(change={('dbg barter buy "silver war axe" 1', 1): poor}))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage axebuy, outside the ladder): step failed: waitfor '
                                        'line "barter: buy: done: 1 silver war axe "'), line)

    def test_the_walk_starts_from_the_errand_save_and_marks_its_stages(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(TOMB)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sharn_errand', 'from': ERRAND})
        self.assertEqual(e['header']['saves'], ['llevule_skull'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (TOMB + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[TOMB]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), TOMB_STEPS)
        legs = [int(re.search(r'leg (\d+) of 5', t).group(1)) for _, t in steps if t.startswith('echo ladder tombroad:')]
        self.assertEqual(legs, [1, 2, 3, 4, 5])
        way = [int(re.search(r'leg (\d+) of 7', t).group(1)) for _, t in steps if t.startswith('echo ladder tombway:')]
        self.assertEqual(way, [1, 2, 3, 4, 5, 6, 7])
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): the silver war axe bought in Pelagiad on the way, between
        # the signpost west of Pelagiad and the crossroads: into the shop, the purchase, the equip, out to the crossroads
        self.assertEqual([s['id'] for s in ql.QUESTS[TOMB]['stages'][1:7]],
                         ['tombway', 'shoproad', 'axebuy', 'tombkit', 'crossroads', 'tombroad'])
        # the same skull, take and kept stages as the rung's other entry
        self.assertEqual(ql.QUESTS[TOMB]['stages'][7:],
                         ql.QUESTS['quests/main/from_sharn_errand_to_llevule_skull']['stages'][2:])
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the road runs the signposts of rung 1 the other way, from the guild's door
        # out; leg 1 of the tomb runs from the crossroads; leg 2 walks straight (its cell has no path grid); no goto or
        # interact takes the auto way or tp anywhere in the rung
        texts = [t for _, t in steps]
        runs = [int(re.match(r'^dbg goto ref (\d+) run path$', t).group(1)) for t in texts
                if re.match(r'^dbg goto ref \d+ run path$', t)]
        self.assertEqual(runs, [323901, 363253, 341563, 363568, 6130, 3376, 341492, 148757])
        # legs 2 and 3 (since v0.0.79): out of Balmora by the library's road, its points 1 to 63, the last where the
        # road from the signpost to Caius's house starts (LEG9's file), never over the hillside above the town
        self.assertEqual([t for t in texts if t.startswith('dbg goto waypoint ')],
                         ['dbg goto waypoint guild_to_arkngthand run path ' + x
                          for x in ('to 38', 'resume', 'from 39 to 63', 'resume')])
        import awpoint
        road, town = (awpoint.read_file(ROOT / 'tests/macros/waypoints' / (x + '.awpoint')).points
                      for x in ('guild_to_arkngthand', LEG9[2]))
        self.assertEqual((road[37], road[62]), ((-18896, -19856, 213), town[0]))
        self.assertIn('dbg interact ref 41910 walk path', texts)
        self.assertIn('dbg interact ref 3376 walk path', texts)       # the shop's street door in Pelagiad
        self.assertIn('dbg interact ref 368294 walk path', texts)     # its door out
        buy = texts.index('dbg barter buy "silver war axe" 1')
        self.assertLess(texts.index('dbg interact ref 3376 walk path'), buy)
        self.assertLess(buy, texts.index('dbg interact ref 368294 walk path'))
        self.assertFalse([t for t in texts if '->additem' in t or t.startswith(('dbg give', 'aw_inventory give'))])
        self.assertIn('dbg interact ref 148757 walk', texts)
        self.assertEqual([t for t in texts if re.match(r'^dbg (goto|interact) ref \d+ (auto|tp)\b', t)], [])
        # the walks inside fight back while they go: stopped, the attackers fought, walked on; when the fight brought
        # nobody down the same walk is sent and waited for to its end (seg_tomb_fight_on, v0.0.79), not stopped again
        for ref in (332331, 332329, 376620):
            at = [i for i, (_, t) in enumerate(steps) if t == 'dbg goto ref %d walk path' % ref]
            # the skull's last steps walk too since v0.0.75 (seg_tomb_skull: never the auto way)
            self.assertEqual(len(at), 4 if ref == 376620 else 3, ref)
            walk = 'dbg goto ref %d walk path' % ref
            self.assertEqual([t for _, t in steps[at[0] + 1:at[2] + 2] if not t.startswith('echo ')],
                             ['until line ": nothing runs" tries 90', 'sleep 2', 'if hostile', 'dbg goto stop',
                              'dbg fightallhostiles once', 'waitfor line "killed, " timeout 300',
                              'if line ", 0 killed, "', walk, 'waitfor line "goto: done" timeout 600', 'else', walk, 'end'])

    def test_the_road_south_runs_its_points_where_the_engine_would_leave_the_line(self):
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 (since v0.0.75-dev12): by the engine's own route rules (tools/walk_route.py
        # engine_route) legs 4 and 7 of the road (leg 3 too, up to v0.0.78), the run to the shop and the run to the crossroads left their lines
        # for a far path grid's point or walked a grid route's long straight tail; on the v0.0.75-dev11 hull the
        # straight line from the crossroads to the tomb's door is not open. Each runs the points tools/walk_route.py
        # planned on that hull first, each with its place row, in the leg's own cells
        # (the tomb's leg 1 points stand in the rung's macro before quests/main/seg_tomb_entrance with the leg's marker:
        # a call's steps, its nested calls included, fit one part of the executor's 64 steps)
        heads = (ROOT / 'tests/macros' / (TOMB + '.awdbg')).read_text(encoding='utf-8')
        for stage, n, cells in (('tombway', 4, ((-2, -3), (-1, -3))),
                                ('tombway', 7, ((-1, -7),)), ('shoproad', 1, ((-1, -7), (0, -7))),
                                ('crossroads', 2, ((0, -7), (0, -8), (0, -9))), ('tombroad', 1, ((0, -9), (-1, -9)))):
            points = leg_points(TOMB, stage, n)
            self.assertGreaterEqual(len(points), 3, (stage, n))
            for x in points:
                self.assertTrue(POINT.match(x) and x.endswith(' run path'), x)
                self.assertIn(' global %s %s %s\n' % tuple(x.split()[3:6]), heads, x)
                self.assertIn(tuple(int(v) // 8192 for v in x.split()[3:5]), cells, (stage, n, x))
        texts = [x for _, x in script_lines(ROOT / 'tests/macros' / (TOMB + '.awdbg'))]
        self.assertEqual(texts[texts.index('call quests/main/seg_tomb_entrance') - 7],
                         'echo ladder tombroad: leg 1 of 5, the door of Andrano Ancestral Tomb, reference 148757, '
                         'cell -1,-9')
        self.assertNotIn('echo ladder tombroad: leg 1 of 5, ',
                         (ROOT / 'tests/macros/quests/main/seg_tomb_entrance.awdbg').read_text(encoding='utf-8'))
        # the signpost west of Pelagiad stands in a pocket of its own post's signs and fence: leg 7 ends east of it,
        # where rung 1's leg 4 ends, within the run key's reach of the post; the run to the shop ends at the street
        # door's arrival point outside, where the run to the crossroads starts (the door out, reference 368294, leaves
        # the player at master 2825.9 -56836.2)
        last = [float(v) for v in leg_points(TOMB, 'tombway', 7)[-1].split()[3:5]]
        self.assertLess(math.dist(last, [float(v) for v in road_points(QUEST, 341492, 6130)[-1].split()[3:5]]), 64)
        shop = [float(v) for v in leg_points(TOMB, 'shoproad', 1)[-1].split()[3:5]]
        self.assertLess(math.dist(shop, (2825.9, -56836.2)), 64)
        # the tomb's leg 1 ends by the tomb's arrival point outside (its way out, reference 322676, leaves the player
        # at master -809.6 -66192.3), then the door by the run key
        door = [float(v) for v in leg_points(TOMB, 'tombroad', 1)[-1].split()[3:5]]
        self.assertLess(math.dist(door, (-809.6, -66192.3)), 96)   # the lattice's node beside it, 66 away

    def test_the_two_kits_fit_the_gold_carried(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): rungs 2 and 7 buy their kits with the gold the character
        # has until rung 8's orders, 87 from the census office and Caius's 200 (no other gold comes in rungs 3 to 6);
        # at the wares' record values (the model's prices) the two axes and one potion; the pages ask up to about 21 %
        # more for Hors (engine/aga/src/aw_dial.c AW_DialTradePrice at disposition 30), 252 at most: a margin of 35 kept,
        # which a second potion would take below nothing (the coordinator, 2026-12-19: a failed buy costs a whole run)
        spent = 0
        for quest in (BOX, TOMB):
            for st in ql.QUESTS[quest]['stages']:
                if st['kind'] == 'buy':
                    for item, count in st.get('wares') or ((st['item'], st.get('count', 1)),):
                        spent += WARES[st['speaker']][item][1] * count
        self.assertEqual(spent, 50 + 35 + 120)
        self.assertLessEqual(round(spent * 1.21) + 35, 87 + 200)
        self.assertGreater(round((spent + 35) * 1.21), 87 + 200)

    def test_the_walk_passes_with_the_undead_fought(self):
        v, line = judge(self.run_tomb())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 16 legs, 16 without a teleport; %s; '
                               'items used played: tombkit (equip 1 silver war axe)' % TOMB_PURCHASES,
                         '\n'.join(v.lines()))
        road = [d for s, r, ok, d in v.report if s == 'tombroad' and ok is not False]
        self.assertTrue(road and road[0].endswith('fought on the walk: Skeleton Archer (reference 441380), Bonewalker '
                                                  '(reference 331123), Skeleton (reference 452515)'), road)
        self.assertEqual([ok for s, r, ok, d in v.report if s in ('tombway', 'tombroad')], [True, True])
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] + ['reached'] * 6 + [
            'reached', 'door used', 'door used', 'reached'] + [
            'reached', 'door used', 'door opened', 'door opened', 'reached'])
        # the road over the map borders: balmora to vf0940, vf0939, vf0930, Pelagiad's vf1017 and seyda, every leg by
        # the player's keys
        self.assertEqual([lg['kind'] for lg in v.legs[:11]], ['waypoint-assisted'] * 11)
        self.assertEqual([lg['route'].split('map border walked over ')[-1] for lg in v.legs[3:11]
                          if 'map border' in lg['route']],
                         ['(balmora to vf0940)', '(vf0940 to vf0939)', '(vf0939 to vf0930)', '(vf0930 to vf1017)',
                          '(vf1017 to seyda)'])

    def test_a_door_found_open_is_left_alone(self):
        # a use would close a door that stands open: none is sent, and the leg ends with its walk
        lines = self.run_tomb(open_doors=(332329,))
        v, line = judge(lines)
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))   # nothing stands in for the player since v0.0.75
        self.assertEqual((v.legs[11 + 3]['tries'], v.legs[11 + 3]['outcome']), (1, 'reached'))
        self.assertIn('tomb : the door 332329 stands open already ', lines)
        self.assertFalse([x for x in lines if 'completed in' in x and 'dbg interact ref 332329' in x])
        self.assertEqual(v.legs[11 + 2]['outcome'], 'door opened')

    def test_a_walk_attacked_on_the_way_is_stopped_fought_and_walked_on(self):
        v, line = judge(self.run_tomb(hostile=(), attacked=(332331, 332329, 376620)))
        self.assertTrue(line.startswith('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 16 legs, 16 without a '
                                        'teleport'), '\n'.join(v.lines()))
        self.assertEqual([lg['fights'] for lg in v.legs][11 + 2:], [1, 1, 1])
        self.assertEqual([lg['outcome'] for lg in v.legs][11:], ['reached', 'door used', 'door opened', 'door opened',
                                                                'reached'])
        lines = self.run_tomb(hostile=(), attacked=(332331, 332329, 376620))
        stops = [x for x in lines if x.startswith('goto: done: failed: interrupted: stopped by dbg goto stop')]
        self.assertEqual(len(stops), 3)
        # a walk that never ends (dbg goto status never says nothing runs): its loop's 90 tries run out in the leg (the
        # first dbg goto status is the road's, leg 1 of tombway: the guild's door; the second leg 1 of crossroads: the
        # shop's door out)
        busy = {'out': ['goto: walking, in_velothismall_ndoor_01 (door, reference 332331), 4 s since it started']}
        self.assertFails(self.run_tomb(change={('dbg goto status', k): busy for k in range(3, 93)}), 2, 'tombroad',
                         'leg 3 of 5', 'until line ": nothing runs" tries 90')

    def test_the_walk_fails_without_a_fight_or_with_a_teleport_inside(self):
        v = self.assertFails(self.run_tomb(hostile=()), 2, 'tombroad', 'none of the place\'s 8 foes fought')
        # an undead that is not the tomb's own (a creature of another place) does not count
        self.assertFails(self.run_tomb(foes=[(9001, 'Cliff Racer')] * 3), 2, 'tombroad', 'none of the place')
        # leg 4's door reached by a teleport: the walk is not played there
        made = TombRun(quest=TOMB, total=TOMB_STEPS, saved=self.SAVED, talks=((None, -1, []),), hostile=self.FIGHTS)
        made.room = 1   # past the first door
        made.command('dbg view walk 634 1236', 1)
        out = made.command('dbg interact ref 332329 walk path', 1)
        out = [x.replace('waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round',
                         'teleport-assisted; route teleport fallback (not in the scene in play)') for x in out]
        self.assertFails(self.run_tomb(change={('dbg interact ref 332329 walk path', 1): {'out': out}}), 2,
                         'tombroad', 'leg 4 teleported where the walk is played (legs 1 to 5)')
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the tomb's door outside reached by a teleport (leg 1, a teleport up to
        # v0.0.74) and a signpost of the road teleported to: each fails its road
        made = TombRun(quest=TOMB, total=TOMB_STEPS, saved=self.SAVED, talks=((None, -1, []),), hostile=self.FIGHTS)
        made.game['map'] = 'balmora'
        flew = made.command('dbg goto ref 148757 auto path', 1)
        self.assertIn('; teleport-assisted; route teleport fallback (the target is in map seyda)', flew[-1])
        self.assertFails(self.run_tomb(change={('dbg goto ref 148757 run path', 1): {'out': flew}}), 2, 'tombroad',
                         'leg 1 teleported where the walk is played (legs 1 to 5)')
        made.game['map'] = 'balmora'
        flew = made.command('dbg goto ref 363253 auto path', 1)
        self.assertFails(self.run_tomb(change={('dbg goto ref 363253 run path', 1): {'out': flew}}), 2, 'tombway',
                         'leg 4 teleported where the walk is played (legs 1 to 7)')
        self.assertIsNotNone(v)

    def test_a_door_that_never_opens_fails_its_leg(self):
        # the door's use changes nothing (not a hinged door in this build): six tries, then the road's rung fails
        nothing = {'out': ['interact: done: failed: nothing happened: in_velothismall_ndoor_01 (reference 332331); '
                           'at map ri8c361151ce, Interior, cell "Andrano Ancestral Tomb", local 1088 5636 13760, '
                           'facing S; waypoint-assisted; route grid']}
        self.assertFails(self.run_tomb(change={('dbg interact ref 332331 walk path', k): nothing for k in range(1, 7)}),
                         2, 'tombroad', 'leg 3 of 5')

    def test_each_door_is_used_from_in_front_of_its_leaf_facing_it(self):
        # DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: before each use the player walks to a point in front of the leaf; the
        # walk stops within 12 units of that point, so from the r5 spot beside leg 4's doorway (map local 678 1243) it
        # still ends in front of the leaf. MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): no console facing (dbg
        # aim, a forced target) before the use, which turns the view to the leaf itself
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (TOMB + '.awdbg'))]
        self.assertFalse([x for x in steps if x.startswith('dbg aim ')])
        for ref, came_from in ((332331, (253, 1417)), (332329, (678, 1243))):
            use = steps.index('dbg interact ref %d walk path' % ref)
            walk, reached = steps[use - 2:use]
            m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', walk)
            self.assertTrue(m, (ref, walk))
            self.assertEqual(reached, 'waitfor line "Walk to: reached." timeout 30')
            lo, hi, face = TOMB_LEAVES[ref]
            x, y = int(m.group(1)), int(m.group(2))
            self.assertTrue(lo < x < hi and 0 < y - face <= 40, (ref, x, y))
            dx, dy = came_from[0] - x, came_from[1] - y
            far = (dx * dx + dy * dy) ** 0.5
            stop = (x + 12 * dx / far, y + 12 * dy / far) if far > 12 else came_from
            self.assertTrue(lo < stop[0] < hi and 0 < stop[1] - face <= 40, (ref, stop))

    def test_a_use_from_beside_the_doorway_is_refused_and_fails_the_leg(self):
        # r5: the walk ended inside 332329's hinge square but beside its doorway; the use's aim points missed the leaf
        # six times, so leg 4 fails with the refusal, never a pass
        lines = self.run_tomb(walk_ends={(634, 1236): (678, 1243)})
        self.assertEqual(sum(1 for x in lines if x == TOMB_REFUSED), 6)
        self.assertFails(lines, 2, 'tombroad', 'leg 4 of 5', 'until line "interact: done: door opened" tries 6')

    def test_each_door_is_left_out_of_its_swing_before_the_route_goes_on(self):
        # r6: leg 3's use left the player in the swing of 332331's leaf (map local 247 1430); the leaf stopped across
        # the doorway and leg 4's walk on the grid stopped at it. After each use the player walks out of the swing, to
        # a point on the route's grid on the side it comes from, and waits while the leaf turns on (a second at most)
        route = {332331: ((201.2, 1440.2), (258.0, 1438.2)),   # the grid's link from point 49 to point 50
                 332329: ((482.2, 1252.2), (640.2, 1253.2))}   # and from point 34 to point 33 (Morrowind.esm / 4)
        used_from = {332331: ((256, 1426), (247, 1430), (253, 1417)),   # the stand, r6's and r5's place of the use
                     332329: ((634, 1236), (636, 1242), (678, 1243))}   # the stand, its stop from point 33, r5's
        self.assertTrue(in_swing(332331, (247, 1430)) and in_swing(332331, (253, 1417)))
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (TOMB + '.awdbg'))]
        for ref in TOMB_HINGES:
            use = steps.index('dbg interact ref %d walk path' % ref)
            end = steps.index('end', use)
            self.assertEqual(steps[end + 1], 'end')   # a door that stands open is left alone
            walk, reached, wait = steps[end + 2:end + 5]
            m = re.match(r'^dbg view walk (-?\d+) (-?\d+)$', walk)
            self.assertTrue(m, (ref, walk))
            self.assertEqual((reached, wait), ('waitfor line "Walk to: reached." timeout 30', 'sleep 2'))
            goal = (int(m.group(1)), int(m.group(2)))
            self.assertEqual(tomb_side(goal), list(TOMB_HINGES).index(ref))
            (ax, ay), (bx, by) = route[ref]
            t = max(0.0, min(1.0, ((goal[0] - ax) * (bx - ax) + (goal[1] - ay) * (by - ay)) /
                             ((bx - ax) ** 2 + (by - ay) ** 2)))
            self.assertLess(math.hypot(goal[0] - ax - t * (bx - ax), goal[1] - ay - t * (by - ay)), 2, (ref, goal))
            for start in used_from[ref]:   # the walk stops 12 short of its point, on the line from where it starts
                far = math.hypot(start[0] - goal[0], start[1] - goal[1])
                stop = (goal[0] + 12 * (start[0] - goal[0]) / far, goal[1] + 12 * (start[1] - goal[1]) / far)
                self.assertFalse(in_swing(ref, stop), (ref, start, stop))
                self.assertGreater(stop[1] - TOMB_PLAYER[1], TOMB_HINGES[ref][1], (ref, start, stop))

    def test_a_player_left_in_the_swing_holds_the_door_and_fails_the_next_leg(self):
        # r6: the walk out of the swing ending where leg 3's use stood (map local 247 1430): the leaf stays across the
        # doorway, leg 4's walk on the grid stops at it, and the walk to the next door's leaf never arrives
        lines = self.run_tomb(walk_ends={(201, 1440): (247, 1430)})
        self.assertIn(TOMB_BLOCKED[1], lines)
        self.assertFails(lines, 2, 'tombroad', 'leg 4 of 5', 'waitfor line "Walk to: reached." timeout 30')
        # the same at the second door: leg 5's walk on the grid is blocked, and its last steps walk again and fail by
        # name (since v0.0.75 never the auto way's teleport), never a pass
        lines = self.run_tomb(walk_ends={(560, 1253): (636, 1242)})
        self.assertFails(lines, 2, 'tombroad', 'leg 5 of 5', 'until line "goto: done: reached" tries 6')
        self.assertFalse([x for x in lines if 'teleport-assisted' in x])


class MiloTests(unittest.TestCase):
    """Rung 9 as a waypoint entry (quests/main/from_vivec_informants_to_mehra_milo): from the save vivec_informants,
    Mehra Milo in the Library of Vivec, her two greetings (greeting stages: no topic, the journal index set as the
    window opens), Progress of Truth and the Nerevarine cult, kept over mehra_milo."""

    SAVED = {'map': 'bmcaius', 'journal': dict(InformantsTests.SAVED['journal'], A1_V_VivecInformants=1),
             'items': dict(InformantsTests.SAVED['items'], bk_a1_v_vivecinformants=1, gold_001=saved_gold(MILO))}

    def run_milo(self, **kw):
        return MiloRun(quest=MILO, total=MILO_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_informants_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(MILO)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'vivec_informants', 'from': INFORMANTS})
        self.assertEqual(e['header']['saves'], ['mehra_milo'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (MILO + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[MILO]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), MILO_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_informants.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_vivec_informants.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        self.assertEqual([t.split()[1] for _, t in steps if t.startswith('on ')],
                         ['death', 'arrest', 'messagebox', 'levelup'])

    def test_the_rung_passes_with_both_greetings_read(self):
        v, line = judge(self.run_milo())
        self.assertEqual(line, MILO_PASS, '\n'.join(v.lines()))
        rungs = [(s, r) for s, r, ok, _ in v.report if ok]
        for stage in ('milo', 'backroom'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        greet = [d for s, r, ok, d in v.report if (s, r) == ('backroom', 5)]
        self.assertTrue(greet[0].startswith('Event: Journal updated (id: A1_10_MehraMilo, index 20), set as the window '
                                            'opened'), greet)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:progress of truth: topic "Progress of Truth", INFO entry 4601',
            'topic:nerevarine cult: topic "Nerevarine cult", INFO entry 4602'])
        self.assertEqual({leg['kind'] for leg in v.legs}, {'waypoint-assisted'})

    def test_the_way_to_the_library_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of Caius's house and to the caravaner walked, his Travel row, the ride
        # to Vivec by the menu with the gold read before and after, then the Hall of Wisdom's doors walked to her
        steps = chain_lines(ROOT / 'tests' / 'macros' / (MILO + '.awdbg'))
        texts = [x for _, x in steps]
        self.assertEqual([t for t in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', t) or
                          t.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount', 'dbg autodialogue guided service:'))]
        self.assertEqual(way[:15], [
            'dbg interact ref 57327 walk path', 'waitfor map balmora timeout 300',
            'dbg goto ref 270749 walk path', 'player->getitemcount gold_001', 'dbg interact ref 270749 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride vivec', 'waitfor map vivec_city timeout 300',
            'player->getitemcount gold_001',
            'dbg interact ref 117172 walk path', 'waitfor map vpi008 timeout 300',
            'dbg interact ref 482637 walk path', 'waitfor map vpi011 timeout 300',
            'dbg goto ref %d walk path' % MILO_REF, 'dbg interact ref %d walk path' % MILO_REF])

    def test_the_ride_shows_the_fare_off_the_gold(self):
        v, line = judge(self.run_milo())
        fare, gold = ride('selvil sareloth', 18), self.SAVED['items']['gold_001']
        rows = [d for s, r, ok, d in v.report if s == 'strider']
        self.assertTrue(rows and 'the gold %d before the ride, %d after the arrival' % (gold, gold - fare) in rows[0],
                        rows)
        self.assertIn('travel: ride: done: "Vivec" (map vivec_city), %d gold paid, 4 hours: the arrival loads' % fare,
                      rows[0])

    def test_a_gold_read_that_did_not_drop_by_the_fare_fails_the_ride(self):
        gold = self.SAVED['items']['gold_001']
        lines = self.run_milo(change={('player->getitemcount gold_001', 2): {
            'out': ['getitemcount gold_001 -> %d' % gold]}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage strider, outside the ladder): the gold read %d '
                                        'before the ride and %d after the arrival: 0 less, not the %d gold paid'
                                        % (gold, gold, ride('selvil sareloth', 18))), line)

    def test_a_ride_without_the_gold_read_fails(self):
        lines = self.run_milo(change={('player->getitemcount gold_001', 1): {'out': []}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage strider, outside the ladder): no gold read before '
                                        'the ride (player->getitemcount gold_001)'), line)

    def test_a_door_the_walk_cannot_reach_fails_the_road_by_its_leg(self):
        # the walk never reached the Hall of Wisdom's door: four tries, then the run stops there and names the leg
        miss = ['interact: start: door ex_velothi_loaddoor_01, reference 117172, base, Exterior cell 4,-12 at global '
                '33855 -97711 670; by walk over the path grid',
                'interact: done: failed: not reached: reference 117172 past where the walk stopped; at map vivec_city, '
                'Exterior, cell 3,-10 (Ascadian Isles Region), local 0 0 0, global 32768 -92160 0, facing S; '
                'waypoint-assisted; route grid, 40 of 52 points walked']
        lines = self.run_milo(change={('dbg interact ref 117172 walk path', k): {'out': miss, 'game': {
            'map': 'vivec_city'}} for k in range(1, 5)})
        self.assertFails(lines, 2, 'library', 'leg 1 of 3: step failed: end (until map vpi008 tries 4: not true after '
                         '4 tries', 'not reached: reference 117172')
        self.assertTrue(lines[-1].startswith('dbgscript ') and ' done: failed ' in lines[-1], lines[-1])

    def test_her_walk_may_take_several_uses(self):
        lines = self.run_milo(walk=4)
        v, line = judge(lines)
        self.assertEqual(v.result(), 'PASS', '\n'.join(v.lines()))
        self.assertEqual(sum(1 for x in lines if x == MILO_WALKED), 6)   # the first greeting, then 5 in the back room

    def test_a_walk_that_never_ends_fails_the_second_greeting(self):
        # her AiTravel never done (travelDone stays 0): the follow-me greeting every time, the loop ends after its tries
        v = self.assertFails(self.run_milo(walk=99), 5, 'backroom', 'no A1_10_MehraMilo index 20 set by the greeting')
        self.assertIn('until journal A1_10_MehraMilo >= 20 tries 12: not true after 12 tries', v.result_line())

    def test_a_journal_index_not_set_by_the_greeting_fails_rung_5(self):
        # the first use's window opens without the greeting's journal (another greeting picked)
        self.assertFails(self.run_milo(change={('dbg interact ref %d walk path' % MILO_REF, 1): {
            'out': [MILO_WALKED, MiloRun.DONE]}}), 5, 'milo', 'no A1_10_MehraMilo index 10 set by the greeting')
        # index 20 printed after the window opened (not the greeting's): the run goes on, rung 5 has no evidence
        late = [MILO_WALKED, MiloRun.DONE] + MiloRun.journal(20, 'late')
        self.assertFails(self.run_milo(walk=0, change={('dbg interact ref %d walk path' % MILO_REF, 2): {'out': late}}),
                         5, 'backroom', 'no A1_10_MehraMilo index 20 set by the greeting')

    def test_rungs_of_the_topics_and_the_save(self):
        lines = self.run_milo(change={('dbg autodialogue guided topic:nerevarine_cult', 1): {'out': [
            'Autodialogue: guided, 1 step: topic:nerevarine cult',
            'Autodialogue: conversation open (Mehra Milo), generation 1',
            'Autodialogue step 1/1 topic:nerevarine cult: OK: topic "Nerevarine cult", INFO entry 4603, generation 2',
            'Autodialogue: done: OK (1 step, Mehra Milo)']}})
        self.assertFails(lines, 7, 'milocult', 'waitfor journal A1_10_MehraMilo = 50')
        self.assertFails(self.run_milo(change={('dbg quest A1_10_MehraMilo', 1): {'out': [
            'Mehra Milo (A1_10_MehraMilo): stage 30 now, active; 5 stages']}}),
            9, 'milokept', 'waitfor line "stage 50 now, finished"')
        # the stage kept but not read finished (the expansions' mark missing from the image's journal): rung 9 too
        self.assertFails(self.run_milo(change={('dbg quest A1_10_MehraMilo', 1): {'out': [
            'Mehra Milo (A1_10_MehraMilo): stage 50 now, active; 5 stages']}}),
            9, 'milokept', 'waitfor line "stage 50 now, finished"')


class HuleeyaTests(unittest.TestCase):
    """Rung 10 as a waypoint entry (quests/main/from_mehra_milo_to_huleeya): from the save mehra_milo, Huleeya in the
    Black Shalk Cornerclub, her three topics, the thugs fought (a fight stage, outside the ladder, played), the walk to
    Jobasha's Rare Books with her following, her script's index 20 there (an arrive stage), the Nerevarine cult, kept
    over huleeya."""

    SAVED = {'map': 'vpi011', 'journal': dict(MiloTests.SAVED['journal'], A1_10_MehraMilo=50),
             'items': dict(MiloTests.SAVED['items'], gold_001=saved_gold(HULEEYA))}

    def run_huleeya(self, **kw):
        return HuleeyaRun(quest=HULEEYA, total=HULEEYA_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_milo_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(HULEEYA)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'mehra_milo', 'from': MILO})
        self.assertEqual(e['header']['saves'], ['huleeya'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (HULEEYA + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[HULEEYA]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), HULEEYA_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_mehra.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_mehra_milo.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        self.assertEqual([t.split()[1] for _, t in steps if t.startswith('on ')],
                         ['death', 'arrest', 'messagebox', 'levelup'])
        # the walk with the follower never takes the teleport: it would leave her behind
        walks = [t for _, t in steps if re.match(r'^dbg (goto|interact) ref (%d|%d) ' % (CLUB_DOOR, SHOP_DOOR), t)]
        self.assertTrue(walks and all(t.endswith(' walk path') for t in walks), walks)
        # the thugs of the fight stage are the master's references, each read dead by the macro
        self.assertEqual(ql.QUESTS[HULEEYA]['stages'][5]['foes'], THUGS)
        for name in THUGS.values():
            self.assertIn('waitfor dead "%s" timeout 30' % name, [t for _, t in steps])

    def test_the_rung_passes_with_the_thugs_fought_and_huleeya_followed(self):
        v, line = judge(self.run_huleeya())
        self.assertEqual(line, HULEEYA_PASS, '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in (1, 2, 3, 6, 7, 8):
            self.assertIn(('arrival', rung), rungs)
        for stage in ('huleeya', 'fools', 'travel', 'cult'):
            for rung in range(3, 9):
                self.assertIn((stage, rung), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            "link:friend's bookstore: topic \"friend's bookstore\", INFO entry 7101",
            'link:troublesome fools: topic "troublesome fools", INFO entry 7102',
            'link:travel together: topic "travel together", INFO entry 7103',
            'choice:1: topic "travel together", INFO entry 7104',
            'link:nerevarine cult: topic "Nerevarine cult", INFO entry 7105'])
        self.assertEqual([lg['kind'] for lg in v.legs], ['waypoint-assisted'] * 11)
        script = [d for s, r, ok, d in v.report if (s, r) == ('arrival', 6)][0]
        self.assertIn('Event: Journal updated (id: A1_7HuleeyaInformant, index 20), set after the door by huleeya\'s '
                      'script', script)
        self.assertEqual(v.as_json()['fights'], [{'stage': 'thugs', 'fought': 3, 'foes': 3}])

    def test_huleeya_left_behind_fails_her_script_rung(self):
        # she did not come through Jobasha's door: her script never runs in the shop, no index 20
        self.assertFails(self.run_huleeya(follows=False), 6, 'arrival', 'waitfor journal A1_7HuleeyaInformant = 20',
                         'did huleeya come through the door?')

    def test_no_window_from_her_greeting_fails_rung_3_after_the_journal(self):
        v = self.assertFails(self.run_huleeya(greets=False), 3, 'arrival', 'waitfor screen dialogue',
                             'no window from the follower\'s ForceGreeting')
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertTrue({('arrival', 6), ('arrival', 7), ('arrival', 8)} <= rungs, rungs)

    def test_a_fight_that_never_met_the_thugs_fails_the_fight_stage(self):
        v, line = judge(self.run_huleeya(fought=()))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugs, outside the ladder): none of the 3 foes '
                                        'fought (urven davor 217852, ethys savil 217853, favel gobor 217854)'),
                        '\n'.join(v.lines()))

    def test_a_thug_left_alive_fails_the_fight_stage(self):
        v, line = judge(self.run_huleeya(dead=(217852, 217854)))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugs, outside the ladder): step failed: waitfor '
                                        'dead "ethys savil" timeout 30'), '\n'.join(v.lines()))

    def test_a_thug_dead_by_another_hand_fails_the_fight_stage(self):
        # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: each thug's death needs the engine's line of the player's own kill of
        # him (dbg events death), by his reference; Huleeya follows the player from her answer on, and a thug her
        # blow (or anyone's but the player's) killed is no fight of his; up to v0.0.76-dev4 the dead read alone passed
        lines = self.run_huleeya(others=(217853,))
        self.assertIn('Event: Death (id: ethys savil, reference 217853)', lines)
        self.assertEqual(len([x for x in lines if x.startswith('Event: Killed by the player (id: ')]), 2)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugs, outside the ladder): dead, but not by the '
                                        'player\'s own blow, shot or spell'), '\n'.join(v.lines()))
        self.assertIn('for ethys savil 217853', line)

    def test_the_thugs_bodies_are_looted_where_the_fight_left_them(self):
        # slice 4 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): after the three are read dead, three rounds over the bodies, each
        # one whose gear is not carried yet searched and disposed of (dbg npcloot REF dispose: all that is on it, the
        # thrown weapons too, and the body gone); then what the rung sells (THUG_LOOT) is read as carried
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (HULEEYA + '.awdbg'))]
        loots = [i for i, t in enumerate(texts) if t.startswith('dbg npcloot ')]
        self.assertEqual([texts[i] for i in loots], ['dbg npcloot %d dispose' % r for r in sorted(THUGS)] * 3)
        last_dead = max(texts.index('waitfor dead "%s" timeout 30' % n) for n in THUGS.values())
        self.assertLess(last_dead, loots[0])
        for i in loots:
            ref = int(texts[i].split()[2])
            # the thing that tells a body's search is on that body alone, and no save of the rung holds it before
            item = re.match(r'^if item "?([^"]+?)"? < 1$', texts[i - 1]).group(1)
            self.assertEqual([r for r, gear in THUG_GEAR.items() if item in gear], [ref], item)
            self.assertNotIn(item, self.SAVED['items'])
            # the search is waited for to its last line, FAILED as well as OK: a body under another is the next round's
            self.assertEqual(texts[i + 1:i + 4], ['waitfor line "dbg npcloot: at map" timeout 120', 'sleep 1', 'end'])
        checks = texts[loots[-1]:texts.index('dbg interact ref %d walk path' % CLUB_DOOR)]
        held = {m.group(1): int(m.group(2)) for m in (re.match(r'^assert item "?([^"]+?)"? >= (\d+)$', t)
                                                      for t in checks) if m}
        self.assertEqual(held, THUG_LOOT)
        lines = self.run_huleeya()
        for item in {i for gear in THUG_GEAR.values() for i in gear}:
            self.assertTrue([x for x in lines if x.startswith('Event: Item added (id: %s, count ' % item)], item)
        # three searches, each body's own OK line; the second and third round find nothing left to do
        self.assertEqual(len([x for x in lines if x.startswith('dbg npcloot: OK: ')]), 3)
        self.assertFalse([x for x in lines if x.startswith(('dbg npcloot: FAILED', 'dbg npcloot: REFUSED'))])
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS'), line)

    def sale(self, texts):
        """The sale's lines in the rung's steps TEXTS: from its stage mark to the next one."""
        a = next(i for i, t in enumerate(texts) if t.startswith('echo ladder thugsale:'))
        b = next(i for i, t in enumerate(texts) if i > a and t.startswith('echo ladder '))
        return texts[a:b]

    def test_the_thugs_gear_is_sold_to_miun_gei_once_huleeya_is_delivered(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: in play the purse was 19 after the book of rung 11, the ride of rung 12 is
        # 22. After her notes are given, on foot to Miun-Gei in the same waistworks; the weapon put away before his
        # window, the purse read before the first sale and after the last, everything the bodies gave (THUG_LOOT) sold
        # on its own done line, the cheapest first; on foot back to Jobasha's before the save rung 11 starts from
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (HULEEYA + '.awdbg'))]
        given = texts.index('waitfor item bk_a1_7_huleeyainformant = 1 timeout 10')
        doors = [texts.index('dbg interact ref %d walk path' % r) for r in (218155, 281812, MIUN_REF, 218895)]
        back = max(i for i, t in enumerate(texts) if t == 'dbg interact ref %d walk path' % SHOP_DOOR)
        kept = next(i for i, t in enumerate(texts) if t.startswith('echo ladder huleeyakept:'))
        order = [given] + doors + [back, kept]
        self.assertEqual(order, sorted(order))
        sale = self.sale(texts)
        wares = ql_stage(HULEEYA, 'thugsale')['wares']
        self.assertEqual(dict(wares), THUG_LOOT)
        sells = [i for i, t in enumerate(sale) if t.startswith('dbg barter sell ')]
        thrown = [('steel throwing knife', 10), ('steel throwing star', 10)]
        self.assertEqual([shlex.split(sale[i])[3:] for i in sells],
                         [[item, str(n)] for item, n in list(wares) + thrown])
        for i, (item, n) in zip(sells, list(wares) + thrown):
            self.assertEqual(sale[i + 1], 'waitfor line "barter: sell: done: %d %s " timeout 30' % (n, item))
        each = [sum(e) / n for _, n, e in stage_sales(HULEEYA, 'thugsale')]
        self.assertEqual(each, sorted(each))
        reads = [i for i, t in enumerate(sale) if t == 'player->getitemcount gold_001']
        self.assertEqual(len(reads), 2)
        self.assertLess(reads[0], sells[0])
        self.assertGreater(reads[1], sells[-1])
        self.assertLess(sale.index('dbg ready none'), sale.index('dbg interact ref %d walk path' % MIUN_REF))
        self.assertEqual(sale[reads[1] + 1],
                         'waitfor item gold_001 >= %d timeout 10' % stage_floor(HULEEYA, 'thugsale'))
        v, line = judge(self.run_huleeya())
        row = [d for s, r, ok, d in v.report if s == 'thugsale' and ok]
        gold = saved_gold(HULEEYA)
        self.assertTrue(row and 'the purse read %d before the first sale and ' % gold in row[0], row)
        legs = [d for s, r, ok, d in v.report if s in ('saleroad', 'shopback') and ok]
        self.assertEqual(legs, ['2 legs: 2 waypoint-assisted'] * 2)

    def test_the_throwing_weapons_are_sold_by_tens_as_far_as_they_go(self):
        # the fight may have spent some: the tens there are go after the gear, fewer than ten stay, none is needed
        for knives, stars, sold in ((20, 20, 4), (17, 9, 1), (0, 4, 0)):
            run = HuleeyaRun(quest=HULEEYA, total=HULEEYA_STEPS, saved=self.SAVED)
            for ref, item, n in ((217852, 'steel throwing knife', knives), (217853, 'steel throwing star', stars)):
                run.bodies[ref][item] = n
                if not n:
                    del run.bodies[ref][item]
            lines = run.log()
            self.assertEqual(len([x for x in lines if x.startswith('barter: sell: done: 10 steel throwing ')]), sold)
            self.assertFalse([x for x in lines if x.startswith('barter: sell: REFUSED')])
            v, line = judge(lines)
            self.assertEqual(line, HULEEYA_PASS, '\n'.join(v.lines()))

    def test_a_purse_that_will_not_last_stops_at_the_sale_by_name(self):
        # the purse the check asks leaves 60 gold after the book at its highest price: one gold less stops here, with
        # the reason, and not two rungs later at the silt strider
        floor = stage_floor(HULEEYA, 'thugsale')
        gear = sum(sum(e) for _, _, e in stage_sales(HULEEYA, 'thugsale'))
        for start, passes in ((floor - gear, True), (floor - gear - 1, False)):
            saved = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=start))
            run = HuleeyaRun(quest=HULEEYA, total=HULEEYA_STEPS, saved=saved)
            del run.bodies[217852]['steel throwing knife'], run.bodies[217853]['steel throwing star']
            v, line = judge(run.log())
            self.assertEqual(line.startswith('QUEST RESULT PASS'), passes, line)
            if not passes:
                self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugsale, outside the ladder): step failed: '
                                                'waitfor item gold_001 >= %d timeout 10' % floor), line)

    def test_a_body_under_another_is_reached_once_the_upper_one_is_gone(self):
        # in play on v0.0.79-dev2 Favel Gobor lay under Urven Davor: the use key's focus finds the upper body only, and
        # the search of the lower one ended FAILED after 13 s. Each way the bodies can lie is emptied in three rounds
        one, two, three = sorted(THUGS)
        for under in ({three: one}, {one: three}, {two: three}, {one: two, two: three}, {three: two, two: one},
                      {one: three, three: two}, {two: one, one: three}):
            lines = self.run_huleeya(under=under)
            v, line = judge(lines)
            self.assertTrue(line.startswith('QUEST RESULT PASS'), '%r\n%s' % (under, '\n'.join(v.lines())))
            self.assertEqual(len([x for x in lines if x.startswith('dbg npcloot: OK: ')]), 3, under)
        # the search by names, which leaves the bodies lying (the macro up to v0.0.79-dev2), passes only where none lies
        # on another
        for under, verdict in (({}, 'QUEST RESULT PASS'),
                               ({three: one}, 'QUEST RESULT FAIL (stage thugs, outside the ladder): step failed: '
                                              'waitfor line "dbg npcloot: OK" timeout 1')):
            run = HuleeyaRun(quest=HULEEYA, total=HULEEYA_STEPS, saved=self.SAVED, under=under)
            texts = [t for _, t in run.steps]
            a, b = texts.index('if item "steel shortsword" < 1'), texts.index('dbg screenshot thugs-looted')
            run.steps[a:b] = [(run.steps[a][0], x) for names in (
                '217852 "steel shortsword" netch_leather_boiled_cuirass netch_leather_greaves netch_leather_boots',
                '217852 "cloth bracer left" "cloth bracer right"',
                '217853 "steel tanto" common_shirt_02_h common_shoes_02 common_pants_02',
                '217854 "steel dagger" netch_leather_cuirass netch_leather_boots common_shirt_02_hh',
                '217854 common_pants_02') for x in (
                'dbg npcloot ' + names, 'waitfor line "dbg npcloot: at map" timeout 120',
                'waitfor line "dbg npcloot: OK" timeout 1')]
            run.total = sum(1 for _, t in run.steps if not t.startswith('on '))
            v, line = judge(run.log())
            self.assertTrue(line.startswith(verdict), '%r\n%s' % (under, '\n'.join(v.lines())))

    def test_a_body_that_does_not_open_fails_the_fight_stage(self):
        # tried in each of the three rounds, then the check of what is carried stops the run
        lines = self.run_huleeya(shut=(217853,))
        self.assertEqual(len([x for x in lines if x.startswith('dbg npcloot: FAILED: Ethys Savil ')]), 3)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugs, outside the ladder): step failed: assert item '
                                        'common_pants_02 >= 2'), '\n'.join(v.lines()))

    def test_a_thing_not_on_the_body_fails_the_fight_stage(self):
        # the thug's body already emptied of his boots (another hand took them): the loot is not counted as there
        run = HuleeyaRun(quest=HULEEYA, total=HULEEYA_STEPS, saved=self.SAVED)
        del run.bodies[217854]['netch_leather_boots']
        v, line = judge(run.log())
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage thugs, outside the ladder): step failed: assert item '
                                        'netch_leather_boots >= 2'), '\n'.join(v.lines()))

    def test_the_cornerclub_road_is_walked_door_by_door(self):
        # the macro's legs from the Library: each door used from the map before it, the map behind it waited for
        steps = chain_lines(ROOT / 'tests' / 'macros' / (HULEEYA + '.awdbg'))
        texts = [x for _, x in steps]
        texts = texts[:[i for i, x in enumerate(texts) if x.startswith('echo ladder huleeya:')][0]]
        uses = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        self.assertEqual(uses, [
            'dbg interact ref 216689 walk path', 'waitfor map vpi008 timeout 300',
            'dbg interact ref 482647 walk path', 'waitfor map vivec_city timeout 300',
            'dbg interact ref 186512 walk path', 'waitfor map vqi007 timeout 300',
            'dbg interact ref 216242 walk path', 'waitfor map vqi005 timeout 300',
            'dbg goto ref %d walk path' % HULEEYA_REF])
        self.assertEqual([ql.room_map(c) for c in ('Vivec, Foreign Quarter Lower Waistworks',
                                                   'Vivec, Black Shalk Cornerclub')], ['vqi007', 'vqi005'])

    def test_a_cornerclub_leg_the_walk_cannot_finish_fails_the_road(self):
        # the walk could not go on at the Lower Waistworks' door: since v0.0.75 no teleport takes over (walk path,
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75); four tries, then the run stops there and the road fails by the leg
        lines = self.run_huleeya(flown=(186512,))
        self.assertFails(lines, 2, 'cornerclub', 'leg 3 of 5: step failed: end (until map vqi007 tries 4: not true '
                         'after 4 tries', 'not reached: reference 186512')
        self.assertTrue(lines[-1].startswith('dbgscript ') and ' done: failed ' in lines[-1], lines[-1])

    def test_an_escort_walk_that_teleported_fails_the_road(self):
        self.assertFails(self.run_huleeya(walk='teleport-assisted'), 2, 'escort',
                         'legs 1, 2 teleported where the walk is played (legs 1 to 2)')

    @staticmethod
    def late_door(tries=1, through=True):
        """The club door's use whose watch ended before its load started (INTERACT-DOOR-WINDOW-LONG-FRAME-74: one
        frame of 4.3 s in the frame of the use, on a 64 MB replay): its done line says nothing happened, at the club;
        THROUGH: the door's load came after it all the same."""
        line = ('interact: done: failed: nothing happened: door no window, other scene, item, mover or door changed in '
                '4 s after the use (the game\'s time: 2 frames, each at most 0.1 s of it; 4.4 s by the clock); at map '
                'vqi005, Interior, cell "Vivec, Black Shalk Cornerclub", local unknown, facing E; waypoint-assisted; '
                'route grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round')
        start = ('interact: start: door door, reference %d, base game, map vqi005 (Interior) at 0 0 0; by walk, over '
                 'the path grid' % CLUB_DOOR)
        return {('dbg interact ref %d walk path' % CLUB_DOOR, n): {
            'out': [start, line], 'game': {'map': 'vqi007' if through else 'vqi005'}} for n in range(1, tries + 1)}

    def test_a_door_whose_load_came_after_its_use_ends_the_leg_by_the_scene(self):
        # the leg ends at the Lower Waistworks: the door is used once, never again from the other side, and the road
        # counts it as used, seen by the scene; on the done line alone the macro tried the door four times more
        lines = self.run_huleeya(change=self.late_door())
        v, line = judge(lines)
        # the road walked door by door (five legs to the club, two of the escort; v0.0.74-questchart 945467db8)
        self.assertEqual(line, HULEEYA_PASS, '\n'.join(v.lines()))
        self.assertEqual(sum(1 for x in lines if x.startswith('interact: start: door door, reference %d' % CLUB_DOOR)),
                         1)
        club = [lg for lg in v.legs if 'reference %d' % CLUB_DOOR in lg['what']]
        self.assertEqual([(lg['outcome'], lg['tries']) for lg in club], [('door used', 2)])   # its walk and its use
        self.assertTrue(club[0]['scene'].startswith('waitfor map vqi007 timeout 300'), club[0]['scene'])
        road = [d for s, r, ok, d in v.report if (s, r) == ('escort', 2) and ok][0]
        self.assertIn('leg 1: the door used, seen by the scene after its use said nothing happened (waitfor map '
                      'vqi007 timeout 300', road)
        # a door used on its done line is not marked
        v, line = judge(self.run_huleeya())
        self.assertEqual([lg['scene'] for lg in v.legs], [''] * 11)

    def test_a_door_that_truly_did_nothing_still_fails_the_road(self):
        # the scene never changed: four tries, then the until's end fails naming the map, and no leg is called used
        lines = self.run_huleeya(change=self.late_door(tries=4, through=False))
        v = self.assertFails(lines, 2, 'escort', 'until map vqi007 tries 4: not true after 4 tries: map vqi005')
        club = [lg for lg in v.legs if 'reference %d' % CLUB_DOOR in lg['what']]
        self.assertEqual([(lg['outcome'], lg['scene']) for lg in club], [('failed: nothing happened', '')])

    def test_jobashas_door_whose_load_came_after_its_use_is_judged_by_the_scene(self):
        # the arrival's single use: its done line says nothing happened in the Lower Waistworks, the shop loaded after
        # it and her script ran there; the arrival's rung 2 counts the door used, seen by the shop's map
        start = ('interact: start: door door, reference %d, base game, map vqi007 (Interior) at 0 0 0; by walk, over '
                 'the path grid' % SHOP_DOOR)
        late = ('interact: done: failed: nothing happened: door no window, other scene, item, mover or door changed in '
                '4 s after the use (the game\'s time: 2 frames, each at most 0.1 s of it; 4.4 s by the clock); at map '
                'vqi007, Interior, cell "Vivec, Foreign Quarter Lower Waistworks", local unknown, facing E; '
                'waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 side steps, 0 times round')
        key = ('dbg interact ref %d walk path' % SHOP_DOOR, 1)
        lines = self.run_huleeya(change={key: {
            'out': [start, late] + HuleeyaRun.journal(20, 'Huleeya has followed me to Jobasha\'s Rare Books.'),
            'game': {'map': 'vqi016', 'screen': 'dialogue', 'speaker': 'Huleeya'}}})
        v, line = judge(lines)
        self.assertEqual(line, HULEEYA_PASS, '\n'.join(v.lines()))
        door = [d for s, r, ok, d in v.report if (s, r) == ('arrival', 2) and ok][0]
        # her greeting is open as the shop loads, so no map step completes there (the engine's map and loaded need the
        # game in play): the index her script sets only in the shop, after the use, is the room seen
        self.assertTrue(door.startswith(late + '; the door used, seen by the scene after its use said nothing happened '
                                        '(waitfor journal A1_7HuleeyaInformant = 20 timeout 300')
                        and door.endswith('(journal A1_7HuleeyaInformant: stage 20), set by huleeya\'s script only in '
                                          'that room)'), door)
        # the door truly did nothing: the shop never came and her script never ran, rung 2 names the use
        lines = self.run_huleeya(change={key: {'out': [start, late], 'game': {'map': 'vqi007'}}})
        self.assertFails(lines, 2, 'arrival', 'nothing happened', 'Lower Waistworks')
        # the engine's order (seen in play 2026-12-17, fix5): her script sets 20 and opens her greeting while the use is
        # watched, so the journal lines come before the door's done line, which names the dialogue opened
        seen = ('interact: done: door used: in_velothismall_ndoor_01 (807 of 954) (reference %d); also dialogue opened, '
                'notice: Your journal has been updated.; at map vqi016, Interior, cell "Vivec, Jobasha\'s Rare Books", '
                'local 16 -8 -23, facing W 270 P:0; full gameplay; route straight (the target nearer than the path '
                'grid)' % SHOP_DOOR)
        lines = self.run_huleeya(change={key: {
            'out': [start] + HuleeyaRun.journal(20, 'Huleeya has followed me to Jobasha\'s Rare Books.') + [seen],
            'game': {'map': 'vqi016', 'screen': 'dialogue', 'speaker': 'Huleeya'}}})
        v, line = judge(lines)
        self.assertEqual(line, HULEEYA_PASS, '\n'.join(v.lines()))
        # the door used but she did not come through it: her script never ran in the shop, rung 6 says so
        used = ('interact: done: door used: door (reference %d); at map vqi016, Interior, cell "Vivec, Jobasha\'s Rare '
                'Books", local unknown, facing E; waypoint-assisted; route grid, 9 of 9 points walked, 0 seams, 0 side '
                'steps, 0 times round' % SHOP_DOOR)
        lines = self.run_huleeya(change={key: {'out': [start, used], 'game': {'map': 'vqi016'}}})
        self.assertFails(lines, 6, 'arrival', 'stage 18', 'did huleeya come through the door?')

    def test_the_thugs_fight_reads_the_players_place_after_each_fight(self):
        # the blow rule's first check on the next build: the place after each fight, the no-swing lines read
        steps = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_huleeya_thugs.awdbg')]
        fights = [i for i, t in enumerate(steps) if t == 'dbg fightallhostiles once']
        self.assertEqual(len(fights), 2)
        for i in fights:
            self.assertEqual(steps[i + 1:i + 3], ['waitfor line "killed, " timeout 600', 'dbg pos'])
        notes = (ROOT / 'tests/macros/quests/main/seg_huleeya_thugs.awdbg').read_text(encoding='utf-8')
        for words in ('THE FIRST CHECK ON THE NEXT BUILD', 'FIGHTALL-SWINGS-THROUGH-ALLY-74',
                      '"the blow\n# would find NAME (entity N) first"', 'a step aside'):
            self.assertIn(words, notes)

    def test_every_door_leg_of_the_quest_macros_ends_by_its_scene(self):
        # INTERACT-DOOR-WINDOW-LONG-FRAME-74: a door leg's until looks at the map, never at the use's done line alone;
        # each try waits a second of the game's clock and the load after the use's done line
        legs = 0
        for path in sorted((ROOT / 'tests' / 'macros' / 'quests').rglob('*.awdbg')):
            steps = [x for _, x in script_lines(path)]
            if path.name == 'seg_room_door_leg.awdbg':
                # INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75 (rung 47): a load door into its own room leaves the map as
                # it was, so no map can end its leg; its loop reads the use's own outcome, "door used" only where the
                # engine saw the load in the use's watch, then the load is waited for and the map asserted unchanged
                i = steps.index('until line "interact: done: door used" tries 4')
                self.assertEqual(steps[i + 5:i + 10], ['dbg interact ref $4 walk path',
                                                       'waitfor line "interact: done" timeout 600', 'end',
                                                       'waitfor loaded timeout 300', 'assert map $5'])
                self.assertEqual(steps[i - 1], 'assert map $5')
                continue
            self.assertNotIn('until line "interact: done: door used" tries 4', steps, path.name)
            self.assertNotIn('waitfor line "interact: done: door used" timeout 1', steps, path.name)
            for i, x in enumerate(steps):   # a single use of a load door: the same waits, then the room seen
                if x == 'dbg interact ref %d walk path' % SHOP_DOOR:
                    # FOLLOWER-ARRIVES-IN-PLAYER-WAY-74: Huleeya's ForceGreeting opens the window as the shop loads,
                    # so no loaded or map wait can hold there; the index her script sets only in the shop is the
                    # room seen (quest_ladder.arrived_by_script), the map waited for after the Goodbye
                    legs += 1
                    self.assertEqual(steps[i + 1:i + 5], ['waitfor line "interact: done" timeout 300', 'sleep 1',
                                                          'waitfor journal A1_7HuleeyaInformant = 20 timeout 300',
                                                          'waitfor screen dialogue timeout 30'])
                    self.assertIn('waitfor map vqi016 timeout 30', steps[i + 5:], path.name)
            for i, x in enumerate(steps):
                if not x.startswith('until map '):
                    continue
                depth, end = 0, i
                for end in range(i, len(steps)):     # the until's own end: an if inside it opens and ends its own
                    depth += steps[end].startswith(('if ', 'until ')) - (steps[end] == 'end')
                    if not depth:
                        break
                body = steps[i + 1:end]
                use = [k for k, y in enumerate(body) if y.startswith('dbg interact ref ')]
                if not use:
                    continue
                legs += 1
                # the Cavern of the Incarnate's door (rung 39) holds the player 5 seconds before it loads
                # (CavernIncarnateDoor: DisablePlayerControls, a timer over 5, then Activate), past the use's watch of
                # 4: three seconds there, so that no second use walks into its load
                held = 'dbg interact ref %d walk path' % CAVERN_DOOR in body
                # Arkngthand's gate (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.78): the door is used inside the
                # crank's checks only: the window's word, the gate at rest, the gate turning, its front reached
                gate = ['end'] * 3 + ['dbg autorest off', 'end'] if path.name == 'seg_ark_road.awdbg' else []
                # the Hall's door is used only after the rest window's word, inside its if (seg_health_ask)
                gate += ['dbg autorest off', 'end'] * (path.name == 'seg_ark_hall.awdbg')
                self.assertEqual(body[use[-1] + 1:], ['waitfor line "interact: done" timeout 600'] + gate + [
                                 'sleep 3' if held else 'sleep 1', 'waitfor loaded timeout 300'], path.name)
                self.assertEqual(steps[end + 1:end + 3], ['waitfor loaded timeout 300',
                                                          'waitfor map %s timeout 300' % x.split()[2]], path.name)
        # 54 since the Canon Offices' way round the Hall of Wisdom's held corridor (INTERACT-WALK-BLOCKED-BY-WANDERER-75):
        # the Canon Offices' door beside Mehra Milo's quarters in seg_wisdom_milo_door and seg_wisdom_out_south, and
        # seg_wisdom_out_south's south door from a side gallery; 51 since the whole main quest's bridge
        # (from_caius_orders_to_puzzle_box, DBG-SCRIPT-MENU-PLAYTHROUGH-76) plays chain_to_puzzle_box's ark road from
        # Caius's orders: its guild door out, written out once more
        # 56 since rung 1's resumes (WALK-WEDGED-BALMORA-CAIUS-77, from_road_pelagiad_to_caius and
        # from_road_moonmoth_to_caius) repeat its leg 9 to Caius's door
        # 57 since the Hall of Centrifuge's door is a segment of its own (seg_ark_hall, v0.0.78)
        # 54 since the first door legs of seg_caius_notes, seg_caius_promotion and seg_hasphat_favor are their callers'
        # calls of seg_door_leg (ROUTE-PIECES-NETWORK-77, v0.0.79)
        # 56 since the tomb trial's way out to rest and in again between two foes (seg_tomb_trial_regroup,
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, v0.0.79)
        # 57 since the trial's way out is a part of its own, which no foe out of his reach holds up (seg_tomb_trial_out)
        self.assertEqual(legs, 57)  # forty-nine until legs (seg_door_leg's, Ilunibi's door, seg_walked_door_leg,
        #                             seg_run_door_leg (rung 51: the same leg with the run key),
        #                             seg_escort_door_leg and seg_escort_door_in (rung 52: the same leg with
        #                             Sinnammu Mirpal following, her reads before or after the use),
        #                             seg_falura_door_leg (rung 56: the same leg with Falura Llervu following),
        #                             seg_spared_door_leg, seg_unseen_door_leg, seg_fought_door_leg, seg_door_out,
        #                             seg_urshilaku_door_out, seg_assisted_door_leg, rung 25's first tower leg,
        #                             seg_hasphat_favor's two guild doors, the ark road's two (chain_to_puzzle_box's
        #                             guild door out, seg_ark_road's door behind the crank's gate), seg_hasphat_notes's
        #                             guild door, seg_caius_notes's two, seg_sharn_errand's two,
        #                             seg_caius_promotion's two, and the opening's four by reference,
        #                             OPENING-PLAYED-FROM-RESTART-75: seg_restart_pier's office door,
        #                             seg_restart_release's yard, captain's and release doors, written out, among
        #                             them; the Hall of Wisdom's other way round its held corridor,
        #                             LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: seg_wisdom_milo_door's south and north
        #                             canton doors, seg_wisdom_out_south's north door, rung 39's Cavern of the
        #                             Incarnate's door, rung 61's two doors after a flight: Aryon's pod's and the
        #                             Southern Tower's upper door, rung 63's one: Tel Aruhn's Living Quarters'
        #                             balcony door, rung 64's two: Tel Naga's Upper Tower door in and out, rung 65's
        #                             four: Tel Branora's Upper Tower door in, its door down to Therana's Chamber,
        #                             the chamber's door up and the tower's door out, rung 66's two: rung 61's
        #                             doors after the flights again, on the Standard potions, rung 72's
        #                             seg_trapped_key_door_leg: the Palace of Vivec's door) and the shop door; the
        #                             opening's hatch (by its id) is the fifth

    def test_the_travel_answer_without_its_journal_fails_rung_7(self):
        # the answer picked, but not the one that sets 18 (the thugs talked round would give INFO 11390266152058014181)
        lines = self.run_huleeya(change={('dbg autodialogue guided choice:1', 1): {'out': [
            'Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Huleeya), generation 1',
            'Autodialogue step 1/1 choice:1: OK: topic "travel together", INFO entry 7106, generation 2',
            'Autodialogue: done: OK (1 step, Huleeya)']}})
        self.assertFails(lines, 7, 'travel', 'waitfor journal A1_7HuleeyaInformant = 18')


class DreamTests(unittest.TestCase):
    """The dream rung as a waypoint entry (quests/main/dream_three_from_mehra_milo): from the save mehra_milo, one leg
    to the St. Olms Underworks, a rest there that the main quest's Sleepers script wakes with the third dream
    (A1_Dreams 1 to 10, its box answered by seg_box_ok), then a second rest there with no dream; the chart's dream3 and
    vivecin checks counted by it."""

    SAVED = {'map': 'vpi011', 'journal': dict(HuleeyaTests.SAVED['journal'], A1_Dreams=1),
             'items': dict(HuleeyaTests.SAVED['items'], gold_001=saved_gold(DREAM))}

    def run_dream(self, **kw):
        return DreamRun(quest=DREAM, total=DREAM_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    @staticmethod
    def evidence(v, stage, rung):
        return [d for s, r, ok, d in v.report if (s, r) == (stage, rung) and ok][0]

    def test_the_entry_starts_from_mehra_milo_and_rests_in_a_room_of_vivec(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(DREAM)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'mehra_milo', 'from': MILO})
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DREAM + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', x).group(1) for _, x in steps if x.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[DREAM]['stages']])
        self.assertEqual(sum(1 for _, x in steps if not x.startswith('on ')), DREAM_STEPS)
        self.assertEqual([' '.join(x.split()[1:4]) for _, x in steps if x.startswith('on ')], [
            'death call quests/main/stop_on_event', 'arrest call quests/main/stop_on_event',
            'messagebox call quests/main/seg_box_ok', 'levelup call quests/main/stop_on_event'])
        # the rests where the window offers Rest, never in the Library of Vivec (no sleep there), the journal read
        # before and after each
        self.assertEqual(ql.MAPS['underworks'], 'voi016')
        self.assertEqual([x for _, x in steps if x.startswith(('dbg rest', 'assert map', 'assert journal A1_Dreams'))], [
            'assert map vpi011', 'assert journal A1_Dreams = 1', 'assert map voi016', 'dbg rest 8',
            'assert journal A1_Dreams = 10', 'assert journal A1_Dreams = 10', 'assert map voi016', 'dbg rest 8',
            'assert journal A1_Dreams = 10'])

    def test_the_third_dream_then_a_rest_without_one_pass(self):
        v, line = judge(self.run_dream())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 6 legs, 6 without a teleport',
                         '\n'.join(v.lines()))
        self.assertIn('6 legs: 6 waypoint-assisted', self.evidence(v, 'underworks', 2))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertLessEqual({('dream', r) for r in (0, 1, 2, 6, 7, 8)} | {('nodream', r) for r in (0, 1, 2, 6, 7)},
                             rungs)
        woke = self.evidence(v, 'dream', 6)
        for words in ("woken after 1 of 8 hours (a script's WakeUpPC, or the window closed); sleep scripts: WakeUpPC 1, "
                      'placements 0 during the hours', 'the message box answered by quests/main/seg_box_ok'):
            self.assertIn(words, woke)
        self.assertNotIn('assassin', woke)
        self.assertIn('Event: Journal updated (id: A1_Dreams, index 10)', self.evidence(v, 'dream', 7))
        quiet = self.evidence(v, 'nodream', 6)
        self.assertIn('8 of 8 hours passed; sleep scripts: WakeUpPC 0, placements 0 during the hours; 240 frames '
                      'asleep, no message box', quiet)
        self.assertIn('no journal line for A1_Dreams during the rest', self.evidence(v, 'nodream', 7))

    def test_the_road_is_walked_door_by_door(self):
        # the macro's legs: each door used from the map before it, the map behind it waited for, Addhiranirr last
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DREAM + '.awdbg'))
        uses = [x for _, x in steps if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        self.assertEqual(uses, [
            'dbg interact ref 216689 walk path', 'waitfor map vpi008 timeout 300',
            'dbg interact ref 482647 walk path', 'waitfor map vivec_city timeout 300',
            'dbg interact ref 137082 walk path', 'waitfor map voi024 timeout 300',
            'dbg interact ref 216482 walk path', 'waitfor map voi008 timeout 300',
            'dbg interact ref 424452 walk path', 'waitfor map voi016 timeout 300',
            'dbg goto ref %d walk path' % UNDERWORKS_REF])
        self.assertEqual([ql.room_map(c) for c in ('Vivec, Hall of Wisdom', 'Vivec, St. Olms Waistworks',
                                                   'Vivec, St. Olms Canalworks')], ['vpi008', 'voi024', 'voi008'])

    def test_a_leg_the_walk_cannot_finish_fails_the_road(self):
        # the walk could not go on at the Waistworks' door: since v0.0.75 no teleport takes over (walk path,
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75); four tries, then the run stops there, before the rests, and the road
        # fails by the leg (up to v0.0.74 auto took the teleport and the run went on to both rests)
        lines = self.run_dream(flown=(137082,))
        self.assertFails(lines, 2, 'underworks', 'leg 3 of 6: step failed: end (until map voi024 tries 4: not true '
                         'after 4 tries', 'not reached: reference 137082')
        self.assertEqual(sum(1 for x in lines if x.startswith('dbg rest: OK')), 0)
        self.assertTrue(lines[-1].startswith('dbgscript ') and ' done: failed ' in lines[-1], lines[-1])

    def test_a_rest_the_window_refuses_fails_rung_2(self):
        lines = self.run_dream(change={('dbg rest 8', 1): {'out': [
            'dbg rest: REFUSED: you may not rest here (the window offers only Wait here: dbg wait waits)']}})
        self.assertFails(lines, 2, 'dream', 'dbg rest: REFUSED: you may not rest here')

    def test_a_rest_the_script_did_not_wake_fails_rung_6(self):
        # every hour passed asleep, no box, A1_Dreams still 1
        self.assertFails(self.run_dream(sleepers=False), 6, 'dream',
                         'the rest was not woken by a script: 8 of 8 hours passed')

    def test_a_box_on_the_second_rest_fails_it(self):
        self.assertFails(self.run_dream(again=True), 6, 'nodream', 'a message box over the game during the rest')

    def test_tribunals_assassin_is_no_dream(self):
        # the second rest woken by the assassin alone, placed and fought: still no dream
        v, line = judge(self.run_dream(assassin=(2,)))
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertIn("woken by Tribunal's assassin only: sleep scripts: dbAttackScript rolled 10 of 0..99",
                      self.evidence(v, 'nodream', 6))
        # the dream's rest with an assassin as well
        v, line = judge(self.run_dream(assassin=(1,)))
        self.assertTrue(line.startswith('QUEST RESULT PASS'), '\n'.join(v.lines()))
        self.assertIn("Tribunal's assassin as well: sleep scripts: dbAttackScript rolled 10 of 0..99",
                      self.evidence(v, 'dream', 6))
        # the assassin's WakeUpPC and another script's in the second rest: that one is no rest without a dream
        self.assertFails(self.run_dream(assassin=(2,), extra=1), 6, 'nodream',
                         "a script woke the rest, besides Tribunal's assassin: woken after 1 of 8 hours",
                         'WakeUpPC 2, placements 1')
        # a script's WakeUpPC with no assassin and no box
        self.assertFails(self.run_dream(extra=1), 6, 'nodream',
                         "a script woke the rest, not Tribunal's assassin")

    def test_the_charts_dream3_and_vivecin_checks_are_counted_by_it(self):
        row = [r for r in ql.CHART if r['id'] == 'sleepers'][0]
        checks = {c['id']: c for c in row['checks']}
        for cid in ('dream3', 'vivecin'):
            self.assertEqual(checks[cid]['rungs'], (DREAM,))
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        item = [it for it in ml.chart_rows(ml.Library(ROOT)) if it['row']['id'] == 'sleepers'][0]
        self.assertIn(DREAM, item['rungs'])     # its rest sets A1_Dreams 10, one of the row's journals
        self.assertIn(10, item['reached']['A1_Dreams'])
        # no longer MISSING: WRITTEN until a try passes it in play, then PASSED
        states = {c['check']['id']: c['state'] for c in item['checks']}
        for cid in ('dream3', 'vivecin'):
            self.assertIn(states[cid], ('WRITTEN', 'PASSED'), cid)


class AddhiranirrTests(unittest.TestCase):
    """Rung 11 as a waypoint entry (quests/main/from_huleeya_to_addhiranirr): from the save huleeya, Addhiranirr and
    her topic on Duvianus (12), the lie to Duvianus (15), her greeting's thanks (a greeting stage, 30), the Sixth House
    cult (45), kept over addhiranirr."""

    SAVED = {'map': 'vqi016', 'journal': dict(HuleeyaTests.SAVED['journal'], A1_7HuleeyaInformant=50),
             'items': dict(HuleeyaTests.SAVED['items'], gold_001=saved_gold(ADDHIRANIRR), bk_a1_7_huleeyainformant=1)}

    def run_cat(self, **kw):
        return AddhiranirrRun(quest=ADDHIRANIRR, total=ADDHIRANIRR_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_huleeya_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(ADDHIRANIRR)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'huleeya', 'from': HULEEYA})
        self.assertEqual(e['header']['saves'], ['addhiranirr'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ADDHIRANIRR + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ADDHIRANIRR]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ADDHIRANIRR_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_huleeya.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_huleeya.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the lie is the first answer of his Choice: the third sends him to her (index 53, the bad path)
        self.assertIn('dbg autodialogue guided choice:1', [t for _, t in steps])
        self.assertNotIn('dbg autodialogue guided choice:3', [t for _, t in steps])

    def test_the_book_is_bought_on_jobashas_page(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): the copy of Progress of Truth that Caius asks for in rung 12
        # is bought where this rung starts, on Jobasha's own Barter page (a buy stage, played), never given
        steps = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (ADDHIRANIRR + '.awdbg'))]
        self.assertFalse([x for x in steps if '->additem' in x or x.startswith(('dbg give', 'aw_inventory give'))])
        buy = steps.index('dbg barter buy bk_progressoftruth 1')
        self.assertLess(steps.index('dbg interact ref 218138 walk path'), buy)
        self.assertLess(buy, steps.index('dbg interact ref 218155 walk path'))
        self.assertEqual(steps[buy + 1:buy + 3], ['waitfor line "barter: buy: done: 1 bk_progressoftruth " timeout 30',
                                                  'waitfor item bk_progressoftruth >= 1 timeout 10'])
        stage = [s for s in ql.QUESTS[ADDHIRANIRR]['stages'] if s['id'] == 'truthbook'][0]
        self.assertEqual((stage['kind'], stage['speaker'], stage['item'], stage['from_map']),
                         ('buy', 'jobasha', 'bk_progressoftruth', 'vqi016'))
        v, line = judge(self.run_cat())
        row = [d for s, r, ok, d in v.report if s == 'truthbook' and ok]
        price, gold = paid('jobasha', 'bk_progressoftruth'), self.SAVED['items']['gold_001']
        self.assertTrue(row and 'gold %d -> %d, carried 0 -> 1' % (gold, gold - price) in row[0], row)

    def test_too_little_gold_fails_the_purchase(self):
        poor = dict(self.SAVED, items=dict(self.SAVED['items'], gold_001=100))
        lines = AddhiranirrRun(quest=ADDHIRANIRR, total=ADDHIRANIRR_STEPS, saved=poor).log()
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage truthbook, outside the ladder): step failed: waitfor '
                                        'line "barter: buy: done: 1 bk_progressoftruth "'), line)
        self.assertIn('barter: buy: REFUSED: not enough gold', line)

    def test_the_rung_passes_with_the_lie_and_her_thanks(self):
        v, line = judge(self.run_cat())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 12 legs, 12 without a teleport; '
                               'purchases played: truthbook (1 bk_progressoftruth from Jobasha for %d gold)'
                               % paid('jobasha', 'bk_progressoftruth'), '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('addhiranirr', 'lie', 'thanks'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        greet = [d for s, r, ok, d in v.report if (s, r) == ('thanks', 5)]
        self.assertTrue(greet[0].startswith('Event: Journal updated (id: A1_6_AddhiranirrInformant, index 30), set as '
                                            'the window opened'), greet)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:census and excise agent: topic "Census and Excise agent", INFO entry 6101',
            'topic:addhiranirr: topic "Addhiranirr", INFO entry 6102',
            'choice:1: topic "Addhiranirr", INFO entry 6103',
            'link:sixth house cult: topic "Sixth House cult", INFO entry 6104'])

    def test_the_roads_are_walked_door_by_door(self):
        # to her from Jobasha's, up to him, back down to her: each door used from the map before it
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ADDHIRANIRR + '.awdbg'))
        texts = [x for _, x in steps]
        texts = texts[:[i for i, x in enumerate(texts) if x.startswith('echo ladder addhiranirrkept:')][0]]
        uses = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]

        def doors(*legs):
            return [x for ref, m in legs
                    for x in ('dbg interact ref %d walk path' % ref, 'waitfor map %s timeout 300' % m)]

        # first, in the shop, the walk up to Jobasha for the book (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75, since v0.0.75)
        self.assertEqual(uses, ['dbg interact ref 218138 walk path'] + doors((218155, 'vqi007'), (216218, 'vivec_city'), (137082, 'voi024'),
                                     (216482, 'voi008'), (424452, 'voi016')) +
                         ['dbg goto ref %d walk path' % CAT_REF, 'dbg interact ref %d walk path' % CAT_REF] +
                         doors((424780, 'voi008'), (203509, 'voi024')) +
                         ['dbg goto ref %d walk path' % DUVIANUS_REF, 'dbg interact ref %d walk path' % DUVIANUS_REF] +
                         doors((216482, 'voi008'), (424452, 'voi016')) +
                         ['dbg goto ref %d walk path' % CAT_REF, 'dbg interact ref %d walk path' % CAT_REF])

    def test_a_leg_up_the_walk_cannot_finish_fails_the_duvianus_road(self):
        # the walk could not reach the door overhead: since v0.0.75 no teleport takes over (walk path,
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75); four tries, then the run stops there and the road to him fails by the leg
        v = self.assertFails(self.run_cat(flown=(424780,)), 2, 'duvianus',
                             'leg 1 of 3: step failed: end (until map voi008 tries 4: not true after 4 tries',
                             'not reached: reference 424780')
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('underworks', 2), rungs)

    def test_a_greeting_without_her_thanks_fails_rung_5(self):
        self.assertFails(self.run_cat(thanks=False), 5, 'thanks',
                         'no A1_6_AddhiranirrInformant index 30 set by the greeting')

    def test_the_wrong_answer_to_duvianus_fails_rung_7(self):
        # the third answer (the underworks) sets 53: no 15
        lines = self.run_cat(change={('dbg autodialogue guided choice:1', 1): {'out': [
            'Autodialogue: guided, 1 step: choice:1', 'Autodialogue: conversation open (Duvianus Platorius), '
            'generation 1', 'Autodialogue step 1/1 choice:1: OK: topic "Addhiranirr", INFO entry 6105, generation 2',
            'Autodialogue: done: OK (1 step, Duvianus Platorius)'] + AddhiranirrRun.journal(53, 'I told him.')}})
        self.assertFails(lines, 7, 'lie', 'waitfor journal A1_6_AddhiranirrInformant = 15')


class ReportTests(unittest.TestCase):
    """Rung 12 as a waypoint entry (quests/main/from_addhiranirr_to_caius_report): from the save addhiranirr, a copy
    of Progress of Truth given (a declared prep), the road to Caius, the report under orders (50, Blades Journeyman),
    kept over caius_report."""

    SAVED = {'map': 'voi016',
             'journal': dict(AddhiranirrTests.SAVED['journal'], A1_6_AddhiranirrInformant=45),
             'items': dict(AddhiranirrTests.SAVED['items'], gold_001=saved_gold(REPORT), bk_progressoftruth=1)}

    def run_report(self, **kw):
        kw.setdefault('talks', REPORT_TALKS)
        return ReportRun(quest=REPORT, total=REPORT_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_addhiranirr_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(REPORT)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'addhiranirr', 'from': ADDHIRANIRR})
        self.assertEqual(e['header']['saves'], ['caius_report'])
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (REPORT + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[REPORT]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), REPORT_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_addhiranirr.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_addhiranirr.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the book is carried from the start (bought in rung 11, never given since v0.0.75), and the report checks it
        # is carried before orders is asked
        texts = [t for _, t in steps]
        self.assertFalse([x for x in texts if '->additem' in x])
        self.assertIn('assert item bk_progressoftruth = 1', start)
        ask = texts.index('dbg autodialogue guided link:orders')
        self.assertLess(texts.index('assert item bk_progressoftruth = 1'), ask)
        self.assertLess(texts.index('assert item bk_progressoftruth >= 1'), ask)

    def test_the_way_back_to_caius_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: up out of the Underworks and to the caravaner walked, his Travel row, the
        # ride to Balmora by the menu with the gold read before and after, then Caius's door and Caius walked to
        steps = chain_lines(ROOT / 'tests' / 'macros' / (REPORT + '.awdbg'))
        texts = [x for _, x in steps]
        self.assertEqual([t for t in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', t) or
                          t.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount', 'dbg autodialogue guided service:'))]
        self.assertEqual(way, [
            'dbg interact ref 424780 walk path', 'waitfor map voi008 timeout 300',
            'dbg interact ref 203509 walk path', 'waitfor map voi024 timeout 300',
            'dbg interact ref 216486 walk path', 'waitfor map vivec_city timeout 300',
            'dbg goto ref 363340 walk path', 'player->getitemcount gold_001', 'dbg interact ref 363340 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride balmora', 'waitfor map balmora timeout 300',
            'player->getitemcount gold_001',
            'dbg interact ref 32637 walk path', 'waitfor map bmcaius timeout 300',
            'dbg goto ref 67647 walk path', 'dbg interact ref 67647 walk path'])

    def test_the_walk_to_the_caravaner_climbs_the_ramp_by_its_points_first(self):
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 (since v0.0.75-dev12): by the engine's own route rules (tools/walk_route.py
        # engine_route) the walk from the St. Olms waist walkway to Vivec's silt strider caravaner went over Vivec's
        # path grid and from its last point (master 30414 -73728, 452 up) 2532 units straight over the port's cells,
        # which have no grid, at the platform 475 units higher; it walks the points tools/walk_route.py planned on the
        # v0.0.75-dev11 hull up the port's ramp first. Leg 4 stands in the rung's macro after
        # quests/main/seg_vivec_portway (legs 1 to 3): a call's steps, its nested calls included, fit one part of 64
        points = leg_points(REPORT, 'portway', 4)
        self.assertGreaterEqual(len(points), 2)
        heads = (ROOT / 'tests/macros' / (REPORT + '.awdbg')).read_text(encoding='utf-8')
        for x in points:
            self.assertTrue(POINT.match(x) and x.endswith(' run path'), x)
            self.assertIn(' global %s %s %s\n' % tuple(x.split()[3:6]), heads, x)
            self.assertEqual(tuple(int(v) // 8192 for v in x.split()[3:5]), (3, -9), x)
        z = [int(x.split()[5]) for x in points]
        self.assertGreater(z[0], 452 + 300)                        # the first point already up the ramp
        # MACRO-ROAD-POINTS-STEEP-GROUND-79: one stretch of 864 units over the platform to a point by its edge was
        # walked off the platform; its points keep to the platform's middle, at most 240 apart, and the caravaner
        # stands within one such stretch of the last
        deck = [[float(v) for v in x.split()[3:5]] for x in points if x.split()[5] == '912']
        self.assertGreaterEqual(len(deck), 4)
        for a, b in zip(deck, deck[1:] + [[32319.0, -72129.9]]):
            self.assertLessEqual(math.dist(a, b), 240, (a, b))
        self.assertEqual({y for _, y in deck}, {-72208.0})
        texts = [x for _, x in script_lines(ROOT / 'tests/macros' / (REPORT + '.awdbg'))]
        at = texts.index('call quests/main/seg_vivec_portway')
        self.assertTrue(texts[at + 1].startswith('echo ladder portway: leg 4 of 4, '))
        self.assertEqual(texts[at + 2:at + 2 + len(points)],
                         ['call quests/main/seg_road_point %s %s %s' % tuple(x.split()[3:6]) for x in points])
        self.assertEqual(texts[at + 2 + len(points):at + 10 + len(points)], [
            'until line "goto: done: reached" tries 4', 'if hostile', 'dbg fightallhostiles once',
            'waitfor line "killed, " timeout 300', 'end', 'dbg goto ref 363340 walk path',
            'waitfor line "goto: done" timeout 900', 'end'])
        segment = [x for _, x in script_lines(ROOT / 'tests/macros/quests/main/seg_vivec_portway.awdbg')]
        self.assertTrue(segment[-1].startswith('call quests/main/seg_door_leg portway 3 4 216486 vivec_city '),
                        segment[-1])

    def test_the_rung_passes_with_the_book_carried(self):
        v, line = judge(self.run_report())
        self.assertEqual(line, REPORT_PASS, '\n'.join(v.lines()))
        rows = [d for s, r, ok, d in v.report if s == 'striderback']
        gold = ledger_points(REPORT)[(REPORT, 'striderback')]
        self.assertTrue(rows and 'the gold %d before the ride, %d after the arrival' % (
            gold, gold - ride('adondasi sadalvel', 19)) in rows[0], rows)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('report', rung), rungs)
        self.assertIn(('reportkept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], ['link:orders: topic "orders", INFO entry 4310'])

    def test_the_book_not_carried_fails_the_start(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], bk_progressoftruth=0))
        v, line = judge(ReportRun(quest=REPORT, total=REPORT_STEPS, saved=bare).log())
        self.assertTrue(line.startswith('QUEST RESULT FAIL evidence step 0 the start state (stage start): step failed: assert '
                                        'item bk_progressoftruth = 1'), line)

    def test_caius_sending_the_player_for_the_book_fails_rung_7(self):
        # INFO 1629619842882527404's answer: no journal change, no rank, no gold
        lines = self.run_report(talks=(('orders', 4309, []), (None, -1, [])))
        self.assertFails(lines, 6, 'report', 'no Event line for 200 gold')

    def test_no_promotion_fails_rung_6(self):
        talks = ((REPORT_TALKS[0][0], REPORT_TALKS[0][1], REPORT_TALKS[0][2][:-1]),) + REPORT_TALKS[1:]
        self.assertFails(self.run_report(talks=talks), 6, 'report', 'no Event line for the rank of Blades Journeyman')

    def test_the_report_not_read_finished_after_the_load_fails_rung_9(self):
        lines = self.run_report(change={('dbg quest A1_V_VivecInformants', 1): {'out': [
            'Vivec Informants (A1_V_VivecInformants): stage 50 now, active; 3 stages']}})
        self.assertFails(lines, 9, 'reportkept', 'waitfor line "stage 50 now, finished"')


class ZainsubaniTests(unittest.TestCase):
    """Rung 13 as a waypoint entry (quests/main/from_caius_report_to_zainsubani)."""

    SAVED = {'map': 'bmcaius', 'journal': dict(ReportTests.SAVED['journal'], A1_V_VivecInformants=50),
             'items': dict(ReportTests.SAVED['items'], gold_001=saved_gold(ZAINSUBANI), bk_progressoftruth=1)}

    def run_zain(self, **kw):
        kw.setdefault('talks', ZAINSUBANI_TALKS)
        return ZainsubaniRun(quest=ZAINSUBANI, total=ZAINSUBANI_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_report_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(ZAINSUBANI)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'caius_report', 'from': REPORT})
        self.assertEqual(e['header']['saves'], ['zainsubani'])
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ZAINSUBANI + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[ZAINSUBANI]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), ZAINSUBANI_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_report.awdbg')
                if t.startswith(('assert map', 'assert journal'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_caius_report.awdbg')
                 if t.startswith(('assert map', 'assert journal')) and 'A1_11' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the gift is the one book of the three he does not own (the master places the other two in his room), bought
        # on Codus Callonus's page on the way to the inn since v0.0.75, never given
        texts = [t for _, t in steps]
        self.assertFalse([x for x in texts if '->additem' in x])
        buy = texts.index('dbg barter buy bk_words_of_the_wind 1')
        self.assertLess(texts.index('dbg interact ref 13965 walk path'), buy)
        self.assertLess(buy, texts.index('dbg interact ref 8155 walk path'))
        self.assertLess(buy, texts.index('assert item bk_words_of_the_wind >= 1'))

    def test_the_way_to_aldruhn_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of Caius's house and to the caravaner walked, his Travel row, the ride
        # to Ald-ruhn by the menu with the gold read before and after, then over the map border into the town, the
        # inn's door and Hassour, walked; up to v0.0.74 one teleported leg
        steps = chain_lines(ROOT / 'tests' / 'macros' / (ZAINSUBANI + '.awdbg'))
        texts = [x for _, x in steps]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount', 'dbg autodialogue guided service:'))]
        self.assertEqual(way[:21], [
            'dbg interact ref 67647 walk path',
            'dbg interact ref 57327 walk path', 'waitfor map balmora timeout 300',
            'dbg goto ref 270749 walk path', 'player->getitemcount gold_001', 'dbg interact ref 270749 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300',
            'player->getitemcount gold_001',
            'dbg goto ref 10072 run path', 'dbg interact ref 10072 walk path', 'waitfor map rie9133221ca timeout 300',
            'dbg interact ref 13965 walk path',
            'dbg interact ref 13964 walk path', 'waitfor map vf0877 timeout 300',
            'dbg goto ref 8155 run path', 'dbg interact ref 8155 walk path', 'waitfor map ri62eedf6bdd timeout 300',
            'dbg goto ref %d walk path' % HASSOUR_REF, 'dbg interact ref %d walk path' % HASSOUR_REF])

    def test_the_border_into_aldruhn_is_walked_over(self):
        # since v0.0.75 the border is walked over on the way to Codus Callonus's bookshop (stage bookshop)
        v, line = judge(self.run_zain())
        road = [d for s, r, ok, d in v.report if s == 'bookshop']
        lines = self.run_zain()
        self.assertTrue(any('map border: vf0801 to vf0877 by the engine\'s handoff' in x for x in lines), road)
        rows = [d for s, r, ok, d in v.report if s == 'strider']
        gold = ledger_points(ZAINSUBANI)[(ZAINSUBANI, 'strider')]
        self.assertTrue(rows and 'the gold %d before the ride, %d after the arrival' % (
            gold, gold - ride('selvil sareloth', 18)) in rows[0], rows)

    def test_the_rung_passes_with_the_gift_bought(self):
        v, line = judge(self.run_zain())
        fare, price = ride('selvil sareloth', 18), paid('codus callonus', 'bk_words_of_the_wind')
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 8 legs, 8 without a teleport; services '
                               'used: strider (Travel to Ald-ruhn, %d gold); purchases played: giftbook (1 '
                               'bk_words_of_the_wind from Codus Callonus for %d gold)' % (fare, price),
                         '\n'.join(v.lines()))
        row = [d for s, r, ok, d in v.report if s == 'giftbook' and ok]
        gold = ledger_points(ZAINSUBANI)[(ZAINSUBANI, 'giftbook')]
        self.assertTrue(row and 'gold %d -> %d, carried 0 -> 1' % (gold, gold - price) in row[0], row)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('zainsubani', 'customs', 'gift'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'link:orders: topic "orders", INFO entry 4501',
            'topic:business: topic "business", INFO entry 4510',
            'choice:1: topic "business", INFO entry 4511',
            'link:thoughtful gift: topic "thoughtful gift", INFO entry 4512',
            'topic:business: topic "business", INFO entry 4520',
            'link:thoughtful gift: topic "thoughtful gift", INFO entry 4513',
            'topic:ashlanders: topic "Ashlanders", INFO entry 4514'])

    def test_caius_not_ready_yet_fails_rung_7(self):
        # INFO 2919124893811226563: localDaysPassed still 0, no journal change, no gold
        talks = (('orders', 4500, []),) + ZAINSUBANI_TALKS[1:]
        self.assertFails(self.run_zain(talks=talks), 6, 'zainsubani', 'no Event line for 100 gold')

    def test_a_gift_not_taken_fails_rung_6(self):
        talks = ZAINSUBANI_TALKS[:7] + (('thoughtful gift', 4515, []),) + ZAINSUBANI_TALKS[8:]
        self.assertFails(self.run_zain(talks=talks), 6, 'gift', 'no Event line for the gift taken')

    def test_the_excused_gift_fails_rung_7_of_customs(self):
        # INFO 2507732579268392392 (disposition 80 or more): Journal 34 instead of 20
        talks = ZAINSUBANI_TALKS[:4] + (('thoughtful gift', 4516, a1_11(34, 'He excused the gift.')),) + \
            ZAINSUBANI_TALKS[5:]
        self.assertFails(self.run_zain(talks=talks), 7, 'customs', 'waitfor journal A1_11_ZainsubaniInformant = 20')


class LinkStepTests(unittest.TestCase):
    """AUTODIAL-TOPIC-BELOW-LIST-NOT-FOUND-74: the topic list draws only its first rows, so a topic that sorts late is
    asked by its link in the text drawn just before it. Each pair: the segment and the link step it must use."""

    LINKS = (('seg_caius_informants', 'link:orders'), ('seg_caius_vivec_report', 'link:orders'),
             ('seg_caius_zainsubani', 'link:orders'), ('seg_caius_urshilaku', 'link:orders'),
             ('seg_huleeya_cornerclub', "link:friend's_bookstore"), ('seg_huleeya_cornerclub', 'link:troublesome_fools'),
             ('seg_huleeya_cornerclub', 'link:travel_together'), ('seg_huleeya_jobasha', 'link:nerevarine_cult'),
             ('seg_addhiranirr_duvianus', 'link:census_and_excise_agent'),
             ('seg_addhiranirr_thanks', 'link:sixth_house_cult'), ('seg_zainsubani_customs', 'link:thoughtful_gift'),
             ('seg_zainsubani_notes', 'link:thoughtful_gift'), ('seg_caius_cautious', 'link:orders'),
             ('seg_caius_sixth_house', 'link:orders'), ('seg_caius_sixth_house', 'link:sixth_house_base'))

    def test_late_topics_are_asked_by_their_links(self):
        for seg, step in self.LINKS:
            texts = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main' / (seg + '.awdbg'))]
            self.assertIn('dbg autodialogue guided ' + step, texts, seg)
            self.assertNotIn('dbg autodialogue guided topic:' + step[5:], texts, seg)
            # the ladder's stage asks the same step
            self.assertTrue(any(sid == step for spec in ql.QUESTS.values() for st in spec['stages']
                                for sid, _ in st.get('steps', ())), step)


class UrshilakuTests(unittest.TestCase):
    """Rung 14 as a waypoint entry (quests/main/from_zainsubani_to_urshilaku_orders)."""

    SAVED = {'map': 'ri62eedf6bdd', 'journal': dict(ZainsubaniTests.SAVED['journal'], A1_11_ZainsubaniInformant=50),
             'items': dict(ZainsubaniTests.SAVED['items'], gold_001=saved_gold(URSHILAKU), bk_a1_11_zainsubaninotes=1)}

    def run_ursh(self, **kw):
        kw.setdefault('talks', URSHILAKU_TALKS)
        return ZainsubaniRun(quest=URSHILAKU, total=URSHILAKU_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_zainsubani_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(URSHILAKU)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'zainsubani', 'from': ZAINSUBANI})
        self.assertEqual(e['header']['saves'], ['urshilaku_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (URSHILAKU + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[URSHILAKU]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), URSHILAKU_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_zainsubani.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_zainsubani.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'A2_1' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_way_back_to_caius_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of the inn, over the map border to Navam Veran, his Travel row and the
        # ride to Balmora with the gold read before and after, then Caius's door and Caius, walked
        steps = chain_lines(ROOT / 'tests' / 'macros' / (URSHILAKU + '.awdbg'))
        texts = [x for _, x in steps]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount', 'dbg autodialogue guided service:'))]
        self.assertEqual(way, [
            'dbg interact ref 40383 walk path', 'waitfor map vf0877 timeout 300',
            'dbg goto ref 8161 run path', 'player->getitemcount gold_001', 'dbg interact ref 8161 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride balmora', 'waitfor map balmora timeout 300',
            'player->getitemcount gold_001',
            'dbg interact ref 32637 walk path', 'waitfor map bmcaius timeout 300',
            'dbg goto ref 67647 walk path', 'dbg interact ref 67647 walk path'])

    def test_the_rung_passes(self):
        v, line = judge(self.run_ursh())
        fare = stage_fare(URSHILAKU, 'striderback')
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 4 legs, 4 without a teleport; services '
                               'used: striderback (Travel to Balmora, %d gold)' % fare, '\n'.join(v.lines()))
        rows = [d for s, r, ok, d in v.report if s == 'striderback']
        gold = ledger_points(URSHILAKU)[(URSHILAKU, 'striderback')]
        self.assertTrue(rows and 'the gold %d before the ride, %d after the arrival' % (gold, gold - fare) in rows[0],
                        rows)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('urshilaku', rung), rungs)
        self.assertIn(('urshilakukept', 9), rungs)

    def test_a_choice_left_unanswered_fails_rung_7(self):
        # the third Continue not taken: no promotion, no journal
        talks = URSHILAKU_TALKS[:3] + (('orders', 4603, []),) + URSHILAKU_TALKS[4:]
        self.assertFails(self.run_ursh(talks=talks), 6, 'urshilaku', 'no Event line for 200 gold')


class RiteTests(unittest.TestCase):
    """Rung 15 as a waypoint entry (quests/main/from_urshilaku_orders_to_bonebiter_orders): from the save
    urshilaku_orders, Zabamund's tribute (35), Sul-Matuul's initiation rite (40) and the burial caverns (42), kept over
    bonebiter_orders."""

    SAVED = {'map': 'bmcaius', 'journal': dict(UrshilakuTests.SAVED['journal'], A2_1_MeetSulMatuul=1),
             'items': dict(UrshilakuTests.SAVED['items'], bk_a1_1_packagedecoded=1, gold_001=saved_gold(RITE))}

    def run_rite(self, **kw):
        kw.setdefault('talks', RITE_TALKS)
        return CampRun(quest=RITE, total=RITE_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_urshilaku_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(RITE)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'urshilaku_orders', 'from': URSHILAKU})
        self.assertEqual(e['header']['saves'], ['bonebiter_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (RITE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[RITE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), RITE_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_urshilaku.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_urshilaku_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'gold_001' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the tribute's gold is checked before Zabamund is asked, and the fourth Choice row is the tribute
        texts = [t for _, t in steps]
        tribute = ledger_points(RITE)[(RITE, 'tribute')]   # the purse the ledger carries there, the 200 in it
        self.assertGreaterEqual(tribute, 200)
        self.assertLess(texts.index('assert item gold_001 >= %d' % tribute),
                        texts.index('dbg autodialogue guided topic:nerevarine_prophecies'))
        self.assertIn('dbg autodialogue guided choice:4', texts)

    def test_the_way_to_the_camp_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: Balmora's silt strider to Ald-ruhn, Navam Veran's to Khuul (each with the
        # gold read before and after), the run east from Khuul over the map borders to Zabamund's yurt door, the door
        # and Zabamund, walked; up to v0.0.74 one teleported leg from Balmora
        steps = chain_lines(ROOT / 'tests' / 'macros' / (RITE + '.awdbg'))
        texts = [x for _, x in steps]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount', 'dbg autodialogue guided service:'))]
        # since v0.0.75 the Balmora Guild of Mages on the way: Ajira's and Sharn gra-Muzgob's Restore Agility bought
        # (seg_walked_door_leg: the walk, again in each way its fight can end, the use); since slice 4 Ra'Virr's shop
        # down the street, in by his lower door 41148 and out by his own door 131950, the gear sold to him (132059)
        self.assertEqual(way[:48], [
            'dbg goto ref 57327 walk path', 'dbg goto ref 57327 walk path', 'dbg goto ref 57327 walk path',
            'dbg interact ref 57327 walk path',
            'waitfor map balmora timeout 300',
            'dbg goto ref 41147 walk path', 'dbg goto ref 41147 walk path', 'dbg goto ref 41147 walk path',
            'dbg interact ref 41147 walk path',
            'waitfor map bmmages timeout 300',
            'dbg interact ref 67618 walk path', 'dbg interact ref 67617 walk path',
            'dbg goto ref 41910 walk path', 'dbg goto ref 41910 walk path', 'dbg goto ref 41910 walk path',
            'dbg interact ref 41910 walk path',
            'waitfor map balmora timeout 300',
            'dbg goto ref 41148 walk path', 'dbg goto ref 41148 walk path', 'dbg goto ref 41148 walk path',
            'dbg interact ref 41148 walk path',
            'waitfor map bmravirr timeout 300',
            'dbg interact ref 132059 walk path',
            'dbg goto ref 131950 walk path', 'dbg goto ref 131950 walk path', 'dbg goto ref 131950 walk path',
            'dbg interact ref 131950 walk path',
            'waitfor map balmora timeout 300',
            'dbg goto ref 270749 walk path', 'player->getitemcount gold_001', 'dbg interact ref 270749 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300',
            'player->getitemcount gold_001',
            'dbg goto ref 8161 walk path', 'player->getitemcount gold_001', 'dbg interact ref 8161 walk path',
            'dbg autodialogue guided service:travel', 'dbg travel ride khuul', 'waitfor map vf0267 timeout 300',
            'player->getitemcount gold_001',
            'dbg goto ref 124319 run path', 'dbg interact ref 124319 walk path', 'waitfor map ri46df5625c0 timeout 300',
            'dbg goto ref %d walk path' % ZABAMUND_REF, 'dbg interact ref %d walk path' % ZABAMUND_REF,
            'dbg interact ref 130229 walk path'])

    def test_the_rides_and_the_run_show_in_the_verdict(self):
        lines = self.run_rite()
        v, line = judge(lines)
        rides = {s: d for s, r, ok, d in v.report if s in ('strider', 'striderkhuul')}
        # the four Restore Agility potions bought before the first ride (since v0.0.75), at the asked prices, and
        # Ra'Virr's gold for the things sold after them (slice 4)
        gold = self.SAVED['items']['gold_001'] - paid('ajira', 'p_restore_agility_s', 1, RITE) - paid(
            'sharn gra-muzgob', 'p_restore_agility_s', 3, RITE) + sum(
            sum(each) for _, _, each in stage_sales(RITE, 'gearsale'))
        self.assertEqual(gold, ledger_points(RITE)[(RITE, 'strider')])
        one, two = stage_fare(RITE, 'strider'), stage_fare(RITE, 'striderkhuul')
        self.assertIn('the gold %d before the ride, %d after the arrival' % (gold, gold - one), rides['strider'])
        self.assertIn('the gold %d before the ride, %d after the arrival' % (gold - one, gold - one - two),
                      rides['striderkhuul'])
        self.assertTrue(any(x.startswith('goto: map border: vf0267 to vf0747 by the engine\'s handoff') for x in lines))

    def test_the_spare_things_are_sold_to_ravirr_each_sale_on_its_done_line(self):
        # slice 4: down the street from the Guild of Mages in by Ra'Virr's lower door (41148, walked), his Barter page,
        # each thing sold on its own dbg barter sell and done line, the cheapest first, the purse the ledger carries
        # read after it, out by his own door (131950, walked) to the strider
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (RITE + '.awdbg'))]
        sells = [i for i, t in enumerate(texts) if t.startswith('dbg barter sell ')]
        wares = ql_stage(RITE, 'gearsale')['wares']
        self.assertEqual([shlex.split(texts[i])[3:] for i in sells], [[item, str(n)] for item, n in wares])
        for i, (item, n) in zip(sells, wares):
            self.assertEqual(texts[i + 1], 'waitfor line "barter: sell: done: %d %s " timeout 30' % (n, item))
        each = [sum(e) / n for _, n, e in stage_sales(RITE, 'gearsale')]
        self.assertEqual(each, sorted(each))
        self.assertLess(texts.index('dbg interact ref 41148 walk path'), texts.index('dbg interact ref 132059 walk path'))
        self.assertLess(sells[-1], texts.index('dbg interact ref 131950 walk path'))
        self.assertEqual(texts[sells[-1] + 2],
                         'waitfor item gold_001 >= %d timeout 10' % ledger_points(RITE)[(RITE, 'gearsale')])
        v, line = judge(self.run_rite())
        row = [d for s, r, ok, d in v.report if s == 'gearsale' and ok]
        gold = ledger_points(RITE)[(RITE, 'sharnbuy')] - paid('sharn gra-muzgob', 'p_restore_agility_s', 3, RITE)
        sale = sum(sum(e) for _, _, e in stage_sales(RITE, 'gearsale'))
        axe = sum(stage_sales(RITE, 'gearsale')[0][2])
        self.assertTrue(row and 'barter: sell: done: 1 iron battle axe ("Iron Battle Axe") to Ra\'Virr (reference 132059) '
                                'for %d gold (each %d), gold %d -> %d' % (axe, axe, gold, gold + axe) in row[0], row)
        last = sum(stage_sales(RITE, 'gearsale')[-1][2])     # the two scrolls, sold last
        self.assertIn('gold %d -> %d' % (gold + sale - last, gold + sale), row[0])
        self.assertIn("the merchant's gold %d -> %d" % (MERCHANT_GOLD["ra'virr"] - sale + last,
                                                        MERCHANT_GOLD["ra'virr"] - sale), row[0])
        legs = [d for s, r, ok, d in v.report if s in ('traderoad', 'portroad') and ok]
        self.assertEqual(legs, ['2 legs: 2 waypoint-assisted'] * 2)

    def test_a_thing_not_carried_fails_the_sale(self):
        # the axe of rung 2 not in the save: the page refuses its sale, the stage fails on its wait
        poor = dict(self.SAVED, items=dict(self.SAVED['items'], **{'iron battle axe': 0}))
        lines = CampRun(quest=RITE, total=RITE_STEPS, saved=poor, talks=RITE_TALKS).log()
        self.assertTrue([t for t in lines if t.startswith('barter: sell: REFUSED: not carried: 1 iron battle axe ')])
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage gearsale, outside the ladder): step failed: waitfor '
                                        'line "barter: sell: done: 1 iron battle axe " timeout 30'), line)

    def test_a_run_east_that_stops_short_fails_the_road_by_its_leg(self):
        # the ridge between Khuul and the camp not climbed: four tries, then the run stops there and names the leg
        short = ['goto: start: door ex_ashl_door_02, reference 124319, base, Exterior cell -4,18 at global -27740 149349 '
                 '796; by run over the path grid',
                 'goto: done: failed: blocked: in the way: the map (a wall or a fixed shape); at map vf0574, Exterior, '
                 'cell -6,17 (Ashlands Region), local 1500 3000 2400, global -47652 142264 2400, facing E; '
                 'waypoint-assisted; route straight']
        lines = self.run_rite(change={('dbg goto ref 124319 run path', k): {'out': short, 'game': {'map': 'vf0574'}}
                                      for k in range(1, 5)})
        self.assertFails(lines, 2, 'zabamund', 'leg 1 of 3: step failed: end (until line "goto: done: reached" tries '
                         '4: not true after 4 tries', 'failed: blocked')
        self.assertTrue(lines[-1].startswith('dbgscript ') and ' done: failed ' in lines[-1], lines[-1])

    def test_the_rung_passes(self):
        v, line = judge(self.run_rite())
        self.assertEqual(line, RITE_PASS, '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('tribute', 'rite'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        for rung in range(3, 9):
            self.assertIn(('caverns', rung), rungs)
        self.assertIn(('ritekept', 9), rungs)
        self.assertEqual([i['picked'] for i in v.infos], [
            'topic:nerevarine prophecies: topic "Nerevarine prophecies", INFO entry 4701',
            'choice:4: topic "Nerevarine prophecies", INFO entry 4702',
            'link:nerevarine prophecies: topic "Nerevarine prophecies", INFO entry 4710',
            'link:initiation rite: topic "initiation rite", INFO entry 4711',
            'link:urshilaku burial caverns: topic "Urshilaku burial caverns", INFO entry 4712'])

    def test_the_camp_walked_by_its_yurt_doors(self):
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (RITE + '.awdbg'))]
        legs = [re.match(r'^echo ladder ashkhan: leg (\d) of 3', t) for t in steps]
        self.assertEqual([int(m.group(1)) for m in legs if m], [1, 2, 3])
        for text in ('dbg interact ref 130229 walk path', 'dbg goto ref 124311 walk path',
                     'dbg interact ref 124311 walk path', 'dbg goto ref %d walk path' % SUL_MATUUL_REF,
                     'until map %s tries 4' % CAMP_MAP, 'waitfor map %s timeout 300' % CAMP_MAP):
            self.assertIn(text, steps)
        self.assertNotIn('dbg goto ref %d auto path' % SUL_MATUUL_REF, steps)

    def test_a_yurt_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_rite(flown=(124311,)), 2, 'ashkhan',
                         'interact: done: failed: not reached: reference 124311')

    def test_the_tribute_refused_for_want_of_gold_fails_rung_6(self):
        # INFO 2691598611640011840 (less than 200 gold): no gold taken, no journal change
        talks = RITE_TALKS[:1] + (('Nerevarine prophecies', 4703, []),) + RITE_TALKS[2:]
        self.assertFails(self.run_rite(talks=talks), 6, 'tribute', 'no Event line for the tribute taken')

    def test_the_rite_not_given_fails_rung_7(self):
        # Sul-Matuul's answer to a stranger (INFO 2240222414862428342: Goodbye, no index)
        talks = RITE_TALKS[:4] + (('initiation rite', 4713, []),) + RITE_TALKS[5:]
        self.assertFails(self.run_rite(talks=talks), 7, 'rite', 'waitfor journal A2_1_MeetSulMatuul = 40')

    def test_the_rite_not_read_active_after_the_load_fails_rung_9(self):
        lines = self.run_rite(change={('dbg quest A2_1_MeetSulMatuul', 1): {'out': [
            'Meet Sul-Matuul (A2_1_MeetSulMatuul): stage 1 now, active; 16 stages']}})
        self.assertFails(lines, 9, 'ritekept', 'waitfor line "stage 42 now, active"')


class BowTests(unittest.TestCase):
    """Rung 16 as a waypoint entry (quests/main/from_bonebiter_orders_to_bonebiter): from the save bonebiter_orders,
    the kit (declared), the road into Juno Burial, the wraith of Sul-Senipul fought and its body searched for the
    Bonebiter Bow, kept over bonebiter."""

    SAVED = {'map': 'ridb50846d67', 'journal': dict(RiteTests.SAVED['journal'], A2_1_MeetSulMatuul=42),
             'items': dict(RiteTests.SAVED['items'], gold_001=saved_gold(BOW), p_restore_agility_s=4,
                           **dict({item: 0 for item, _, _ in stage_sales(RITE, 'gearsale')},
                                  **{'silver war axe': 1}))}   # rung 7's axe, rung 15's potions, its sale

    def run_bow(self, **kw):
        kw.setdefault('talks', ((None, -1, []),))
        return BowRun(quest=BOW, total=BOW_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_rite_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(BOW)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'bonebiter_orders', 'from': RITE})
        self.assertEqual(e['header']['saves'], ['bonebiter'])
        self.assertEqual(e['header']['shortcuts'], ['waypoint'])   # the potions drunk by the window since v0.0.75
        self.assertNotIn('teleport', e['header']['shortcuts'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (BOW + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[BOW]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), BOW_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_rite.awdbg')
                if t.startswith(('assert map', 'assert journal A2_1', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_bonebiter_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'bonebiter_bow' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the axe the wraith does not resist (rung 7's, carried) is readied before the road, never equipped by the
        # console, and the bow is waited for after the search
        texts = [t for _, t in steps]
        self.assertFalse([x for x in texts if '->equip' in x or x.startswith(('dbg consume', 'aw_inventory equip'))])
        self.assertLess(texts.index('dbg ready weapon'), texts.index('dbg goto ref 372238 walk path'))
        self.assertEqual(texts[texts.index('dbg ready weapon') + 1], 'waitfor line "(silver war axe)" timeout 30')
        self.assertLess(texts.index('dbg npcloot 372238 bonebiter_bow_unique'),
                        texts.index('waitfor item bonebiter_bow_unique = 1 timeout 10'))

    def test_the_agility_the_bow_takes_is_restored_before_the_waypoint_save(self):
        # the v0.0.75-dev2 runs (2026-12-18): the wraith cast the bow's Damage Agility 20 (ENCH bonebiter_en) twice,
        # nothing restored it, and the character's Agility read 0 five rungs later, knocked down by half the blows
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (BOW + '.awdbg'))]
        drinks = [i for i, t in enumerate(texts) if t == 'dbg inventory use p_restore_agility_s']
        self.assertEqual(len(drinks), 4)   # the four bought in rung 15, 40 points for the two 20-point casts
        for i in drinks:
            self.assertEqual(texts[i + 1], 'waitfor line \"inventory: use: done: 1 p_restore_agility_s \" timeout 10')
        self.assertFalse([x for x in texts if '->additem' in x])
        self.assertLess(texts.index('assert item p_restore_agility_s >= 4'), drinks[0])
        self.assertLess(texts.index('waitfor dead "wraith_sul_senipul" timeout 30'), drinks[0])
        self.assertLess(drinks[-1], texts.index('aw_quicksave'))
        agility = [i for i, t in enumerate(texts) if t == 'player->GetAgility']
        self.assertEqual(len(agility), 2)
        self.assertTrue(agility[0] < drinks[0] and drinks[-1] < agility[1], (agility, drinks))

    def test_a_potion_the_window_refuses_fails_the_restore(self):
        lines = self.run_bow(change={('dbg inventory use p_restore_agility_s', 3): {'out': [
            'inventory: use: REFUSED: the window refused: p_restore_agility_s: \"You cannot drink that now\"; the inventory window closed']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage restorekit, outside the ladder): step failed: waitfor '
                                        'line "inventory: use: done: 1 p_restore_agility_s "'), line)

    def test_the_healing_is_bought_from_nibani_maesa(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (since v0.0.75): out of the Ashkhan's yurt into the Wise Woman's, all the
        # Restore Health she has bought on her Barter page, then the Juno road from her yurt's door
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (BOW + '.awdbg'))]
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg barter buy '))][:6]
        self.assertEqual(way, ['dbg interact ref 130270 walk path', 'dbg interact ref 129902 walk path',
                               'dbg interact ref 130071 walk path', 'dbg barter buy p_restore_health_c 3',
                               'dbg barter buy p_restore_health_s 1', 'dbg interact ref 130027 walk path'])
        v, line = judge(self.run_bow())
        row = [d for s, r, ok, d in v.report if s == 'bowkit' and ok]
        cheap, standard = (paid('nibani maesa', 'p_restore_health_c', 3, BOW),
                           paid('nibani maesa', 'p_restore_health_s', 1, BOW))
        gold = self.SAVED['items']['gold_001'] - cheap
        self.assertTrue(row and 'barter: buy: done: 3 p_restore_health_c ("Cheap Restore Health") from Nibani Maesa '
                                '(reference 130071) for %d gold' % cheap in row[0]
                        and 'gold %d -> %d' % (gold, gold - standard) in row[0], row)

    def test_a_save_without_the_silver_axe_fails_the_kit(self):
        bare = dict(self.SAVED, items=dict(self.SAVED['items'], **{'silver war axe': 0}))
        v, line = judge(BowRun(quest=BOW, total=BOW_STEPS, saved=bare, talks=((None, -1, []),)).log())
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage bowkit, outside the ladder): step failed: assert item '
                                        '"silver war axe" >= 1'), line)

    def test_the_rung_passes_with_the_kit_named_and_the_fight_played(self):
        v, line = judge(self.run_bow())
        self.assertEqual(line, held_by(BOW_HELD, 'the road 9 legs, 9 without a teleport; fights played: wraith (1 of 1 '
                               'foes fought); purchases played: bowkit (3 p_restore_health_c from Nibani Maesa for %d '
                               'gold), bowkit (1 p_restore_health_s from Nibani Maesa for %d gold); items used played: '
                               'restorekit (use 4 p_restore_agility_s)' % (
                                   paid('nibani maesa', 'p_restore_health_c', 3, BOW),
                                   paid('nibani maesa', 'p_restore_health_s', 1, BOW))),
                         '\n'.join(v.lines()))
        fight = [d for s, r, ok, d in v.report if s == 'wraith' and ok]
        self.assertTrue(fight and 'the Bonebiter Bow taken' in fight[0], fight)
        self.assertIn(('bowkept', 9), {(s, r) for s, r, ok, _ in v.report if ok})

    def test_the_way_into_juno_burial_is_walked(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of the camp, a run over the map borders to the caverns' door, and
        # through Astral, Karma and Laterus Burial door by door to the wraith; up to v0.0.74 one teleported leg
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (BOW + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x)], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        self.assertEqual([x for x in way if not x.startswith('dbg goto ref') or 'run path' in x or '372238' in x], [
            'dbg interact ref 130270 walk path', 'waitfor map vf0747 timeout 300',
            'dbg interact ref 129902 walk path', 'waitfor map rieaf921f000 timeout 300',
            'dbg interact ref 130071 walk path',   # Nibani Maesa's Barter page, since v0.0.75
            'dbg interact ref 130027 walk path', 'waitfor map vf0747 timeout 300',
            'dbg goto ref 78500 run path', 'dbg interact ref 78500 walk path', 'waitfor map ri387da53679 timeout 300',
            'dbg interact ref 371495 walk path', 'waitfor map ria024431682 timeout 300',
            'dbg interact ref 372616 walk path', 'waitfor map ri5e46caef95 timeout 300',
            'dbg interact ref 470537 walk path', 'waitfor map ri784f882d6d timeout 300',
            'dbg goto ref 372238 walk path'])
        lines = self.run_bow()
        self.assertTrue(any(x.startswith('goto: map border: vf0747 to vf0814 by the engine\'s handoff') for x in lines))

    def test_the_run_to_the_caverns_runs_its_points_first(self):
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 (since v0.0.75-dev12): by the engine's own route rules (tools/walk_route.py
        # engine_route) the run from the Wise Woman's yurt's door out (cell -4,18) to the caverns' door (cell -3,16)
        # went along the camp's path grid and from its last point 13768 units straight over the Ashlands; it runs the
        # points tools/walk_route.py planned on the v0.0.75-dev11 hull first, ending at the caverns' door's arrival
        # point outside (Astral Burial's door out, reference 371506, leaves the player at master -21632.0 136480.0), the
        # door 258 units on. Legs 1 and 2's first lines and the points stand in the rung's macro before
        # quests/main/seg_juno_road (a call's steps, its nested calls included, fit one part of 64 steps)
        points = leg_points(BOW, 'juno', 2)
        self.assertGreaterEqual(len(points), 3)
        heads = (ROOT / 'tests/macros' / (BOW + '.awdbg')).read_text(encoding='utf-8')
        for x in points:
            self.assertTrue(POINT.match(x) and x.endswith(' run path'), x)
            self.assertIn(' global %s %s %s\n' % tuple(x.split()[3:6]), heads, x)
            self.assertIn(tuple(int(v) // 8192 for v in x.split()[3:5]),
                          [(cx, cy) for cx in (-4, -3) for cy in (16, 17, 18)], x)
        self.assertLess(math.dist([float(v) for v in points[-1].split()[3:5]], (-21632.0, 136480.0)), 64)
        texts = [x for _, x in script_lines(ROOT / 'tests/macros' / (BOW + '.awdbg'))]
        at = texts.index('call quests/main/seg_juno_road')
        self.assertTrue(texts[at - len(points) - 3].startswith('call quests/main/seg_urshilaku_door_out juno 1 7 '))
        self.assertTrue(texts[at - len(points) - 2].startswith('echo ladder juno: leg 2 of 7, '))
        self.assertEqual(texts[at - len(points) - 1], 'dbg logtofile r16-juno-leg2')
        segment = [x for _, x in script_lines(ROOT / 'tests/macros/quests/main/seg_juno_road.awdbg')]
        self.assertEqual(segment[0], 'until line "goto: done: reached" tries 4')

    def test_the_wraith_not_fought_fails_the_fight(self):
        v, line = judge(self.run_bow(fought=False))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage wraith, outside the ladder): none of the 1 foes '
                                        'fought'), line)

    def test_the_wraith_dead_by_another_hand_fails_the_fight(self):
        # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: its death needs the engine's line of the player's own kill of it (dbg
        # events death), by its reference; up to v0.0.76-dev4 the dead read alone passed it
        lines = self.run_bow(killer='other')
        self.assertIn('Event: Death (id: wraith_sul_senipul, reference 372238)', lines)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage wraith, outside the ladder): dead, but not by the '
                                        'player\'s own blow, shot or spell'), line)
        self.assertIn('for wraith_sul_senipul 372238', line)

    def test_every_fight_stage_reads_the_players_kill_or_names_the_masters_other_hand(self):
        """QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: every fight stage of every ladder quest passes only on the player's own
        kill of each foe (spec 'by_player'), unless the master itself gives the death to another hand (spec
        'by_design', its reason naming the record or script); never both, never neither."""
        fights = [(q, s) for q, spec in ql.QUESTS.items() for s in spec['stages'] if s.get('kind') == 'fight']
        self.assertGreaterEqual(len(fights), 15)
        for q, s in fights:
            self.assertNotEqual(bool(s.get('by_player')), bool(s.get('by_design')), (q, s['id']))
            if s.get('by_design'):
                self.assertRegex(s['by_design'], r'INFO \d+|[Ss]cript', (q, s['id']))
        self.assertEqual(sorted(s['id'] for _, s in fights if s.get('by_design')), ['dandras'])

    def test_the_body_not_searched_fails_the_fight(self):
        v, line = judge(self.run_bow(loots=False))
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage wraith, outside the ladder): step failed: waitfor '
                                        'line "dbg npcloot: OK"'), line)

    def test_a_search_without_the_bow_fails_the_fight(self):
        # the window opened and searched, but no bow came out of it: the line the stage names is missing
        lines = self.run_bow(change={('dbg npcloot 372238 bonebiter_bow_unique', 1): {'out': [
            'dbg npcloot: OK: Wraith of Sul-Senipul (reference 372238) looted after 6.2 s: 0 swings, 0 hits, 0 misses, '
            '0 health dealt, 0 taken, 0 blocked, 0 heals; looted 1 item (1 kind); normal play',
            'dbg npcloot: at map ri784f882d6d, Interior, cell "Urshilaku, Juno Burial", local 1117 1791 3126, global '
            'not known here, facing W 282 P:37; Wraith of Sul-Senipul at 1087 1797 3109'],
            'game': {'items': {'bonebiter_bow_unique': 1}}}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage wraith, outside the ladder): after the fight, no '
                                        'line for the Bonebiter Bow taken'), line)


class NibaniTests(unittest.TestCase):
    """Rung 17 as a waypoint entry (quests/main/from_bonebiter_to_nibani_test): from the save bonebiter, the bow shown
    to Sul-Matuul (45, Clanfriend), Nibani Maesa's prophecies (51 to 56) and test (60), kept over nibani_test."""

    SAVED = {'map': 'ri784f882d6d', 'journal': dict(BowTests.SAVED['journal']),
             'items': dict(BowTests.SAVED['items'], gold_001=saved_gold(NIBANI), bonebiter_bow_unique=1)}

    def run_nibani(self, **kw):
        kw.setdefault('talks', NIBANI_TALKS)
        return CampRun(quest=NIBANI, total=NIBANI_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_bow_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(NIBANI)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'bonebiter', 'from': BOW})
        self.assertEqual(e['header']['saves'], ['nibani_test'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (NIBANI + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[NIBANI]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), NIBANI_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_bonebiter.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_bonebiter.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the parts of the prophecies (51 to 56) are asked before the test (60): a lower index after it is another
        # question (JOURNAL-LOWER-INDEX-ENTRY-64)
        texts = [t for _, t in steps]
        test = texts.index('dbg autodialogue guided topic:pass_the_test')
        for n in (51, 52, 53, 54, 55, 56):
            self.assertLess(texts.index('waitfor journal A2_1_MeetSulMatuul = %d timeout 10' % n), test)

    def test_the_rung_passes(self):
        v, line = judge(self.run_nibani())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 10 legs, 10 without a teleport',
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('clanfriend', 'aspect'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        for stage in ('moonstar', 'sleepers', 'stranger', 'visions', 'lost', 'test'):
            for rung in range(3, 9):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('nibanikept', 9), rungs)

    def test_the_way_back_to_sul_matuul_is_walked(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: down through Laterus and Karma Burial, up through Astral Burial and out, a
        # run over the map borders to the camp and in by the Ashkhan's yurt's door; up to v0.0.74 one teleported leg
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (NIBANI + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x)], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map '))]
        way = [x for x in way if not x.startswith('dbg goto ref') or 'run path' in x or '146607' in x]
        self.assertEqual(way[:12], [
            'dbg interact ref 372475 walk path', 'waitfor map ri5e46caef95 timeout 300',
            'dbg interact ref 470714 walk path', 'waitfor map ria024431682 timeout 300',
            'dbg interact ref 372595 walk path', 'waitfor map ri387da53679 timeout 300',
            'dbg interact ref 371506 walk path', 'waitfor map vf0814 timeout 300',
            'dbg goto ref 124311 run path', 'dbg interact ref 124311 walk path', 'waitfor map ridb50846d67 timeout 300',
            'dbg goto ref %d walk path' % SUL_MATUUL_REF])

    def test_the_run_to_the_camp_runs_its_points_first(self):
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 (since v0.0.75-dev12): by the engine's own route rules (tools/walk_route.py
        # engine_route) the run from the caverns' door out (cell -3,16) to the Ashkhan's yurt's door (cell -4,18) went
        # straight over the Ashlands toward the camp's path grid, its nearest point 13567 units away where the line is
        # 13919; it runs the points tools/walk_route.py planned on the v0.0.75-dev11 hull first, written in the rung's
        # macro with the leg's marker and log before quests/main/seg_caverns_to_camp (a call's steps, its nested calls
        # included, fit one part of the executor's 64 steps)
        points = leg_points(NIBANI, 'ashkhanback', 5)
        self.assertGreaterEqual(len(points), 3)
        heads = (ROOT / 'tests/macros' / (NIBANI + '.awdbg')).read_text(encoding='utf-8')
        for x in points:
            self.assertTrue(POINT.match(x) and x.endswith(' run path'), x)
            self.assertIn(' global %s %s %s\n' % tuple(x.split()[3:6]), heads, x)
            self.assertIn(tuple(int(v) // 8192 for v in x.split()[3:5]),
                          [(cx, cy) for cx in (-4, -3) for cy in (16, 17, 18)], x)
        texts = [x for _, x in script_lines(ROOT / 'tests/macros' / (NIBANI + '.awdbg'))]
        at = texts.index('call quests/main/seg_caverns_to_camp')
        self.assertTrue(texts[at - len(points) - 2].startswith('echo ladder ashkhanback: leg 5 of 7, '))
        self.assertEqual(texts[at - len(points) - 1], 'dbg logtofile r17-ashkhanback-leg5')
        segment = (ROOT / 'tests/macros/quests/main/seg_caverns_to_camp.awdbg').read_text(encoding='utf-8')
        self.assertNotIn('echo ladder ashkhanback: leg 5 of 7', segment)
        self.assertIn('dbg goto ref 124311 run path', segment)
        # the points end at the yurt door's arrival point outside (its door out, reference 130270, leaves the player at
        # master -27304.6 149539.6), the door 326 units on
        last = [float(v) for v in points[-1].split()[3:5]]
        self.assertLess(math.dist(last, (-27304.6, 149539.6)), 64)

    def test_the_camp_walked_by_its_yurt_doors(self):
        steps = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (NIBANI + '.awdbg'))]
        legs = [re.match(r'^echo ladder wisewoman: leg (\d) of 3', t) for t in steps]
        self.assertEqual([int(m.group(1)) for m in legs if m], [1, 2, 3])
        for text in ('dbg interact ref 130270 walk path', 'dbg goto ref 129902 walk path',
                     'dbg interact ref 129902 walk path', 'dbg goto ref %d walk path' % NIBANI_REF,
                     'until map %s tries 4' % CAMP_MAP, 'waitfor map %s timeout 300' % CAMP_MAP):
            self.assertIn(text, steps)
        self.assertNotIn('dbg goto ref %d auto path' % NIBANI_REF, steps)
        # the yurt's door out ends by its scene, never by its arrival line: an until's end reads a line over its body's
        # last two steps only (aw_exec.c line_seen; on v0.0.75-dev2 2026-12-18 the arrival line three steps back never
        # ended the loop)
        self.assertNotIn('until line "Exterior, cell -4,18 (" tries 4', steps)

    def test_the_camp_exit_spelled_otherwise_fails_its_leg(self):
        # the camp read under another map name: the leg's loop on the scene runs out its tries, naming both maps
        self.assertFails(self.run_nibani(camp='rcm4p18'), 2, 'wisewoman',
                         'until map %s tries 4: not true after 4 tries: map rcm4p18' % CAMP_MAP)

    def test_a_loop_on_the_arrival_line_never_ends_as_on_dev2(self):
        # the engine's rule in the model: the leg of v0.0.75-dev2 2026-12-18 (rung 17) as it was written, its until on
        # the door's arrival line, fails after four uses although each use printed the line
        old = [(1, 'until line "Exterior, cell -4,18 (" tries 4'), (2, 'dbg interact ref 130270 auto path'),
               (3, 'waitfor line "interact: done" timeout 600'), (4, 'sleep 1'), (5, 'waitfor loaded timeout 300'),
               (6, 'end')]
        run = CampRun(quest=NIBANI, total=NIBANI_STEPS, saved=self.SAVED, talks=NIBANI_TALKS)
        run.game['map'] = 'ridb50846d67'
        tree, _ = blocks(old)
        with self.assertRaises(Stop):
            run.play(tree)
        uses = [x for x in run.lines if x.startswith('interact: done: door used: ')]
        self.assertEqual(len(uses), 4)
        self.assertTrue(all('Exterior, cell -4,18 (' in x for x in uses))
        self.assertIn('until line "Exterior, cell -4,18 (" tries 4: not true after 4 tries', run.lines[-1])

    def test_a_yurt_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_nibani(flown=(129902,)), 2, 'wisewoman',
                         'interact: done: failed: not reached: reference 129902')

    def test_the_bow_not_carried_fails_rung_6_of_the_rite(self):
        # INFO 9722245681613512088: "Until you bring me the Bonebiter Bow ...", no index, no faction
        talks = (('initiation rite', 4802, []),) + NIBANI_TALKS[1:]
        self.assertFails(self.run_nibani(talks=talks), 6, 'clanfriend', 'no Event line for Clanfriend')

    def test_a_recital_cut_short_fails_rung_7(self):
        # the fifth Continue of the Seven Visions not taken: the verses go on, no index
        talks = NIBANI_TALKS[:15] + (('the Seven Visions', 4824, []),) + NIBANI_TALKS[16:]
        self.assertFails(self.run_nibani(talks=talks), 7, 'visions', 'waitfor journal A2_1_MeetSulMatuul = 55')

    def test_the_test_without_her_books_fails_rung_6(self):
        talks = NIBANI_TALKS[:17] + (('pass the test', 4827, a2_1(60, 'I may become the Nerevarine.')),) + \
            NIBANI_TALKS[18:]
        self.assertFails(self.run_nibani(talks=talks), 6, 'test', 'waitfor item bk_a2_1_sevenvisions = 1')

    def test_the_quest_not_read_finished_after_the_load_fails_rung_9(self):
        lines = self.run_nibani(change={('dbg quest A2_1_MeetSulMatuul', 1): {'out': [
            'Meet Sul-Matuul (A2_1_MeetSulMatuul): stage 60 now, active; 16 stages']}})
        self.assertFails(lines, 9, 'nibanikept', 'waitfor line "stage 60 now, finished"')


class SixthOrdersTests(unittest.TestCase):
    """Rung 18 as a waypoint entry (quests/main/from_nibani_test_to_sixth_house_orders): from the save nibani_test,
    Caius's orders answered cautiously (1), again (2), then ready (5), the Sixth House base (7), kept over
    sixth_house_orders."""

    SAVED = {'map': 'rieaf921f000', 'journal': dict(NibaniTests.SAVED['journal'], A2_1_MeetSulMatuul=60),
             'items': dict(NibaniTests.SAVED['items'], bk_a2_1_sevenvisions=1, bk_a2_1_thestranger=1, gold_001=saved_gold(SIXTH))}

    def run_sixth(self, **kw):
        kw.setdefault('talks', SIXTH_TALKS)
        return CampRun(quest=SIXTH, total=SIXTH_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_nibani_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(SIXTH)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'nibani_test', 'from': NIBANI})
        self.assertEqual(e['header']['saves'], ['sixth_house_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (SIXTH + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[SIXTH]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), SIXTH_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_nibani.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_nibani_test.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item')) and 'A2_2' not in t]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the cautious answers (1, then 2) come before the ready one (5): each is its own conversation, orders asked
        # by its link in the greeting
        texts = [t for _, t in steps]
        at = [texts.index('waitfor journal A2_2_6thHouse = %d timeout 10' % n) for n in (1, 2, 5, 7)]
        self.assertEqual(at, sorted(at))
        self.assertEqual(texts.count('dbg autodialogue guided link:orders'), 3)
        self.assertEqual(texts.count('dbg interact ref 67647 walk path'), 3)

    def test_the_rung_passes(self):
        v, line = judge(self.run_sixth())
        self.assertEqual(line, SIXTH_PASS,
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for stage in ('cautious', 'freelance', 'sixthhouse'):
            for rung in range(1, 9):
                self.assertIn((stage, rung), rungs)
        for rung in range(3, 9):
            self.assertIn(('basetold', rung), rungs)
        self.assertIn(('sixthkept', 9), rungs)

    def test_the_way_back_to_caius_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of the wise woman's yurt, a run west to Khuul's strider, the rides to
        # Ald-ruhn and Balmora with the gold read before and after, Caius's door and Caius; up to v0.0.74 one teleport
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (SIXTH + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount'))]
        # (a walked door leg's goto comes again in its fight branch: one per leg here)
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way[:18], [
            'dbg interact ref 130027 walk path', 'waitfor map vf0747 timeout 300',
            'dbg goto ref 470783 run path', 'player->getitemcount gold_001', 'dbg interact ref 470783 walk path',
            'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 8161 walk path', 'player->getitemcount gold_001', 'dbg interact ref 8161 walk path',
            'dbg travel ride balmora', 'waitfor map balmora timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 32637 walk path', 'dbg interact ref 32637 walk path', 'waitfor map bmcaius timeout 300',
            'dbg goto ref 67647 walk path'])

    def test_level_six_or_more_fails_rung_6_of_the_cautious_answer(self):
        # INFO 2259272482394510942 (PcLevel 6 or more): Choice "Continue" 3 instead, no index, no gold
        talks = SIXTH_TALKS[:1] + (('orders', 4909, []),) + SIXTH_TALKS[2:]
        self.assertFails(self.run_sixth(talks=talks), 6, 'cautious', 'no Event line for 400 gold')

    def test_freelance_without_its_index_fails_rung_7(self):
        # INFO 44223006522931235 (PcLevel 6 or more): Choice "Continue" 3 instead of Journal 2
        talks = SIXTH_TALKS[:4] + (('orders', 4910, []),) + SIXTH_TALKS[5:]
        self.assertFails(self.run_sixth(talks=talks), 7, 'freelance', 'waitfor journal A2_2_6thHouse = 2')

    def test_the_quest_not_read_active_after_the_load_fails_rung_9(self):
        lines = self.run_sixth(change={('dbg quest A2_2_6thHouse', 1): {'out': [
            'Sixth House Base (A2_2_6thHouse): stage 7 now, finished; 13 stages']}})
        self.assertFails(lines, 9, 'sixthkept', 'waitfor line "stage 7 now, active"')


class RaesaTests(unittest.TestCase):
    """Rung 19 as a waypoint entry (quests/main/from_sixth_house_orders_to_raesa_report): from the save
    sixth_house_orders, Raesa Pullia's report (10), kept over raesa_report."""

    SAVED = {'map': 'bmcaius', 'journal': dict(SixthOrdersTests.SAVED['journal'], A2_2_6thHouse=7),
             'items': dict(SixthOrdersTests.SAVED['items'], gold_001=saved_gold(RAESA))}

    def run_raesa(self, **kw):
        kw.setdefault('talks', RAESA_TALKS)
        return ZainsubaniRun(quest=RAESA, total=RAESA_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_orders_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(RAESA)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'sixth_house_orders', 'from': SIXTH})
        self.assertEqual(e['header']['saves'], ['raesa_report'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (RAESA + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[RAESA]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), RAESA_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_sixth_house.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_sixth_house_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)

    def test_the_rung_passes(self):
        v, line = judge(self.run_raesa())
        self.assertEqual(line, RAESA_PASS,
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('raesa', rung), rungs)
        self.assertIn(('raesakept', 9), rungs)

    def test_the_way_to_buckmoth_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: Caius's door, Balmora's strider to Ald-ruhn with the gold read before and
        # after, a run over the map borders to the fort's gate, the gate and Raesa Pullia; up to v0.0.74 one teleport
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (RAESA + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount'))]
        # (a walked door leg's goto comes again in its fight branch: one per leg here)
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref 57327 walk path', 'dbg interact ref 57327 walk path', 'waitfor map balmora timeout 300',
            'dbg goto ref 270749 walk path', 'player->getitemcount gold_001', 'dbg interact ref 270749 walk path',
            'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 86260 run path', 'dbg goto ref 86260 walk path', 'dbg interact ref 86260 walk path',
            'waitfor map rib1fd0c30b5 timeout 300', 'dbg goto ref %d walk path' % RAESA_REF,
            'dbg interact ref %d walk path' % RAESA_REF])

    def test_the_continue_not_taken_fails_rung_7(self):
        # INFO 14693212602900226839 alone: the trooper's story, its Continue not taken, no index
        talks = RAESA_TALKS[:1] + (('Sixth House base', 5001, []),) + RAESA_TALKS[2:]
        self.assertFails(self.run_raesa(talks=talks), 7, 'raesa', 'waitfor journal A2_2_6thHouse = 10')


class MouthTests(unittest.TestCase):
    """Rung 20 as a waypoint entry (quests/main/from_raesa_report_to_ilunibi_mouth): from the save raesa_report, the
    scout of Gnaar Mok asked about Ilunibi (the journal holds at 10), the cave's door used, kept over ilunibi_mouth."""

    SAVED = {'map': 'rib1fd0c30b5', 'journal': dict(RaesaTests.SAVED['journal'], A2_2_6thHouse=10),
             'items': dict(RaesaTests.SAVED['items'], gold_001=saved_gold(MOUTH))}

    def run_mouth(self, **kw):
        kw.setdefault('talks', MOUTH_TALKS)
        return MouthRun(quest=MOUTH, total=MOUTH_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_raesa_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(MOUTH)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'raesa_report', 'from': RAESA})
        self.assertEqual(e['header']['saves'], ['ilunibi_mouth'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (MOUTH + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[MOUTH]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), MOUTH_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_raesa.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_raesa_report.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the door is used as the player uses it, a straight walk from where the run leaves the player (no path)
        self.assertIn('dbg interact ref %d walk' % ILUNIBI_DOOR, [t for _, t in steps])

    def test_the_rung_passes(self):
        v, line = judge(self.run_mouth())
        self.assertEqual(line, MOUTH_PASS, '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 8):
            self.assertIn(('scout', rung), rungs)
        self.assertNotIn(('scout', 8), rungs)
        self.assertIn(('mouthkept', 9), rungs)

    def test_the_way_to_ilunibi_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: out of the fort, a run to Ald-ruhn's strider and the ride to Khuul, a run
        # to Khuul's dock and the ship to Gnaar Mok (each with the gold read before and after), the shack's door and
        # Balan, then out, a run over the shallows to the cave's door and the door used; up to v0.0.74 two teleports
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (MOUTH + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'dbg goto ref ', 'waitfor map ', 'dbg travel ride',
                                                'player->getitemcount'))]
        way = [x for i, x in enumerate(way) if not i or way[i - 1] != x]
        self.assertEqual(way, [
            'dbg goto ref 352883 walk path', 'dbg interact ref 352883 walk path', 'waitfor map vf0876 timeout 300',
            # the Ald-ruhn Temple's healers, since v0.0.75: the Restore Health for the caves of Ilunibi bought
            'dbg goto ref 182778 run path', 'dbg goto ref 182778 walk path', 'dbg interact ref 182778 walk path',
            'waitfor map ri0459bdc228 timeout 300', 'dbg interact ref 259847 walk path', 'dbg interact ref 259849 walk path',
            'dbg goto ref 260016 walk path', 'dbg interact ref 260016 walk path', 'waitfor map vf0877 timeout 300',
            'dbg goto ref 8161 run path', 'player->getitemcount gold_001', 'dbg interact ref 8161 walk path',
            'dbg travel ride khuul', 'waitfor map vf0267 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 470782 run path', 'player->getitemcount gold_001', 'dbg interact ref 470782 walk path',
            'dbg travel ride gnaar mok', 'waitfor map vf0322 timeout 300', 'player->getitemcount gold_001',
            'dbg goto ref 67931 walk path', 'dbg interact ref 67931 walk path', 'waitfor map ri1a7d76a4ea timeout 300',
            'dbg goto ref %d walk path' % BALAN_REF, 'dbg interact ref %d walk path' % BALAN_REF,
            'dbg goto ref 231834 walk path', 'dbg interact ref 231834 walk path', 'waitfor map vf0322 timeout 300',
            'dbg goto ref %d run path' % ILUNIBI_DOOR, 'dbg interact ref %d walk' % ILUNIBI_DOOR,
            'waitfor map rie27652d0e2 timeout 300'])

    def test_the_run_to_ald_ruhns_temple_runs_its_points_first(self):
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 (since v0.0.75-dev12): by the engine's own route rules (tools/walk_route.py
        # engine_route) the run from Buckmoth Legion Fort's door out (cell -2,5) to Ald-ruhn's Temple door (cell -2,6)
        # went along the fort's path grid and from its last point 11137 units on; it runs the points tools/walk_route.py
        # planned on the v0.0.75-dev11 hull first, after the leg's marker and log, ending on the ground west of the
        # Temple door's pocket (master -9168 55120: the arrival point stands among the temple's own pieces and raised
        # steps), then the door by the run key over Ald-ruhn's path grid
        points = leg_points(MOUTH, 'templeroad', 1)
        self.assertGreaterEqual(len(points), 3)
        heads = (ROOT / 'tests/macros' / (MOUTH + '.awdbg')).read_text(encoding='utf-8')
        for x in points:
            self.assertTrue(POINT.match(x) and x.endswith(' run path'), x)
            self.assertIn(' global %s %s %s\n' % tuple(x.split()[3:6]), heads, x)
            self.assertIn(tuple(int(v) // 8192 for v in x.split()[3:5]), [(-2, 5), (-2, 6)], x)
        last = [float(v) for v in points[-1].split()[3:5]]
        self.assertLess(math.dist(last, (-9168.0, 55120.0)), 64)
        self.assertLess(math.dist(last, (-8315.3, 55148.1)), 1000)       # the Temple's door, reference 182778
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (MOUTH + '.awdbg'))]
        at = texts.index('echo ladder templeroad: leg 1 of 2, north over the map border into Ald-ruhn to the Temple\'s '
                         'door, reference 182778, cell -2,6')
        self.assertEqual(texts[at + 1], 'dbg logtofile r20-templeroad-leg1')
        b = texts.index('dbg goto ref 182778 run path', at)
        self.assertEqual([x for x in texts[at + 2:b] if x.startswith(('dbg goto ', 'dbg interact '))], points)
        self.assertEqual(texts[b - 5:b + 5], [
            'until line "goto: done: reached" tries 4', 'if hostile', 'dbg fightallhostiles once',
            'waitfor line "killed, " timeout 300', 'end', 'dbg goto ref 182778 run path',
            'waitfor line "goto: done" timeout 1800', 'end', 'dbg screenshot arrived', 'assert health > 0'])

    def test_the_run_to_ilunibi_runs_its_points_first(self):
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 (since v0.0.75-dev12): by the engine's own route rules (tools/walk_route.py
        # engine_route) the run from Druegh-jigger's Rest's door out in Gnaar Mok (cell -8,3) to Ilunibi's door on
        # Khartag Point (cell -9,4) went along Gnaar Mok's path grid and from its last point 8237 units on; it runs the
        # points tools/walk_route.py planned on the v0.0.75-dev11 hull first, a dry way round the coast, ending outside
        # the cave mouth's rocks (master -68176 35056), the door 358 units on. Leg 2's marker and log and the points
        # stand in the rung's macro before quests/main/seg_ilunibi_entrance (a call's steps, its nested calls included,
        # fit one part of 64 steps)
        points = leg_points(MOUTH, 'ilunibi', 2)
        self.assertGreaterEqual(len(points), 3)
        heads = (ROOT / 'tests/macros' / (MOUTH + '.awdbg')).read_text(encoding='utf-8')
        for x in points:
            self.assertTrue(POINT.match(x) and x.endswith(' run path'), x)
            self.assertIn(' global %s %s %s\n' % tuple(x.split()[3:6]), heads, x)
            self.assertIn(tuple(int(v) // 8192 for v in x.split()[3:5]),
                          [(cx, cy) for cx in (-9, -8) for cy in (3, 4)], x)
        last = [float(v) for v in points[-1].split()[3:5]]
        self.assertLess(math.dist(last, (-68176.0, 35056.0)), 64)
        self.assertLess(math.dist(last, (-68330.4, 34736.5)), 400)       # Ilunibi's door, reference 83166
        texts = [x for _, x in script_lines(ROOT / 'tests/macros' / (MOUTH + '.awdbg'))]
        at = texts.index('call quests/main/seg_ilunibi_entrance')
        self.assertTrue(texts[at - len(points) - 3].startswith('call quests/main/seg_walked_door_leg ilunibi 1 3 '))
        self.assertTrue(texts[at - len(points) - 2].startswith('echo ladder ilunibi: leg 2 of 3, '))
        self.assertEqual(texts[at - len(points) - 1], 'dbg logtofile r20-ilunibi-leg2')
        segment = [x for _, x in script_lines(ROOT / 'tests/macros/quests/main/seg_ilunibi_entrance.awdbg')]
        self.assertEqual(segment[:5], ['until line "goto: done: reached" tries 4', 'if hostile',
                                       'dbg fightallhostiles once', 'waitfor line "killed, " timeout 300', 'end'])
        self.assertEqual(segment[5], 'dbg goto ref %d run path' % ILUNIBI_DOOR)

    def test_an_answer_that_moves_the_journal_fails_rung_7(self):
        talks = (('Ilunibi', 20013219441605812658, a2_2(20, 'A scout told me of the cave.')),) + MOUTH_TALKS[1:]
        self.assertFails(self.run_mouth(talks=talks), 7, 'scout', 'assert journal A2_2_6thHouse = 10')

    def test_the_refusal_answer_fails_rung_5(self):
        talks = (('Info Refusal', 4010, []),) + MOUTH_TALKS[1:]
        self.assertFails(self.run_mouth(talks=talks), 5, 'scout', 'Info Refusal')

    def test_a_door_that_never_opens_fails_the_road(self):
        self.assertFails(self.run_mouth(shut=True), 2, 'ilunibi', 'leg 3 of 3')


class CavesTests(unittest.TestCase):
    """Rung 21 as a waypoint entry (quests/main/from_ilunibi_mouth_to_souls_rattle): from the save ilunibi_mouth, the
    caves of Ilunibi walked down through three load doors to Soul's Rattle, their own sleepers and creatures fought on
    the way (A2_2_6thHouse holds at 10), kept over souls_rattle."""

    SAVED = {'map': 'rie27652d0e2', 'journal': dict(MouthTests.SAVED['journal']),
             'items': dict(MouthTests.SAVED['items'], gold_001=saved_gold(CAVES))}
    ATTACKED = (380133, 380366)    # walks attacked on the way
    HOSTILE = (379836,)            # someone fights the player at the door, on the use's first try

    def run_caves(self, **kw):
        kw.setdefault('attacked', self.ATTACKED)
        kw.setdefault('hostile', self.HOSTILE)
        return CavesRun(quest=CAVES, total=CAVES_STEPS, saved=self.SAVED, talks=((None, -1, []),), **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_mouth_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(CAVES)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'ilunibi_mouth', 'from': MOUTH})
        self.assertEqual(e['header']['saves'], ['souls_rattle'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CAVES + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CAVES]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CAVES_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_ilunibi_mouth.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_ilunibi_mouth.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        legs = [int(re.search(r'leg (\d+) of 3', t).group(1)) for t in texts if t.startswith('echo ladder caves:')]
        self.assertEqual(legs, [1, 2, 3])
        # each leg walks on foot and fights back while it goes (stopped, the attackers fought, walked on), then uses
        # its door; the walk is never the auto way (which teleports where it cannot go on)
        for ref, (room, at, behind) in CAVE_DOORS.items():
            at = [i for i, t in enumerate(texts) if t == 'dbg goto ref %d walk path' % ref]
            self.assertEqual(len(at), 3, ref)
            # since v0.0.79 a fight that brought nobody down is followed by a walk waited for to its end
            walk = 'dbg goto ref %d walk path' % ref
            self.assertEqual(texts[at[0] + 1:at[2] + 1],
                             ['until line ": nothing runs" tries 99', 'sleep 3', 'if hostile', 'dbg goto stop',
                              'dbg fightallhostiles once', 'waitfor line "killed, " timeout 300',
                              'if line ", 0 killed, "', walk, 'waitfor line "goto: done" timeout 600', 'else', walk])
            self.assertIn('until map %s tries 4' % behind, texts[at[1]:])
            self.assertNotIn('dbg goto ref %d auto path' % ref, texts)
        # the save is made with no one fighting the player
        kept_at = texts.index([t for t in texts if t.startswith('echo ladder rattlekept:')][0])
        self.assertLess(texts.index('if hostile', kept_at), texts.index('aw_quicksave'))

    def test_the_rung_passes_with_the_caves_walked_and_fought(self):
        v, line = judge(self.run_caves())
        # since v0.0.75 played: the Restore Health bought in rung 20 carried, no kit
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 3 legs, 3 without a teleport',
                         '\n'.join(v.lines()))
        road = [d for s, r, ok, d in v.report if s == 'caves' and ok]
        self.assertTrue(road and road[0].endswith('fought on the walk: Ash Slave (reference 409988), Corprus Stalker '
                                                  '(reference 409992), Scamp (reference 409981)'), road)
        self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 3)
        self.assertEqual([lg['fights'] for lg in v.legs], [1, 1, 1])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        self.assertIn(('rattlekept', 9), rungs)

    def test_who_fights_him_from_out_of_his_reach_holds_no_walk_up(self):
        # a creature on another floor fights him all the way to the door and no fight gets at it: the walk is stopped for it
        # once, then waited for to its end, and the door is used (up to v0.0.78 the walk was stopped every 3 s until the
        # loop's 99 tries ran out)
        for ref in CAVE_DOORS:
            lines = self.run_caves(walled=(ref,), attacked=set(self.ATTACKED) - {ref}, hostile=())
            v, line = judge(lines)
            self.assertTrue(line.startswith('QUEST RESULT PASS: evidence steps 0 to 9 held; the road 3 legs, 3 without a '
                                            'teleport'), '\n'.join(v.lines()))
            self.assertEqual([lg['outcome'] for lg in v.legs], ['door used'] * 3)
            stops = [x for x in lines if x.startswith('goto: done: failed: interrupted: ') and 'by dbg goto stop' in x]
            self.assertEqual(len(stops), 1 + len(set(self.ATTACKED) - {ref}))

    def leg(self, lines, n):
        """What the run did in leg N of the caves: its completed commands, in their order."""
        at = [i for i, x in enumerate(lines) if 'echo ladder caves: leg ' in x and 'completed' in x] + [len(lines)]
        found = [re.search(r'completed in \S+ s: (?:try \d+/\d+: )?(dbg .*?) at quests/main/', x) for x in lines[at[n - 1]:at[n]]]
        return [m.group(1) for m in found if m]

    def test_a_waited_walks_end_is_no_arrival(self):
        """The one walk waited for ends blocked: the door is used from there, walked to once more by the use itself, and the
        leg counts by the map behind it. With a door that lets nobody through the same leg fails, its done line or not."""
        for ref, n in ((380133, 1), (380366, 2)):
            lines = self.run_caves(walled=(ref,), ends='failed', attacked=set(self.ATTACKED) - {ref}, hostile=())
            self.assertTrue(judge(lines)[1].startswith('QUEST RESULT PASS: '), judge(lines)[1])
            did = self.leg(lines, n)
            self.assertEqual(did.count('dbg goto ref %d walk path' % ref), 2)
            self.assertEqual(did.count('dbg fightallhostiles once'), 1)
            for ends in ('failed', 'reached'):
                lines = self.run_caves(walled=(ref,), ends=ends, attacked=set(self.ATTACKED) - {ref}, hostile=(), shut_at=(ref,))
                self.assertFails(lines, 2, 'caves', 'leg %d of 3' % n, 'until map %s tries 4' % CAVE_DOORS[ref][2])
                self.assertEqual(self.leg(lines, n).count('dbg interact ref %d walk path' % ref), 4)

    def test_a_waited_walk_that_never_ends_stops_the_run_by_name(self):
        lines = self.run_caves(walled=(380133,), ends='never', attacked=(), hostile=())
        self.assertFails(lines, 2, 'caves', 'leg 1 of 3', 'waitfor line "goto: done" timeout 600')
        self.assertEqual(self.leg(lines, 1).count('dbg fightallhostiles once'), 1)
        # and a fight whose end line never comes
        lines = self.run_caves(change={('dbg fightallhostiles once', 1): {'out': ['dbg fightallhostiles: enemy 1: Ash Slave '
                                                                                 '(reference 409988, creature), 410 units away']}})
        self.assertFails(lines, 2, 'caves', 'leg 1 of 3', 'waitfor line "killed, " timeout 300')

    def test_who_stops_him_to_talk_on_the_waited_walk_is_answered(self):
        """A person opens his window over the walk: Goodbye first, then the door's use, and the leg stands."""
        lines = self.run_caves(walled=(380133,), ends='greeted', attacked=(380366,), hostile=())
        self.assertTrue(judge(lines)[1].startswith('QUEST RESULT PASS: '), judge(lines)[1])
        did = self.leg(lines, 1)
        bye = did.index('dbg autodialogue guided goodbye')
        self.assertLess(did.index('dbg goto status'), bye)
        self.assertLess(bye, did.index('dbg interact ref 380133 walk path'))

    def test_a_kill_is_followed_by_the_walk_as_before(self):
        """One who falls in each fight: the walk is taken up again at once and looked at every three seconds, never waited
        for blindly, so the next one who attacks stops it as well."""
        lines = self.run_caves()
        for n in (1, 2, 3):
            did = self.leg(lines, n)
            self.assertFalse([x for x in lines if 'waitfor line "goto: done"' in x and 'completed' in x])
            if 'dbg goto stop' in did:
                a = did.index('dbg goto stop')
                self.assertEqual([x.split(' ref ')[0] for x in did[a:a + 4]],
                                 ['dbg goto stop', 'dbg fightallhostiles once', 'dbg goto', 'dbg goto status'])

    def test_no_kit_before_the_first_door_and_the_start_reads_agility(self):
        # the v0.0.75-dev2 run (2026-12-18) died in Marowak's Spine: two sleepers and an ash slave together, 31 of 64
        # blows knocking the character down, the ten potions drunk. Since v0.0.75 rung 20 buys the Ald-ruhn Temple
        # healers' Restore Health, Folvys Andalor's chest with the rest (it is on her page), and nothing is given
        # before the first door (thirty Standard up to v0.0.74); the start prints the Agility the knockdown rule weighs
        # each blow against.
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (CAVES + '.awdbg'))]
        self.assertFalse([x for x in texts if '->additem' in x])
        # the old kit segment, called by no rung, gives nothing either since slice 5: it only reads what is carried
        kit = ROOT / 'tests/macros/quests/main/seg_ilunibi_kit.awdbg'
        head = kit.read_text(encoding='utf-8')
        self.assertIn('#% shortcuts: none\n', head)
        self.assertIn('#% kind: full-gameplay\n', head)
        steps = [t for _, t in script_lines(kit)]
        self.assertFalse([t for t in steps if re.search(r'additem|dbg give', t, re.I)], steps)
        self.assertEqual([t for t in steps if t.startswith('player->')],
                         ['player->getitemcount p_restore_health_%s' % k for k in 'cbsq'])
        self.assertNotIn('quests/main/seg_ilunibi_kit', [t[5:].split()[0] for t in
                                                         (x for _, x in script_lines(ROOT / 'tests' / 'macros' /
                                                                                     (CAVES + '.awdbg')))
                                                         if t.startswith('call ')])
        give = texts.index('dbg goto ref 380133 walk path')
        self.assertLess(texts.index('player->GetAgility'), give)
        self.assertLess(texts.index('player->GetFatigue'), give)
        self.assertLess(texts.index('dbg autoheal 50 any'), texts.index('dbg goto ref 380133 walk path'))

    def test_a_door_the_walk_does_not_reach_fails_the_walk(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_caves(flown=(380366,)), 2, 'caves',
                         'interact: done: failed: not reached: reference 380366')

    def test_the_road_fails_when_none_of_the_caves_own_foes_is_fought(self):
        self.assertFails(self.run_caves(attacked=(), hostile=()), 2, 'caves', 'none of the place\'s 15 foes fought')
        # a creature of another place does not count
        self.assertFails(self.run_caves(foes=[(9001, 'Cliff Racer')] * 3), 2, 'caves', 'none of the place')

    def test_a_walk_that_never_ends_fails_its_leg(self):
        busy = {'out': ['goto: walking the path grid route, door_cavern_doors10 (door, reference 380133), 4 s since it '
                        'started (walk, path)']}
        self.assertFails(self.run_caves(change={('dbg goto status', k): busy for k in range(1, 100)}), 2, 'caves',
                         'leg 1 of 3', 'until line ": nothing runs" tries 99')

    def test_a_door_that_never_opens_fails_its_leg(self):
        self.assertFails(self.run_caves(shut_at=(380366,)), 2, 'caves', 'leg 2 of 3')


class GaresTests(unittest.TestCase):
    """Rung 22 as a waypoint entry (quests/main/from_souls_rattle_to_dagoth_gares): from the save souls_rattle, the walk
    on foot to Dagoth Gares until his script greets the player (a foe of the room fought on the way), his answers (40
    to 49), his death fought (his script: corprus, its box, 50), kept over dagoth_gares."""

    SAVED = {'map': 'ria8bd10187b', 'journal': dict(CavesTests.SAVED['journal']),
             'items': dict(CavesTests.SAVED['items'], gold_001=saved_gold(GARES))}

    def run_gares(self, **kw):
        kw.setdefault('talks', GARES_TALKS)
        return GaresRun(quest=GARES, total=GARES_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_caves_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(GARES)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'souls_rattle', 'from': CAVES})
        self.assertEqual(e['header']['saves'], ['dagoth_gares'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (GARES + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[GARES]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), GARES_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_souls_rattle.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_souls_rattle.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        # the walk is on foot, never the auto way (which teleports where it cannot go on); it fights back and is
        # taken up again only while the game is in play, and ends when his window opens
        walk = 'dbg goto ref %d walk path' % GARES_REF
        at = [i for i, t in enumerate(texts) if t == walk]
        self.assertEqual(len(at), 2)
        self.assertEqual(texts[at[0] + 1:at[1] + 4],
                         ['until screen dialogue tries 99', 'if hostile', 'dbg goto stop', 'dbg fightallhostiles once',
                          'waitfor line "killed, " timeout 300', 'if screen game', walk, 'end', 'end', 'sleep 2'])
        self.assertFalse([t for t in texts if re.match(r'^dbg (goto|interact)\b.*\s(tp|auto)\b', t)])
        # his window is the run's next step, no handler's (a fight it opens over holds for the keys and ends with its
        # summary line, which the waiting step reads: a handler's lines are not its); his death's box is answered
        handlers = {t.split()[1]: t.split()[3] for _, t in steps if t.startswith('on ')}
        self.assertNotIn('dialogue', handlers)
        self.assertEqual(handlers['messagebox'], 'quests/main/seg_box_ok')
        # the topics in the order of their indexes, our enemy by its link in the answer before it
        asked = answers_asked(texts)
        self.assertEqual(asked, ['topic:dagoth_ur', 'topic:sixth_house', 'topic:sixth_house_servants',
                                 'link:our_enemy', 'topic:ilunibi_shrine', "topic:lord's_friendship", 'choice:1',
                                 'goodbye'])
        # the save is made with no one fighting the player
        kept_at = texts.index([t for t in texts if t.startswith('echo ladder garekept:')][0])
        self.assertLess(texts.index('if hostile', kept_at), texts.index('aw_quicksave'))

    def test_the_rung_passes_with_his_greeting_his_answers_and_his_death(self):
        v, line = judge(self.run_gares())
        self.assertEqual(line, 'QUEST RESULT PASS: evidence steps 0 to 9 held; the road 0 legs, 0 without a teleport',
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('gares', rung), rungs)
        for stage in ('house', 'servants', 'enemy', 'shrine', 'friendship'):
            for rung in range(3, 9):
                self.assertIn((stage, rung), rungs)
        for rung in (1, 2, 6, 7, 8):
            self.assertIn(('slay', rung), rungs)
        self.assertNotIn(('slay', 3), rungs)
        self.assertIn(('garekept', 9), rungs)
        said = {(s, r): d for s, r, ok, d in v.report if ok}
        self.assertIn('fought on the walk: Dreamer (reference 380664)', said[('gares', 2)])
        self.assertIn("ForceGreeting from script CorprusOnPC on reference 470765", said[('gares', 3)])
        self.assertIn('killed after 88.0 s', said[('slay', 2)])
        self.assertIn('corprus given', said[('slay', 6)])

    def test_a_walk_with_no_one_in_the_way_passes_too(self):
        v, line = judge(self.run_gares(ambush=None))
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), line)
        self.assertIn('no one fought the player on the walk', {(s, r): d for s, r, ok, d in v.report if ok}[
            ('gares', 2)])

    def test_no_window_from_his_script_fails_rung_3(self):
        self.assertFails(self.run_gares(greets=False), 3, 'gares', 'until screen dialogue tries 99',
                         "no window from dagoth gares's script")

    def test_a_walk_that_ended_short_of_him_fails_rung_2(self):
        out = ['goto: start: creature dagoth gares, reference %d, base, map ria8bd10187b (Interior) at 4159 4787 '
               '12224; by walk over the path grid' % GARES_REF,
               'goto: done: failed: no route: dagoth gares no path grid route from here; at %s; waypoint-assisted; '
               'route none' % RATTLE_PLACE]
        lines = self.run_gares(greets=False, change={('dbg goto ref %d walk path' % GARES_REF, 2): {'out': out}})
        self.assertFails(lines, 2, 'gares', 'until screen dialogue tries 99', 'the last walk, short of him')

    def test_a_window_someone_else_opened_fails_rung_3(self):
        self.assertFails(self.run_gares(by="the player's activation"), 3, 'gares',
                         'no Event line "Dialogue opened (by a script\'s ForceGreeting from script CorprusOnPC')

    def test_a_walk_that_teleported_fails_rung_2(self):
        out = ['goto: start: creature dagoth gares, reference %d, base, map ria8bd10187b (Interior) at 4159 4787 '
               '12224; by walk over the path grid' % GARES_REF,
               'Event: Dialogue opened (by %s; speaker: Dagoth Gares, reference %d; greeting: INFO entry 5100, topic '
               'Greeting 1; at %s)' % (GARES_FORCED, GARES_REF, RATTLE_PLACE),
               'goto: done: reached: dagoth gares faced, 40 from the eye (use reach 48); at %s; teleport-assisted; '
               'route teleport fallback (the walk stopped 30 from it)' % RATTLE_PLACE]
        lines = self.run_gares(change={('dbg goto ref %d walk path' % GARES_REF, 2): {'out': out}})
        self.assertFails(lines, 2, 'gares', 'teleported where the walk is played')

    def test_an_answer_that_sets_nothing_fails_rung_7(self):
        talks = GARES_TALKS[:4] + (('Ilunibi shrine', 5105, []),) + GARES_TALKS[5:]
        self.assertFails(self.run_gares(talks=talks), 7, 'shrine', 'waitfor journal A2_2_6thHouse = 48')

    def test_a_fight_that_does_not_kill_him_fails_rung_2_of_the_slay(self):
        self.assertFails(self.run_gares(slain=False), 2, 'slay', 'stopped at the limit')

    def test_the_fight_is_played_in_turns_until_he_is_dead(self):
        # the v0.0.75-dev2 runs (2026-12-18): dbg npcattack gave him up 9 s in, the player knocked down; and once he
        # was killed, the command's end lines came while his death box's handler ran, so a wait for them ran out. The
        # fight is started again every 10 s while he lives, the loop's end reads his death (a state, not a line), and
        # the last result line decides the stage
        texts = [t for _, t in chain_lines(ROOT / 'tests' / 'macros' / (GARES + '.awdbg'))]
        i = texts.index('dbg npcattack %d noloot limit 600' % GARES_REF)
        self.assertEqual(texts[i - 1:i + 3], ['until dead "dagoth gares" tries 60', texts[i], 'sleep 10', 'end'])
        self.assertFalse([t for t in texts if t.startswith('waitfor line "dbg npcattack')])
        lines = self.run_gares(knocked=2)
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT PASS: '), '\n'.join(v.lines()))
        self.assertIn('killed after 88.0 s', {(s, r): d for s, r, ok, d in v.report if ok}[('slay', 2)])
        # the kill's end lines inside the handler's run, before the waiting sleep resumes
        ok = [k for k, x in enumerate(lines) if x.startswith('dbg npcattack: OK: ')]
        self.assertEqual(len(ok), 1)
        self.assertTrue(lines[ok[0] - 1].startswith('dbg npcattack: waiting for the game to have the keys'))
        handled = max(k for k, x in enumerate(lines[:ok[0]]) if 'event messagebox: handler' in x)
        self.assertTrue(lines[ok[0] + 2].startswith('batch q1.on-messagebox-') and ' done: ' in lines[ok[0] + 2])
        self.assertTrue(lines[ok[0] + 3].startswith('batch q1 resume step ') and 'sleep 10' in lines[ok[0] + 3])
        self.assertLess(handled, ok[0])
        # given up on every turn: the loop runs out, and the slay fails at its fight with the last result line
        self.assertFails(self.run_gares(knocked=60), 2, 'slay', 'the attack button gave no swing')

    def test_his_death_without_corprus_fails_rung_6(self):
        death = [t for t in GARES_DEATH if not t.startswith('Event: Spell added')]
        self.assertFails(self.run_gares(death=death), 6, 'slay', 'no Event line for corprus given')

    def test_the_quest_not_read_finished_after_the_load_fails_rung_9(self):
        lines = self.run_gares(change={('dbg quest A2_2_6thHouse', 1): {'out': [
            'Sixth House Base (A2_2_6thHouse): stage 50 now, active; 6 stages']}})
        self.assertFails(lines, 9, 'garekept', 'waitfor line "stage 50 now, finished"')


class CorprusOrdersTests(unittest.TestCase):
    """Rung 23 as a waypoint entry (quests/main/from_dagoth_gares_to_corprus_orders): from the save dagoth_gares, the
    road to Caius (declared), his orders and two Continues (1: the promotion, the artifact, the gold, the potions),
    Tel Fyr (5), kept over corprus_orders."""

    SAVED = {'map': 'ria8bd10187b', 'journal': dict(GaresTests.SAVED['journal'], A2_2_6thHouse=50),
             'items': dict(GaresTests.SAVED['items'], gold_001=saved_gold(CURE))}

    def run_cure(self, **kw):
        kw.setdefault('talks', CURE_TALKS)
        return ZainsubaniRun(quest=CURE, total=CURE_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_gares_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(CURE)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'dagoth_gares', 'from': GARES})
        self.assertEqual(e['header']['saves'], ['corprus_orders'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CURE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CURE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CURE_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_dagoth_gares.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_dagoth_gares.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # orders by the link in his greeting and its two Continues (each the window's one button), then Tel Fyr by
        # its link in that answer, in the one conversation
        texts = [t for _, t in steps]
        asked = answers_asked(texts)
        # (the three rides of the way back ask their Travel rows first, each in its caravaner's or shipmaster's window)
        self.assertEqual(asked, ['service:travel'] * 3 + ['link:orders', 'choice:1', 'choice:1', 'link:tel_fyr', 'goodbye'])
        self.assertEqual(texts.count('dbg interact ref 67647 walk path'), 1)

    def test_the_rung_passes(self):
        v, line = judge(self.run_cure())
        self.assertEqual(line, CURE_PASS,
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('traveler', rung), rungs)
        for rung in range(3, 9):
            self.assertIn(('telfyr', rung), rungs)
        self.assertIn(('curekept', 9), rungs)
        said = {(s, r): d for s, r, ok, d in v.report if ok}
        self.assertIn('the promotion to Traveller', said[('traveler', 6)])

    def test_the_way_back_to_caius_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: up through the caves of Ilunibi and out, over the shallows to Gnaar Mok's
        # dock, the ship to Khuul, the striders to Ald-ruhn and Balmora (each with the gold read before and after),
        # Caius's door and Caius; up to v0.0.74 one teleported leg
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (CURE + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'waitfor map ', 'dbg travel ride'))]
        self.assertEqual(way[:20], [
            'dbg interact ref 380679 walk path', 'waitfor map rief86434024 timeout 300',
            'dbg interact ref 379828 walk path', 'waitfor map rif29f92c26d timeout 300',
            'dbg interact ref 380376 walk path', 'waitfor map rie27652d0e2 timeout 300',
            'dbg interact ref 380125 walk path', 'waitfor map vf0234 timeout 300',
            'dbg interact ref 270750 walk path', 'dbg travel ride khuul', 'waitfor map vf0271 timeout 300',
            'dbg interact ref 470783 walk path', 'dbg travel ride ald-ruhn', 'waitfor map vf0801 timeout 300',
            'dbg interact ref 8161 walk path', 'dbg travel ride balmora', 'waitfor map balmora timeout 300',
            'dbg interact ref 32637 walk path', 'waitfor map bmcaius timeout 300', 'dbg interact ref 67647 walk path'])
        self.assertIn('dbg goto ref 270750 run path', texts)

    def test_the_run_over_the_shallows_runs_its_points_first(self):
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 (since v0.0.75-dev12): by the engine's own route rules (tools/walk_route.py
        # engine_route) the run from Ilunibi's door out at Khartag Point (cell -9,4) to Gnaar Mok's dock (cell -8,3) went
        # to a path grid 8300 units off its start where the line is 13039; it runs the points tools/walk_route.py planned
        # on the v0.0.75-dev11 hull (swum where no bridge or dock crosses the water) first, after the leg's marker and
        # log, then the shipmaster by the run key
        points = leg_points(CURE, 'caveout', 5)
        self.assertGreaterEqual(len(points), 3)
        heads = (ROOT / 'tests/macros' / (CURE + '.awdbg')).read_text(encoding='utf-8')
        for x in points:
            self.assertTrue(POINT.match(x) and x.endswith(' run path'), x)
            self.assertIn(' global %s %s %s\n' % tuple(x.split()[3:6]), heads, x)
            self.assertIn(tuple(int(v) // 8192 for v in x.split()[3:5]),
                          [(cx, cy) for cx in (-9, -8) for cy in (3, 4)], x)
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (CURE + '.awdbg'))]
        at = texts.index('echo ladder caveout: leg 5 of 5, over the shallows to Gnaar Mok\'s dock and its shipmaster '
                         'Valveli Arelas, reference 270750, cell -8,3')
        self.assertEqual(texts[at + 1], 'dbg logtofile r23-caveout-leg5')
        b = texts.index('dbg goto ref 270750 run path', at)
        self.assertEqual([x for x in texts[at + 2:b] if x.startswith(('dbg goto ', 'dbg interact '))], points)
        self.assertEqual(texts[b - 5:b + 5], [
            'until line "goto: done: reached" tries 4', 'if hostile', 'dbg fightallhostiles once',
            'waitfor line "killed, " timeout 300', 'end', 'dbg goto ref 270750 run path',
            'waitfor line "goto: done" timeout 1800', 'end', 'dbg screenshot arrived', 'assert health > 0'])

    def test_orders_without_the_artifact_fails_rung_6(self):
        talks = CURE_TALKS[:2] + (('orders', 5203, [t for t in CURE_TALKS[2][2] if 'misc_dwrv_artifact50' not in t]),) \
            + CURE_TALKS[3:]
        self.assertFails(self.run_cure(talks=talks), 6, 'traveler', 'no Event line for the Dwemer artifact')

    def test_tel_fyr_without_its_index_fails_rung_7(self):
        # INFO 684126774112120405 (A2_3_CorprusCure 5 or more): the directions again, ShowMap only
        talks = CURE_TALKS[:3] + (('Tel Fyr', 5205, []),) + CURE_TALKS[4:]
        self.assertFails(self.run_cure(talks=talks), 7, 'telfyr', 'waitfor journal A2_3_CorprusCure = 5')

    def test_the_quest_not_read_active_after_the_load_fails_rung_9(self):
        lines = self.run_cure(change={('dbg quest A2_3_CorprusCure', 1): {'out': [
            'Corprus Cure (A2_3_CorprusCure): stage 5 now, finished; 16 stages']}})
        self.assertFails(lines, 9, 'curekept', 'waitfor line "stage 5 now, active"')


class DivaythFyrTests(unittest.TestCase):
    """Rung 24 as a waypoint entry (quests/main/from_corprus_orders_to_divayth_fyr): from the save corprus_orders, the
    road to the Hall of Fyr (declared), the artifact given (15), corprus disease (20), the potion offered (25), kept
    over divayth_fyr."""

    SAVED = {'map': 'bmcaius', 'journal': dict(CorprusOrdersTests.SAVED['journal'], A2_3_CorprusCure=5),
             'items': dict(CorprusOrdersTests.SAVED['items'], gold_001=saved_gold(FYR), misc_dwrv_artifact50=1,
                           p_levitation_q=3)}

    def run_fyr(self, **kw):
        kw.setdefault('talks', FYR_TALKS)
        return ZainsubaniRun(quest=FYR, total=FYR_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_orders_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(FYR)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'corprus_orders', 'from': CURE})
        self.assertEqual(e['header']['saves'], ['divayth_fyr'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (FYR + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[FYR]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), FYR_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_corprus_orders.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_corprus_orders.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # the greeting's offer is answered first (no topic before it), then corprus disease from the list, then the
        # prophecies explained and its Continue; the Corprusarium's inmates are never fought here (no fight step
        # after the arrival)
        texts = [t for _, t in steps]
        asked = answers_asked(texts)
        self.assertEqual(asked, ['service:travel', 'choice:1', 'topic:corprus_disease', 'choice:1', 'choice:1',
                                 'goodbye'])
        # no fight in the Hall of Fyr once the flight is up at Divayth Fyr
        arrived = texts.index('dbg screenshot fly-divayth-arrived')
        self.assertFalse([t for t in texts[arrived:] if t.startswith('dbg fight')])

    def test_the_rung_passes(self):
        v, line = judge(self.run_fyr())
        self.assertEqual(line, FYR_PASS,
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('gift', rung), rungs)
        for stage in ('corprus', 'offer'):
            for rung in range(3, 9):
                self.assertIn((stage, rung), rungs)
        self.assertIn(('fyrkept', 9), rungs)

    def test_the_way_to_tel_fyr_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: Caius's door, the Mages Guild and its guide to Sadrith Mora (the gold read
        # before and after), out of Wolverine Hall, the swim to Tel Fyr's door, the Onyx Hall's door, one of Caius's
        # Levitation potions drunk and the flight up to Divayth Fyr; up to v0.0.74 one teleported leg
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (FYR + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'waitfor map ', 'dbg travel ride', 'aw_inventory',
                                                'dbg goto ref 102895', 'dbg goto ref 370589'))]
        self.assertEqual(way[:19], [
            'dbg interact ref 57327 walk path', 'waitfor map balmora timeout 300',
            'dbg interact ref 41147 walk path', 'waitfor map bmmages timeout 300',
            'dbg interact ref 67615 walk path', 'dbg travel ride sadrith mora wolverine hall mages guild',
            'waitfor map rib0a7ba650e timeout 300',
            'dbg interact ref 369092 walk path', 'waitfor map ri1fde52a8fa timeout 300',
            'dbg interact ref 361236 walk path', 'waitfor map ri3b3af8cbbc timeout 300',
            'dbg interact ref 479561 walk path', 'waitfor map vf2380 timeout 300',
            'dbg goto ref 102895 run path', 'dbg goto ref 102895 walk path', 'dbg goto ref 102895 walk path',
            'dbg goto ref 102895 walk path', 'dbg interact ref 102895 walk path', 'waitfor map rie868f5df61 timeout 300'])
        fly = texts.index('dbg goto ref %d fly' % FYR_REF)
        drink = texts.index('dbg inventory use p_levitation_q')
        self.assertEqual(texts[drink + 1], 'waitfor line \"inventory: use: done: 1 p_levitation_q \" timeout 10')
        self.assertLess(drink, fly)
        self.assertLess(texts.index('dbg interact ref 370835 walk path'), fly)

    def test_wolverine_hall_is_left_by_the_land(self):
        # GOTO-POINT-COUNTED-WHILE-BLOCKED-75, WOLVERINE-STAIRS-FOOT-SOLID-75 (since v0.0.75-dev13): out of Wolverine
        # Hall by the door into its Imperial Shrine and the shrine's door out onto the walls, then the points planned on
        # the v0.0.75-dev11 hull down the wall stairs, through the yard and over the bridge (the original's path grid
        # of cell 18,3, its points 56 to 28), down the shore east of the fort into the bay and the swim to Tel Fyr's
        # door. Up to then the rung went out by the hall's ground door (361222) onto the dock's stairs and dropped off
        # the dock by a point line without "path"; the dock is a dead end from the water, and no line of the rung
        # names that door or walks those stairs any more
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (FYR + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'\b(361222|47977)\b', x)], [])
        self.assertEqual([x for x in texts if POINT.match(x) and not x.endswith(' path')], [])
        shrine, out = texts.index('waitfor map ri3b3af8cbbc timeout 300'), texts.index('waitfor map vf2380 timeout 300')
        self.assertLess(texts.index('dbg interact ref 361236 walk path'), shrine)
        self.assertLess(shrine, texts.index('dbg interact ref 479561 walk path'))
        self.assertLess(texts.index('dbg interact ref 479561 walk path'), out)
        tel = texts.index('dbg goto ref 102895 run path')
        way = [x for x in texts[out:tel] if POINT.match(x)]
        self.assertEqual(way[:12], ['dbg goto point %d %d %d run path' % p for p in (
            (148592, 28464, 1278), (148304, 28464, 1108), (148272, 28496, 1108), (148272, 28592, 1108),
            (148336, 28656, 1106), (148528, 28688, 1019), (149008, 28720, 738), (149136, 28848, 711),
            (149168, 29424, 646), (149328, 29776, 645), (149360, 29808, 645), (150992, 29808, 627))])
        self.assertEqual(way[12:20], ['dbg goto point %d %d %d run path' % p for p in (
            (151632, 29776, 551), (151664, 29744, 549), (151664, 29520, 524), (151632, 29264, 491),
            (151600, 29104, 462), (151568, 29072, 434), (151536, 28656, 196), (151440, 28464, 43))])
        self.assertEqual(len(way), 58)
        self.assertTrue(all(x.endswith(' run path') for x in way), way)
        self.assertEqual(way[-1], 'dbg goto point 127376 14992 102 run path')
        for stair in ((149279, 27532, 491), (149620, 27520, 338), (149637, 27309, 338), (149332, 27306, 233),
                      (149024, 27296, 73), (149024, 27064, 41)):
            self.assertNotIn('dbg goto point %d %d %d run path' % stair, texts)
        # the doors' place rows, the arrival on the walls (map, cell, XYZ, facing) and the reason at the place
        source = (ROOT / 'tests' / 'macros' / (FYR + '.awdbg')).read_text(encoding='utf-8')
        for row in ('#% place: map ri1fde52a8fa interior base cell "Sadrith Mora, Wolverine Hall" local 640.0 1056.0 '
                    '3568.0 ref 361236 object in_impsmall_loaddoor_01',
                    '#% place: map ri3b3af8cbbc interior base cell "Sadrith Mora, Wolverine Hall: Imperial Shrine" '
                    'local 14.9 -9.2 0.0 ref 479561 object in_impsmall_door_01',
                    '#% place: map vf2380 exterior base cell "18,3" region "Azura\'s Coast Region" global 148896.0 '
                    '28512.0 1472.0 facing 0 tilt 0'):
            self.assertIn(row, source)
        self.assertIn('# GOTO-POINT-COUNTED-WHILE-BLOCKED-75, WOLVERINE-STAIRS-FOOT-SOLID-75 (since v0.0.75-dev13): '
                      'Wolverine Hall is left\n# by the land, the way rung 27 comes back to it.', source)
        self.assertIn('fSwimHeightScale 0.9', source)
        # the model walks them as the engine does: out of the shrine onto the walls, then the first point on the walls
        # over the path grid
        lines = self.run_fyr()
        # the arrival as the engine prints an exterior place (aw_interact.c place_words: the local numbers always, never
        # "local unknown", the form this line read up to the dev12 line): the master's 148896 28512 1472 over 4 less
        # map vf2380's origin 37888 7168 0, turned 0 (north). On the merged line 5a91bcfd0 it failed when rung 63's
        # module, loaded first, had set its own row for this door (facing S); the row is one now, in
        # tests/quest_ladder_data.py (GOTO-POINT-COUNTED-WHILE-BLOCKED-75, test_quest_ladder_telvanni.DoorRowsTests)
        self.assertTrue([x for x in lines if x.startswith('interact: done: door used: in_impsmall_door_01 (reference '
                                                          "479561); at map vf2380, Exterior, cell 18,3 (Azura's Coast "
                                                          'Region), local -664 -40 368, global 148896 28512 1472, '
                                                          'facing N; ')], lines)
        self.assertIn('goto: start: point 148592 28464 1278, Exterior, global units; by run over the path grid', lines)

    def test_the_flight_is_played_by_the_potion(self):
        lines = self.run_fyr()
        v, line = judge(lines)
        road = [d for s, r, ok, d in v.report if s == 'fyrroad']
        self.assertTrue(road and '7 legs' in road[0], road)
        self.assertIn('Event: Item removed (id: p_levitation_q, count 1, now 2)', lines)
        # without a potion carried the flight is refused and the road fails by its leg, never a teleport
        lines = self.run_fyr(change={('dbg inventory use p_levitation_q', 1): {'out': [
            'Diagnostic use refused: not carried.']}})
        v, line = judge(lines)
        self.assertTrue(line.startswith('QUEST RESULT FAIL'), line)

    def test_the_artifact_only_shown_fails_rung_6_of_the_gift(self):
        # Choice 2 answered by mistake: INFO 1713964751441821381 (Journal 10, the artifact kept)
        talks = (('Greeting 1', 5305, a2_3(10, 'I showed Divayth Fyr the artifact.')),) + FYR_TALKS[1:]
        self.assertFails(self.run_fyr(talks=talks), 6, 'gift', 'no Event line for the artifact given')

    def test_the_continue_not_answered_fails_rung_7_of_the_offer(self):
        talks = FYR_TALKS[:3] + (('corprus disease', 5304, []),) + FYR_TALKS[4:]
        self.assertFails(self.run_fyr(talks=talks), 7, 'offer', 'waitfor journal A2_3_CorprusCure = 25')

    def test_the_quest_not_read_active_after_the_load_fails_rung_9(self):
        lines = self.run_fyr(change={('dbg quest A2_3_CorprusCure', 1): {'out': [
            'Corprus Cure (A2_3_CorprusCure): stage 25 now, finished; 16 stages']}})
        self.assertFails(lines, 9, 'fyrkept', 'waitfor line "stage 25 now, active"')


class YagrumTests(unittest.TestCase):
    """Rung 25 as a waypoint entry (quests/main/from_divayth_fyr_to_yagrum_boots): from the save divayth_fyr, down to
    the Corprusarium (the first door by the declared teleport), Vistha-Kai's warning (A2_3_Corprus_Vistha 1), the
    Bowels and Yagrum Bagarn's boots (40), no inmate fought, kept over yagrum_boots."""

    SAVED = {'map': 'ri7f818982ea', 'journal': dict(DivaythFyrTests.SAVED['journal'], A2_3_CorprusCure=25),
             'items': dict(DivaythFyrTests.SAVED['items'], gold_001=saved_gold(YAGRUM), misc_dwrv_artifact50=0, p_levitation_q=2)}

    def run_yagrum(self, **kw):
        kw.setdefault('talks', YAGRUM_TALKS)
        return YagrumRun(quest=YAGRUM, total=YAGRUM_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_divayth_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(YAGRUM)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'divayth_fyr', 'from': FYR})
        self.assertEqual(e['header']['saves'], ['yagrum_boots'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (YAGRUM + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[YAGRUM]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), YAGRUM_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_divayth_fyr.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_divayth_fyr.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        # nothing is fought anywhere in the run (the inmates are spared), and the walk to Yagrum Bagarn never takes
        # the teleport
        texts = [t for _, t in steps]
        self.assertFalse([t for t in texts if t.startswith(('dbg fight', 'dbg npcattack', 'if hostile'))])
        self.assertIn('dbg goto ref %d walk path' % YAGRUM_REF, texts)
        self.assertNotIn('dbg goto ref %d auto path' % YAGRUM_REF, texts)
        legs = [re.match(r'^echo ladder (tower|bowels): leg (\d) of 2', t) for t in texts]
        self.assertEqual([(m.group(1), int(m.group(2))) for m in legs if m],
                         [('tower', 1), ('tower', 2), ('bowels', 1), ('bowels', 2)])

    def test_the_rung_passes_with_the_first_door_flown_down_to(self):
        lines = self.run_yagrum()
        v, line = judge(lines)
        self.assertEqual(line, YAGRUM_PASS, '\n'.join(v.lines()))
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the second of Caius's potions drunk, then the flight down to the door
        self.assertIn('Event: Item removed (id: p_levitation_q, count 1, now 1)', lines)
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (YAGRUM + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x)], [])
        self.assertLess(texts.index('dbg goto ref 370712 fly'), texts.index('dbg interact ref 370712 walk path'))
        road = [d for s, r, ok, d in v.report if s in ('tower', 'bowels') and r == 2 and ok is not False]
        self.assertEqual(len(road), 2)
        for d in road:
            self.assertIn('no fight, none of the place\'s 10 spared actors dead', d)
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(3, 9):
            self.assertIn(('vistha', rung), rungs)
        for rung in range(1, 9):
            self.assertIn(('yagrum', rung), rungs)
        self.assertIn(('bootskept', 9), rungs)

    def test_an_inmate_dead_on_the_way_fails_the_road(self):
        died = {160501: ['Event: Death (id: corprus_stalker_fyr01, reference 386681)']}
        self.assertFails(self.run_yagrum(died_at=died), 2, 'bowels',
                         'killed on the road where they are spared: corprus_stalker_fyr01 (reference 386681)')

    def test_a_walked_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_yagrum(flown=(370825,)), 2, 'tower',
                         'interact: done: failed: not reached: reference 370825')

    def test_the_boots_not_given_fails_rung_6(self):
        talks = YAGRUM_TALKS[:1] + (('Dwemer boots', 5401, a2_3(40, 'Yagrum Bagarn spoke of the boots.')),) + \
            YAGRUM_TALKS[2:]
        self.assertFails(self.run_yagrum(talks=talks), 6, 'yagrum', 'assert item dwemer_boots of flying = 1')


class CorprusCuredTests(unittest.TestCase):
    """Rung 26 as a waypoint entry (quests/main/from_yagrum_boots_to_corprus_cured): from the save yagrum_boots, back
    up through the Corprusarium's three doors, walked, no inmate fought, Divayth Fyr reached on his upper floor by the
    declared teleport, the boots given and his potion taken (A2_3_CorprusCure 50), kept over corprus_cured."""

    SAVED = {'map': 'ri058151e676',
             'journal': dict(YagrumTests.SAVED['journal'], A2_3_CorprusCure=40, A2_3_Corprus_Vistha=1),
             'items': dict(YagrumTests.SAVED['items'], gold_001=saved_gold(CURED), p_levitation_q=1, **{'dwemer_boots of flying': 1})}

    def run_cured(self, **kw):
        kw.setdefault('talks', CURED_TALKS)
        return CuredRun(quest=CURED, total=CURED_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_yagrum_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(CURED)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'yagrum_boots', 'from': YAGRUM})
        self.assertEqual(e['header']['saves'], ['corprus_cured'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (CURED + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[CURED]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), CURED_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_yagrum_boots.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_yagrum_boots.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        texts = [t for _, t in steps]
        self.assertFalse([t for t in texts if t.startswith(('dbg fight', 'dbg npcattack', 'if hostile'))])
        legs = [re.match(r'^echo ladder (climb|upstairs): leg (\d) of (\d)', t) for t in texts]
        self.assertEqual([(m.group(1), int(m.group(2)), int(m.group(3))) for m in legs if m],
                         [('climb', 1, 3), ('climb', 2, 3), ('climb', 3, 3), ('upstairs', 1, 1)])
        asked = answers_asked(texts)
        self.assertEqual(asked, ['topic:potion', 'choice:1', 'choice:1', 'choice:1', 'goodbye'])

    def test_the_rung_passes_with_the_upper_floor_flown_up_to(self):
        lines = self.run_cured()
        v, line = judge(lines)
        self.assertEqual(line, CURED_PASS, '\n'.join(v.lines()))
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the last of Caius's potions drunk, then the flight up to Divayth Fyr
        self.assertIn('Event: Item removed (id: p_levitation_q, count 1, now 0)', lines)
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (CURED + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto)\b', x)], [])
        self.assertIn('dbg goto ref %d fly' % FYR_REF, texts)
        climb = [d for s, r, ok, d in v.report if s == 'climb' and r == 2 and ok]
        self.assertEqual(len(climb), 1)
        self.assertIn('no fight, none of the place\'s 10 spared actors dead', climb[0])
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('potion', rung), rungs)
        self.assertIn(('curedkept', 9), rungs)

    def test_a_climb_door_the_walk_does_not_reach_fails_the_road(self):
        # a walk never takes the teleport (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): where it stops, the leg fails there by name
        self.assertFails(self.run_cured(flown=(103071,)), 2, 'climb',
                         'interact: done: failed: not reached: reference 103071')

    def test_an_inmate_dead_on_the_climb_fails_the_road(self):
        died = {234571: ['Event: Death (id: corprus_lame_fyr04, reference 386682)']}
        self.assertFails(self.run_cured(died_at=died), 2, 'climb',
                         'killed on the road where they are spared: corprus_lame_fyr04 (reference 386682)')

    def test_the_cure_without_its_spells_fails_rung_6(self):
        talks = CURED_TALKS[:3] + (('potion', 5504, a2_3(50, 'Divayth Fyr gave me the potion.')),) + CURED_TALKS[4:]
        self.assertFails(self.run_cured(talks=talks), 6, 'potion', 'corprus immunity')

    def test_the_quest_not_finished_after_the_load_fails_rung_9(self):
        lines = self.run_cured(change={('dbg quest A2_3_CorprusCure', 1): {'out': [
            'Corprus Cure (A2_3_CorprusCure): stage 50 now, active; 16 stages']}})
        self.assertFails(lines, 9, 'curedkept', 'waitfor line "stage 50 now, finished"')

    def test_caiuss_potions_still_carried_fail_the_kept_save(self):
        # LADDER-START-SAVE-FROM-SHORTCUT-CHAIN-76: the played route drinks Caius's three Quality Levitation potions at
        # rungs 24, 25 and 26; a yagrum_boots save that still carries all three (a chain whose flights at rungs 24 and
        # 25 were the teleport fallback) leaves two after this rung's flight, and the save corprus_cured is refused
        # where it is written, not at rung 28's start
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], p_levitation_q=3))
        lines = CuredRun(quest=CURED, total=CURED_STEPS, saved=saved, talks=CURED_TALKS).log()
        self.assertIn('Event: Item removed (id: p_levitation_q, count 1, now 2)', lines)
        self.assertFails(lines, 9, 'curedkept', 'step failed: assert item p_levitation_q = 0')

    def test_the_kept_save_counts_caiuss_potions(self):
        # LADDER-START-SAVE-FROM-SHORTCUT-CHAIN-76: the kept save of rung 26 reads the count rung 28's start reads
        kept = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_corprus_cured.awdbg')]
        self.assertIn('assert item p_levitation_q = 0', kept)
        self.assertLess(kept.index('call mechanics/saves/console_quickload'), kept.index('assert item p_levitation_q = 0'))


class CaiusRecalledTests(unittest.TestCase):
    """Rung 27 as a waypoint entry (quests/main/from_corprus_cured_to_caius_recalled): from the save corprus_cured,
    back to Caius in Balmora (the declared teleport), the promotion to Operative and his gifts (A2_4_MiloCaiusGone 5),
    his last orders (A2_4_MiloGone 1, the rank raised), kept over caius_recalled."""

    SAVED = {'map': 'ri7f818982ea',
             'journal': dict(CorprusCuredTests.SAVED['journal'], A2_3_CorprusCure=50),
             'items': dict(CorprusCuredTests.SAVED['items'], p_levitation_q=0,
                           **{'dwemer_boots of flying': 0, 'gold_001': saved_gold(RECALLED)})}

    def run_recalled(self, **kw):
        kw.setdefault('talks', RECALLED_TALKS)
        return ZainsubaniRun(quest=RECALLED, total=RECALLED_STEPS, saved=self.SAVED, **kw).log()

    assertFails = LadderTests.assertFails

    def test_the_waypoint_starts_where_the_cure_rung_leaves_it(self):
        sys.path.insert(0, str(ROOT / 'tools'))
        import macro_library as ml
        e = ml.Library(ROOT).get(RECALLED)
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'corprus_cured', 'from': CURED})
        self.assertEqual(e['header']['saves'], ['caius_recalled'])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (RECALLED + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[RECALLED]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), RECALLED_STEPS)
        kept = {t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_kept_corprus_cured.awdbg')
                if t.startswith(('assert map', 'assert journal', 'assert item'))}
        start = [t for _, t in script_lines(ROOT / 'tests/macros/quests/main/seg_from_corprus_cured.awdbg')
                 if t.startswith(('assert map', 'assert journal', 'assert item'))]
        self.assertTrue(start and set(start) <= kept, set(start) - kept)
        asked = answers_asked([t for _, t in steps])
        # (the guild guide's Travel row first, in her own window)
        self.assertEqual(asked, ['service:travel', 'link:promoted_to_operative', 'topic:orders', 'goodbye'])

    def test_caiuss_potions_still_carried_fail_the_kept_save(self):
        # QUEST-VERDICT-POTIONS-ASSUME-EMPTY-75: the played route drinks Caius's three Quality Levitation potions at
        # rungs 24, 25 and 26; a save that still carries them (the v0.0.75-dev2 chain, Tel Fyr by the teleport
        # fallback) is refused where it is written, not two rungs later
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], p_levitation_q=3))
        lines = ZainsubaniRun(quest=RECALLED, total=RECALLED_STEPS, saved=saved, talks=RECALLED_TALKS).log()
        self.assertFails(lines, 9, 'recalledkept', 'step failed: assert item p_levitation_q = 0')

    def test_the_rung_passes(self):
        v, line = judge(self.run_recalled())
        self.assertEqual(line, RECALLED_PASS,
                         '\n'.join(v.lines()))
        rungs = {(s, r) for s, r, ok, _ in v.report if ok}
        for rung in range(1, 9):
            self.assertIn(('operative', rung), rungs)
        for rung in range(3, 9):
            self.assertIn(('recalled', rung), rungs)
        self.assertIn(('recalledkept', 9), rungs)

    def test_the_way_back_to_caius_is_played(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the drop from Divayth Fyr's floor to the door, out of the tower, the swim to
        # Wolverine Hall, its guild guide to Balmora (the gold read before and after), out of the guild and to Caius;
        # up to v0.0.74 one teleported leg
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (RECALLED + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto|fly)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1', 'aw_inventory'))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'waitfor map ', 'dbg travel ride'))]
        self.assertEqual(way[:18], [
            'dbg interact ref 370712 walk path', 'waitfor map rie868f5df61 timeout 300',
            'dbg interact ref 370824 walk path', 'waitfor map vf2244 timeout 300',
            'dbg interact ref 47976 walk path', 'waitfor map ri3b3af8cbbc timeout 300',
            'dbg interact ref 479599 walk path', 'waitfor map ri1fde52a8fa timeout 300',
            'dbg interact ref 361234 walk path', 'waitfor map rib0a7ba650e timeout 300',
            'dbg interact ref 385404 walk path', 'dbg travel ride balmora guild of mages',
            'waitfor map bmmages timeout 300',
            'dbg interact ref 41910 walk path', 'waitfor map balmora timeout 300',
            'dbg interact ref 32637 walk path', 'waitfor map bmcaius timeout 300', 'dbg interact ref 67647 walk path'])
        self.assertIn('dbg goto ref 47976 run path', texts)

    def test_the_swim_back_lands_east_of_the_fort_and_walks_in_by_the_shrine(self):
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the hall's ground door 47977 stands on its dock, which a swimmer cannot climb
        # (41 units above the water, a bank of 48 to 50 degrees beside it), and its other doors out are on the walls: the
        # swim lands on the shore east of the fort, walks up to the bridge's east end, over it into the yard and up to
        # the Imperial Shrine's outer door 47976, by points planned on the v0.0.75-dev11 hull, each with its place row
        path = ROOT / 'tests' / 'macros' / (RECALLED + '.awdbg')
        texts = [x for _, x in chain_lines(path)]
        self.assertFalse([x for x in texts if '47977' in x])
        self.assertFalse([x for x in texts if POINT.match(x) and not x.endswith(' run path')])
        out = texts.index('waitfor map vf2244 timeout 300')
        door = texts.index('dbg goto ref 47976 run path')
        points = [x for x in texts[out:door] if POINT.match(x)]
        self.assertEqual(len(points), 62)
        self.assertEqual(points[0], 'dbg goto point 124752 15760 361 run path')
        self.assertIn('dbg goto point 151024 29808 627 run path', points)       # the bridge's east end
        self.assertIn('dbg goto point 148368 28688 1106 run path', points)      # the top of the yard's wall stairs
        self.assertEqual(points[-1], 'dbg goto point 148880 28496 1363 run path')
        land = points.index('dbg goto point 151440 28528 84 run path')
        self.assertLess(land, points.index('dbg goto point 151024 29808 627 run path'))
        text = path.read_text(encoding='utf-8')
        rows = {tuple(m.groups()) for m in re.finditer(
            r'^#% place: exterior base cell "(-?\d+,-?\d+)" region "Azura\'s Coast Region" global (-?\d+) (-?\d+) '
            r'(-?\d+)$', text, re.M)}
        for p in points:
            x, y, z = (int(v) for v in POINT.match(p).groups()[:3])
            self.assertIn(('%d,%d' % (x // 8192, y // 8192), str(x), str(y), str(z)), rows, p)
        self.assertIn('#% place: map vf2380 exterior base cell "18,3" region "Azura\'s Coast Region" local -668.0 -78.0 '
                      '366.0 global 148880.0 28360.0 1464.0 ref 47976 object Ex_imp_loaddoor_02', text)
        self.assertIn('# up 34 units and has no jump out of water, and the built bank beside the dock rises at 48 to 50 '
                      'degrees above the\n# waterline, steeper than the walkable 46.4 (WOLVERINE-BANK-LAND-BAKE-75).', text)
        self.assertIn('goto: start: point 148880 28496 1363, Exterior, global units; by run over the path grid',
                      '\n'.join(self.run_recalled()))

    def test_the_ring_not_given_fails_rung_6(self):
        gifts = [t for t in RECALLED_GIFTS if 'caius_ring' not in t]
        talks = (('promoted to Operative', 5601, gifts + a2_4('A2_4_MiloCaiusGone', 5, 'Caius gave me gold.')),) + \
            RECALLED_TALKS[1:]
        self.assertFails(self.run_recalled(talks=talks), 6, 'operative', 'assert item caius_ring = 1')

    def test_the_orders_without_the_promotion_fail_rung_6(self):
        talks = RECALLED_TALKS[:1] + (('Orders', 5602, a2_4('A2_4_MiloGone', 1, 'Caius was recalled.')),) + \
            RECALLED_TALKS[2:]
        self.assertFails(self.run_recalled(talks=talks), 6, 'recalled', 'no Event line for the promotion to Operative')

    def test_the_lost_prophecies_not_active_after_the_load_fail_rung_9(self):
        lines = self.run_recalled(change={('dbg quest A2_4_MiloGone', 1): {'out': [
            'Mehra Milo and the Lost Prophecies (A2_4_MiloGone): stage 1 now, finished; 14 stages']}})
        self.assertFails(lines, 9, 'recalledkept', 'waitfor line "stage 1 now, active"')


if __name__ == '__main__':
    unittest.main()
