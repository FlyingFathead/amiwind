# SPDX-License-Identifier: GPL-3.0-only
"""The recorder's mouse in windows (GAME-RECORDER-61; docs/GAME_RECORDER.md "What a recording holds").

A session that clicks in a window (the inventory, the dialogue, a message box) replays only when the pointer moves as
it did: the windows keep their own pointers, moved by the mouse's deltas (in_amiga.c IN_AWMouseEvent), which a
recording kept nothing of before. Natively (tests/aga_recorder_mouse_test.c over engine/aga/src/aw_macro_rules.c): a
frame's moves kept with the number of key events before each, written and read back in their order, a frame without a
move written byte for byte as before, the damaged parts refused. Here too: the hook is one pointer test a move in
normal play (NULL), set only while recording or playing back; a recording keeps each move of a kept frame; a playback
gives the moves and the keys in their recorded order through the game's own paths and keeps the live mouse out."""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
OWN_WARNINGS = ['-Wall', '-Wextra', '-Wformat-security', '-Wno-missing-field-initializers', '-Wunused',
                '-Wno-unused-parameter', '-Wsign-compare', '-Wshadow', '-Wmissing-prototypes', '-Werror']


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


def function(text, head):
    at = text.index(head)
    end = text.index('\n}\n', at)
    return text[at:end + 2]


class Rules(unittest.TestCase):
    def test_the_records_natively(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / 'check'
            cmd = ['cc', '-std=gnu89', '-O1', *UBSAN, *OWN_WARNINGS, '-I' + str(SRC),
                   str(ROOT / 'tests' / 'aga_recorder_mouse_test.c'), str(SRC / 'aw_macro_rules.c'), '-lm', '-o', str(exe)]
            built = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            ran = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertIn('aga_recorder_mouse_test: ok', ran.stdout)


class Engine(unittest.TestCase):
    def setUp(self):
        self.rec = code('aw_recorder.c')

    def test_one_pointer_test_a_move_before_any_window_takes_it(self):
        event = function(code('in_amiga.c'), 'void IN_AWMouseEvent(int dx, int dy) {')
        hook = 'if(aw_recorder_mouse && aw_recorder_mouse(dx,dy))return;'
        self.assertIn(hook, event)
        # after the deltas are bounded, before the console help, the message box and the windows take the move
        self.assertLess(event.index('dx=IN_AWMouseBound(dx);dy=IN_AWMouseBound(dy);'), event.index(hook))
        self.assertLess(event.index(hook), event.index('aw_console_help_mouse(dx,dy)'))
        self.assertLess(event.index(hook), event.index('AW_WorldUIMouse(dx,dy)'))
        self.assertIn('int (*aw_recorder_mouse)(int dx,int dy);', code('in_amiga.c'))

    def test_set_only_while_recording_or_playing(self):
        frame = function(self.rec, 'void AW_RecorderFrame(void)')
        sets = 'aw_recorder_mouse=mode==RECORDING || mode==PLAYING || mode>=RUN_HOLD?recorder_mouse:NULL;'
        self.assertIn(sets, frame)
        self.assertLess(frame.index(sets), frame.index('if(mode==IDLE)return;'))
        self.assertIn('aw_recorder_mouse=NULL;', function(self.rec, 'static void release(void)'))
        hook = function(self.rec, 'static int recorder_mouse(int dx,int dy)')
        self.assertIn('if(injecting)return 0;', hook)       # a played move goes the game's own way
        self.assertIn('if(mode!=RECORDING)return 1;', hook)  # the live mouse is not the playback's
        self.assertIn('cur.mouse[cur.mice][0]=(short)cur.keys;', hook)
        self.assertLess(hook.index('if(injecting)return 0;'), hook.index('if(mode!=RECORDING)return 1;'))

    def test_a_playback_gives_moves_and_keys_in_their_order(self):
        inject = function(self.rec, 'void AW_RecorderInput(void)')
        self.assertIn('for(;m<cur.mice && cur.mouse[m][0]==i;m++)IN_AWMouseEvent(cur.mouse[m][1],cur.mouse[m][2]);',
                      inject)
        self.assertLess(inject.index('injecting=1;'), inject.index('IN_AWMouseEvent('))
        self.assertLess(inject.index('IN_AWMouseEvent('), inject.index('Key_Event('))
        self.assertLess(inject.index('Key_Event('), inject.index('injecting=0;'))
        self.assertIn('cur.mice=0;', function(self.rec, 'static void cur_clear(unsigned dt)'))
        self.assertIn('F_MOUSE==AW_MACRO_F_MOUSE', self.rec)

    def test_page_cost_and_release(self):
        page = (ROOT / 'docs' / 'GAME_RECORDER.md').read_text(encoding='utf-8')
        self.assertIn('every move of the mouse in its order among those keys', page)
        self.assertNotIn('The mouse pointer in windows (inventory, dialogue) is not recorded yet', page)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn("The recorder's mouse in windows", cost)
        listed = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for path in ('tests/aga_recorder_mouse_test.c', 'tests/test_recorder_mouse.py'):
            self.assertIn('"%s"' % path, listed)


if __name__ == '__main__':
    unittest.main()
