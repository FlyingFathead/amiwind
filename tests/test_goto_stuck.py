# SPDX-License-Identifier: GPL-3.0-only
"""A debug walk that is stuck goes to the nearest road that passed in play and on over the roads (engine/aga/src/
aw_interact.c, THE STUCK WALK; WALK-STUCK-NEAREST-ROAD-77). The part is compiled as it stands in the file, with THE ROADS,
the recovery's own driver, the run's frame and its end, the engine's reader, planner, local route and follow and real tables
on disk (tests/aga_goto_stuck_test.c, which adds a walk to tests/aga_goto_roads_test.c): which runs go to a road and which
end as before; that he goes to the nearest place he can really reach and that leads on, along the walks' own samples, over
joins, against a walk and over a map border; that what stops him is left out in that direction and planned again from where he
stands, a bounded number of times in all of a run; that no file is open and no plan or check kept while he walks, and nothing at
all after the run; and that a run no road gets on ends with its own blocked line. Held, on the whole of the engine's glue
(tests/aga_goto_stuck_hold_test.c): a map loaded anew while a fight or the rest after it holds such a walk; and a walk from a
rock that would end not reached, before a ledge or on another floor than its target's. The planner's part is held in
tests/test_route_road_plan.py (Stuck). What this does not show: the walk in the game, on a map's real ground."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import route_roads_fixture as fr
import route_road_lut as T
import test_fightback_glue as real
from test_goto_roads import AFTER, ENGINE, FIRST, FLAGS, GROUND, LINKED, NEAR, ROADS, ROOT, SRC, STRETCHES, function, glue, laid, parts, roads

NEXT = '/* OPENING-HATCH-OUT-OF-REACH-DEV1-76: the grid route kept, never weighed'
OWN = '/* WALK-STUCK-NEAREST-ROAD-77 (aw_roadplan.h, THE ROADS below the recovery)'
MORE = ('aw_pathfind_rules',)      # the reach of a route's point, the body states' names
# what a run's stuck walks take in all, as the engine has it and as the cases of it set it
LOOKS, PLANS = '#define RS_LOOKS 3600 ', '#define RS_PLANS 12 '
# road_a 64 legs of 1000 to the east, road_b beside it 200 to the north; and both walked the other way
LANES = [(r, k + 1, k + 2, 0, fr.moved(fr.line(1000 * k, 200 * r, 1000 * (k + 1), 200 * r, step=20), fr.HERE))
         for r in (0, 1) for k in range(64)]
BACK = [(r, k + 1, k + 2, 0, fr.moved(fr.line(64000 - 1000 * k, 200 * r, 63000 - 1000 * k, 200 * r, step=20), fr.HERE))
        for r in (0, 1) for k in range(64)]
# the walk down from the fixture's rock: 700 along its top, down its side, and round it to its foot on the other side
ROCK = [(0, k + 1, k + 2, 0, fr.moved(leg, fr.HERE)) for k, leg in enumerate((
    fr.line(0, 0, 700, 0, 476, 50), [(700 + 50 * k, 0, 476 - 400 * k // 12) for k in range(13)], fr.line(1300, 0, 1300, -800, 76, 50),
    fr.line(1300, -800, 250, -800, 76, 50), fr.line(250, -800, 250, -540, 76, 20)))]


def small_totals(text):
    """TEXT with what a run's stuck walks take in all given by the test, the same as the engine's until it says another"""
    for line, name in ((LOOKS, 'looks_most'), (PLANS, 'plans_most')):
        if text.count(line) != 1:
            raise AssertionError(line)
        text = text.replace(line, ' '.join(line.split()[:2] + [name, '']))
    return text


def stuck_part(text):
    return text[text.index(AFTER):text.index(NEXT)]


def walk(text):
    """what a stuck walk is made of, in the file's own order but for what the roads' part needs first"""
    ends = text[text.index('enum {LR_END_TARGET,LR_END_LEG,LR_END_RV};'):]
    state = text[text.index("/* the recovery's states: RV_OFF"):text.index(OWN)]
    driver = text[text.index('/* one clause into rvs.said'):text.index('/* CONSULT: the cells round him read')] + text[
        text.index('static void rv_retry(edict_t *p,const char *what,const char *why){'):text.index(FIRST)]
    driver = driver.replace(function(driver, 'static void rv_fighters_keep(void){'), '')
    own, part = parts(text)[1].split(FIRST)
    return (ends[:ends.index('\n') + 1] +
            'static int rv_consult(edict_t *p){(void)p;return 0;}\nstatic void rv_arrived(edict_t *p);\n'
            'static int rs_takes(const char *how,const char *why);\nstatic void rs_retry(edict_t *p,const char *what,const char *why);\n'
            'static void rs_followed(edict_t *p);\n' + state + own +
            ''.join(function(text, head) + '\n' for head in (
                'static void fail(const char *reason,const char *fmt,...){', 'static void stage(int s){', 'static int cross_now(void){')) +
            driver + FIRST + part + stuck_part(text))


@unittest.skipIf(os.name == 'nt' or not shutil.which('cc'), 'a Linux C compiler')
class Walks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.engine = [str(Path(cls.tmp.name) / (name + '.o')) for name in ENGINE + MORE]     # the engine's own files, once
        for name, out in zip(ENGINE + MORE, cls.engine):      # the window's end is the test's own
            subprocess.run(['cc', *FLAGS, '-DAW_RouteWindowGoal=AW_RouteWindowGoalOwn', '-I' + str(SRC), '-c',
                            str(SRC / (name + '.c')), '-o', out], check=True)
        cls.program = cls.built(glue(), 'stuck')
        cls.tables, cls.lanes, cls.back = (Path(cls.tmp.name) / name for name in ('tables', 'lanes', 'back'))
        lanes, back = (fr.stretches(['road_a', 'road_b'], rows, [65, 65]) for rows in (LANES, BACK))
        for folder, both in ((cls.tables, roads(*GROUND)), (Path(str(cls.tables) + '_other'), roads(*NEAR)),
                             (cls.lanes, (T.table_of(lanes)[0], lanes)), (cls.back, (T.table_of(back)[0], back))):
            folder.mkdir()
            for name, data in zip((ROADS, STRETCHES), both):
                (folder / name).write_bytes(data)

    @classmethod
    def built(cls, text, name):
        folder = Path(cls.tmp.name) / name
        folder.mkdir()
        text = small_totals(text)
        laid(text, folder)
        (folder / 'goto_roads_glue.h').write_text(walk(text), encoding='latin-1')
        done = subprocess.run(
            ['cc', *FLAGS, '-I' + str(folder), '-I' + str(ROOT / 'tests'), '-I' + str(SRC),
             str(ROOT / 'tests' / 'aga_goto_stuck_test.c'), *cls.engine, *LINKED, '-o', str(folder / 'run')],
            capture_output=True, text=True)
        if done.returncode:
            raise AssertionError(done.stderr[-3000:])
        return folder / 'run'

    def run_case(self, case, program=None, tables=None):
        return subprocess.run([str(program or self.program), str(tables or self.tables), case], capture_output=True, text=True,
                              timeout=300)

    def check(self, case, changes=(), program=None, tables=None):
        """what CASE says; each (old, new) of the engine's text fails it"""
        got = self.run_case(case, program, tables)
        self.assertEqual((got.returncode, got.stdout[-3:]), (0, 'ok\n'), got.stdout[-3000:] + got.stderr[-3000:])
        text = glue()
        for k, (old, new) in enumerate(changes):
            self.assertEqual(text.count(old), 1, old)
            broken = self.built(text.replace(old, new), 'broken_%s_%d' % (case, k))
            self.assertNotEqual(self.run_case(case, broken, tables).returncode, 0, old)
        return got.stdout[:-3]

    def test_a_stuck_walk_goes_to_the_nearest_road_and_on_over_the_roads(self):
        out = self.check('walks', [
            ('    if(rd_stuck_on && stuck && rs_takes(reason,detail))return;', '   '),
            ('    AW_InteractHold(held);\n    if(rd.stuck)rs_on(p);else plan_route(p);\n', '    AW_InteractHold(held);\n    plan_route(p);\n'),
            ('    if(rd.stuck)reach=AW_LR_END_NEAR;\n', ''),         # he stops short of where he can join it
            ('    rd_close();                              /* no file open while he walks */\n', ''),
            ("    if(!ix.spot)goal[2]-=p->v.mins[2];   /* the roads'", "    goal[2]-=p->v.mins[2];   /* the roads'"),
            ('        ix.roads_gone+=rv->e.along;\n', '')])
        lines = [line for line in out.splitlines() if 'roads: stuck' in line]
        for line, words in zip(lines, (
                'stuck (time 1 of 6 a run): no way to the target from 20000 19700: to the nearest road that passed in play and leads to ',
                'stuck: from the nearest road that leads there: 4772 long over them, 792 of it where no walk passed, 1980 along roads '
                'against their walks, 1 join, 300 to the first and 292 from the last',
                'stuck: to the road road_a, 300 from him, at local 4750 5500 19 (the way there checked on the ground, not walked yet), '
                'then 2000 along it as its walk went',
                'stuck: over a join to the road road_b, 208 from him, at local 5300 5500 19 (the way there checked on the ground, not '
                'walked yet), then 1980 along it against its walk (checked on the ground, not walked that way yet)',
                "stuck no more: the last road's end, 3980 gone over them so far")):
            self.assertIn(words, line)
        self.assertEqual(len(lines), 5)
        # with the names on as well, the routes of it before its ground is checked
        self.assertEqual(out.count('the routes of that way, in order: 300 to the first road; road_a 1 to 3, as walked, 2000 long; '), 1)

    def test_who_goes_to_a_road_and_who_ends_as_before(self):
        self.check('off', [('if(rd_stuck_on && stuck && ', 'if(stuck && ')])
        wanted = 'return ix.path && !ix.map[0] && !wp.on && !rt.r.points && !falls_back() && rd.table>=0 && rd.tries<RS_TRIES &&'
        self.check('who', [(wanted, wanted.replace(part, '')) for part in (
            'ix.path && ', '!ix.map[0] && ', '!wp.on && ', '!rt.r.points && ', '!falls_back() && ')] + [
            ('            ix.stage==IX_RECOVER) && outdoors();', '            ix.stage==IX_RECOVER);'),
            ('           (ix.stage==IX_KEYS || ix.stage==IX_WALK || ', '           (1 || ix.stage==IX_KEYS || ix.stage==IX_WALK || '),
            ('if(rd_stuck_on && stuck && ', 'if(rd_stuck_on && ')])

    def test_the_nearest_place_he_can_really_reach(self):
        """The nearest is behind a wall: its way is searched as widely as he would walk it, and is long; it is still the one."""
        out = self.check('nearest', [('    if(rd_stuck_in(c))return AW_VR_OFF_MOST;\n', ''),
                                     ('    if(rd_stuck_in(c))return !untold && !s->edge && s->goal_inside?0:next;\n', '')])
        self.assertRegex(out, r'as far as the way from the road at its place 3 to the target \(planned from there as every walk is\), '
                              r'4 pieces of the way open, 1 of them by a way round')
        self.assertIn('stuck: to the road road_a, 300 from him', out)
        # shut in on every side: one place after the other is tried and left out, then the run's own end
        out = self.check('none', [
            ('    rs_over();rd.tries=RS_TRIES;\n    stop_run_key();\n    fail(', '    rs_over();\n    stop_run_key();\n    fail('),
            ('            rd.held_in=1;rd_checked(', '            rd_checked(')])
        self.assertIn('no way to the target from 20000 19700; roads: none that he can reach leads there', out)
        self.assertGreater(out.count('planned again without it'), 3)

    def test_a_step_where_he_joins_the_road(self):
        """The ground was checked as he walks it, up and down its steps: so is his first step on."""
        self.check('sill', [('    if(!open && rd.stuck)open=AW_PathfindWayAhead(p,next,flat_to(p,next),NULL)==AW_LR_OPEN;\n', '')])

    def test_what_stops_him_on_a_road_is_left_out_from_there(self):
        out = self.check('wedged', [
            ('    rd_refuse(&a,at);\n    rv_free();rvs.state=RV_OFF;\n', '    rv_free();rvs.state=RV_OFF;\n'),
            ('        if(fabs(dz)<=most)rs_followed(p);else rs_retry(p,"another floor than its place","");\n',
             '        rs_retry(p,"another floor than its place","");\n')])
        self.assertIn('the road road_a: no way made along the stretch for a second and a half, in the way: a wall: left out that way, '
                      'planned again from here; at 5056 5500', out)
        self.assertRegex(out, r'stuck: to the road at place 2, 776 from him, .*not walked yet\) \(the original')   # a place alone
        self.assertIn('stuck: over a join to the road road_b, ', out)

    def test_over_a_map_border(self):
        out = self.check('border', [
            ('    if(!rd.stuck && !here(local)){\n', '    if(!here(local)){\n'),
            ('    if(!rd.stuck && !aim_now()){', '    if(!aim_now()){')])
        self.assertIn('the follow goes on; at ', out)                    # on the road itself
        self.assertIn('the way to its entry is planned on; at ', out)    # and on the way to it

    def test_the_check_goes_on_where_it_ended(self):
        out = self.check('nearer', [
            ('    AW_PathfindLocalFree();                  /* the way he came by: its block before the check\'s */\n', ''),
            ('    if(!rd.moved)return 0;\n', '    return 0;\n')])
        self.assertIn('(its ground is not loaded yet), 2 pieces of the way open', out)
        self.assertIn('then 1320 along it against its walk', out)
        self.assertIn('stuck: on over the road road_b, then 660 along it against its walk', out)

    def test_a_fight_on_the_road(self):
        self.check('fight')

    def test_it_is_bounded(self):
        """The roads' end leads nowhere: never the same end twice; a wall round him wherever he goes: RS_TRIES times."""
        out = self.check('again', [('        rd_refuse(&a,rd.left);rd.left=-1;\n', '        rd.left=-1;\n')])
        self.assertIn('stuck (time 2 of 6 a run)', out)
        self.check('tries', [('rd.table>=0 && rd.tries<RS_TRIES &&', 'rd.table>=0 &&')])

    def test_what_a_run_takes_in_all(self):
        """Driven from one road to the other, a piece walked along each: its plans, the frames of its checks and what it leaves out
        are counted for the run, and nothing he walks gives any of it back."""
        out = self.check('totals', [
            ('rd.rs_plans>=RS_PLANS?"as many plans as a run makes":', ''),
            ('    rd.refusals++;\n', ''),
            ('        rd.plans_then=rd.plans;              /* a leg walked', '        rd.plans_then=rd.plans;rd.rs_plans=0;/* a leg walked')],
            tables=self.lanes)
        self.assertRegex(out, r'^12 plans, \d+ frames, 12 left out: .*\n16 plans, \d+ frames, 16 left out: ')
        out = self.check('looks', [
            ('    if(rd.looked>=RS_LOOKS){rs_end(rs_spent());return 1;}       /* before its block is taken */\n', ''),
            ('        rd.plans_then=rd.plans;              /* a leg walked', '        rd.plans_then=rd.plans;rd.looked=0;  /* a leg walked')],
            tables=self.back)
        self.assertIn("at a road's place with nothing told of the way along it", out)

    def test_the_index_is_read_through_once_a_run(self):
        self.check('reads', [('        why=rd.pair.size?rd_as_read(f,rd.sbase,size,&t):AW_VSOpen(f,rd.sbase,size,&t);\n',
                              '        why=AW_VSOpen(f,rd.sbase,size,&t);\n')])

    def test_what_ends_the_run_ends_it_all(self):
        self.check('stops')
        out = self.check('memory')
        for words in ('no plan over the roads from here', 'the walk along it could not be allocated'):
            self.assertIn(words, out)


@unittest.skipIf(os.name == 'nt' or not shutil.which('cc'), 'a Linux C compiler')
class Held(unittest.TestCase):
    def check(self, edits, *wanted):
        """what aga_goto_stuck_hold_test.c says on the engine's glue, or on one with EDITS, must be WANTED"""
        said = [line for line in self.ran(edits).splitlines() if line.startswith(('FAIL', 'VERDICT'))]
        self.assertEqual(said, list(wanted))

    def ran(self, edits, rock=''):
        """all it prints: its cases with two roads, or those on the rock (ROCK: its second argument)"""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            sources = real.WALK_SOURCES + ('aw_roadplan_rules.c', 'aw_routenet_rules.c', 'aw_pathfind_rules.c')
            if edits:
                text = glue()
                for old, new in edits:
                    self.assertEqual(text.count(old), 1, old)
                    text = text.replace(old, new)
                own = tmp / 'engine' / 'aga' / 'src' / 'aw_interact.c'
                own.parent.mkdir(parents=True)
                own.write_text(text, encoding='latin-1', newline='\n')
                sources = tuple(str(own) if name == own.name else name for name in sources)
            program = real.build(self, tmp, '../tests/aga_goto_stuck_hold_test.c', sources)
            down = fr.stretches(['road_a'], ROCK, [len(ROCK) + 1])
            for name, data in zip((ROADS, STRETCHES), (T.table_of(down)[0], down) if rock else roads(*GROUND)):
                (tmp / name).write_bytes(data)
            if rock:
                return subprocess.run([str(program), str(tmp), rock], capture_output=True, text=True, timeout=300).stdout
            none, other = tmp / 'none', tmp / 'other'      # no table; the roads of another stretches table
            none.mkdir()
            other.mkdir()
            (other / STRETCHES).write_bytes((tmp / STRETCHES).read_bytes())
            (other / ROADS).write_bytes(roads(*NEAR)[0])
            return subprocess.run([str(program), str(tmp), str(none), str(other)], capture_output=True, text=True, timeout=300).stdout

    def test_a_map_loaded_anew_while_the_walk_is_held(self):
        self.check([], 'VERDICT: 84 passed, 0 failed')

    def test_what_gets_him_on_is_what_is_tested(self):
        """What he failed at before is put aside and no way round is taken: each is missed where it is needed, and only there."""
        self.check([('    AW_PathfindFailsAside(1);\n', ''), ('#define RS_ROUNDS 12 ', '#define RS_ROUNDS 0 ')],
                   'FAIL  6. failed before: reached over the roads all the same',
                   'FAIL  7. a block across the road: one way round',
                   'FAIL  7. a block across the road: never through the block',
                   'FAIL  7. a block at its first step: one way round',
                   'FAIL  7. a block at its first step: all of the road walked and counted, none left out',
                   'VERDICT: 79 passed, 5 failed')

    def verdict(self, edits):
        return [line for line in self.ran(edits, 'rock').splitlines() if line.startswith(('FAIL', 'VERDICT'))]

    def test_a_ledge_and_another_floor_go_to_a_road_too(self):
        """Not reached, for a ledge on the straight way or for another floor, where a walk went down another way: over that one.
        Where none gets him on the run ends with that word and that reason, and then with what the roads said."""
        self.assertEqual(self.verdict([]), ['VERDICT: 22 passed, 0 failed'])
        said = self.verdict([('int stuck=rs_floor || !strcmp(reason,"blocked");', 'int stuck=!strcmp(reason,"blocked");')])   # as it was
        self.assertEqual(said[-1], 'VERDICT: 12 passed, 10 failed')
        # its own word, where no road gets him on and where a fight keeps him on one; and what was refused said once
        for edit, failed in ((('    fail(rvs.how,"%s; roads: %s",', '    fail("blocked","%s; roads: %s",'), 6),
                             (('    const char *how=rd.stuck?rvs.how:"blocked";\n', '    const char *how="blocked";\n'), 2),
                             (('    ix.end_why[0]=0;                         /* said in it', '    /* said in it'), 3)):
            self.assertEqual(len(self.verdict([edit])) - 1, failed, edit)

    def test_with_the_switch_off_not_one_line_is_different(self):
        """All that is printed of the same three walks by the engine and by one that asks the roads for no such end."""
        now, before = self.ran([], 'off'), self.ran([
            ('int stuck=rs_floor || !strcmp(reason,"blocked");', 'int stuck=!strcmp(reason,"blocked");'),
            ('    ix.end_why[0]=0;                         /* said in it', '    /* said in it')], 'off')
        self.assertIn('VERDICT: 6 passed, 0 failed', now)
        self.assertEqual(now.count('goto: done: failed: not reached: '), 3)
        self.assertEqual(now, before)


class Glue(unittest.TestCase):
    def setUp(self):
        self.text = glue()

    def test_only_an_end_he_is_stuck_at_is_taken_over(self):
        """Blocked, and not reached where a ledge or another floor is why: said by the place that ends so, just before it does, and
        of the next end alone."""
        self.assertEqual(self.text.count('rs_takes('), 3)            # its declaration, its one place, itself
        ends = function(self.text, 'static void fail(const char *reason,const char *fmt,...){')
        self.assertLess(ends.index('rs_takes('), ends.index('finish(outcome,detail);'))
        self.assertLess(ends.index('int stuck=rs_floor || '), ends.index('    rs_floor=0;\n'))
        self.assertEqual(re.findall(r'    rs_floor=1;\n *(?:if\(!floor_off\)\{\n *)?fail\("([a-z ]+)"', self.text), ['not reached'] * 2)
        self.assertEqual(len(re.findall(r'\brs_floor=', self.text)), 3)

    def test_off_in_a_new_game_and_never_saved(self):
        self.assertEqual(self.text.count('static int rd_stuck_on; '), 1)
        self.assertEqual(len(re.findall(r'\brd_stuck_on=', self.text)), 1)
        self.assertIn('if(on<2 && stuck)rd_stuck_on=on;', function(self.text, 'static void roads_command(void){'))

    def test_the_recovery_of_a_waypoint_walk_is_as_it_was(self):
        """What the driver does for a stuck walk hangs on rd.stuck, which no other run sets."""
        part = stuck_part(self.text)
        self.assertEqual(len(re.findall(r'\brd\.stuck=RS_(?:ASKS|WALKS)', self.text)), len(re.findall(r'\brd\.stuck=RS_(?:ASKS|WALKS)', part)))
        self.assertIn('return ix.path && !ix.map[0] && !wp.on && !rt.r.points', function(part, 'static int rs_wanted(void){'))
        for line in ('    if(rd.stuck)reach=AW_LR_END_NEAR;\n', '<=(rd.stuck?2*AW_LR_END_NEAR:reach)){rv_arrived(p);return;}\n',
                     '    if(!open && rd.stuck)open=AW_PathfindWayAhead('):
            self.assertEqual(self.text.count(line), 1, line)

    def test_what_was_only_checked_is_not_called_walked(self):
        for line in re.findall(r'say\("[^;]*;', stuck_part(self.text)):
            if 'checked' in line and 'could not be' not in line:
                self.assertRegex(line, 'not "?\n? *"?walked')

    def test_no_shortcut(self):
        """His own keys: nothing in it sets where he is."""
        self.assertIsNone(re.search(r'VectorCopy\([^;]*p->v\.origin\)|SV_LinkEdict|teleport_|noclip|movetype', stuck_part(self.text)))

    def test_the_totals_are_the_ones_documented(self):
        page = (ROOT / 'docs' / 'WAYPOINT_PATHS.md').read_text(encoding='utf-8')
        for line, words in ((LOOKS, '3600 frames of checks'), (PLANS, '12 plans'), ('#define RS_TRIES 6 ', '6 times stuck'),
                            ('#define RS_ROUNDS 12 ', '12 ways round along the roads')):
            self.assertEqual(self.text.count(line), 1, line)
            self.assertIn(words, ' '.join(page.split()))

    def test_its_files_are_released(self):
        listed = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('tests/test_goto_stuck.py', 'tests/aga_goto_stuck_test.c', 'tests/aga_goto_stuck_hold_test.c'):
            self.assertTrue(name in listed, name)


if __name__ == '__main__':
    unittest.main()
