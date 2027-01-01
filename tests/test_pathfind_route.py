# SPDX-License-Identifier: GPL-3.0-only
"""The computed route of dbg goto ... path and dbg interact ... path (DBG-PATHFIND-73): the player walks to the target
along the original's path grids and steps aside for the people in the way, by his own movement keys.

Natively (tests/aga_pathfind_test.c, aw_pathfind_rules.c alone, on a small made-up grid): the table read back, the
shortest way by length, one-way links, the end the start reaches nearest the goal, two cells joined only where their
points meet at the border, OpenMW's straight and past-the-first-point rules, the look ahead, and the cells an outdoor
route reads (a gridless cell passed over). Here, the engine's half: a path run plans its route once, refuses a room
without a grid by name (auto: the teleport), walks straight outdoors where no cell of the way has a grid, walks the
route's points by the forward and strafe keys with the view turned to each, goes round a stalled stretch once, waits
for a person or creature in the way that is not fighting (a step back, then no key; three times a point at most, each
followed by another way round it) and then names the blocked link, says the route's kind in the done line, frees the route at its end and at New Game, writes no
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
            for name in ('aw_pathfind.c', 'aw_pathfind_rules.c', 'aw_interact.c', 'aw_interact_rules.c', 'aw_body.c'):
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
        # PLAYTHROUGH-HEALTH-CHECK-REST-77 round 3: the walk that did not set out (hurt, fb_sets_out) plans nothing
        self.assertIn('if(start_walk(p) && ix.path)plan_route(p);\n}', keys)
        # the walk's own plan, and the one that a plan over the roads is weighed against (WALK-STUCK-NEAREST-ROAD-77),
        # which is given back on both ways out
        self.assertEqual(glue.count('AW_PathfindPlan('), 2)
        weighed = function(glue, 'static int rd_begin(')
        self.assertEqual((weighed.count('AW_PathfindPlan('), weighed.count('AW_PathfindFree();')), (1, 2))
        plan = function(glue, 'static void plan_route(edict_t *p){')
        self.assertIn('kind=AW_PathfindPlan(feet,goal,goal_global,&plan,ix.route_why,sizeof(ix.route_why),about,'
                      'sizeof(about));', flat(plan))
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: outdoors with no grid in any cell from the player's to the target's, the
        # walk goes straight toward it, as toward another map or past the window (up to v0.0.74 a same-map target in
        # a gridless cell ended the run with no route, and auto teleported)
        self.assertIn('if(kind==AW_PF_ROUTE_NONE && (ix.far || cut || plan.no_grid)){', plan)
        straight = plan[plan.index('if(kind==AW_PF_ROUTE_NONE && (ix.far'):plan.index('if(kind==AW_PF_ROUTE_NONE){')]
        self.assertIn('straight toward it', straight)
        self.assertNotIn('to_teleport', straight)
        # no route: named, or the teleport for auto (and for a walk in the assisted lane, MSQ-ASSISTED-LANE-75:
        # tests/test_lane.py); never a guessed walk
        none = plan[plan.index('if(kind==AW_PF_ROUTE_NONE){'):plan.index('if(kind==AW_PF_ROUTE_STRAIGHT){')]
        self.assertIn('ix.route=IX_RK_NONE;', none)
        self.assertIn('if(falls_back()){say("%s: no route: %s; teleport-assisted",verb(),ix.route_why);'
                      'to_teleport();return;}', none)
        self.assertIn('fail("no route","%s",ix.route_why);return;', none)
        # the first point left out only when the player is past it and the way to the second is clear (OpenMW);
        # GOTO-POINT-COUNTED-WHILE-BLOCKED-75: only while he walks (a swimmer's sweep can be clear), and counted apart,
        # never as walked
        self.assertIn('if(a && b && AW_BodyFits(state,AW_EXPECT_WALKABLE) && AW_RoutePastFirst(feet,a->at,b->at) &&\n'
                      '           AW_PathfindLineClear(p,b->at)){ix.leg=1;ix.bypassed++;}', plan)
        self.assertNotIn('ix.points_walked++', plan)
        self.assertIn('stage(IX_ROUTE);', plan)

    def test_no_grid_outdoors_is_passed_over_and_in_a_room_named(self):
        engine = uncommented(code('aw_pathfind.c'))
        rows = flat(function(engine, 'static int exterior_rows('))
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: outdoors the cells are the pure rule's (aga_pathfind_test.c
        # cell_rows_checks: a gridless cell passed over, the player's and the target's included); none with a grid is
        # said and flagged for the straight walk; the player's or the target's cell no longer refuses the route
        self.assertIn('out->count=AW_RouteCellRows(f,t,cx,cy,gx,gy,out->row,gap,&gaps);', rows)
        self.assertIn('*no_grid=1;', rows)
        self.assertIn('none of the cells from the player\'s %ld,%ld to the target\'s %ld,%ld has a path grid', rows)
        self.assertNotIn('has no path grid; a path walk never guesses through a cell', rows)
        self.assertIn('a path route covers at most %d by %d cells', rows)
        plan = function(engine, 'int AW_PathfindPlan(')
        self.assertIn('sizeof(skipped),&plan->no_grid)){fclose(f);return AW_PF_ROUTE_NONE;}', flat(plan))
        self.assertIn('int no_grid;', code('aw_pathfind.h'))
        room = flat(function(engine, 'static int room_rows('))
        self.assertIn('has no path grid; a path walk never guesses through a room without one', room)
        # a point outside the scene's ground is never walked to (GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the ground in play,
        # the map's terrain and the frames the CHIM window holds: tests/test_goto_interact.py PastTheRunningMapsTerrain)
        plan = function(engine, 'int AW_PathfindPlan(')
        self.assertIn('g.ok[k]=AW_SourceToWorld(sv.name,g.at[k],local) && AW_PathfindInPlay(local);', plan)
        self.assertIn('if(AW_WorldContains(sv.name,local))return AW_RouteInPlay(1,0,0);',
                      function(engine, 'int AW_PathfindInPlay(const float *local){'))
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
        # stands; otherwise he walks on to the point itself.
        # GOTO-POINT-COUNTED-WHILE-BLOCKED-75: and the hold that counted it after a second without coming nearer is
        # gone (it counted Wolverine Hall's dock point from the water): the four checks of AW_RoutePointCredit
        # (aga_pathfind_test.c body_checks), the stall's recovery after it
        glue = uncommented(code('aw_interact.c'))
        route = function(glue, 'static void route_frame(edict_t *p,usercmd_t *cmd){')
        within = route[route.index('credit=point_credit('):route.index('if(going_round(p,s->at,cmd))return;')]
        self.assertIn('const aw_pf_step_t *n=AW_PathfindStep(ix.leg+1);', route)
        self.assertIn('credit=point_credit(p,s->at,0,n?n->at:NULL,ix.leg+1,place_expect(p,s->at,0,ix.leg+1),distance,'
                      'reach,&c,&diag);', flat(route))
        self.assertIn('within reach, but the way on to the next point is not in sight from here: on to the point '
                      'itself', flat(within))
        # counted only by the credit, before the leg moves on
        self.assertIn('if(AW_PF_COUNTS(credit)){', within)
        self.assertLess(within.index('if(AW_PF_COUNTS(credit)){'), within.index('ix.leg++;ix.points_walked++;'))
        # not counted: walked on to and judged by the stall (never ARRIVED there), so the recovery follows
        self.assertIn('verdict=AW_InteractWalkJudge(&ix.walk,distance,-1,0,realtime);', route)
        for gone in ('hold_leg', 'hold_best', 'hold_at', 'AW_RoutePointDone', 'AW_PF_HOLD_SECONDS'):
            self.assertNotIn(gone, glue, gone)
        rules = uncommented(code('aw_pathfind_rules.c'))
        self.assertNotIn('AW_RoutePointDone', rules)
        self.assertNotIn('AW_PF_HOLD_SECONDS', code('aw_pathfind.h'))
        credit = function(rules, 'int AW_RoutePointCredit(')
        self.assertIn('if(!at && !c->next_clear)return AW_PF_CREDIT_ON;', credit)
        self.assertIn('if(!AW_BodyFits(c->state,c->expect))return AW_PF_CREDIT_STATE;', credit)
        # the surface probe only when every free check passed; the probe's answer is the engine's
        point = function(glue, 'static int point_credit(')
        self.assertLess(point.index('AW_RoutePointCredit(c)'), point.index('AW_PathfindPointSurface('))
        self.assertIn('if(v!=AW_PF_CREDIT_PROBE)return v;', point)
        # a new route's points are judged afresh
        plan = function(glue, 'static void plan_route(edict_t *p){')
        self.assertIn('ix.said_leg=ix.expect_leg=ix.probe_leg=ix.refused_key=0;', plan)

    def test_a_refused_point_says_why_and_the_run_ends_by_name(self):
        # GOTO-POINT-COUNTED-WHILE-BLOCKED-75: a refusal is said once a point and reason ("sanity: warning: ...
        # credited no: recover or replan"); the stall then goes round it, waits, plans a local route, leaves the link
        # out, and only then ends blocked, the refusal's reason in its words (a swimmer: no way out of the water here),
        # also when the end comes from the new plan (the link left out: plan_route's blocked end)
        glue = uncommented(code('aw_interact.c'))
        route = function(glue, 'static void route_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('sanity_line(p,what,s->at,&c,diag,0);', route)
        self.assertIn('credit_reason(&c,diag,1));', route)
        self.assertIn('Q_snprintf(ix.end_why,sizeof(ix.end_why),"%s",ix.refusal);', route)
        self.assertLess(route.index('credit_reason(&c,diag,1));'), route.index('Q_snprintf(ix.end_why'))
        # walked on: an earlier refusal is no reason for a later end
        counted = route.index('if(AW_PF_COUNTS(credit)){')
        self.assertLess(counted, route.index('ix.end_why[0]=0;'))
        self.assertLess(route.index('ix.end_why[0]=0;'), route.index('ix.leg++;ix.points_walked++;'))
        ends = function(glue, 'static void fail(const char *reason,const char *fmt,...){')
        self.assertIn('if(ix.end_why[0] && (!strcmp(reason,"blocked") || !strcmp(reason,"not reached") || '
                      '!strcmp(reason,"no route")))', ends)
        self.assertLess(ends.index('ix.end_why'), ends.index('finish(outcome,detail);'))
        # a new plan keeps it (only the keys of the old plan's points are cleared)
        plan = function(glue, 'static void plan_route(edict_t *p){')
        self.assertNotIn('end_why', plan)
        line = flat(function(glue, 'static void sanity_line('))
        self.assertIn('%s: sanity: warning: %s expects %s, the player is %s, in flat reach %s, at its height %s, on its '
                      'surface %s, credited %s: %s: %s;', line)
        # never a word a macro's success pattern waits for
        for word in ('done', 'reached', 'level progress'):
            self.assertNotIn(word, line.split('say(')[1].split('",')[0], word)
        reason = flat(function(glue, 'static const char *credit_reason('))
        self.assertIn('no way out of the water here', reason)
        # while the walk goes on, the swimmer is "not out of the water yet"; the end alone says there is no way out
        self.assertIn('return end?"the player swims, the point is above him: no way out of the water here":'
                      '"the player swims, the point is above him: not out of the water yet";', reason)
        self.assertIn('credit_reason(c,diag,0)', line)

    def test_once_round_then_blocked_by_name(self):
        glue = uncommented(code('aw_interact.c'))
        go = function(glue,
                      'static int go_round(edict_t *p,const float *to,const char *what,int being,int being_side){')
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: both sides shut is no side step (5247ee961 pressed right into the wall)
        self.assertIn('if(!ix.evade_side){', go)
        self.assertLess(go.index('if(!ix.evade_side){'), go.index('ix.evade_until=realtime+AW_PF_EVADE_SECONDS;'))
        self.assertIn('right=AW_PathfindSideOpen(p,to,1,being);left=AW_PathfindSideOpen(p,to,-1,being);', go)
        self.assertIn('ix.evade_side=AW_RouteEvadeSideRound(right,left,being_side);', go)
        self.assertIn('ix.evade_until=realtime+AW_PF_EVADE_SECONDS;ix.retried++;ix.retries++;', go)
        # the next step of a stall, from the pure rule (aga_pathfind_test.c stall_checks): no path run, none
        nxt = function(glue, 'static int stall_next(edict_t *p,const float *to,const char *what){')
        self.assertIn('if(!ix.path)return 0;', nxt)
        self.assertIn('switch(AW_RouteStallNext(being>0,ix.waits,ix.retried)){', nxt)
        route = function(glue, 'static void route_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('if(verdict==AW_IX_STALLED && stall_next(p,s->at,what))return;', route)
        self.assertIn('fail("blocked","the link from %s to %s is blocked, %ld short of it, in the way: %s%s",from,name,',
                      route)
        # a reached point starts the next stretch's way round and its waits afresh
        self.assertIn('ix.leg++;ix.points_walked++;ix.retried=0;ix.evade_until=0;ix.waits=0;ix.wait_until=0;', route)

    def test_a_person_in_the_way_is_waited_for(self):
        # INTERACT-WALK-BLOCKED-BY-WANDERER-75: on v0.0.75-dev2 the walk went round a wanderer standing on the Hall of
        # Wisdom's only link to its south door once and gave up (vpi008, local 1303 776 3184, facing S 168, tilt 0,
        # Delmene Helas, reference 482631). Now a person or creature that is not fighting is waited for, by the keys
        # alone: a step back by the back key, then none, until it is off the way or the wait's time is up
        glue = uncommented(code('aw_interact.c'))
        nxt = function(glue, 'static int stall_next(edict_t *p,const float *to,const char *what){')
        self.assertIn('being=AW_PathfindBeingAhead(p,to,ix.being?ix.edict:0,&side);', nxt)
        self.assertIn('case AW_PF_STALL_WAIT:wait_for(p,what,being);return 1;', nxt)
        wait = function(glue, 'static int waiting(edict_t *p,const float *to,usercmd_t *cmd){')
        self.assertIn('cmd->forwardmove=realtime<ix.wait_back_until?-walk_speed():0;cmd->sidemove=0;cmd->upmove=0;', wait)
        self.assertIn('off=AW_RouteWaitOver(self,dest,at,from,clear);', wait)
        self.assertIn('if(!off && realtime<ix.wait_until)return 1;', wait)
        self.assertIn('AW_InteractWalkStart(&ix.walk,realtime);', wait)
        start = function(glue, 'static void wait_for(edict_t *p,const char *what,int being){')
        self.assertIn('ix.wait_until=realtime+AW_PF_WAIT_SECONDS;', start)
        # every walk of a path run waits first, then goes round, then judges the stall
        for head, to in (('static void route_frame(edict_t *p,usercmd_t *cmd){', 's->at'),
                         ('static void far_frame(edict_t *p,usercmd_t *cmd){', 'at'),
                         ('static void walk_frame(edict_t *p,usercmd_t *cmd){', 'ix.aim')):
            body = function(glue, head)
            self.assertIn('if(waiting(p,%s,cmd))return;\n    if(going_round(p,%s,cmd))return;' % (to, to), body, head)
            self.assertIn('if(verdict==AW_IX_STALLED && stall_next(p,%s,what))return;' % to, body, head)
            self.assertNotIn('go_round(', body, head)
        # the done line counts the waits
        self.assertIn('", %d wait%s for someone in the way"', glue)
        # the one in the way: a person or creature, not a body, not fighting the player, never the target itself;
        # round it the sides are judged past it, by the walls and fixed shapes; anyone else still shuts a side
        ahead = function(uncommented(code('aw_pathfind.c')),
                         'int AW_PathfindBeingAhead(edict_t *p,const float to[3],int skip,int *side){')
        for words in ('if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature"))return 0;', 'if(AW_ActorIsDead(e))return 0;',
                      'if(fights)return 0;', 'NUM_FOR_EDICT(e)==skip'):
            self.assertIn(words, ahead)
        side = function(uncommented(code('aw_pathfind.c')),
                        'int AW_PathfindSideOpen(edict_t *p,const float to[3],int side,int past){')
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the side walked by the step rule (the ground followed), not one level sweep
        self.assertIn('lr_probes(p,MOVE_NORMAL);\n    kind=AW_LocalWalk(&lr_io,p->v.origin,dir,AW_PF_SIDE_LOOK,AW_LR_STEP,'
                      'end,&blocker,NULL);\n    if(kind==AW_LR_OPEN)return 1;\n'
                      '    if(kind!=AW_LR_SOLID || past<=0 || past>=sv.num_edicts || blocker!=past)return 0;', side)
        self.assertIn('lr_probes(p,MOVE_NOMONSTERS);', side)
        self.assertNotIn('SV_Move(', side)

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


class DisabledActorsAreNotInTheWay(unittest.TestCase):
    def test_the_look_ahead_counts_only_a_drawn_actor(self):
        # DBG-GOTO-AVOIDS-DISABLED-ACTOR-75: in the Samarys Ancestral Tomb (map ri84f3427b6b, Interior) the walk to the
        # ash urn stepped aside twice round the ancestor ghost, which its script keeps disabled: at local 57 125 16
        # facing E 091, tilt 0, and at local 72 141 16 facing E 107, tilt 0 (v0.0.75-dev2). A script's Disable keeps the
        # actor's edict with model 0 and no collision (aw_mwhost.c), and the look ahead skipped only free edicts.
        host = uncommented(code('aw_mwhost.c'))
        self.assertGreaterEqual(host.count('e->v.modelindex=0;e->v.solid=SOLID_NOT;SV_LinkEdict(e,false);'), 2)
        avoid = function(uncommented(code('aw_pathfind.c')), 'int AW_PathfindAvoid(')
        skip = 'if(!AW_RouteActorDrawn(e->v.modelindex))continue;'
        self.assertIn(skip, avoid)
        # before the actor is counted (its place, its box, its speed) and before the line of sight is traced
        self.assertLess(avoid.index(skip), avoid.index('memset(&o[n],0,sizeof(o[n]));'))
        self.assertLess(avoid.index('if(strcmp(c,"aw_npc") && strcmp(c,"aw_creature"))continue;'), avoid.index(skip))
        rules = function(uncommented(code('aw_pathfind_rules.c')), 'int AW_RouteActorDrawn(')
        self.assertIn('return modelindex<0 || modelindex>0;', rules)
        # the people of the stall's wait are found by the box's own trace, which a disabled one (no collision) never
        # meets: nothing to change there
        ahead = function(uncommented(code('aw_pathfind.c')), 'int AW_PathfindBeingAhead(')
        self.assertIn('tr=SV_Move(p->v.origin,p->v.mins,p->v.maxs,end,MOVE_NORMAL,p);', ahead)


class BlockedLinkLeftOut(unittest.TestCase):
    """DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75: a route link still blocked after going round it once is left out, that way
    only, and the route planned again from the link's first point, as a player takes another way. On v0.0.75-dev2 the
    walk south from cell -2,-9 point 34 to point 24 in Seyda Neen stopped at a wall (map seyda, Exterior, local -44 99
    64, global -11441 -71280 258, facing S 159, tilt 0); north the same link passes. Natively: aga_pathfind_test.c
    detour_checks, on the master's points and links there."""

    def test_the_stall_after_going_round_plans_again_without_the_link(self):
        glue = uncommented(code('aw_interact.c'))
        route = function(glue, 'static void route_frame(edict_t *p,usercmd_t *cmd){')
        check = 'if(verdict==AW_IX_STALLED && detour(p,what))return;'
        self.assertIn(check, route)
        stall = route.index('if(verdict==AW_IX_STALLED && stall_next(p,s->at,what))return;')
        self.assertLess(stall, route.index(check))
        self.assertLess(route.index(check), route.index('stop_run_key();'))
        self.assertLess(route.index(check), route.index('to_teleport();'))
        detour = function(glue, 'static int detour(edict_t *p,const char *what){')
        for line in ('if(ix.detours>=IX_DETOURS_MAX)return 0;',
                     'if(!(ix.leg?AW_PathfindLeaveOut(ix.leg):AW_PathfindLeaveOutStart()))return 0;',
                     'ix.detour=1;',
                     'plan_route(p);'):
            self.assertIn(line, detour, line)
        self.assertLess(detour.index('ix.detour=1;'), detour.index('plan_route(p);'))
        for word in ('to_teleport', 'Cbuf_AddText', 'dbg ', 'origin[0]='):
            self.assertNotIn(word, detour, word)
        self.assertIn('#define IX_DETOURS_MAX 4 ', glue)

    def test_the_plan_leaves_the_links_out_and_starts_at_the_links_first_point(self):
        glue = uncommented(code('aw_interact.c'))
        plan = function(glue, 'static void plan_route(edict_t *p){')
        self.assertIn('if(ix.plans && !ix.detour && (ix.far || ix.window || ix.crossings) &&', plan)
        self.assertIn('ix.plan_left=left;ix.plans++;ix.detour=0;', plan)
        self.assertIn('if(ix.detours){\n            fail("blocked","%s; no other way over the path grid: %s%s",'
                      'ix.detour_words,ix.route_why,held_words());\n            return;\n        }', plan)
        # LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: a detour's plan that lost the grid point nearest the target ends
        # blocked by name before its route is taken up (the Hall of Wisdom's walk to Mehra Milo's door went straight
        # into the wall below the gallery: map vpi008, Interior, local 1296 685 3184, facing W 270, P:0)
        self.assertIn('int kind,cut=0,was_detour=ix.detour;', plan)
        blocked = 'if(!ix.far && !cut && AW_RouteDetourBlocked(was_detour,ix.nearest_before,plan.end_nearest)){'
        self.assertIn(blocked, plan)
        self.assertLess(plan.index('kind=AW_PathfindPlan('), plan.index(blocked))
        self.assertLess(plan.index(blocked), plan.index('ix.nearest_before=plan.end_nearest;'))
        self.assertLess(plan.index('ix.nearest_before=plan.end_nearest;'), plan.index('ix.route=IX_RK_GRID;'))
        part = plan[plan.index(blocked):plan.index('ix.nearest_before=plan.end_nearest;')]
        self.assertIn('fail("blocked","%s; no other way over the path grid: the grid point nearest the target is '
                      'reached only "\n             "through it%s",ix.detour_words,held_words());', part)
        self.assertNotIn('stage(IX_ROUTE)', part)
        self.assertIn('return detour && nearest_before && !nearest_now;', code('aw_pathfind_rules.c'))
        engine = uncommented(code('aw_pathfind.c'))
        find = function(engine, 'int AW_PathfindPlan(')
        drop = find.index('dropped+=AW_RouteGraphDropLink(&g,a,b);')
        self.assertLess(find.index('g.ok[k]=AW_SourceToWorld(sv.name,g.at[k],local)'), drop)
        self.assertLess(drop, find.index('kind=AW_RoutePlan(&g,feet,start,goal,route,points,plan);'))
        self.assertIn('memcpy(&start_from,&start_at,sizeof(start_from));start_at.set=0;', find)
        self.assertLess(find.index('start_at.set=0;'), find.index('COM_FOpenFile('))
        # kept from plan to plan of a run: AW_PathfindFree (a plan's start) leaves them; the run's start and end clear
        self.assertNotIn('left_out', function(engine, 'void AW_PathfindFree(void){'))
        self.assertIn('return 1;', function(engine, 'int AW_PathfindLeaveOut(int k){'))
        self.assertIn('if(k<1 || !a || !b || left_out_count>=AW_PF_LEFT_OUT_MAX)return 0;',
                      function(engine, 'int AW_PathfindLeaveOut(int k){'))
        self.assertIn('AW_PathfindFree();\n    AW_PathfindLeaveOutClear();',
                      function(glue, 'static void finish(const char *outcome,const char *detail){'))
        self.assertIn('AW_PathfindFree();\n    AW_PathfindLeaveOutClear();',
                      function(glue, 'static void interact_reset(int new_game){'))
        self.assertIn('memset(&ix,0,sizeof(ix));\n    AW_PathfindLeaveOutClear();', glue)
        self.assertIn('", %d blocked link%s left out"', function(glue, 'static void route_words(char *out,int size){'))

    def test_the_rule_turns_the_link_back_on_its_point(self):
        rules = uncommented(code('aw_pathfind_rules.c'))
        drop = function(rules, 'int AW_RouteGraphDropLink(aw_pf_graph_t *g,int a,int b){')
        self.assertIn('for(e=g->first[a];e<g->first[a+1];e++)if(g->to[e]==b){g->to[e]=(unsigned short)a;', drop)
        self.assertNotIn('first[b]', drop)                                      # that way only
        # the search never takes a point back to itself (the done point is skipped)
        self.assertIn('if(!g->ok[v] || g->slot[v]==AW_PF_NONE-1)continue;',
                      function(rules, 'int AW_RouteSearchStep(aw_pf_graph_t *g,int *heap_size,int n){'))


class HeldLinkNamed(unittest.TestCase):
    """INTERACT-WALK-BLOCKED-BY-WANDERER-75 (v0.0.76): a walk whose link is still held, after the waits and the ways round
    it, by a person or creature that is not fighting ends blocked saying who holds it, its reference, where it stands
    and how many waits it outlasted, after the link's own words; never a pass and never the teleport in a walk or run.
    Up to v0.0.76-dev3 the end named the one in the way by its name alone, as it names a wall (v0.0.75-dev8, the walk
    out of the Hall of Wisdom: map vpi008, Interior, local 1297 782 3184, facing S 162, in the way: delmene helas).
    Natively: tests/aga_goto_test.c held_checks (the words)."""

    def test_the_one_holding_the_link_is_noted_when_the_stall_is_used_up(self):
        glue = uncommented(code('aw_interact.c'))
        route = function(glue, 'static void route_frame(edict_t *p,usercmd_t *cmd){')
        stall = 'if(verdict==AW_IX_STALLED && stall_next(p,s->at,what))return;'
        note = 'if(verdict==AW_IX_STALLED)held_note(p,s->at,what);'
        detour = 'if(verdict==AW_IX_STALLED && detour(p,what))return;'
        self.assertIn(note, route)
        # after the waits and ways round (stall_next), before the link is left out (detour) and the end
        self.assertLess(route.index(stall), route.index(note))
        self.assertLess(route.index(note), route.index(detour))
        self.assertLess(route.index(note), route.index('to_teleport();'))
        held = function(glue, 'static void held_note(edict_t *p,const float *to,const char *what){')
        # the stall's own look for one in the way that is not fighting (a body, a fighter, the target itself never)
        self.assertIn('int being=AW_PathfindBeingAhead(p,to,ix.being?ix.edict:0,NULL);', held)
        self.assertIn('if(being<=0){ix.held=0;return;}', held)
        for line in ('ix.held_waits=ix.held && ix.held_ent==being?ix.held_waits+ix.waits:ix.waits;',
                     'ix.held=1;ix.held_ent=being;ix.held_ref=edict_ref(e);',
                     'VectorCopy(e->v.origin,ix.held_at);'):
            self.assertIn(line, held)
        for word in ('to_teleport', 'Cbuf_AddText', 'fail(', 'origin[0]='):
            self.assertNotIn(word, held, word)
        # cleared when a point counts: an earlier link's holder is no reason for a later end
        credit = route[route.index('if(AW_PF_COUNTS(credit)){'):route.index('ix.leg++;ix.points_walked++;')]
        self.assertIn('ix.held=0;', credit)
        # and a new run starts with none (the record zeroed)
        self.assertIn('memset(&ix,0,sizeof(ix));\n    AW_PathfindLeaveOutClear();', glue)

    def test_every_blocked_end_of_the_route_says_who_holds_the_link(self):
        glue = uncommented(code('aw_interact.c'))
        words = function(glue, 'static const char *held_words(void){')
        self.assertIn('if(!ix.held)return out;', words)
        self.assertIn('AW_InteractHeldWords(ix.held_who,ix.held_creature,ix.held_ref,ix.held_at,ix.held_waits,out+2,',
                      words)
        plan = function(glue, 'static void plan_route(edict_t *p){')
        self.assertEqual(plan.count('held_words()'), 2)
        route = function(glue, 'static void route_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('(long)distance,what,verdict==AW_IX_STALLED?held_words():"");', route)
        # the auto lane's teleport is as before, said as teleport-assisted (an intervention); no blocked end reads as
        # a pass: every one is fail("blocked", ...)
        for text in (plan, route):
            for k in [m.start() for m in re.finditer(r'held_words\(\)', text)]:
                self.assertEqual(text.rfind('fail("blocked"', 0, k), text.rfind('fail(', 0, k))
        rules = function(uncommented(code('aw_interact_rules.c')), 'int AW_InteractHeldWords(')
        self.assertIn('if(!out || size<=0)return 0;', rules)
        self.assertIn('return n<size?n:size-1;', rules)
        docs = flat((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8'))
        self.assertIn('held by a person who is not fighting and stays in the way: WHO (reference R), standing at local '
                      'X Y Z, still there after W waits; the walk does not pass there', docs)


class FirstLinkBlocked(unittest.TestCase):
    """INTERACT-WALK-BLOCKED-BY-WANDERER-75: the first link of a route, from the player's place to its first point, has
    no grid point behind it to leave it out from, so a stall there ended the run blocked with none of the route walked.
    On v0.0.75-dev8 the walk to the Hall of Wisdom's north door (reference 482647) started three times at the room's
    point 3, south behind Delmene Helas and the corridor's wall (map vpi008, Interior, local 1297 782 3184, facing S 162,
    P:0). Now that point is no start from here, and the run's next plan starts at the nearest other point he walks to
    straight (point 4, north on the same floor). Natively: aga_pathfind_test.c start_checks, on the master's points and
    links there."""

    def test_the_first_link_blocked_starts_at_another_point(self):
        glue = uncommented(code('aw_interact.c'))
        detour = function(glue, 'static int detour(edict_t *p,const char *what){')
        self.assertNotIn('if(!ix.leg', detour)
        self.assertIn('else Q_snprintf(from,sizeof(from),"the player\'s place");', detour)
        leave = detour.index('if(!(ix.leg?AW_PathfindLeaveOut(ix.leg):AW_PathfindLeaveOutStart()))return 0;')
        self.assertLess(leave, detour.index('ix.detours++;'))
        self.assertLess(detour.index('ix.detours++;'), detour.index('plan_route(p);'))
        self.assertIn('"(%s no start from here); at %s"', detour)
        engine = uncommented(code('aw_pathfind.c'))
        self.assertIn('no_start_count=0;}', function(engine, 'void AW_PathfindLeaveOutClear(void){', end='}\n'))
        start = function(engine, 'int AW_PathfindLeaveOutStart(void){')
        self.assertIn('const aw_pf_step_t *a=AW_PathfindStep(0);', start)
        self.assertIn('if(!a || no_start_count>=AW_PF_NO_START_MAX)return 0;', start)
        self.assertIn('return 1;', start)
        self.assertIn('static int start_clear(const float point[3],void *ctx){return AW_PathfindLineClear((edict_t *)ctx,'
                      'point);}', engine)
        plan = function(engine, 'int AW_PathfindPlan(')
        after = plan.index('start=AW_RouteStartAfter(&g,feet,skip,skips,p?start_clear:NULL,p);')
        self.assertLess(plan.index('start=graph_point(&g,grid,start_from.cx,start_from.cy,start_from.point);'), after)
        self.assertLess(after, plan.index('kind=AW_RoutePlan(&g,feet,start,goal,route,points,plan);'))
        self.assertIn('for(k=0;start<0 && k<no_start_count;k++)', plan)
        self.assertIn('"no other grid point is walked to straight from the player\'s place (%d found blocked from "\n'
                      '                  "here)"', plan)
        # the rule: the nearest point not found blocked that the walk climbs to straight, the box asked
        rules = uncommented(code('aw_pathfind_rules.c'))
        rule = function(rules, 'int AW_RouteStartAfter(')
        self.assertIn('if(!g->ok[i] || skipped(i,skip,skips) || !climbable(at,g->at[i]))continue;', rule)
        self.assertIn('for(i=0;clear && i<n;i++)if(clear(g->at[near_[i]],ctx))return near_[i];', rule)
        self.assertIn('return h*h*z*z<=(x*x+y*y)*(1-z*z);', function(rules, 'static int climbable('))
        # the slope is the walk's own: quakedef.h's walkable ground
        walkable = re.search(r'#define AW_WALKABLE_Z ([0-9.]+)f', code('quakedef.h')).group(1)
        self.assertIn('#define AW_PF_WALKABLE_Z %sf' % walkable, code('aw_pathfind.h'))


class OneLineEachEnd(unittest.TestCase):
    def test_the_done_line_ends_with_the_route(self):
        glue = uncommented(code('aw_interact.c'))
        finish = function(glue, 'static void finish(const char *outcome,const char *detail){')
        # (MSQ-ASSISTED-LANE-75, since 30faf5331: a dbg goto route whose earlier point teleported says so, its kind)
        self.assertIn('say("%s: done: %s: %s %s; at %s; %s; route %s",verb(),outcome,ix.label,detail,place,\n'
                      '             rt.r.points && rt.teleported?"teleport-assisted":run_kind(),route);', finish)
        self.assertIn('AW_PathfindFree();', finish)
        words = function(glue, 'static void route_words(char *out,int size){')
        for kind in ('"teleport"', '"teleport fallback (%s%s)"', '"none"',
                     '"grid, %d of %d points walked, %d seam%s, %d side step%s, %d time%s round"', '"straight%s%s%s"'):
            self.assertIn(kind, words, kind)
        self.assertIn('return ix.teleported?"teleport-assisted":ix.fly_debug?"debug-assisted (dbg levitate)":\n'
                      '           ix.route==IX_RK_GRID || ix.grid_used || ix.roads?"waypoint-assisted":"full gameplay";', glue)
        # the route's own lines name each point and the cell border
        route = function(glue, 'static void route_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('"%s: point %d of %d (%s%s) at local %ld %ld %ld"', route)
        self.assertIn('s->seam?", over the cell border":""', route)


class OverTheMapBorders(unittest.TestCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: before, a target placed outdoors on another map ended a walk ("a walk does
    not go through doors") and auto teleported at once, and a walk that the engine's handoff took over a map border
    ended "interrupted: the scene changed": every road leg of the main quest's macros was a teleport. Now the walk goes
    on over the border as a player's does (the handoff loads the next map, his place kept), its route planned again
    there, a long way one window of 4 by 4 cells at a time; only tp and auto ever teleport."""

    def test_a_target_on_another_map_is_walked_to(self):
        glue = uncommented(code('aw_interact.c'))
        keys = function(glue, 'static void keys_frame(edict_t *p){')
        self.assertIn('ix.cross=!ix.map[0] && outdoors();', keys)
        # a walk in the assisted lane asks auto's way (MSQ-ASSISTED-LANE-75: tests/test_lane.py)
        self.assertIn('way=AW_InteractFarWay(falls_back()?AW_IX_AUTO:ix.how,!ix.map[0],ix.cross);', keys)
        self.assertIn('if(way==AW_IX_FAR_WALK){far_start(p);return;}', keys)
        # the teleport only where the way is the teleport (tp, or auto where no walk goes)
        far_tp = keys[keys.index('if(way==AW_IX_FAR_TP){'):keys.index('fail("not reached","is in another scene')]
        self.assertIn('to_teleport();return;}', far_tp)
        rules = uncommented(code('aw_interact_rules.c'))
        way = function(rules, 'int AW_InteractFarWay(int how,int exterior,int outdoors){')
        self.assertIn('if(how==AW_IX_TP)return AW_IX_FAR_TP;', way)
        self.assertIn('return how==AW_IX_AUTO?AW_IX_FAR_TP:AW_IX_FAR_FAIL;', way)

    def test_the_walk_goes_on_over_the_border(self):
        glue = uncommented(code('aw_interact.c'))
        # every walking stage hands a scene change to CROSS before it would end the run as interrupted
        for head in ('static void route_frame(edict_t *p,usercmd_t *cmd){',
                     'static void walk_frame(edict_t *p,usercmd_t *cmd){',
                     'static void far_frame(edict_t *p,usercmd_t *cmd){',
                     'static void local_frame(edict_t *p,usercmd_t *cmd){'):
            stage = function(glue, head)
            self.assertIn('if(cross_now())return;', stage, head)
            self.assertLess(stage.index('if(cross_now())return;'), stage.index('fail("interrupted"'), head)
            # GOTO-BORDER-MOVE-UNMEASURED-77: the scene change is handed on before this stage's track() would keep the
            # global place, so on a run's first walking frame track() has kept none yet
            self.assertLess(stage.index('if(cross_now())return;'), stage.index('track(p);'), head)
        # GOTO-BORDER-MOVE-UNMEASURED-77: so the place is kept from the run's first frame, where the run may cross (r005
        # point 64, begun at the seyda / vf0930 border: "stands -1 from where he stood", the handoff read as a jump)
        keys = function(glue, 'static void keys_frame(edict_t *p){')
        keep = 'if(ix.cross && AW_WorldToSource(sv.name,p->v.origin,ix.last_global))ix.global_ok=1;'
        self.assertIn(keep, keys)
        self.assertLess(keys.index('ix.cross=!ix.map[0] && outdoors();'), keys.index(keep))
        self.assertIn('far_start(p);', keys)
        for start in ('far_start(p);', 'plan_route(p);', 'start_walk(p)', 'fly_keys(p,is_here);'):
            if start in keys:
                self.assertLess(keys.index(keep), keys.index(start), start)
        # each run starts with none kept (a stale place of an earlier run is never measured against)
        self.assertIn('memset(&ix,0,sizeof(ix));', glue)
        cross_now = function(glue, 'static int cross_now(void){')
        self.assertIn('if(!ix.cross || AW_PlayerDead())return 0;', cross_now)
        self.assertIn('stage(IX_CROSS);', cross_now)
        cross = function(glue, 'static void cross_frame(edict_t *p,usercmd_t *cmd){')
        # no keys while the next map loads; the handoff told from a room, a jump and a refused handoff
        self.assertIn('cmd->forwardmove=cmd->sidemove=cmd->upmove=0;', cross)
        self.assertIn('verdict=AW_InteractCrossVerdict(where==1,moved);', cross)
        self.assertIn('if(verdict==AW_IX_CROSS_ROOM){', cross)
        self.assertIn('if(verdict==AW_IX_CROSS_AWAY){', cross)
        # an unmeasured move ends the run as no handoff (unmeasured is never a pass) and says what was not measured
        unmeasured = 'if(verdict==AW_IX_CROSS_AWAY && moved<0){'
        self.assertIn(unmeasured, cross)
        self.assertLess(cross.index(unmeasured), cross.index('if(verdict==AW_IX_CROSS_AWAY){'))
        self.assertIn('his place before the map border was not recorded', flat(cross))
        self.assertIn('the map border\'s handoff from %s did not happen', flat(cross))
        self.assertIn('"%s: map border: %s to %s by the engine\'s handoff, the player\'s place kept', flat(cross))
        self.assertTrue(cross.rstrip().endswith('stage(IX_KEYS);\n}'))
        self.assertNotIn('to_teleport(', cross)
        rules = uncommented(code('aw_interact_rules.c'))
        verdict = function(rules, 'int AW_InteractCrossVerdict(int outdoors,float moved){')
        self.assertIn('if(!(moved>=0) || moved>AW_IX_CROSS_MOVED)return AW_IX_CROSS_AWAY;', verdict)

    def test_the_far_walk_is_the_forward_key_and_auto_alone_teleports(self):
        glue = uncommented(code('aw_interact.c'))
        far = function(glue, 'static void far_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('face_way(p,at);\n    cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;\n'
                      '    if(ix.path)steer(p,at,distance,cmd);', far)
        self.assertEqual(far.count('to_teleport('), 1)
        # auto's teleport (and a walk's in the assisted lane, MSQ-ASSISTED-LANE-75: tests/test_lane.py)
        auto = far[far.index('if(falls_back()){'):]
        self.assertLess(auto.index('to_teleport('), auto.index('}'))
        self.assertIn('if(verdict==AW_IX_STALLED && stall_next(p,at,what))return;', far)
        start = function(glue, 'static void far_start(edict_t *p){')
        self.assertNotIn('to_teleport(', start)
        self.assertIn('if(ix.path)plan_route(p);', start)

    def test_a_long_way_is_planned_a_window_at_a_time(self):
        glue = uncommented(code('aw_interact.c'))
        plan = function(glue, 'static void plan_route(edict_t *p){')
        self.assertIn('(cut=AW_RouteWindowGoal(from,global,win))!=0', plan)
        # a plan again only when the last one brought it nearer, at most IX_PLANS_MAX: never round in a circle
        self.assertIn('(left>ix.plan_left-IX_PLAN_GAIN || ix.plans>=IX_PLANS_MAX)', plan)
        # toward another map no grid route is no end: the straight walk goes on (no teleport, no failure there)
        far_none = plan[plan.index('if(kind==AW_PF_ROUTE_NONE && (ix.far || cut || plan.no_grid)){'):
                        plan.index('if(kind==AW_PF_ROUTE_NONE){')]
        self.assertNotIn('to_teleport(', far_none)
        self.assertNotIn('fail(', far_none)
        leg = function(glue, 'static void last_leg(edict_t *p){')
        self.assertIn('if(ix.far || ix.window){next_plan(p);return;}', leg)
        self.assertIn('stage(IX_KEYS);', function(glue, 'static void next_plan(edict_t *p){'))

    def test_the_done_line_names_the_borders_walked_over(self):
        glue = uncommented(code('aw_interact.c'))
        words = function(glue, 'static void route_words(char *out,int size){')
        self.assertIn('", %d map border%s walked over (%s)"', words)
        self.assertIn('ix.all_points,ix.all_legs,ix.all_seams', words)
        self.assertIn('"walking toward its map","at the map border, the next map loading"', flat(glue))
        self.assertIn('case IX_FAR:far_frame(p,cmd);break;', glue)
        self.assertIn('case IX_CROSS:cross_frame(p,cmd);break;', glue)


class CostsNothingWhileOff(unittest.TestCase):
    def test_only_a_running_path_run_calls_it(self):
        callers = {}
        for path in SRC.glob('*.c'):
            text = uncommented(path.read_text(encoding='latin-1'))
            if path.name in ('aw_pathfind.c', 'aw_pathfind_rules.c'):
                continue
            # AW_PathfindBlockerName is the walk's words for an entity number (it reads the edicts, plans and holds
            # nothing); the body search of aw_fight.c names what blocks it with those words (since v0.0.76)
            # AW_PathfindLedge looks at one place with the plans' own probe (it plans and holds nothing); the fight asks
            # it before it holds a step (DBG-NPCATTACK-STRAIGHT-LINE-APPROACH-78, since v0.0.79)
            if re.search(r'\bAW_(Pathfind|Route)[A-Za-z]*\(', re.sub(r'\bAW_Pathfind(BlockerName|Ledge)\(', '', text)):
                callers[path.name] = 1
        # aw_fightway.c: a fighter's way over its room's grid (ARCHER-WAITS-UNDER-PLAYER-79, since v0.0.79), the table's
        # and the search's own functions only, none of a path run's; the fight comes to it in one place, behind its switch
        self.assertEqual(sorted(callers), ['aw_fightway.c', 'aw_interact.c'])
        way = uncommented(code('aw_fightway.c'))
        self.assertNotRegex(way, r'\bAW_Pathfind[A-Za-z]*\(')
        combat = uncommented(code('aw_combat.c'))
        self.assertEqual(len(re.findall(r'\bAW_FightWay\(', combat)), 1)
        asks = function(combat, 'static int way_goal(slot_t *s,edict_t *p,float dz,int lost,int goal[3]) {')
        self.assertLess(asks.index('if(!ways_on || s->ready)return 0;'), asks.index('AW_FightWay('))
        floor = function(uncommented(code('aw_pathfind.c')),
                         'int AW_PathfindLedge(edict_t *p,float x,float y,float *z){')
        for word in ('static', 'lr_who', 'lr->', 'Hunk_', 'Z_Malloc'):
            self.assertNotIn(word, floor, word)
        self.assertNotRegex(floor, r'\blr_io\b')   # a table of its own, never the running plan's
        namer = function(uncommented(code('aw_pathfind.c')), 'void AW_PathfindBlockerName(int blocker,char *out,int size){')
        for word in ('static', 'AW_LocalWalk', 'lr_io', 'Hunk_', 'Z_Malloc'):
            self.assertNotIn(word, namer, word)
        engine = uncommented(code('aw_pathfind.c'))
        # no command, no setting, no hook of its own; memory only while a path run plans and walks
        for word in ('Cmd_AddCommand', 'Cvar_RegisterVariable', 'AW_ResetRegister', 'Hunk_', 'Z_Malloc'):
            self.assertNotIn(word, engine, word)
        # the only arrays of its own: the table's name, the look ahead's last places of 8 people, the links a run
        # left out (8, DBG-GOTO-SEYDA-GRID-LINK-SOUTH-75) and the first points it found blocked from the player's place
        # (4, INTERACT-WALK-BLOCKED-BY-WANDERER-75): 8 bytes each
        self.assertEqual(re.findall(r'^static [^(\n]*\[', engine, flags=re.M),
                         ['static const char grids_path[', 'static struct {int num;float at[2];double t;} seen[',
                          'static struct {unsigned char exterior;short acx,acy,bcx,bcy;unsigned short a,b;} left_out[',
                          'static struct {unsigned char exterior;short cx,cy;unsigned short point;} no_start['])
        self.assertIn('#define AW_PF_LEFT_OUT_MAX 8', code('aw_pathfind.h'))
        self.assertIn('#define AW_PF_NO_START_MAX 4\n', code('aw_pathfind.h'))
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
        self.assertIn('aw_pathfind.c aw_localroute.c aw_body.c', makefile)
        for name in ('engine/aga/src/aw_pathfind.c', 'engine/aga/src/aw_pathfind.h', 'engine/aga/src/aw_pathfind_rules.c',
                     'engine/aga/src/aw_body.c', 'tests/aga_pathfind_test.c', 'tests/test_pathfind_route.py'):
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
        for words in ('`dbg goto ID [N] [walk|run|tp|auto|fly] [path]`', '`path`', '`no route`', '`waypoint-assisted`',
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
