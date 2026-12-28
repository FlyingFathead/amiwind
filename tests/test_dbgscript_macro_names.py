# SPDX-License-Identifier: GPL-3.0-only
"""A running debug script names its macros (DBGSCRIPT-SAYS-WHICH-SCRIPT-75).

The behaviour runs natively in tests/aga_exec_test.c (test_exec.py compiles it with the real executor and dbgscript):
with the console's level on, one line as each called macro's steps begin and one as they end, nested ones inside their
caller's, in the order of the steps and in the result file; dbgscript status names the running ones; at a lower level
none; a macro's own lines never end a line condition. Here, what that fixture cannot show: the executor tells dbgscript
at each step's start before its command runs, the lines go out the executor's own way, the table is allocated only
while a script runs and freed at its end, a handler's batch is left out, and the documentation."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


class Executor(unittest.TestCase):
    def test_each_step_start_is_told_before_its_command(self):
        execute = code('aw_exec.c')
        self.assertIn('void (*AW_ExecStartHook)(const aw_exec_batch_t *b,int step);', execute)
        start = function(execute, 'static void start_step(int i)\n{')
        hook = 'if(AW_ExecStartHook)AW_ExecStartHook(&run,i);'
        self.assertIn(hook, start)
        self.assertLess(start.index('s->state=AW_EXEC_RUNNING;'), start.index(hook))
        self.assertLess(start.index(hook), start.index('start_command('))
        # its lines go out as the executor's own: asked for, never seen by a line condition
        self.assertIn('void AW_ExecSay(const char *text){if(text)quiet(text);}', execute)
        self.assertIn('printing=1;', function(execute, 'static void quiet(const char *text)\n{'))
        self.assertIn('if(!active || printing || !text)return;', function(execute, 'void AW_ExecConsole(const char *text)\n{'))


class Script(unittest.TestCase):
    def test_the_table_lives_only_while_a_script_runs(self):
        script = code('aw_script.c')
        self.assertIn('static macro_table_t *macros;', script)
        load = function(script, 'static void load(int argc,char **argv)\n{')
        self.assertIn('if(!(macros=AW_TryCalloc(1,sizeof(*macros))))', load)
        self.assertLess(load.index('script.on=1;'), load.index('AW_TryCalloc'))
        end = function(script, 'static void script_end(int state,const char *why)\n{')
        self.assertIn('if(macros){free(macros);macros=NULL;}', end)
        self.assertIn('AW_ExecStartHook=on_start;', function(script, 'void AW_ScriptInit(void)\n{'))

    def test_only_the_parts_are_followed_and_only_at_the_level_on(self):
        script = code('aw_script.c')
        start = function(script, 'static void on_start(const aw_exec_batch_t *b,int step)\n{')
        # a script's parts (dbgsN-P), never a handler's batch (ID.on-EVENT-R), a one-line script or the entry
        self.assertIn('if(!script.on || !macros || strncmp(b->id,"dbgs",4) || strchr(b->id,\'.\') || !b->origin[0])return;',
                      start)
        say = function(script, 'static void macro_say(const char *text)\n{')
        self.assertIn('if(v && v->value<2)return;', say)
        self.assertIn('AW_ExecSay(text);', say)
        # kept while a part fills only (the check before the run and a handler's build keep none)
        submit = function(script, 'static int part_submit(void)\n{')
        self.assertIn('macros->recording=1;', submit)
        self.assertIn('if(macros){macros->recording=0;spans_keep(b->count);}', submit)
        self.assertNotIn('recording=1', function(script, 'static int check_file(const char *path,char *why,int size,int remember)\n{'))
        self.assertNotIn('recording=1', function(script, 'static int handler_for('))
        self.assertIn('if(macros)macros_leave(-1,state);', function(script, 'static void on_end('))

    def test_documented(self):
        doc = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('`dbgscript NAME: macro M begins (call M WORDS, at line L)`', doc)
        self.assertIn('`stops with its part: STATE`', doc)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('| The macro names of a running script (', cost)
        native = (ROOT / 'tests' / 'aga_exec_test.c').read_text(encoding='utf-8')
        self.assertIn('WHICH MACRO RUNS (DBGSCRIPT-SAYS-WHICH-SCRIPT-75)', native)


if __name__ == '__main__':
    unittest.main()
