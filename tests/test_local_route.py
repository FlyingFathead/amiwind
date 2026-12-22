# SPDX-License-Identifier: GPL-3.0-only
"""The local route search of dbg goto ... path and dbg interact ... path (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75): the way the
walker takes round terrain and objects near it, judged by the player's own movement before he walks it.

Natively (tests/aga_localroute_test.c, engine/aga/src/aw_localroute.c alone, on made-up ground answered as the engine's
box traces answer): open ground up and down a walkable slope, a slope too steep with a ramp round, a tree trunk on a
hillside, a rope between two posts with one side open, a big rock, a narrow passage through a rock field, a U of rocks
(first away from the goal), a fence corner with a long way round, a dead end (named by what closed it), a point
refused from below and reached by a ramp, a goal on another floor, the goal past the lattice, ground with no collision
loaded, deep water, a failed approach not walked again (by its heading; a person's expires), the grid route weighed
against the checked way over the whole journey left, and the route followed round its corners. The probes of a frame
and of a plan stay within their budget. Here: the engine's half (aw_interact.c's LOCAL stage, aw_pathfind.c's probes),
its build and release lists, and its cost row."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
OWN_WARNINGS = ['-Wall', '-Wextra', '-Wformat-security', '-Wno-missing-field-initializers', '-Wunused',
                '-Wno-unused-parameter', '-Wsign-compare', '-Wshadow', '-Wmissing-prototypes', '-Werror']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head):
    """The body of the function that starts with HEAD in TEXT (to its closing brace at the line's start)"""
    at = text.index(head)
    end = text.index('\n}\n', at)
    return text[at:end + 2]


def native_run():
    """Build tests/aga_localroute_test.c with aw_localroute.c (the own warnings as errors, the undefined behaviour
    checker on) and run it: (return code, its output)"""
    with tempfile.TemporaryDirectory() as tmp:
        exe = Path(tmp) / 'check'
        cmd = ['cc', '-std=gnu89', '-O1', *UBSAN, *OWN_WARNINGS, '-I' + str(SRC), str(ROOT / 'tests' /
               'aga_localroute_test.c'), str(SRC / 'aw_localroute.c'), '-lm', '-o', str(exe)]
        built = subprocess.run(cmd, capture_output=True, text=True)
        if built.returncode:
            return built.returncode, built.stdout + built.stderr
        ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=600)
        return ran.returncode, ran.stdout + ran.stderr


class Search(unittest.TestCase):
    def test_the_made_up_ground(self):
        rc, out = native_run()
        report = os.environ.get('AW_LOCALROUTE_REPORT')
        if report:
            Path(report).write_text(out, encoding='utf-8')
        self.assertEqual(rc, 0, out)
        self.assertIn('aga_localroute_test: ok', out)

    def test_no_allocation_and_no_engine_in_the_search(self):
        core = uncommented(code('aw_localroute.c'))
        # nothing allocated in the search: its block is the engine's, given at the plan's start
        self.assertNotRegex(core, r'\b(malloc|calloc|realloc|free|AW_TryMalloc|Z_Malloc|Hunk_Alloc)\s*\(')
        # no engine header: the probes are the engine's answers through aw_lr_io_t
        includes = re.findall(r'#include\s+"([^"]+)"', core)
        self.assertEqual(includes, ['aw_localroute.h'])
        # a step refused from one neighbour never closes the point (aw_npcpath.c's flood marks it seen first)
        judge = function(core, 'static int judge(aw_lr_search_t *s,int n,int d){')
        self.assertNotIn('F_CLOSED', judge)
        self.assertNotIn('F_STOOD;', judge.split('kind=s->io->floor(')[0])


class Engine(unittest.TestCase):
    """The engine's half: every path run's walk that no path grid link covers is planned by the local route before it
    is walked (5247ee961 walked those lines untested, round their first obstacle by one side step judged by one level
    sweep, the right side taken when both were shut)."""

    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))
        self.pf = uncommented(code('aw_pathfind.c'))

    def test_the_side_check_follows_the_ground(self):
        side = function(self.pf, 'int AW_PathfindSideOpen(edict_t *p,const float to[3],int side,int past){')
        self.assertIn('kind=AW_LocalWalk(&lr_io,p->v.origin,dir,AW_PF_SIDE_LOOK,AW_LR_STEP,end,&blocker,NULL);', side)
        self.assertNotIn('SV_Move(', side)   # one level sweep of the box, not the step rule over the ground
        rules = uncommented(code('aw_pathfind_rules.c'))
        self.assertIn('int AW_RouteEvadeSide(int right_open,int left_open){return right_open?1:left_open?-1:0;}', rules)
        go = function(self.glue, 'static int go_round(edict_t *p,const float *to,const char *what,int being,'
                                 'int being_side){')
        self.assertLess(go.index('if(!ix.evade_side){'), go.index('ix.evade_until=realtime+AW_PF_EVADE_SECONDS;'))

    def test_no_line_is_walked_untested(self):
        plan = function(self.glue, 'static void plan_route(edict_t *p){')
        straight = plan[plan.index('if(kind==AW_PF_ROUTE_STRAIGHT){'):]
        straight = straight[:straight.index('\n    }\n')]
        self.assertIn('lr_target(p,', straight)
        self.assertNotIn('stage(IX_FAR)', straight)
        none = plan[plan.index('if(kind==AW_PF_ROUTE_NONE && (ix.far || cut || plan.no_grid)){'):]
        none = none[:none.index('\n    }\n')]
        self.assertIn('lr_target(p,', none)
        # the grid route weighed against the checked way over the whole way left, never against the straight line
        tail = plan[plan.index('stage(IX_ROUTE);'):]
        self.assertIn('ix.lr_grid_estimate=flat_to(p,a->at)+plan.length+', tail)
        self.assertIn('lr_target(p,"weighed against the grid route");', tail)
        planned = function(self.glue, 'static void lr_planned(edict_t *p,int st){')
        self.assertIn('AW_LocalPreferGrid(s->length,s->left,ix.lr_grid_estimate)', planned)
        core = uncommented(code('aw_localroute.c'))
        self.assertIn('return grid_estimate<direct_checked+direct_left;', core)
        # from the grid's last point to the target: planned too
        last = function(self.glue, 'static void last_leg(edict_t *p){')
        self.assertLess(last.index('lr_target(p,'), last.index('stage(IX_WALK);'))

    def test_a_stall_is_a_failed_approach_and_a_new_plan(self):
        stall = function(self.glue, 'static int stall_next(edict_t *p,const float *to,const char *what){')
        self.assertIn('if(being<=0)return local_stall(p,to,what,0);', stall)
        self.assertIn('return local_stall(p,to,what,being);', stall)
        local = function(self.glue, 'static int local_stall(edict_t *p,const float *to,const char *what,int being){')
        self.assertIn('AW_PathfindFailAdd(p->v.origin,dir,being>0);', local)
        self.assertIn('if(ix.stage==IX_LOCAL){ix.lr_replans++;ix.lr_k=0;lr_plan(p);return 1;}', local)
        self.assertIn('lr_leg(p,', local)
        self.assertIn('lr_target(p,', local)
        # a plan with no way: the next, wider lattice, then the grid route or the detour, then blocked by name
        planned = function(self.glue, 'static void lr_planned(edict_t *p,int st){')
        self.assertIn('if(ix.lr_k+1<AW_LR_SIZES){ix.lr_k++;lr_plan(p);return;}', planned)
        self.assertIn('lr_blocked(p,"no way to %s within the local route\'s lattices', planned)

    def test_the_route_is_walked_by_the_keys_and_judged_along_it(self):
        frame = function(self.glue, 'static void local_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('if((st=AW_PathfindLocalRun())==AW_LR_RUNNING)return;', frame)
        self.assertIn('if(along>ix.lr_best_along+AW_PF_PASSED){ix.lr_best_along=along;ix.lr_best_at=realtime;}', frame)
        self.assertIn('if(realtime-ix.lr_best_at>AW_IX_STALL_SECONDS){', frame)
        self.assertIn('cmd->forwardmove=walk_speed();', frame)
        self.assertNotRegex(frame, r'v\.(origin|velocity)\[\d\]\s*=')

    def test_the_stage_is_dispatched_held_and_freed(self):
        self.assertIn('case IX_LOCAL:local_frame(p,cmd);break;', self.glue)
        self.assertIn('AW_PathfindLocalFree();', function(self.glue, 'static void finish(const char *outcome,'
                                                                     'const char *detail){'))
        reset = function(self.glue, 'static void interact_reset(int new_game){')
        self.assertIn('AW_PathfindLocalFree();', reset)
        self.assertIn('AW_PathfindFailsClear();', reset)
        self.assertIn('&ix.lr_best_at', function(self.glue, 'void AW_InteractHold(double seconds){'))
        self.assertIn('ix.stage!=IX_LOCAL', function(self.glue, 'static int down_hold(usercmd_t *cmd){'))
        self.assertIn('ix.stage==IX_LOCAL', function(self.glue, 'static int box_hold(usercmd_t *cmd){'))

    def test_the_probes_within_their_budget(self):
        self.assertIn('return AW_LocalSearchRun(&lr->s,AW_LR_FRAME_TRACES);',
                      function(self.pf, 'int AW_PathfindLocalRun(void){'))
        begin = function(self.pf, 'int AW_PathfindLocalBegin(edict_t *p,const float goal[3],int goal_level,'
                                  'float reach,int k,const float *from){')
        self.assertIn('if(!lr){\n        lr=(lr_block_t *)AW_TryMalloc(AW_PathfindLocalBytes());', begin)
        self.assertIn('lr_probes(p,MOVE_NOMONSTERS);', begin)
        self.assertIn('void AW_PathfindLocalFree(void){if(lr)free(lr);lr=NULL;}', self.pf)
        header = code('aw_localroute.h')
        self.assertRegex(header, r'#define AW_LR_FRAME_TRACES 16\b')
        self.assertRegex(header, r'#define AW_LR_PLAN_TRACES 3000\b')

    def test_the_route_command_and_its_words(self):
        self.assertIn('if(!use && Cmd_Argc()>1 && !Q_strcasecmp(Cmd_Argv(1),(char *)"route")){route_command();return;}',
                      function(self.glue, 'static void command(int use){'))
        fin = function(self.glue, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('if(next)say("%s: route: point %d of %d reached:', fin)
        self.assertIn('if(next)route_next();', fin)
        use = function(self.glue, 'static void usage(int use){')
        self.assertIn('dbg goto route [walk|run] [path] X Y Z [X Y Z ...]', use)
        self.assertIn('walked to from where the player stands', use)
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        row = [l for l in rows.splitlines() if l.startswith('PLAYTESTING|goto|aw_goto|')][0]
        self.assertIn('route [walk/run] [path] X Y Z ...;', row)
        self.assertIn('path: path grid + local route;', row)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('route [walk/run] [path] X Y Z ...;', page)
        doc = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        section = ' '.join(doc[doc.index('### Go to and use'):doc.index('## Which interface does what?')].split())
        for words in ('`dbg goto route [walk|run] [path] X Y Z [X Y Z ...]` (since v0.0.75)',
                      'The local route (since v0.0.75)', 'never against the straight line',
                      'remembered as a failed approach', 'The walk starts where the player stands'):
            self.assertIn(words, section, words)

    def test_its_cost_row(self):
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        row = [l for l in cost.splitlines() if l.startswith('| The local route of a path run')]
        self.assertEqual(len(row), 1)
        self.assertIn('not measured on the Amiga', row[0])


class OverheadTarget(unittest.TestCase):
    """OPENING-HATCH-OUT-OF-REACH-DEV1-76: the local route plans on the player's floor and ends within the walk's stop of
    the target on the level, its height not counted. Since 548ca76b9 (the local route in every path walk, first in the
    v0.0.75-dev12 line) the opening's walk to the prison ship's hatch, from a new game (the spawn in the hold, behind the
    guard to local 29 64 -9, then seg_restart_ship.awdbg line 51), weighed a 72-unit local route under the hatch on the
    hold's floor (map prison, Interior; it stood at local 25 23 -9, facing S 192, P:0, the aim point 78 over the eye, the
    deck between) against the 785-unit grid route up the stairs to the landing (local 42 8 64, where on v0.0.75-dev11
    the player looked 10 degrees up at it and used it), and took the local route: the run ended out of reach and a new
    game never left the ship. A target that no place on the player's floor can use, but the grid route's last floor
    can, keeps the grid route (natively: tests/aga_goto_test.c hatch_floor_checks)."""

    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))

    def test_the_grid_route_is_kept_for_a_target_this_floor_cannot_use(self):
        plan = function(self.glue, 'static void plan_route(edict_t *p){')
        tail = plan[plan.index('stage(IX_ROUTE);'):]
        kept = 'if(!cut && floor_grid(p,b->at,last))return;'
        self.assertIn(kept, tail)
        self.assertLess(tail.index('ix.lr_grid_estimate=flat_to(p,a->at)+plan.length+'), tail.index(kept))
        self.assertLess(tail.index(kept), tail.index('lr_target(p,"weighed against the grid route");'))
        floor = function(self.glue, 'static int floor_grid(edict_t *p,const float *at,const char *last){')
        self.assertIn('if(ix.far || ix.window || ix.spot || !at)return 0;', floor)
        # the height over the eye here and over the eye standing on the grid's last point, the box's point nearest each
        self.assertIn('dz_here=ix.aim[2]-eye[2];', floor)
        self.assertIn('in=AW_BoxAim(end,ix.box_centre,(const float (*)[3])ix.box_axis,aim);', floor)
        self.assertIn('if(!AW_InteractGridToFloor(ix.half,dz_here,half_end,dz_end,use_reach(),stop_distance()))return 0;',
                      floor)
        self.assertLess(floor.index('AW_InteractGridToFloor('), floor.index('grid_go(p);'))
        self.assertIn('the grid route to that floor, never a local route on this one', floor)
        # nothing but the grid route: no teleport, no failure, no local route from here
        for word in ('to_teleport', 'fail(', 'lr_target(', 'lr_start(', 'falls_back('):
            self.assertNotIn(word, floor, word)
        rules = uncommented(code('aw_interact_rules.c'))
        rule = function(rules, 'int AW_InteractGridToFloor(float half,float dz_here,float half_end,float dz_end,'
                               'float reach,float stop){')
        self.assertIn('if(AW_InteractStandBand(half,dz_here,reach,stop,&least,&most))return 0;', rule)
        self.assertIn('return AW_InteractStandBand(half_end,dz_end,reach,stop,&least,&most);', rule)

    def test_the_end_on_this_floor_says_its_stand_band(self):
        stand = function(self.glue, 'static void no_stand(edict_t *p){')
        self.assertIn('AW_InteractBandWords(ix.half,ix.aim[2]-eye[2],use_reach(),stop_distance(),band,'
                      '(int)sizeof(band));', stand)
        self.assertLess(stand.index('AW_InteractBandWords('), stand.index('fail("out of reach",'))
        self.assertIn('"the view tilted at most %d down or %d up (%s)"', stand)

    def test_the_rows_and_the_page_say_it(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        aim = [l for l in rows.splitlines() if l.startswith('WORLD / TRAVEL|aim|aw_aim|')][0]
        self.assertIn('PITCH -70 (up)..80 (down), the player\'s whole range', aim)
        use = [l for l in rows.splitlines() if l.startswith('PLAYTESTING|interact|aw_goto_use|')][0]
        self.assertIn('; aimed as dbg aim on a floor in reach;', use)
        for row in (aim, use):   # the game's catalogue line (tools/console_commands_doc.py LINE_MAX)
            self.assertLessEqual(len(row.encode('utf-8')), 382)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('PITCH -70 (up)..80 (down), the player\'s whole range', page)
        self.assertIn('; aimed as dbg aim on a floor in reach;', page)
        doc = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        self.assertIn('the grid route is kept and no local route is weighed against it', doc)
        self.assertIn('the stand band on this floor is empty', doc)
        # the in-game help says it too: dbg interact's usage, and dbg aim's range, said when a pitch is past it
        usage = function(self.glue, 'static void usage(int use){')
        self.assertIn('the view: turned and tilted onto the target as dbg aim turns it, %d up to %d down', usage)
        self.assertIn('the grid route to that floor (up the stairs), never a local route on the floor under it', usage)
        self.assertIn('AW_IX_TILT_UP,\n               AW_IX_TILT_DOWN);', usage)
        aim = function(uncommented(code('aw_debug.c')), 'static void aim(void) {')
        self.assertIn('pitch -70 up to 80 down, the player\'s own view range)\\n"', aim)
        self.assertIn('"aw_aim: not turned: yaw 0..359 and pitch -70 (up) to 80 (down), the player\'s own view range\\n"',
                      aim)


class Lists(unittest.TestCase):
    def test_the_build_and_release_lists(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertTrue('aw_pathfind_rules.c aw_pathfind.c aw_localroute.c' in makefile,
                        'aw_localroute.c is not in the Makefile beside aw_pathfind.c')
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_localroute.c', 'engine/aga/src/aw_localroute.h', 'tests/aga_localroute_test.c',
                     'tests/test_local_route.py', 'tests/aga_localroute_world.c', 'tests/test_local_route_world.py'):
            self.assertTrue('"%s"' % name in files, '%s is not in tools/release-files.json' % name)


if __name__ == '__main__':
    unittest.main()
