# SPDX-License-Identifier: GPL-3.0-only
"""dbg goto and dbg interact (DBG-INTERACT-ROUTES-73, DBGSCRIPT-GOTO-NPC-INTERACT-73): a test macro reaches one placed
person, creature or object and uses it the way a player does, and reads the result or the named failure from one done
line (engine/aga/src/aw_interact.h).

Natively (tests/aga_goto_test.c, aw_interact_rules.c alone): the words, a reference found in the id table across its
read blocks and in either form, the aim point (a person's upper chest, an object's middle), the view's angles, the
straight walk's verdicts, and what a use changed in the order it is told. Here, the engine's half: the walk holds only
the player's own keys (the forward move and Shift) and turns the view; the teleport is dbg tp id's, awaited by its own
run; the use is the activate key's own command, run only once the frame's focus is the target; every end is one line
with the place and the run's kind; the lines print with the debug text off; the hook costs one pointer test a frame
while nothing runs; New Game stops a run; the debug help rows, the generated page, the automation docs and the build
and release lists carry it."""
import os
import re
import shutil
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
REASONS = ('missing reference', 'not reached', 'no route', 'blocked', 'out of reach', 'refused', 'interrupted',
           'nothing happened', 'obstructed')


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_words_reference_aim_walk_and_changes(self):
        native.NativeSourceTests().compile_run(
            'aga_goto_test.c', [SRC / 'aw_interact_rules.c', SRC / 'aw_listbox_rules.c', SRC / 'mathlib.c',
                                SRC / 'aw_pathfind_rules.c', SRC / 'aw_move_rules.c',
                                # PLAYTHROUGH-HEALTH-CHECK-REST-77: dbg autorest's rules and the rest's hours beside the
                                # walk's hold (aga_goto_test.c fightback_recovery_checks)
                                SRC / 'aw_fight_rules.c', SRC / 'aw_combat_rules.c', SRC / 'aw_rest_rules.c'],
            cflags=UBSAN)


class PlayersOwnWay(unittest.TestCase):
    """Only what a player's keys and mouse do; the teleport only by dbg tp id, said so."""

    def test_the_walk_is_the_forward_key_and_the_view(self):
        glue = uncommented(code('aw_interact.c'))
        walk = function(glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('cmd->forwardmove=cl_forwardspeed.value*(ix.run_held?cl_movespeedkey.value:1);cmd->sidemove=0;',
                      walk)
        self.assertIn('cl.viewangles[1]=(float)(Q_atan2(', walk)
        # run is the player's own Shift (+speed), let go at every end; never the saved always-run setting
        self.assertEqual(glue.count('Cbuf_AddText("+speed\\n");'), 1)
        self.assertIn('static void stop_run_key(void){if(ix.run_held){Cbuf_AddText("-speed\\n");ix.run_held=0;}}', glue)
        self.assertIn('stop_run_key();', function(glue, 'static void finish(const char *outcome,const char *detail){'))
        self.assertNotIn('aw_move_force_run', glue)
        # nothing moves the player but his keys and dbg tp id: no origin written, no noclip, no notarget, no game state
        for word in ('MOVETYPE_NOCLIP', 'FL_NOTARGET', 'noclip', 'notarget', 'movetype', 'SV_LinkEdict', 'v.origin[0]=',
                     'v.origin[1]=', 'v.origin[2]=', 'v.velocity', 'SetJournalIndex', 'AW_InvAdd', 'AW_StateSet',
                     'AW_ObjectDisable(', 'aw_godmode', 'AW_TpBeingGo', 'AW_SceneLoadRoom', 'AW_MapTeleportAt'):
            self.assertNotIn(word, glue, word)

    def test_the_teleport_is_dbg_tp_id_awaited_by_its_own_run(self):
        glue = uncommented(code('aw_interact.c'))
        tp = function(glue, 'static void to_teleport(void){')
        # a record's: dbg tp id (MSQ-ASSISTED-LANE-75: a point's dbg tp X Y Z comes first in it since 30faf5331, its
        # own count, tests/test_lane.py; this pin judged the first Cbuf_AddText, now the record's)
        record = tp[tp.index('if(strchr(ix.id,\'"\')){'):]
        self.assertLess(record.index('AW_TpIdBusy(&ix.tp_runs);'), record.index('Cbuf_AddText(line);'))
        self.assertIn('"aw_tp_id \\"%s\\" %ld\\n",ix.id,ix.copy', record)
        self.assertIn('ix.teleported=1;', record)
        wait = function(glue, 'static void tp_frame(edict_t *p){')
        self.assertIn('if(runs==ix.tp_runs || busy || AW_SceneStarting() || cls.signon!=SIGNONS){', wait)
        # the two teleports (a record's, a point's) are the only places that set it, both in to_teleport
        self.assertEqual(glue.count('ix.teleported=1;'), 2)
        self.assertEqual(tp.count('ix.teleported=1;'), 2)
        self.assertIn('return ix.teleported?"teleport-assisted":ix.fly_debug?"debug-assisted (dbg levitate)":\n'
                      '           ix.route==IX_RK_GRID || ix.grid_used || ix.roads?"waypoint-assisted":"full gameplay";', glue)
        # dbg tp id counts every run before anything else, and is on its way only while its arrival is wanted
        tpid = uncommented(code('aw_tpplaces.c'))
        command = function(tpid, 'static void tp_id_command(void){')
        self.assertTrue(command.split('\n')[3].strip() == 'tpid_runs++;', command[:300])
        self.assertIn('int AW_TpIdBusy(unsigned long *runs){\n    if(runs)*runs=tpid_runs;\n'
                      '    return tpid.active && tpid.stage==TPID_GOING && want.active;\n}', tpid)
        self.assertEqual(tpid.count('tpid_runs++;'), 1)

    def test_the_flight_is_his_own_levitate_the_view_and_the_forward_key(self):
        # LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: fly moves the player only by his own Levitate: refused unless the move
        # itself would fly him (aw_move.c levitating: a Levitate effect, levitation allowed by the scripts, not
        # paralysed), then the view turned and tilted to the leg's point and the forward key held; the Levitate ending
        # in the air ends the run; a flight on dbg levitate's own effect is marked, never "full gameplay"
        glue = uncommented(code('aw_interact.c'))
        keys = function(glue, 'static void fly_keys(edict_t *p,int is_here){')
        # DBG-INTERACT-FIND-LADDER-75: only his own Levitate, when the script allows one, comes before the refusal
        # (PLAYTHROUGH-HEALTH-CHECK-REST-77 round 3: the flight asked before its Levitate is cast, fb_sets_out)
        self.assertRegex(keys, r'if\(!AW_MoveLevitating\(&speed,&why\)\)\{\n        if\(!fb_sets_out\("the flight"\)\)'
                               r'return; *\n        if\(magic_on\(p,MG_FLY\)\)return; *\n'
                               r'        fail\("refused","the player is not levitating: %s;')
        self.assertIn('ix.fly_debug=AW_MoveDebugLevitate();', keys)
        self.assertNotIn('to_teleport', keys)
        fly = function(glue, 'static void fly_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('AW_InteractView(eye,to,&yaw,&pitch);\n    fly_view(pitch,yaw);\n'
                      '    cmd->forwardmove=cl_forwardspeed.value;cmd->sidemove=0;cmd->upmove=0;\n}', fly)
        self.assertIn('V_StopPitchDrift();cl.viewangles[0]=tilt;cl.viewangles[1]=yaw;cl.viewangles[2]=0;',
                      function(glue, 'static void fly_view(float tilt,float yaw){'))
        # the Levitate ending in the air ends the run before any key: by name (MSQ-ASSISTED-LANE-75: or, in the
        # assisted lane alone, the teleport first, fly_falls_back; up to 30faf5331 the fail came right after the test)
        ended = fly[fly.index('if(!AW_MoveLevitating(&ix.fly_speed,&why)){'):]
        self.assertLess(ended.index('if(fly_falls_back(how))return;'), ended.index('fail("interrupted","the Levitate '
                                                                                   'ended in the air'))
        self.assertLess(ended.index('fail("interrupted","the Levitate ended in the air'),
                        ended.index('cmd->forwardmove=cl_forwardspeed.value;'))
        self.assertIn('if(AW_MoveDebugLevitate())ix.fly_debug=1;', fly)
        self.assertIn('verdict=AW_InteractJudge(&ix.walk,distance,-1,1,realtime,AW_IX_FLY_SECONDS);', fly)
        # GOTO-POINT-COUNTED-WHILE-BLOCKED-75: the leg's reach counts a frame at most a tenth of a second (unbounded up
        # to v0.0.75-dev12); a frame's flight past a point is judged by its own segment, the eye a frame ago to now
        self.assertLess(fly.index('VectorCopy(ix.fly_last,prev);'), fly.index('VectorCopy(eye,ix.fly_last);'))
        self.assertIn('if(!last && AW_InteractFlyLegPassed(ix.fly_k,ix.fly_leg,ix.fly_from_z+(eye[2]-p->v.origin[2]),'
                      'prev,eye,to,reach)){', fly)
        self.assertIn('|| distance<=reach ||\n'
                      '                AW_InteractFlySegmentNear(prev,eye,to)<=AW_IX_FLY_REACH_MIN)){', fly)
        self.assertNotIn('AW_InteractFlyLegFlown(', fly)
        rules = uncommented(code('aw_interact_rules.c'))
        self.assertIn('if(!(frame<=AW_IX_FLY_REACH_FRAME_MAX))frame=AW_IX_FLY_REACH_FRAME_MAX;',
                      function(rules, 'float AW_InteractFlyLegReach(float speed,float frame){'))
        self.assertIn('#define AW_IX_FLY_REACH_FRAME_MAX 0.1f', code('aw_interact.h'))
        plan = function(glue, 'static void fly_plan_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('cmd->forwardmove=cmd->sidemove=cmd->upmove=0;', plan)
        self.assertIn('if(!(n=AW_InteractFlyRoute(eye,goal,stop,ix.fly_k,legs))){', plan)
        self.assertIn('if(!AW_InteractFlyTilt(from,legs[i])){', plan)
        self.assertIn('if((what=box_blocker(p,from,end,&short_by))!=NULL){', plan)
        # the route's trace is the player's own box, the people and creatures left out (they move)
        self.assertIn('t=SV_Move(a,p->v.mins,p->v.maxs,b,MOVE_NOMONSTERS,p);',
                      function(glue, 'static const char *box_blocker(edict_t *p,const float *from,const float *to,'
                                     'float *short_by){'))
        # the keys stage hands a flight to fly_keys before the walk; no Shift, no up key, no fly cheat
        stage = function(glue, 'static void keys_frame(edict_t *p){')
        self.assertLess(stage.index('if(ix.how==AW_IX_FLY){fly_keys(p,is_here);return;}'), stage.index('start_walk('))
        for word in ('aw_fly', 'dbg_lev', 'AW_LevitateSet', 'aw_levitate', '+moveup', 'cmd->upmove=cl_'):
            self.assertNotIn(word, glue, word)
        # the move's own test: the same function the flight in aw_move.c air runs
        move = uncommented(code('aw_move.c'))
        own = function(move, 'int AW_MoveLevitating(float *speed,const char **why) {')
        self.assertIn('if(levitating(p)){', own)
        self.assertIn('*speed=AW_MoveCurrentSpeed(&settings,&in,1,0)*AW_MOVE_UNIT_SCALE;', own)
        self.assertIn('int AW_MoveDebugLevitate(void) {return dbg_lev.on;}', move)
        self.assertIn('if(levitating(p)){', function(move, 'static int air(float forwardmove,float sidemove,int onground) {'))

    def test_the_use_is_the_activate_keys_command_once_the_focus_is_it(self):
        glue = uncommented(code('aw_interact.c'))
        face = function(glue, 'static void face_frame(edict_t *p){')
        # the use key's own command, in one place (press_use); the face presses it once the focus is the target
        self.assertEqual(glue.count('Cbuf_AddText("+aw_use\\n-aw_use\\n");'), 1)
        self.assertIn('static void press_use(void){Cbuf_AddText("+aw_use\\n-aw_use\\n");}', glue)
        use = face.index('press_use();')
        # the frame's focus first: a being by the use key's own actor pick, a door and an object by the reference the
        # focus holds. Since DBG-INTERACT-FIND-LADDER-75 that reading is its own function (focus_on_target), which the
        # face calls before the use and the use key's send check calls again when the key's command runs
        look = function(glue, 'static int focus_on_target(edict_t *p,const char **name_out,unsigned *opening_out){')
        for check in ('focus=AW_SceneFocusKind();', 'actor=focus==AW_FOCUS_ACTOR?AW_ActivateActor(p,cl.viewangles):NULL;',
                      'if(focus==AW_FOCUS_DOOR)AW_SceneAimedLoadDoor(&aimed,NULL,NULL,0);',
                      'else if(focus==AW_FOCUS_HINGED)AW_HingedDoorAimed(&aimed,NULL,NULL,0,NULL,NULL,NULL);',
                      'aimed=AW_PlacedAimReference();'):
            self.assertIn(check, look)
        for check in ('focus=focus_on_target(p,&name,&opening);', 'if(focus>=0){', 'look(&ix.before);'):
            self.assertLess(face.index(check), use, check)
        self.assertLess(face.index('focus=focus_on_target(p,&name,&opening);'), face.index('if(focus>=0){'))
        # the view rests on it a few frames first, so the focus is worked out from it; the keys are the game's
        self.assertLess(face.index('if(++ix.frames<IX_FACE_FRAMES || realtime<ix.stage_at+IX_FACE_SECONDS)return;'), use)
        self.assertLess(face.index('if(!game_has_keys()){'), use)
        # the focused placed row's reference, read where the aim sets it
        inventory = uncommented(code('aw_inventory.c'))
        self.assertIn('unsigned AW_PlacedAimReference(void){\n    return aim_is_placed && placed_best>=0 && '
                      'placed_best<focus_count?focus_rows[placed_best].reference:0;\n}', inventory)
        # an object is aimed at its middle, a person at the upper chest (three quarters of its drawn height) and a
        # creature at its drawn body's middle: the one aim point of the automated aims (AIM-LEVEL-WALK-CENTRE-MASS-74,
        # tests/test_aimpoint.py)
        self.assertIn('AW_AimPointOf(e,&ix.aimed);VectorCopy(ix.aimed.point,ix.aim);', glue)
        self.assertIn('#define AW_AIMPOINT_PERSON_SHARE 0.75f', code('aw_aimpoint.h'))

    def test_the_watch_after_the_use_counts_the_games_time(self):
        # INTERACT-DOOR-WINDOW-LONG-FRAME-74: one 4.3 s frame in the use's frame spent the clock's 4 s watch before
        # the door's load started, and the run said nothing happened; the watch now adds each frame's time, at most
        # AW_IX_FRAME_CAP, from the use on, and starts again over a load
        glue = uncommented(code('aw_interact.c'))
        used = function(glue, 'static void used_frame(edict_t *p,usercmd_t *cmd){')
        count = used.index('ix.watched+=AW_InteractWatchStep(realtime-ix.watch_last);ix.watch_last=realtime;'
                           'ix.frames++;')
        self.assertLess(count, used.index('if(host_framecount<ix.used_frame+2)return;'))
        self.assertIn('if(now.loading){ix.stage_at=realtime;ix.watched=0;ix.frames=0;return;}', used)
        self.assertIn('(!ix.first_change && ix.watched>=AW_IX_WATCH_SECONDS);', used)
        self.assertNotIn('realtime>=ix.stage_at+AW_IX_WATCH_SECONDS', used)
        face = function(glue, 'static void face_frame(edict_t *p){')
        self.assertIn('stage(IX_USED);\n    ix.watched=0;ix.watch_last=realtime;', face)
        self.assertIn('#define AW_IX_FRAME_CAP 0.1\n', code('aw_interact.h'))
        # the host's own longest step is the same tenth of a second
        self.assertIn('if (host_frametime > 0.1)\n            host_frametime = 0.1;', code('host.c'))

    def test_a_used_hinged_door_is_read_by_its_leaf_and_never_by_its_open_flag(self):
        # DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: the open flag is up from the press on (aw_hinged_door.c use_door), so a leaf
        # held against the player was told "door opened" and VERIFIED. The behaviour runs on the real glue:
        # tests/test_fightback_glue.py; the rule: tests/aga_goto_test.c
        glue = uncommented(code('aw_interact.c'))
        look = function(glue, 'static void look(aw_ix_seen_t *s){')
        self.assertIn('AW_HingedDoorPose((unsigned)ix.reference,&amount,&dir,&s->held)', look)
        self.assertIn('s->door=AW_InteractLeaf(amount,dir);', look)
        self.assertNotIn('aw_door_open(', glue)
        used = function(glue, 'static void used_frame(edict_t *p,usercmd_t *cmd){')
        self.assertLess(used.index('ix.bits|=AW_InteractChanges('), used.index('if(leaf_wait(p,cmd,&now))return;'))
        self.assertLess(used.index('if(leaf_wait(p,cmd,&now))return;'), used.index('ix.first_change=ix.leaf_at?'))
        self.assertIn('fail("obstructed","turned to %d of 90 degrees and is held there by %s', used)
        wait = function(glue, 'static int leaf_wait(edict_t *p,usercmd_t *cmd,const aw_ix_seen_t *now){')
        self.assertIn('cmd->forwardmove=-walk_speed();', wait)     # the player's own back key, as door_frame's
        self.assertIn('!AW_FightEdgeAhead(p,-Q_CosRad(yaw),-Q_SinRad(yaw),AW_IX_LEAF_REACH)', wait)
        self.assertNotIn('press_use', wait)                       # a second use would turn the leaf back
        face = function(glue, 'static void face_frame(edict_t *p){')
        self.assertLess(face.index('ix.leaf_at=0;ix.leaf_backed=0;'), face.index('stage(IX_USED);'))

    def test_an_object_measured_by_the_focuss_own_box_first(self):
        """INTERACT-AIMS-UNMEASURED-PLACED-POINT-74, BAR-FLAP-MELDOR-NO-FOCUS-74: an object is measured by the box the use
        key's focus itself tests (a named activator's in a room as outdoors, an exterior container's), then its room
        placement, then its drawn model; aimed at that box's point nearest the eye as the player moves (a small object's
        middle); its placed point only with none, said why. A focused placed row (a sign board) is named in the words.
        Before, nothing outdoors was measured and a room's mover by the cube its room grows round its hinge."""
        glue = uncommented(code('aw_interact.c'))
        measure = function(glue, 'static int measure(const float *point){')
        self.assertLess(measure.index('AW_PlacedBoxRef((unsigned)ix.reference,'), measure.index('measure_by(0,'))
        self.assertLess(measure.index('measure_by(0,'), measure.index('measure_by(1,'))
        self.assertIn('AW_PlacedBoxRef((unsigned)other,', measure)     # the other form of an expansion's reference
        aim = function(glue, 'static int aim_now(void){')
        self.assertIn('if(!(ix.measured=measure(local)))VectorCopy(local,ix.aim);', aim)
        self.assertIn('if(ix.measured && !ix.aim_try)box_aim();', aim)
        self.assertIn('in=AW_BoxAim(eye,ix.box_centre,', function(glue, 'static void box_aim(void){'))
        self.assertIn('no box of it in this scene', function(glue, 'static void to_face(edict_t *p,const char *how){'))
        # the face's reading of the focus (focus_on_target since DBG-INTERACT-FIND-LADDER-75, called by face_frame)
        look = function(glue, 'static int focus_on_target(edict_t *p,const char **name_out,unsigned *opening_out){')
        self.assertLess(look.index('if((!name || !*name) && focus==AW_FOCUS_THING)name=AW_PlacedAimName();'),
                        look.index('if(ix.being){'))
        self.assertIn('focus=focus_on_target(p,&name,&opening);', function(glue, 'static void face_frame(edict_t *p){'))
        # the box the focus tests (placed_target: a named activator's board, an exterior container's box), in the
        # running map's units, a room's shift added as placed_target adds it
        inventory = uncommented(code('aw_inventory.c'))
        box = function(inventory, 'int AW_PlacedBoxRef(unsigned reference,float centre[3],float axis[3][3]){')
        self.assertIn("b=row->kind=='N'?row->value:row->kind=='C' && focus_outdoor?row->box:-1;", box)
        self.assertIn('if(focus_outdoor)shift[0]=shift[1]=shift[2]=0;else AW_MwscriptRoomShift(shift);', box)
        self.assertIn('centre[k]=row->at[k]+shift[k];VectorCopy(focus_board_axis[b][k],axis[k]);', box)
        target = function(inventory, 'static int placed_target(void){')
        for test in ("if(row->kind=='N'){", 'focus_board_ray(focus_board_axis[row->value],at,eye,f)',
                     "if(row->kind=='C' && row->box>=0 && row->box<focus_boards){",
                     'focus_board_ray(focus_board_axis[row->box],at,eye,f)'):
            self.assertIn(test, target)
        # dbg tp id the same: the focus's own box, its room placement, its drawn model; the name of a focused row
        tpid = uncommented(code('aw_tpplaces.c'))
        boxed = function(tpid, 'static int measure_box(const char *map,unsigned long reference,const float *point,'
                               'tpid_box_t *box){')
        self.assertLess(boxed.index('AW_PlacedBoxRef('), boxed.index('measure_rays(0,'))
        self.assertLess(boxed.index('measure_rays(0,'), boxed.index('measure_rays(1,'))
        self.assertNotIn('!map[0]', boxed)                              # outdoors too
        self.assertIn('if((!name || !*name) && tpid.focus==AW_FOCUS_THING)name=AW_PlacedAimName();', tpid)

    def test_a_load_door_measured_by_its_use_box(self):
        """INTERACT-AIMS-UNMEASURED-PLACED-POINT-74: a load door is measured by its door bank row's box, the box the use
        key tests for it (aw_scene.c door_hit), after the focus's own boxes and before the room and drawn shapes; the
        words name it. Before, a load door was aimed at its placed point: outside Andrano Ancestral Tomb (map seyda,
        cell -1,-9, reference 148757) the doorway held the walk 42 from that point, the reach less its margin being 40,
        and auto gave way to the teleport although the use key took the door 50 from it (the v0.0.74-dev5 tomb walk,
        runs 3 to 7). The row's box itself: tests/aga_scene_test.c."""
        glue = uncommented(code('aw_interact.c'))
        measure = function(glue, 'static int measure(const float *point){')
        door = measure.index('AW_SceneLoadDoorBox((unsigned)ix.reference,lo,hi)')
        self.assertLess(measure.index('AW_PlacedBoxRef((unsigned)ix.reference,'), door)
        self.assertLess(door, measure.index('measure_by(0,'))
        self.assertIn('AW_SceneLoadDoorBox((unsigned)other,lo,hi)', measure)   # an expansion's other reference form
        self.assertIn('ix.box_from=IX_BOX_DOOR;', measure)
        # DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: a hinged door's leaf is an oriented box of its own as well
        self.assertIn('if(ix.box_from!=IX_BOX_FOCUS && ix.box_from!=IX_BOX_LEAF)AW_BoxFromBounds(lo,hi,ix.box_centre,'
                      'ix.box_axis);', measure)
        self.assertIn('enum {IX_BOX_NONE,IX_BOX_FOCUS,IX_BOX_ROOM,IX_BOX_PLACED,IX_BOX_DOOR,IX_BOX_MAP,IX_BOX_LEAF,'
                      'IX_BOX_KINDS};', glue)
        self.assertIn('"its load door\'s use box"', glue)
        self.assertIn('box_words[ix.box_from<IX_BOX_KINDS?ix.box_from:IX_BOX_NONE]', glue)
        self.assertNotIn('box_words[ix.box_from&3]', glue)
        self.assertIn('"load door\'s use box, a room placement or a drawn model)"',
                      function(glue, 'static void to_face(edict_t *p,const char *how){'))
        self.assertIn('int AW_SceneLoadDoorBox(unsigned reference,float lo[3],float hi[3]);', code('aw_security.h'))
        scene = uncommented(code('aw_scene.c'))
        box = function(scene, 'int AW_SceneLoadDoorBox(unsigned reference,float lo[3],float hi[3]) {')
        for check in ('read_links_for(door_scene());door_shift(shift);',
                      'if(links[i].reference!=reference || !links[i].bounds || strcmp(door_scene(),links[i].source) ||',
                      'door_off(&links[i]))continue;',
                      'VectorAdd(links[i].mins,shift,lo);VectorAdd(links[i].maxs,shift,hi);'):
            self.assertIn(check, box)

    def test_the_engines_fpu_safe_trig_only(self):
        for name in ('aw_interact_rules.c', 'aw_interact.c'):
            self.assertNotRegex(uncommented(code(name)), r'[^_A-Za-z](sin|cos|tan|atan|atan2|pow|exp)\(', name)


class OrbitRoundIt(unittest.TestCase):
    """DBG-INTERACT-PLACE-POINT-CROUCH-74, ARK-PUZZLE-BOX-NO-FOCUS-74: when the face's focus is not the object after its
    aim points, interact (and goto ... auto) goes round it as a player does: the strafe keys with the view held on it,
    the crosshair over it at each stand, crouched by the sneak key where it lies lower than the eye; on by default, the
    word noorbit turns it off; the use stays the face's one use. Before, the run failed from the one spot the face had."""

    def test_on_by_default_for_an_object_the_focus_can_hold(self):
        glue = uncommented(code('aw_interact.c'))
        wanted = function(glue, 'static int orbit_wanted(void){')
        for check in ('ix.being', 'ix.kind==AW_TPI_DOOR', 'ix.noorbit', '!(ix.use || ix.how==AW_IX_AUTO)',
                      'AW_PlacedFocusHolds((unsigned)ix.reference)'):
            self.assertIn(check, wanted, check)
        self.assertIn('ix.noorbit=a.noorbit;', function(glue, 'static void command(int use){'))
        face = function(glue, 'static void face_frame(edict_t *p){')
        # after the aim points over its box, before any failure; goto ... auto checks the focus too
        orbit = 'if(orbit && orbit_on(p,focus,name))return;'
        self.assertLess(face.index('ix.aim_try++;stage(IX_FACE);return;'), face.index(orbit))
        self.assertLess(face.index(orbit), face.index('fail("out of reach",'))
        self.assertIn('if(!ix.use && !orbit){faced(distance,"");return;}', face)
        self.assertIn('case IX_ORBIT:orbit_frame(p,cmd);break;', glue)

    def test_the_strafe_keys_with_the_view_held_on_it(self):
        glue = uncommented(code('aw_interact.c'))
        frame = function(glue, 'static void orbit_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('remaining=AW_InteractOrbitKeys(ix.orb_mid,ix.orbit.radius[ix.orbit.ring],pos,facing,left,&fwd,'
                      '&side);', frame)
        self.assertIn('VectorCopy(ix.orb_mid,ix.aim);set_view(p,0);', frame)
        self.assertIn('speed=walk_speed();\n    cmd->forwardmove=fwd*speed;cmd->sidemove=side*speed;cmd->upmove=0;', frame)
        # the focus read on the way; where it is the object, the face holds the view there and uses it
        self.assertIn('focus_now(p,focus,sizeof(focus))){\n        cmd->forwardmove=cmd->sidemove=cmd->upmove=0;'
                      'orbit_found(-1);return;', frame)
        self.assertIn('stage(IX_FACE);', function(glue, 'static void orbit_found(int position){'))
        self.assertIn('if(realtime>ix.orb_began+AW_IX_ORBIT_SECONDS){orbit_done("its time ran out");return;}', frame)
        # every crosshair position at a stand, held as the face holds it, each try a line
        sweep = function(glue, 'static void sweep_frame(edict_t *p){')
        self.assertIn('if(++ix.frames<IX_FACE_FRAMES || realtime<ix.orb_at+IX_FACE_SECONDS)return;', sweep)
        self.assertIn('try_say(ix.orb_k,focus,&t);', sweep)
        self.assertIn('AW_InteractTryWords(t,words,sizeof(words));', function(glue, 'static void try_say('))
        self.assertIn('AW_InteractSweepPoint(ix.orb_lo,ix.orb_hi,eye,ix.orb_k,ix.aim)',
                      function(glue, 'static void sweep_aim(edict_t *p){'))

    def test_the_crouch_is_the_sneak_key_and_the_stance_is_put_back(self):
        glue = uncommented(code('aw_interact.c'))
        key = function(glue, 'static void sneak_key(int down){')
        for press in ('Cbuf_AddText("+aw_sneak\\n-aw_sneak\\n");', 'Cbuf_AddText("+aw_sneak\\n");',
                      'Cbuf_AddText("-aw_sneak\\n");'):
            self.assertIn(press, key)
        nxt = function(glue, 'static void sweep_next(edict_t *p){')
        self.assertIn('AW_InteractCrouchHelps(ix.orb_mid[2],eye_z)){stance(1,ORB_SWEEP);return;}', nxt)
        self.assertIn('stance(0,ORB_MOVE);', nxt)
        self.assertIn('stop_sneak_key();', function(glue, 'static void finish(const char *outcome,const char *detail){'))
        self.assertIn('if(ix.sneak_held)Cbuf_AddText("-aw_sneak\\n");',
                      function(glue, 'static void interact_reset(int new_game){'))
        self.assertNotIn('aw_move_force_sneak', glue)
        # the use key's command stays the face's one use
        self.assertEqual(glue.count('Cbuf_AddText("+aw_use\\n-aw_use\\n");'), 1)

    def test_the_focus_looks_from_the_drawn_eye(self):
        """The view is drawn from a lower eye while sneaking (view.c sneak_drop); the use key's focus looks from that eye
        (aw_move.h AW_MoveEyeDrop), as the original's looks from its camera; before, it always looked from the
        standing eye, so crouching changed nothing the focus saw."""
        move = code('aw_move.h')
        drop = re.search(r'#define AW_MOVE_SNEAK_EYE_DROP ([.0-9]+)f', move).group(1)
        self.assertEqual(re.search(r'#define SNEAK_DROP ([.0-9]+)f', code('view.c')).group(1), drop)
        self.assertEqual(re.search(r'#define SNEAK_EYE_DROP ([.0-9]+)f', code('aw_combat.c')).group(1), drop)
        body = function(uncommented(code('aw_move.c')), 'float AW_MoveEyeDrop(const struct edict_s *p) {')
        self.assertIn('p && p==player && AW_MoveSneaking()?AW_MOVE_SNEAK_EYE_DROP*(p->v.view_ofs[2]-p->v.mins[2]):0;', body)
        for name, count in (('aw_scene.c', 4), ('aw_inventory.c', 4), ('aw_hinged_door.c', 1)):
            self.assertEqual(uncommented(code(name)).count('eye[2]-=AW_MoveEyeDrop(p);'), count, name)
        self.assertIn('eye[2]+=p->v.view_ofs[2]-AW_MoveEyeDrop(p);',
                      function(code('aw_interact.c'), 'static void eye_of(', end='}\n'))
        # fixtures without aw_move.c: no drop
        self.assertIn('WEAK float AW_MoveEyeDrop(const struct edict_s *p){(void)p;return 0;}',
                      (ROOT / 'tests' / 'aga_hook_stubs.c').read_text(encoding='latin-1'))

    def test_every_automated_aim_has_the_players_whole_pitch_range(self):
        """The player's view tilts as far as the look range (aw_look.h: 89 up and 89 down since
        PLAYER-LOOK-RANGE-ORIGINAL-76; cl_input.c CL_AdjustAngles, in_amiga.c); every automated aim allows that whole
        range, none a narrower one of its own (the stand rule's was 60 up and 70 down). tests/test_look_range.py
        holds every clamp to that one place."""
        for name in ('cl_input.c', 'in_amiga.c'):
            self.assertIn('cl.viewangles[PITCH] = AW_LOOK_CLAMP(cl.viewangles[PITCH]);', code(name), name)
        header = code('aw_interact.h')
        for line in ('#define AW_IX_VIEW_DOWN AW_LOOK_DOWN', '#define AW_IX_VIEW_UP AW_LOOK_UP',
                     '#define AW_IX_TILT_DOWN AW_IX_VIEW_DOWN', '#define AW_IX_TILT_UP AW_IX_VIEW_UP'):
            self.assertIn(line, header)
        self.assertIn('*pitch=p<-AW_IX_VIEW_UP?-AW_IX_VIEW_UP:p>AW_IX_VIEW_DOWN?AW_IX_VIEW_DOWN:p;',
                      code('aw_interact_rules.c'))
        aimat = code('aw_aimat.h')
        self.assertIn('#define AW_AIMAT_PITCH_MIN (-(float)AW_LOOK_UP)', aimat)
        self.assertIn('#define AW_AIMAT_PITCH_MAX ((float)AW_LOOK_DOWN)', aimat)
        tp = function(code('aw_listbox_rules.c'), 'float AW_TpPitch(const float *eye,const float *at) {')
        self.assertIn('return AW_LOOK_CLAMP(pitch);', tp)


class HingedDoorByItsLeaf(unittest.TestCase):
    """DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74: dbg interact and dbg tp id measured a hinged door in a room by its room
    placement's box, the square the room grows round the hinge to hold every pose (chim_room.c), on both sides of the
    doorway: in Andrano Ancestral Tomb (map ri8c361151ce, Interior, base game) the door 332329 was judged 0 from the eye
    from local 678 1243 3328 beside the doorway. Both now ask the door's leaf as it stands now first
    (aw_hinged_door.c AW_HingedDoorBox; its numbers natively: tests/aga_hinged_door_test.c leafbox, the CHIM placements:
    tests/aga_chim_world_test.c door and roomdoor, dbg tp id: tests/aga_tpbeing_test.c hinged_leaf_checks)."""

    def test_dbg_interact_asks_the_leaf_before_the_rooms_square(self):
        glue = uncommented(code('aw_interact.c'))
        body = function(glue, 'static int measure(const float *point){')
        leaf = body.index('AW_HingedDoorBox((unsigned)ix.reference,ix.box_centre,ix.box_axis)')
        self.assertLess(leaf, body.index('AW_PlacedBoxRef((unsigned)ix.reference,'))
        self.assertLess(leaf, body.index('measure_by(0,point,lo,hi)'))
        self.assertIn('AW_HingedDoorBox((unsigned)other,ix.box_centre,ix.box_axis)))ix.box_from=IX_BOX_LEAF;', body)
        self.assertIn('if(ix.box_from!=IX_BOX_FOCUS && ix.box_from!=IX_BOX_LEAF)AW_BoxFromBounds(', body)
        self.assertIn('IX_BOX_LEAF,IX_BOX_KINDS};', glue)
        self.assertIn('"its map placement\'s drawn box","its leaf as it stands now"};', glue)

    def test_dbg_tp_id_asks_the_leaf_first(self):
        places = uncommented(code('aw_tpplaces.c'))
        body = function(places, 'static int measure_box(')
        leaf = body.index('if(AW_HingedDoorBox((unsigned)reference,box->centre,box->axis)){box->from=TPID_BOX_LEAF;'
                          'return 1;}')
        self.assertLess(leaf, body.index('AW_PlacedBoxRef('))
        self.assertLess(leaf, body.index('measure_rays(0,'))
        self.assertIn('TPID_BOX_LEAF,TPID_BOX_KINDS};', places)
        self.assertIn('"its map placement\'s drawn box","its leaf as it stands now"};', places)

    def test_the_leaf_is_read_never_moved_and_the_hook_is_set(self):
        hinged = uncommented(code('aw_hinged_door.c'))
        body = function(hinged, 'int AW_HingedDoorBox(unsigned reference,float centre[3],float axis[3][3]){')
        self.assertIn('aw_chim_door_model(d->pid,origin,mins,maxs,rot)', body)
        self.assertIn('VectorCopy(sv.models[index]->mins,mins);', body)
        for write in ('d->amount=', 'd->dir=', 'pose(', 'SV_LinkEdict(', 'e->v.angles[1]='):
            self.assertNotIn(write, body, write)
        world = code('chim/chim_world.c')
        self.assertIn('aw_chim_door_model = ChimChunks_DoorModel;', world)
        chunks = uncommented(code('chim/chim_chunks.c'))
        model = function(chunks, 'int ChimChunks_DoorModel (unsigned pid, float origin[3], float mins[3], float maxs[3], '
                                 'float rot[3][3])')
        self.assertIn('return ChimRoom_DoorModel (pid, origin, mins, maxs, rot);', model)
        self.assertIn("(p->flags & CHIM_PLACE_HINGED) || !p->linked || !p->ent.model", model)


class OneReachAndTheDownPlayer(unittest.TestCase):
    """DBG-TP-DOOR-REACH-MISMATCH-74: dbg tp id gave a door 16.1 from the eye, and the face then failed it as 49 away,
    out of reach: the face measured to the crosshair point it tried last. The walk, the face and dbg tp id now take one
    measure, the box where the line from the eye enters it (aga_goto_test.c door_reach_checks has the run's numbers).
    The same run faced the door while the player was knocked down (his eye near the floor, the use key locked): the run
    now holds while he is down and judges afresh once he is up."""

    def test_one_reach_measure_as_dbg_tp_id(self):
        glue = uncommented(code('aw_interact.c'))
        reach = function(glue, 'static float reach_of(const float *eye){')
        self.assertIn('if(!ix.being && ix.measured)return AW_BoxAim(eye,ix.box_centre,(const float (*)[3])ix.box_axis,'
                      'nearest);', reach)
        tp = function(uncommented(code('aw_tpplaces.c')), 'static float tpid_aim(')
        self.assertIn('if(box)return AW_BoxAim(eye,box->centre,(const float (*)[3])box->axis,aim);', tp)
        for head in ('static void walk_frame(edict_t *p,usercmd_t *cmd){', 'static void to_face(edict_t *p,const char *how){',
                     'static void face_frame(edict_t *p){'):
            body = function(glue, head)
            self.assertIn('reach_of(eye)', body, head)
            self.assertNotIn('AW_TpReach(', body, head)
        self.assertEqual(glue.count('AW_TpReach('), 1)   # reach_of's own, for a being or an unmeasured point

    def test_dbg_tp_id_takes_the_use_keys_own_reach(self):
        """The same run's teleport stood the door in the 48 of a thing and said "use reach 48", while dbg interact judged
        the same door by the door focus reach, 56 (AW_InteractUseReach): dbg tp id now stands and reports every target
        by that one rule, so its line and the face's agree."""
        places = uncommented(code('aw_tpplaces.c'))
        rule = function(places, 'static float tpid_reach(void){')
        self.assertIn('return AW_InteractUseReach(!tpid.object,tpid.object && tpid.kind==AW_TPI_DOOR,'
                      'AW_ActivateDistance());', rule)
        spot = function(places, 'static int tpid_spot(')
        self.assertIn('reach=tpid_reach();', spot)
        self.assertNotIn('AW_ActivateDistance()', spot)
        arrived = function(places, 'static void tpid_arrived(edict_t *p,const float *centre,float half_width,'
                                   'const tpid_box_t *box,int measured){')
        self.assertIn('being?"talk":"use",tpid_reach(),from,', arrived)
        self.assertNotIn('AW_ActivateDistance()', arrived)
        self.assertIn('static float own_reach(void){return AW_InteractUseReach(ix.being,ix.kind==AW_TPI_DOOR,'
                      'AW_ActivateDistance());}', uncommented(code('aw_interact.c')))

    def test_the_run_holds_while_the_player_is_down(self):
        glue = uncommented(code('aw_interact.c'))
        self.assertIn('static int player_down(void){return aw_combat_input_locked && aw_combat_input_locked();}', glue)
        self.assertIn('aw_combat_input_locked=input_locked;', code('aw_combat.c'))
        frame = function(glue, 'static void ix_frame(usercmd_t *cmd){')
        self.assertLess(frame.index('if(down_hold(cmd))return;'), frame.index('switch(ix.stage){'))
        hold = function(glue, 'static int down_hold(usercmd_t *cmd){')
        for check in ('if(ix.stage!=IX_WALK && ix.stage!=IX_ROUTE && ix.stage!=IX_FACE && ix.stage!=IX_ORBIT && '
                      # DBG-INTERACT-FIND-LADDER-75: the half round holds too; GOTO-VALIDATED-ROUTE-RECOVERY-77: and the
                      # recovery's follow along a validated stretch
                      'ix.stage!=IX_FAR &&\n       ix.stage!=IX_DOOR && ix.stage!=IX_LOCAL && ix.stage!=IX_SIDE && '
                      'ix.stage!=IX_RECOVER)return 0;',
                      'if(ix.stage==IX_DOOR)ix.door_at=realtime;',
                      'cmd->forwardmove=cmd->sidemove=cmd->upmove=0;', 'realtime>ix.down_at+IX_DOWN_WAIT',
                      'fail("interrupted",', 'if(ix.stage==IX_FACE){ix.aim_try=0;stage(IX_FACE);return 1;}',
                      'AW_InteractWalkStart(&ix.walk,realtime);'):
            self.assertIn(check, hold, check)


class ScriptBoxOverTheWalk(unittest.TestCase):
    """OPENING-PLAYED-FROM-RESTART-75: on the v0.0.75-dev3 image the opening's hatch walk (map prison, Interior,
    "Imperial Prison Ship", local 32 54 43, facing S 164, P:0) ended "interrupted" when the script CharGenCustomsDoor
    (reference 397569) showed its tutorial box; the macro's handler pressed Ok, and nothing walked on. A script's message
    box now holds a walking stage, its keys let go, until it is answered; the clocks move on by the time held and the
    stage judges afresh. Every other window, the console, another scene and the player's death interrupt as before
    (aga_goto_test.c change_checks has the rule)."""

    def test_the_walk_holds_for_a_script_box_and_goes_on(self):
        glue = uncommented(code('aw_interact.c'))
        frame = function(glue, 'static void ix_frame(usercmd_t *cmd){')
        self.assertLess(frame.index('if(down_hold(cmd))return;'), frame.index('if(box_hold(cmd))return;'))
        self.assertLess(frame.index('if(box_hold(cmd))return;'), frame.index('switch(ix.stage){'))
        hold = function(glue, 'static int box_hold(usercmd_t *cmd){')
        for check in ('int walking=ix.stage==IX_WALK || ix.stage==IX_ROUTE || ix.stage==IX_FAR || ix.stage==IX_DOOR || '
                      # DBG-INTERACT-FIND-LADDER-75: the half round holds too; GOTO-VALIDATED-ROUTE-RECOVERY-77: and the
                      # recovery's follow along a validated stretch
                      'ix.stage==IX_ORBIT ||\n                ix.stage==IX_LOCAL || ix.stage==IX_SIDE || '
                      'ix.stage==IX_RECOVER;',
                      'AW_InteractBoxHold(walking,AW_InteractScreen(AW_RemoteScreen()),!strcmp(sv.name,ix.scene),'
                      '!AW_PlayerDead())',
                      'cmd->forwardmove=cmd->sidemove=cmd->upmove=0;', 'realtime>ix.box_at+AW_IX_BOX_WAIT',
                      'fail("interrupted",', 'AW_InteractHold(held);', 'AW_InteractWalkStart(&ix.walk,realtime);'):
            self.assertIn(check, hold, check)
        rule = function(uncommented(code('aw_interact_rules.c')), 'int AW_InteractBoxHold(')
        self.assertIn('screen==AW_IX_SCREEN_MESSAGEBOX', rule)
        hold_all = function(glue, 'void AW_InteractHold(double seconds){')
        self.assertIn('&ix.box_at', hold_all)
        self.assertIn('message box%s waited for', function(glue, 'static void route_words(char *out,int size){'))


class HingedDoorInTheWay(unittest.TestCase):
    """DBG-GOTO-HINGED-DOOR-NAMED-MAP-74: a hinged door that stops the walk is named, never as the map, and opened by the
    player's own use key when his use gets through it; a locked or trapped one stops the walk by name. On v0.0.75-dev2
    the walks in Arrille's Tradehouse (map tradehouse, Interior, "Seyda Neen, Arrille's Tradehouse", local -2 -17 112
    facing S 176, tilt 0; the hinged door 331481, lock 40, its key key_arrile) and in the Samarys Ancestral Tomb (map
    ri84f3427b6b, Interior, local 78 118 16 facing E 081, tilt 0; the hinged door 167475, not locked) stopped at a room's
    door and named it the map. Natively: tests/aga_goto_test.c (the rules) and tests/aga_hinged_door_test.c way (the
    door in the way of a move, on an entity door and on a CHIM placement)."""

    def test_the_stall_asks_the_doors_own_collision_and_names_it(self):
        glue = uncommented(code('aw_interact.c'))
        blocker = function(glue, 'static const char *walk_blocker(edict_t *p,const float *to){')
        door = 'if(door_in_way(p,end,&t,&w)){way_door_words(&w,door,(int)sizeof(door));return door;}'
        self.assertIn(door, blocker)
        self.assertLess(blocker.index(door),
                        blocker.index('if(!e || e==sv.edicts)return "the map (a wall or a fixed shape)";'))
        way = function(glue, 'static int door_in_way(edict_t *p,const vec3_t end,const trace_t *t,aw_hinged_way_t *w){')
        self.assertIn('if(!AW_HingedDoorInWay(p->v.origin,p->v.mins,p->v.maxs,end,w))return 0;', way)
        self.assertIn('return AW_InteractDoorFirst(w->fraction,t->startsolid?0:t->fraction);', way)

    def test_every_stall_meets_the_door_first(self):
        glue = uncommented(code('aw_interact.c'))
        for head, to in (('static void route_frame(edict_t *p,usercmd_t *cmd){', 's->at'),
                         ('static void far_frame(edict_t *p,usercmd_t *cmd){', 'at'),
                         ('static void walk_frame(edict_t *p,usercmd_t *cmd){', 'ix.aim')):
            body = function(glue, head)
            check = 'if(verdict==AW_IX_STALLED && door_next(p,%s))return;' % to
            self.assertIn(check, body, head)
            self.assertLess(body.index(check), body.index('what=walk_blocker(p,%s);' % to), head)
            self.assertLess(body.index(check), body.index('stall_next(p,%s,what)' % to), head)
        nxt = function(glue, 'static int door_next(edict_t *p,const float *to){')
        # the target itself is where the walk ends, never a door in its way
        self.assertIn('if((unsigned long)w.reference==ix.reference || (unsigned long)w.reference==AW_InteractRefOther('
                      'ix.reference))return 0;', nxt)
        self.assertIn('next=AW_InteractDoorNext(w.amount,w.dir,w.passes,w.trapped,ix.door_uses);', nxt)
        # auto's stall goes on to its teleport, and a walk's in the assisted lane (MSQ-ASSISTED-LANE-75:
        # tests/test_lane.py)
        self.assertIn('if(stop && falls_back())return 0;', nxt)
        self.assertIn('fail("blocked","a %s door in the way, %ld short of the walk\'s next point: %s",', nxt)
        self.assertIn('stage(IX_DOOR);', nxt)

    def test_the_door_is_opened_by_the_players_own_use_key_once_the_focus_is_it(self):
        glue = uncommented(code('aw_interact.c'))
        frame = function(glue, 'static void door_frame(edict_t *p,usercmd_t *cmd){')
        use = frame.index('press_use();')
        for check in ('if(++ix.frames<IX_FACE_FRAMES || realtime<ix.door_at+IX_FACE_SECONDS)return;',
                      'focus=AW_SceneFocusKind();',
                      'if(focus==AW_FOCUS_HINGED)AW_HingedDoorAimed(&aimed,NULL,NULL,0,NULL,NULL,NULL);',
                      'if((unsigned long)aimed!=ix.door_ref){ix.door_k++;ix.frames=0;ix.door_at=realtime;return;}'):
            self.assertLess(frame.index(check), use, check)
        # nothing but the keys and the view: no door turned or unlocked by the walker, no teleport, no debug command
        for word in ('AW_HingedDoorUse', 'AW_HingedDoorActivate', 'aw_object_lock', 'to_teleport', 'Cbuf_AddText',
                     'dbg '):
            self.assertNotIn(word, frame, word)
        self.assertEqual(frame.count('press_use();'), 1)
        self.assertIn('cmd->forwardmove=-walk_speed();', frame)          # the back key while it holds against him
        self.assertIn('stage(ix.door_from);', frame)                     # the walk back on, its stall judged afresh
        self.assertIn('AW_InteractWalkStart(&ix.walk,realtime);', frame)
        view = function(glue, 'static void door_view(edict_t *p){')
        self.assertIn('AW_InteractDoorAim(ix.door_k,&turn,&tilt);', view)
        self.assertIn('cl.viewangles[1]+=turn;cl.viewangles[0]=tilt;', view)

    def test_the_stage_is_listed_dispatched_and_counted(self):
        glue = uncommented(code('aw_interact.c'))
        enum = re.search(r'enum \{(IX_OFF,[^}]*)\};', glue).group(1).split(',')
        words = re.search(r'stage_words\[\]=\{(.*?)\};', glue, re.S).group(1)
        # GOTO-AVOIDANCE-ONE-SIDE-ONLY-75: the local route's stage after it; GOTO-VALIDATED-ROUTE-RECOVERY-77: the
        # recovery's follow along a validated stretch after that
        self.assertEqual(enum[-3:], ['IX_DOOR', 'IX_LOCAL', 'IX_RECOVER'])
        self.assertEqual(len(re.findall(r'"[^"]*"', words)), len(enum))
        self.assertIn('case IX_DOOR:door_frame(p,cmd);break;', function(glue, 'static void ix_frame(usercmd_t *cmd){'))
        self.assertIn('", %d door%s opened on the way"', function(glue, 'static void route_words(char *out,int size){'))

    def test_the_doors_reading_changes_nothing(self):
        door = uncommented(code('aw_hinged_door.c'))
        way = function(door, 'int AW_HingedDoorInWay(')
        for word in ('lock_rule(', 'lock_pass(', 'use_door(', 'AW_UISubtitle', 'aw_object_lock(', 'AW_TrapSpring',
                     'AW_TrapDisarm', 'play(', 'pose('):
            self.assertNotIn(word, way, word)
        self.assertIn('if(k<2 || !clip(d,s,lo,hi,e,&tr))continue;', way)
        self.assertIn('out->trapped=!(out->locked && out->key_carried);', way)


class OneLineEachEnd(unittest.TestCase):
    """Every run ends in one done line, with the place and the run's kind; every failure is named."""

    def test_every_end_names_the_place_and_the_kind(self):
        glue = uncommented(code('aw_interact.c'))
        finish = function(glue, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('place_words(p,place,sizeof(place));', finish)
        # the run's kind; a dbg goto route's done line says teleport-assisted when a point before its last one took
        # the assisted lane's teleport (MSQ-ASSISTED-LANE-75, since 30faf5331: tests/test_lane.py)
        self.assertIn('say("%s: done: %s: %s %s; at %s; %s; route %s",verb(),outcome,ix.label,detail,place,\n'
                      '             rt.r.points && rt.teleported?"teleport-assisted":run_kind(),route);', finish)
        self.assertIn('ix.stage=IX_OFF;aw_interact_frame=NULL;', finish)
        self.assertIn('Q_snprintf(outcome,sizeof(outcome),"failed: %s",reason);',
                      function(glue, 'static void fail(const char *reason,const char *fmt,...){'))
        for reason in REASONS:
            self.assertIn('fail("%s",' % reason, glue, reason)
        # ... and the assisted lane after the place when it is set (MSQ-ASSISTED-LANE-75: tests/test_lane.py)
        self.assertIn('say("%s: done: failed: not found: %s; at %s%s"', glue)
        # the place as the debug HUD writes it: map, Interior or Exterior, cell, region, local and global, facing
        place = function(glue, 'static void place_words(edict_t *p,char *out,int size){')
        for words in ('Exterior, cell %ld,%ld (%s), local %ld %ld %ld, global %ld %ld %ld, facing %s',
                      'Interior, cell \\"%s\\", local %ld %ld %ld, facing %s'):
            self.assertIn(words, place)
        # the walk's path: its cell changes (the walk's and the route's track) and where it stalled, with what is in
        # the way
        walk = function(glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('track(p);', walk)
        self.assertIn('"%s: cell %ld,%ld to %ld,%ld at local %ld %ld %ld"', function(glue, 'static void track(edict_t *p){'))
        self.assertIn('"%s: walk stopped %ld from %s after %ld units in %ld s: %s, in the way: %s; at %s"', walk)

    def test_lines_print_with_the_debug_text_off(self):
        glue = uncommented(code('aw_interact.c'))
        say = function(glue, 'static void say(const char *fmt,...){')
        self.assertIn('con_asked_reply++;Con_Printf("%s\\n",text);con_asked_reply--;', say)
        self.assertNotRegex(glue.replace(say, ''), r'\bCon_Printf\(')


class NoticeAndEffect(unittest.TestCase):
    """DBG-INTERACT-NOTICE-READS-NOTHING-74: the Stone of Erlendr's script casts its gift on the player and shows a
    MessageBox without buttons, which the game shows as a fading notice, not a window; the use read "failed: nothing
    happened". A notice shown after the use is now its result ("interact: done: notice: TEXT"), a magic effect new on
    the player one more detail with its name; neither ends the watch, so every other outcome comes first as before."""

    def test_a_buttonless_message_box_is_a_counted_notice(self):
        msgbox = uncommented(code('aw_msgbox.c'))
        self.assertIn('AW_UIPickupNotice(text,AW_MsgBoxSeconds(text));', msgbox)
        ui = uncommented(code('aw_ui.c'))
        note = function(ui, 'static void notice_note(const char *name,const char *text) {')
        self.assertIn('if((name && *name) || !text || !*text)return;', note)
        self.assertIn('notice_count++;', note)
        self.assertIn('static char notice_latest[256];', ui)
        # counted when asked for, before a held notice can make it wait, and for a held notice itself
        subtitle = function(ui, 'void AW_UISubtitle(const char *name,const char *text,double duration) {')
        self.assertTrue(subtitle.split('\n')[1].strip() == 'notice_note(name,text);', subtitle[:200])
        self.assertIn('notice_note("",text);',
                      function(ui, 'void AW_UIHeldNotice(const char *text,double duration,double hold) {'))
        self.assertEqual(ui.count('notice_note('), 3)
        self.assertIn('const char *AW_UINoticeLatest(unsigned long *count) {if(count)*count=notice_count;'
                      'return notice_latest;}', ui)

    def test_the_look_reads_the_notices_and_the_players_effects(self):
        glue = uncommented(code('aw_interact.c'))
        look = function(glue, 'static void look(aw_ix_seen_t *s){')
        self.assertIn('(void)AW_UINoticeLatest(&s->notices);', look)
        self.assertIn('n=AW_EffectsList(AW_ACTOR_PLAYER_REF,fx,AW_IX_FX);', look)
        self.assertIn('s->fx[i].left=fx[i].kind?-1.f:fx[i].left;', look)
        self.assertIn('#define AW_IX_FX 64 ', code('aw_interact.h'))
        self.assertIn('#define AW_EFFECTS_PLAYER 64 ', code('aw_effects.h'))

    def test_quiet_changes_never_end_or_shorten_the_watch(self):
        glue = uncommented(code('aw_interact.c'))
        used = function(glue, 'static void used_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('if((ix.bits&~AW_IX_QUIET) && !ix.first_change)ix.first_change=ix.leaf_at?ix.leaf_at:realtime;', used)
        self.assertNotIn('if(ix.bits && !ix.first_change)', used)
        self.assertIn('#define AW_IX_QUIET (AW_IX_NOTICE|AW_IX_EFFECT)', code('aw_interact.h'))
        rules = uncommented(code('aw_interact_rules.c'))
        self.assertIn('return (bits&(AW_IX_DOOR_USED|AW_IX_DIALOGUE|AW_IX_CONTAINER|AW_IX_BOOK|AW_IX_MESSAGE|AW_IX_REST))'
                      '!=0;', rules)
        # told last, in this order, after every outcome told before (PLAYTHROUGH-HEALTH-CHECK-REST-77 round 4: the rest
        # window a bed's use opens, before them)
        self.assertIn('"item taken","lever moved","door opened","door closed","message box","rest window opened",',
                      rules)
        self.assertIn('"notice","magic effect on the player"};', rules)
        self.assertIn('AW_IX_MESSAGE=256,AW_IX_REST=512,AW_IX_NOTICE=1024,AW_IX_EFFECT=2048,AW_IX_OUTCOMES=12};',
                      code('aw_interact.h'))
        # a locked door that stayed shut stays refused, the notice with it told after "also"
        self.assertIn('if(ix.locked && !(ix.bits&~AW_IX_QUIET))main=0;', used)

    def test_the_done_line_carries_the_notice_and_the_effects_words(self):
        glue = uncommented(code('aw_interact.c'))
        used = function(glue, 'static void used_frame(edict_t *p,usercmd_t *cmd){')
        self.assertLess(used.index('ix.bits|=AW_InteractChanges(&ix.before,&now);'), used.index('quiet_words(&now);'))
        self.assertIn('Q_snprintf(outcome,sizeof(outcome),"%s%s%s",AW_InteractOutcome(main),*words?": ":"",words);\n'
                      '    finish(outcome,detail);', used)
        words = function(glue, 'static void quiet_words(const aw_ix_seen_t *now){')
        self.assertIn('text=AW_UINoticeLatest(&count);', words)
        self.assertIn('n=AW_InteractNewEffects(&ix.before,now,which,AW_IX_FX);', words)
        effect = function(glue, 'static void effect_words(const aw_ix_fx_t *fx,char *out,int size){')
        for part in ('AW_ActorMagicEffect(fx->effect,&m)', 'AW_StatsAttributeName(fx->arg)', 'AW_StatsSkillName(fx->arg)',
                     '(flags&AW_EFFECT_FIXED_NO_MAGNITUDE)?0.f:fx->magnitude'):
            self.assertIn(part, effect, part)
        # cleared at each use
        face = function(glue, 'static void face_frame(edict_t *p){')
        self.assertLess(face.index('ix.notice[0]=0;ix.effects[0]=0;ix.fx_told=0;'), face.index('stage(IX_USED);'))
        # the words without float formatting in the rules (whole points and seconds)
        rules = function(uncommented(code('aw_interact_rules.c')),
                         'int AW_InteractEffectWords(int effect,const char *name,const char *arg,float magnitude,float '
                         'left,char *out,int size){')
        self.assertNotRegex(rules, r'%[0-9.]*[fge]')


class HookAndReset(unittest.TestCase):
    def test_one_pointer_test_a_frame_while_nothing_runs(self):
        debug = uncommented(code('aw_debug.c'))
        walk = function(debug, 'static void walkto_move(usercmd_t *cmd){')
        body = walk[walk.index('edict_t *p,*actor;') + len('edict_t *p,*actor;'):].strip().split('\n')
        self.assertTrue(body[0].strip().startswith('if(aw_aimat_follow.on)AW_AimAtFrame();'), body[0])
        self.assertEqual(body[1].strip(), 'if(aw_interact_frame)aw_interact_frame(cmd);')
        self.assertIn('extern void (*aw_interact_frame)(usercmd_t *cmd);', debug)
        glue = uncommented(code('aw_interact.c'))
        # set where a run starts (a command), and where a waypoint walk's used switch starts its wait for what it set
        # going (ROUTE-SWITCH-PRESS-77: finish, a run of its own until movers_frame hands on to the walk's next step)
        self.assertEqual(len(re.findall(r'aw_interact_frame=ix_frame;', glue)), 2)
        self.assertIn('aw_interact_frame=ix_frame;', function(glue, 'static void command(int use){'))
        fin = function(glue, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('stage(IX_MOVERS);ix.watch_last=realtime;\n        aw_interact_frame=ix_frame;', fin)

    def test_new_game_stops_a_run(self):
        glue = uncommented(code('aw_interact.c'))
        self.assertIn('AW_ResetRegister("dbg goto and interact",interact_reset,interact_digest);', glue)
        reset = function(glue, 'static void interact_reset(int new_game){')
        self.assertIn('if(ix.run_held)Cbuf_AddText("-speed\\n");', reset)
        self.assertIn('memset(&ix,0,sizeof(ix));aw_interact_frame=NULL;', reset)
        self.assertIn('{void AW_InteractInit(void);AW_InteractInit();}', uncommented(code('aw_debug.c')))
        self.assertIn('Cmd_AddCommand("aw_goto",goto_command);', glue)
        self.assertIn('Cmd_AddCommand("aw_goto_use",use_command);', glue)


class ARefTheTableLeavesOut(unittest.TestCase):
    """DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76: dbg goto ref and dbg interact ref reach any placement of the map in play,
    not only the id table's (which leaves statics out): florasweep76's Solstheim trees (reference 2098595 on sl0104,
    2103888 on sl0079, 2106650 on sl0122) ended "not found: reference ... is no placement of tp-ids.lut". The miss asks
    the map's own placements (aw_tpplaces.c AW_TpMapRow), the teleport goes by the reference (dbg tp id ref), the face
    measures the placement's own drawn box last; a table row stays as it was. The native side: tests/aga_tpbeing_test.c
    ref_checks and tests/aga_chim_world_test.c placefind / roomfind."""

    def test_the_miss_asks_the_map_in_play(self):
        glue = uncommented(code('aw_interact.c'))
        find = function(glue, 'static int find_row(int use,aw_ix_args_t *a,edict_t *p,aw_tp_place_t *row,long *count){')
        # both numberings of the table first, then the map in play; an image without the table too (the first)
        self.assertLess(find.index('AW_InteractRefOther(a->reference)'), find.rindex('return map_row(use,a,row,count,why);'))
        self.assertEqual(find.count('return map_row(use,a,row,count,why);'), 2)
        self.assertLess(find.index('if(a->reference)return map_row(use,a,row,count,why);'), find.index('base=ftell(f);'))
        self.assertNotIn('not_found(use,"reference %lu is no placement of %s",a->reference,ids_path)', find)
        maprow = function(glue, 'static int map_row(int use,aw_ix_args_t *a,aw_tp_place_t *row,long *count,const char *why){')
        self.assertIn('if(AW_TpMapRow(a->reference,row,words,sizeof(words))){', maprow)
        self.assertIn('a->copy=1;*count=1;', maprow)
        self.assertIn('not_found(use,"reference %lu %s, %s",a->reference,why,words);', maprow)
        command = function(glue, 'static void command(int use){')
        self.assertIn('ix.maprow=!a.point && (row.flags&AW_TP_MAPROW)!=0;', command)

    def test_its_teleport_names_the_reference_and_its_box_is_the_placements(self):
        glue = uncommented(code('aw_interact.c'))
        tp = function(glue, 'static void to_teleport(void){')
        self.assertIn('if(ix.maprow)Q_snprintf(line,sizeof(line),"aw_tp_id ref %lu\\n",ix.reference);', tp)
        self.assertIn('else Q_snprintf(line,sizeof(line),"aw_tp_id \\"%s\\" %ld\\n",ix.id,ix.copy);', tp)
        maprow = tp.index('if(ix.maprow)')
        self.assertLess(tp.index('AW_TpIdBusy(&ix.tp_runs);', maprow), tp.index('Cbuf_AddText(line);', maprow))
        self.assertEqual(tp.count('ix.teleported=1;'), 2)   # the point's dbg tp X Y Z, the record's dbg tp id
        measure = function(glue, 'static int measure(const float *point){')
        self.assertLess(measure.index('measure_by(1,'), measure.index('else if(ix.maprow && AW_TpMapBox(ix.reference,lo,hi))'
                                                                         'ix.box_from=IX_BOX_MAP;'))
        self.assertIn('"its map placement\'s drawn box"', glue)
        listbox = code('aw_listbox.h')
        for decl in ('int AW_TpMapRow(unsigned long reference,aw_tp_place_t *row,char *words,int size);',
                     'int AW_TpMapBox(unsigned long reference,float *lo,float *hi);',
                     'int AW_TpIdRefArgs(int argc,char **argv,unsigned long *reference,int *options);',
                     '#define AW_TP_MAPROW 256'):   # the engine's own row flag, above the table files' u8 bits (AW_TP_ABSENT 64, AW_TP_REGION 128)
            self.assertIn(decl, listbox)
        # the lookup costs nothing until a command asks: no frame hook, no table held
        places = uncommented(code('aw_tpplaces.c'))
        self.assertNotIn('AW_TpMapRow(', function(places, 'static void being_tick(void){'))
        self.assertEqual(places.count('aw_chim_place_find('), 2)   # AW_TpMapRow, AW_TpMapBox

    def test_documented(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        rows = [l for l in catalogue.splitlines() if '|goto|aw_goto|' in l]
        self.assertIn('ref: tp-ids.lut, else the map in play;', rows[0])
        tp = [l for l in catalogue.splitlines() if '|tp id|aw_tp_id|' in l]
        self.assertEqual(len(tp), 1)
        self.assertIn('/ ref <reference> [god]', tp[0])
        self.assertIn('ref: tp-ids.lut, else the map in play;', tp[0])
        for row in (rows[0], tp[0]):   # the game's catalogue line (tools/console_commands_doc.py LINE_MAX)
            self.assertLessEqual(len(row.encode('utf-8')), 382)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertEqual(page.count('ref: tp-ids.lut, else the map in play;'), 2)
        overlays = ' '.join((ROOT / 'docs' / 'DEBUG_OVERLAYS.md').read_text(encoding='utf-8').split())
        self.assertIn('`dbg tp id ref <reference> [god] [vanish] [photo] [use]` (since v0.0.76)', overlays)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76', cost)
        doc = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        self.assertIn('`dbg tp id ref REFERENCE`', doc)
        self.assertIn("the map in play's own placements", doc)


class ListedAndDocumented(unittest.TestCase):
    def test_built_and_listed(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_events.c aw_interact_rules.c aw_interact.c', makefile)
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_interact.c', 'engine/aga/src/aw_interact.h', 'engine/aga/src/aw_interact_rules.c',
                     'tests/aga_goto_test.c', 'tests/test_goto_interact.py'):
            self.assertIn('"%s"' % name, files)

    def test_debug_help_rows_and_page(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        for words, handler in (('goto', 'aw_goto'), ('interact', 'aw_goto_use')):
            rows = [l for l in catalogue.splitlines() if '|%s|%s|' % (words, handler) in l]
            self.assertEqual(len(rows), 1, words)
            for part in ('<record id> [N]', 'ref <reference>', 'stop', 'status', '[noorbit]'):
                self.assertIn(part, rows[0], (words, part))
            self.assertIn('| `dbg %s` |' % words, page)
        interact = [l for l in catalogue.splitlines() if '|interact|aw_goto_use|' in l][0]
        for reason in REASONS:
            self.assertIn(reason, interact, reason)
        # DBG-INTERACT-NOTICE-READS-NOTHING-74: the notice outcome and the effect's detail
        for part in ('notice: TEXT', 'magic effect on the player'):
            self.assertIn(part, interact, part)

    def test_automation_docs(self):
        doc = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('- [Go to and use](#go-to-and-use)', doc)
        section = ' '.join(doc[doc.index('### Go to and use'):doc.index('## Which interface does what?')].split())
        for words in ('`dbg goto ID [N] [walk|run|tp|auto|fly] [path]`', '`dbg goto ref REFERENCE', '`full gameplay`',
                      '`fly` (since v0.0.75)', 'the player is not levitating', '`debug-assisted (dbg levitate)`',
                      'the Levitate ended in the air',
                      '`teleport-assisted`', 'waitfor line "interact: done" timeout 120', 'one test of a pointer',
                      '`noorbit`', 'orbit stand', 'crouched', 'sneak key'):
            self.assertIn(words, section, words)
        for reason in REASONS:
            self.assertIn('`%s`' % reason, section, reason)
        # DBG-INTERACT-NOTICE-READS-NOTHING-74
        for words in ('`notice: TEXT`', '`magic effect on the player`',
                      'interact: done: notice: You have been granted the gift of Erlendr\'s speed.'):
            self.assertIn(words, section, words)
        # DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75
        self.assertIn('A person or creature that a script moved to another place (PositionCell', section)
        self.assertIn('the run ends with `not reached`, whatever the way, and nothing teleports', section)


class StoppedShortInTheUseReach(unittest.TestCase):
    """LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: on v0.0.75-dev4 the straight walk to the Hall of Wisdom's north canton door
    (reference 117172, map vivec_city, Exterior, cell 4,-12, local 298 -1358 160, facing SW 219, tilt 0) stopped 36
    from the door's use box with the doorway in the line, and ended blocked four times, where a player presses the use
    key. A walk stopped short now asks the use key's own focus from where the player stands, within the use key's own
    reach for the target (a door's 56, as the use key reaches a door), and uses it from there when that focus is the
    target; otherwise the stall goes on as before. INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: on v0.0.75-dev5 that door's
    stall was declined silently (the entrance round it stood 23 to 31 in front of its box in every line from the eye,
    so the focus there was rightly not the door), and the walk to the census office yard barrel in Seyda Neen (reference
    172851, map seyda, Exterior, cell -2,-9, local 104 -47 57, facing E 083, tilt 0) stopped 32 from it, the barrel's
    own collision box called "func_wall" in the way and the barrel never in the scene's focus (the opening's own). A
    declined stall now says why; the focus is asked in the use key's own order (the opening's object first); a line
    ending in the target's own box is clear; beside a load door the walk goes to its front first. On v0.0.75-dev8 that
    front walk counted as arrived 25 short of the front (the route points' reach), so the player was never lined up with
    the doorway (the same place, four tries): the front is now reached only in front of the door's face or within 8 of
    it. Natively: tests/aga_goto_test.c stall_use_checks, door_front_checks, front_reached_checks, line_blocks_checks."""

    def test_the_reach_is_the_use_keys_own(self):
        header = code('aw_interact.h')
        self.assertIn('#define AW_IX_DOOR_REACH 56.0f', header)
        self.assertIn('#define AW_IX_TALK_REACH 72.0f', header)
        # the same numbers as the use key's focus takes them
        self.assertIn('#define USE_DOOR_REACH 56.0f', code('aw_scene.c'))
        self.assertIn('#define USE_ACTOR_REACH 72.0f', code('aw_scene.c'))
        self.assertIn('#define HD_REACH 56.f', code('aw_hinged_door.c'))
        glue = uncommented(code('aw_interact.c'))
        self.assertIn('static float own_reach(void){return AW_InteractUseReach(ix.being,ix.kind==AW_TPI_DOOR,'
                      'AW_ActivateDistance());}', glue)
        # DBG-INTERACT-REACH-IGNORES-TELEKINESIS-75: and what the player's Telekinesis adds, by the focus's own reading,
        # never to an unlocked and untrapped load door (no travel at range) nor a person or creature
        use = function(glue, 'static float use_reach(void){')
        self.assertIn('float extra=AW_SceneUseExtra();', use)
        self.assertIn('ix.kind==AW_TPI_DOOR && !hinged_target() && !AW_DoorFocus((unsigned)ix.reference,NULL)', use)
        self.assertIn('return AW_InteractReachNow(ix.being,open_way,own_reach(),extra);', use)
        # that, the line that names the effect, and the feet a Telekinesis of his own must give: no verdict by it
        self.assertEqual(glue.count('own_reach()'), 6)
        self.assertEqual(glue.count('AW_InteractMagicNeed(AW_IX_MAGIC_TELEKINESIS,up,own_reach())') +
                         glue.count('AW_InteractMagicNeed(k,reach_of(eye),own_reach())'), 2)
        scene = uncommented(code('aw_scene.c'))
        self.assertIn('return telekinesis_extra(svs.clients[0].edict);', function(scene, 'float AW_SceneUseExtra(void) {'))
        self.assertIn('return being || open_way || !(extra>0)?own:own+extra;', uncommented(code('aw_interact_rules.c')))
        self.assertIn('if(kind==AW_FOCUS_ACTOR)return AW_FOCUS_NONE;', uncommented(code('aw_activate_rules.c')))
        self.assertIn('if(kind==AW_FOCUS_DOOR && open)return AW_FOCUS_NONE;', uncommented(code('aw_activate_rules.c')))
        self.assertNotIn('IX_TALK_REACH 72', glue)

    def test_a_stall_asks_the_use_keys_focus_before_going_round(self):
        glue = uncommented(code('aw_interact.c'))
        walk = function(glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        check = 'stall_use(p,eye,distance,blocker?blocker:walk_blocker(p,ix.aim),blocker?short_by:0))return;'
        self.assertIn('if(verdict==AW_IX_STALLED &&\n           ' + check, walk)
        self.assertLess(walk.index(check), walk.index('door_next(p,ix.aim)'))
        self.assertLess(walk.index(check), walk.index('stall_next(p,ix.aim,what)'))
        self.assertLess(walk.index(check), walk.index('fail("blocked","the straight walk stopped %ld from it'))
        use = function(glue, 'static int stall_use(edict_t *p,const float *eye,float distance,const char *what,'
                             'float short_by){')
        # beyond the reach nothing is asked; the use key's own focus from where he stands, never the walk's own line
        self.assertLess(use.index('if(distance>reach){'), use.index('use_focus_from('))
        self.assertIn('kind=use_focus_from(p,angles,&r,&actor,&opening);', use)
        self.assertIn('AW_InteractView(eye,at,&angles[1],&angles[0]);', use)
        self.assertIn('AW_InteractAimTry(ix.lo,ix.hi,eye,k,at)', use)
        self.assertIn('focus=(kind==AW_FOCUS_DOOR || kind==AW_FOCUS_HINGED) && is_it(r);', use)
        self.assertIn('if(!AW_InteractStallUse(AW_IX_STALLED,distance,reach,focus)){', use)
        self.assertNotIn('line_blocker', use)
        self.assertNotIn('press_use', use)    # the face presses the key, once the frame's own focus is it
        self.assertIn('to_face(p,how);', use)
        # the use key's own order: the opening's own object first (cl_input.c IN_AWUseDown asks AW_OpeningUse before
        # the scene's focus), then the scene's focus from there, the player's place and view put back
        own = function(glue, 'static int use_focus_from(edict_t *p,const float *angles,unsigned *r,edict_t **actor,'
                             'int *opening){')
        self.assertLess(own.index('unsigned own=AW_OpeningFocusReference(angles);'),
                        own.index('AW_SceneFocusFrom(p->v.origin,angles,r,actor);'))
        # the opening's rule along the view it would turn to: the player's own place and view are not changed
        self.assertNotIn('v.origin[', own)
        self.assertNotIn('cl.viewangles', own)
        opening = uncommented(code('aw_opening.c'))
        self.assertIn('static edict_t *opening_target(void){return opening_target_from(cl.viewangles);}', opening)
        target = function(opening, 'static edict_t *opening_target_from(const float *view)\n{')
        self.assertIn('VectorCopy(view,angles);', target)
        self.assertIn('AngleVectors(angles,forward,right,up);', target)
        self.assertNotIn('cl.viewangles', target)
        use_key = uncommented(code('cl_input.c'))
        down = use_key[use_key.index('IN_AWUseDown'):]
        self.assertLess(down.index('AW_OpeningUse()'), down.index('AW_SceneUse('))

    def test_a_declined_stall_says_why(self):
        # INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75: on v0.0.75-dev5 both stalls were declined without a word
        glue = uncommented(code('aw_interact.c'))
        use = function(glue, 'static int stall_use(edict_t *p,const float *eye,float distance,const char *what,'
                             'float short_by){')
        far = use[use.index('if(distance>reach){'):use.index('tried[0]=0;')]
        self.assertIn('"%s: no use from where the walk stopped: %ld from it, beyond the use key\'s reach %ld for it, so '
                      'its focus is "\n            "not asked; at %s"', far)
        self.assertIn('return 0;', far)
        no = use[use.index('if(!AW_InteractStallUse(AW_IX_STALLED,distance,reach,focus)){'):use.index('stop_run_key();')]
        self.assertIn('"%s: no use from where the walk stopped: %ld from it within the use key\'s reach %ld, the use '
                      'key\'s focus "\n            "from here is not it (%s)%s; at %s"', no)
        self.assertIn('"; the line to its aim point meets %s %ld short of it"', no)
        self.assertIn('focus_tried(k,kind,r,actor,opening,tried+n,(int)(sizeof(tried)-n));', use)
        self.assertIn('place_words(p,place,sizeof(place));', no)
        tried = function(glue, 'static void focus_tried(int k,int kind,unsigned r,edict_t *actor,int opening,char *out,'
                               'int size){')
        self.assertIn('" (reference %u)"', tried)
        self.assertIn('"the opening\'s own object":focus_word(kind)', tried)

    def test_the_face_asks_the_opening_first(self):
        # the courtyard barrel's ring is the opening's (aw_opening.c), its focus row set aside for it (aw_inventory.c
        # focus_load), so the scene's focus never holds it; the face asks the opening first, as the use key does
        glue = uncommented(code('aw_interact.c'))
        face = function(glue, 'static void face_frame(edict_t *p){')
        # the reading is focus_on_target's since DBG-INTERACT-FIND-LADDER-75, called by the face before the use
        look = function(glue, 'static int focus_on_target(edict_t *p,const char **name_out,unsigned *opening_out){')
        self.assertLess(look.index('opening=AW_OpeningFocusReference(NULL);'), look.index('}else if(ix.being){'))
        self.assertIn('focus=is_it(opening)?-1:AW_FOCUS_THING;', look)
        self.assertLess(face.index('focus=focus_on_target(p,&name,&opening);'), face.index('press_use();'))
        self.assertIn('opening?"the opening\'s own object, which the use key asks first"', face)
        opening = uncommented(code('aw_opening.c'))
        rule = function(opening, 'unsigned AW_OpeningFocusReference(const float *view)\n{')
        self.assertIn('edict_t *target=view?opening_target_from(view):opening_target();', rule)
        self.assertIn('v=GetEdictFieldValue(target,"aw_ref");', rule)
        self.assertNotIn('AW_Courtyard', rule)     # reads only: the ring is taken by the use key alone
        self.assertNotIn('AW_StoryTransition', rule)
        self.assertIn("else if(focus_rows[j].kind=='C' && focus_rows[j].reference!=AW_REF_COURTYARD_BARREL)"
                      "focus_rows[j].live=1;\n            else if(focus_rows[j].kind!='N')focus_rows[j].edict=1;",
                      uncommented(code('aw_inventory.c')))

    def test_a_line_meeting_the_targets_own_box_is_clear(self):
        glue = uncommented(code('aw_interact.c'))
        line = function(glue, 'static const char *line_blocker(edict_t *p,float *short_by){')
        self.assertIn('own=by>allow && (ix.being?e && ix.edict>0 && e==EDICT_NUM(ix.edict):own_hit(e,t.endpos));', line)
        self.assertIn('if(!AW_InteractLineBlocks(by,allow,own))return NULL;', line)
        hit = function(glue, 'static int own_hit(edict_t *e,const float *end){')
        self.assertIn('if(e && e!=sv.edicts)return is_it((unsigned)edict_ref(e));', hit)
        self.assertIn('if(end[k]<own->v.absmin[k] || end[k]>own->v.absmax[k])return 0;', hit)
        box = function(glue, 'static edict_t *own_box(void){')
        self.assertIn('if(ix.being || !ix.reference || ix.own_edict<0)return NULL;', box)
        self.assertIn('ix.half=0;ix.inside=0;ix.own_edict=0;', glue)   # looked up again in a new scene
        self.assertIn('int AW_InteractLineBlocks(float short_by,float allow,int own){return short_by>allow && !own;}',
                      code('aw_interact_rules.c'))

    def test_a_stall_beside_a_load_door_goes_to_its_front_first(self):
        glue = uncommented(code('aw_interact.c'))
        walk = function(glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        front = 'if(verdict==AW_IX_STALLED && front_next(p,what))return;'
        self.assertIn(front, walk)
        self.assertLess(walk.index('door_next(p,ix.aim)'), walk.index(front))
        self.assertLess(walk.index(front), walk.index('stall_next(p,ix.aim,what)'))
        self.assertLess(walk.index('if(ix.front==IX_FRONT_WALK){front_frame(p,cmd);return;}'),
                        walk.index('if(waiting(p,ix.aim,cmd))return;'))
        nxt = function(glue, 'static int front_next(edict_t *p,const char *what){')
        self.assertIn('if(ix.being || ix.kind!=AW_TPI_DOOR || !ix.measured || ix.box_from!=IX_BOX_DOOR || '
                      'ix.front!=IX_FRONT_NONE)return 0;', nxt)
        self.assertIn('if(!AW_InteractDoorFront(ix.lo,ix.hi,from,ix.front_at))return 0;', nxt)
        frame = function(glue, 'static void front_frame(edict_t *p,usercmd_t *cmd){')
        # the player's own keys and view: the forward key toward it, never a teleport
        self.assertIn('face_way(p,ix.front_at);', frame)
        self.assertIn('cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;', frame)
        self.assertIn('ix.front=IX_FRONT_DONE;', frame)
        # there only in front of the door's face or on its front, never by a route point's reach: on v0.0.75-dev8 that
        # reach (two frames of the walk) counted the front reached 25 short of it, where the walk began
        self.assertIn('feet_of(p,feet);', frame)
        self.assertIn('verdict=AW_InteractWalkJudge(&ix.walk,distance,AW_InteractFrontReached(ix.lo,ix.hi,feet,'
                      'ix.front_at)?distance:-1,1,', frame)
        self.assertNotIn('AW_RoutePointReach', frame)
        self.assertIn('#define AW_IX_FRONT_REACH 8.0f', code('aw_interact.h'))
        self.assertIn('int AW_InteractFrontReached(const float lo[3],const float hi[3],const float from[3],'
                      'const float at[3]);', code('aw_interact.h'))
        self.assertIn('return !AW_InteractDoorFront(lo,hi,from,spot);', code('aw_interact_rules.c'))
        for word in ('to_teleport', 'Cbuf_AddText', 'v.origin[0]=', 'v.origin[1]='):
            self.assertNotIn(word, frame, word)
        self.assertIn('if(ix.front)Q_snprintf(', function(glue, 'static void route_words(char *out,int size){'))
        header = code('aw_interact.h')
        for check in ('#define AW_IX_FRONT_RATIO 4.0f', '#define AW_IX_FRONT_INSET 4.0f', '#define AW_IX_FRONT_BACK 8.0f',
                      '#define AW_IX_FRONT_MIN 24.0f', '#define AW_IX_FRONT_MAX 40.0f',
                      'int AW_InteractDoorFront(const float lo[3],const float hi[3],const float from[3],float at[3]);'):
            self.assertIn(check, header)
        # the done line's route says so
        route = function(glue, 'static void route_words(char *out,int size){')
        self.assertIn('if(ix.stall_used)', route)
        self.assertIn('", the walk stopped %ld from it (in the way: %s) within the use "', route)
        self.assertIn('"key\'s reach %ld, its focus on it from there",(long)ix.stall_at,ix.stall_what,(long)ix.stall_reach',
                      route)

    def test_documented(self):
        doc = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        self.assertIn('56 for a door, as the use key reaches a door', doc)
        self.assertIn('within the use key\'s reach R, its focus on it from there', doc)
        # INTERACT-STALL-USE-FOCUS-NOT-TAKEN-75
        for words in ('`no use from where the walk stopped: D from it, beyond the use key\'s reach R for it, so its '
                      'focus is not asked`',
                      'the use key\'s focus from here is not it (from its aim point: KIND (reference N); from its ...: '
                      '...); the line to its aim point meets WHAT S short of it`',
                      'The focus is asked in the use key\'s own order: the opening\'s own object first',
                      '`the focus is it (the opening\'s own object, which the use key asks first)`',
                      'A line to an object that ends in the object\'s own collision box (or in the map within that box) '
                      'meets the object itself',
                      'the walk first goes to the door\'s front, straight out from the middle of its face on the '
                      'player\'s side (the player\'s own distance from the face plus 8, at least 24 and at most 40)',
                      '`by the door\'s front after a stall at its side`'):
            self.assertIn(words, doc, words)


class PlannedToTheDoorsUseBox(unittest.TestCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: on v0.0.75-dev4 the walk to the door of a yurt in Urshilaku Camp
    (ex_ashl_door_01, reference 129902) was planned to the door's placed point, the yurt's middle: the grid route ended
    at the point nearest it, on the far side from the flap, and the straight leg met the yurt's hide 102 from the door's
    use box (map vf0747, Exterior, cell -4,18, local 326 44 202, facing SE 134, tilt 0); the retries from there walked
    straight into it. A load door with its use box is planned to that box's middle, so the route ends at the grid point
    nearest the door itself and the straight rule is judged against it. People, creatures and everything else keep
    their placed points. Natively: tests/aga_goto_test.c plan_goal_checks."""

    def test_the_plan_takes_a_load_doors_use_box(self):
        glue = uncommented(code('aw_interact.c'))
        plan = function(glue, 'static void plan_route(edict_t *p){')
        rule = ('}else if(AW_InteractPlanGoal(ix.measured && ix.box_from==IX_BOX_DOOR && '
                '!strcmp(ix.aim_scene,sv.name),goal,\n                                     ix.lo,ix.hi,door)){')
        self.assertIn(rule, plan)
        # a person or creature first, as before: its live place; the box only for the others
        self.assertLess(plan.index('if(ix.being){'), plan.index(rule))
        self.assertIn('VectorCopy(door,goal);', plan)
        # in this scene only, before the global goal and the window are taken from it and before the plan
        self.assertLess(plan.index(rule), plan.index('if(!ix.map[0] && AW_WorldToSource(sv.name,goal,global)){'))
        self.assertLess(plan.index(rule), plan.index('kind=AW_PathfindPlan('))
        far = plan[plan.index('if(ix.far){'):plan.index('}else{')]
        self.assertNotIn('AW_InteractPlanGoal', far)
        self.assertIn('"%s: path: planned to its use box\'s middle, %ld from its placed point: the door the use key '
                      'takes"', plan)
        self.assertEqual(glue.count('AW_InteractPlanGoal('), 1)
        # the aim was measured before the plan: the keys stage asks it first
        keys = function(glue, 'static void keys_frame(edict_t *p){')
        self.assertLess(keys.index('if(!aim_now()){fail("missing reference","is not in this scene now");return;}'),
                        keys.index('if(start_walk(p) && ix.path)plan_route(p);'))
        rules = uncommented(code('aw_interact_rules.c'))
        goal = function(rules, 'int AW_InteractPlanGoal(')
        self.assertIn('at[0]=(lo[0]+hi[0])*.5f;at[1]=(lo[1]+hi[1])*.5f;at[2]=lo[2];', goal)
        self.assertIn('if(!door_box || !lo || !hi || hi[0]<lo[0] || hi[1]<lo[1] || hi[2]<lo[2]){', goal)

    def test_the_native_test_links_the_route_rules(self):
        test = (ROOT / 'tests' / 'aga_goto_test.c').read_text(encoding='utf-8')
        self.assertIn('#include "aw_pathfind.h"', test)
        self.assertIn('    plan_goal_checks();\n', test)
        self.assertIn("SRC / 'aw_pathfind_rules.c'", (ROOT / 'tests' / 'test_goto_interact.py').read_text(
            encoding='utf-8'))

    def test_documented(self):
        doc = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        self.assertIn('planned to its use box\'s middle, D from its placed point: the door the use key takes', doc)
        npc = ' '.join((ROOT / 'docs' / 'NPC_PATHFINDING.md').read_text(encoding='utf-8').split())
        self.assertIn('A load door is planned to by the middle of its use box', npc)


class HingedDoorCrosshairPositions(unittest.TestCase):
    """OPENING-PLAYED-FROM-RESTART-75: on v0.0.75-dev4 dbg interact on the census office's hall door (chargen door hall,
    reference 172860, a hinged door with no box of its own) faced its placed point, the foot of its hinge, 62 degrees
    down; the focus there was nothing and the use was refused (map census, Interior, cell "Seyda Neen, Census and
    Excise Office", local 57 47 64, facing NE 024, tilt 62). The next walk met the same door in its way and the use key
    took it at the first crosshair position, the view level. The face now tries those positions on such a door before
    the focus is called another's, and uses it only when the focus is that door. People, creatures, load doors and
    measured objects keep their own aim points. Natively: tests/aga_goto_test.c hinged_aim_checks."""

    def test_the_face_tries_the_positions_on_a_hinged_door(self):
        glue = uncommented(code('aw_interact.c'))
        face = function(glue, 'static void face_frame(edict_t *p){')
        rule = ('if(!ix.being && ix.hinge_try<AW_InteractHingedTries(ix.kind==AW_TPI_DOOR,ix.measured,hinged_target()) &&'
                '\n           here(placed) && AW_InteractHingedAim(ix.hinge_try,eye,placed,ix.aim)){'
                '\n            ix.hinge_try++;stage(IX_FACE);return;')
        self.assertIn(rule, face)
        # only while the focus is not it: after the aim points over a measured box, before the orbit and the failures
        self.assertLess(face.index('if(focus>=0){'), face.index(rule))
        self.assertLess(face.index('AW_InteractAimTry(ix.lo,ix.hi,eye,ix.aim_try+1,ix.aim)'), face.index(rule))
        restore = 'if(ix.hinge_try && !ix.measured)here(ix.aim);'
        self.assertLess(face.index(rule), face.index(restore))
        self.assertLess(face.index(restore), face.index('if(orbit && orbit_on(p,focus,name))return;'))
        self.assertLess(face.index(restore), face.index('fail("refused",'))
        # the use only once the focus is that door, by its row (the same check as before; focus_on_target's since
        # DBG-INTERACT-FIND-LADDER-75, read by the face before the positions)
        look = function(glue, 'static int focus_on_target(edict_t *p,const char **name_out,unsigned *opening_out){')
        self.assertIn('else if(focus==AW_FOCUS_HINGED)AW_HingedDoorAimed(&aimed,NULL,NULL,0,NULL,NULL,NULL);', look)
        self.assertIn('if(aimed && (aimed==ix.reference || aimed==AW_InteractRefOther(ix.reference)))focus=-1;', look)
        self.assertLess(face.index('focus=focus_on_target(p,&name,&opening);'), face.index(rule))
        # its distance stays its placed point's, in the one measure (reach_of)
        reach = function(glue, 'static float reach_of(const float *eye){')
        self.assertIn('return AW_TpReach(eye,!ix.being && ix.hinge_try && here(placed)?placed:ix.aim,ix.half);', reach)
        self.assertIn('", the crosshair on the door at ":""', face)
        self.assertIn('ix.hinge_try?hinge_words():""', face)
        hinged = function(glue, 'static int hinged_target(void){')
        self.assertIn('if(ix.kind!=AW_TPI_DOOR || !ix.reference)return 0;', hinged)
        self.assertIn('AW_HingedDoorRow((unsigned)ix.reference)>=0', hinged)
        # every face starts from its placed point and the first position again
        to_face = function(glue, 'static void to_face(edict_t *p,const char *how){')
        self.assertIn('if(ix.hinge_try && !ix.measured)here(ix.aim);', to_face)
        self.assertIn('ix.aim_try=0;ix.hinge_try=0;ix.backing=0;', to_face)
        self.assertIn('"position%s on the door tried",ix.hinge_try', function(glue, 'static const char *tried_words(void){'))

    def test_the_rule(self):
        rules = uncommented(code('aw_interact_rules.c'))
        tries = function(rules, 'int AW_InteractHingedTries(')
        self.assertIn('return door && !measured && hinged?AW_IX_WAYDOOR_AIMS:0;', tries)
        aim = function(rules, 'int AW_InteractHingedAim(')
        self.assertIn('if(!AW_InteractDoorAim(k,&turn,&tilt))return 0;', aim)
        self.assertIn('Q_SinCosDeg(yaw+turn,&s,&c);Q_SinCosDeg(tilt,&ts,&tc);', aim)
        # the 68040's rule: no libm trigonometry in the engine's rules
        for name in ('sin(', 'cos(', 'tan(', 'atan2(', 'asin(', 'acos('):
            self.assertNotIn(' ' + name, aim, name)
            self.assertNotIn('=' + name, aim, name)

    def test_documented(self):
        doc = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        self.assertIn('A hinged door that is the target itself and has no box of its own', doc)
        self.assertIn('the crosshair on the door at position N of 12', doc)
        self.assertIn('its placed point and N crosshair positions on the door tried', doc)


class MovedByAScript(unittest.TestCase):
    """DBG-INTERACT-MOVED-ACTOR-HOME-PLACEMENT-75: a person or creature a script moved (PositionCell; Caius Cosades'
    orders put Mehra Milo, placed in the Library of Vivec, into the Ministry of Truth's Holding Cells) is sought where
    its change row puts it. The rule is aga_goto_test.c moved_checks; here, the command asks it before the run starts,
    with the row of either form of the reference and the edict of it in the scene in play, and the two ends."""

    def test_the_command_asks_the_change_row_before_the_run_starts(self):
        glue = uncommented(code('aw_interact.c'))
        command = function(glue, 'static void command(int use){')
        for check in ('moved=AW_ActorsMovedPlace((unsigned)ix.reference,&room) ||',
                      '(other!=ix.reference && AW_ActorsMovedPlace((unsigned)other,&room));',
                      'if(live_actor(e) && (edict_ref(e)==ix.reference || edict_ref(e)==other))found=e;',
                      'switch(AW_InteractMovedTarget(ix.being,moved,room,AW_ActorsRoom(),alive)){'):
            self.assertIn(check, command, check)
            self.assertLess(command.index(check), command.index('stage(IX_KEYS);'), check)
        # here: the edict where it stands is the target (its map and point; outdoors the island's), no placement
        here = command[command.index('case AW_IX_MOVED_HERE:'):command.index('case AW_IX_MOVED_GONE:')]
        self.assertIn('if(room){Q_snprintf(ix.map,sizeof(ix.map),"%s",sv.name);VectorCopy(found->v.origin,ix.point);}',
                      here)
        self.assertIn('else{ix.map[0]=0;VectorCopy(g,ix.point);}', here)
        self.assertIn('ix.edict=NUM_FOR_EDICT(found);', here)
        # gone or elsewhere: the run ends before any stage, so neither the walk nor the teleport starts
        for case, reason in (('case AW_IX_MOVED_GONE:', 'fail("missing reference",'),
                             ('case AW_IX_MOVED_AWAY:', 'fail("not reached",')):
            end = command[command.index(case):command.index('default:break;')]
            self.assertIn(reason, end, case)
            self.assertIn('return;', end, case)
        self.assertNotIn('to_teleport', command)
        self.assertIn('#include "aw_actors.h"', code('aw_interact.c'))


class DoorIntoItsOwnMap(unittest.TestCase):
    """INTERACT-SAME-MAP-DOOR-NOTHING-HAPPENED-75: a load door whose destination is in its own room (the St. Olms Haunted
    Manor's door 182002, map voi010, Interior, "Vivec, St. Olms Haunted Manor", local 208 -64 -128, to 8145 -265 -427 in
    that room; Morrowind.esm) loads its map again under the same name (aw_scene.c use_link, load_scene), so the watch,
    which keyed another scene on the map's name alone, said nothing happened after the load. The load the watch sees
    since the use is now kept and is the door used. The rule is aga_goto_test.c change_checks; here, the glue."""

    def test_the_watch_keeps_the_load_it_saw_and_judges_with_it(self):
        glue = uncommented(code('aw_interact.c'))
        used = function(glue, 'static void used_frame(edict_t *p,usercmd_t *cmd){')
        keep, watch = 'if(now.loading)ix.loaded=1;', 'if(now.loading){ix.stage_at=realtime;ix.watched=0;ix.frames=0;return;}'
        self.assertLess(used.index('look(&now);'), used.index(keep))
        self.assertLess(used.index(keep), used.index(watch))
        self.assertLess(used.index(watch), used.index('now.loaded=ix.loaded;'))
        self.assertLess(used.index('now.loaded=ix.loaded;'), used.index('ix.bits|=AW_InteractChanges(&ix.before,&now);'))
        # cleared at each use, and never carried by a look of its own (the use's BEFORE has none)
        face = function(glue, 'static void face_frame(edict_t *p){')
        self.assertLess(face.index('ix.used_frame=host_framecount;ix.loaded=0;'), face.index('stage(IX_USED);'))
        self.assertIn('s->loaded=0;', function(glue, 'static void look(aw_ix_seen_t *s){'))
        rules = function(uncommented(code('aw_interact_rules.c')),
                         'unsigned AW_InteractChanges(const aw_ix_seen_t *b,const aw_ix_seen_t *n){')
        self.assertIn('if(!b || !n || n->loading)return 0;', rules)
        self.assertIn('if(n->scene!=b->scene || n->loaded)bits|=AW_IX_DOOR_USED;', rules)
        self.assertIn('int loading,loaded;', code('aw_interact.h'))


class PointOnTheWay(unittest.TestCase):
    """GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75: dbg goto point X Y Z, a place on the way with no object. On v0.0.75-dev8 the
    walk to the Balmora signpost east of Seyda Neen (reference 363600) went straight through cell -1,-9, which has no
    path grid, into the rocks north of the road (map seyda, Exterior, cell -1,-9, local 1909 599 144, global -3624 -69280
    578, facing E 110, tilt 0), four times; the road bends south round them, and a macro walks it by its points. The
    words and the verdict: aga_goto_test.c words_checks and point_checks. Here, the glue: the point is a row of its own
    in the one start, walked by the WALK stage's spot_frame and there within a route point's reach, never faced, used or
    teleported to."""

    def test_one_start_a_row_with_no_object(self):
        glue = uncommented(code('aw_interact.c'))
        command = function(glue, 'static void command(int use){')
        refuse = 'if(a.point && use){say("interact: a point has nothing to use;'
        # refused before a run that goes on is interrupted
        self.assertLess(command.index(refuse), command.index('if(ix.stage)fail("interrupted","a new dbg'))
        self.assertLess(command.index('if(a.point){point_row(&a,&row);count=1;}'),
                        command.index('else if(!find_row(use,&a,p,&row,&count))return;'))
        self.assertLess(command.index('else if(!find_row('), command.index('memset(&ix,0,sizeof(ix));'))
        self.assertLess(command.index('ix.spot=a.point;'), command.index('stage(IX_KEYS);'))
        row = function(glue, 'static void point_row(const aw_ix_args_t *a,aw_tp_place_t *row){')
        self.assertIn('memset(row,0,sizeof(*row));', row)
        self.assertIn('row->kind=-1;', row)
        self.assertIn('if(!outdoors())Q_snprintf(row->map,sizeof(row->map),"%s",sv.name);', row)
        # the id table is read only for a record id or a reference
        self.assertIn('size=COM_FOpenFile((char *)ids_path,&f);',
                      function(glue, 'static int find_row(int use,aw_ix_args_t *a,edict_t *p,aw_tp_place_t *row,'
                                     'long *count){'))
        self.assertNotIn('COM_FOpenFile', command)

    def test_walked_and_reached_as_a_route_point(self):
        glue = uncommented(code('aw_interact.c'))
        keys = function(glue, 'static void keys_frame(edict_t *p){')
        self.assertIn('if(is_here && !ix.being && !ix.spot && (AW_ObjectDisabled(', keys)
        point = 'if(ix.spot){if(start_walk(p) && ix.path)plan_route(p);return;}'   # round 3: asked before it sets out
        self.assertLess(keys.index('if(!aim_now())'), keys.index(point))
        self.assertLess(keys.index(point), keys.index('stand=stand_now(p);'))
        walk = function(glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        self.assertLess(walk.index('track(p);'), walk.index('if(ix.spot){spot_frame(p,cmd);return;}'))
        self.assertLess(walk.index('if(ix.spot){spot_frame(p,cmd);return;}'), walk.index('line_blocker('))
        spot = function(glue, 'static void spot_frame(edict_t *p,usercmd_t *cmd){')
        self.assertIn('reach=AW_RoutePointReach(p->v.maxs[0],walk_speed(),(float)host_frametime);', spot)
        self.assertIn('verdict=AW_InteractPointJudge(&ix.walk,distance,reach,ix.cross,realtime);', spot)
        self.assertIn('finish("reached",how);', spot)
        self.assertIn('if(verdict==AW_IX_STALLED && door_next(p,ix.aim))return;', spot)
        self.assertIn('if(verdict==AW_IX_STALLED && stall_next(p,ix.aim,what))return;', spot)
        self.assertIn('cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;', spot)
        for never in ('to_face', 'stall_use', 'press_use', 'front_next', 'AW_IX_AUTO'):
            self.assertNotIn(never, spot, never)
        # never a teleport in the honest lane: its two teleports sit behind the lane's rule alone, which gives a point
        # one only in the assisted lane (MSQ-ASSISTED-LANE-75 since 30faf5331: tests/aga_goto_test.c lane_checks,
        # tests/test_lane.py; up to it no teleport at all here)
        rest = spot
        for _ in range(2):
            a = rest.index('if(falls_back()){')
            b = rest.index('to_teleport();return;\n', a) + len('to_teleport();return;\n')
            rest = rest[:a] + rest[b:]
        self.assertNotIn('to_teleport', rest)
        self.assertNotIn('falls_back', rest)
        rules = function(uncommented(code('aw_interact_rules.c')), 'int AW_InteractArgs(int argc,char **argv,aw_ix_args_t *out){')
        self.assertIn('return !(out->point && (out->how==AW_IX_TP || out->how==AW_IX_AUTO || out->how==AW_IX_FLY || '
                      'out->noorbit));', rules)

    def test_counted_by_the_four_checks_never_on_the_level_alone(self):
        # GOTO-POINT-COUNTED-WHILE-BLOCKED-75: up to v0.0.75-dev12 the point was "reached" on the level alone, a walk
        # without path on another floor (its height only said in the line) and in the air over it (a macro's walk off
        # a bridge). Now the four checks (aw_pathfind.h AW_RoutePointCredit, aga_pathfind_test.c body_checks) decide:
        # the judge is told no reach (never ARRIVED) for a place not counted
        spot = function(uncommented(code('aw_interact.c')), 'static void spot_frame(edict_t *p,usercmd_t *cmd){')
        # (a waypoint walk that follows the ground judges its point at the player's own height, ground_at; any other
        # point as it is: AWPOINT-FOLLOWGROUND-77)
        credit = ('credit=point_credit(p,ground_at(p,ix.aim,level),1,NULL,IX_SPOT_KEY,ground_expect(p,ix.aim),distance,'
                  'reach,&c,\n                        &diag);')
        self.assertIn(credit, spot)
        self.assertLess(spot.index(credit), spot.index('if(!AW_PF_COUNTS(credit))reach=-1;'))
        self.assertLess(spot.index('if(!AW_PF_COUNTS(credit))reach=-1;'),
                        spot.index('verdict=AW_InteractPointJudge(&ix.walk,distance,reach,ix.cross,realtime);'))
        # another floor: a path run plans its way there, then stops by name; a walk without path stops by name when
        # stalled: "not reached", never "reached" (a waypoint walk that follows the ground has no other floor: its
        # point is at the player's own height, AWPOINT-FOLLOWGROUND-77)
        self.assertIn('floor_off=!ix.ground && (diag==AW_PF_CREDIT_FLOOR || (diag==AW_PF_CREDIT_SURFACE && '
                      'c.surface==AW_PF_SURF_OTHER));', spot)
        stalled = spot.index('if(verdict!=AW_IX_GOING){')
        self.assertLess(spot.index('if((floor_off || ledge) && ix.path){'), spot.index('if(verdict==AW_IX_ARRIVED){'))
        self.assertLess(stalled, spot.index('if(floor_off){\n            fail("not reached"'))
        # (GOTO-VALIDATED-ROUTE-RECOVERY-77: the blocked end's words, offered to the recovery before the walk ends)
        self.assertLess(spot.index('if(floor_off){\n            fail("not reached"'),
                        spot.index('Q_snprintf(end,sizeof(end),"the walk to the point stopped'))
        # in the air or held by an arrival: no stall counted (the walk's limit still runs), the forward key let go over it
        self.assertIn('landing=diag==AW_PF_CREDIT_STATE && (c.state==AW_BODY_AIRBORNE || c.state==AW_BODY_TRANSITION);',
                      spot)
        self.assertIn('if(landing)ix.walk.best_at=realtime;', spot)
        self.assertLess(spot.index('cmd->forwardmove=walk_speed();cmd->sidemove=0;cmd->upmove=0;'),
                        spot.index('if(landing && (c.flat<=c.reach || (c.near>=0 && c.near<=c.at))){cmd->forwardmove=0;'
                                   'return;}'))
        # the reached line says the height and the state it was counted in
        self.assertIn('AW_BodyStateName(c.state));', spot)

    def test_listed_and_documented(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        row = [l for l in catalogue.splitlines() if '|goto|aw_goto|' in l][0]
        self.assertIn('/ point X Y Z,', row)
        self.assertIn('point (walked)', row)
        self.assertIn('dbg goto point X Y Z [walk|run] [path]: a place, no object',
                      function(uncommented(code('aw_interact.c')), 'static void usage(int use){'))
        doc = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        section = ' '.join(doc[doc.index('### Go to and use'):doc.index('## Which interface does what?')].split())
        for words in ('`dbg goto point X Y Z [walk|run] [path]` (since v0.0.75)', "the debug HUD's `global`",
                      'within a route point\'s reach of it on the level', '`dbg interact` refuses a point',
                      'always a real walk, never a teleport', '`goto: done: reached: point X Y Z'):
            self.assertIn(words, section, words)
        self.assertIn('dbg goto point X Y Z [walk|run] [path]', code('aw_interact.h'))


class UsedFromTheUseReach(unittest.TestCase):
    """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75 (v0.0.76-dev1): dbg rest N bed REF, dbg levelup bed REF and dbg levelup read REF
    use the bed or the book only from within the use key's reach in the honest lane, said with the distance; up to
    v0.0.76-dev1 from anywhere on the map, so a rung that never walked there read as played. The words and the verdict
    run natively (tests/aga_goto_test.c range_checks, Rules above); dbg rest's refusal before the window and its line
    (tests/aga_wait_test.c, test_aga_native_source)."""

    def test_the_measure_is_the_use_keys_own(self):
        glue = uncommented(code('aw_interact.c'))
        use = function(glue, 'int AW_InteractUseRange(unsigned long reference,const char *what,char *words,int size){')
        for words in ('eye_of(p,eye);', 'distance=AW_PlacedEyeDistance((unsigned)reference,eye);',
                      'distance=AW_PlacedEyeDistance((unsigned)other,eye);', 'AW_TpMapBox(reference,lo,hi)',
                      'distance=AW_BoxAim(eye,centre,(const float (*)[3])axis,aim);',
                      'reach=AW_InteractReachNow(0,0,AW_InteractUseReach(0,0,AW_ActivateDistance()),AW_SceneUseExtra());',
                      'return AW_InteractRangeWords(lane==AW_IX_LANE_ASSISTED,distance,reach,what,reference,words,size);'):
            self.assertIn(words, use, words)
        inventory = uncommented(code('aw_inventory.c'))
        near = function(inventory, 'float AW_PlacedEyeDistance(unsigned reference,const float eye[3]){')
        for words in ('focus_refresh(p);', 'row->edict || row->kind==\'A\' || row->hidden', 'AW_ObjectDisabled(row->reference)',
                      'hit=focus_board_ray(focus_board_axis[b],at,eye,dir);', 'hit=aw_placed_ray(row->drawn,eye,dir);',
                      'hit=aw_room_ray(row->reference,eye,dir);', 'return hit>=0 && hit<length?hit:length;'):
            self.assertIn(words, near, words)

    def test_each_command_asks_before_it_uses(self):
        wait = function(uncommented(code('aw_wait.c')), 'static void debug_start(int sleeping)\n{')
        ask = wait.index('if(!AW_InteractUseRange(bed,"bed",reach,sizeof(reach))){Con_Printf("%s: REFUSED: %s\\n",name,'
                         'reach);return;}')
        self.assertLess(ask, wait.index('if(!AW_RestOpen(bed)){'))
        self.assertIn('Con_Printf("%s reach: %s\\n",name,reach);', wait)
        self.assertLess(wait.index('if(bed){'), ask)
        levelup = uncommented(code('aw_levelup.c'))
        command = function(levelup, 'static void levelup_command(void)\n{')
        read = command[command.index('if(!Q_strcasecmp((char *)w,"read")){'):command.index('if(!Q_strcasecmp((char *)w,"check")){')]
        self.assertLess(read.index('if(!AW_InteractUseRange(ref,"book",reach,sizeof(reach))){Con_Printf("dbg levelup read: '
                                   'REFUSED: %s\\n",reach);return;}'), read.index('aw_book_reader((unsigned)ref)'))
        bed = command[command.index('if(!Q_strcasecmp((char *)w,"bed")){'):]
        self.assertLess(bed.index('if(!AW_InteractUseRange(ref,"bed",reach,sizeof(reach))){Con_Printf("dbg levelup bed: '
                                  'REFUSED: %s\\n",reach);return;}'), bed.index('if(!AW_RestOpen(ref))'))
        # nothing else in either file opens the rest window for a bed or a reader for a placed book
        self.assertEqual(levelup.count('AW_RestOpen('), 1)
        self.assertEqual(levelup.count('aw_book_reader('), 1)
        self.assertEqual(uncommented(code('aw_wait.c')).count('AW_RestOpen(bed)'), 1)

    def test_listed_and_documented(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        for key in ('|rest|aw_rest_hours|', '|levelup|aw_levelup|'):
            row = [l for l in catalogue.splitlines() if key in l][0]
            self.assertIn('within the use reach', row, key)
        rest = (ROOT / 'docs' / 'RESTING.md').read_text(encoding='utf-8')
        self.assertIn('within the use reach', rest)


class PastTheRunningMapsTerrain(unittest.TestCase):
    """GOTO-AVOIDANCE-ONE-SIDE-ONLY-75, case 1: on v0.0.76-dev1 leg 6 of the main quest's first rung stood on its point
    (dbg goto point -5648 -45488 323 run path) and stopped "0 from it, in the way: nothing (it is overhead or
    underfoot)", four tries, at map vf0930, Exterior, cell -1,-6 (Ascadian Isles Region), local -387 1939 97, global
    -5647 -45490 389, facing N 000, tilt 0. The type 1 crossing before it had streamed cell -1,-6 (the frame vf0931) in
    and kept the running map vf0930, whose terrain ends 44 short of the point: here() read the map's terrain alone, so
    the walk to it was a walk toward another map, which ends only at a map border it never crossed. Since: the ground in
    play counts the frames the CHIM window holds, the walk toward another map ends reached at a point it stands on, and
    a stall whose box sweeps ahead clear names the ground (a slope too steep, a step too high, a drop). Natively:
    tests/aga_goto_test.c in_play_checks (the rules, with the image's numbers)."""

    def test_here_and_the_grid_read_the_ground_in_play(self):
        glue = uncommented(code('aw_interact.c'))
        here = function(glue, 'static int here(float *local){')
        self.assertIn('return AW_SourceToWorld(sv.name,ix.point,local) && AW_PathfindInPlay(local);', here)
        self.assertNotIn('AW_WorldContains', here)
        pathfind = uncommented(code('aw_pathfind.c'))
        self.assertIn('g.ok[k]=AW_SourceToWorld(sv.name,g.at[k],local) && AW_PathfindInPlay(local);', pathfind)
        play = function(pathfind, 'int AW_PathfindInPlay(const float *local){')
        self.assertIn('if(AW_WorldContains(sv.name,local))return AW_RouteInPlay(1,0,0);', play)
        self.assertIn('window=ChimChunks_WindowCell(local,&cx,&cy,&held);', play)
        self.assertIn('return AW_RouteInPlay(0,window,held);', play)
        rule = function(uncommented(code('aw_pathfind_rules.c')), 'int AW_RouteInPlay(int in_map,int window,int held){',
                        end='}\n')
        self.assertIn('return in_map || (window && held);', rule)

    def test_the_walk_toward_another_map_ends_reached_at_its_point(self):
        glue = uncommented(code('aw_interact.c'))
        far = function(glue, 'static void far_frame(edict_t *p,usercmd_t *cmd){')
        at_point = 'if(far_at_point(p,at,distance))return;'
        self.assertIn(at_point, far)
        # before the walk's judge, its stall and the blocked end: the point it stands on is judged first
        self.assertLess(far.index('distance=flat_to(p,at);'), far.index(at_point))
        self.assertLess(far.index(at_point), far.index('verdict=AW_InteractLongWalkJudge(&ix.walk,distance,-1,1,'
                                                       'realtime);'))
        self.assertLess(far.index(at_point), far.index('what=walk_blocker(p,at);'))
        check = function(glue, 'static int far_at_point(edict_t *p,const float *at,float distance){')
        self.assertIn('if(!ix.spot || distance>reach)return 0;', check)
        # (at the player's own height on a waypoint walk that follows the ground, ground_at: AWPOINT-FOLLOWGROUND-77)
        self.assertIn('credit=point_credit(p,ground_at(p,at,level),1,NULL,IX_SPOT_KEY,ground_expect(p,at),distance,'
                      'reach,&c,&diag);', check)
        self.assertIn('if(AW_InteractFarAtPoint(ix.spot,distance,reach,AW_PF_COUNTS(credit))){', check)
        self.assertIn('finish("reached",how);', check)
        # another floor: its floor's way planned (the height counted), then ended by name, as spot_frame
        self.assertIn('if(ix.lr_stalls<AW_LR_REPLANS){ix.lr_stalls++;ix.lr_floor=1;'
                      'lr_target(p,"its point is on another floor");return 1;}', check)
        self.assertIn('fail("not reached","%ld from it on the level but %ld %s it: another floor",', check)
        rule = function(uncommented(code('aw_interact_rules.c')),
                        'int AW_InteractFarAtPoint(int spot,float flat,float reach,int counts){')
        self.assertIn('return spot && counts && reach>0 && flat>=0 && flat<=reach;', rule)

    def test_a_clear_sweep_names_the_ground_ahead(self):
        glue = uncommented(code('aw_interact.c'))
        blocker = function(glue, 'static const char *walk_blocker(edict_t *p,const float *to){')
        self.assertIn('kind=AW_PathfindWayAhead(p,to,IX_AHEAD,&blocker);', blocker)
        self.assertIn('if((words=AW_InteractGroundWords(kind))!=NULL)return words;', blocker)
        self.assertLess(blocker.index('if(t.fraction>=1){'), blocker.index('kind=AW_PathfindWayAhead('))
        self.assertNotIn('a step too high, a slope, or the controls held', blocker)
        ahead = function(uncommented(code('aw_pathfind.c')),
                         'int AW_PathfindWayAhead(edict_t *p,const float to[3],float ahead,int *blocker){')
        self.assertIn('lr_probes(p,MOVE_NOMONSTERS);', ahead)
        self.assertIn('kind=AW_LocalWalk(&lr_io,p->v.origin,d,ahead<len?ahead:len,AW_LR_STEP,end,&b,NULL);', ahead)
        words = function(uncommented(code('aw_interact_rules.c')), 'const char *AW_InteractGroundWords(int kind){')
        for kind in ('AW_LR_STEEP', 'AW_LR_RISE', 'AW_LR_DROP', 'AW_LR_WATER', 'AW_LR_UNLOADED'):
            self.assertIn('case %s:return "' % kind, words)

    def test_documented(self):
        doc = ' '.join((ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8').split())
        self.assertIn('a frame the window holds is in play', doc)
        self.assertIn('no map border crossed, MAP in play', doc)
        self.assertIn('a slope too steep to walk (its floor steeper than the walkable 46.4 degrees)', doc)
        cost = ' '.join((ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8').split())
        self.assertIn('the ground ahead judged by the step rule', cost)


if __name__ == '__main__':
    unittest.main()
