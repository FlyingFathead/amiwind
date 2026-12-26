# SPDX-License-Identifier: GPL-3.0-only
"""The player's look range (PLAYER-LOOK-RANGE-ORIGINAL-76): 89 degrees up and 89 down, one degree short of straight up
and down, as the original as OpenMW draws it nearly does (apps/openmw/mwrender/camera.cpp Camera::setPitch holds the
camera within pi/2 less 0.000001; read, not copied). Quake, and AmiWind until v0.0.76-dev4, stopped at 70 up and 80 down.

One place holds it, engine/aga/src/aw_look.h; every clamp of the player's pitch and every rule that takes a pitch from
it reads that place: the keys and the mouse, the drawn view once the kick, the sway and the punch are added, the
third-person and vanity cameras, the automation (dbg interact, dbg aim, dbg tp id, the flight, the walker's face and
aimed steps), the mushroom spots, the debug and camera marks and the game's Mark. The rules run natively in
tests/aga_look_range_test.c; here the wiring, the tools' copies and the shipped files."""
import json
import os
from pathlib import Path
import re
import shutil
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


def header_number(name):
    return int(re.search(r'#define %s (\d+)\b' % name, code('aw_look.h')).group(1))


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_the_range_and_every_rule_at_its_ends(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run(
            'aga_look_range_test.c',
            [SRC / 'aw_interact_rules.c', SRC / 'aw_listbox_rules.c', SRC / 'mathlib.c', SRC / 'aw_pathfind_rules.c',
             SRC / 'aw_move_rules.c', SRC / 'aw_aimat_rules.c', SRC / 'aw_spellmark_rules.c',
             SRC / 'aw_dbgmark_rules.c', SRC / 'aw_cam_rules.c'],
            cflags=UBSAN)


class OnePlace(unittest.TestCase):
    def test_the_range_is_the_originals_less_a_degree(self):
        self.assertEqual((header_number('AW_LOOK_UP'), header_number('AW_LOOK_DOWN')), (89, 89))
        look = code('aw_look.h')
        self.assertIn('#define AW_LOOK_UP_TAN 57.289962f', look)
        self.assertIn('#define AW_LOOK_DOWN_TAN 57.289962f', look)
        self.assertIn('#define AW_LOOK_CLAMP(p) ((p) > AW_LOOK_DOWN ? (float)AW_LOOK_DOWN : (p) < -AW_LOOK_UP ? '
                      '-(float)AW_LOOK_UP : (p))', look)
        self.assertIn('Camera::setPitch', look)

    def test_the_keys_and_the_mouse_clamp_from_it(self):
        for name in ('cl_input.c', 'in_amiga.c'):
            text = code(name)
            self.assertIn('#include "aw_look.h"', text, name)
            self.assertEqual(uncommented(text).count('cl.viewangles[PITCH] = AW_LOOK_CLAMP(cl.viewangles[PITCH]);'), 1,
                             name)
            self.assertNotRegex(uncommented(text), r'cl\.viewangles\[PITCH\] *[<>]=? *-?\d', name)
        adjust = function(code('cl_input.c'), 'void CL_AdjustAngles (void)')
        self.assertIn('AW_LOOK_CLAMP(cl.viewangles[PITCH])', adjust)
        move = function(code('in_amiga.c'), 'void IN_Move (usercmd_t *cmd) {')
        self.assertLess(move.index('cl.viewangles[PITCH] += m_pitch.value * mouse_y;'),
                        move.index('AW_LOOK_CLAMP(cl.viewangles[PITCH])'))

    def test_the_drawn_view_never_tips_over_the_top(self):
        refdef = function(uncommented(code('view.c')), 'void V_CalcRefdef (void)')
        clamp = 'r_refdef.viewangles[PITCH] = AW_LOOK_CLAMP(r_refdef.viewangles[PITCH]);'
        self.assertEqual(refdef.count(clamp), 1)
        # after everything that adds to the drawn pitch (the kick and roll, the sway, the punch), before the cameras
        for before in ('V_CalcViewRoll ();', 'V_AddIdle ();',
                       'VectorAdd (r_refdef.viewangles, cl.punchangle, r_refdef.viewangles);'):
            self.assertLess(refdef.index(before), refdef.index(clamp), before)
        self.assertLess(refdef.index(clamp), refdef.index('Chase_Update ();'))

    def test_the_third_person_and_vanity_camera_take_the_players_range(self):
        camera = function(uncommented(code('aw_view.c')), 'int AW_ViewCamera(')
        self.assertIn('angles[PITCH]=AW_LOOK_CLAMP(angles[PITCH]);', camera)
        self.assertNotIn('angles[PITCH]>80', camera)

    def test_the_automation_takes_the_whole_range(self):
        interact = code('aw_interact.h')
        for line in ('#include "aw_look.h"', '#define AW_IX_VIEW_DOWN AW_LOOK_DOWN', '#define AW_IX_VIEW_UP AW_LOOK_UP',
                     '#define AW_IX_TILT_DOWN_TAN AW_LOOK_DOWN_TAN', '#define AW_IX_TILT_UP_TAN AW_LOOK_UP_TAN',
                     '#define AW_IX_FLY_UP (AW_IX_VIEW_UP-AW_IX_FLY_MARGIN)',
                     '#define AW_IX_FLY_DOWN (AW_IX_VIEW_DOWN-AW_IX_FLY_MARGIN)',
                     '#define AW_IX_FLY_UP_TAN 9.5143645f', '#define AW_IX_FLY_DOWN_TAN 9.5143645f'):
            self.assertIn(line, interact)
        aimat = code('aw_aimat.h')
        self.assertIn('#define AW_AIMAT_PITCH_MIN (-(float)AW_LOOK_UP)', aimat)
        self.assertIn('#define AW_AIMAT_PITCH_MAX ((float)AW_LOOK_DOWN)', aimat)
        tp = function(code('aw_listbox_rules.c'), 'float AW_TpPitch(const float *eye,const float *at) {')
        self.assertIn('return AW_LOOK_CLAMP(pitch);', tp)
        debug = uncommented(code('aw_debug.c'))
        self.assertIn('if(!AW_LOOK_WITHIN(v[4]))return;', function(debug, 'static void view(void) {'))
        aim = function(debug, 'static void aim(void) {')
        self.assertIn('if(!(yaw>=0 && yaw<360 && AW_LOOK_WITHIN(pitch))){', aim)
        self.assertNotRegex(aim, r'pitch *[<>]=? *-?(70|80)\b')
        spot = function(uncommented(code('aw_scene.c')), 'static int shroompicker_line(char *line,shroompicker_spot_t *spot) {')
        self.assertIn('!AW_LOOK_WITHIN(spot->pitch)', spot)

    def test_the_walkers_face_and_aimed_steps_follow_it(self):
        import engine_smoke
        up, down = header_number('AW_LOOK_UP'), header_number('AW_LOOK_DOWN')
        probe = engine_smoke.PROBE
        clamp = 'if(p>%d)p=%d; if(p<-%d)p=-%d' % (down, down, up, up)
        self.assertEqual(probe.count(clamp), 2)       # aim_calc and the aimed step's nudges
        self.assertIn('if(d<$7 || p>%d || p<-%d) print "close"; else print "ok"' % (down, up), probe)
        self.assertNotRegex(probe, r'p>80|p<-70')

    def test_the_marks_hold_a_view_at_its_ends(self):
        for name in ('aw_dbgmark.c', 'aw_cam.c'):
            self.assertIn('pitch=AW_LOOK_CLAMP(cl.viewangles[0]);', code(name), name)
        self.assertIn('|| !AW_LOOK_WITHIN(view[1]))return -1;', code('aw_dbgmark_rules.c'))
        self.assertIn('|| !AW_LOOK_WITHIN(view[1]))return -1;', code('aw_cam_rules.c'))
        spell = uncommented(code('aw_spellmark_rules.c'))
        self.assertIn('pitch<-AW_LOOK_UP*10 ||\n       pitch>AW_LOOK_DOWN*10', spell)
        self.assertIn('if(pitch<-AW_LOOK_UP*10 || pitch>AW_LOOK_DOWN*10){memset(m,0,sizeof(*m));return -1;}', spell)
        import camera_marks
        self.assertEqual((camera_marks.LOOK_UP, camera_marks.LOOK_DOWN),
                         (header_number('AW_LOOK_UP'), header_number('AW_LOOK_DOWN')))
        self.assertEqual(camera_marks.parse_line('m|global|1 2|0 -89|1200|off|540|')['pitch'], -89)
        self.assertEqual(camera_marks.parse_line('m|global|1 2|0 89|1200|off|540|')['pitch'], 89)
        self.assertEqual(camera_marks.parse_line('m|global|1 2|0 -80|1200|off|540|')['pitch'], -80)   # an earlier file
        for past in ('89.5', '-90'):
            with self.assertRaisesRegex(camera_marks.MarkError, 'view'):
                camera_marks.parse_line('m|global|1 2|0 %s|1200|off|540|' % past)

    def test_the_help_says_it(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        aim = [l for l in rows.splitlines() if l.startswith('WORLD / TRAVEL|aim|aw_aim|')][0]
        self.assertIn('PITCH -%d (up)..%d (down), the player\'s whole range' % (header_number('AW_LOOK_UP'),
                                                                                header_number('AW_LOOK_DOWN')), aim)
        doc = ' '.join((ROOT / 'docs' / 'CAMERA_MARKS.md').read_text(encoding='utf-8').split())
        self.assertIn('pitch -89 to 89 (the player\'s look range, almost straight up to almost straight down)', doc)

    def test_the_play_check_waits_for_the_ends(self):
        # tests/macros/mechanics/movement/look_range_up_down: each still's line must name the limit as its tilt
        macro = (ROOT / 'tests' / 'macros' / 'mechanics' / 'movement' / 'look_range_up_down.awdbg').read_text(
            encoding='utf-8')
        up, down = header_number('AW_LOOK_UP'), header_number('AW_LOOK_DOWN')
        self.assertEqual(macro.count('waitfor line "; tilt -%d" timeout 5' % up), 3)
        self.assertEqual(macro.count('waitfor line "; tilt %d" timeout 5' % down), 3)
        for key in ('+lookup', '-lookup', '+lookdown', '-lookdown'):
            self.assertEqual(macro.count('\n%s\n' % key), 3)
        self.assertIn('#% todo: PLAYER-LOOK-RANGE-ORIGINAL-76', macro)

    def test_built_and_shipped(self):
        shipped = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for name in ('engine/aga/src/aw_look.h', 'tests/aga_look_range_test.c', 'tests/test_look_range.py',
                     'tests/macros/mechanics/movement/look_range_up_down.awdbg'):
            self.assertIn(name, shipped)


if __name__ == '__main__':
    unittest.main()
