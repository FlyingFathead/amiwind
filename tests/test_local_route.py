# SPDX-License-Identifier: GPL-3.0-only
"""The local route search of dbg goto ... path and dbg interact ... path (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75): the way the
walker takes round terrain and objects near it, judged by the player's own movement before he walks it.

Natively (tests/aga_localroute_test.c, engine/aga/src/aw_localroute.c alone, on made-up ground answered as the engine's
box traces answer): open ground up and down a walkable slope, a slope too steep with a ramp round, a tree trunk on a
hillside, a rope between two posts with one side open, a big rock, a narrow passage through a rock field, a U of rocks
(first away from the goal), a fence corner with a long way round, a dead end (named by what closed it), a point
refused from below and reached by a ramp, a goal on another floor, the goal past the lattice, ground with no collision
loaded, deep water, a failed approach not walked again (by its heading; a person's expires), the grid route weighed
against the checked way over the whole journey left, the route followed round its corners, and a pocket the walk
cannot leave forward, backed out of along the player's own trail (WALK-WEDGED-BALMORA-CAIUS-77). The probes of a frame
and of a plan stay within their budget. And one real ground (GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75): the land and rocks
east of Seyda Neen as a build's collision stands on them (tests/aga_localroute_seyda.h), walked plan after plan round
the big rock on the land, never over its top. Here: the engine's half (aw_interact.c's LOCAL stage, aw_pathfind.c's
probes, the land told from an object's top), its build and release lists, and its cost row."""
import os
import re
import shutil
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


def native_run(changed=None, case=()):
    """Build tests/aga_localroute_test.c with aw_localroute.c (the own warnings as errors, the undefined behaviour
    checker on) and run it: (return code, its output). CHANGED: the text of an aw_localroute.c to run instead; CASE: its
    one case, not all of them"""
    with tempfile.TemporaryDirectory() as tmp:
        exe, source = Path(tmp) / 'check', SRC / 'aw_localroute.c'
        if changed is not None:
            source = Path(tmp) / 'aw_localroute.c'
            source.write_text(changed, encoding='latin-1')
        cmd = ['cc', '-std=gnu89', '-O1', *UBSAN, *OWN_WARNINGS, '-I' + str(SRC), str(ROOT / 'tests' /
               'aga_localroute_test.c'), str(source), '-lm', '-o', str(exe)]
        built = subprocess.run(cmd, capture_output=True, text=True)
        if built.returncode:
            return built.returncode, built.stdout + built.stderr
        ran = subprocess.run([str(exe), *case], capture_output=True, text=True, timeout=600)
        return ran.returncode, ran.stdout + ran.stderr


class Line(unittest.TestCase):
    """A line of places judged in the direction it is gone, before anyone walks there (aw_localroute.h A LINE,
    WALK-STUCK-NEAREST-ROAD-77; natively line_of_places in tests/aga_localroute_test.c)."""
    def test_every_rule_of_it_decides(self):
        self.assertEqual(native_run(case=['line'])[0], 0)
        text = code('aw_localroute.c')
        for old, new in (
                # under a bridge counted as on it
                ('    if(!(last && l->level<0) && fabs(off)>l->level+left*AW_LR_SLOPE_RISE){', '    if(0){'),
                # a ledge between two steps not looked at
                ('    if(l->round || !(AW_LocalLineMarks(l)&AW_LR_LINE_WALKED)){   /* a look', '    if(0){   /* a look'),
                # ... nor on the way from where a way round ended
                ('    if(l->round || !(AW_LocalLineMarks(l)', '    if(!(AW_LocalLineMarks(l)'),
                # ground not loaded there taken for none: at the place, beside it, along a search's own route
                ('            if(kind<0){line_closed(l,AW_LR_UNLOADED);return;}', '            if(0){'),
                ('        if(kind==AW_LR_UNLOADED)known=0;\n', ''),
                ('        if(off<0)s->unlooked++;\n', ''),
                # he sets out from a floor he slides on
                ('    if(kind==AW_LR_OPEN && nz<AW_LR_WALKABLE_Z){kind=AW_LR_STEEP;blocker=-1;}   /* no one', '    /* no one'),
                # the end that led nowhere found again
                ('    for(k=0;k<s->not_ends;k++)if(s->not_end[k]==n)return 0;', '    (void)k;'),
                # where a walk went this way looked at all the same, or the marks of the first way for all of them
                ('    if(AW_LocalLineMarks(l)&AW_LR_LINE_OPEN){AW_LocalLineFrom(l,l->k+1);return;}\n', ''),
                ('l->k+1<l->points?l->marks[l->k]:0;}', 'l->k+1<l->points?l->marks[0]:0;}'),
                # the way up the dock taken because the way down was open
                ('    if(h>l->at[2]+AW_LR_STEP_HEIGHT || !swims_at(', '    if(!swims_at('),
                # swum with his middle in the water and his feet out of it: at a step, and where he sets out
                ('!swims_at(l->io,x,y,h))return 0;', '!l->io->water(l->io->context,x,y,h))return 0;'),
                ('swims_at(l->io,a[0],a[1],a[2])){', 'l->io->water(l->io->context,a[0],a[1],a[2])){'),
                ('    if(line_swims(l) && (kind==AW_LR_WATER || kind==AW_LR_DROP)){\n        dx=',
                 '    if(kind!=AW_LR_OPEN){\n        dx='),
                # what a step closed is walked through
                ('    if(kind!=AW_LR_OPEN){l->blocker=blocker;line_closed(l,kind);return;}\n    memcpy(l->at,end',
                 '    if(kind!=AW_LR_OPEN){end[0]=x;end[1]=y;end[2]=l->at[2];}\n    memcpy(l->at,end'),
                # a place in a wall stood on
                ('    if(kind!=AW_LR_OPEN){l->blocker=blocker;line_closed(l,kind);return;}\n    l->at[0]=a[0]',
                 '    if(kind!=AW_LR_OPEN)z=a[2];\n    l->at[0]=a[0]')):
            self.assertEqual(text.count(old), 1, old)
            self.assertNotEqual(native_run(text.replace(old, new), ['line'])[0], 0, old)


class Search(unittest.TestCase):
    def test_the_made_up_ground(self):
        rc, out = native_run()
        report = os.environ.get('AW_LOCALROUTE_REPORT')
        if report:
            Path(report).write_text(out, encoding='utf-8')
        self.assertEqual(rc, 0, out)
        self.assertIn('aga_localroute_test: ok', out)
        # the real ground east of Seyda Neen: past the big rock on the land (before: 11 of 13 route points on its top
        # and two plans with no way there)
        row = [l for l in out.splitlines() if 'the rock east of Seyda Neen' in l]
        self.assertEqual(len(row), 1, out)
        self.assertIn(' past at global ', row[0])
        self.assertIn('(0 with no way)', row[0])
        self.assertIn('; 0 of ', row[0])
        native = (ROOT / 'tests' / 'aga_localroute_test.c').read_text(encoding='utf-8')
        for words in ('    seyda_rock();\n', 'assert(on==0);', 'assert(nones==0);', 'assert(at[0]/0.25f>SEYDA_PAST);',
                      '#include "aga_localroute_seyda.h"'):
            self.assertIn(words, native, words)
        # WALK-WEDGED-BALMORA-CAIUS-77: the pocket the walk cannot leave forward: no way on any lattice from where he
        # is held, none of its steps open; backed out along his trail; from there to the goal; come in off a ledge, the
        # way back closed and said
        held = [l for l in out.splitlines() if l.startswith('aga_localroute_test: pocket, held (')]
        self.assertEqual(len(held), 3, out)
        for line in held:
            self.assertIn(' none ', line)
            self.assertIn(' 1 points expanded,  0 route points', line)
        backed = [l for l in out.splitlines() if 'the pocket backed out' in l]
        self.assertEqual(len(backed), 1, out)
        self.assertIn(' found, ', backed[0])
        reached = [l for l in out.splitlines() if 'the pocket, then to the goal' in l]
        self.assertEqual(len(reached), 1, out)
        self.assertIn(' reached at ', reached[0])
        ledge = [l for l in out.splitlines() if 'the pocket come in off a ledge' in l]
        self.assertEqual(len(ledge), 1, out)
        self.assertIn(' none: the way back closed after ', ledge[0])
        # WALK-WEDGED-BALMORA-CAIUS-77 (reopened): held with his box in the floor (r010's stall at the foot of a rock):
        # backed out from where the walk's own unstick puts him, not closed 0 units back
        held_in = [l for l in out.splitlines() if 'the pocket, his box in the floor' in l]
        self.assertEqual(len(held_in), 1, out)
        self.assertIn(' found, ', held_in[0])
        # GOTO-WAYPOINT-BELOW-NO-DROP-77: q017's raised floor stepped off with drops; r010's slope slid down to the land,
        # never climbed, a fall too deep refused at the landing, a point on the slope no end; outside a plan with drops
        # the slope is closed as steep as before (no slide, no end on it)
        for name, verdict in (("q017's raised floor: drops ", ' found '), ("r010's slope: drops to the land ", ' found '),
                              ("r010's slope: no drops ", ' none '), ("r010's slope: a point on it ", ' none '),
                              ("r010's slope: a point on it, no drops ", ' none ')):
            row = [l for l in out.splitlines() if name in l]
            self.assertEqual(len(row), 1, (name, out))
            self.assertIn(verdict, row[0], name)
        slide = [l for l in out.splitlines() if '  its slide ' in l]
        self.assertEqual(len(slide), 1, out)
        self.assertIn(', 80.5 down; ', slide[0])
        for words in ('    pocket();\n', '    waypoint_cliff();\n', '    slide_down();\n',
                      'assert(st==AW_LR_NONE && s.stood==0 && s.closed[AW_LR_STEEP]>0);',
                      'assert(b.state==AW_LR_FOUND && b.why==AW_LR_BACK_FOUND && b.pick>=1 && b.pick<b.n);',
                      'assert(st==AW_LR_FOUND && s.goal_inside);',
                      'assert(b.state==AW_LR_NONE && b.why==AW_LR_BACK_CLOSED && b.kind!=AW_LR_OPEN && b.pick<0);',
                      'st=plan(at,goal,0,8,AW_LocalSize(k),&fails,0);'):
            self.assertIn(words, native, words)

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
        self.assertNotIn('F_STOOD;', judge.split('kind=floor_at(')[0])

    def test_the_land_before_an_objects_top(self):
        # GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: a point stood on an object's top (the floor probe's blocker on an open
        # floor) costs more to step onto and to end a partial plan on; nothing more is kept or traced for it
        core = uncommented(code('aw_localroute.c'))
        judge = function(core, 'static int judge(aw_lr_search_t *s,int n,int d){')
        self.assertIn('if(blocker>=0)s->flags[m]|=F_OBJECT;', judge)
        cleared = judge.index('\n        blocker=-1;', judge.index('s->flags[m]|=F_OBJECT;'))
        self.assertLess(cleared, judge.index('s->io->sweep('))   # what the floor stood on is never a sweep's blocker
        cost = function(core, 'static unsigned long step_cost(const aw_lr_search_t *s,int n,int d,int m){')
        self.assertIn('if(s->flags[m]&F_OBJECT)c+=run*AW_LR_OBJECT_COST;', cost)
        consider = function(core, 'static void consider(aw_lr_search_t *s,int n){')
        self.assertIn('if(s->flags[n]&F_OBJECT)score+=AW_LR_OBJECT_END;', consider)
        step = function(core, 'int AW_LocalStep(const aw_lr_io_t *io,const float a[3],float bx,float by,float b[3],'
                              'int *blocker,long *traces){')
        self.assertLess(step.index('if(kind!=AW_LR_OPEN)return kind;\n    *blocker=-1;'), step.index('io->sweep('))
        header = code('aw_localroute.h')
        self.assertRegex(header, r'#define AW_LR_OBJECT_COST 2\.0f\b')
        self.assertRegex(header, r'#define AW_LR_OBJECT_END 128\.0f\b')
        self.assertIn('on AW_LR_OPEN what the box stands on', header)
        # the block's bytes unchanged: the flag lives in the point's flags byte
        self.assertIn('#define F_OBJECT 8', core)

    def test_a_search_again_that_spends_the_probes_keeps_the_route(self):
        """WALK-FALLS-OFF-RAMP-EDGE-78: the only way crosses a ledge and open floor lies behind the player: the search made
        again spends the plan's probes on it. Up to 4b1b14438b the last search was then stopped at its first point and a found
        route was lost; without its own rules the native test fails"""
        search = code('aw_localroute.c')
        for old, new in (('if(!s->replay && s->traces-s->ck_traces>=s->limit){', 'if(s->traces-s->ck_traces>=s->limit){'),
                         ('    if(s->replay)return 0;', '    ')):
            self.assertEqual(search.count(old), 1, old)
            rc, out = native_run(search.replace(old, new))
            self.assertNotEqual(rc, 0, old)
            self.assertIn('Assertion', out, old)   # it ran and a check stopped it, no compile error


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
        # a plan with no way: the next, wider lattice, then (WALK-WEDGED-BALMORA-CAIUS-77) a back-out along his own
        # trail, then the grid route or the detour, then blocked by name
        planned = function(self.glue, 'static void lr_planned(edict_t *p,int st){')
        # GOTO-LOCAL-SEARCH-PROBE-CAP-77: the next lattice in AW_LocalNextLattice's order (never one that repeats the
        # plan just made point for point), said when one is skipped
        self.assertIn('int next=AW_LocalNextLattice(ix.lr_k,s);', planned)
        self.assertIn('ix.lr_k=next;lr_plan(p);return;', planned)
        self.assertIn('if(next>ix.lr_k+1)say(', planned)
        self.assertNotIn('ix.lr_k++', planned)
        self.assertLess(planned.index('if(backout_start(p))return;'), planned.index('lr_no_way(p);'))
        no_way = function(self.glue, 'static void lr_no_way(edict_t *p){')
        # GOTO-VALIDATED-ROUTE-RECOVERY-77: the blocked words formatted first and offered to the recovery, then the
        # same end with exactly them
        words = 'Q_snprintf(end,sizeof(end),"no way to %s within the local route\'s lattices'
        self.assertIn(words, no_way)
        self.assertLess(no_way.index(words), no_way.index('lr_blocked(p,"%s",end);'))
        self.assertLess(no_way.index('if(detour(p,ix.lr_why))return;'), no_way.index(words))
        self.assertLess(no_way.index('else if(grid_back(p))return;'), no_way.index(words))
        # GOTO-LOCAL-SEARCH-PROBE-CAP-77: a widest plan cut at its probe limit is said as its budget spent, apart from a
        # lattice searched to its end; both words offered to the recovery before the end
        spent = no_way.index('if(s->spent)\n')
        budget = 'Q_snprintf(end,sizeof(end),"the local route\'s search budget spent: no way to %s found'
        self.assertLess(no_way.index('else if(grid_back(p))return;'), spent)
        self.assertLess(spent, no_way.index(budget))
        self.assertLess(no_way.index(budget), no_way.index(words))
        self.assertLess(no_way.index(words), no_way.index('if(rv_blocked(p,end,sizeof(end)))return;'))
        self.assertLess(no_way.index('if(rv_blocked(p,end,sizeof(end)))return;'), no_way.index('lr_blocked(p,"%s",end);'))
        self.assertIn('a side, searched to its end) round local', no_way)
        self.assertEqual(no_way.count('lr_blocked(p,"%s",end);'), 1)
        words = function(self.glue, 'static void lr_words(const aw_lr_search_t *s,int st,char *out,int size){')
        for w in ('"search budget spent, no way found"', '"part of the way, its search budget spent"',
                  '"; %ld probes in %ld frames",s->traces,s->frames',
                  '" (the plan\'s limit of %ld), %ld of the lattice\'s %d "'):
            self.assertIn(w, words, w)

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

    def test_the_floor_probe_tells_the_land_from_an_objects_top(self):
        # GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: the floor probe's own SV_Move hands back its trace of the world's own hull
        # (in an exterior frame the grafted land), no trace more; a floor above it is an object's, in a CHIM frame only
        floor = function(self.pf, 'static int lr_floor(void *context,float x,float y,float top,float bottom,float *z,'
                                  'float *nz,int *blocker){')
        move = floor.index('tr=SV_Move(a,e->v.mins,e->v.maxs,b,w->type,e);')
        self.assertLess(floor.index('sv_move_world=&land;'), move)
        self.assertLess(move, floor.index('sv_move_world=NULL;'))
        self.assertEqual(floor.count('SV_Move('), 1)
        self.assertNotIn('SV_ClipMoveToEntity(', floor)
        self.assertIn('if(aw_chim_ground_span && aw_chim_ground_span(a,&lo,&hi) &&\n'
                      '       (land.fraction>=1 || land.endpos[2]<tr.endpos[2]-LR_ON_LAND))*blocker=lr_blocker(&tr);',
                      floor)
        self.assertLess(floor.index('return AW_LR_WATER;'), floor.index('aw_chim_ground_span('))
        world = uncommented(code('world.c'))
        sv_move = function(world, 'trace_t SV_Move (vec3_t start, vec3_t mins, vec3_t maxs, vec3_t end, int type, '
                                  'edict_t *passedict)\n{')
        clip = 'clip.trace = SV_ClipMoveToEntity ( sv.edicts, start, mins, maxs, end );'
        self.assertIn(clip + '\n\tif (sv_move_world)\n\t{\n\t\t*sv_move_world = clip.trace;\n\t\tsv_move_world = NULL;'
                             '\n\t}', sv_move)
        self.assertLess(sv_move.index('sv_move_world = NULL;'), sv_move.index('SV_ClipToLinks'))
        self.assertIn('trace_t *sv_move_world;', world)
        self.assertIn('extern trace_t *sv_move_world;', code('world.h'))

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

    def test_the_plan_limit_fits_the_lattice(self):
        # GOTO-LOCAL-SEARCH-PROBE-CAP-77: the widest lattice's plan may search all of it (AW_LR_POINT_TRACES a point);
        # up to v0.0.77-dev2 every plan stopped at AW_LR_PLAN_TRACES, about 300 of its 4096 points expanded
        header = code('aw_localroute.h')
        self.assertRegex(header, r'#define AW_LR_POINT_TRACES 8\b')
        self.assertRegex(header, r'#define AW_LR_CLEAR_UNIT 4\.0f\b')
        self.assertIn('long limit;', header)
        self.assertIn('int spent,edge;', header)
        self.assertIn('long traces,expanded,stood,frames;', header)
        core = uncommented(code('aw_localroute.c'))
        self.assertIn('return step>=AW_LR_STEP_WIDE?(long)size*(long)size*AW_LR_POINT_TRACES:AW_LR_PLAN_TRACES;', core)
        self.assertIn('s->limit=AW_LocalPlanTraces(size,step);', core)
        run = function(core, 'int AW_LocalSearchRun(aw_lr_search_t *s,int budget){')
        self.assertIn('if(!s->replay && s->traces-s->ck_traces>=s->limit){s->spent=1;finish(s);'
                      'if(s->state!=AW_LR_RUNNING)return s->state;continue;}', run)
        self.assertNotIn('AW_LR_PLAN_TRACES', run)
        self.assertIn('s->frames++;', run)
        # the 72 by 72 lattice only after a plan on the 48 by 48 one that met its edge or had its goal past it
        nxt = function(core, 'int AW_LocalNextLattice(int k,const aw_lr_search_t *s){')
        self.assertIn('if(k==0 && s && !s->edge && s->goal_inside)return 2;', nxt)
        judge = function(core, 'static int judge(aw_lr_search_t *s,int n,int d){')
        self.assertIn('if(m<0){s->edge=1;return 0;}', judge)
        # the raise not traced through a column the floor probe already dropped the box through; one byte a point more
        self.assertIn('!column_clear(s,a[2]<=b[2]?n:m,z)', judge)
        self.assertIn('keep_clear(s,m,top);', judge)
        self.assertIn('+5', function(core, 'unsigned long AW_LocalSearchBytes(int size){'))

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


SHIP_DECKS = r"""
#include "quakedef.h"
#include "aw_localroute.h"
#include "aw_pathfind.h"
#include <assert.h>
/* the prison ship by its deck: solid at height 17, from local y 100 to 300; the stairs beyond it are open. A board
 * across at y BOARD, solid from height LOW to HIGH: a counter's top, a low beam, a cabin wall on the deck */
vec3_t vec3_origin;
enum {LR_END_TARGET,LR_END_LEG,LR_END_RV};
static struct {int being,far,window,lr_end,lr_undo_legs;float half,aim[3],lr_goal[3];} ix;
static int traces,deck=1;static float board,low,high,sneak;static aw_pf_step_t last;
float AW_MoveEyeDrop(const struct edict_s *p){(void)p;return sneak;}
const aw_pf_step_t *AW_PathfindStep(int i){return i>=0 && i==ix.lr_undo_legs-1?&last:NULL;}
trace_t SV_Move(vec3_t a,vec3_t mins,vec3_t maxs,vec3_t b,int type,edict_t *pass)
{
    trace_t t;float k,y,z;(void)pass;
    assert(mins==vec3_origin && maxs==vec3_origin && type==MOVE_NOMONSTERS);traces++;   /* a line; a person is no wall */
    memset(&t,0,sizeof(t));t.fraction=1;
    if(deck && (a[2]-17)*(b[2]-17)<0){k=(17-a[2])/(b[2]-a[2]);y=a[1]+k*(b[1]-a[1]);if(y>=100 && y<=300)t.fraction=k;}
    if(high>low && (a[1]-board)*(b[1]-board)<0){
        k=(board-a[1])/(b[1]-a[1]);z=a[2]+k*(b[2]-a[2]);if(z>=low && z<=high && k<t.fraction)t.fraction=k;
    }
    return t;
}
static void grid_end(float x,float y,float z){last.at[0]=x;last.at[1]=y;last.at[2]=z-24;ix.lr_undo_legs=6;}   /* feet */
static void beam(float y,float from,float to){board=y;low=from;high=to;}
%s
static aw_lr_search_t s;static edict_t p;
static int ends(float x,float y,float z){s.points=2;s.route[1][0]=x;s.route[1][1]=y;s.route[1][2]=z;return end_blind(&p,&s);}
int main(void)
{
    p.v.view_ofs[2]=22;p.v.mins[2]=-24;s.reach=48;s.step=8;
    ix.being=1;ix.lr_end=LR_END_TARGET;ix.half=7;grid_end(12,241,43);   /* the grid's last point: his own deck */
    ix.lr_goal[0]=ix.aim[0]=9;ix.lr_goal[1]=ix.aim[1]=225;ix.lr_goal[2]=43;ix.aim[2]=51;   /* the guard on the upper deck */
    assert(ends(9,268,-9));                    /* on the deck under him: what won up to v0.0.78-dev5 */
    assert(ends(9,225,-9));
    assert(!ends(9,268,43));                   /* on his own deck */
    ix.aim[2]=-1;ix.lr_goal[2]=-9;assert(!ends(20,180,-9));ix.aim[2]=51;ix.lr_goal[2]=43;   /* both below: the first legs */
    /* what stands in the line's last few units is at the person itself */
    ix.aim[2]=20;assert(!ends(9,225,-9));ix.aim[2]=51;
    /* the grid route ends no better: under him too, or it has no end to ask */
    grid_end(30,150,-9);assert(!ends(9,268,-9));
    grid_end(12,241,43);ix.lr_undo_legs=0;assert(!ends(9,268,-9));
    /* a cabin wall between him and the grid's end on his deck: still his floor, and the way below is not */
    grid_end(12,275,43);beam(250,17,90);assert(ends(9,268,-9));
    grid_end(12,275,9);assert(!ends(9,268,-9));            /* an end on neither floor */
    beam(0,0,0);
    /* a trader on his own floor, a beam low over the counter between: the last look says nothing for a grid route that
     * ends before the counter too, however the plans' lengths compare */
    deck=0;ix.aim[2]=-1;ix.lr_goal[2]=-9;beam(200,5,40);
    grid_end(60,170,-9);assert(!ends(9,180,-9));
    grid_end(20,232,-9);assert(ends(9,180,-9));            /* one that comes round behind it, in his sight, is better */
    sneak=10;assert(!ends(9,180,-9));sneak=0;              /* sneaking he looks under the beam: his eye, as the game has it */
    deck=1;beam(0,0,0);ix.aim[2]=51;ix.lr_goal[2]=43;grid_end(12,241,43);
    /* judged for a person in this scene, by the plan's own end */
    traces=0;
    ix.being=0;assert(!ends(9,268,-9));ix.being=1;
    ix.far=1;assert(!ends(9,268,-9));ix.far=0;ix.window=1;assert(!ends(9,268,-9));ix.window=0;
    ix.lr_end=LR_END_LEG;assert(!ends(9,268,-9));ix.lr_end=LR_END_TARGET;
    assert(!ends(9,300,-9));                   /* its kept points stop short of its end */
    s.points=0;assert(!end_blind(&p,&s));
    assert(!traces);
    return 0;
}
"""


@unittest.skipIf(os.name == 'nt' or not shutil.which('cc'), 'a Linux C compiler')
class RouteUnderAPerson(unittest.TestCase):
    """SHIP-GUARD-FOLLOW-STOPS-BELOW-78: the ship's guard waited on the upper deck; the local route to the place under him,
    on the deck below, was shorter than the grid route to his own deck and won, and the walk went back and forth below
    until the leg's time was up. A found way whose end cannot see the person never wins against a grid route that ends
    better: in his sight, or on his floor when the found way does not. A beam or a counter in the last look alone decides
    nothing."""

    def setUp(self):
        self.glue = code('aw_interact.c')

    def compiled(self, blind):
        with tempfile.TemporaryDirectory() as tmp:
            source, exe = Path(tmp) / 'decks.c', Path(tmp) / 'decks'
            source.write_text(SHIP_DECKS.replace('%s', blind), encoding='latin-1')
            built = subprocess.run(['cc', '-std=gnu89', '-O1', '-w', *UBSAN, '-I' + str(SRC), str(source), '-lm', '-o', str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            return subprocess.run([str(exe)], capture_output=True, text=True)

    def test_a_route_that_ends_under_him_is_out_of_his_sight(self):
        blind = '\n'.join(function(self.glue, head) for head in (
            'static int seen_from(edict_t *p,const float *at){', 'static int end_blind(edict_t *p,const aw_lr_search_t *s){'))
        done = self.compiled(blind)
        self.assertEqual(done.returncode, 0, done.stderr)
        # each broken copy fails there
        for old, new in (('eye[2]+=p->v.view_ofs[2]-AW_MoveEyeDrop(p);', 'eye[2]=to[2];'), ('-AW_MoveEyeDrop(p)', ''),
                         ('<=ix.half+4;', '<=ix.half+400;'), ('<=ix.half+4;', '<=0;'),
                         ('if(!ix.being || ', 'if('), ('ix.lr_end!=LR_END_TARGET || ', ''),
                         ('>s->reach+s->step ||', '>s->reach+400 ||'), ('MOVE_NOMONSTERS', 'MOVE_NORMAL'),
                         (' || seen_from(p,at))return 0;', ')return 0;'), ('if(seen_from(p,end))return 1;', ''),
                         ('if(seen_from(p,end))return 1;', 'return 1;'), ('end[2]-=p->v.mins[2];', ''),
                         ('return fabs(at[2]-ix.lr_goal[2])>AW_LR_LEVEL && ', 'return '),
                         (' && fabs(end[2]-ix.lr_goal[2])<=AW_LR_LEVEL;', ';'), ('ix.lr_undo_legs-1)', 'ix.lr_undo_legs)')):
            self.assertEqual(blind.count(old), 1, old)
            self.assertNotEqual(self.compiled(blind.replace(old, new)).returncode, 0, old)

    def test_the_grid_route_is_taken_then(self):
        planned = function(uncommented(self.glue), 'static void lr_planned(edict_t *p,int st){')
        self.assertIn('int blind=st==AW_LR_FOUND && !ix.lr_drop && end_blind(p,s);', planned)
        self.assertRegex(planned, r'int grid=st==AW_LR_NONE \|\| blind \|\| off_floor \|\|\s+\(!ix\.lr_drop && AW_LocalPreferGrid\(')
        # asked before the grid route is given up, only where there is one
        self.assertLess(planned.index('if(ix.lr_grid_estimate>0){'), planned.index('end_blind(p,s)'))
        self.assertLess(planned.index('end_blind(p,s)'), planned.index('ix.route=IX_RK_STRAIGHT;'))


POINT_FLOORS = r"""
#include "quakedef.h"
#include "aw_localroute.h"
#include "aw_pathfind.h"
#include <assert.h>
/* a point on the floor under a landing: the hall's own numbers (the box's middle; a grid point is a place for his feet) */
enum {LR_END_TARGET,LR_END_LEG,LR_END_RV};
static struct {int spot,ground,far,window,lr_end,lr_undo_legs,lr_drop,crossings,lr_regrids;
    float lr_goal[3],lr_grid_estimate;} ix;
static aw_pf_step_t last;
const aw_pf_step_t *AW_PathfindStep(int i){return i>=0 && i==ix.lr_undo_legs-1?&last:NULL;}
static void grid_end(float x,float y,float z){last.at[0]=x;last.at[1]=y;last.at[2]=z-24;ix.lr_undo_legs=8;}
%s
static aw_lr_search_t s;static edict_t p;
static int ends(float x,float y,float z){s.points=2;s.route[1][0]=x;s.route[1][1]=y;s.route[1][2]=z;return end_off_floor(&p,&s);}
int main(void)
{
    p.v.mins[2]=-24;s.reach=32;s.step=8;ix.spot=1;ix.lr_end=LR_END_TARGET;
    ix.lr_goal[0]=-19;ix.lr_goal[1]=616;ix.lr_goal[2]=55;grid_end(-17,612,52);
    assert(ends(15,606,249));                      /* on the landing over it: the way that won up to v0.0.78 */
    assert(ends(-15,612,-140));                    /* on a floor under it */
    assert(!ends(-15,612,57));                     /* on its floor */
    assert(!ends(10,606,85));                      /* up the slope to it */
    grid_end(-17,612,249);assert(!ends(15,606,249));   /* the grid ends on the landing too: no better */
    grid_end(-17,612,52);ix.lr_undo_legs=0;assert(!ends(15,606,249));ix.lr_undo_legs=8;
    /* judged for a point whose height is given, in this scene, by the plan's own end */
    ix.spot=0;assert(!ends(15,606,249));ix.spot=1;
    ix.ground=1;assert(!ends(15,606,249));ix.ground=0;     /* a waypoint walk's heights are a hint */
    ix.far=1;assert(!ends(15,606,249));ix.far=0;ix.window=1;assert(!ends(15,606,249));ix.window=0;
    ix.lr_end=LR_END_LEG;assert(!ends(15,606,249));ix.lr_end=LR_END_TARGET;
    assert(!ends(60,606,249));                     /* its kept points stop short of its end */
    s.points=0;assert(!end_off_floor(&p,&s));
    /* no grid route waits any more: planned again from here, twice a run at most */
    s.points=2;s.route[1][0]=-17;s.route[1][1]=600;s.route[1][2]=248;
    assert(grid_again(&s,AW_LR_FOUND));
    assert(!grid_again(&s,AW_LR_PARTIAL) && !grid_again(&s,AW_LR_NONE));
    ix.lr_grid_estimate=629;assert(!grid_again(&s,AW_LR_FOUND));ix.lr_grid_estimate=0;    /* weighed as it is */
    ix.lr_drop=1;assert(!grid_again(&s,AW_LR_FOUND));ix.lr_drop=0;                         /* a drop is meant */
    ix.lr_undo_legs=0;assert(!grid_again(&s,AW_LR_FOUND));ix.lr_undo_legs=8;              /* the run had none */
    ix.crossings=1;assert(!grid_again(&s,AW_LR_FOUND));ix.crossings=0;
    ix.lr_regrids=2;assert(!grid_again(&s,AW_LR_FOUND));ix.lr_regrids=1;assert(grid_again(&s,AW_LR_FOUND));
    /* A door, after the walk has left the old grid's start. */
    ix.spot=0;s.spent=1;assert(grid_again(&s,AW_LR_PARTIAL));
    assert(!grid_again(&s,AW_LR_NONE) && !grid_again(&s,AW_LR_FOUND));
    ix.lr_regrids=2;assert(!grid_again(&s,AW_LR_PARTIAL));ix.lr_regrids=1;
    ix.crossings=1;assert(!grid_again(&s,AW_LR_PARTIAL));ix.crossings=0;
    ix.lr_grid_estimate=2415;assert(!grid_again(&s,AW_LR_PARTIAL));ix.lr_grid_estimate=0;
    ix.lr_undo_legs=0;assert(!grid_again(&s,AW_LR_PARTIAL));ix.lr_undo_legs=8;
    ix.lr_drop=1;assert(!grid_again(&s,AW_LR_PARTIAL));ix.lr_drop=0;
    ix.lr_end=LR_END_LEG;assert(!grid_again(&s,AW_LR_PARTIAL));ix.lr_end=LR_END_TARGET;
    ix.far=1;assert(!grid_again(&s,AW_LR_PARTIAL));ix.far=0;
    ix.window=1;assert(!grid_again(&s,AW_LR_PARTIAL));ix.window=0;
    s.spent=0;assert(!grid_again(&s,AW_LR_PARTIAL));ix.spot=1;
    s.route[1][2]=57;assert(!grid_again(&s,AW_LR_FOUND));                                  /* on its floor */
    return 0;
}
"""


POCKET = r"""
#include "quakedef.h"
#include "aw_localroute.h"
#include <assert.h>
/* the pocket beside the ramp of Arkngthand's Hall of Centrifuge: local 32 692 178, the point -19 616 55 */
enum {LR_END_TARGET,LR_END_LEG,LR_END_RV};enum {IX_RK_GRID,IX_RK_STRAIGHT};
static struct {int spot,ground,far,window,lr_end,lr_undo_legs,legs,leg,route,lr_goal_set,lr_floor,lr_open;
    float aim[3],lr_plan_goal[3],lr_grid_estimate;} ix;
static int planned,again;
static void lr_walk_again(void){again++;}
static void lr_target(edict_t *p,const char *why){(void)p;(void)why;assert(ix.lr_floor==1);planned++;}
%s
static aw_lr_search_t s;static edict_t p;
static int down(void){int r;ix.lr_floor=0;planned=again=0;r=pocket_down(&p,&s);assert(planned==r && again==r);return r;}
int main(void)
{
    p.v.origin[0]=32;p.v.origin[1]=692;p.v.origin[2]=178;ix.spot=1;
    ix.aim[0]=-19;ix.aim[1]=616;ix.aim[2]=55;
    ix.lr_undo_legs=15;ix.legs=8;ix.leg=1;ix.route=IX_RK_GRID;ix.lr_grid_estimate=629;ix.lr_plan_goal[2]=400;
    assert(down() && ix.route==IX_RK_STRAIGHT && !ix.legs && !ix.leg && !ix.lr_undo_legs && !(ix.lr_grid_estimate>0));
    assert(ix.lr_goal_set==1 && ix.lr_plan_goal[2]==55);          /* to the point itself, not the grid route's */
    ix.lr_end=LR_END_LEG;assert(down());                          /* no way to the grid route's first point either */
    ix.lr_end=LR_END_RV;assert(!down());ix.lr_end=LR_END_TARGET;  /* a recovery's own plan */
    ix.lr_open=1;assert(!down());ix.lr_open=0;                    /* a lattice before it not searched to its end */
    s.edge=1;assert(!down());s.edge=0;                            /* a way led out of this one: no pocket */
    s.spent=1;assert(!down());s.spent=0;                          /* not searched to its end */
    s.closed[AW_LR_UNLOADED]=1;assert(!down());s.closed[AW_LR_UNLOADED]=0;
    ix.aim[2]=170;assert(!down());ix.aim[2]=300;assert(!down());ix.aim[2]=55;      /* not below, over him */
    ix.spot=0;assert(!down());ix.spot=1;ix.ground=1;assert(!down());ix.ground=0;
    ix.far=1;assert(!down());ix.far=0;ix.window=1;assert(!down());ix.window=0;
    assert(down());assert(!pocket_down(&p,&s));                   /* once a run */
    return 0;
}
"""


LATTICE_OPEN = 'static int lattice_open(const aw_lr_search_t *s){'
# lr_start, lr_planned and pocket_down as they are, the rest of the walk stubbed: a pocket's plan from lattice to lattice
LATTICES = r"""
#include "quakedef.h"
#include "aw_localroute.h"
#include "aw_move.h"
#include <assert.h>
#include <stdio.h>
enum {LR_END_TARGET,LR_END_LEG,LR_END_RV};enum {IX_RK_GRID,IX_RK_STRAIGHT};enum {IX_FAR,IX_WALK};enum {IX_DROP_NONE};
static struct {int spot,ground,far,window,cross,lr_traces,lr_plans,lr_level,lr_searching,lr_drop,route,grid_used,all_legs,
    all_seams,legs,leg,prev_ok,lr_ahead,lr_seg,lr_partial,lr_drop_route,lr_falling,lr_at_top,lr_used,lr_stalls,lr_k,lr_end,
    lr_undo_legs,lr_undo_seams,lr_undo_used,lr_regrids,lr_regrid,lr_open,lr_floor,lr_goal_set,nearest_before,crossings,
    lr_replans;
    char lr_why[96],lr_drop_said[96];double lr_best_at;
    float aim[3],lr_goal[3],lr_plan_goal[3],lr_reach,lr_grid_estimate,lr_best_along,lr_drop_from[3],lr_drop_to[3],
          lr_drop_most,lr_land_lo,lr_land_hi;} ix;
double realtime=1;
static aw_lr_search_t s;static edict_t p;
static struct {int edge,spent,unloaded;} left[AW_LR_SIZES];   /* what each lattice's search leaves */
static int planned,down,blocked,stops,forgot;   /* STOPS: an earlier walk's, in the store */
static const aw_lr_search_t *AW_PathfindLocal(void){return &s;}
static int AW_PathfindFailsForget(void){int n=stops;stops=0;forgot+=n>0;return n;}
/* the next search begun: nothing of the last one stays in S (AW_LocalSearchBegin), then it runs and finds no way */
static void lr_plan(edict_t *e){
    (void)e;planned++;memset(&s,0,sizeof(s));
    s.size=AW_LocalSize(ix.lr_k);s.step=AW_LocalSpacing(ix.lr_k);s.closest=-1;s.goal_inside=1;
    s.edge=left[ix.lr_k].edge;s.spent=left[ix.lr_k].spent;s.closed[AW_LR_UNLOADED]=left[ix.lr_k].unloaded;
}
static void lr_walk_again(void){}
static void lr_target(edict_t *e,const char *why){(void)e;(void)why;assert(ix.lr_floor==1);down++;}
%s
static int chooses_grid(int st,int spent,int reaches,int crossed,float estimate){
    memset(&ix,0,sizeof(ix));memset(&s,0,sizeof(s));grid_calls=0;
    ix.lr_end=LR_END_TARGET;ix.lr_grid_estimate=estimate;ix.nearest_before=reaches;ix.crossings=crossed;
    s.closest=-1;s.spent=spent;s.length=43;s.left=1158;
    lr_planned(&p,st);
    assert(grid_calls<=1);
    if(!grid_calls)assert(ix.lr_grid_estimate==0 && ix.lr_partial);
    return grid_calls;
}
static int left_once;
static void path(int first,int edge,int spent,int unloaded){
    memset(left,0,sizeof(left));left[first].edge=edge;left[first].spent=spent;left[first].unloaded=unloaded;
    ix.lr_floor=0;planned=down=blocked=0;
    lr_start(&p,ix.aim,0,12,LR_END_TARGET,"to the point");
    while(!down && !blocked){
        int had=stops;
        assert(planned<=2*AW_LR_SIZES);lr_planned(&p,AW_LR_NONE);
        if(had && !stops && left_once){memset(left,0,sizeof(left));s.edge=0;}
    }
    assert(planned>=2 && ix.lr_k==AW_LR_SIZES-1);   /* the widest lattice was the last */
}
int main(void){
    int k;
    p.v.origin[0]=32;p.v.origin[1]=692;p.v.origin[2]=178;ix.spot=1;ix.aim[0]=-19;ix.aim[1]=616;ix.aim[2]=55;
    path(0,0,0,0);assert(down==1 && !blocked);                         /* every lattice to its end: enclosed */
    for(k=0;k<AW_LR_SIZES;k+=AW_LR_SIZES-1){                           /* the first, or the widest itself */
        path(k,0,0,1);assert(!down && blocked==1);                     /* ground not loaded */
        path(k,0,1,0);assert(!down && blocked==1);                     /* its probes spent */
        path(k,1,0,0);assert(!down && blocked==1);                     /* a way led off it */
    }
    path(0,0,0,0);assert(down==1 && !blocked);                         /* a new plan begins clean */
    /* MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: an earlier walk's stops are forgotten after the last lattice, once, and the plan
     * made again from the first; only then is it given up */
    k=planned;stops=3;ix.lr_replans=0;path(0,0,0,0);
    assert(forgot==1 && !stops && ix.lr_replans==1 && planned==2*k && down==1 && !blocked);
    path(0,0,0,0);assert(forgot==1 && ix.lr_replans==1 && planned==k);   /* none left */
    stops=1;left_once=1;path(0,1,0,0);left_once=0;                     /* an edge before they went says nothing now */
    assert(forgot==2 && down==1 && !blocked);
    /* part of the way: taken, unless the goal lies within the lattice and a step was closed for an earlier walk's stop */
    for(k=0;k<4;k++){
        int had=planned,gone=forgot;
        memset(&s,0,sizeof(s));ix.lr_partial=0;stops=k!=3;s.closest=-1;s.goal_inside=k!=1;s.closed[AW_LR_FAILED]=k==2?0:2;
        lr_planned(&p,AW_LR_PARTIAL);
        if(k)assert(ix.lr_partial && planned==had && forgot==gone && stops==(k!=3));
        else assert(!ix.lr_partial && planned==had+1 && forgot==gone+1 && !stops);
    }
    stops=0;
    assert(!grid_calls);
    assert( chooses_grid(AW_LR_PARTIAL,1,1,0,2415));
    assert(!chooses_grid(AW_LR_PARTIAL,1,0,0,2415));
    assert(!chooses_grid(AW_LR_PARTIAL,0,1,0,2415));
    assert(!chooses_grid(AW_LR_PARTIAL,1,1,1,2415));
    assert( chooses_grid(AW_LR_PARTIAL,0,1,0,900));
    assert( chooses_grid(AW_LR_NONE,0,0,0,2415));
    return 0;
}
"""
LATTICES_BETWEEN = r"""
static void say(const char *f,...){(void)f;}
static const char *verb(void){return "goto";}
static void lr_blocked(edict_t *e,const char *f,...){(void)e;(void)f;blocked++;}
static void lr_words(const aw_lr_search_t *q,int st,char *o,int n){(void)q;(void)st;(void)n;o[0]=0;}
static void lr_goal_name(char *o,int n){(void)n;o[0]=0;}
static int grid_again(const aw_lr_search_t *q,int st){(void)q;(void)st;return 0;}
static void plan_route(edict_t *e){(void)e;assert(0);}
static int end_blind(edict_t *e,const aw_lr_search_t *q){(void)e;(void)q;return 0;}
static int end_off_floor(edict_t *e,const aw_lr_search_t *q){(void)e;(void)q;return 0;}
static int grid_calls;
static void grid_go(edict_t *e){(void)e;assert(ix.lr_grid_estimate>0);grid_calls++;}
static void run_key(void){}
static void stage(int n){(void)n;}
static int backout_start(edict_t *e){(void)e;return 0;}                /* no trail to go back along */
static void lr_no_way(edict_t *e){if(!pocket_down(e,AW_PathfindLocal()))blocked++;}
static const char *drop_refused(edict_t *e,const aw_lr_search_t *q){(void)e;(void)q;return "";}
static float drop_cost(edict_t *e,float d){(void)e;(void)d;return 0;}
static int no_fall_damage(edict_t *e){(void)e;return 0;}
static void lr_shape(edict_t *e,const float *g,int end){(void)e;(void)g;(void)end;}
static float AW_ActorHealth(edict_t *e){(void)e;return 55;}
static void AW_PathfindLocalTake(void){}
static int AW_PathfindLocalDrop(float *a,float *b){(void)a;(void)b;return -1;}
static void AW_PathfindLocalDrops(float m,float l,float a,float b){(void)m;(void)l;(void)a;(void)b;}
#define Q_snprintf snprintf
"""


@unittest.skipIf(os.name == 'nt' or not shutil.which('cc'), 'a Linux C compiler')
class PocketBesideTheRamp(unittest.TestCase):
    """WALK-FALLS-OFF-RAMP-EDGE-78: in Arkngthand's Hall of Centrifuge a fight took the player off the ramp's side into a pocket
    (local 32 692 178) no step leads out of, the point he walked to below: every plan found no way and the walk ended
    blocked. Enclosed there, he takes the way down by drops (tests/test_local_route_world.py PocketDrop: the room's own)."""

    def setUp(self):
        self.glue = code('aw_interact.c')

    def compiled(self, rule, world=None):
        with tempfile.TemporaryDirectory() as tmp:
            source, exe = Path(tmp) / 'pocket.c', Path(tmp) / 'pocket'
            source.write_text((world or POCKET).replace('%s', rule, 1), encoding='latin-1')
            built = subprocess.run(['cc', '-std=gnu89', '-O1', '-w', *UBSAN, '-I' + str(SRC), str(source),
                                    str(SRC / 'aw_localroute.c'), '-lm', '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            return subprocess.run([str(exe)], capture_output=True, text=True)

    def test_a_point_below_a_pocket_is_dropped_to(self):
        rule = '\n'.join((function(self.glue, LATTICE_OPEN),
                          function(self.glue, 'static int pocket_down(edict_t *p,const aw_lr_search_t *s){')))
        done = self.compiled(rule)
        self.assertEqual(done.returncode, 0, done.stderr)
        for old in ('!ix.spot || ', 'ix.ground || ', 'ix.far || ', 'ix.window || ', 'ix.lr_floor || ',
                    'ix.lr_end==LR_END_RV || ', 'ix.lr_open ||', 'lattice_open(s) || ', 's->edge || ', 's->spent || ',
                    'ix.lr_undo_legs=0;', 'ix.legs=0;', 'ix.leg=0;', 'ix.route=IX_RK_STRAIGHT;', 'ix.lr_grid_estimate=0;',
                    'VectorCopy(ix.aim,ix.lr_plan_goal);', 'ix.lr_goal_set=1;', 'ix.lr_floor=1;'):
            self.assertEqual(rule.count(old), 1, old)
            self.assertNotEqual(self.compiled(rule.replace(old, '')).returncode, 0, old)
        self.assertNotEqual(self.compiled(rule.replace('!(ix.aim[2]<p->v.origin[2]-AW_LR_STEP_HEIGHT)', '0')).returncode, 0)

    def test_it_comes_before_the_grid_route_and_the_end(self):
        glue = uncommented(self.glue)
        ends = function(glue, 'static void lr_no_way(edict_t *p){')
        for later in ('grid_back(p)', 'detour(p,ix.lr_why)', 'lr_blocked(p,"%s",end)'):
            self.assertLess(ends.index('if(pocket_down(p,s))return;'), ends.index(later), later)
        # his own trail back first; a lattice not searched to its end is kept for the whole plan, from its first one on
        planned = function(glue, 'static void lr_planned(edict_t *p,int st){')
        self.assertLess(planned.index('if(backout_start(p))return;'), planned.index('lr_no_way(p);'))
        self.assertLess(planned.index('if(lattice_open(s))ix.lr_open=1;'),
                        planned.index('int next=AW_LocalNextLattice(ix.lr_k,s);'))

    def test_a_lattice_left_off_is_kept_through_the_wider_ones(self):
        start = function(self.glue, 'static void lr_start(edict_t *p,const float *goal,int level,float reach,int end,'
                                    'const char *why){')
        down = function(self.glue, 'static int pocket_down(edict_t *p,const aw_lr_search_t *s){')
        planned = function(self.glue, 'static void lr_planned(edict_t *p,int st){')
        stops = function(self.glue, 'static int earlier_stops(edict_t *p){')
        whole = '\n'.join((function(self.glue, LATTICE_OPEN), down, LATTICES_BETWEEN, stops, start, planned))
        done = self.compiled(whole, LATTICES)
        self.assertEqual(done.returncode, 0, done.stderr)
        for old, new in (('s->spent || ', ''), (' || s->closed[AW_LR_UNLOADED]>0', ''), ('s->edge || ', ''),
                         ('if(lattice_open(s))ix.lr_open=1;', 'if(s->edge)ix.lr_open=1;'),   # up to 4b1b14438b
                         ('ix.lr_open ||', ''), ('ix.lr_k=ix.lr_open=0;', 'ix.lr_k=0;'),
                         ('if(earlier_stops(p))return;', ''), ('st==AW_LR_PARTIAL && s->goal_inside && ', 'st==AW_LR_PARTIAL && '),
                         (' && s->closed[AW_LR_FAILED]>0 && earlier_stops(p)', ' && earlier_stops(p)'),
                         (' && earlier_stops(p))return;', ' && 0)return;'), ('ix.lr_open=ix.lr_k=0;', 'ix.lr_k=0;'),
                         ('ix.lr_open=ix.lr_k=0;', 'ix.lr_open=0;')):
            self.assertEqual(whole.count(old), 1, old)
            self.assertNotEqual(self.compiled(whole.replace(old, new), LATTICES).returncode, 0, old)


# the walk's commands over the real store of stops (aw_localroute.c): a stand-in walk goes to each point through the doorway,
# the one way there, and stops in it while LEAF is shut
AGES = r"""
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "aw_localroute.h"
#include "aw_interact.h"
#define say(...) ((void)0)
#define Q_snprintf snprintf
#define VectorCopy(a,b) ((b)[0]=(a)[0],(b)[1]=(a)[1],(b)[2]=(a)[2])
#define Q_strcasecmp strcasecmp
typedef struct {int dummy;} edict_t;
static struct {int stage,lr_open,lr_k,lr_replans;} ix;
static struct {aw_ix_route_t r;int point,teleported,next;} rt;
static struct {int on,find,find_ref,finding,find_said,swim,step,last,interior,leg_from_ok,leg_to_ok;
    char name[8];float leg_from[3],leg_to[3];} wp;
static struct {char name[8];int point,step,last,find;} wp_failed;
static int wp_find_starting,uses;static edict_t body;
static char words[32][16];static int argc;
static aw_lr_fails_t store;
static float mouth[3]={258,1407,3456},in[3]={258,1399,3456},down[2]={0,-1};
static int leaf,tries,forgot,walks;
static int AW_PathfindFailsForget(void){int n=AW_LocalFailsForget(&store,0);forgot+=n>0;return n;}
static int ages;
static void rv_reset(void){}
static void rd_reset(void){}
static void AW_PathfindFailsAge(void){ages++;AW_LocalFailsAge(&store);}
static int Cmd_Argc(void){return argc;}
static char *Cmd_Argv(int k){return words[k];}
static void Cmd_TokenizeString(char *line){
    char *t,copy[160];strcpy(copy,line);
    for(argc=0,t=strtok(copy," ");t;t=strtok(NULL," "))strcpy(words[argc++],t);
}
static edict_t *player(void){return &body;}
static const char *verb(void){return "goto";}
static void usage(int use){(void)use;assert(0);}
static void fail(const char *a,const char *b,...){(void)a;(void)b;ix.stage=0;}
static void done_said(const char *a){(void)a;}
static int wp_more(void){return 0;}
static int wp_leg(int a,char *b,int c){(void)a;(void)b;(void)c;return 1;}
static int wp_number(int k){return k;}
static const char *wp_route(void){return "";}
static int waypoint_surface(float *z){(void)z;return 0;}
static int lr_plan(edict_t *p);
#define earlier_stops_plan lr_plan
%(stops)s
static int lr_plan(edict_t *p){
    if(AW_LocalFailHit(&store,mouth,in,0))return ix.lr_k<9 && earlier_stops(p);   /* no way: an earlier walk's may go */
    tries++;
    if(!leaf)return 1;
    AW_LocalFailAdd(&store,mouth,down,0,0);   /* a stall in the doorway: planned again from there */
    return lr_plan(p);
}
/* ROUTE-SWITCH-PRESS-77: a USE before the point, a run of the same walk */
static void command(int use);
static int wp_use_go(void){
    if(!uses)return 0;
    uses--;rt.next=1;command(1);return 0;
}
static void route_command(void);
static void waypoint_command(void);
static void roads_command(void){}   /* no road is asked for here */
static void command(int use){
    int next=rt.next;
    %(head)s
    walks++;ix.stage=0;
    %(age)s
    ix.lr_replans=0;ix.stage=1;(void)lr_plan(&body);
}
static void route_next(void);
%(route)s
%(next)s
/* the waypoint walk from where it is taken */
static void waypoint_command(void){
    %(taken)s
    route_next();
}
static void typed(const char *line){char copy[160];strcpy(copy,line);Cmd_TokenizeString(copy);command(0);}
int main(void){
    int k;
    /* A: a goto stops in the doorway; its own stop stays: no second try */
    leaf=1;typed("aw_goto point 1 2 3 walk path");
    assert(tries==1 && !forgot && walks==1);
    /* B: a route typed next, through the same doorway: one try more, for A's stop is an earlier walk's; stopped again, its
     * own stop stays over all its points */
    typed("aw_goto route walk path 1 2 3 4 5 6 7 8 9");
    assert(rt.r.points==3 && ages==2 && forgot==1 && tries==2);
    while(rt.r.points && rt.point<rt.r.points)route_next();
    assert(walks==4 && ages==2 && forgot==1 && tries==2);
    /* the same of a waypoint walk, its USE and its FIND runs of the walk too */
    rt.point=0;uses=2;typed("aw_goto waypoint x");
    assert(ages==3 && forgot==2 && tries==3);
    while(rt.r.points && rt.point<rt.r.points)route_next();
    rt.next=1;strcpy(words[1],"ref");command(0);                     /* wp_find_go's */
    assert(ages==3 && forgot==2 && tries==3 && walks==10);
    /* the leaf open: the next route goes through, and nothing is remembered after it */
    leaf=0;typed("aw_goto route walk path 1 2 3 4 5 6");
    while(rt.r.points && rt.point<rt.r.points)route_next();
    assert(ages==4 && forgot==3 && tries==5);
    for(k=0;k<AW_LR_FAILS;k++)assert(!store.f[k].used);
    return 0;
}
"""


@unittest.skipIf(os.name == 'nt' or not shutil.which('cc'), 'a Linux C compiler')
class EarlierWalksStops(unittest.TestCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: an earlier walk's stop in the only doorway is forgotten once by the next walk. A route
    and a waypoint walk are one walk each: they age the stops when they are taken, not at a point, a USE or a FIND (until
    then a route typed after a blocked goto aged none, and its first point found the doorway closed)."""

    def setUp(self):
        self.glue = code('aw_interact.c')

    def compiled(self, glue):
        command = function(glue, 'static void command(int use){')
        head = command[command.index('    rt.next=0;'):command.index('    for(k=0;k+1<Cmd_Argc()')]
        age = command[command.index('    rv_reset();'):command.index('    ix.lr_drop_route=-1;')]
        taken = function(glue, 'static void waypoint_command(void){')
        taken = taken[taken.index('    wp.on=1;\n'):taken.index('    /* the start line: the route by its title')]
        text = AGES
        for name, part in (('stops', function(glue, 'static int earlier_stops(edict_t *p){')), ('head', head), ('age', age),
                           ('route', function(glue, 'static void route_command(void){')),
                           ('next', function(glue, 'static void route_next(void){')), ('taken', taken)):
            text = text.replace('%(' + name + ')s', part, 1)
        with tempfile.TemporaryDirectory() as tmp:
            source, exe = Path(tmp) / 'ages.c', Path(tmp) / 'ages'
            source.write_text(text, encoding='latin-1')
            built = subprocess.run(['cc', '-std=gnu89', '-O1', '-w', *UBSAN, '-ffunction-sections', '-Wl,--gc-sections',
                                    '-I' + str(SRC), str(source), str(SRC / 'aw_localroute.c'),
                                    str(SRC / 'aw_interact_rules.c'), '-lm', '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            return subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)

    def test_a_route_ages_them_once_when_it_is_taken(self):
        done = self.compiled(self.glue)
        self.assertEqual(done.returncode, 0, done.stderr)
        typed = '    rt.r=r;rt.point=0;rt.teleported=0;wp.on=0;\n'
        for old, new in ((typed + '    AW_PathfindFailsAge();', typed),                      # up to 1255e3622e
                         ('    wp.on=1;\n    AW_PathfindFailsAge();', '    wp.on=1;\n'),
                         ('if(!next)AW_PathfindFailsAge();', 'AW_PathfindFailsAge();'),     # at every point
                         ('if(!next)AW_PathfindFailsAge();', '')):
            self.assertEqual(self.glue.count(old), 1, old)
            self.assertNotEqual(self.compiled(self.glue.replace(old, new)).returncode, 0, old)
        # nothing else ages them: no point, no FIND, no USE
        self.assertEqual(uncommented(self.glue).count('AW_PathfindFailsAge();'), 3)


@unittest.skipIf(os.name == 'nt' or not shutil.which('cc'), 'a Linux C compiler')
class RouteOverAPoint(unittest.TestCase):
    """WALK-FALLS-OFF-RAMP-EDGE-78: from the landing over a point in Arkngthand's Hall of Centrifuge a plan of 19 units to the
    landing's edge won over the grid route of 629 down the ramp, and the straight last stretch stepped off: 190 down. A found
    way to a point that ends on another floor never wins against a grid route that ends on the point's, and a ledge on the
    straight last stretch ends it: the way is planned with the point's height counted."""

    def setUp(self):
        self.glue = code('aw_interact.c')

    def compiled(self, rule):
        with tempfile.TemporaryDirectory() as tmp:
            source, exe = Path(tmp) / 'floors.c', Path(tmp) / 'floors'
            source.write_text(POINT_FLOORS.replace('%s', rule), encoding='latin-1')
            built = subprocess.run(['cc', '-std=gnu89', '-O1', '-w', *UBSAN, '-I' + str(SRC), str(source),
                                    str(SRC / 'aw_localroute.c'), '-lm', '-o', str(exe)], capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            return subprocess.run([str(exe)], capture_output=True, text=True)

    def test_a_way_that_ends_on_another_floor_loses(self):
        rule = '\n'.join((function(self.glue, 'static int ends_elsewhere(const aw_lr_search_t *s){'),
                          function(self.glue, 'static int end_off_floor(edict_t *p,const aw_lr_search_t *s){'),
                          re.search(r'^#define IX_REGRIDS .*$', self.glue, re.M).group(0),
                          function(self.glue, 'static int grid_again(const aw_lr_search_t *s,int st){')))
        done = self.compiled(rule)
        self.assertEqual(done.returncode, 0, done.stderr)
        for old, new in (('!ix.spot || ', ''), ('ix.ground || ', ''), ('ix.far || ', ''), ('ix.window || ', ''),
                         ('ix.lr_end!=LR_END_TARGET || ', ''), ('flat<=s->reach+s->step && ', ''),
                         ('AW_LocalLevelOk(at[2]-ix.lr_goal[2],flat)', '0'), ('-p->v.mins[2]', ''),
                         ('st==AW_LR_FOUND && ', ''), ('!ix.lr_drop && ', ''), ('!(ix.lr_grid_estimate>0) && ', ''),
                         ('ix.lr_undo_legs>0 && ', ''), ('!ix.crossings &&', ''), ('ix.lr_regrids<IX_REGRIDS && ', ''),
                         ('ix.lr_undo_legs<1 || ', ''), ('<=AW_LR_LEVEL;', '<=1000;')):
            self.assertEqual(rule.count(old), 1, old)
            if old == 'ix.lr_undo_legs<1 || ':
                continue   # AW_PathfindStep(-1) is none too: the test only spares the call
            self.assertNotEqual(self.compiled(rule.replace(old, new)).returncode, 0, old)
        planned = function(uncommented(self.glue), 'static void lr_planned(edict_t *p,int st){')
        self.assertIn('int off_floor=st==AW_LR_FOUND && !ix.lr_drop && end_off_floor(p,s);', planned)
        self.assertIn('int grid=st==AW_LR_NONE || blind || off_floor ||', planned)
        # with no grid route waiting it is planned again before that way is taken; none from here: the local route goes on
        self.assertRegex(planned, r'ix\.lr_regrids\+\+;ix\.lr_searching=0;\s+ix\.lr_regrid=1;plan_route\(p\);'
                                  r'ix\.lr_regrid=0;\s+return;')
        self.assertLess(planned.index('if(grid_again(s,st)){'), planned.index('if(ix.lr_grid_estimate>0){'))
        route = function(uncommented(self.glue), 'static void plan_route(edict_t *p){')
        self.assertLess(route.index('if(kind==AW_PF_ROUTE_NONE && ix.lr_regrid){'), route.index('fail("no route"'))

    def test_the_straight_last_stretch_looks_for_a_ledge(self):
        glue = uncommented(self.glue)
        walk = function(glue, 'static void spot_frame(edict_t *p,usercmd_t *cmd){')
        self.assertRegex(walk, r'ledge=ix\.path && !ix\.ground && !landing && verdict==AW_IX_GOING && distance>1 &&\s+'
                               r'AW_FightEdgeAhead\(p,')
        self.assertLess(walk.index('AW_FightEdgeAhead('), walk.index('cmd->forwardmove=walk_speed()'))
        plan = walk[walk.index('if((floor_off || ledge) && ix.path){'):]
        self.assertLess(plan.index('ix.lr_floor=1;'), plan.index('lr_target(p,floor_off?'))
        self.assertLess(plan.index('return;'), plan.index('stop_run_key();'))
        # declared before its use: its arguments are floats
        self.assertLess(glue.index('int AW_FightEdgeAhead(edict_t *p,float x,float y,float most);'),
                        glue.index('AW_FightEdgeAhead(p,'))
        self.assertIn('int AW_FightEdgeAhead(struct edict_s *p,float x,float y,float most);', code('aw_fight.h'))


PERSON_MOVED = r"""
#include "quakedef.h"
#include "aw_interact.h"
#include <assert.h>
/* a walk to a person who walks on: planned to 1 363 27 (his feet) at the stairs' top, he goes on along the upper deck */
enum {IX_OFF,IX_KEYS,IX_WALK};
#define IX_TALK_STOP 48
#define IX_PERSON_PLANS 3
static struct {int being,path,far,window,person_plans,retried,avoiding,waits,stage;
    int lr_goal_set,lr_undo_legs,lr_leg_tried,lr_ahead,lr_searching;float lr_grid_estimate,lr_plan_goal[3];
    double evade_until,wait_until;aw_ix_walk_t walk;char label[8];} ix;
double realtime=5;
static edict_t guard,p;static int there=1,scene=1,said;
static int here(float *at){VectorCopy(guard.v.origin,at);return scene;}
static edict_t *being_now(const float *near){(void)near;return there?&guard:NULL;}
static const char *verb(void){return "goto";}
static void place_words(edict_t *e,char *out,int n){(void)e;(void)n;out[0]=0;}
static void say(const char *fmt,...){(void)fmt;said++;}
static void stage(int s){ix.stage=s;}
void AW_InteractWalkStart(aw_ix_walk_t *w,double now){(void)w;assert(now==5);}
%s
static int at(float x,float y,float feet){
    guard.v.origin[0]=x;guard.v.origin[1]=y;guard.v.origin[2]=feet+24;guard.v.mins[2]=-24;
    ix.stage=IX_WALK;ix.lr_goal_set=1;ix.lr_leg_tried=2;ix.lr_undo_legs=3;ix.lr_searching=1;
    ix.lr_plan_goal[0]=1;ix.lr_plan_goal[1]=363;ix.lr_plan_goal[2]=27;
    return person_moved(&p);
}
int main(void)
{
    ix.being=ix.path=1;
    assert(!at(1,363,27) && !at(1,318,27) && ix.stage==IX_WALK && !said && !ix.person_plans);   /* within the walk's stop */
    assert(at(46,44,27) && ix.stage==IX_KEYS && said==1 && ix.person_plans==1);        /* on along his deck */
    assert(!ix.lr_goal_set && !ix.lr_leg_tried && !ix.lr_undo_legs && !ix.lr_searching);   /* nothing of the old way */
    assert(at(1,363,-25) && ix.person_plans==2);                                      /* a deck lower, the same place */
    /* a thing or a point, no path run, another map, a window's end; gone or dead */
    ix.being=0;assert(!at(46,44,27));ix.being=1;ix.path=0;assert(!at(46,44,27));ix.path=1;
    ix.far=1;assert(!at(46,44,27));ix.far=0;ix.window=1;assert(!at(46,44,27));ix.window=0;
    there=0;assert(!at(46,44,27));there=1;scene=0;assert(!at(46,44,27));scene=1;
    assert(ix.person_plans==2);
    assert(at(46,44,27) && !at(46,44,27) && ix.person_plans==3 && ix.stage==IX_WALK);   /* never without end */
    return 0;
}
"""


@unittest.skipIf(os.name == 'nt' or not shutil.which('cc'), 'a Linux C compiler')
class PersonWalksOn(unittest.TestCase):
    """SHIP-GUARD-FOLLOW-STOPS-BELOW-78: the grid route came up the ship's stairs to where the guard had stood; he had gone
    on, and the straight walk after him took the stairs down again and ended under him, every later plan still to the
    stairs' top."""

    def setUp(self):
        self.glue = code('aw_interact.c')

    def compiled(self, moved):
        with tempfile.TemporaryDirectory() as tmp:
            source, exe = Path(tmp) / 'moved.c', Path(tmp) / 'moved'
            source.write_text(PERSON_MOVED.replace('%s', moved), encoding='latin-1')
            built = subprocess.run(['cc', '-std=gnu89', '-O1', '-w', *UBSAN, '-I' + str(SRC), str(source), '-lm', '-o', str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            return subprocess.run([str(exe)], capture_output=True, text=True)

    def test_he_is_planned_to_where_he_stands_now(self):
        moved = function(self.glue, 'static int person_moved(edict_t *p){')
        done = self.compiled(moved)
        self.assertEqual(done.returncode, 0, done.stderr)
        # each broken copy fails there
        for old, new in (('at[2]+=e->v.mins[2];', ''), ('off<=IX_TALK_STOP', 'off<0'), ('off<=IX_TALK_STOP', 'off<=400'),
                         ('VectorSubtract(at,ix.lr_plan_goal,d);', 'VectorSubtract(at,ix.lr_plan_goal,d);d[2]=0;'),
                         (' || ix.person_plans>=IX_PERSON_PLANS', ''), ('!ix.being || ', ''), (' || !ix.path', ''),
                         (' || ix.far', ''), (' || ix.window', ''), ('ix.lr_leg_tried=0;', ''), ('stage(IX_KEYS);', '')):
            self.assertEqual(moved.count(old), 1, old)
            self.assertNotEqual(self.compiled(moved.replace(old, new)).returncode, 0, old)

    def test_the_walk_asks_it_before_every_way_to_where_he_stood(self):
        glue = uncommented(self.glue)
        last = function(glue, 'static void last_leg(edict_t *p){')
        self.assertLess(last.index('if(person_moved(p))return;'), last.index('lr_target(p,'))
        stall = function(glue, 'static int local_stall(edict_t *p,const float *to,const char *what,int being){')
        self.assertLess(stall.index('AW_PathfindFailAdd('), stall.index('if(person_moved(p))return 1;'))
        self.assertLess(stall.index('if(person_moved(p))return 1;'), stall.index('if(ix.stage==IX_LOCAL){'))
        no_way = function(glue, 'static void lr_no_way(edict_t *p){')
        self.assertLess(no_way.index('if(ix.lr_end!=LR_END_RV && person_moved(p))return;'),
                        no_way.index('if(ix.lr_end==LR_END_LEG){'))
        self.assertRegex(glue, r'if\(ix\.far \|\| ix\.window\)\{next_plan\(p\);return;\}\n\s*if\(person_moved\(p\)\)return;\s*\n'
                               r'\s*lr_walk_again\(\);stage\(IX_WALK\);')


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
        self.assertIn('"the view tilted at most %d down or %d up (%s)%s"', stand)
        # GOTO-NO-DROP-TO-LOWER-FLOOR-76: and why the drops did not take him down (their plan's words), when they did not
        self.assertIn('AW_IX_TILT_DOWN,AW_IX_TILT_UP,band,ix.lr_drop_said);', stand)

    def test_the_rows_and_the_page_say_it(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        aim = [l for l in rows.splitlines() if l.startswith('WORLD / TRAVEL|aim|aw_aim|')][0]
        self.assertIn('PITCH -89 (up)..89 (down), the player\'s whole range', aim)
        use = [l for l in rows.splitlines() if l.startswith('PLAYTESTING|interact|aw_goto_use|')][0]
        self.assertIn('; aimed as dbg aim on a floor in reach;', use)
        for row in (aim, use):   # the game's catalogue line (tools/console_commands_doc.py LINE_MAX)
            self.assertLessEqual(len(row.encode('utf-8')), 382)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('PITCH -89 (up)..89 (down), the player\'s whole range', page)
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
        # PLAYER-LOOK-RANGE-ORIGINAL-76: the numbers from the look range's one place (aw_look.h)
        self.assertIn('pitch -%d up to %d down, the player\'s own view range)\\n",AW_LOOK_UP,AW_LOOK_DOWN);', aim)
        self.assertIn('"aw_aim: not turned: yaw 0..359 and pitch -%d (up) to %d (down), the player\'s own view range\\n",'
                      '\n                   AW_LOOK_UP,AW_LOOK_DOWN);', aim)
        self.assertIn('AW_LOOK_WITHIN(pitch)', aim)


class UseBoxBehindItsDoorway(unittest.TestCase):
    """INTERACT-WAISTWORKS-DOOR-NO-WAY-76: since 548ca76b9 (the local route in every path walk, first in the
    v0.0.75-dev12 line) the stretch from the grid route's last point to the target, and the walk toward a target nearer
    than the grid's points, are local routes, which ended within the walk's stop (32) of the target's goal on the level.
    The main quest's walk to the Lower Waistworks door of Vivec's Foreign Quarter (ex_velothi_loaddoor_01, reference
    186512) found no way on any lattice: its use box lies 34.8 behind where the canton's entrance piece (reference
    196228) stops the player's box, and the walk ended blocked at map vivec_city, Exterior, cell 3,-10, local -59 3004
    464, facing N 006, tilt 0 (v0.0.76-dev2 image; on v0.0.75-dev2 the straight walk stalled there and used it, 34 from
    the eye). A measured object's box: the route ends within the use reach less its margin at its height over the eye
    (natively: tests/aga_goto_test.c waistworks_door_checks; on the build's ground: tests/test_local_route_world.py
    WaistworksDoor)."""

    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))

    def test_the_route_to_a_measured_box_ends_within_its_use_reach(self):
        target = function(self.glue, 'static void lr_target(edict_t *p,const char *why){')
        self.assertIn('lr_start(p,goal,ix.spot && ix.lr_floor,lr_target_reach(p,goal),LR_END_TARGET,why);', target)
        reach = function(self.glue, 'static float lr_target_reach(edict_t *p,const float *goal){')
        self.assertIn('if(ix.spot)return plan_reach(p);', reach)
        # WALK-FALLS-OFF-RAMP-EDGE-78: a slow frame never widens a plan's goal (31 on the landing over the point, for 12)
        plan = function(self.glue, 'static float plan_reach(edict_t *p){')
        self.assertIn('AW_RoutePointReach(p->v.maxs[0],walk_speed(),dt<IX_PLAN_FRAME?dt:IX_PLAN_FRAME);', plan)
        self.assertIn('#define IX_PLAN_FRAME .02f', self.glue)
        self.assertEqual(len(re.findall(r'lr_start\([^;]*host_frametime', self.glue)), 0)
        self.assertIn('lr_start(p,goal,0,plan_reach(p),LR_END_LEG,why);', self.glue)
        self.assertIn('if(ix.far || ix.window)return AW_PF_REACH_MIN*2;', reach)
        # a person or creature and an unmeasured target keep the walk's stop; so does a walk within the reach already
        # (natively: aga_goto_test.c arkngthand_door_checks), never the WALK stage by itself
        kept = 'if(ix.being || !ix.measured)return stop_distance();'
        self.assertIn('return AW_InteractLocalEnd(ix.stage==IX_WALK,flat_to(p,goal),', reach)
        self.assertIn(kept, reach)
        rule = 'AW_InteractLocalReach(ix.aim[2]-eye[2],use_reach(),stop_distance()),stop_distance());'
        self.assertIn(rule, reach)
        self.assertLess(reach.index(kept), reach.index(rule))
        # measured in two places: the local route to the target, and the ground check of the way from a road to it
        # (aw_interact.c THE ROADS), which ends where that route would
        self.assertEqual(self.glue.count('lr_target_reach(p,goal)'), 2)
        self.assertIn('rd.reach=lr_target_reach(p,goal);', function(self.glue, 'static int rd_asks(edict_t *p,'))
        # the stall's way round is planned from the WALK stage (the local route's and the grid route's have their own)
        local = function(self.glue, 'static int local_stall(edict_t *p,const float *to,const char *what,int being){')
        self.assertLess(local.index('if(ix.stage==IX_ROUTE){lr_leg(p,'), local.index('lr_target(p,"a stalled walk");'))
        # the route's end walked on by the WALK stage, which ends stalled within the reach less its margin
        self.assertIn('lr_walk_again();stage(IX_WALK);', function(self.glue, 'static void lr_end_reached(edict_t *p){'))
        walk = function(self.glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('if(verdict==AW_IX_STALLED && !blocker && distance<=use_reach()-AW_IX_REACH_MARGIN)'
                      'verdict=AW_IX_ARRIVED;', walk)
        rules = uncommented(code('aw_interact_rules.c'))
        local_reach = function(rules, 'float AW_InteractLocalReach(float dz,float reach,float stop){')
        self.assertIn('float room=reach-AW_IX_REACH_MARGIN,height=(float)fabs(dz),level;', local_reach)
        self.assertIn('if(!(room>height))return stop;', local_reach)
        self.assertIn('return level>stop?level:stop;', local_reach)
        self.assertIn('float AW_InteractLocalReach(float dz,float reach,float stop);', code('aw_interact.h'))

    def test_the_page_says_it(self):
        doc = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        self.assertIn('within the use reach less its margin of a measured object\'s box (since v0.0.76', doc)
        self.assertIn('the Lower Waistworks door of Vivec\'s Foreign Quarter', doc)


class Drops(unittest.TestCase):
    """GOTO-NO-DROP-TO-LOWER-FLOOR-76: on v0.0.76-dev2 the main quest's walk from Divayth Fyr's floor to the Onyx Hall's
    door (map ri7f818982ea, "Tower of Tel Fyr, Hall of Fyr", Interior, base game; door reference 370712, its use box
    3582.5 to 3613.5 high) ended out of reach on the floor above it, at local 972 1005 3729, facing S 201, the aim point
    144 below the eye: every plan of the local route kept to the player's floor, the floor under the overhang reached
    only by a drop, and the upper floor's low beams (7 to 18 over the box) closed its steps as solid. A target that no
    place on his floor can use, on a floor below, now takes drops: the walk goes to an edge, steps off it by the forward
    key, lands, and plans on from where he landed; a fall he would not survive (the game's fall rule) is refused by
    name. Natively: tests/aga_localroute_test.c (cases 21 and 22), tests/aga_goto_test.c drop_checks; on the room's own
    collision: tests/test_local_route_world.py HallOfFyrDrop. Here: the engine's half."""

    def setUp(self):
        self.core = uncommented(code('aw_localroute.c'))
        self.glue = uncommented(code('aw_interact.c'))
        self.pf = uncommented(code('aw_pathfind.c'))

    def test_the_search_probes_a_drop_and_a_low_ceiling(self):
        # in a plan with drops the first drop looks no deeper than RISE (LOCALROUTE-SLOPE-THEN-LIP-76), so a drop is a drop
        judge = self.core[self.core.index('kind=floor_at(s->io,b[0],b[1],a,limit,s->drop_most>0?0.f:AW_LR_STEP_HEIGHT,'
                                          '&top,&z,&nz,&blocker,&s->traces);') - 400:]
        self.assertIn('if(kind==AW_LR_DROP && s->drop_most>0)return drop_step(s,n,d,m,a,b,top);', judge)
        floor = function(self.core, 'static int floor_at(')
        self.assertIn('const float over[3]={limit+AW_LR_RISE_MARGIN,limit*.5f,AW_LR_LIFT};', floor)
        self.assertIn('for(k=0;k<3 && kind==AW_LR_SOLID;k++){', floor)
        drop = function(self.core, 'static int drop_step(')
        # GOTO-WAYPOINT-BELOW-NO-DROP-77: the fall judged by slide_fall (from where a slide began, at the landing)
        self.assertIn('if(!slide_fall(s,n,d,m,z,steep))return 0;', drop)
        drop += function(self.core, 'static int slide_fall(')
        for words in ('s->fall_look', 'AW_LR_FALL', 's->fall_least', 'drop_steps++', 'AW_LR_LIFT'):
            self.assertIn(words, drop, words)
        cost = function(self.core, 'static unsigned long step_cost(')
        self.assertIn('return (unsigned long)((c+dz*AW_LR_CLIMB+AW_LR_DROP_COST)*COST_UNIT+0.5f);', cost)
        self.assertIn('if(z>s->land_hi)left+=(z-s->land_hi)*AW_LR_CLIMB;', function(self.core, 'static unsigned long '
                                                                                         'estimate('))
        self.assertIn('void AW_LocalSearchDrops(aw_lr_search_t *s,float most,float look,float land_lo,float land_hi){',
                      self.core)
        native = (ROOT / 'tests' / 'aga_localroute_test.c').read_text(encoding='latin-1')
        for case in ('    low_beams();\n', '    floor_below();\n'):
            self.assertIn(case, native)

    def test_the_plans_to_a_target_below_take_drops(self):
        target = function(self.glue, 'static void lr_target(edict_t *p,const char *why){')
        self.assertLess(target.index('drop_setup(p,goal);'), target.index('lr_start(p,goal,'))
        start = function(self.glue, 'static void lr_start(edict_t *p,const float *goal,int level,float reach,int end,'
                                    'const char *why){')
        self.assertIn('if(end!=LR_END_TARGET)ix.lr_drop=0;', start)
        self.assertLess(start.index('AW_PathfindLocalDrops('), start.index('lr_plan(p);'))
        wanted = function(self.glue, 'static int drop_wanted(edict_t *p,const float *goal,float *lo,float *hi){')
        self.assertIn('if(!ix.path || ix.far || ix.window || ix.lr_drops>=AW_IX_DROPS_MAX)return 0;', wanted)
        self.assertIn('if(!AW_InteractDropWanted(ix.half,ix.aim[2]-eye[2],use_reach(),stop_distance()))return 0;', wanted)
        setup = function(self.glue, 'static void drop_setup(edict_t *p,const float *goal){')
        self.assertIn('ix.lr_drop_most=AW_InteractDropMost(god?NULL:drop_loss,&in,AW_ActorHealth(p),', setup)
        self.assertIn('AW_MovePlayerInputs(&in);', setup)
        self.assertIn('the local route takes drops, stepping off a ledge as the player does', setup)
        # the fall's cost is the game's own rule (aw_move.c player_fall), none in god mode
        self.assertIn('return AW_MoveFallLoss(height,in->acrobatics,in->jump,in->fatigue,in->fatigue_max,NULL);',
                      function(self.glue, 'static float drop_loss(void *ctx,float height){'))
        self.assertIn('static int no_fall_damage(edict_t *p){return ((int)p->v.flags&FL_GODMODE)!=0;}', self.glue)
        planned = function(self.glue, 'static void lr_planned(edict_t *p,int st){')
        self.assertIn('ix.lr_drop_route=AW_PathfindLocalDrop(ix.lr_drop_from,ix.lr_drop_to);', planned)
        self.assertIn('"%s: path: the drop: from local', planned)
        self.assertIn('drop_refused(', planned)
        self.assertIn('int AW_PathfindLocalDrop(float from[3],float to[3]){', self.pf)
        self.assertIn('AW_LocalSearchDrops(&lr->s,lr_drop_most,lr_drop_look,lr_land_lo,lr_land_hi);', self.pf)

    def test_the_drop_is_walked_by_the_keys_only(self):
        frame = function(self.glue, 'static int drop_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('face_way(p,ix.lr_drop_to);cmd->forwardmove=walk_speed();', frame)
        self.assertIn('face_way(p,to);cmd->forwardmove=walk_speed();', frame)
        self.assertIn('lr_target(p,"from where he landed");', frame)
        self.assertIn('"%s: path: stepped off the ledge', frame)
        self.assertIn('"%s: path: landed %ld below where he stepped off', frame)
        # nothing but the keys and the view: no teleport, no levitation, no velocity or place written
        for words in ('v.velocity', 'v.origin[0]=', 'v.origin[1]=', 'v.origin[2]=', 'VectorCopy(ix.lr_drop_to,p->v.origin',
                      'to_teleport', 'SV_LinkEdict', 'levitat', 'Levitat', 'AW_OwnMagic', 'FL_GODMODE'):
            self.assertNotIn(words, frame, words)
        local = function(self.glue, 'static void local_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('if(drop_frame(p,cmd))return;', local)
        self.assertIn('if(ix.lr_drop_route>=0){drop_begin(p);return;}', local)
        self.assertIn('if(ix.lr_drop_route>=0 && ix.lr_drop_route<n)n=ix.lr_drop_route+1;', local)

    def test_the_help_rows_and_page_say_it(self):
        usage = function(self.glue, 'static void usage(int use){')
        self.assertIn('drops: with path, a target below that no place on his floor', usage)
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        # the goto row says it (dbg interact's row holds its own words up to the line's limit; its help line and the
        # developer page say it for both)
        row = [l for l in rows.splitlines() if l.startswith('PLAYTESTING|goto|aw_goto|')][0]
        self.assertIn('and path+drops [noorbit]', row)
        self.assertLessEqual(len(row.encode('utf-8')), 382)   # tools/console_commands_doc.py LINE_MAX
        self.assertIn('and path+drops [noorbit]', page)
        doc = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        self.assertIn('Drops to a floor below (since v0.0.76)', doc)
        rung = (ROOT / 'tests' / 'macros' / 'quests' / 'main' / 'from_corprus_cured_to_caius_recalled.awdbg').read_text(
            encoding='utf-8')
        self.assertIn('steps off the ledge', rung)


class WaypointBelow(unittest.TestCase):
    """GOTO-WAYPOINT-BELOW-NO-DROP-77: on v0.0.77-dev2 q017's walk to its point 2 (map balmora, Exterior, cell -2,-2,
    West Gash Region; the point at local 1298 -138 105, global -15285 -12842 422) ended on a raised floor beside it, at
    local 1322 -185 212 (global -15189 -13029 848, facing W 271), 53 from it on the level and about 90 over the floor
    under it (the box there at 117): its 27 plans took no drops, as a waypoint walk's point (its points on the ground)
    never reached the other floor's check that asks for them. Now drop_wanted probes the floor under such a point from
    the first plan to it. Compiled here as it is, the engine round it stubbed: q017's point takes drops to its floor's
    band; a point a walk down a walkable slope reaches (a hillside), r010's point 38 at Molag Amur (map vf0944: 37 below
    him on a slope too steep, 58 away: a walkable slope reaches lower) and a point with no floor under it in range do
    not; a typed point keeps its rule. Natively: tests/aga_localroute_test.c waypoint_cliff and slide_down (35, 36)."""

    def setUp(self):
        self.raw = code('aw_interact.c')
        self.glue = uncommented(self.raw)

    def test_a_waypoint_below_takes_drops_from_the_first_plan(self):
        wanted = function(self.glue, 'static int drop_wanted(edict_t *p,const float *goal,float *lo,float *hi){')
        source = r"""
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "aw_localroute.h"
#define AW_IX_DROPS_MAX 4
typedef struct {struct {float origin[3];} v;} edict_t;
static struct {
    int path,far,window,lr_drops,spot,ground,lr_floor,being,measured;
    float half,aim[3],lo[3],hi[3];
} ix;
static float floor_z,floor_nz,probe_top,probe_bottom;static int floor_kind;
static int AW_PathfindFloorUnder(edict_t *p,float x,float y,float top,float bottom,float *z,float *nz){
    (void)p;(void)x;(void)y;probe_top=top;probe_bottom=bottom;*z=floor_z;*nz=floor_nz;return floor_kind;
}
static float flat_to(edict_t *p,const float *to){
    return (float)sqrt((to[0]-p->v.origin[0])*(to[0]-p->v.origin[0])+(to[1]-p->v.origin[1])*(to[1]-p->v.origin[1]));
}
static void eye_of(edict_t *p,float *eye){memcpy(eye,p->v.origin,3*sizeof(float));eye[2]+=20;}
static float use_reach(void){return 72;}
static float stop_distance(void){return 32;}
static int AW_InteractDropWanted(float half,float dz,float reach,float stop){(void)half;(void)dz;(void)reach;(void)stop;
                                                                         return 0;}
static int AW_InteractDropWindow(int half,float lo,float hi,float reach,float stop,float *a,float *b){
    (void)half;(void)lo;(void)hi;(void)reach;(void)stop;*a=*b=0;return 0;
}
""" + wanted + r"""
static int ask(const char *name,float x,float y,float z,const float *goal,int kind,float fz,float fnz){
    edict_t p;float lo=0,hi=0;int r;
    p.v.origin[0]=x;p.v.origin[1]=y;p.v.origin[2]=z;floor_kind=kind;floor_z=fz;floor_nz=fnz;probe_top=probe_bottom=0;
    r=drop_wanted(&p,goal,&lo,&hi);
    printf("%s: %d band %.1f %.1f probed %.1f to %.1f\n",name,r,lo,hi,probe_top,probe_bottom);
    return r;
}
int main(void){
    float q017[3]={1298,-138.25f,105.5f},hill[3]={1150,0,70},r010[3]={1432,-139,595},typed[3]={1298,-138.25f,105.5f};
    ix.path=1;ix.spot=1;ix.ground=1;
    ask("q017",1322,-185,207.26f,q017,AW_LR_OPEN,116.625f,1);
    ask("hill",1000,0,100,hill,AW_LR_OPEN,70,0.9f);
    ask("r010",1419,-196,658.8f,r010,AW_LR_OPEN,622,0.66f);
    ask("no floor",1322,-185,207.26f,q017,AW_LR_DROP,0,0);
    ix.lr_drops=AW_IX_DROPS_MAX;
    ask("spent",1322,-185,207.26f,q017,AW_LR_OPEN,116.625f,1);
    ix.lr_drops=0;ix.ground=0;
    ask("typed",1322,-185,207.26f,typed,AW_LR_OPEN,116.625f,1);
    ix.lr_floor=1;
    ask("typed, its floor seen",1322,-185,207.26f,typed,AW_LR_OPEN,116.625f,1);
    return 0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'wanted'
            built = subprocess.run(['cc', '-std=gnu89', '-I' + str(SRC), '-x', 'c', '-', '-lm', '-o', str(exe)],
                                   input=source, capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        out = ran.stdout
        # q017: its floor's band (the box there +- a step), the probe from a step over him down AW_LR_FALL_LOOK
        self.assertIn('q017: 1 band 108.1 125.1 probed 215.8 to -304.7\n', out)
        for row in ('hill: 0 ', 'r010: 0 ', 'no floor: 0 ', 'spent: 0 ', 'typed: 0 '):
            self.assertIn(row, out, row)
        self.assertIn('typed, its floor seen: 1 band 97.0 114.0 probed 0.0 to 0.0\n', out)   # the typed point's rule
        setup = function(self.glue, 'static void drop_setup(edict_t *p,const float *goal){')
        self.assertIn('"the point%s is %ld below him on another floor",ix.ground?"\'s floor":""', setup)
        pf = uncommented(code('aw_pathfind.c'))
        under = function(pf, 'int AW_PathfindFloorUnder(edict_t *p,float x,float y,float top,float bottom,float *z,')
        self.assertIn('who.p=p;who.type=MOVE_NOMONSTERS;', under)
        self.assertIn('return lr_floor(&who,x,y,top,bottom,z,nz,&blocker);', under)
        self.assertIn('int AW_PathfindFloorUnder(struct edict_s *p,float x,float y,float top,float bottom,float *z,'
                      'float *nz);', code('aw_pathfind.h'))
        words = function(self.glue, 'static void lr_words(const aw_lr_search_t *s,int st,char *out,int size){')
        self.assertIn('", slides %ld open"', words)
        doc = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        self.assertIn('A waypoint walk (its points on the ground) takes drops from its first plan', doc)
        self.assertIn('a floor too steep to stand on (steeper than about 46 degrees) is slid down', doc)


class BackOut(unittest.TestCase):
    """WALK-WEDGED-BALMORA-CAIUS-77: the main quest's first rung ended in v0.0.76 at its last leg in Balmora (map
    balmora, Exterior, cell -2,-2, local 1071 -989 139, global -16193 -16244 558, facing E 105, tilt 0), held between a
    house wall and the hillside: three plans, 1 point expanded, 0 stood on, and the run ended blocked where it stood.
    The walker never backed out the way it came. Now a plan with no way on the widest lattice backs him out along his
    own trail first (aw_localroute.h THE BACK-OUT; natively the pocket case of tests/aga_localroute_test.c): by his own
    keys, bounded at three a run, each said with the place."""

    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))
        self.pf = uncommented(code('aw_pathfind.c'))
        self.core = uncommented(code('aw_localroute.c'))

    def test_the_trail_is_kept_while_the_run_walks(self):
        frame = function(self.glue, 'static void ix_frame(usercmd_t *cmd){')
        self.assertLess(frame.index('if(box_hold(cmd))return;'),
                        frame.index('if(!(ix.bo && ix.stage==IX_LOCAL))AW_PathfindTrailAdd(p);'))
        self.assertLess(frame.index('AW_PathfindTrailAdd(p);'), frame.index('switch(ix.stage){'))
        add = function(self.pf, 'int AW_PathfindTrailAdd(edict_t *p){')
        self.assertIn('if(!((int)p->v.flags&FL_ONGROUND) || p->v.waterlevel>=2)return 0;', add)
        self.assertIn('lr_scene_now();', add)
        scene = function(self.pf, 'static void lr_scene_now(void){')
        self.assertIn('AW_LocalTrailClear(&lr_trail);', scene)
        self.assertIn('AW_PathfindTrailClear();', function(self.glue, 'static void interact_reset(int new_game){'))
        header = code('aw_localroute.h')
        for define in (r'#define AW_LR_TRAIL 32\b', r'#define AW_LR_TRAIL_STEP 16\.0f\b', r'#define AW_LR_TRAIL_JUMP 128\.0f\b',
                       r'#define AW_LR_BACK_CLEAR 24\.0f\b', r'#define AW_LR_BACK_LOOK 32\.0f\b',
                       r'#define AW_LR_BACK_TRACES 1500\b', r'#define AW_LR_BACK_FAILS 3\b'):
            self.assertRegex(header, define)

    def test_the_way_back_is_judged_by_the_step_rule(self):
        back = function(self.core, 'static void back_step(aw_lr_back_t *b){')
        self.assertIn('kind=AW_LocalStep(b->io,b->at,', back)
        self.assertIn('b->why=AW_LR_BACK_CLOSED;b->kind=kind;', back)
        look = function(self.core, 'static void look_step(aw_lr_back_t *b){')
        self.assertIn('if(along_trail(b,h)){b->dir++;return;}', look)
        self.assertIn('kind=AW_LocalStep(b->io,b->look,', look)
        run = function(self.core, 'int AW_LocalBackRun(aw_lr_back_t *b,int budget){')
        self.assertIn('if(b->traces>=stop)return AW_LR_RUNNING;', run)
        # WALK-WEDGED-BALMORA-CAIUS-77 (reopened): the way back starts where the walk's own unstick puts him, one probe
        # a call within the budget, before any step of it
        self.assertLess(run.index('if(b->unstick>=0)unstick_step(b);'), run.index('else if(b->dir<BACK_DIRS)look_step(b);'))
        unstick = function(self.core, 'static void unstick_step(aw_lr_back_t *b){')
        self.assertIn('p[0]+=(float)(k/3%3-1);p[1]+=(float)(k%3-1);p[2]+=(float)(k/9);', unstick)   # SV_CheckStuck's order
        self.assertIn('if(b->io->sweep(b->io->context,p,p,&blocker)){', unstick)
        self.assertIn('#define BACK_UNSTICK (18*9)', self.core)
        self.assertIn('b->unstick=0;', function(self.core, 'void AW_LocalBackBegin('))
        self.assertIn('if(b->traces>=AW_LR_BACK_TRACES){b->state=AW_LR_NONE;b->why=AW_LR_BACK_SPENT;break;}', run)
        self.assertIn('return AW_LocalBackRun(&lr_back,AW_LR_FRAME_TRACES);',
                      function(self.pf, 'int AW_PathfindBackoutRun(edict_t *p){'))

    def test_the_back_out_is_walked_by_the_keys_bounded_and_said(self):
        start = function(self.glue, 'static int backout_start(edict_t *p){')
        self.assertIn('if(ix.backouts>=IX_BACKOUTS){', start)
        self.assertIn('ix.backouts++;ix.bo=1;', start)
        self.assertRegex(self.glue, r'#define IX_BACKOUTS 3\b')
        frame = function(self.glue, 'static void backout_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('cmd->forwardmove=0;cmd->sidemove=0;cmd->upmove=0;', frame)   # its pick: the keys let go
        self.assertIn('AW_LocalFollow(b->route,b->points,p->v.origin,&ix.bo_seg,AW_LR_LOOK,AW_LR_END_NEAR,to,&along,&off)',
                      frame)
        self.assertIn('if(realtime-ix.lr_best_at>AW_IX_STALL_SECONDS || off>AW_LR_OFF_TRACK){', frame)
        self.assertIn('cmd->forwardmove=walk_speed();', frame)
        for body in (frame, function(self.glue, 'static void backout_done(edict_t *p,const aw_lr_back_t *b){'),
                     function(self.glue, 'static void backout_picked(edict_t *p,const aw_lr_back_t *b,int st){')):
            self.assertNotRegex(body, r'v\.(origin|velocity)\[\d\]\s*=')
            self.assertNotIn('to_teleport(', body)
        local = function(self.glue, 'static void local_frame(edict_t *p,usercmd_t *cmd){')
        self.assertLess(local.index('if(ix.bo){backout_frame(p,cmd);return;}'), local.index('if(ix.lr_searching){'))
        done = function(self.glue, 'static void backout_done(edict_t *p,const aw_lr_back_t *b){')
        self.assertIn('fails=AW_PathfindBackoutTaken();ix.lr_fails+=fails;', done)
        self.assertIn('lr_plan(p);', done)
        self.assertIn('backed out of a pocket: from local %ld %ld %ld', done)
        picked = function(self.glue, 'static void backout_picked(edict_t *p,const aw_lr_back_t *b,int st){')
        self.assertIn('backing out of a pocket along his own trail', picked)
        self.assertIn('place_words(p,place,sizeof(place));', picked)
        failed = function(self.glue, 'static void backout_failed(edict_t *p,const aw_lr_back_t *b,const char *why){')
        self.assertIn('lr_no_way(p);', failed)
        self.assertIn('place_words(p,place,sizeof(place));', failed)
        no_way = function(self.glue, 'static void lr_no_way(edict_t *p){')
        self.assertIn('drop_refused(p,s),ix.bo_said);', no_way)
        self.assertIn('ix.bo=0;', function(self.glue, 'static void lr_plan(edict_t *p){'))
        taken = function(self.pf, 'int AW_PathfindBackoutTaken(void){')
        self.assertIn('n=AW_LocalBackFails(&lr_back,&lr_fails,AW_LR_BACK_FAILS,realtime);', taken)
        self.assertIn('AW_LocalTrailCut(&lr_trail,lr_back.pick);', taken)
        words = function(self.glue, 'static void route_words(char *out,int size){')
        self.assertIn('back-out%s of a pocket along his trail', words)

    def test_the_page_says_it(self):
        doc = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        for words in ('Backing out of a pocket (since v0.0.77).', 'first backs the player out of the pocket he is in',
                      'Three back-outs a run at most.', 'goto: path: backed out of a pocket: from local X Y Z'):
            self.assertIn(words, doc, words)


class WalkedEnd(unittest.TestCase):
    """GOTO-BACKOUT-ZERO-REPORTS-WALKED-77: the route walks of v0.0.77-dev2 credited nine back-outs of 26 to 46 units
    after the player moved 0 to 6 (r005 29 28 46, r014 31 27 27, r017 26 39 35), and r006's plan 10 for waypoint 136
    (map vf0930, Exterior, cell -1,-3, West Gash Region / Moonmoth Legion Fort), a route of 85 units planned from local
    -992 8528 184, was "walked" at local -988 8530 183 (global -8050 -19126 735, facing S 199), about 4 units on:
    the follower ended a route anywhere on it within a route point's window of its last point, about 51 at a run's
    frame, wider than the whole back-out. Now a walked route ends on its last stretch near its last point (natively
    checked_end in tests/aga_localroute_test.c); a drop's top keeps its rule; a lost route is none walked."""

    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))
        self.core = uncommented(code('aw_localroute.c'))

    def test_the_end_is_judged_on_the_last_stretch_near_its_point(self):
        follow = function(self.core, 'static int follow_line(')
        self.assertIn('if(reach>AW_LR_END_NEAR)reach=AW_LR_END_NEAR;', follow)
        self.assertIn('end=*seg==points-2 && (flat2(at,b)<=reach*reach || (t>=1 && *off<=AW_LR_END_PAST));', follow)
        # the drop's top: the rule it had
        self.assertIn('else end=flat2(at,route[points-1])<=reach*reach || (*seg==points-2 && t>=1 && '
                      '*off<=AW_LR_OFF_TRACK);', follow)
        self.assertIn('return follow_line(route,points,at,seg,look,reach,to,along,off,1);',
                      function(self.core, 'int AW_LocalFollow('))
        self.assertIn('return follow_line(route,points,at,seg,look,reach,to,along,off,0);',
                      function(self.core, 'int AW_LocalFollowDrop('))
        header = code('aw_localroute.h')
        self.assertRegex(header, r'#define AW_LR_END_NEAR \(AW_LR_STEP\*0\.5f\)')
        self.assertRegex(header, r'#define AW_LR_END_PAST AW_LR_STEP\b')
        native = (ROOT / 'tests' / 'aga_localroute_test.c').read_text(encoding='utf-8')
        for words in ('    checked_end();\n', 'static const float lengths[]={26,27,28,29,31,35,39,46};',
                      'assert(AW_LocalFollow(line,2,at,&seg,AW_LR_LOOK,51,to,&along,&off)==AW_LR_FOLLOW_GOING && to[1]>0 '
                      '&& along==0);'):
            self.assertIn(words, native, words)

    def test_the_frames_follow_it_so(self):
        back = function(self.glue, 'static void backout_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('AW_LR_FOLLOW_END || lr_passed(p,b->route[b->points-1],ix.bo_seg==b->points-2)){', back)
        self.assertNotIn('AW_RoutePointReach(', back)
        local = function(self.glue, 'static void local_frame(edict_t *p,usercmd_t *cmd){')
        self.assertNotIn('AW_RoutePointReach(', local)
        self.assertIn('if(!r || n<1){lr_blocked(p,"the local route\'s checked way was lost before its end");return;}',
                      local)
        self.assertIn('st=AW_LocalFollowDrop(r,n,p->v.origin,&ix.lr_seg,AW_LR_LOOK,IX_DROP_OVER,to,&along,&off);', local)
        self.assertIn('st=AW_LocalFollow(r,n,p->v.origin,&ix.lr_seg,AW_LR_LOOK,AW_LR_END_NEAR,to,&along,&off);', local)
        self.assertIn('if(st!=AW_LR_FOLLOW_END && lr_passed(p,r[n-1],ix.lr_seg==n-2))st=AW_LR_FOLLOW_END;', local)
        passed = function(self.glue, 'static int lr_passed(edict_t *p,const float *end,int last){')
        self.assertIn('float d=last?move_near(p,end):-1;', passed)
        self.assertIn('move_seen(p);', passed)
        self.assertIn('return d>=0 && d<=AW_LR_END_NEAR && flat_to(p,end)<=AW_LR_OFF_TRACK;', passed)
        # its move segments are the route's own frames: cleared when a route is taken, a back-out picked, an end reached
        planned = function(self.glue, 'static void lr_planned(edict_t *p,int st){')
        self.assertLess(planned.index('ix.prev_ok=0;'), planned.index('AW_PathfindLocalTake();'))
        self.assertIn('ix.prev_ok=0;ix.bo=2;', function(self.glue, 'static void backout_picked(edict_t *p,'
                                                                   'const aw_lr_back_t *b,int st){'))
        reached = function(self.glue, 'static void lr_end_reached(edict_t *p){')
        self.assertLess(reached.index('ix.prev_ok=0;'), reached.index('if(ix.lr_partial){'))
        # the plan searched ahead from the end's point: dropped when he stands off it
        self.assertIn('if(dx*dx+dy*dy>AW_LR_END_NEAR*AW_LR_END_NEAR || fabs(p->v.origin[2]-s->z0)>AW_LR_STEP_HEIGHT){',
                      reached)
        self.assertLess(reached.index('ix.lr_traces+=s->traces;ix.lr_ahead=0;'),
                        reached.index('if(ix.lr_ahead==2 && s){'))
        # a waypoint's credit keeps its own move segment: one stage's frames (stage() clears it)
        self.assertIn('ix.prev_ok=0;', function(self.glue, 'static void stage(int s){'))

    def test_a_trail_where_he_stands_is_none_backed_out_along(self):
        # r010's walk (map balmora, Exterior, cell -3,-3, local -257 -1467 120): "walked back over all 1 points of it
        # (0 units)" for a back-out that never moved
        picked = function(self.glue, 'static void backout_picked(edict_t *p,const aw_lr_back_t *b,int st){')
        self.assertLess(picked.index('else if(b->why==AW_LR_BACK_ENDED && b->length<AW_LR_STEP)'),
                        picked.index('"walked back over all %d points of it'))
        self.assertIn('"no trail of his to back out along: its %d point%s within %ld of where he is "', picked)

    def test_the_page_says_it(self):
        doc = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        for words in ('is walked to its end: on its last stretch, within 4 units of its last point on the level or past it '
                      'by at most 8', 'The way to a drop\'s top keeps its own end.',
                      'After a map border\'s handoff nothing of the old map\'s local route is carried over',
                      'is said as no trail to back out along', 'stopped at the probe limit, nearest 24, edge no',
                      '`+` open, `?` not tried, `-` closed from the other side', 'These two are words only'):
            self.assertIn(words, doc, words)


class MapFrame(unittest.TestCase):
    """GOTO-TARGET-OLD-MAP-FRAME-77: r005's walk on v0.0.77-dev2 crossed from seyda to vf0930 by the engine's handoff
    (map vf0930, Exterior, cell -1,-7, Ascadian Isles Region, local 449 -979 257, global -2297 -57164 1029, facing N
    000, tilt 0); the next plan brought the target no nearer and went straight toward it, and its stall planned a local
    route to the last plan's goal, seyda's local 2247 3819 212, 5070 away, for waypoint 64 (global -2275 -56401 850)
    about 134 away. The early straight return now keeps this scene's goal, and the handoff carries no local route state
    of the old map over."""

    def setUp(self):
        self.raw = code('aw_interact.c')
        self.glue = uncommented(self.raw)

    def test_a_stall_after_the_handoff_plans_to_this_maps_goal(self):
        # the early return of plan_route and lr_target, compiled as they are, with the engine round them stubbed
        guard = self.glue[self.glue.index('    if(ix.plans && !ix.detour'):self.glue.index('    ix.plan_left=left;ix.plans++')]
        # the early return's own return carries no value: here it says it was taken
        self.assertEqual(guard.count('return;'), 1, guard)
        guard = guard.replace('return;', 'return 1;')
        target = function(self.glue, 'static void lr_target(edict_t *p,const char *why){')
        defines = '\n'.join(re.findall(r'^#define IX_PLAN(?:S_MAX|_GAIN)\s+\S+', self.raw, re.M))
        source = r"""
#include <math.h>
#include <stdio.h>
#include <string.h>
#define VectorCopy(a,b) memcpy((b),(a),3*sizeof(float))
#define IX_FAR 1
#define LR_END_TARGET 0
typedef struct {struct {float mins[3];} v;} edict_t;
static struct {
    int spot,plans,detour,far,window,crossings,lr_goal_set,lr_floor,lr_undo_legs;
    float lr_plan_goal[3],aim[3],plan_left,lr_grid_estimate;
} ix;
static void say(const char *fmt,...){(void)fmt;}
static const char *verb(void){return "goto";}
static void stage(int n){(void)n;}
static float lr_target_reach(edict_t *p,const float *goal){(void)p;(void)goal;return 51;}
static void drop_setup(edict_t *p,float *goal){(void)p;(void)goal;}
static float planned[3];
static void lr_start(edict_t *p,float *g,int level,float reach,int end,const char *why){
    (void)p;(void)level;(void)reach;(void)end;(void)why;VectorCopy(g,planned);
}
""" + defines + '\n' + target + r"""
static int replay(float left,float *goal){
""" + guard + r"""
    return 0;
}
int main(void){
    edict_t p;
    float old[3]={2247,3819,212},goal[3]={455.25f,-788.25f,212.5f};
    memset(&p,0,sizeof(p));
    ix.spot=ix.crossings=ix.plans=ix.lr_goal_set=1;ix.plan_left=233;ix.lr_grid_estimate=123;ix.lr_undo_legs=3;
    VectorCopy(old,ix.lr_plan_goal);VectorCopy(goal,ix.aim);
    if(!replay(190,goal)){puts("no early return");return 2;}
    lr_target(&p,"a stalled walk");
    printf("planned to local %.2f %.2f %.2f, %.1f from him; grid legs %d, grid estimate %.0f\n",planned[0],planned[1],
           planned[2],hypot(planned[0]-452.5,planned[1]+922.25),ix.lr_undo_legs,ix.lr_grid_estimate);
    return memcmp(planned,goal,sizeof(planned)) || ix.lr_undo_legs || ix.lr_grid_estimate;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'frame'
            built = subprocess.run(['cc', '-std=gnu89', '-x', 'c', '-', '-lm', '-o', str(exe)], input=source,
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertIn('planned to local 455.25 -788.25 212.50, 134.0 from him; grid legs 0, grid estimate 0', ran.stdout)

    def test_the_handoff_carries_no_local_route_state_over(self):
        cross = function(self.glue, 'static void cross_frame(edict_t *p,usercmd_t *cmd){')
        reset = 'ix.lr_goal_set=0;ix.lr_undo_legs=0;ix.lr_leg_tried=0;ix.lr_ahead=0;ix.lr_searching=0;ix.bo=0;'
        self.assertLess(cross.index('if(verdict==AW_IX_CROSS_AWAY){'), cross.index(reset))
        self.assertLess(cross.index(reset), cross.index('ix.crossings++;'))
        self.assertLess(cross.index('ix.lr_grid_estimate=0;'), cross.index('ix.crossings++;'))
        plan = function(self.glue, 'static void plan_route(edict_t *p){')
        early = plan[plan.index('if(ix.plans && !ix.detour'):plan.index('ix.plan_left=left;ix.plans++')]
        self.assertLess(early.index('VectorCopy(goal,ix.lr_plan_goal);ix.lr_goal_set=1;ix.lr_undo_legs=0;'
                                    'ix.lr_grid_estimate=0;'), early.index('return;'))


class Evidence(unittest.TestCase):
    """GOTO-LOCAL-SEARCH-PROBE-CAP-77 evidence: a plan that stopped with no way (or at its probe limit) says why (the
    probe limit or its queue empty), the popped point nearest the goal, whether a step was tried off the lattice's edge
    and that point's eight steps; the plan's middle is its true start point. Words only: nothing decides by them."""

    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))
        self.core = uncommented(code('aw_localroute.c'))

    def test_the_search_keeps_it_and_the_lines_say_it(self):
        run = function(self.core, 'int AW_LocalSearchRun(aw_lr_search_t *s,int budget){')
        # the frames it took (one a call that searched) and its own limit (b3d0fb50eb: the widest lattice's is 8 probes
        # a point, the others the quick plan's AW_LR_PLAN_TRACES)
        self.assertIn('s->frames++;', run)
        self.assertIn('if(!s->replay && s->traces-s->ck_traces>=s->limit){s->spent=1;finish(s);'
                      'if(s->state!=AW_LR_RUNNING)return s->state;continue;}', run)
        self.assertLess(run.index('popped(s,s->current);'), run.index('if(in_region(s,s->current)){'))
        self.assertIn('if(m<0){s->edge=1;return 0;}', function(self.core, 'static int judge(aw_lr_search_t *s,int n,'
                                                                            'int d){'))
        self.assertIn('if(n==s->closest)s->why[d]=(unsigned char)kind;',
                      function(self.core, 'static void close_step(aw_lr_search_t *s,int n,int d,int m,int kind,'))
        words = function(self.glue, 'static void lr_words(const aw_lr_search_t *s,int st,char *out,int size){')
        self.assertIn('", stopped %s, nearest %ld, edge %s"', words)
        planned = function(self.glue, 'static void lr_planned(edict_t *p,int st){')
        self.assertIn('"nearest the goal at local %ld %ld %ld, %.1f from it (%.1f at the start, within %.1f ends it), '
                      'its steps E NE "', planned)
        for body in (planned, function(self.glue, 'static void lr_no_way(edict_t *p){')):
            self.assertIn('(long)(s->ox+(s->size/2)*s->step),(long)(s->oy+(s->size/2)*s->step)', body)
            self.assertNotIn('AW_LocalSearchSpan(s)*.5f', body)
        native = (ROOT / 'tests' / 'aga_localroute_test.c').read_text(encoding='utf-8')
        for words in ('    stop_evidence();\n', 'assert(st==AW_LR_NONE && s.frames==calls);',
                      'assert(i<2?s.spent && !s.edge && s.limit==AW_LR_PLAN_TRACES:!s.spent && s.edge && s.traces<s.limit);',
                      'assert(st==AW_LR_NONE && !s.spent && s.expanded==1 && fabs(s.closest_flat-32)<0.01f);'):
            self.assertIn(words, native, words)


class SwimChecks(unittest.TestCase):
    """ROUTE-WALK-SWIM-POINT-NO-WAY-77, the review of 30e2c3b714: the swim's step never takes an unset height (the
    engine's floor probe writes none when it finds no floor), a swimmer's step is held up by its middle only where he
    swims there, and a place is swum only with the point of his feet in the water as well as the box's middle (sv_phys.c
    SV_CheckWater, waterlevel 2). Natively: tests/aga_localroute_test.c dock_to_water, deep_crossing, water_layer and
    wet_midpoint (37, 41 to 43), each of the last two failing on 30e2c3b714."""

    def setUp(self):
        self.core = uncommented(code('aw_localroute.c'))
        self.native = (ROOT / 'tests' / 'aga_localroute_test.c').read_text(encoding='utf-8')

    def test_the_swim_step_never_takes_an_unset_height(self):
        judge = function(self.core, 'static int judge(aw_lr_search_t *s,int n,int d){')
        self.assertIn('int swum=swim_step(s,n,d,m,a,b,top,limit,kind,kind==AW_LR_WATER?z:s->swim_z);', judge)
        self.assertNotIn('swim_step(s,n,d,m,a,b,top,limit,kind,z);', judge)
        # why: the engine's floor probe returns on no floor before it writes the height or the normal
        floor = function(uncommented(code('aw_pathfind.c')), 'static int lr_floor(void *context,')
        self.assertLess(floor.index('if(tr.fraction>=1)return AW_LR_DROP;'), floor.index('*z=tr.endpos[2];'))
        for words in ('    deep_crossing();\n', 'if(rest<bottom){w.drops++;return AW_LR_DROP;}',
                      'assert(floor_probe(NULL,8,0,a[2]+9,a[2]-17.5f,&z,&nz,&bl)==AW_LR_DROP && z==-12345 && '
                      'nz==-6789);', 'assert(w.drops>0);   /* the steps off the pier'):
            self.assertIn(words, self.native, words)

    def test_a_swimmers_middle_and_point_swim_only_where_he_swims(self):
        swims = function(self.core, 'static int swims_at(const aw_lr_io_t *io,float x,float y,float h){')
        self.assertIn('return io->water && io->water(io->context,x,y,h-AW_LR_SWIM_FEET) && '
                      'io->water(io->context,x,y,h);', swims)
        self.assertEqual(self.core.count('->water('), 2)    # asked nowhere else
        lip = function(self.core, 'static int lip_free(const aw_lr_io_t *io,')
        self.assertIn('if(wet && (kind==AW_LR_WATER || kind==AW_LR_DROP)){', lip)
        self.assertIn('if(kind==AW_LR_WATER && m[2]>h)h=m[2];', lip)
        self.assertIn('if(swims_at(io,m[0],m[1],h)){kind=AW_LR_OPEN;m[2]=h;nz=1;}', lip)
        self.assertNotIn('if(kind==AW_LR_WATER){kind=AW_LR_OPEN;', lip)
        self.assertIn('if(!swims_at(s->io,b[0],b[1],h))return -1;', function(self.core, 'static int swim_step('))
        self.assertIn('if(swims_at(s->io,s->ox+(float)c*s->step,s->oy+(float)c*s->step,s->z0)){',
                      function(self.core, 'int AW_LocalSearchSwim(aw_lr_search_t *s,float surface){'))
        # the feet's point: the box's bottom (16.625 under its middle, the same over it) plus one
        self.assertRegex(code('aw_localroute.h'), r'#define AW_LR_SWIM_FEET 15\.625f ')
        for words in ('    water_layer();\n', '    wet_midpoint();\n',
                      'assert(st==AW_LR_NONE && s.swim_steps==0 && !(s.flags[(AW_LR_SIZE0/2)*AW_LR_SIZE0+'
                      'AW_LR_SIZE0/2]&64));',
                      'else assert(st==AW_LR_NONE && s.closed[AW_LR_WATER]==1 && s.swim_steps==0);',
                      '{"a swimmer\'s middle: a bed dry raised",6,-100,3,0},',
                      '{"a swimmer\'s middle: feet dry",4.25f,0,5,0}};'):
            self.assertIn(words, self.native, words)


WALL_HARNESS = r'''#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include "aw_localroute.h"
typedef float vec3_t[3];
typedef struct {struct {vec3_t mins,maxs,origin;} v;} edict_t;
typedef struct {int allsolid,startsolid;float fraction;vec3_t endpos;struct {vec3_t normal;float dist;} plane;
                edict_t *ent;} trace_t;
#define MOVE_NOMONSTERS 1
#define NUM_FOR_EDICT(e) ((int)((e)-sv.edicts))
#define VectorCopy(a,b) ((b)[0]=(a)[0],(b)[1]=(a)[1],(b)[2]=(a)[2])
static edict_t edicts[8];
static struct {edict_t *edicts;} sv={edicts};
@PICK@
static int (*aw_chim_pick)(const float *start,const float *end,aw_chim_pick_t *out);
typedef struct {edict_t *p;int type;} lr_probe_t;
typedef struct {aw_lr_search_t s;} lr_block_t;
static lr_block_t block,*lr=&block;
static lr_probe_t lr_who;
static int moves,picks;
static void words(char *out,int size,const char *fmt,...){
    va_list ap;va_start(ap,fmt);vsnprintf(out,(size_t)size,fmt,ap);va_end(ap);
}
static void AW_PathfindBlockerName(int blocker,char *out,int size){
    if(blocker>0)snprintf(out,(size_t)size,"entity %d",blocker);else snprintf(out,(size_t)size,"the map");
}
@BLOCKER@
/* the map stops the player's box half way along any step at a face too steep to stand on: 8 of 16 */
static trace_t SV_Move(vec3_t a,vec3_t mins,vec3_t maxs,vec3_t b,int type,edict_t *pass){
    trace_t tr;int k;
    memset(&tr,0,sizeof(tr));moves++;
    tr.fraction=0.5f;for(k=0;k<3;k++)tr.endpos[k]=a[k]+(b[k]-a[k])*0.5f;
    tr.plane.normal[0]=-1;tr.ent=sv.edicts;
    return tr;
}
/* the first placed model's face 19 along the doubled ray (19 of 32): past the box's front at the stop (8 + 7.32) */
static int pick_behind(const float *start,const float *end,aw_chim_pick_t *out){
    memset(out,0,sizeof(*out));picks++;
    out->fraction=19.0f/32;out->pid=3;out->ref=4294967295u;out->model=41;
    out->origin[0]=start[0]+24;out->origin[1]=start[1];out->origin[2]=start[2];
    strcpy(out->name,"ex_common_house_tall_02");
    (void)end;return 1;
}
static int pick_none(const float *start,const float *end,aw_chim_pick_t *out){
    (void)start;(void)end;(void)out;picks++;return 0;
}
int AW_PathfindLocalWall(float at[3],char *name,int size,int *candidate);
@REGION@
static void wall(const char *what,int kind,int blocker){
    float at[3];char name[160];int k,candidate=-1;
    block.s.wall_kind=kind;block.s.wall_blocker=blocker;moves=picks=0;
    k=AW_PathfindLocalWall(at,name,sizeof(name),&candidate);
    printf("%s: %s, candidate %d, %d box traces, %d picks: %s; at %.0f %.0f %.0f\n",what,
           k==AW_LR_SOLID?"solid":k==AW_LR_STEEP?"steep":"other",candidate,moves,picks,name,at[0],at[1],at[2]);
}
int main(void){
    edict_t *p=&edicts[1];
    (void)SV_Move;(void)lr_blocker;   /* the region may not trace (since cec6ba7664's review) */
    p->v.mins[0]=-7.32f;p->v.mins[1]=-7.12f;p->v.mins[2]=-16.625f;
    p->v.maxs[0]=7.32f;p->v.maxs[1]=7.12f;p->v.maxs[2]=16.625f;
    lr_who.p=p;lr_who.type=MOVE_NOMONSTERS;
    /* a 16-unit step +X; its ends synthetic, 30 to 38 (a plan's own wall_to is at its start's height: wall_seen) */
    block.s.wall_from[0]=100;block.s.wall_from[1]=200;block.s.wall_from[2]=30;
    block.s.wall_to[0]=116;block.s.wall_to[1]=200;block.s.wall_to[2]=38;
    aw_chim_pick=pick_behind;
    wall("behind",AW_LR_SOLID,0);
    wall("entity",AW_LR_SOLID,5);
    aw_chim_pick=pick_none;
    wall("none",AW_LR_SOLID,0);
    wall("steep",AW_LR_STEEP,-1);
    return 0;
}
'''


class CorridorWall(unittest.TestCase):
    """ROUTE-WALK-DETOUR-LEAVES-LINE-77, the reviews of 30e2c3b714 and cec6ba7664: a placed model collides as the map,
    so no probe of the plan says which placement stopped the box; the placement a ray along the failed step meets is
    named, always as a candidate (it may lie behind the land that stopped him), an entity the closing probe met is
    named as it is; the blocked line names what is in the way first (its cut by the read-back:
    tests/test_route_walks.py)."""

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    def test_a_ray_s_placement_is_only_a_candidate(self):
        """Built from the engine's own AW_PathfindLocalWall over a map that stops the player's box (half extents 7.32
        by 7.12) 8 along a 16-unit step, the model's face 19 along the doubled ray: the box's front at the stop
        reaches 15.32, so the model is behind what stopped him. Up to cec6ba7664 it was named confirmed (a retrace at
        the step's start height stopping within the box's half diagonal of the ray's hit: 6 <= 19 <= 20.21). The step's
        ends are synthetic, set by the fixture (30 to 38): they test the naming function, not an uphill search (a plan
        stores its wall step's end at the start's height, aw_localroute.c wall_seen)."""
        engine = code('aw_pathfind.c')
        region = engine[engine.index('\n}\n', engine.index('void AW_PathfindLocalCorridor(')) + 3:
                        engine.index('int AW_PathfindLocalRun(void){')]
        self.assertIn('int AW_PathfindLocalWall(float at[3],char *name,int size,int *candidate){', region)
        inspect = code('aw_inspect.h')
        pick = inspect[inspect.index('typedef struct {\n    float fraction;'):
                       inspect.index('} aw_chim_pick_t;') + len('} aw_chim_pick_t;')]
        blocker = re.search(r'^static int lr_blocker\(.*$', engine, re.M).group(0)
        source = WALL_HARNESS.replace('@PICK@', pick).replace('@BLOCKER@', blocker).replace('@REGION@', region)
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'wall'
            built = subprocess.run(['cc', '-std=gnu89', '-O1', *UBSAN, *OWN_WARNINGS, '-I' + str(SRC), '-x', 'c', '-',
                                    '-lm', '-o', str(exe)], input=source, capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60).stdout.split('\n')
        self.assertEqual(out[:4], [
            'behind: solid, candidate 1, 0 box traces, 1 picks: ex_common_house_tall_02 (reference 4294967295, model '
            '41) at local 124 200 30; at 116 200 38',
            'entity: solid, candidate 0, 0 box traces, 0 picks: entity 5; at 116 200 38',
            'none: solid, candidate 0, 0 box traces, 3 picks: the map; at 116 200 38',
            'steep: steep, candidate 0, 0 box traces, 0 picks: ; at 116 200 38'])

    def test_the_blocked_line_says_it_first(self):
        self.assertIn('int AW_PathfindLocalWall(float at[3],char *name,int size,int *candidate);',
                      code('aw_pathfind.h'))
        glue = uncommented(code('aw_interact.c'))
        words = function(glue, 'static void lr_corridor_words(const aw_lr_search_t *s,char *out,int size){')
        self.assertIn('kind=AW_PathfindLocalWall(at,name,sizeof(name),&candidate);', words)
        self.assertIn('candidate?" (a candidate)":""', words)
        self.assertLess(words.index('"in the way%s: %s, the step closed at local'), words.index('searched only within'))
        self.assertIn('corr[400]', function(glue, 'static void lr_no_way(edict_t *p){'))
        # the wording: the search was constrained, never that the player kept within it
        for name in ('aw_interact.c', 'aw_localroute.h', 'aw_localroute.c', 'aw_pathfind.h'):
            self.assertNotIn('kept to the leg', code(name), name)
        for doc in ('docs/WAYPOINT_PATHS.md', 'docs/FS-UAE-DEVELOPMENT.md'):
            text = (ROOT / doc).read_text(encoding='utf-8')
            self.assertNotIn('kept to the leg', text, doc)
            self.assertNotIn('A way round something on a leg keeps to the line', text, doc)


class Lists(unittest.TestCase):
    def test_the_build_and_release_lists(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertTrue('aw_pathfind_rules.c aw_pathfind.c aw_localroute.c' in makefile,
                        'aw_localroute.c is not in the Makefile beside aw_pathfind.c')
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_localroute.c', 'engine/aga/src/aw_localroute.h', 'tests/aga_localroute_test.c',
                     'tests/aga_localroute_seyda.h', 'tests/test_local_route.py', 'tests/aga_localroute_world.c',
                     'tests/test_local_route_world.py'):
            self.assertTrue('"%s"' % name in files, '%s is not in tools/release-files.json' % name)


if __name__ == '__main__':
    unittest.main()
