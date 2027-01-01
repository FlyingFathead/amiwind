# SPDX-License-Identifier: GPL-3.0-only
"""The debug walk over the roads that passed in play, the engine's half (engine/aga/src/aw_interact.c, THE ROADS;
WALK-STUCK-NEAREST-ROAD-77). The part is compiled as it stands in the file (tests/aga_goto_roads_test.c), with the engine's
own reader and planner and real tables on disk: which runs ask for the roads; that every no (a table that is missing,
older, newer, damaged or made from another stretches table, no memory for the plan, a plan too long in the making) leaves
the run byte for byte as it was; that the one block and the file are given back before the walk goes on, whatever ends the
plan. The rules are held apart: tests/test_route_road_lut.py (the reader), tests/test_route_road_plan.py (the planner)."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))
import route_roads_fixture as fr  # noqa: E402
import route_stretches_fixture as fx  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
STRETCHES, ROADS = 'route-stretches.lut', 'route-roads.lut'
FIRST = '/* ---- THE ROADS THAT PASSED IN PLAY'
AFTER = '/* OPENING-HATCH-OUT-OF-REACH-DEV1-76: the grid route kept, never weighed'


def glue():
    return (SRC / 'aw_interact.c').read_text(encoding='latin-1')


def function(text, head):
    """the function that begins with HEAD, to its closing brace at the line's start"""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 2]


def parts(text):
    """the engine's file as the native test takes it: from its start to the run's state, and the roads' part"""
    state = text.index('static struct {\n    int stage,use,how')
    head = text[:text.index('\n} ix;\n', state) + 7]
    own = text.index('/* WALK-STUCK-NEAREST-ROAD-77 (aw_roadplan.h, THE ROADS below the recovery)')
    held = text[own:text.index('\n', text.index('static void rd_reset(void)', own)) + 1]
    return head, held + text[text.index(FIRST):text.index(AFTER)]


@unittest.skipIf(os.name == 'nt' or not shutil.which('cc'), 'a Linux C compiler')
class Asks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.program = cls.built(glue(), 'roads')
        cls.good = cls.folder('good', fr.small(), fr.stretches())

    @classmethod
    def built(cls, text, name):
        folder = Path(cls.tmp.name) / name
        folder.mkdir()
        head, part = parts(text)
        (folder / 'goto_roads_head.h').write_text(head, encoding='latin-1')
        (folder / 'goto_roads_glue.h').write_text(part, encoding='latin-1')
        done = subprocess.run(
            ['cc', '-std=gnu89', '-O1', '-w', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I' + str(folder),
             '-I' + str(SRC), str(ROOT / 'tests' / 'aga_goto_roads_test.c'), str(SRC / 'aw_roadplan_rules.c'),
             str(SRC / 'aw_routenet_rules.c'), '-lm', '-o', str(folder / 'run')], capture_output=True, text=True)
        if done.returncode:
            raise AssertionError(done.stderr[-3000:])
        return folder / 'run'

    @classmethod
    def folder(cls, name, roads=None, stretches=None):
        folder = Path(cls.tmp.name) / ('tables_' + name)
        folder.mkdir()
        if roads is not None:
            (folder / ROADS).write_bytes(roads)
        if stretches is not None:
            (folder / STRETCHES).write_bytes(stretches)
        return folder

    def run_case(self, case, folder=None, program=None):
        return subprocess.run([str(program or self.program), str(folder or self.good), case], capture_output=True,
                              text=True)

    def passes(self, case, folder=None, program=None, name=''):
        got = self.run_case(case, folder, program)
        self.assertEqual((got.returncode, got.stdout[-3:]), (0, 'ok\n'), name + got.stderr[-2000:])
        return got.stdout[:-3]

    def broken(self, case, changes):
        """each (old, new) of the engine's text fails the case the text as it is passes"""
        self.passes(case)
        text = glue()
        for k, (old, new) in enumerate(changes):
            self.assertEqual(text.count(old), 1, old)
            program = self.built(text.replace(old, new), 'broken_%s_%d' % (case, k))
            self.assertNotEqual(self.run_case(case, None, program).returncode, 0, old)

    def test_who_asks_and_who_does_not(self):
        ask = 'return ix.path && !ix.map[0] && !wp.on && !rt.r.points && !ix.lr_regrid && !falls_back() && outdoors();'
        self.broken('asks', [
            (ask, ask.replace(part, '')) for part in ('ix.path && ', '!ix.map[0] && ', '!wp.on && ', '!rt.r.points && ',
                                                      '!ix.lr_regrid && ', '!falls_back() && ', ' && outdoors()')] + [
            ('    if(rd.asked || !rd_wanted())return 0;\n', '    if(!rd_wanted())return 0;\n'),
            (' || !AW_VRFar(from,to))return 0;', ')return 0;'),
            ('    if(s)fclose(s);\n', '    if(!s)fclose(s);\n'),
            ("    if(!ix.spot)at[2]-=p->v.mins[2];   /* the roads'", "    at[2]-=p->v.mins[2];   /* the roads'")])

    def test_a_table_that_is_none_leaves_the_run_as_it_was(self):
        words = {'MISSING': 'not on this disk', 'OLD': 'an older version', 'NEWER': 'a newer version',
                 'PAIR': 'made from another validated stretches table', 'BIG': 'more memory than a plan may',
                 'SHORT': 'shorter', 'NOT_A_TABLE': 'not a roads table', 'COUNTS': 'its counts', 'SIZE': 'its size',
                 'HASH': '', 'JUNCTION_BAD': '', 'JOIN_BAD': '', 'PLACE_BAD': ''}     # the last four while it is read
        seen = set()
        for name, (data, why) in fr.variants().items():
            if why == 'OK':
                continue
            seen.add(why)
            out = self.passes('none', self.folder('road_' + name, data, fr.stretches()), name=name)
            self.assertIn('none to plan over this session (%s: ' % ROADS, out, name)
            self.assertIn(words[why], out, name)
            self.assertEqual(out.count('\n'), 1 if words[why] else 2, name)     # the second: that the plan began
        self.assertEqual(seen, set(words))

    def test_stretches_that_are_no_table_the_same(self):
        good = fr.stretches()
        cases = {'missing': None, 'short': good[:20], 'damaged': good[:40] + bytes([good[40] ^ 1]) + good[41:],
                 'other': fx.table([('road_x', 1, 2, 2)], [(0, 1, 2, 0, [(0, 0, 76), (900, 0, 76)])])}
        for name, data in cases.items():
            out = self.passes('none', self.folder('stretch_' + name, fr.small(), data), name=name)
            self.assertIn('none to plan over this session (%s: ' % (ROADS if name == 'other' else STRETCHES), out, name)

    def test_a_plan_over_frames_then_the_walk_as_it_was(self):
        over, grid, beside, none = self.passes('plans').splitlines()
        # 150 to the road, 3000 along it, 150 from it; without it straight there, 3000 no walk has passed but where two
        # other roads cross it
        self.assertIn('roads: over the roads: over them 3300 long, 300 of it where no walk passed, 0 joins, 150 to the first '
                      'and 150 from the last; without them 3000 long, 2', over)
        # the grid's way: 850 south, 2600 east, 939 on from its end to the target
        self.assertIn('roads: over the roads: over them 3300 long', grid)
        self.assertRegex(grid, r'without them 4389 long, 4\d\d\d of it where no walk passed')
        self.assertIn('roads: the way without them is the cheaper: ', beside)
        self.assertIn('without them 3000 long, 0 of it where no walk passed', beside)
        self.assertIn('roads: no road near enough to both (', none)
        zero = '    cmd->forwardmove=cmd->sidemove=cmd->upmove=0;\n    st=AW_VRPlanStep('
        self.broken('plans', [
            ('    AW_InteractHold(held);\n    plan_route(p);\n', '    plan_route(p);\n'),
            (zero, '    st=AW_VRPlanStep('),
            ('    AW_PathfindFree();\n    rd.began', '    rd.began'),
            ('    if(rd.plan)free(rd.plan);\n', ''),
            ('    if(rd.f)fclose(rd.f);\n', ''),
            ('        VectorCopy(s->at,at);at[2]-=p->v.mins[2];\n', '        VectorCopy(s->at,at);\n'),
            ('    AW_VRPlanToday(rd.plan,to);\n', '')])

    def test_no_block_no_plan(self):
        out = self.passes('refused')
        self.assertRegex(out, r'^goto: roads: not planned: \d{4,5} bytes wanted, the largest free block 5000: ')
        small = self.built(glue().replace('#define RD_BLOCK_MOST 131072\n', '#define RD_BLOCK_MOST 1000\n'), 'small_block')
        self.assertIn('bytes wanted, more than a plan may take, the largest', self.passes('refused', None, small))

    def test_a_plan_too_long_in_the_making(self):
        late = self.built(glue().replace('#define RD_FRAMES 600\n', '#define RD_FRAMES 1\n'), 'late')
        self.assertIn('roads: not planned within 1 frames: ', self.passes('late', None, late))

    def test_what_stops_a_run_throws_its_plan_away(self):
        self.broken('stops', [('AW_SceneStarting() || strcmp(sv.name,ix.scene) || !game_has_keys() || AW_PlayerDead()){\n'
                               '        rd_drop();', drop) for drop in (
            'strcmp(sv.name,ix.scene) || !game_has_keys() || AW_PlayerDead()){\n        rd_drop();',
            'AW_SceneStarting() || !game_has_keys() || AW_PlayerDead()){\n        rd_drop();',
            'AW_SceneStarting() || strcmp(sv.name,ix.scene) || AW_PlayerDead()){\n        rd_drop();',
            'AW_SceneStarting() || strcmp(sv.name,ix.scene) || !game_has_keys()){\n        rd_drop();',
            'AW_SceneStarting() || strcmp(sv.name,ix.scene) || !game_has_keys() || AW_PlayerDead()){\n        rd_free();')])

    def test_a_fight_takes_the_block_and_the_plan_is_made_anew(self):
        self.broken('fights', [('if(rd.plans<RD_PLANS)rd.asked=0;}', 'rd.asked=0;}'),
                               ('    rd.let_go=0;\n    if(rd.plan)rd_free();', '    if(rd.plan)rd_free();')])


class Glue(unittest.TestCase):
    def setUp(self):
        self.text = glue()

    def test_the_question_stands_before_anything_the_plan_changes(self):
        plan = function(self.text, 'static void plan_route(edict_t *p){')
        self.assertEqual(self.text.count('rd_ask('), 2)
        at = plan.index('if(rd_ask(p,goal))return;')
        for later in ('ix.plans++', 'ix.plan_left=', 'ix.window=', 'ix.lr_plan_goal', 'AW_PathfindPlan(', 'stage('):
            self.assertLess(at, plan.index(later), later)
        self.assertEqual(re.findall(r'\bix\.\w+\s*(?:=[^=]|\+\+)', plan[:at]), ['ix.plan_box=1'])

    def test_no_plan_outlives_its_run(self):
        for head in ('static void finish(const char *outcome,const char *detail){', 'static void command(int use){',
                     'static void interact_reset(int new_game){'):
            self.assertIn('rd_reset();', function(self.text, head), head)

    def test_a_plan_is_held_where_a_walk_is(self):
        # after a fight's, a fall's and a box's hold and before the stage's own frame; a fight takes its block; the holds
        # move its clock
        frame = function(self.text, 'static void ix_frame(usercmd_t *cmd){')
        order = [frame.index(x) for x in ('if(fb_hold(cmd))return;', 'if(down_hold(cmd))return;', 'if(box_hold(cmd))return;',
                                          'if(rd_hold(p,cmd))return;', 'AW_PathfindTrailAdd(p);', 'switch(ix.stage){')]
        self.assertEqual(order, sorted(order))
        self.assertIn('rd_let_go();', function(self.text, 'static void fb_begin(void){'))
        self.assertIn('if(rd.began!=0)rd.began+=seconds;', function(self.text, 'void AW_InteractHold(double seconds){'))
        self.assertIn('if(rd.began!=0)rd.began+=down;', function(self.text, 'static int down_hold(usercmd_t *cmd){'))

    def test_its_files_are_released(self):
        listed = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('tests/test_goto_roads.py', 'tests/aga_goto_roads_test.c'):
            self.assertTrue(name in listed, name)


if __name__ == '__main__':
    unittest.main()
