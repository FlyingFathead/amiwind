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
           'nothing happened')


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
            'aga_goto_test.c', [SRC / 'aw_interact_rules.c', SRC / 'aw_listbox_rules.c', SRC / 'mathlib.c'],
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
        self.assertLess(tp.index('AW_TpIdBusy(&ix.tp_runs);'), tp.index('Cbuf_AddText(line);'))
        self.assertIn('"aw_tp_id \\"%s\\" %ld\\n",ix.id,ix.copy', tp)
        self.assertIn('ix.teleported=1;', tp)
        wait = function(glue, 'static void tp_frame(edict_t *p){')
        self.assertIn('if(runs==ix.tp_runs || busy || AW_SceneStarting() || cls.signon!=SIGNONS){', wait)
        self.assertEqual(glue.count('ix.teleported=1;'), 1)
        self.assertIn('return ix.teleported?"teleport-assisted":ix.route==IX_RK_GRID?"waypoint-assisted":"full gameplay";',
                      glue)
        # dbg tp id counts every run before anything else, and is on its way only while its arrival is wanted
        tpid = uncommented(code('aw_tpplaces.c'))
        command = function(tpid, 'static void tp_id_command(void){')
        self.assertTrue(command.split('\n')[3].strip() == 'tpid_runs++;', command[:300])
        self.assertIn('int AW_TpIdBusy(unsigned long *runs){\n    if(runs)*runs=tpid_runs;\n'
                      '    return tpid.active && tpid.stage==TPID_GOING && want.active;\n}', tpid)
        self.assertEqual(tpid.count('tpid_runs++;'), 1)

    def test_the_use_is_the_activate_keys_command_once_the_focus_is_it(self):
        glue = uncommented(code('aw_interact.c'))
        face = function(glue, 'static void face_frame(edict_t *p){')
        self.assertEqual(glue.count('Cbuf_AddText("+aw_use\\n-aw_use\\n");'), 1)
        use = face.index('Cbuf_AddText("+aw_use\\n-aw_use\\n");')
        # the frame's focus first: a being by the use key's own actor pick, a door and an object by the reference the
        # focus holds
        for check in ('focus=AW_SceneFocusKind();', 'actor=focus==AW_FOCUS_ACTOR?AW_ActivateActor(p,cl.viewangles):NULL;',
                      'if(focus==AW_FOCUS_DOOR)AW_SceneAimedLoadDoor(&aimed,NULL,NULL,0);',
                      'else if(focus==AW_FOCUS_HINGED)AW_HingedDoorAimed(&aimed,NULL,NULL,0,NULL,NULL,NULL);',
                      'aimed=AW_PlacedAimReference();', 'if(focus>=0){', 'look(&ix.before);'):
            self.assertLess(face.index(check), use, check)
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
        used = function(glue, 'static void used_frame(edict_t *p){')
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
        face = function(glue, 'static void face_frame(edict_t *p){')
        self.assertLess(face.index('if((!name || !*name) && focus==AW_FOCUS_THING)name=AW_PlacedAimName();'),
                        face.index('if(ix.being){'))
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
        self.assertIn('if(ix.box_from!=IX_BOX_FOCUS)AW_BoxFromBounds(lo,hi,ix.box_centre,ix.box_axis);', measure)
        self.assertIn('enum {IX_BOX_NONE,IX_BOX_FOCUS,IX_BOX_ROOM,IX_BOX_PLACED,IX_BOX_DOOR,IX_BOX_KINDS};', glue)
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
        """The player's view tilts 70 up and 80 down (cl_input.c CL_AdjustAngles, in_amiga.c); every automated aim
        allows that whole range, none a narrower one of its own (the stand rule's was 60 up and 70 down)."""
        for name in ('cl_input.c', 'in_amiga.c'):
            text = code(name)
            self.assertRegex(text, r'if \(cl\.viewangles\[PITCH\] > 80\)\s*cl\.viewangles\[PITCH\] = 80;', name)
            self.assertRegex(text, r'if \(cl\.viewangles\[PITCH\] < -70\)\s*cl\.viewangles\[PITCH\] = -70;', name)
        header = code('aw_interact.h')
        for line in ('#define AW_IX_VIEW_DOWN 80', '#define AW_IX_VIEW_UP 70', '#define AW_IX_TILT_DOWN AW_IX_VIEW_DOWN',
                     '#define AW_IX_TILT_UP AW_IX_VIEW_UP'):
            self.assertIn(line, header)
        self.assertIn('*pitch=p<-AW_IX_VIEW_UP?-AW_IX_VIEW_UP:p>AW_IX_VIEW_DOWN?AW_IX_VIEW_DOWN:p;',
                      code('aw_interact_rules.c'))
        aimat = code('aw_aimat.h')
        self.assertIn('#define AW_AIMAT_PITCH_MIN (-70.0f)', aimat)
        self.assertIn('#define AW_AIMAT_PITCH_MAX 80.0f', aimat)
        tp = function(code('aw_listbox_rules.c'), 'float AW_TpPitch(const float *eye,const float *at) {')
        self.assertIn('if(pitch<-70)pitch=-70;', tp)
        self.assertIn('if(pitch>80)pitch=80;', tp)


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

    def test_the_run_holds_while_the_player_is_down(self):
        glue = uncommented(code('aw_interact.c'))
        self.assertIn('static int player_down(void){return aw_combat_input_locked && aw_combat_input_locked();}', glue)
        self.assertIn('aw_combat_input_locked=input_locked;', code('aw_combat.c'))
        frame = function(glue, 'static void ix_frame(usercmd_t *cmd){')
        self.assertLess(frame.index('if(down_hold(cmd))return;'), frame.index('switch(ix.stage){'))
        hold = function(glue, 'static int down_hold(usercmd_t *cmd){')
        for check in ('if(ix.stage!=IX_WALK && ix.stage!=IX_ROUTE && ix.stage!=IX_FACE && ix.stage!=IX_ORBIT)return 0;',
                      'cmd->forwardmove=cmd->sidemove=cmd->upmove=0;', 'realtime>ix.down_at+IX_DOWN_WAIT',
                      'fail("interrupted",', 'if(ix.stage==IX_FACE){ix.aim_try=0;stage(IX_FACE);return 1;}',
                      'AW_InteractWalkStart(&ix.walk,realtime);'):
            self.assertIn(check, hold, check)


class OneLineEachEnd(unittest.TestCase):
    """Every run ends in one done line, with the place and the run's kind; every failure is named."""

    def test_every_end_names_the_place_and_the_kind(self):
        glue = uncommented(code('aw_interact.c'))
        finish = function(glue, 'static void finish(const char *outcome,const char *detail){')
        self.assertIn('place_words(p,place,sizeof(place));', finish)
        self.assertIn('say("%s: done: %s: %s %s; at %s; %s; route %s",verb(),outcome,ix.label,detail,place,run_kind(),'
                      'route);', finish)
        self.assertIn('ix.stage=IX_OFF;aw_interact_frame=NULL;', finish)
        self.assertIn('Q_snprintf(outcome,sizeof(outcome),"failed: %s",reason);',
                      function(glue, 'static void fail(const char *reason,const char *fmt,...){'))
        for reason in REASONS:
            self.assertIn('fail("%s",' % reason, glue, reason)
        self.assertIn('say("%s: done: failed: not found: %s; at %s"', glue)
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
        self.assertIn('#define AW_IX_FX 32 ', code('aw_interact.h'))
        self.assertIn('#define AW_EFFECTS_PLAYER 32 ', code('aw_effects.h'))

    def test_quiet_changes_never_end_or_shorten_the_watch(self):
        glue = uncommented(code('aw_interact.c'))
        used = function(glue, 'static void used_frame(edict_t *p){')
        self.assertIn('if((ix.bits&~AW_IX_QUIET) && !ix.first_change)ix.first_change=realtime;', used)
        self.assertNotIn('if(ix.bits && !ix.first_change)', used)
        self.assertIn('#define AW_IX_QUIET (AW_IX_NOTICE|AW_IX_EFFECT)', code('aw_interact.h'))
        rules = uncommented(code('aw_interact_rules.c'))
        self.assertIn('return (bits&(AW_IX_DOOR_USED|AW_IX_DIALOGUE|AW_IX_CONTAINER|AW_IX_BOOK|AW_IX_MESSAGE))!=0;',
                      rules)
        # told last, in this order, after every outcome told before
        self.assertIn('"item taken","lever moved","door opened","door closed","message box","notice",'
                      '"magic effect on the player"};', rules)
        # a locked door that stayed shut stays refused, the notice with it told after "also"
        self.assertIn('if(ix.locked && !(ix.bits&~AW_IX_QUIET))main=0;', used)

    def test_the_done_line_carries_the_notice_and_the_effects_words(self):
        glue = uncommented(code('aw_interact.c'))
        used = function(glue, 'static void used_frame(edict_t *p){')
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
        self.assertEqual(len(re.findall(r'aw_interact_frame=ix_frame;', glue)), 1)
        self.assertIn('aw_interact_frame=ix_frame;', function(glue, 'static void command(int use){'))

    def test_new_game_stops_a_run(self):
        glue = uncommented(code('aw_interact.c'))
        self.assertIn('AW_ResetRegister("dbg goto and interact",interact_reset,interact_digest);', glue)
        reset = function(glue, 'static void interact_reset(int new_game){')
        self.assertIn('if(ix.run_held)Cbuf_AddText("-speed\\n");', reset)
        self.assertIn('memset(&ix,0,sizeof(ix));aw_interact_frame=NULL;', reset)
        self.assertIn('{void AW_InteractInit(void);AW_InteractInit();}', uncommented(code('aw_debug.c')))
        self.assertIn('Cmd_AddCommand("aw_goto",goto_command);', glue)
        self.assertIn('Cmd_AddCommand("aw_goto_use",use_command);', glue)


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
        for words in ('`dbg goto ID [N] [walk|run|tp|auto] [path]`', '`dbg goto ref REFERENCE', '`full gameplay`',
                      '`teleport-assisted`', 'waitfor line "interact: done" timeout 120', 'one test of a pointer',
                      '`noorbit`', 'orbit stand', 'crouched', 'sneak key'):
            self.assertIn(words, section, words)
        for reason in REASONS:
            self.assertIn('`%s`' % reason, section, reason)
        # DBG-INTERACT-NOTICE-READS-NOTHING-74
        for words in ('`notice: TEXT`', '`magic effect on the player`',
                      'interact: done: notice: You have been granted the gift of Erlendr\'s speed.'):
            self.assertIn(words, section, words)


if __name__ == '__main__':
    unittest.main()
