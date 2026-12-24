# SPDX-License-Identifier: GPL-3.0-only
"""The word usable of dbg goto and dbg interact (DBG-USE-WHEN-FOCUS-75): the walk asks the use key's focus as it goes
and ends the moment it is the target, then the face takes it (interact: the use; goto: faced).

Natively (tests/aga_usable_test.c, aw_interact_rules.c alone): the word, where it is refused, and when the walk asks
(within the use key's reach only, at most once in AW_IX_USABLE_FRAMES frames). Here, the engine's half: the ask in the
straight walk, the path grid's route and the local route; the ask is the stall's own (the use key's focus from where
the player stands, the same three focus tests), never a looser one; it moves no key but Shift's release and ends in the
face; the lines say where it was found; off without the word; the help, the catalogue, the generated page, the
automation docs, the cost table and the macro carry it."""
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
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_the_word_and_when_the_walk_asks(self):
        native.NativeSourceTests().compile_run(
            'aga_usable_test.c', [SRC / 'aw_interact_rules.c', SRC / 'aw_listbox_rules.c', SRC / 'mathlib.c',
                                  SRC / 'aw_pathfind_rules.c'],
            cflags=UBSAN)


class TheWalk(unittest.TestCase):
    def setUp(self):
        self.glue = uncommented(code('aw_interact.c'))

    def test_each_walk_asks_only_with_the_word(self):
        walk = function(self.glue, 'static void walk_frame(edict_t *p,usercmd_t *cmd){')
        ask = 'if(ix.usable && usable_now(p))return;'
        self.assertIn(ask, walk)
        # after the point's and the door front's own walks, before the waits and the stand: the focus ends the walk
        self.assertLess(walk.index('if(ix.front==IX_FRONT_WALK)'), walk.index(ask))
        self.assertLess(walk.index(ask), walk.index('if(waiting(p,ix.aim,cmd))return;'))
        for head in ('static void route_frame(edict_t *p,usercmd_t *cmd){',
                     'static void local_frame(edict_t *p,usercmd_t *cmd){'):
            frame = function(self.glue, head)
            far = 'if(ix.usable && !ix.far && usable_now(p))return;'
            self.assertIn(far, frame, head)
            self.assertLess(frame.index('track(p);'), frame.index(far), head)
        # nowhere else: a flight does not ask
        self.assertEqual(self.glue.count('usable_now(p))return;'), 3)

    def test_the_ask_is_the_stalls_own(self):
        stall = function(self.glue, 'static int stall_use(edict_t *p,const float *eye,float distance,const char *what,')
        ask = function(self.glue, 'static int usable_now(edict_t *p){')
        self.assertIn('if(!AW_InteractUsableAsk(distance,reach,(unsigned long)host_framecount,ix.usable_frame))return 0;',
                      ask)
        self.assertIn('eye_of(p,eye);distance=reach_of(eye);', ask)
        self.assertIn('reach=use_reach()', ask)
        for line in ('for(k=0;k<AW_IX_AIM_TRIES && !focus;k++){',
                     'else if(ix.being || !ix.measured || !AW_InteractAimTry(ix.lo,ix.hi,eye,k,at))break;',
                     'angles[1]=cl.viewangles[1];angles[2]=0;AW_InteractView(eye,at,&angles[1],&angles[0]);',
                     'kind=use_focus_from(p,angles,&r,&actor,&opening);',
                     'if(ix.being)focus=kind==AW_FOCUS_ACTOR && actor && ix.edict>0 && actor==EDICT_NUM(ix.edict);',
                     'else if(ix.kind==AW_TPI_DOOR)focus=(kind==AW_FOCUS_DOOR || kind==AW_FOCUS_HINGED) && is_it(r);',
                     'else focus=kind==AW_FOCUS_THING && is_it(r);'):
            self.assertIn(line, stall)
            self.assertIn(line, ask)
        # it ends in the face, the run key let go; it never presses the use key or moves the view itself
        self.assertIn('stop_run_key();', ask)
        self.assertIn('to_face(p,how);', ask)
        for word in ('+use', 'cl.viewangles[0]=', 'cl.viewangles[1]=', 'forwardmove', 'Cbuf_AddText'):
            self.assertNotIn(word, ask)
        self.assertIn("usable: the use key's focus was it %ld from the eye, within its reach %ld", ask)

    def test_the_run_takes_the_word_and_the_done_line_says_it(self):
        start = function(self.glue, 'static void command(int use){')
        self.assertIn('ix.usable=a.usable;', start)
        self.assertLess(start.index('memset(&ix,0,sizeof(ix));'), start.index('ix.usable=a.usable;'))
        words = function(self.glue, 'static void route_words(char *out,int size){')
        self.assertIn('if(ix.usable_found)', words)
        self.assertIn("usable: the use key's focus was it %ld from the eye after", words)
        self.assertIn("never it before the walk's own end", words)

    def test_help_catalogue_page_docs_cost_and_macro(self):
        usage = function(self.glue, 'static void usage(int use){')
        self.assertIn('[noorbit] [usable]', usage)
        self.assertIn('usable: the walk asks the use key', usage)
        cat = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        rows = [l for l in cat.splitlines() if l.startswith(('PLAYTESTING|goto|', 'PLAYTESTING|interact|'))]
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertIn('[usable]', row)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertEqual(page.count('[usable]'), 2)
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('- `usable`, after the target among those words, `dbg goto` and `dbg interact`', dev)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg goto ... usable`, `dbg interact ... usable` |', cost)
        macro = (ROOT / 'tests' / 'macros' / 'mechanics' / 'tooling' / 'use_when_usable.awdbg').read_text(
            encoding='utf-8')
        self.assertIn('dbg interact aw_gym_box usable', macro)
        self.assertIn('dbg goto aw_gym_box usable', macro)
        self.assertEqual(macro.count('waitfor line "usable: the use key\'s focus was it"'), 2)


if __name__ == '__main__':
    unittest.main()
