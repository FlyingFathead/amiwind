# SPDX-License-Identifier: GPL-3.0-only
"""aw_aim actor [NAME] and aw_aim follow [NAME] / off (PARADE-CAMERA-FACES-FIGHTER-69): the view turned to an actor's
chest once, or kept there every frame, so a scripted session's clip of a fight shows the fighter. The rules natively
(tests/aga_aimat_test.c: the angles in front, behind, above and below; the pick skips the player and the dead; follow
off stops it) and the engine's wiring: one console command (no new registry entry), the input hook's one flag test a
frame, only the view's angles changed (no noclip, no notarget, no detached camera), the New Game reset, the debug help
row and its page."""
import os
import re
import shutil
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_angles_pick_and_follow(self):
        native.NativeSourceTests().compile_run('aga_aimat_test.c', [SRC / 'aw_aimat_rules.c', SRC / 'mathlib.c'],
                                               cflags=UBSAN)


class EngineWiring(unittest.TestCase):
    def test_the_words_go_through_aw_aim(self):
        debug = uncommented(code('aw_debug.c'))
        aim = debug[debug.index('static void aim(void) {'):debug.index('static void help(void)')]
        self.assertLess(aim.index('if(AW_AimAtCommand())return;'), aim.index('if(Cmd_Argc()!=3)'))
        self.assertIn('actor [NAME] | follow [NAME] | follow off', aim)
        # no command or setting of its own: the resident registry stays as it is
        engine = ''.join(uncommented(p.read_text(encoding='latin-1')) for p in sorted(SRC.glob('aw_aimat*.c')))
        self.assertNotIn('Cmd_AddCommand(', engine)
        self.assertNotIn('Cvar_RegisterVariable(', engine)
        self.assertEqual(code('aw_debug.c').count('Cmd_AddCommand("aw_aim",aim);'), 1)

    def test_one_flag_test_a_frame_while_off(self):
        debug = uncommented(code('aw_debug.c'))
        walk = debug[debug.index('static void walkto_move(usercmd_t *cmd){'):]
        walk = walk[:walk.index('\n}\n')]
        # the first statement after the declarations: off, the follow costs this one test
        first = walk[walk.index('edict_t *p,*actor;') + len('edict_t *p,*actor;'):].strip()
        self.assertTrue(first.startswith('if(aw_aimat_follow.on)AW_AimAtFrame();'), first[:80])
        self.assertIn('aw_walkto_move=walkto_move;', debug)
        self.assertIn('aw_walkto_move(cmd);', code('cl_input.c'))

    def test_only_the_view_turns(self):
        glue = uncommented(code('aw_aimat.c'))
        for word in ('MOVETYPE_NOCLIP', 'FL_NOTARGET', 'movetype', 'noclip', 'notarget', 'AW_Cam', 'SV_LinkEdict',
                     'v.origin[0]=', 'v.velocity'):
            self.assertNotIn(word, glue, word)
        frame = glue[glue.index('void AW_AimAtFrame(void){'):glue.index('static void aimat_reset(')]
        self.assertIn('cl.viewangles[0]=pitch;cl.viewangles[1]=yaw;', frame)
        self.assertNotIn('fixangle', frame)          # the mouse's way: the angles go with the move, no set-angle message
        # the once turn as aw_aim YAW PITCH turns the view
        once = glue[glue.index('int AW_AimAtCommand(void){'):glue.index('void AW_AimAtFrame(void){')]
        self.assertIn('p->v.fixangle=1;', once)
        self.assertIn('V_StopPitchDrift();', once)
        # every live actor the game draws: people and creatures alike (aw_npc), never the dead
        self.assertIn('strcmp(pr_strings+e->v.classname,"aw_npc")', glue)
        self.assertIn('e->v.modelindex<=0', glue)
        self.assertIn('out->dead=AW_ActorIsDead(e);', glue)   # dead as the game keeps it (aw_actorhealth.c)
        # the engine's FPU-safe arc tangent (a 68040 does not implement libm's trig instructions)
        for name in ('aw_aimat_rules.c', 'aw_aimat.c'):
            self.assertNotRegex(uncommented(code(name)), r'[^_A-Za-z](sin|cos|tan|atan|atan2|pow|exp)\(', name)

    def test_new_game_resets_the_follow(self):
        glue = code('aw_aimat.c')
        self.assertIn('AW_ResetRegister("view follow",aimat_reset,aimat_digest);', glue)
        self.assertIn('memset(&aw_aimat_follow,0,sizeof(aw_aimat_follow));', glue)
        self.assertIn('AW_AimAtInit();', code('aw_debug.c'))

    def test_built_and_listed(self):
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_cam.c aw_aimat_rules.c aw_aimat.c', makefile)
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_aimat.c', 'engine/aga/src/aw_aimat.h', 'engine/aga/src/aw_aimat_rules.c',
                     'tests/aga_aimat_test.c', 'tests/test_aimat.py'):
            self.assertIn('"%s"' % name, files)

    def test_debug_help_row_and_page(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        row = [l for l in catalogue.splitlines() if '|aim|aw_aim|' in l]
        self.assertEqual(len(row), 1)
        for words in ('actor [NAME]', 'follow [NAME]', 'follow off'):
            self.assertIn(words, row[0])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg aim` |', page)


if __name__ == '__main__':
    unittest.main()
