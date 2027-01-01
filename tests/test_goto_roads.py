# SPDX-License-Identifier: GPL-3.0-only
"""The debug walk over the roads that passed in play, the engine's half (engine/aga/src/aw_interact.c, THE ROADS;
WALK-STUCK-NEAREST-ROAD-77). The part is compiled as it stands in the file (tests/aga_goto_roads_test.c), with the engine's
own reader and planner and real tables on disk: which runs ask for the roads; that every no (a table that is missing,
older, newer, damaged or made from another stretches table, no memory for the plan, a plan too long in the making) leaves
the run byte for byte as it was; that the one block and the file are given back before the walk goes on, whatever ends the
plan; that a way over the roads is checked on the ground in the direction it is gone, that what is shut is refused in that
direction and planned again without, a bounded number of times, and that nothing not checked is left to be walked. The rules
are held apart: tests/test_route_road_lut.py (the reader), tests/test_route_road_plan.py (the planner and the way's pieces),
tests/test_local_route.py (a line of places judged on the ground)."""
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
import route_road_lut as T  # noqa: E402
import route_roads_fixture as fr  # noqa: E402
import route_stretch_lut as S  # noqa: E402
import route_stretches_fixture as fx  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
STRETCHES, ROADS = 'route-stretches.lut', 'route-roads.lut'
FIRST = '/* ---- THE ROADS THAT PASSED IN PLAY'
AFTER = '/* ---- THE STUCK WALK'


def roads(*walks):
    """(roads, stretches) of road_a, WALKS[0] and then WALKS[1] east along it, and road_b, the rest"""
    rows = [(k > 1, k + 1 if k < 2 else k - 1, k + 2 if k < 2 else k, 0, fr.moved(p, fr.HERE)) for k, p in enumerate(walks)]
    st = fr.stretches(['road_a', 'road_b'], [(int(r),) + tuple(more) for r, *more in rows], [3, len(walks) - 1])
    return T.table_of(st)[0], st


# the way the check's cases go: road_a walked 2000 to the east, road_b, from 200 beside its end 1980 to the north, walked
# the other way
GROUND = [fr.line(0, 0, 1000, 0), fr.line(1000, 0, 2000, 0)] + [
    fr.line(2200, 165 * k, 2200, 165 * (k - 1), step=55) for k in range(12, 0, -1)]
# road_b 20 beside road_a's end
NEAR = GROUND[:2] + [[(x - 180, y, z) for x, y, z in leg] for leg in GROUND[2:]]
# the same way, its places at no round number, and road_a's second leg walked from 38 beside the first
ONE, TWO = fr.line(3, 5, 1003, 5), fr.line(1041, 9, 2041, 9, 80)
OTHER = [fr.line(2207, 165 * k + 3, 2207, 165 * (k - 1) + 3, step=55) for k in range(12, 0, -1)]


def glue():
    return (SRC / 'aw_interact.c').read_text(encoding='latin-1')


def following(text):
    """TEXT with the check going on from nearer by, which is off in the game until the walk goes over the roads"""
    off = '#define RD_FOLLOW 0 '
    if text.count(off) != 1:
        raise AssertionError('RD_FOLLOW is not off')
    return text.replace(off, '#define RD_FOLLOW 1 ')


def function(text, head):
    """the function that begins with HEAD, to its closing brace at the line's start"""
    at = text.index(head)
    return text[at:text.index('\n}\n', at) + 2]


FLAGS = ['-std=gnu89', '-O1', '-w', '-fsanitize=undefined', '-fno-sanitize-recover=all', '-U_FORTIFY_SOURCE']
ENGINE = ('aw_roadplan_rules', 'aw_routenet_rules', 'aw_localroute')
LINKED = ['-Wl,--wrap=fread', '-lm']    # the test counts what is read: every fread by that name, none by the fortified one


def parts(text):
    """the engine's file as the native test takes it: from its start to the run's state, the roads' part, and the run's frame
    with two of the holds that come before the roads'"""
    state = text.index('static struct {\n    int stage,use,how')
    head = text[:text.index('\n} ix;\n', state) + 7]
    own = text.index('/* WALK-STUCK-NEAREST-ROAD-77 (aw_roadplan.h, THE ROADS below the recovery)')
    held = text[own:text.index('\n}\n', text.index('static void rd_said(edict_t *p){', own)) + 3]
    rules = (SRC / 'aw_interact_rules.c').read_text(encoding='latin-1')
    return head, held + text[text.index(FIRST):text.index(AFTER)], '\n'.join(
        function(file, name) + '\n' for file, name in (
            (rules, 'int AW_InteractScreen('), (rules, 'int AW_InteractBoxHold('), (rules, 'void AW_InteractWalkStart('),
            (text, 'static int down_hold(usercmd_t *cmd){'), (text, 'static int box_hold(usercmd_t *cmd){'),
            (text, 'static void ix_frame(usercmd_t *cmd){\n')))


def laid(text, folder):
    """the parts of TEXT as the files the native test includes, in FOLDER"""
    for name, part in zip(('head', 'glue', 'frame'), parts(text)):
        (folder / ('goto_roads_%s.h' % name)).write_text(part, encoding='latin-1')


@unittest.skipIf(os.name == 'nt' or not shutil.which('cc'), 'a Linux C compiler')
class Asks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.engine = [str(Path(cls.tmp.name) / (name + '.o')) for name in ENGINE]      # the engine's own files, once
        for name, out in zip(ENGINE, cls.engine):
            subprocess.run(['cc', *FLAGS, '-I' + str(SRC), '-c', str(SRC / (name + '.c')), '-o', out], check=True)
        cls.program = cls.built(glue(), 'roads')
        cls.follow = cls.built(following(glue()), 'follow')
        cls.good = cls.folder('good', fr.small(), fr.stretches())
        cls.way = cls.folder('way', *roads(*GROUND))
        cls.places = [p['at'] for p in T.read_table(roads(*GROUND)[0])['places']]
        cls.two = cls.folder('two', *roads(ONE, TWO, *OTHER))
        cls.near = cls.folder('near', *roads(*NEAR))

    @classmethod
    def built(cls, text, name):
        folder = Path(cls.tmp.name) / name
        folder.mkdir()
        laid(text, folder)
        done = subprocess.run(
            ['cc', *FLAGS, '-I' + str(folder), '-I' + str(SRC), str(ROOT / 'tests' / 'aga_goto_roads_test.c'), *cls.engine,
             *LINKED, '-o', str(folder / 'run')], capture_output=True, text=True)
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

    def broken(self, case, changes, folder=None, follow=False):
        """each (old, new) of the engine's text fails the case the text as it is passes"""
        self.passes(case, folder, self.follow if follow else None)
        text = following(glue()) if follow else glue()
        for k, (old, new) in enumerate(changes):
            self.assertEqual(text.count(old), 1, old)
            program = self.built(text.replace(old, new), 'broken_%s_%d' % (case, k))
            self.assertNotEqual(self.run_case(case, folder, program).returncode, 0, old)

    def test_who_asks_and_who_does_not(self):
        ask = 'return ix.path && !ix.map[0] && !wp.on && !rt.r.points && !ix.lr_regrid && !falls_back() && outdoors();'
        self.broken('asks', [
            (ask, ask.replace(part, '')) for part in ('ix.path && ', '!ix.map[0] && ', '!wp.on && ', '!rt.r.points && ',
                                                      '!ix.lr_regrid && ', '!falls_back() && ', ' && outdoors()')] + [
            ('    if(rd.asked || !rd_wanted() || ', '    if(!rd_wanted() || '),
            (' || !AW_VRFar(from,to))return 0;', ')return 0;'),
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
        over, open_, grid, open_too, beside, none = self.passes('plans').splitlines()
        for line in (open_, open_too):
            self.assertIn('roads: checked on the ground, not walked: all of it, 3 pieces of the way open, 0 of them by a way round (', line)
        # 150 to the road, 3000 along it, 150 from it; without it straight there, 3000 no walk has passed but where two
        # other roads cross it
        self.assertIn('roads: over the roads: over them 3300 long, 300 of it where no walk passed, '
                      '0 along roads against their walks, 0 joins, 150 to the first '
                      'and 150 from the last; without them 3000 long, 2', over)
        # the grid's way: 850 south, 2600 east, 939 on from its end to the target
        self.assertIn('roads: over the roads: over them 3300 long', grid)
        self.assertRegex(grid, r'without them 4389 long, 4\d\d\d of it where no walk passed')
        self.assertIn('roads: the way without them is the cheaper: ', beside)
        self.assertIn('without them 3000 long, 0 of it where no walk passed', beside)
        self.assertIn('roads: no road near enough to both (', none)
        zero = '    cmd->forwardmove=cmd->sidemove=cmd->upmove=0;\n    if(rd.check)'
        self.broken('plans', [
            ('    AW_InteractHold(held);\n    if(rd.stuck)rs_on(p);else', '    if(rd.stuck)rs_on(p);else'),
            (zero, '    if(rd.check)'),
            ('    AW_PathfindFree();\n    rd.began', '    rd.began'),
            ('    if(rd.plan)free(rd.plan);\n', ''),
            ('    if(rd.f)fclose(rd.f);\n', ''),
            ('    if(rd.s)fclose(rd.s);\n', ''),
            ('        VectorCopy(s->at,at);at[2]-=p->v.mins[2];\n', '        VectorCopy(s->at,at);\n'),
            ('    if(!rd.stuck)AW_VRPlanToday(rd.plan,to);\n', '')])

    def test_no_block_no_plan(self):
        self.broken('refused', [('    rd_free();\n    return 0;\n}\n/* what was searched', '    return 0;\n}\n/* what was searched')])
        out = self.passes('refused')
        self.assertRegex(out, r'^goto: roads: not planned: \d{4,5} bytes wanted, the largest free block 5000: ')
        small = self.built(glue().replace('#define RD_BLOCK_MOST 131072\n', '#define RD_BLOCK_MOST 1000\n').replace(
            '[sizeof(rd_check_t)<=RD_BLOCK_MOST?1:-1]', '[1]'), 'small_block')
        self.assertIn('bytes wanted, more than a plan may take, the largest', self.passes('refused', None, small))

    def test_a_plan_too_long_in_the_making(self):
        late = self.built(glue().replace('#define RD_FRAMES 600\n', '#define RD_FRAMES 1\n'), 'late')
        self.assertIn('roads: not planned within 1 frames: ', self.passes('late', None, late))

    def test_what_stops_a_run_throws_its_plan_away(self):
        self.broken('stops', [
            ('    if(!game_has_keys() || AW_PlayerDead()){\n        rd_drop(', '    if(AW_PlayerDead()){\n        rd_drop('),
            ('    if(!game_has_keys() || AW_PlayerDead()){\n        rd_drop(', '    if(!game_has_keys()){\n        rd_drop('),
            ('    same=!AW_SceneStarting() && !strcmp(sv.name,rd.scene);\n', '    same=!AW_SceneStarting();\n'),
            ('    if(rd.stuck || rd.plans<RD_PLANS)rd.asked=0;\n    say(', '    say(')])

    def test_a_fight_takes_the_block_and_the_plan_is_made_anew(self):
        self.broken('fights', [('    if(rd.stuck || rd.plans<RD_PLANS)rd.asked=0;\n    say(', '    rd.asked=0;\n    say('),
                               ('    rd.let_go=0;\n    if(rd.plan || rd.check)rd_free();',
                                '    if(rd.plan || rd.check)rd_free();')])

    def check(self, case, changes=(), program=None, folder=None, follow=False):
        if changes:
            self.broken(case, changes, folder or self.way, follow)
        return self.passes(case, folder or self.way, self.follow if follow else program)

    def test_the_way_is_checked_piece_by_piece(self):
        begun, over, all_, round_ = self.check('open', [
            # nothing checked; a stretch a walk went asked about too; a way round never searched
            ('        if(rd_check_begin(p)){\n', '        if(0){\n'),
            ('how&AW_VR_LEG_AGAINST?AW_LR_LINE_WALKED:AW_LR_LINE_OPEN)', 'AW_LR_LINE_WALKED)'),
            ('        else rd_round_begin(p);\n', '        else rd_shut(p,"");\n'),
            # what it held, said without the block its way round took
            ('        if(largest<c->least)c->least=largest;\n', '')]).splitlines()
        self.assertIn('over them 4772 long, 792 of it where no walk passed, 1980 along roads against their walks, 1 join, 300 to '
                      'the first and 292 from the last; without them ', over)
        self.assertRegex(all_, r'all of it, 5 pieces of the way open, 0 of them by a way round \(\d+ probes, \d+ frames\)$')
        self.assertRegex(round_, r'all of it, 5 pieces of the way open, 1 of them by a way round \(\d+ probes, \d+ frames\)$')

    def shut(self, out, words):
        """(from, to) of the one refusal OUT says, WORDS with two numbers"""
        got = re.findall(words + ' is shut in that direction at local [-0-9 ]+: (.*); planned again without it', out)
        self.assertEqual(len(got), 1, out)
        return self.places[int(got[0][0])][:2], self.places[int(got[0][1])][:2], got[0][2]

    def test_a_join_that_is_shut_is_refused_that_way_and_planned_again(self):
        out = self.check('join', [
            ('AW_VRPlanBegin(rd.plan,&rd.roads,from,to,rd.refused,rd.nrefused);',
             'AW_VRPlanBegin(rd.plan,&rd.roads,from,to,NULL,0);'),
            ('    if(again)rd.asked=0;\n', '')])
        a, b, why = self.shut(out, r'the join from place (\d+) to place (\d+)')
        self.assertEqual((a, b), ((22000, 20000), (22208, 20000)))         # as the place rows have them, to 16 units
        self.assertRegex(why, r'^the map, no way round \(\d+ probes, \d+ frames\)$')

    # a search's end taken for the place it was asked for
    TAKEN = ('{c->closing=1;c->passed=c->line.k;AW_LocalLineAt(&c->line,at);return;}\n',
             '{c->rounds++;AW_LocalLineFrom(&c->line,c->line.k+1);return;}\n')

    def test_a_way_round_is_one_only_where_its_end_leads_to_the_place(self):
        """A search ends within 6 units of what it was asked for, and that may be where it began: a join of 20 with a rail
        across its middle was open both ways without a step made."""
        out = self.check('short', [self.TAKEN], folder=self.near)
        self.assertEqual(len(re.findall(r'the join from place \d+ to place \d+ is shut in that direction', out)), 4)
        self.assertNotIn('all of it', out)

    def test_an_end_before_the_rail_is_left_for_one_behind_it(self):
        out = self.check('shorter', [
            self.TAKEN,
            ('c->searching=AW_PathfindLocalNotThere();', 'c->searching=0;'),       # no other end looked for
            ('        else if(c->closing){  ', '        else if(0){  ')])            # the same way round searched again
        self.assertEqual((out.count(' is shut in that direction'), out.count('all of it')), (3, 3))
        self.assertIn('rise, no way round', out)

    def test_what_is_left_from_a_search_to_the_place_counts(self):
        self.check('longer', [
            ('length=(s->length+(left>0?left:0))/AW_MOVE_UNIT_SCALE;', 'length=s->length/AW_MOVE_UNIT_SCALE;')])

    def test_no_way_round_leads_over_a_ledge(self):
        """The search steps over a place no one stands on, between two points of its lattice: the very one that closed the
        straight line."""
        out = self.check('ledge', [
            ('        AW_PathfindLocalLooks(', '    if(0)AW_PathfindLocalLooks('),
            ('if(length<=most && !s->ledge_kept){', 'if(length<=most){')])
        self.assertEqual((out.count(' is shut in that direction'), out.count('all of it')), (2, 2))

    def test_ground_not_loaded_where_a_ledge_is_looked_for_is_neither_open_nor_shut(self):
        out = self.check('unknown', [
            ('            if(s->unlooked){ ', '            if(0){ ')])
        self.assertEqual(out.count('(its ground is not loaded yet), 2 pieces of the way open'), 2)
        self.assertEqual(out.count('(a ledge on its way round could not be looked for), 2 pieces of the way open'), 1)

    def test_a_search_that_could_not_tell_refuses_nothing(self):
        out = self.check('untold', [('    return s->spent || (', '    return ('),
                                    ('    if(st!=AW_LR_FOUND && untold){\n', '    if(0){\n')])
        self.assertRegex(out, r'as far as the way from the road at its place \d+ to the target \(its search ended before it '
                              r'could tell\), 4 pieces of the way open')

    def test_the_runs_end_says_what_was_planned_beside_what_was_walked(self):
        first, second, third = self.check('end', [
            ('    if(rd.seen && d<=RD_JUMP)rd.walked+=d;\n', '    rd.walked+=d;\n'),        # a teleport walked
            ('rd.shut++;if(c->piece.kind==AW_VR_GO_JOIN)rd.joins++;\n', '\n'),          # no refusal counted
            ('    rd.way=-1;rd.walked=0;rd.seen=0;\n', ''),
            ('        rd.way=a->way;rd.length=a->length;rd.unknown=a->unknown;\n', '')]).splitlines()
        self.assertEqual(first, "goto: roads: at the run's end: 1 plan, 0 pieces refused, 0 of them joins; the last plan: over the "
                         'roads, 4772 long over them, 792 of it where no walk passed, %s without them, all of it checked '
                         "open, not walked; walked since, not over the roads: 700 (the original's units)" % (
                             re.search(r'passed, (\d+ and \d+) without', first).group(1)))
        self.assertRegex(second, "at the run's end: 2 plans, 1 piece refused, 1 of them join; the last plan: ")
        self.assertRegex(second, 'walked since, not over the roads: 0 ')
        self.assertIn("at the run's end: 1 plan, 0 pieces refused, 0 of them joins; the last plan: not made to its end; ", third)

    def test_a_road_against_its_walk_is_refused_where_it_is_shut(self):
        a, b, why = self.shut(self.check('back', [
            ('row=c->legs.from+(long)leg*c->legs.dir;', 'row=c->piece.to;')]),
            r'the road from place (\d+) to place (\d+), against its walk')
        self.assertEqual((a, b), ((22208, 21152), (22208, 21328)))          # the leg the wall is reached on, going north

    def test_what_is_checked_goes_from_one_walks_own_place_to_anothers(self):
        """There and back over the same two roads: the way to the road, the join, the way from it, the ground between two
        walks of a road, and the road that is gone against its walk, sample by sample; nothing of the other."""
        def at(p):
            return p[0] + fr.HERE[0], p[1] + fr.HERE[1], p[2]
        rows = [[int(v) for v in line.split()] for line in self.check('exact', folder=self.two).splitlines() if line != 'ok']
        got = [[(tuple(r[1:4]), tuple(r[4:7])) for r in rows if r[0] == k] for k in (0, 1)]
        here, there = (20000, 19700, 76), (22500, 21980, 76)
        a, b = [at(p) for p in ONE + TWO], [at(p) for p in OTHER[0] + [p for leg in OTHER[1:] for p in leg[1:]]]
        off, on = b.index(got[0][2][1]), b.index(got[1][1][0])              # the join is one of several as near
        self.assertEqual((off, on), (len(b) - 4, len(b) - 4))
        self.assertEqual(got[0], [(here, a[0]), (at(ONE[-1]), at(TWO[0])), (a[-1], b[off])] +
                         list(zip(b[off::-1], b[off - 1::-1])) + [(b[0], there)])
        self.assertEqual(got[1], [(there, b[0]), (b[on], a[-1])] + list(zip(a[::-1], a[-2::-1])) + [(a[0], here)])

    def test_the_ground_between_two_walks_of_a_road_is_checked(self):
        out = self.check('between', [
            # taken for walked; the leg after it refused going back
            ('(how&AW_VR_LEG_OFFSET?0:', '('),
            ('row=c->legs.from+(long)leg*c->legs.dir;', 'row=c->legs.from+(long)AW_VRLegOf(&c->legs,c->line.k)*c->legs.dir;')],
            folder=self.two)
        self.assertRegex(out, r'the road from place \d+ to place \d+, between two walks is shut in that direction')

    def test_a_target_no_road_leads_to_ends_after_as_many_plans_as_a_run_makes(self):
        out = self.check('exits', [
            ('far && rd.nrefused<AW_VR_REFUSED && rd.plans<RD_PLANS && rd.looked<RD_LOOKS;', 'far && rd.looked<RD_LOOKS;'),
            # the tables opened anew for each plan and each check: read through again in the frame each begins in
            ('    if(rd.f && rd.s)return 1;\n', '    rd_close();\n')])
        self.assertEqual(out.count('; planned again without it\n'), 5)
        self.assertEqual(out.count('; as many plans as a run makes: it goes as without them\n'), 1)

    def test_a_target_on_another_floor_is_not_reached_under_it(self):
        self.check('floors', [('ix.spot || ix.being || ix.plan_box?AW_LR_LEVEL:-1;', '-1;')])

    def test_ground_not_loaded_is_neither_open_nor_shut(self):
        out = self.check('far', [
            ('        if(c->line.kind==AW_LR_UNLOADED)rd_not_loaded(p);\n        else if', '        if'),
            ('dark=s->closed[AW_LR_UNLOADED]>0', 'dark=0')])
        self.assertRegex(out, r'as far as the join from place \d+ to place \d+ \(its ground is not loaded yet\), 2 pieces of '
                              r'the way open, 0 of them by a way round')

    def test_the_check_goes_on_from_nearer_by(self):
        """Off in the game until the walk goes over the roads: then where he comes to the end of what was found open."""
        self.check('off')
        self.assertNotEqual(self.run_case('off', self.way, self.follow).returncode, 0)
        out = self.check('nearer', [
            ('    if(!again && (', '    if(('),                          # the piece it ended in left out
            ('        rd.more=1;rd.next=c->piece;rd.next_at=k;\n', '        rd.more=1;rd.next=c->piece;rd.next_at=c->at;\n'),
            ('    if(!rd.plan && !rd.check && !rd.more && !walks)return;\n', '    if(!rd.plan && !rd.check && !walks)return;\n'),
            ('    if(!game_has_keys() || AW_PlayerDead()){\n        rd_drop(', '    if(AW_PlayerDead()){\n        rd_drop('),
            ('    if(!game_has_keys() || AW_PlayerDead()){\n        rd_drop(', '    if(!game_has_keys()){\n        rd_drop('),
            (' && fabs(at[2]-rd.spot[2])<=AW_LR_LEVEL/AW_MOVE_UNIT_SCALE;', ';'),
            ('    rd_free();rd.nruns=rd.open=rd.more=0; ', '    rd_free(); ')], follow=True)
        first, *on = out.splitlines()[2:]
        self.assertRegex(first, r'as far as the join from place \d+ to place \d+ \(its ground is not loaded yet\), 2 pieces of '
                                r'.*; the rest from nearer by, at local 5250 5500 19$')
        self.assertRegex('\n'.join(on), r'all of it, 5 pieces of the way open')
        self.assertRegex(out, r'the join from place \d+ to place \d+ is shut in that direction at local .*; the target is near: '
                              r'it goes as without them')

    def test_a_way_further_than_a_search_reaches_is_gone_in_parts(self):
        out = self.check('parts', [
            ('    return rd.paid-rd.gone;\n', '    return rd.paid;\n'),
            ('            rd.gone+=s->length/AW_MOVE_UNIT_SCALE;\n', ''),
            ('        if(part || rd.gone>0){\n', '        if(part){\n'),
            ('        c->lattice=rd_parts(c)?RD_THERE_LATTICE:c->lattice+1;\n    }\n', '        break;\n    }\n'),
            ('rd_flat(p->v.origin,to)<=AW_VR_FAR)most=length;', '0)most=length;'),
            ('rd_untold(s,rd.gone>0?rd.gone+rd.paid:c->most)', 'rd_untold(s,c->most)'),
            ('if(rd_parts(c))for(k=1;k<s->looked;k++)', 'for(k=1;k<1;k++)'),
            ('for(k=1;k<s->looked;k++)', 'for(k=1;k<s->points;k++)'),
            (' && !rd_parts(c))rd_more(', ' && 0)rd_more('),              # searched before he is there
            ('        rd.gone+=rd_flat(c->line.from,to);\n', '')], folder=self.good, follow=True)
        self.assertEqual(out.count('all of it, 3 pieces of the way open'), 4)
        self.assertRegex(out, r'\(a ledge on its way round could not be looked for\), 2 pieces .*; the rest from nearer by, at')
        self.assertIn('(further than a search reaches from there), 2 pieces', out)
        self.assertIn('(further than a search reaches, open as far as one comes), 2 pieces', out)
        self.assertEqual(out.count('(what a search finds from there is longer than was paid for, or over a ledge)'), 3)
        self.assertRegex(out, r'the way from the road at its place \d+ to the target is shut in that direction at local .*: '
                              r'.*, no way round')

    def test_the_routes_of_a_way_are_told_by_name(self):
        """Off by default. Which way their walk went is said of each, and a leg gone the other way is never called walked."""
        self.assertEqual(glue().count('static int rd_names_on; '), 1)
        self.assertEqual(len(re.findall(r'\brd_names_on=', glue())), 1)
        out = self.check('names', [
            ('    if(rd.check->naming){rd_names_frame(p);return;}\n    rd.check->frames++;rd.looked++;\n',
             '    rd.check->frames++;rd.looked++;\n    if(rd.check->naming){rd_names_frame(p);return;}\n'),
            ('            if(rd_names_on){\n', '            {\n')])
        there, back = (line for line in out.splitlines() if 'the routes of that way' in line)
        self.assertEqual(there, 'goto: roads: the routes of that way, in order: 300 to the first road; road_a 1 to 3, as walked, '
                                '2000 long; a join, 208 long; road_b 13 to 1, against its walk, 1980 long; 292 from there to the '
                                "target (the points of each route's file; the original's units)")
        self.assertEqual(back, 'goto: roads: the routes of that way, in order: 292 to the first road; road_b 1 to 13, as walked, '
                               '1980 long; a join, 208 long; road_a 3 to 1, against its walk, 2000 long; 300 from there to the '
                               "target (the points of each route's file; the original's units)")
        self.assertLess(out.index(there), out.index('checked on the ground, not walked'))
        # a line that holds no more: said, and on in the next one, every part once
        short = self.built(glue().replace('char text[1100];} rd_names_t;', 'char text[64];} rd_names_t;'), 'short_line')
        lines = [line for line in self.check('names', program=short).splitlines() if 'the routes of that way' in line]
        self.assertGreater(len(lines), 4)
        head, tail = 'goto: roads: the routes of that way, in order: ', " (the points of each route's file; the original's units)"
        told = ''.join(line[len(head):-len(tail)].replace('; it goes on', '; ') for line in lines)
        self.assertEqual(told, ''.join(line[len(head):-len(tail)] for line in (there, back)))
        # no more frames than a plan's
        frames = '    if(st==AW_VR_MORE && w->frames<RD_FRAMES)return;\n'
        self.assertEqual(glue().count(frames), 1)
        slow = self.built(glue().replace(frames, frames.replace('RD_FRAMES', '3')), 'slow_names')
        self.assertRegex(self.check('slow', program=slow), r'; the rest not read within \d frames \(the points')

    def test_walks_that_are_damaged_have_no_names(self):
        table, stretches = roads(*GROUND)
        data = bytearray(stretches)
        for cell in S.read_table(stretches)['cells']:
            data[cell['at'] + 21] ^= 1                              # a sample: no cell is what its hash says
        self.check('damaged', folder=self.folder('damaged', table, bytes(data)))

    def test_what_was_not_checked_is_not_open(self):
        out = self.check('memory', [('        rd.nruns=0;\n    }\n    rd_go_on(p);', '    }\n    rd_go_on(p);')])
        self.assertRegex(out, r'roads: not checked on the ground: its \d{5} bytes could not be allocated: it goes as without')
        self.assertIn('(no memory for a way round), 2 pieces of the way open', out)
        self.assertEqual(glue().count('#define RD_LOOKS 1800 '), 1)
        few = self.built(glue().replace('#define RD_LOOKS 1800 ', '#define RD_LOOKS 30 '), 'few_frames')
        self.assertIn("(as many frames as a run's checks take)", self.check('frames', program=few))

    def test_the_frames_of_a_runs_checks_are_no_more_than_said(self):
        """The last of them ends the check; one that is done in it is no other than with frames left."""
        def with_frames(n, name, text=None):
            return self.built((text or glue()).replace('#define RD_LOOKS 1800 ', '#define RD_LOOKS %d ' % n), name)
        late = glue().replace('    if(rd.check && rd.looked>=rd_looks())', '    if(rd.check && rd.looked>rd_looks())')
        self.assertNotEqual(late, glue())
        self.assertNotEqual(self.run_case('frames', self.way, with_frames(30, 'frame_more', late)).returncode, 0)
        needs = int(re.search(r'all of it, 5 pieces of the way open, 0 .*, (\d+) frames\)', self.check('open')).group(1))
        self.assertIn('all of it, 5 pieces', self.check('last', program=with_frames(needs, 'as_many')))
        self.assertIn("(as many frames as a run's checks take), 4 pieces", self.check('last', program=with_frames(needs - 1, 'one_less')))

    def test_a_player_held_in_something_refuses_no_way(self):
        out = self.check('held', [('!c->line.stands && c->here', '0')])
        self.assertIn('as far as the way to the road at its place 0 (the player does not stand free), 0 pieces of the way open', out)

    def test_what_stops_a_run_throws_its_check_away(self):
        self.check('breaks', [
            ('    if(!rd.plan && !rd.check)return;\n    rd_free();', '    if(!rd.plan)return;\n    rd_free();'),
            ('    rd.nruns=rd.open=rd.whole=rd.more=0;rd.let_go=1;\n', '    rd.let_go=1;\n'),
            ('        AW_PathfindLocalFree();AW_PathfindLocalCorridor(NULL,NULL,0);   /* its ways round */\n', ''),
            ('    rd_free();\n    rd.nruns=rd.open=rd.whole=rd.more=0;rd.let_go=1;',
             '    rd_give();\n    rd.nruns=rd.open=rd.whole=rd.more=0;rd.let_go=1;')])

    def test_a_load_while_the_run_is_held_throws_its_check_away(self):
        """The run's own frame: the player down or a message box over him answers it before the roads do, and a load is over by
        the time they come to it."""
        first = '    rd_scene();   /* WALK-STUCK-NEAREST-ROAD-77: before a hold can keep what is of a scene that was left */\n'
        holds = '    if(down_hold(cmd))return;\n    if(box_hold(cmd))return;\n'
        text = glue()
        between = text[text.index(first) + len(first):text.index(holds)]
        self.check('interrupted', [
            (first, ''),
            (first + between + holds, between + holds + first),                                 # after the holds
            (first + between + '    if(down_hold(cmd))return;\n', between + '    if(down_hold(cmd))return;\n' + first),
            ('    if(same && rd.loads==AW_MwscriptServerSpawns())return;\n', '    if(same)return;\n'),    # the same name
            ('    same=!AW_SceneStarting() && !strcmp(sv.name,rd.scene);\n', '    same=!strcmp(sv.name,rd.scene);\n'),
            ('    if(ix.stage!=rd.stage || strcmp(sv.name,rd.scene)){', '    if(0){'),
            ('    rd.nruns=rd.open=rd.whole=rd.more=0;rd.let_go=1;\n', '    rd.nruns=rd.open=rd.whole=rd.more=0;\n')])

    def test_the_checks_words_are_no_arrival(self):
        """What the check found is said of the ground alone, in every line of it; how a run ended is its done line's to say."""
        part = parts(glue())[1]
        self.assertIsNone(re.search(r'\b(finish|fail|stage|to_face)\(|done:|reached:|arrived', part))
        for line in re.findall(r'say\("[^;]*;', part):
            if 'checked' in line and 'could not be allocated' not in line:
                self.assertIn('not walked', line)
        self.assertEqual(part.count('all of it checked open, not walked'), 1)
        out = self.check('open') + self.check('end')
        for line in out.splitlines():
            if 'all of it' in line:
                self.assertIn('not walked', line)

    def test_a_refusal_of_the_way_to_the_road_is_of_the_spot(self):
        self.check('moved', [('        moved=x*x+y*y>AW_VR_BESIDE*AW_VR_BESIDE;\n', ''),
                             ('        moved=x*x+y*y>AW_VR_BESIDE*AW_VR_BESIDE;\n', '        moved=0;\n')])


class Glue(unittest.TestCase):
    def setUp(self):
        self.text = glue()

    def test_its_switch(self):
        """dbg goto roads: a wrong word changes nothing; in the help, the command table and the cost page."""
        command = function(self.text, 'static void roads_command(void){')
        self.assertLess(command.index('if(on<0){'), command.index('if(on<2 && stuck)rd_stuck_on=on;'))
        goto = function(self.text, 'static void command(int use){')
        self.assertLess(goto.index('"roads")){roads_command();return;}'), goto.index('if(ix.stage)fail('))    # no run ends for it
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        self.assertEqual(len([row for row in catalogue if row.startswith('PLAYTESTING|goto roads|aw_goto|')]), 1)
        self.assertIn('`dbg goto roads`', (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        self.assertIn('`dbg goto roads names`', (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8'))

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
        # after a fight's, a fall's and a box's hold and before the stage's own frame, a change of the scene before them all;
        # a fight takes its block; the holds move its clock
        frame = function(self.text, 'static void ix_frame(usercmd_t *cmd){')
        order = [frame.index(x) for x in ('rd_scene();', 'if(fb_hold(cmd))return;', 'if(down_hold(cmd))return;', 'if(box_hold(cmd))return;',
                                          'if(rd_hold(p,cmd))return;', 'AW_PathfindTrailAdd(p);', 'switch(ix.stage){')]
        self.assertEqual(order, sorted(order))
        self.assertLess(order[4], frame.index('rd_walked(p);'))
        ends = function(self.text, 'static void finish(const char *outcome,const char *detail){')
        self.assertLess(ends.index('if(p)rd_said(p);'), ends.index('say("%s: done: %s: %s %s; at %s; %s; route %s"'))
        self.assertLess(ends.index('if(p)rd_said(p);'), ends.index('rd_reset();'))
        self.assertIn('rd_drop("a fight");', function(self.text, 'static void fb_begin(void){'))
        self.assertIn('if(rd.began!=0)rd.began+=seconds;', function(self.text, 'void AW_InteractHold(double seconds){'))
        self.assertIn('if(rd.began!=0)rd.began+=down;', function(self.text, 'static int down_hold(usercmd_t *cmd){'))

    def test_its_files_are_released(self):
        listed = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('tests/test_goto_roads.py', 'tests/aga_goto_roads_test.c'):
            self.assertTrue(name in listed, name)


if __name__ == '__main__':
    unittest.main()
