#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The script browser in the game (DBG-SCRIPT-MENU-PLAYTHROUGH-76): dbg scriptmenu (engine/aga/src/aw_scriptmenu.c)
lists the scripts by title in the shared console-font list box. Its rules (aw_scriptmenu_rules.c) run on the host
(tests/aga_scriptmenu_test.c), on a catalogue of their own and on the one the macro library writes (tools/
macro_library.py catalogue); the list box's additions leave every other picker as it was (the tp and give pickers'
geometry, their specs); the command's rows, its start-up, the Makefile and the docs."""
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / 'tools'), str(ROOT / 'src')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import macro_library as ml   # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class RuleTests(unittest.TestCase):
    def test_the_rules_and_the_library_catalogue_as_the_game_reads_it(self):
        import test_aga_native_source as native
        with tempfile.TemporaryDirectory() as tmp:
            got = ml.write_catalogue(ml.Library(ROOT), Path(tmp) / 'awdbg')
            path = str(Path(tmp) / 'awdbg' / ml.image_name(ml.CATALOGUE))   # the image's name for it (menu.txt)
            native.NativeSourceTests().compile_run('aga_scriptmenu_test.c', [SRC / 'aw_scriptmenu_rules.c'],
                                                   cflags=UBSAN, arguments=(path,))
            self.assertGreater(got['rows'], 100)
            self.assertGreater(got['chain'], 50)


class ListBoxTests(unittest.TestCase):
    def test_every_other_box_opens_as_before(self):
        # every caller clears its spec first, so the browser's fields (wide, anywhere, no_search, usable, search, the
        # start category and row) are off in every other box; the tp and give pickers set none of them
        callers = [p for p in SRC.glob('*.c') if 'AW_ListBoxOpen(&' in code(p.name) and p.name != 'aw_listbox.c']
        self.assertGreater(len(callers), 8)
        for p in callers:
            text = code(p.name)
            for m in re.finditer(r'AW_ListBoxOpen\(&(\w+)\)', text):
                spec = m.group(1)
                before = text[:m.start()]
                self.assertTrue(re.search(r'memset\(&%s,0,sizeof\(%s\)\)' % (spec, spec), before) or
                                re.search(r'aw_listbox_spec_t %s\s*=\s*\{' % spec, before), (p.name, spec))
            if p.name in ('aw_tpplaces.c', 'aw_gearbox.c'):
                for field in ('.wide=', '.anywhere=', '.no_search=', '.usable=', '.search=', '.start_category=',
                              '.start_row='):
                    self.assertNotIn(field, text, (p.name, field))
        box = code('aw_listbox.c')
        # the place of every box but a wide one is the one it always had
        self.assertIn('static int box_x=AW_LISTBOX_X,box_w=AW_LISTBOX_W;', box)
        self.assertIn('box_x=AW_LISTBOX_X;box_w=AW_LISTBOX_W;', box[box.index('static void release(void){'):])
        header = (SRC / 'aw_listbox.h').read_text(encoding='latin-1')
        self.assertIn('#define AW_LISTBOX_X 24', header)
        self.assertIn('#define AW_LISTBOX_W 272', header)
        # a box opens at the title only when it asks to, and holds no copy of a view there
        opened = box[box.index('int AW_ListBoxOpen(const aw_listbox_spec_t *s){'):]
        self.assertLess(opened.index('AW_WorldUIOpenPanel(draw,key,closed)'),
                        opened.index('AW_WorldUIOpenTitlePanel(draw,key,closed,'))
        self.assertIn('if(!s->anywhere || sv.active ||', opened)
        self.assertIn('backdrop_bytes=at_title?0:', opened)
        # a dim row is no choice; a box without search takes no letters
        self.assertIn('if(!usable(row))return 1;', box)
        self.assertIn("else if(k>=32 && k<127 && !spec.no_search)AW_ListBoxType(&box,k);", box)

    def test_the_title_panel(self):
        ui = code('aw_worldui.c')
        title = ui[ui.index('int AW_WorldUIOpenTitlePanel('):]
        self.assertIn('if(!draw || !key || modal || sv.active)return 0;', title)
        self.assertIn('title_panel=1;', title)
        # it closes when a game starts; its close gives the keys back to the console or the title menu
        self.assertIn('if((title_panel?sv.active!=0:(!sv.active || strcmp(opened_scene,sv.name))) || '
                      'key_dest!=key_menu){close_panel();return 0;}', ui)
        self.assertIn('key_dest=title_panel?title_return:key_game;', ui)
        # the windows in play keep their rule: allowed() for every other opener
        self.assertIn('if(!draw || !key || !allowed())return 0;', ui)


class WiringTests(unittest.TestCase):
    def test_the_command_its_rows_and_its_start(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('\nPLAYTESTING|scriptmenu|dbgscriptmenu|', rows)
        self.assertIn('\nPLAYTESTING|scripts|dbgscriptmenu|same as scriptmenu\n', rows)
        script_row = re.search(r'\nPLAYTESTING\|script\|dbgscript\|([^\n]*)', rows).group(1)
        for words in ('list [WORDS]', 'menu [WORDS]', '--loaded'):
            self.assertIn(words, script_row)
        import console_commands_doc
        for line in rows.splitlines():   # what the engine reads of a row (aw_console.c DEBUG_LINE)
            self.assertLessEqual(len(line.encode('utf-8')), console_commands_doc.LINE_MAX, line[:60])
        menu = code('aw_scriptmenu.c')
        self.assertIn('Cmd_AddCommand("dbgscriptmenu",scriptmenu_command);', menu)
        self.assertIn('aw_script_menu=AW_ScriptMenuCommand;aw_script_menu_list=AW_ScriptMenuList;', menu)
        self.assertIn('AW_ScriptMenuInit();', code('aw_debug.c'))
        script = code('aw_script.c')
        self.assertIn('if(!Q_strcasecmp(argv[0],"menu") && aw_script_menu)', script)
        self.assertIn('AW_ScriptFindFile("menu.idx",path,sizeof(path))', menu)
        # the browser's rows are the catalogue the image step writes, by that name
        self.assertEqual(ml.CATALOGUE, 'menu.idx')
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_exec_values.c aw_scriptmenu_rules.c aw_scriptmenu.c', make)

    def test_nothing_held_while_closed(self):
        menu = code('aw_scriptmenu.c')
        # the rows are read when it opens and freed when it closes: after a run, with Esc, and after Back's list
        self.assertIn('free(sm.text);free(sm.block);', menu[menu.index('static void sm_free(void){'):])
        closed = menu[menu.index('static void list_closed(void *ctx){'):]
        self.assertIn('sm_release();', closed[:closed.index('\n}')])
        # a chain that runs holds them until it ends, and then frees them
        self.assertIn('static void sm_release(void){if(!chain.on)sm_free();}', menu)
        finish = menu[menu.index('static void chain_finish(void){'):]
        self.assertIn('sm_free();', finish[:finish.index('\n}')])
        self.assertIn('sm.next=NEXT_FREE;', menu[menu.index('static int list_open('):])
        self.assertNotIn('Cvar_RegisterVariable', menu)
        # the opening's line says what it holds
        self.assertIn('bytes held while open (menu.idx %ld, ', menu)

    def test_a_run_from_the_checkpoint_waits_for_the_game(self):
        menu = code('aw_scriptmenu.c')
        self.assertIn('"dbgscript run %s%s\\n"', menu)
        self.assertIn('" --loaded"', menu)
        script = code('aw_script.c')
        self.assertIn('"waitfor loaded timeout 300"', script)
        self.assertIn('else if(!Q_strcasecmp(argv[i],"--loaded"))script.wait_loaded=1;', script)

    def test_the_chain(self):
        menu = code('aw_scriptmenu.c')
        # dbg scripts chain ... reaches it: the catalogue's scripts row hands the words after it to dbgscriptmenu
        self.assertIn('if(argc>=1 && !Q_strcasecmp(argv[0],"chain")){chain_command(argc-1,argv+1);return;}', menu)
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('/ chain [FROM [TO] / stop]', re.search(r'\nPLAYTESTING\|scriptmenu\|[^\n]*', rows).group(0))
        # each script's end reaches the chain after its end line, with its name; the next one starts from the
        # console's queue, once the ended one is done (one script at a time)
        script = code('aw_script.c')
        end = script[script.index('static void script_end(int state,const char *why)'):]
        end = end[:end.index('\n}')]
        self.assertLess(end.index('script.on=0;'), end.index('if(aw_script_ended)aw_script_ended(name,state);'))
        self.assertLess(end.index('say(text);'), end.index('if(aw_script_ended)aw_script_ended(name,state);'))
        self.assertIn('aw_script_ended=script_ended;', menu)
        self.assertIn('if(more){Cbuf_AddText("dbgscriptmenu chain next\\n");return;}', menu)
        # a rung's line goes to the console, and so to the log (DEBUG.TXT, the remote console's log)
        step_end = menu[menu.index('static void chain_step_end('):]
        step_end = step_end[:step_end.index('\n}')]
        self.assertIn('if(line[0])say(line);', step_end)
        self.assertIn('if(end[0])say(end);', step_end)
        # one at a time: a chain refuses while a script or batch runs; the browser does not open over a chain
        begin = menu[menu.index('static int chain_begin(int from,int to,int mode){'):]
        self.assertIn('if(AW_ScriptRunning() || AW_ExecActive())', begin)
        self.assertIn('if(chain.on){say("dbg scriptmenu: the main quest chain runs', menu)
        # the pace is kept over New Game and loads while it runs, and given back when it ends
        self.assertIn('chain.on=1;aw_menudelay_keep=1;aw_watchpace_keep=1;', begin)
        self.assertIn('chain.on=0;aw_menudelay_keep=0;aw_watchpace_keep=0;', menu)
        delay = code('aw_menudelay.c')
        reset = delay[delay.index('static void menudelay_reset(int new_game)'):]
        self.assertIn('if(aw_menudelay_keep)menudelay_drop(0);else menudelay_drop(1);', reset[:reset.index('\n')])
        load = delay[delay.index('static void menudelay_load_started(void)'):]
        self.assertIn('if(aw_menudelay_keep){if(md.count)menudelay_drop(0);}', load[:load.index('\n}')])
        self.assertIn('s[0]=aw_menudelay_keep?0:md.ms;', delay)
        pace = code('aw_watchpace.c')
        reset = pace[pace.index('static void watchpace_reset(int new_game)'):]
        self.assertIn('if(aw_watchpace_keep && wp.on)watchpace_kept();else watchpace_set(0);', reset[:reset.index('\n')])
        load = pace[pace.index('static void watchpace_load_started(void)'):]
        self.assertIn('if(wp.on && aw_watchpace_keep)watchpace_kept();', load[:load.index('\n}')])
        self.assertIn('s[0]=aw_watchpace_keep?0:wp.on;', pace)
        # a script's end: completed is the rung's pass (or INTERVENED, by its kind), cancelled a stop, else failed
        hook = menu[menu.index('static void script_ended(const char *name,int state){'):]
        self.assertIn('state==AW_EXEC_COMPLETED?AW_SM_PASS:state==AW_EXEC_CANCELLED?AW_SM_STOPPED:AW_SM_FAILED',
                      hook[:hook.index('\n}')])

    def test_the_docs(self):
        doc = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### The script browser', doc)
        for words in ('`dbg scriptmenu`', '`dbg scriptmenu msq`', 'Load checkpoint and run', 'Run from the current game',
                      'View the script\'s information', '`--loaded`', '`dbgscript list WORDS`',
                      '`dbg scripts chain FROM TO`', 'INTERVENED', 'Chain rung 2 of 0 to 83: PASS'):
            self.assertIn(words, doc)
        commands = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('dbg scriptmenu', commands)
        self.assertIn('chain [FROM [TO] / stop]', commands)
        readme = (ROOT / 'tests' / 'macros' / 'README.md').read_text(encoding='utf-8')
        self.assertIn('"bridge"', readme)


if __name__ == '__main__':
    unittest.main()
