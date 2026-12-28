# SPDX-License-Identifier: GPL-3.0-only
"""dbg lane honest|assisted (MSQ-ASSISTED-LANE-75): the lane of every dbg goto and dbg interact run. Honest (the
default): a walk, run, point or flight that stops ends by name and a STUCK is a failure, as before; assisted: each takes
the teleport from there (a record by dbg tp id as auto does, a road's point by dbg tp X Y Z to its numbers, a STUCK
walk once), so its done line says teleport-assisted and the quest ladder never holds that step as a played pass. The
rules natively (tests/aga_goto_test.c lane_checks: the lane's words, which ways and targets fall back in which lane, the
STUCK's, auto's far way); the debug HUD's mark natively (tests/aga_hud_test.c); here the engine's wiring (every place
that teleports asks the lane's rule, never auto alone; a point's teleport judged where he lands by the walk's own
checks; the STUCK told to the walk first, the batch stopped only when it did not teleport; the lane a static the run
keeps, never a setting; the lane's words on every start and done line after the route; the command), the quest
ladder's verdict on each case, honest and assisted (tools/quest_ladder.py, read only: an approach's and a road point's
teleport INTERVENED, a road's walked leg INTERVENED too, never PASS; every honest stop a FAIL), the catalogue row, the console
page, the docs and the cost row. Fails on an engine without the lane, and (the STUCK, the point, the flight) on the
lane of 30faf5331."""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path[:0] = [str(ROOT / p) for p in ('tests', 'tools', 'src')]
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head):
    start = text.index(head)
    return text[start:text.index('\n}\n', start) + 3]


def lane_words():
    """The words the engine puts after a done line's route in the assisted lane, read from aw_interact.c itself."""
    body = function(uncommented(code('aw_interact.c')), 'static const char *lane_words(void){')
    return re.search(r'if\(falls_back\(\)\)return "([^"]+)";', body).group(1)


# the stuck test's line and the detail it hands the walk (engine/aga/src/aw_stucktest.c finish, AW_ST_STUCK), as it
# prints them (its gains shortened), with his place: map, Interior or Exterior, cell, local XYZ, facing and tilt
STUCK_AT = 'map bmcaius, Interior, cell "Balmora, Caius Cosades\' House", local -40 -60 18, facing W 270 P:19'
STUCK = ('STUCK: no try moved him more than 8 units in 31.2 s (24 of 24 tries made; begun by auto: the move keys held '
         '3 s without 8 units): at %s; feet local -40 -60 -10; body GROUND; fatigue 80 of 300 (300 at the start); '
         "gains walk n 0.0 ne 0.0; the walker's last refusal: none" % STUCK_AT)
STUCK_DETAIL = 'STUCK: no try moved him more than 8 units; at %s; body GROUND' % STUCK_AT


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_the_lanes_words_and_which_ways_fall_back(self):
        self.assertIn('    lane_checks();\n', (ROOT / 'tests' / 'aga_goto_test.c').read_text(encoding='latin-1'))
        native.NativeSourceTests().compile_run(
            'aga_goto_test.c', [SRC / 'aw_interact_rules.c', SRC / 'aw_listbox_rules.c', SRC / 'mathlib.c',
                                SRC / 'aw_pathfind_rules.c', SRC / 'aw_move_rules.c',
                                # PLAYTHROUGH-HEALTH-CHECK-REST-77: the same fixture holds the walk's hold beside dbg
                                # autorest's rules and the rest's hours (as tests/test_goto_interact.py links it)
                                SRC / 'aw_fight_rules.c', SRC / 'aw_combat_rules.c', SRC / 'aw_rest_rules.c'],
            cflags=UBSAN)

    def test_the_debug_huds_mark(self):
        hud = (ROOT / 'tests' / 'aga_hud_test.c').read_text(encoding='latin-1')
        self.assertIn('lane_on=1;Sbar_Draw();', hud)
        native.NativeSourceTests().compile_run('aga_hud_test.c', [SRC / 'aw_hud.c'])


class EngineWiring(unittest.TestCase):
    def test_every_teleport_where_a_walk_stops_asks_the_lanes_rule(self):
        glue = uncommented(code('aw_interact.c'))
        # the rule is asked with the run's target: a record, an outdoor point (global units) or a room's point
        self.assertIn('static int falls_back(void){return AW_InteractTeleportFallback(ix.how,target_kind(),ix.lane);}',
                      glue)
        self.assertIn('static int target_kind(void){return !ix.spot?AW_IX_TO_RECORD:ix.map[0]?AW_IX_TO_ROOM_POINT:'
                      'AW_IX_TO_POINT;}', glue)
        # auto alone is named only where it is no fallback: the orbit of goto auto and the start line's words
        self.assertEqual(glue.count('ix.how==AW_IX_AUTO'), 3)
        self.assertIn('!(ix.use || ix.how==AW_IX_AUTO)', function(glue, 'static int orbit_wanted(void){'))
        # each fallback teleport is asked by the rule: the stops of the straight walk, the route, the walk toward
        # another map, the step back, the local route, no route, the detour's lost point, no stand on the level, and
        # a locked or trapped door in the way left to the stall's teleport; since 30faf5331 also a point's walk that
        # stops and a point on another floor (spot_frame); since GOTO-AVOIDANCE-ONE-SIDE-ONLY-75 also a point on
        # another floor where the walk toward another map reaches it (far_at_point); the far way is auto's in the lane
        self.assertEqual(glue.count('if(falls_back()){'), 11)
        far = function(glue, 'static int far_at_point(edict_t *p,const float *at,float distance){')
        self.assertEqual(far.count('if(falls_back()){'), 1)
        self.assertIn('to_teleport();return 1;', far[far.index('if(falls_back()){'):])
        self.assertRegex(far[far.index('if(falls_back()){'):], r'fail\("not reached"')
        self.assertIn('if(stop && falls_back())return 0;', glue)
        self.assertIn('way=AW_InteractFarWay(falls_back()?AW_IX_AUTO:ix.how,!ix.map[0],ix.cross);', glue)
        for head in ('static void walk_frame(edict_t *p,usercmd_t *cmd){', 'static void far_frame(edict_t *p,'
                     'usercmd_t *cmd){', 'static void no_stand(edict_t *p){',
                     'static void spot_frame(edict_t *p,usercmd_t *cmd){'):
            body = function(glue, head)
            fall = body.index('if(falls_back()){')
            # in the honest lane the walk still ends by name right after it, as before
            self.assertIn('to_teleport();return;', body[fall:])
            self.assertRegex(body[fall:], r'fail\("(not reached|blocked|out of reach)"')
        spot = function(glue, 'static void spot_frame(edict_t *p,usercmd_t *cmd){')
        self.assertEqual(spot.count('if(falls_back()){'), 2)
        # the stall's teleport comes after its own line (where it stopped and what is in the way), before its ends
        stall = spot[spot.index('if(verdict!=AW_IX_GOING){'):]
        self.assertLess(stall.index('walk stopped %ld from %s'), stall.index('if(falls_back()){'))
        self.assertLess(stall.index('if(falls_back()){'), stall.index('fail("blocked"'))

    def test_a_points_teleport_is_dbg_tp_to_its_numbers_judged_where_he_lands(self):
        glue = uncommented(code('aw_interact.c'))
        tele = function(glue, 'static void to_teleport(void){')
        # an outdoor point: dbg tp X Y Z (aw_teleport) to the original's global units; a room's point never
        self.assertIn('if(ix.map[0] || !p){fail("not reached","a point in a room\'s own units has no dbg tp form");'
                      'return;}', tele)
        self.assertIn('Q_snprintf(line,sizeof(line),"aw_teleport %.1f %.1f %.1f\\n",(double)ix.point[0],'
                      '(double)ix.point[1],', tele)
        self.assertLess(tele.index('AW_SceneTpRefused(&ix.tp_runs);'), tele.index('Cbuf_AddText(line);'))
        self.assertLess(tele.index('if(ix.spot){'), tele.index('aw_tp_id'))
        self.assertIn('if(ix.spot){point_tp_frame(p);return;}', function(glue, 'static void tp_frame(edict_t *p){'))
        land = function(glue, 'static void point_tp_frame(edict_t *p){')
        for part in ('if(runs==ix.tp_runs){', 'if(refused){fail("not reached","dbg tp to its numbers was refused',
                     'if(AW_SceneStarting() || cls.signon!=SIGNONS){', 'realtime<ix.first_change+IX_SETTLE',
                     # the walk's own four checks where he landed (spot_frame's), never the command alone
                     'credit=point_credit(p,ix.aim,1,NULL,IX_SPOT_KEY,place_expect(p,ix.aim,1,IX_SPOT_KEY),distance,'
                     'reach,&c,&diag);',
                     'if(AW_PF_COUNTS(credit) && distance<=reach){', 'finish("reached",how);',
                     'fail("not reached","dbg tp to its numbers ended %ld from it on the level'):
            self.assertIn(part, land)
        self.assertNotIn('finish(', land[land.index('finish("reached",how);') + 1:])
        # a dbg goto route's done line (its last point's) never hides a point before it that teleported
        finish = function(glue, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('if(rt.r.points && ix.teleported)rt.teleported++;', finish)
        self.assertIn('rt.r.points && rt.teleported?"teleport-assisted":run_kind(),route);', finish)
        self.assertIn('rt.r=r;rt.point=0;rt.teleported=0;', function(glue, 'static void route_command(void){'))
        # aw_scene.c counts dbg tp X Y Z's runs and its refusals (the teleport itself unchanged)
        scene = uncommented(code('aw_scene.c'))
        tp = function(scene, 'static void teleport_command(void) {')
        self.assertRegex(tp, r'coordinate_runs\+\+;\s*if\(!map_teleport\(source,Cmd_Argc\(\)==4,1\)\)\{\s*'
                             r'coordinate_refused=coordinate_runs;\s*Con_Printf\("Coordinate teleport unavailable')
        self.assertIn('return coordinate_runs && coordinate_refused==coordinate_runs;', scene)

    def test_a_flight_that_stops_asks_the_lanes_rule(self):
        glue = uncommented(code('aw_interact.c'))
        fly = function(glue, 'static int fly_falls_back(const char *why){')
        self.assertIn('if(!falls_back())return 0;', fly)
        self.assertLess(fly.index('Q_snprintf(ix.route_why,sizeof(ix.route_why),"the flight %s",why);'),
                        fly.index('to_teleport();'))
        # no open route, the Levitate ended in the air, and blocked or too long: each before its end by name
        self.assertEqual(glue.count('if(fly_falls_back('), 3)
        plan = function(glue, 'static void fly_plan_frame(edict_t *p,usercmd_t *cmd){')
        self.assertLess(plan.index('if(fly_falls_back('), plan.index('fail("no route"'))
        frame = function(glue, 'static void fly_frame(edict_t *p,usercmd_t *cmd){')
        self.assertLess(frame.index('if(fly_falls_back(how))return;'), frame.index('fail("interrupted","the Levitate'))
        stopped = frame[frame.index('verdict=AW_InteractJudge('):]
        self.assertLess(stopped.index('if(fly_falls_back(how))return;'), stopped.index('fail("blocked"'))
        # not levitating (refused) never began: no fallback there
        self.assertNotIn('fly_falls_back', function(glue, 'static void command(int use){'))
        # a teleported flight's route names the teleport, with the flight's stop in it
        self.assertIn('if(ix.how==AW_IX_FLY && !ix.teleported)', function(glue, 'static void route_words(char *out,'))

    def test_a_stuck_takes_the_teleport_only_in_the_assisted_lane(self):
        glue = uncommented(code('aw_interact.c'))
        stuck = function(glue, 'int AW_InteractStuck(const char *detail){')
        self.assertIn('if(AW_InteractStuckFallback(ix.how,target_kind(),ix.lane,ix.teleported)){', stuck)
        for part in ('say("%s: stuck (%s); teleport-assisted from here (dbg lane assisted)",',
                     'Q_snprintf(ix.route_why,sizeof(ix.route_why),"stuck: %.180s",', 'ix.stuck=1;', 'to_teleport();',
                     'return ix.stage!=IX_OFF;'):
            self.assertIn(part, stuck)
        # otherwise the walk fails by name and the test stops the batch, as before
        self.assertIn('fail("stuck","%s",detail && *detail?detail:"STUCK");\n    return 0;\n}', stuck)
        self.assertIn('if(!AW_InteractStuck(detail))AW_ExecStuck(detail);', code('aw_stucktest.c'))
        # the done line says it was stuck; a new run starts clean (the whole record zeroed)
        finish = function(glue, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('if(ix.stuck){Q_snprintf(said,sizeof(said),"%s, after a STUCK (dbg stucktest)",detail?detail:"");'
                      'detail=said;}', finish)
        self.assertLess(finish.index('if(ix.stuck){'), finish.index('say('))
        self.assertIn('memset(&ix,0,sizeof(ix));', function(glue, 'static void command(int use){'))

    def test_the_lane_is_a_static_the_run_keeps_never_a_setting(self):
        glue = uncommented(code('aw_interact.c'))
        self.assertIn('static int lane;', glue)
        self.assertIn('int AW_InteractLaneAssisted(void){return lane==AW_IX_LANE_ASSISTED;}', glue)
        self.assertIn('ix.lane=lane;', function(glue, 'static void command(int use){'))
        # never saved: no setting of its own, and New Game leaves it as set (a debug switch of the session)
        self.assertNotIn('aw_lane"', glue.replace('Cmd_AddCommand("aw_lane",lane_command);', ''))
        self.assertNotIn('lane', function(glue, 'static void interact_reset(int new_game){'))
        self.assertIn('Cmd_AddCommand("aw_lane",lane_command);', glue)
        cmd = function(glue, 'static void lane_command(void){')
        self.assertIn('AW_InteractLaneWord(Cmd_Argv(1))', cmd)
        self.assertNotIn('Cvar', cmd)

    def test_every_start_and_done_line_names_the_assisted_lane(self):
        glue = uncommented(code('aw_interact.c'))
        words = function(glue, 'static const char *lane_words(void){')
        self.assertIn('if(ix.lane!=AW_IX_LANE_ASSISTED)return "";', words)
        self.assertTrue(lane_words().startswith(', in the assisted lane (dbg lane'))
        finish = function(glue, 'static void finish(const char *outcome,const char *detail){')
        # after the route words, so the run's kind before "; route " reads as before
        self.assertLess(finish.index('route_words(route,sizeof(route));'), finish.index('"%s",lane_words());'))
        self.assertLess(finish.index('"%s",lane_words());'), finish.index('say('))
        start = function(glue, 'static void command(int use){')
        self.assertEqual(start.count('lane_words())'), 3)
        self.assertIn('", in the assisted lane (dbg lane)":""', function(glue, 'static void not_found(int use,'))
        self.assertIn('", assisted lane":""', function(glue, 'static void status(void){'))
        hud = code('aw_hud.c')
        self.assertIn('{"LANE: ASSISTED","ASSISTED"}', hud)
        self.assertIn('if(!AW_INTERACT_LANE_ASSISTED())return;', hud)


class LadderVerdict(unittest.TestCase):
    """The quest ladder reads an assisted run's done line as a teleport: never a played pass."""

    @classmethod
    def setUpClass(cls):
        import quest_ladder_data as qld
        cls.qld = qld
        cls.ql = qld.ql

    def assisted(self, out):
        """The run's lines as the assisted lane prints them where its walk stopped: teleport-assisted, the route a
        teleport fallback, the lane after it."""
        tail = '; teleport-assisted; route teleport fallback (the walk stopped 40 from it, in the way: a wall)%s' % (
            lane_words())
        return [re.sub(r'; (full gameplay|waypoint-assisted); route .*$', tail, x) if ': done: ' in x else x
                for x in out]

    def test_the_kind_reads_as_teleport_assisted(self):
        line = ('interact: done: dialogue opened: caius cosades (Caius Cosades, disposition 50); at map bmcaius, '
                'Interior, cell "Balmora, Caius Cosades\' House", local -8 -48 18, facing E; full gameplay; route '
                'straight')
        [row] = self.ql.ix_lines(self.assisted([line]))
        self.assertEqual(row[4], 'teleport-assisted')
        self.assertTrue(row[5].startswith('teleport fallback (') and row[5].endswith(lane_words()))

    def test_an_assisted_approach_is_intervened_never_pass(self):
        made = self.qld.MadeRun()
        out = made.command('dbg interact ref 67647 walk path', 1)
        v, line = self.qld.judge(self.qld.MadeRun(change={('dbg interact ref 67647 walk path', 1): {
            'out': self.assisted(out)}}).log())
        self.assertEqual(v.as_json()['result'], 'INTERVENED', '\n'.join(v.lines()))
        self.assertTrue(line.startswith('QUEST RESULT INTERVENED (not a played pass): stage report evidence step 2 by '
                                        'teleport'), line)
        # the same run walked: a played pass
        v, line = self.qld.judge(self.qld.MadeRun().log())
        self.assertEqual(v.as_json()['result'], 'PASS')

    def test_an_assisted_road_leg_is_intervened_and_an_honest_stop_fails(self):
        # since 828f40fa4 the ladder holds the assisted lane's teleported road leg as an intervention naming it, never
        # a FAIL or a PASS (tools/quest_ladder.py lane_of, MSQ-ASSISTED-LANE-75)
        v, line = self.qld.judge(self.qld.MadeRun(change={('dbg goto ref 6130 run path', 1): {
            'out': self.assisted(self.qld.goto(6130, 'reached'))}}).log())
        self.assertEqual(v.as_json()['result'], 'INTERVENED', '\n'.join(v.lines()))
        # the ladder's words since v0.0.75-rungmap (7786f0700, on the dev12 line since its merge 41916188a): the unit
        # inside one entry is an evidence step (a rung is the main quest's chain's unit); this line read "rung 2" from a
        # base before it and failed on that word alone on the merged line 5a91bcfd0; the leg, lane and walk unchanged
        self.assertIn('stage road evidence step 2 by teleport (leg 4 teleport-assisted in the assisted lane (dbg lane '
                      'assisted) where the walk is played (legs 1 to 9)', line)
        # honest: the walk that stops ends by name and the leg fails after its tries, never a teleport
        v, line = self.qld.judge(self.qld.MadeRun(change={('dbg goto ref 6130 run path', i): {
            'out': self.qld.goto(6130, 'failed: blocked')} for i in range(1, 5)}).log())
        self.assertEqual(v.as_json()['result'], 'FAIL')
        self.assertIn('goto: done: failed: blocked', line)

    # -- since 30faf5331: a STUCK, a road's point and a flight, each in both lanes --
    def approach(self):
        """Rung 1's approach to Caius (dbg interact ref 67647 walk path) as the model plays it: its lines but the done
        line, the done line's head (to its place) and its place."""
        out = self.qld.MadeRun().command('dbg interact ref 67647 walk path', 1)
        done = next(x for x in out if ': done: ' in x)
        head, rest = done.split('; at ', 1)
        return [x for x in out if x is not done], head, rest.split('; full gameplay; route ', 1)[0]

    def test_a_stuck_approach_assisted_is_intervened_and_honest_fails(self):
        lines, head, place = self.approach()
        # assisted: the STUCK line with his place first, the run's own line, the teleport, the done line saying so
        assisted = lines + [STUCK, 'interact: stuck (%s); teleport-assisted from here (dbg lane assisted)' % (
                            STUCK_DETAIL), '%s, after a STUCK (dbg stucktest); at %s; teleport-assisted; route '
                            'teleport fallback '
                            '(stuck: %.180s)%s' % (head, place, STUCK_DETAIL, lane_words())]
        [row] = self.ql.ix_lines(assisted[-1:])
        self.assertEqual(row[4], 'teleport-assisted')   # the kind read before the route, the STUCK's "; at" after it
        self.assertIn('facing W 270 P:19', row[5])
        v, line = self.qld.judge(self.qld.MadeRun(change={('dbg interact ref 67647 walk path', 1): {
            'out': assisted}}).log())
        self.assertEqual(v.as_json()['result'], 'INTERVENED', '\n'.join(v.lines()))
        self.assertTrue(line.startswith('QUEST RESULT INTERVENED (not a played pass): stage report evidence step 2 by '
                                        'teleport'), line)
        # honest: the walk ends "failed: stuck" with the STUCK's place, and the rung fails
        honest = lines + [STUCK, 'interact: done: failed: stuck: caius cosades %s; at %s; full gameplay; route straight'
                          % (STUCK_DETAIL, place)]
        v, line = self.qld.judge(self.qld.MadeRun(change={('dbg interact ref 67647 walk path', 1): {
            'out': honest}}).log())
        self.assertEqual(v.as_json()['result'], 'FAIL')
        self.assertIn('interact: done: failed: stuck: caius cosades STUCK: ', line)

    def test_a_road_point_assisted_is_never_a_pass_and_honest_fails(self):
        text = 'dbg goto point -10768 -67728 243 run path'   # rung 1's leg 2, quests/main/seg_road_point
        start, done = self.qld.MadeRun().command(text, 1)
        # assisted: dbg tp X Y Z to its numbers, judged where he landed by the walk's checks (point_tp_frame)
        tp = re.sub(r'\(walked [^)]*\)', "(dbg tp to its numbers; 12 from it on the level, within a route point's "
                    'reach 28, 3 below it, GROUND)', done)
        tp = re.sub(r'; waypoint-assisted; route .*$', '; teleport-assisted; route teleport fallback (the walk to the '
                    'point stopped 400 from it, in the way: a rock)' + lane_words(), tp)
        v, line = self.qld.judge(self.qld.MadeRun(change={(text, 1): {
            'out': [start, 'goto: teleport-assisted from here', tp]}}).log())
        self.assertNotEqual(v.as_json()['result'], 'PASS')
        self.assertEqual(v.as_json()['result'], 'INTERVENED', '\n'.join(v.lines()))
        self.assertIn('stage road evidence step 2 by teleport', line)
        # honest: blocked by name on each of its four tries, the leg fails
        blocked = re.sub(r'reached: (point [-\d ]+) \(walked[^)]*\)', r'failed: blocked: \1 the walk to the point '
                         'stopped 400 from it, in the way: a rock', done)
        v, line = self.qld.judge(self.qld.MadeRun(change={(text, i): {'out': [start, blocked]}
                                                          for i in range(1, 5)}).log())
        self.assertEqual(v.as_json()['result'], 'FAIL')
        self.assertIn('leg 2 of 9: step failed: end (until line "goto: done: reached" tries 4', line)

    def test_a_flight_assisted_is_never_a_pass_and_honest_fails(self):
        import test_quest_ladder_prophecies as tqp
        rung = tqp.MinistryKeyTests('test_the_rung_passes_with_the_hall_and_the_ministry_declared')
        flown = next(x for x in rung.run_ministry() if x.startswith('goto: done: reached: alvela saram'))
        # the flight's done line comes at the still taken as it rises (seg_fly_to)
        step = ('dbg screenshot fly-alvela-rising', 1)
        tp = flown.replace('; full gameplay; route fly, straight', "; teleport-assisted; route teleport fallback (the "
                           "flight stopped 300 from leg 1's point of 1, in the way: a balcony)" + lane_words())
        v, line = self.qld.judge(rung.run_ministry(change={step: {'out': ['goto: teleport-assisted from here', tp]}}))
        self.assertNotEqual(v.as_json()['result'], 'PASS')
        # the ascent is a road the ladder plays as a walk (walk_from 1): in the assisted lane its teleported leg holds
        # the road only as an intervention naming it (tools/quest_ladder.py lane_of, MSQ-ASSISTED-LANE-75)
        self.assertEqual(v.as_json()['result'], 'INTERVENED', '\n'.join(v.lines()))
        # evidence step 2, the ladder's word since v0.0.75-rungmap (7786f0700), as in the road leg's case above
        self.assertIn('stage ascent evidence step 2 by teleport (leg 1 teleport-assisted in the assisted lane (dbg '
                      'lane assisted) where the walk is played (legs 1 to 1)', line)
        honest = ("goto: done: failed: blocked: alvela saram the flight stopped 300 from leg 1's point of 1, in the "
                  'way: a balcony; at ' + flown.split('; at ', 1)[1])
        v, line = self.qld.judge(rung.run_ministry(change={step: {'out': [honest]}}))
        self.assertEqual(v.as_json()['result'], 'FAIL')
        self.assertIn("(stage ascent): leg 1 of 1: step failed: ", line)
        self.assertIn("goto: done: failed: blocked: alvela saram the flight stopped 300", line)


class Docs(unittest.TestCase):
    def test_catalogue_console_page_docs_and_cost(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        row = [r for r in catalogue.splitlines() if r.startswith('PLAYTESTING|lane|aw_lane|')]
        self.assertEqual(len(row), 1)
        for part in ('[honest / assisted]', 'honest (default)', 'teleport-assisted', 'never a played pass',
                     'not saved', '(cost: none)', 'road point or flight that stops, or a STUCK walk', 'dbg tp X Y Z'):
            self.assertIn(part, row[0])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg lane` |', page)
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('The lane (`dbg lane honest|assisted`, since v0.0.75)', dev)
        self.assertIn('`LANE: ASSISTED`', dev)
        self.assertIn('a walk the stuck test finds STUCK take the teleport from there', dev)
        self.assertIn('to a point by `dbg tp X Y Z` to its own numbers', dev)
        self.assertIn('In the assisted lane (`dbg lane assisted`', dev)   # Am I stuck?
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('| The assisted lane of a test run ([Go to and use](../FS-UAE-DEVELOPMENT.md#go-to-and-use)) | '
                      '`dbg lane assisted`, `dbg lane honest` |', cost)


if __name__ == '__main__':
    unittest.main()
