# SPDX-License-Identifier: GPL-3.0-only
"""dbg charactermenu (OPENING-PLAYED-FROM-RESTART-75): the opening's character windows worked with their own keys by a
test run, so the opening can be played from New Game with the character a macro names. The decisions natively
(tests/aga_charmenu_test.c: every race, class row and sign reached, the boxes, the name typed, the waits and the
failures); here also the engine's wiring: the command, the windows read and never written, every key through dbg
menudelay's queue (the entry point a real key uses), the frame hook, New Game's reset, the catalogue row and the console
page. Fails on an engine without the command."""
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
class Decisions(unittest.TestCase):
    def test_the_windows_keys(self):
        native.NativeSourceTests().compile_run('aga_charmenu_test.c', [SRC / 'aw_charmenu_rules.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])


class EngineWiring(unittest.TestCase):
    def test_command_catalogue_and_console_page(self):
        glue = code('aw_charmenu.c')
        self.assertIn('Cmd_AddCommand("aw_charactermenu",command);', glue)
        self.assertIn('{void AW_CharMenuInit(void);AW_CharMenuInit();}', code('aw_debug.c'))
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('INPUT|charactermenu|aw_charactermenu|name NAME / ok / race RACE / class CLASS / sign SIGN / review',
                      catalogue)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg charactermenu` |', page)
        self.assertIn('aw_charmenu_rules.c aw_charmenu.c', (ROOT / 'engine' / 'aga' / 'Makefile').read_text(
            encoding='utf-8'))
        self.assertIn('#character-creation-by-script', (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(
            encoding='utf-8'))
        self.assertIn('### Character creation by script', (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(
            encoding='utf-8'))

    def test_the_windows_read_never_written(self):
        view = function(code('aw_character.c'), 'void AW_CharacterView(aw_charview_t *v)')
        for part in ('v->menu=menu;', 'v->race=choice.race;', 'v->confirming=confirming;', 'v->way_row=way_row;'):
            self.assertIn(part, view)
        self.assertNotRegex(view, r'(?<![>.\w])(menu|row|choice\.\w+|confirming|confirm_yes|stats_open|way_row)=')
        glue = code('aw_charmenu.c')
        # nothing in the game set directly: no character, story or window field written, no command queued
        for banned in ('aw_character.race=', 'aw_character.clas=', 'aw_character.birth=', 'aw_story.name[',
                       'strcpy(aw_story', 'AW_CharacterSet', 'AW_CharacterPreset', 'AW_CharacterOpen', 'Cbuf_',
                       'Key_Event(', 'AW_CharacterKey(', 'AW_IntroKey('):
            self.assertNotIn(banned, glue)

    def test_every_key_through_the_menudelay_queue(self):
        glue = code('aw_charmenu.c')
        drive = function(glue, 'static void drive(void)')
        self.assertIn('r=AW_ScriptKey(keycode(&k),k.shift,AW_SI_CHARMENU);', drive)
        self.assertEqual(glue.count('AW_ScriptKey('), 1)
        self.assertIn('AW_ScriptOnDone(AW_SI_CHARMENU,key_given);', glue)
        self.assertIn('AW_SI_CHARMENU', code('aw_menudelay.h'))
        # the keys the windows take: the arrows, Enter, Escape, Backspace and the letters (Shift for a capital)
        keys = function(glue, 'static int keycode(const aw_cm_key_t *k)')
        for key in ('K_ENTER', 'K_ESCAPE', 'K_LEFTARROW', 'K_RIGHTARROW', 'K_UPARROW', 'K_DOWNARROW', 'K_BACKSPACE'):
            self.assertIn(key, keys)

    def test_frame_hook_only_while_a_step_waits_and_new_game_ends_it(self):
        glue = code('aw_charmenu.c')
        self.assertIn('void (*aw_charmenu_frame)(void);', code('aw_exec.c'))
        frame = function(code('aw_exec.c'), 'void AW_ExecFrame(void)')
        self.assertLess(frame.index('if(aw_charmenu_frame)aw_charmenu_frame();'), frame.index('if(!active)return;'))
        self.assertIn('aw_charmenu_frame=NULL;', function(glue, 'static void step_end(const char *line)'))
        self.assertIn('AW_ResetRegister("the character windows by script (dbg charactermenu)",charmenu_reset,'
                      'charmenu_digest);', glue)
        self.assertIn('aw_charmenu_frame=NULL;', function(glue, 'static void charmenu_reset(int new_game)'))
        self.assertRegex(glue, r'\nstatic aw_cm_goal_t goal;')
        # the wait for the window is bounded, and its failure says so
        self.assertIn('if(realtime<goal.until){aw_charmenu_frame=frame;return;}', function(glue, 'static void drive(void)'))
        self.assertIn('goal.until=realtime+AW_CM_WAIT;', glue)
        self.assertRegex(code('aw_charmenu.h'), r'#define AW_CM_WAIT 300\b')


if __name__ == '__main__':
    unittest.main()
