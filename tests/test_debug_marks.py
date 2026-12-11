# SPDX-License-Identifier: GPL-3.0-only
"""Numbered debug marks: dbg mark [NAME] / list / del / clear and dbg recall N|NAME (DBG-MARK-RECALL-73,
docs/CAMERA_MARKS.md "Debug marks").

A debug mark is one line of saves/debug-marks.txt in the game folder: never held in memory between commands and never
in a saved game, so there is nothing to reset on New Game and nothing in the save. The engine's line reader and writer
(aw_dbgmark_rules.c) is run natively; the commands are two catalogue rows with their own handlers; a recall travels by
the debug teleport's own routes (dbg tp X Y Z outdoors, a door's load for a room), takes nobody along, casts nothing,
and leaves the scripts' no-teleport switch, the clock, the headlamp and the fog alone."""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
import console_commands_doc as doc  # noqa: E402


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class EngineLine(unittest.TestCase):
    def test_the_engine_reads_and_writes_the_line(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_dbgmark_test.c', [SRC / 'aw_dbgmark_rules.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])


class Commands(unittest.TestCase):
    def test_two_rows_two_handlers_registered_once(self):
        rows = doc.entries(doc.CATALOGUE.read_text(encoding='utf-8'))
        mine = sorted((g, w, h) for g, w, h, _ in rows if h in ('aw_dbgmark', 'aw_dbgrecall'))
        self.assertEqual(mine, [('WORLD / TRAVEL', 'mark', 'aw_dbgmark'), ('WORLD / TRAVEL', 'recall', 'aw_dbgrecall')])
        engine = ''.join(f.read_text(encoding='latin-1') for f in sorted(SRC.rglob('*.c')))
        marks = code('aw_dbgmark.c')
        for handler, function in (('aw_dbgmark', 'dbgmark_command'), ('aw_dbgrecall', 'dbgrecall_command')):
            self.assertEqual(engine.count('Cmd_AddCommand("%s"' % handler), 1, handler)
            self.assertIn('Cmd_AddCommand("%s",%s);' % (handler, function), marks)
        self.assertIn('AW_CamInit();AW_DbgMarkInit();', code('aw_debug.c'))
        self.assertIn('aw_vanish.c aw_dbgmark_rules.c aw_dbgmark.c', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('`dbg mark`', page)
        self.assertIn('`dbg recall`', page)
        self.assertIn('## Debug marks', (ROOT / 'docs/CAMERA_MARKS.md').read_text(encoding='utf-8'))

    def test_the_command_words_are_no_names(self):
        rules = code('aw_dbgmark_rules.c')
        self.assertIn('{"list","del","clear","spell","yes"}', rules)
        marks = code('aw_dbgmark.c')
        command = body(marks, 'static void dbgmark_command', 'static void dbgrecall_command')
        # clear asks first: alone it counts, "clear yes" clears (a script can answer; no box blocks a macro)
        self.assertIn('clear_command(n==3)', command)
        self.assertIn('if(!yes){', body(marks, 'static void clear_command', 'static void dbgmark_command'))


class OnDiskOnly(unittest.TestCase):
    def test_no_mark_is_kept_in_memory(self):
        # every file-scope "static" of aw_dbgmark.c is a function: no table, buffer or cache of marks lives on
        for line in code('aw_dbgmark.c').splitlines():
            if line.startswith('static '):
                self.assertIn('(', line.split('=')[0], line)
        self.assertNotIn('static aw_dbgmark_t', code('aw_dbgmark.c'))
        # the one buffer of a rewrite is given back in the same command, on every path
        marks = code('aw_dbgmark.c')
        self.assertEqual(marks.count('AW_TryMalloc('), 1)

    def test_the_file_is_beside_the_private_camera_marks_never_in_the_save(self):
        self.assertIn('#define AW_DBGMARK_FILE "debug-marks.txt"', code('aw_dbgmark.h'))
        self.assertIn('"%s/saves/" AW_DBGMARK_FILE,com_gamedir', code('aw_dbgmark.c'))
        for name in ('aw_save.c', 'aw_save_codec.c', 'aw_reset.c'):
            self.assertNotIn('dbgmark', code(name).lower(), name)


class RecallRoute(unittest.TestCase):
    def setUp(self):
        self.scene = code('aw_scene.c')
        self.recall = body(self.scene, 'static int recall_to(', 'int AW_SceneTpHold(')
        self.marks = code('aw_dbgmark.c')

    def test_outdoors_the_dbg_tp_x_y_z_route_rooms_a_doors_load(self):
        self.assertIn('if(global)ok=map_teleport(global,1,0);', self.recall)   # dbg tp X Y Z: the floor at/below
        self.assertIn('no_followers=1;load_scene(&r,1);no_followers=0;', self.recall)
        self.assertIn('tp_cmd=typed;via(how,0);', self.recall)                   # named in the block
        self.assertIn('return recall_to(global,map,point,yaw,pitch,how,1);', self.recall)   # dbg recall: a debug teleport
        self.assertIn('tp_cmd=0;via_next[0]=0;', self.recall)
        self.assertIn('shroompicker_view=1;', self.recall)                       # the view once arrived
        # outdoors only when the coordinate teleport's map lies on the same land (Mournhold's districts: their units)
        self.assertIn('AW_IslandOf(target),AW_IslandOf(sv.name)', self.marks)
        # held during a load, as dbg tp
        self.assertIn('if(AW_SceneTpHold("aw_dbgrecall"))return;', self.marks)
        self.assertIn('int AW_SceneTpHold(const char *command) {return tp_hold(command);}', self.scene)

    def test_touches_nothing_else(self):
        for text in (self.recall, self.marks):
            for word in ('DisableTeleporting', 'disableteleport', 'AW_StateSet', 'AW_ClockSet', 'AW_ClockEnsure',
                         'AW_ClockAdvance', 'headlamp', 'AW_SetDrawDistance', 'AW_Cast', 'AW_Magic', 'AW_Skill',
                         'aw_scene_followers(', 'MOVETYPE_NOCLIP',
                         # no skill progress and no magicka: the debug route trains nothing (only the spell's own
                         # cast is a Mysticism use, aw_cast.c cast_release)
                         'AW_Levelup', 'dyn_cur'):
                self.assertNotIn(word, text, word)
        self.assertIn('AW_ClockReady()', self.marks)     # the note reads the game's date only once the clock runs

    def test_an_unknown_mark_moves_nothing(self):
        recall = body(self.marks, 'static void dbgrecall_command', 'void AW_DbgMarkInit')
        self.assertIn('Nothing moved.', recall)
        self.assertLess(recall.index('found=find_mark('), recall.index('AW_SceneDebugRecall('))


if __name__ == '__main__':
    unittest.main()
