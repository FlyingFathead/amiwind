# SPDX-License-Identifier: GPL-3.0-only
"""The computed route of dbg goto ... path and dbg interact ... path (DBG-PATHFIND-73): the player walks to the target
along the original's path grids and steps aside for the people in the way, by his own movement keys.

Natively (tests/aga_pathfind_test.c, aw_pathfind_rules.c alone, on a small made-up grid): the table read back, the
shortest way by length, one-way links, the end the start reaches nearest the goal, two cells joined only where their
points meet at the border, OpenMW's straight and past-the-first-point rules, and the look ahead. Here, the engine's
half: a path run plans its route once, refuses a cell or room without a grid by name (auto: the teleport), walks the
route's points by the forward and strafe keys with the view turned to each, goes round a stalled stretch once and then
names the blocked link, says the route's kind in the done line, frees the route at its end and at New Game, writes no
game state, and costs nothing while no path run is on; the debug help rows, the generated page, the automation docs,
the cost row and the build and release lists carry it."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def flat(text):
    """TEXT with C string literals split over lines joined and the spaces folded: the words as printed"""
    return ' '.join(re.sub(r'"\s*\n\s*"', '', text).split())


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_table_route_seams_and_look_ahead(self):
        native.NativeSourceTests().compile_run('aga_pathfind_test.c', [SRC / 'aw_pathfind_rules.c'], cflags=UBSAN)

    def test_the_engine_files_compile_with_the_own_warnings(self):
        # the engine side too, not only its pure part: syntax with the engine's headers and the warnings the build
        # gives the project's own files (engine/aga/Makefile OWN_WARN_FLAGS), none allowed
        with tempfile.TemporaryDirectory() as tmp:
            native.tree_project_version().generate_native(ROOT / 'VERSION', Path(tmp))
            for name in ('aw_pathfind.c', 'aw_pathfind_rules.c', 'aw_interact.c', 'aw_interact_rules.c'):
                r = subprocess.run(['cc', '-fsyntax-only', '-std=gnu89', '-Wall', '-Wextra', '-Wno-unused-parameter',
                                    '-Wno-missing-field-initializers', '-Wsign-compare', '-Wshadow',
                                    '-Wmissing-prototypes', '-include', str(ROOT / 'tests/aga_test_files.h'),
                                    '-I' + tmp, '-I' + str(SRC), str(SRC / name)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, '%s:\n%s' % (name, r.stderr[-3000:]))
                own = [l for l in r.stderr.splitlines() if 'warning:' in l and 'aga_test_files' not in l]
                self.assertEqual(own, [], name)


class PlansOnce(unittest.TestCase):
    def test_a_path_run_plans_at_the_keys_stage(self):
        glue = uncommented(code('aw_interact.c'))
        keys = function(glue, 'static void keys_frame(edict_t *p){')
        self.assertIn('start_walk(p);\n    if(ix.path)plan_route(p);\n}', keys)
        self.assertEqual(glue.count('AW_PathfindPlan('), 1)
        plan = function(glue, 'static void plan_route(edict_t *p){')
        self.assertIn('kind=AW_PathfindPlan(feet,goal,goal_global,&plan,ix.route_why,sizeof(ix.route_why),about,'
                      'sizeof(about));', plan)
        # no route: named, or the teleport for auto; never a guessed walk
        none = plan[plan.index('if(kind==AW_PF_ROUTE_NONE){'):plan.index('if(kind==AW_PF_ROUTE_STRAIGHT){')]
        self.assertIn('ix.route=IX_RK_NONE;', none)
        self.assertIn('if(ix.how==AW_IX_AUTO){say("%s: no route: %s; teleport-assisted",verb(),ix.route_why);'
                      'to_teleport();return;}', none)
        self.assertIn('fail("no route","%s",ix.route_why);return;', none)
        # the first point left out only when the player is past it and the way to the second is clear (OpenMW)
        self.assertIn('if(a && b && AW_RoutePastFirst(feet,a->at,b->at) && AW_PathfindLineClear(p,b->at))ix.leg=1;',
                      plan)
        self.assertIn('stage(IX_ROUTE);', plan)

    def test_no_grid_in_the_players_or_the_targets_cell_is_named(self):
        engine = uncommented(code('aw_pathfind.c'))
        rows = flat(function(engine, 'static int exterior_rows('))
        self.assertIn('if((x==cx && y==cy) || (x==gx && y==gy)){', rows)
        self.assertIn('"cell %ld,%ld (the %s\'s) has no path grid; a path walk never guesses through a cell without '
                      'one",x,y,x==cx && y==cy?"player":"target"', rows)
        self.assertIn('a path route covers at most %d by %d cells', rows)
        room = flat(function(engine, 'static int room_rows('))
        self.assertIn('has no path grid; a path walk never guesses through a room without one', room)
        # a point outside the scene's ground is never walked to
        plan = function(engine, 'int AW_PathfindPlan(')
        self.assertIn('g.ok[k]=AW_SourceToWorld(sv.name,g.at[k],local) && AW_WorldContains(sv.name,local);', plan)
        # the table and the graph are freed before the walk; only the route's points are kept
        self.assertIn('free(raw);free(block);\n    return kind;\n}', plan)
        # through the engine's allocations that can say no (aw_tryalloc.h; tests/test_engine_allocations.py)
        self.assertIn('(steps=(aw_pf_step_t *)AW_TryMalloc((unsigned long)sizeof(aw_pf_step_t)*(unsigned long)'
                      'plan->count))!=NULL){', plan)
        self.assertEqual(plan.count('AW_TryMalloc('), 3)
        self.assertIn('words(why,size,"no memory for its points");', plan)


class PlayersOwnKeys(unittest.TestCase):
    def test_the_route_is_walked_by_the_forward_and_strafe_keys(self):
        glue = uncommented(code('aw_interact.c'))
        route = function(glue, 'static void route_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('face_way(p,s->at);\n    cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;\n'
                      '    steer(p,s->at,flat_to(p,ix.aim),cmd);', route)
        self.assertIn('reach=AW_RoutePointReach(p->v.maxs[0],walk_speed(),(float)host_frametime);', route)
        steer = function(glue, 'static void steer(edict_t *p,const float *to,float goal_distance,usercmd_t *cmd){')
        # the target itself is never stepped round; the speed is kept
        self.assertIn('e=AW_PathfindAvoid(p,to,goal_distance,ix.being?ix.edict:0,move,who,sizeof(who));', steer)
        self.assertIn('cmd->forwardmove=speed*move[1];cmd->sidemove=speed*move[0];', steer)
        # the last stretch: the straight walk, with the same look ahead in a path run
        walk = function(glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('if(ix.path)steer(p,ix.aim,distance,cmd);', walk)
        self.assertIn('static float walk_speed(void){return cl_forwardspeed.value*(ix.run_held?cl_movespeedkey.value:1);}',
                      glue)

    def test_a_point_within_reach_counts_only_with_the_way_on_in_sight(self):
        # ROUTE-POINT-REACH-CUTS-CORNER-74: in the Black Shalk Cornerclub the room's point 7 (at the bar counter's
        # corner) counted as walked 21 to 26 units short of it, and the straight line on to point 5 crossed the
        # counter: the walk stopped there, "the link from the room's point 7 to the room's point 5 is blocked". A
        # point within the reach counts only when the player's box goes straight on to the next point from where he
        # stands; otherwise he walks on to the point itself, and a hold without coming nearer counts it as before
        glue = uncommented(code('aw_interact.c'))
        route = function(glue, 'static void route_frame(edict_t *p,usercmd_t *cmd){')
        within = route[route.index('if(distance<=reach){'):route.index('if(going_round(p,s->at,cmd))return;')]
        self.assertIn('const aw_pf_step_t *n=AW_PathfindStep(ix.leg+1);', within)
        self.assertIn('if(!AW_RoutePointDone(distance,reach,!n || AW_PathfindLineClear(p,n->at),ix.hold_best,'
                      'realtime-ix.hold_at)){', within)
        held = within[within.index('if(!AW_RoutePointDone('):within.index('ix.leg++;')]
        self.assertIn('face_way(p,s->at);\n            cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;\n'
                      '            steer(p,s->at,flat_to(p,ix.aim),cmd);\n            return;', held)
        self.assertIn('within reach, but the way on to the next point is not in sight from here: on to the point '
                      'itself', flat(held))
        # the held point is checked before it counts; a new route starts with none held
        self.assertLess(within.index('AW_RoutePointDone('), within.index('ix.leg++;ix.points_walked++;'))
        plan = function(glue, 'static void plan_route(edict_t *p){')
        self.assertIn('ix.leg=0;ix.points_walked=0;ix.hold_leg=0;', plan)
        rules = uncommented(code('aw_pathfind_rules.c'))
        done = function(rules, 'int AW_RoutePointDone(')
        self.assertIn('if(distance<=AW_PF_REACH_MIN)return 1;', done)
        self.assertIn('return next_clear || distance>best+AW_PF_PASSED || still>=AW_PF_HOLD_SECONDS;', done)

    def test_once_round_then_blocked_by_name(self):
        glue = uncommented(code('aw_interact.c'))
        go = function(glue, 'static int go_round(edict_t *p,const float *to,const char *what){')
        self.assertIn('if(!ix.path || ix.retried)return 0;', go)
        self.assertIn('ix.evade_side=AW_RouteEvadeSide(right,left);', go)
        self.assertIn('ix.evade_until=realtime+AW_PF_EVADE_SECONDS;ix.retried=1;ix.retries++;', go)
        route = function(glue, 'static void route_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('if(verdict==AW_IX_STALLED && go_round(p,s->at,what))return;', route)
        self.assertIn('fail("blocked","the link from %s to %s is blocked, %ld short of it, in the way: %s",from,name,',
                      route)
        # a reached point starts the next stretch's one way round afresh
        self.assertIn('ix.leg++;ix.points_walked++;ix.retried=0;ix.evade_until=0;', route)

    def test_nothing_but_keys_moves_the_player(self):
        for name in ('aw_interact.c', 'aw_pathfind.c'):
            text = uncommented(code(name))
            for word in ('MOVETYPE_NOCLIP', 'FL_NOTARGET', 'noclip', 'notarget', 'movetype', 'SV_LinkEdict',
                         'v.origin[0]=', 'v.origin[1]=', 'v.origin[2]=', 'v.velocity[0]=', 'v.velocity[1]=',
                         'v.velocity[2]=', 'AW_StateSet', 'AW_ObjectDisable(', 'AW_SceneLoadRoom', 'AW_MapTeleportAt'):
                self.assertNotIn(word, text, (name, word))

    def test_fpu_safe_trig_only(self):
        for name in ('aw_pathfind_rules.c', 'aw_pathfind.c'):
            self.assertNotRegex(uncommented(code(name)), r'[^_A-Za-z](sin|cos|tan|atan|atan2|pow|exp)\(', name)


class OneLineEachEnd(unittest.TestCase):
    def test_the_done_line_ends_with_the_route(self):
        glue = uncommented(code('aw_interact.c'))
        finish = function(glue, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('say("%s: done: %s: %s %s; at %s; %s; route %s",verb(),outcome,ix.label,detail,place,run_kind(),'
                      'route);', finish)
        self.assertIn('AW_PathfindFree();', finish)
        words = function(glue, 'static void route_words(char *out,int size){')
        for kind in ('"teleport"', '"teleport fallback (%s%s)"', '"none"',
                     '"grid, %d of %d points walked, %d seam%s, %d side step%s, %d time%s round"', '"straight%s%s%s"'):
            self.assertIn(kind, words, kind)
        self.assertIn('return ix.teleported?"teleport-assisted":ix.route==IX_RK_GRID?"waypoint-assisted":"full gameplay";',
                      glue)
        # the route's own lines name each point and the cell border
        route = function(glue, 'static void route_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('"%s: point %d of %d (%s%s) at local %ld %ld %ld"', route)
        self.assertIn('s->seam?", over the cell border":""', route)


class CostsNothingWhileOff(unittest.TestCase):
    def test_only_a_running_path_run_calls_it(self):
        callers = {}
        for path in SRC.glob('*.c'):
            text = uncommented(path.read_text(encoding='latin-1'))
            if path.name in ('aw_pathfind.c', 'aw_pathfind_rules.c'):
                continue
            if re.search(r'\bAW_(Pathfind|Route)[A-Za-z]*\(', text):
                callers[path.name] = 1
        self.assertEqual(sorted(callers), ['aw_interact.c'])
        engine = uncommented(code('aw_pathfind.c'))
        # no command, no setting, no hook of its own; memory only while a path run plans and walks
        for word in ('Cmd_AddCommand', 'Cvar_RegisterVariable', 'AW_ResetRegister', 'Hunk_', 'Z_Malloc'):
            self.assertNotIn(word, engine, word)
        # the only arrays of its own: the table's name and the look ahead's last places of 8 people
        self.assertEqual(re.findall(r'^static [^(\n]*\[', engine, flags=re.M),
                         ['static const char grids_path[', 'static struct {int num;float at[2];double t;} seen['])
        self.assertIn('#define SEEN_MAX 8 ', engine)
        rules = uncommented(code('aw_pathfind_rules.c'))
        self.assertNotRegex(rules, r'\b(malloc|calloc|realloc|AW_TryMalloc)\(')   # the caller's memory only
        self.assertNotRegex(rules, r'(?m)^static [^(\n]*;')          # no state of its own

    def test_new_game_frees_the_route(self):
        glue = uncommented(code('aw_interact.c'))
        reset = function(glue, 'static void interact_reset(int new_game){')
        self.assertIn('memset(&ix,0,sizeof(ix));aw_interact_frame=NULL;\n    AW_PathfindFree();', reset)


class ListedAndDocumented(unittest.TestCase):
    def test_built_and_listed(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_interact_rules.c aw_interact.c aw_pathfind_rules.c aw_pathfind.c', makefile)
        files = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('engine/aga/src/aw_pathfind.c', 'engine/aga/src/aw_pathfind.h', 'engine/aga/src/aw_pathfind_rules.c',
                     'tests/aga_pathfind_test.c', 'tests/test_pathfind_route.py'):
            self.assertIn(name, files)

    def test_help_rows_page_docs_and_cost(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        for words, handler in (('goto', 'aw_goto'), ('interact', 'aw_goto_use')):
            row = [l for l in catalogue.splitlines() if '|%s|%s|' % (words, handler) in l][0]
            self.assertIn('and path', row)
            self.assertIn('the route', row)
        self.assertIn('no route', [l for l in catalogue.splitlines() if '|interact|aw_goto_use|' in l][0])
        self.assertIn('and path', page)
        self.assertIn('[path]', code('aw_interact.c'))
        doc = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        section = ' '.join(doc[doc.index('### Go to and use'):doc.index('## Which interface does what?')].split())
        for words in ('`dbg goto ID [N] [walk|run|tp|auto] [path]`', '`path`', '`no route`', '`waypoint-assisted`',
                      'goto: path: grid route,', 'goto: point K of N', 'goto: side step to the left round ID',
                      '`teleport fallback`', 'never walked through by a guess', 'gone round once',
                      'the way on to the next point is not in sight from here: on to the point itself',
                      'it counts only when the player\'s box can go straight on to the next point'):
            self.assertIn(words, section, words)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        rows = [l for l in cost.splitlines() if l.startswith('| The path grid route of a test run')]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].count(' | '), 6)
        self.assertIn('Not measured yet', rows[0])
        npc = (ROOT / 'docs' / 'NPC_PATHFINDING.md').read_text(encoding='utf-8')
        self.assertIn("## The player's route for test runs (v0.0.73)", npc)


if __name__ == '__main__':
    unittest.main()
