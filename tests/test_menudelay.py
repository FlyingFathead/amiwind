# SPDX-License-Identifier: GPL-3.0-only
"""dbg menudelay MS (DBG-MENUSPEED-75): the pause before each scripted window key press and the glide time of each
scripted pointer move. The queue's rules natively (tests/aga_menudelay_test.c); the step executor's waits with a delay
set natively (tests/aga_exec_test.c part 11, run by tests/test_exec.py); here also the engine's wiring: the command,
off by default and at once while off, not saved (New Game's reset and a load set it off), the inputs through the
entry points a real keyboard and mouse use, the callers that go through it, the catalogue row and the console page.
Fails on an engine without the command."""
import os
import re
import shutil
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def function(text, head):
    start = text.index(head)
    return text[start:text.index('\n}', start) + 2]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class QueueRules(unittest.TestCase):
    def test_the_queue_s_timing(self):
        native.NativeSourceTests().compile_run('aga_menudelay_test.c', [SRC / 'aw_menudelay_rules.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])


class EngineWiring(unittest.TestCase):
    def test_command_catalogue_and_console_page(self):
        glue = code('aw_menudelay.c')
        self.assertIn('Cmd_AddCommand("aw_menudelay",command);', glue)
        self.assertIn('{void AW_MenuDelayInit(void);AW_MenuDelayInit();}', code('aw_debug.c'))
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('INPUT|menudelay|aw_menudelay|[MS / off; no argument: status] ', catalogue)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg menudelay` |', page)
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_menudelay_rules.c aw_menudelay.c', makefile)
        self.assertIn('#scripted-input-at-a-set-pace', (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(
            encoding='utf-8'))

    def test_off_by_default_and_at_once_while_off(self):
        glue = code('aw_menudelay.c')
        self.assertRegex(glue, r'\nstatic aw_md_t md;')            # zero: the delay off
        for name in ('AW_ScriptKey', 'AW_ScriptButton', 'AW_ScriptMove'):
            body = function(glue, 'int %s(' % name)
            self.assertLess(body.index('if(AW_MdImmediate(&md)){'), body.index('return put(&e);'), name)
        rules = (SRC / 'aw_menudelay_rules.c').read_text(encoding='utf-8')
        self.assertIn('int AW_MdImmediate(const aw_md_t *m){return m->ms<=0 && !m->count;}', rules)
        # the frame hook only while inputs wait
        self.assertIn('if(!md.count)aw_menudelay_frame=NULL;', function(glue, 'static void frame(void)'))

    def test_not_saved_new_game_and_a_load_set_it_off(self):
        glue = code('aw_menudelay.c')
        self.assertIn('AW_ResetRegister("the scripted input pace (dbg menudelay)",menudelay_reset,menudelay_digest);', glue)
        self.assertIn('drop(1);', function(glue, 'static void menudelay_reset(int new_game)'))
        load = function(glue, 'static void menudelay_load_started(void)')
        self.assertIn('drop(1);', load)
        self.assertIn('if(load_before)load_before();', load)
        drop = function(glue, 'static void menudelay_drop(int off)')
        for part in ('AW_MdClear(&md);', 'Key_Event(K_MOUSE1,false);', 'Key_Event(K_MOUSE3,false);',
                     'if(off)AW_MdSetDelay(&md,0);'):
            self.assertIn(part, drop)
        # chained after the other load hooks' owners, so none of them replaces it
        debug = code('aw_debug.c')
        self.assertLess(debug.index('AW_FaceTrackInit();'), debug.index('AW_MenuDelayInit();'))
        self.assertGreaterEqual(int(re.search(r'#define AW_RESET_MODULES (\d+)', code('aw_reset.h')).group(1)), 33)

    def test_inputs_through_the_keyboard_s_and_mouse_s_own_entry_points(self):
        give = function(code('aw_menudelay.c'), 'static void give(const aw_md_act_t *a)')
        for part in ('Key_Event(K_SHIFT,true);', 'Key_Event(a->key,true);Key_Event(a->key,false);',
                     'Key_Event(a->key,a->down?true:false);', 'IN_AWMouseEvent(a->dx,a->dy);'):
            self.assertIn(part, give)
        for banned in ('aw_story', 'AW_CharacterSet', 'AW_StateSet', 'Cbuf_'):
            self.assertNotIn(banned, code('aw_menudelay.c'))

    def test_the_callers_and_the_executor(self):
        dialwin = code('aw_dialwin.c')
        self.assertIn('if(AW_ScriptMove(dx,dy,AW_SI_POINTER_MOVE)>0)pointer_report();', dialwin)
        self.assertIn('Pointer: FAILED: scripted input still waits (dbg menudelay)', dialwin)
        autodial = code('aw_autodial.c')
        self.assertIn('AW_ScriptMove(act.dx,act.dy,0);', autodial)
        self.assertIn('static double run_clock(void){return realtime-AW_MenuDelayHeld();}', autodial)
        ex = code('aw_exec.c')
        frame = function(ex, 'void AW_ExecFrame(void)')
        self.assertLess(frame.index('if(aw_menudelay_frame)aw_menudelay_frame();'), frame.index('if(!active)return;'))
        for part in ('batch_started+=d;', 'if(handling)held.started+=d;', 'if(running())run.steps[current].started+=d;'):
            self.assertIn(part, frame)
        self.assertIn('menudelay_waits();', (ROOT / 'tests' / 'aga_exec_test.c').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
