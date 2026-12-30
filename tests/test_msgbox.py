# SPDX-License-Identifier: GPL-3.0-only
"""The scripts' MessageBox (v0.0.51): the rules alone (tests/aga_msgbox_test.c) and the engine's wiring.

The compiler and the interpreter's side (the opcode, the host call, GetButtonPressed read once) are in
tests/test_mwscript.py.
"""
import os
import shutil
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class RuleTests(unittest.TestCase):
    def test_format_seconds_keys_and_the_choice_once(self):
        native.NativeSourceTests().compile_run(
            'aga_msgbox_test.c', [SRC / 'aw_msgbox_rules.c', SRC / 'aw_msgbox.c'], cflags=UBSAN)


class EngineWiringTests(unittest.TestCase):
    def test_the_engines_question_never_reaches_a_script(self):
        # MULTIPLAYER-ARENA-DUEL-76: the engine's question (the Arena cable warning) takes the screen's box while a
        # script's box and its pending choice wait aside; its answer goes to its own callback, never GetButtonPressed
        box = code('aw_msgbox.c')
        ask = box[box.index('void AW_MsgBoxAsk('):box.index('void AW_MsgBoxAskClose(void)')]
        self.assertLess(ask.index('if(asking)ask_end(0);'), ask.index('held=box;'))
        self.assertLess(ask.index('held=box;'), ask.index('AW_MsgBoxOpen(&box,text,buttons,count);opened++;asking=1;'))
        end = box[box.index('static void ask_end(int button) {'):box.index('static int ask_check(void)')]
        self.assertLess(end.index('box=held;AW_MsgBoxReset(&held);asking=0;'), end.index('if(chosen)chosen('))
        self.assertIn('int AW_MsgBoxPressed(void) {return ready?AW_MsgBoxTake(asking?&held:&box):-1;}', box)
        self.assertIn('void AW_MsgBoxClear(void) {if(ready)AW_MsgBoxReset(asking?&held:&box);}', box)
        key = box[box.index('int AW_MsgBoxGameKey(int key) {'):box.index('static int box_frame(')]
        # A question that expires on this key restores the script box. Only a fresh key may answer it.
        self.assertLess(key.index('if(ask_check())return 1;'), key.index('if(!AW_MsgBoxActive()'))
        self.assertIn('if(asking && key==K_ESCAPE){ask_end(0);return 1;}', key)
        self.assertLess(key.index('if(asking){if(AW_MsgBoxKey(&box,k)>=0)ask_end(AW_MsgBoxTake(&box));return 1;}'),
                        key.index('if(AW_MsgBoxKey(&box,k)>=0){'))
        show = box[box.index('void AW_MsgBoxShow('):box.index('int AW_MsgBoxActive(void)')]
        self.assertLess(show.index('if(asking)ask_end(0);'), show.index('AW_MsgBoxOpen(&box,text,buttons,count);'))
        self.assertIn('ask_check();', box[box.index('void AW_MsgBoxDraw(void) {'):])
        # the Pit asks before anything changes, with Cancel first, and checks again at the answer
        pit = code('aw_pit_game.inc')
        command = pit[pit.index('static void pit_command(void){'):]
        self.assertIn('AW_MsgBoxAsk(pit_warning,pit_buttons,2,pit_answer,pit_ask_valid);', command)
        self.assertNotIn('AW_GalleryArenaEnter', command)
        self.assertNotIn('COM_CheckParm', command)
        self.assertIn('static const char *const pit_buttons[2]={"Cancel","Cable connected"};', pit)
        answer = pit[pit.index('static void pit_answer(int button){'):pit.index('void AW_PitDisconnect(void){')]
        self.assertIn('int host=pit_ask_host,still=pit_ask_valid();', answer)
        self.assertLess(answer.index('if(button!=1)'), answer.index('pit_begin(host);'))
        self.assertLess(answer.index('if(!still)'), answer.index('pit_begin(host);'))

    def test_hooks_set_at_the_first_box_and_called_beside_the_death_prompt(self):
        box = code('aw_msgbox.c')
        self.assertIn('aw_msgbox_key=AW_MsgBoxGameKey;aw_msgbox_draw=AW_MsgBoxDraw;aw_msgbox_active=AW_MsgBoxActive;',
                      box)
        keys = code('keys.c')
        self.assertLess(keys.index('aw_view_key(key)) return;'), keys.index('aw_msgbox_key(key)) return;'))
        screen = code('screen.c')
        self.assertLess(screen.index('aw_view_draw ();'), screen.index('aw_msgbox_draw ();'))
        # a box with buttons stops the world (MenuMode reads it through AW_ModalWorldFrozen)
        ui = code('aw_ui.c')
        # (LOOT-WINDOW-GAME-NOT-PAUSED-72: through the one rule's open windows, window_open, which holds these screens)
        self.assertIn('death_prompt() || message_box()) && window_open() &&', ui)
        self.assertIn('AW_GalleryModal() || death_prompt() || message_box();', ui)
        self.assertIn('return modal_world_active() || key_dest==key_console', ui)

    def test_host_reads_the_strings_and_clears_the_box_without_a_game(self):
        host = code('aw_mwhost.c')
        self.assertIn('AW_MsgBoxFormat(shown,sizeof(shown),format,numbers,number);', host)
        self.assertIn('host_object,host_message,\n    host_button,', host)
        self.assertIn('!sv_player){AW_MsgBoxClear();return;}', host)
        # no C library floating-point formatting in the engine (aw_format.c)
        self.assertNotIn('snprintf(', code('aw_msgbox_rules.c').replace('Q_snprintf(', ''))

    def test_every_box_shows_the_pointer_and_takes_clicks(self):
        # MSGBOX-NO-CURSOR-62: a script's box (and the failed-load box, aw_loadfail.c, the same box) and the death box
        # draw the pointer and choose the button under it on a click; the rectangles are the rules' (aga_msgbox_test.c)
        box = code('aw_msgbox.c')
        self.assertIn('aw_msgbox_mouse=AW_MsgBoxMouse;', box)
        self.assertIn('AW_UICursor(mouse_x,mouse_y)', box)
        # UI-TEXT-BOX-CLEARANCE-64: the same rectangles for the click and the drawing, each button sized to its label;
        # SHRINE-BOX-BUTTON-LABELS-OVERFLOW-72: both from the box's one plan (aw_msgbox_rules.c AW_MsgBoxPlan)
        self.assertIn('box_frame(&plan,NULL);\n    return AW_MsgBoxPlanButtonAt(&plan,px,py);', box)
        self.assertIn('lines=box_frame(&plan,&shown);f=plan.frame;', box)
        self.assertIn('button_draw(&plan,i,box.button[i],i==box.selection);', box)
        self.assertIn('AW_MsgBoxPlan(p,box.count,labels,AW_UIWidth,lh,widest,n,vid.width,vid.height);', box)
        self.assertNotIn('AW_MsgBoxButtonRectSized', box)
        view = code('aw_view.c')
        self.assertIn('aw_death_mouse=AW_ViewDeathMouse;', view)
        self.assertIn('AW_UICursor(death_mouse_x,death_mouse_y)', view)
        self.assertIn('AW_DeathBoxButtonRect(death.count,i,vid.width,vid.height,r);', view)
        mouse = code('in_amiga.c')
        event = mouse[mouse.index('void IN_AWMouseEvent'):]
        self.assertLess(event.index('aw_msgbox_mouse(dx,dy)'), event.index('if(key_dest!=key_game)'))
        loadfail = code('aw_loadfail.c')
        # SCENE-LOAD-FAIL-FALLBACK-67: one button, OK (the load menu only when there is no place to stay)
        self.assertIn('AW_MsgBoxShow(AW_SceneLoadBoxText(),buttons,1);', loadfail)
        self.assertIn('buttons[1]={"OK"}', loadfail)
        self.assertNotIn('"Load Game"', loadfail)

    def test_built_into_the_engine(self):
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_mwhost.c aw_mwconsole.c aw_msgbox_rules.c aw_msgbox.c', make)  # aw_mwconsole.c: MW-CONSOLE-COMMANDS-62


if __name__ == '__main__':
    unittest.main()
