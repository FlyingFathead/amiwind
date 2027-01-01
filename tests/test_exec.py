# SPDX-License-Identifier: GPL-3.0-only
"""The frame-driven step executor and its batches (CONSOLE-HOST-CHANNEL-FAST-73).

The engine side runs in host C (tests/aga_exec_test.c): the rules of a step and a batch file (aw_exec_rules.c), and the
executor (aw_exec.c) on simulated frames through the real remote console transport (aw_remote.c), every state reached
and the trace file read line by line. Here also: the wiring the fixture leaves out (the frame order in host.c, the
unknown command and Host_Error hooks, the console and sound taps, the dbg row), the probe's batch step
(tools/engine_smoke.py BATCH-STEPS) in a POSIX shell against a fake game, and the measurement of the time between
console steps (tools/console_step_gaps.py) as the perf database reads it."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
import console_step_gaps  # noqa: E402
import engine_smoke  # noqa: E402
import perf_db  # noqa: E402

UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='latin-1'), flags=re.S)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class ExecutorNativeTests(unittest.TestCase):
    def test_batches_run_on_frames_with_every_state_and_their_trace(self):
        native.NativeSourceTests().compile_run('aga_exec_test.c',
                                               [SRC / 'aw_exec.c', SRC / 'aw_exec_rules.c', SRC / 'aw_remote.c',
                                                SRC / 'aw_script.c', SRC / 'aw_scriptmenu_rules.c',
                                                # the held clock's own rules (aga_exec_test.c part 14,
                                                # PLAYTHROUGH-HEALTH-CHECK-REST-77)
                                                SRC / 'aw_menudelay_rules.c'],
                                               cflags=UBSAN)


class ExecutorWiringTests(unittest.TestCase):
    def test_the_engine_builds_both_files(self):
        self.assertIn('aw_remote.c aw_exec_rules.c aw_exec.c aw_script.c aw_exec_values.c',
                      (ROOT / 'engine/aga/Makefile').read_text())

    def test_the_game_state_reader_is_set_at_start_up(self):
        # the conditions' reader of the game's state (aw_exec.h): set by AW_ExecInit through AW_ExecValuesInit, which
        # the engine's aw_exec_values.c defines (the native fixture has its own); every condition it reads is answered
        values = code('aw_exec_values.c')
        self.assertIn('void AW_ExecValuesInit(void){aw_exec_value=game_value;aw_exec_events=game_events;}', values)
        self.assertIn('AW_ExecValuesInit();', code('aw_exec.c'))
        for cond in ('HEALTH', 'MAGICKA', 'FATIGUE', 'BOUNTY', 'ITEM', 'JOURNAL', 'SKILL', 'ATTRIBUTE', 'DEAD', 'ALIVE',
                     'HOSTILE', 'TARGET', 'FOCUS'):
            self.assertIn('case AW_EXEC_W_%s:' % cond, values)
        # DBG-INTERACT-FIND-LADDER-75: the game's state runs from HEALTH to the last condition, FOCUS (aw_exec.c
        # condition); a condition past the range would never be read and its step would fail as not readable
        self.assertIn('s->cond>=AW_EXEC_W_HEALTH && s->cond<=AW_EXEC_W_FOCUS', code('aw_exec.c'))
        self.assertIn('return AW_InteractFocusIs(arg,value,seen,size);', values)
        # the events a script's handlers answer (aw_exec.h EVENTS): every one is looked at; the arrest is a guard's
        # arrest talk (aw_crime.c pursuers counts it where aw_crime_greet opened the conversation)
        for event in ('MESSAGEBOX', 'LEVELUP', 'DIALOGUE', 'DEATH', 'ARREST'):
            self.assertIn('bits|=1u<<AW_EXEC_EV_%s;' % event, values)
        crime = code('aw_crime.c')
        self.assertIn('unsigned long AW_CrimeArrests(void){return arrests;}', crime)
        self.assertRegex(crime, r'if\(aw_crime_greet && aw_crime_greet\(e\)\)\{\s*r->pursue=0;[^\n]*arrests\+\+;')

    @unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
    @unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
    def test_a_bar_in_percent_is_of_the_players_own_maximum(self):
        """MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: "health OP N%" (magicka, fatigue), by the engine's own reader: full is 100
        exactly at every maximum, a tenth below it is not; without the sign the number is the bar's own, as before; a
        maximum of none is no reading."""
        text = (SRC / 'aw_exec_values.c').read_text(encoding='latin-1')
        number = text[text.index('static const char *number_text('):]
        bars = text[text.index('    case AW_EXEC_W_HEALTH:case AW_EXEC_W_MAGICKA'):text.index('    case AW_EXEC_W_BOUNTY:')]
        source = """#include <stdio.h>
#include <stdlib.h>
#include "aw_exec_rules.h"
static struct{int valid;float current[3],maximum[3];} aw_character;
%s
static int value(int cond,const char *arg,double *value,char *seen,int size){
    static const char *const bar[3]={"health","magicka","fatigue"};char a[24],b[24];int row;
    switch(cond){
%s    }
    return 0;
}
int main(void){
    char seen[128];double v;int k,full=0,below=0;
    aw_character.valid=1;
    for(k=1;k<=6000;k++){       /* every maximum from a tenth up, whole and with its fraction */
        aw_character.maximum[0]=k/10.0f;aw_character.current[0]=aw_character.maximum[0];
        if(value(AW_EXEC_W_HEALTH,"%%",&v,seen,sizeof seen) && v==100)full++;
        aw_character.current[0]=aw_character.maximum[0]-.05f;
        if(value(AW_EXEC_W_HEALTH,"%%",&v,seen,sizeof seen) && v<100)below++;
    }
    printf("full %%d below %%d\\n",full,below);
    aw_character.maximum[1]=60;aw_character.current[1]=28;
    k=value(AW_EXEC_W_MAGICKA,"%%",&v,seen,sizeof seen);printf("%%d %%.3f %%s\\n",k,v,seen);
    k=value(AW_EXEC_W_MAGICKA,"",&v,seen,sizeof seen);printf("%%d %%.3f %%s\\n",k,v,seen);
    k=value(AW_EXEC_W_FATIGUE,"%%",&v,seen,sizeof seen);printf("%%d %%s\\n",k,seen);
    return 0;
}
""" % (number[:number.index('\n}\n') + 3], bars)
        with tempfile.TemporaryDirectory() as tmp:
            c, exe = Path(tmp) / 'bars.c', Path(tmp) / 'bars'
            c.write_text(source, encoding='latin-1')
            subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', *UBSAN, '-I' + str(SRC), str(c), '-o', str(exe)], check=True)
            out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines()
        self.assertEqual(out, ['full 6000 below 6000', '1 46.667 magicka 28 of 60', '1 28.000 magicka 28 of 60',
                               '0 fatigue 0 of 0'])

    def test_a_map_load_is_no_death(self):
        # EXEC-DEATH-EVENT-ON-MAP-LOAD-73: while a map loads the client is not spawned and its new edict's health is 0
        # (a door-less load sets it from aw_character later); the death event waits for the spawn, or a script's
        # "on death" handler fires on the gym's or any map's first frames
        values = code('aw_exec_values.c')
        self.assertIn('if(AW_PlayerDead() && svs.clients[0].spawned)bits|=1u<<AW_EXEC_EV_DEATH;', values)
        self.assertNotIn('if(AW_PlayerDead())bits', values)
        self.assertRegex(code('server.h'), r'qboolean\s+spawned;')

    def test_dbgscript_is_wired_without_a_cost_when_no_script_runs(self):
        # DBG-SCRIPT-LOADFILE-73: the command, its dbg alias handed the words as typed, the console's Enter key, all
        # through pointers set at start-up (NULL in the other fixtures); no frame work of its own
        self.assertIn('AW_ScriptInit();', code('aw_debug.c'))
        self.assertLess(code('aw_debug.c').index('AW_ExecInit();'), code('aw_debug.c').index('AW_ScriptInit();'))
        console = code('aw_console.c')
        self.assertIn('if(n>=2 && aw_dbg_script && !Q_strcasecmp(Cmd_Argv(1),"script")){aw_dbg_script();return;}',
                      console)
        # before the word limit (DBG-SET-ATTRIBUTES-73 raised it from 12 to DEBUG_ARGS, 20): a script is longer than that
        self.assertLess(console.index('aw_dbg_script();return;'), console.index('if(n>DEBUG_ARGS)'))
        self.assertIn('if(!aw_script_entry || !aw_script_entry(line+1)){', code('keys.c'))
        script = code('aw_script.c')
        self.assertIn('Cmd_AddCommand("dbgscript",script_command);', script)
        self.assertNotIn('AW_SPIKE_STAGE', script)
        self.assertNotIn('AW_Script', code('host.c'))
        # the remote folder is looked in only while the remote console is on (no "insert volume" request elsewhere)
        body = script[script.index('static int find_file('):script.index('static int check_file(')]
        # (IMAGE-SCRIPT-NAMES-OVER-30-76: each of the name and its image name, sub[0] and sub[1], is looked for so)
        self.assertLess(body.index('if(AW_RemoteLogging()){'), body.index('AW_RemotePath(path,size,sub[i]);'))
        self.assertIn('\nPLAYTESTING|script|dbgscript|', (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8'))

    def test_the_executor_runs_after_the_remote_poll_and_before_the_command_buffer(self):
        host = code('host.c')
        poll, frame = host.index('AW_RemotePoll ()'), host.index('AW_ExecFrame ();')
        self.assertLess(poll, frame)
        self.assertLess(frame, host.index('AW_SPIKE_STAGE (AW_SP_CBUF, Cbuf_Execute ())'))
        # a Host_Error fails the running command step before the recovery chain and the longjmp
        self.assertLess(host.index('AW_ExecHostError (string);'), host.index('AW_SceneHostError (string);'))

    def test_failures_and_taps_reach_the_executor(self):
        cmd = code('cmd.c')
        self.assertRegex(cmd, r'AW_ExecUnknown \(Cmd_Argv\(0\)\);[^\n]*\n\s*Con_Printf \("Unknown command')
        self.assertLess(cmd.index('AW_MwConsoleLine (text)'), cmd.index('AW_ExecUnknown (Cmd_Argv(0));'))
        self.assertIn('AW_ExecUnknown(out);', code('aw_console.c'))   # (dbg script is handed on before it)
        self.assertIn('AW_ExecConsole (msg);', code('console.c'))
        self.assertIn('AW_ExecInit();', code('aw_debug.c'))
        snd = code('snd_dma.c')
        start = snd[snd.index('void S_StartSound'):]
        self.assertRegex(start, r'if \(!sfx\)\s*return;\s*if \(S_StartedHook\)\s*S_StartedHook \(sfx->name\);')
        # outside a batch the tap is a NULL pointer: one test a sound
        self.assertIn('void (*S_StartedHook)(const char *name);', snd)
        self.assertNotIn('S_StartedHook=AW_ExecSound', code('snd_dma.c'))
        self.assertIn('S_StartedHook=NULL;', code('aw_exec.c'))

    def test_every_printed_line_reaches_the_line_conditions(self):
        # DBGSCRIPT-WAITFOR-LINE-LOST-IN-LOAD-74: a line condition sees every line the console prints while a batch
        # runs, at each level of the console stream that prints it: on, and silent (dbgscript --silent: a reply a step
        # asked for goes to its result file and the remote log only, and to the line conditions too)
        con = code('console.c')
        body = con[con.index('void Con_Printf (char *fmt, ...)'):]
        body = body[:body.index('\n}\n')]
        silent = body[body.index('if (want == 1)'):]
        silent = silent[:silent.index('return;')]
        self.assertIn('AW_ExecConsole (msg);', silent)
        self.assertIn('AW_ExecConsole (msg);', body[body.index('con_stream_prints[0]++;'):])
        # matched as printed (aw_exec.c LINE CONDITIONS), no window of the newest bytes that a map load's lines push
        # the awaited one out of (tests/aga_exec_test.c part 10 runs it)
        self.assertNotIn('SEEN_TEXT', code('aw_exec.c'))

    def test_the_command_file_goes_to_the_executor_first(self):
        remote = code('aw_remote.c')
        body = remote[remote.index('static void run_commands(void)'):remote.index('static const char *fixed(')]
        self.assertLess(body.index('AW_ExecFromFile(text,over)'), body.index('AW_RecorderLine(text);'))
        self.assertLess(body.index('AW_ExecFromFile(text,over)'), body.index('Cbuf_AddText(text);'))
        self.assertIn('n=fread(text,1,REMOTE_CMD_MAX+1,f);', body)   # one byte past the limit: an oversize batch
        self.assertIn('fprintf(f,"batch %s\\n",AW_ExecStateLine());', remote)

    def test_the_trace_file_is_held_open_for_the_batch(self):
        # session acc3: an open, seek, write and close for each trace line made a 60-step batch take 160 ms a frame;
        # the file is opened once when a batch is accepted, written line by line unbuffered (each line on the disk when
        # written: the last line survives a crash), closed at the batch's end; the native fixture reads each line in the
        # middle of a batch (tog1)
        ex = code('aw_exec.c')
        submit = ex[ex.index('int AW_ExecSubmit('):ex.index('int AW_ExecFromFile(')]
        self.assertLess(submit.index('trace_on=AW_RemoteLogging();'), submit.index('if(trace_on)trace_open();'))
        self.assertLess(submit.index('if(trace_on)trace_open();'), submit.index('trace(&run,0,AW_EXEC_ACCEPTED,'))
        end = ex[ex.index('static void batch_end(void)'):ex.index('static void step_end(')]
        self.assertLess(end.index('trace(&run,0,state,'), end.index('trace_close();'))
        self.assertLess(end.index('trace_close();'), end.index('if(AW_ExecEndHook)'))   # before a next part opens it
        self.assertIn('trace_fh=Open((STRPTR)path,MODE_READWRITE);', ex)
        self.assertIn('Write(trace_fh,(APTR)line,len)', ex)
        self.assertIn('setvbuf(trace_fh,NULL,_IONBF,0);', ex)
        write = ex[ex.index('static void trace_sounds('):ex.index('static void trace(')]
        self.assertLess(write.index('trace_write(line,'), write.index('AW_RemoteAppend("exec-trace.txt",'))

    def test_no_float_formatting_in_the_executor(self):
        # ENGINE-FPU-UNIMPL-31: printf's float formatting runs instructions the 68040 does not implement
        for name in ('aw_exec.c', 'aw_exec_rules.c', 'aw_script.c', 'aw_exec_values.c'):
            self.assertIsNone(re.search(r'%[-+ #0]*\d*(?:\.\d+)?l?[fFeEgG]', code(name)), name)
            self.assertNotIn('%*', code(name))
            self.assertNotIn('%.*', code(name))

    def test_the_dbg_row_and_the_docs(self):
        self.assertIn('\nPLAYTESTING|batch|aw_batch|', (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8'))
        doc = (ROOT / 'docs/FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### Batches', doc)
        self.assertIn('### Scripts', doc)
        self.assertIn('`dbgscript NAME done: STATE (K of N steps ended, M not completed) in T s`', doc)
        self.assertIn('awx1 ID K/N STATE t=SECONDS f=FRAME took=SECONDS | STEP | DETAIL | SOUNDS', doc)
        self.assertIn('"aw-measure-1"', (ROOT / 'docs/PERF_DATABASE.md').read_text(encoding='utf-8'))


TRACE_B1 = '''awx1 b0 0/1 accepted t=0.500 f=4 took=0.000 | awbatch begin b0 steps 1 | file | -
awx1 b1 0/2 accepted t=1.000 f=10 took=0.000 | awbatch begin b1 steps 2 onerror stop timeout 600.000 hang 120.000 | file | -
awx1 b1 1/2 running t=1.000 f=10 took=0.000 | echo 1 | - | -
awx1 b1 1/2 completed t=1.000 f=10 took=0.000 | echo 1 | - | fx/a.wav
awx1 b1 2/2 running t=1.125 f=11 took=0.000 | nosuch | - | -
awx1 b1 2/2 failed t=1.125 f=11 took=0.000 | nosuch | unknown command "nosuch" | -
awx1 b1 0/2 failed t=1.125 f=11 took=0.125 | awbatch end b1 | 1 completed, 1 failed, 0 timed-out, 0 hang, 0 cancelled, 0 not-run | -
'''
STEPS_B1 = '{ batch_run b1 %s; read -r rest <&3; echo "rest $rest"; } 3<<\'EOF\'\n# a comment\n   echo 1\n\nnosuch\nend\ncmd after\nEOF'


@unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
class ProbeBatchStepTests(unittest.TestCase):
    """The probe's "batch" step (tools/engine_smoke.py BATCH-STEPS) against a fake game: the game takes the command
    file at the probe's next pause and then writes the state file's batch line and the trace the test gives it."""

    STUBS = ('K=1\nN=0\nlog(){ echo "log $*"; }\nalive(){ return 0; }\nshot(){ echo "shot $1"; }\n'
             'finish(){ echo "finish $1"; exit 0; }\nstall(){ echo "stall $1"; exit 0; }\n'
             'st(){ case "$1" in batch) cat $R/statebatch 2>/dev/null;; map) echo maps/seyda.bsp;; screen) echo game;; '
             '*) echo 1;; esac; }\n'
             'sleep(){ N=$((N+1)); if [ -e $R/awctl/cmd.txt ]; then mv $R/awctl/cmd.txt $R/taken-$N.txt; '
             '[ -e $R/game ] && . $R/game; fi; :; }\n')

    def block(self):
        text = engine_smoke.PROBE
        return text[text.index('# BATCH-STEPS-BEGIN'):text.index('# BATCH-STEPS-END')]

    def run_sh(self, tmp, body, trace=TRACE_B1, state='b1 failed 2 2', console=''):
        for sub in ('awctl', 'logs'):
            Path(tmp, sub).mkdir(exist_ok=True)
        Path(tmp, 'awctl', 'console.log').write_text('', encoding='utf-8', newline='\n')
        Path(tmp, 'trace.ready').write_text(trace, encoding='utf-8', newline='\n')
        Path(tmp, 'console.ready').write_text(console, encoding='utf-8', newline='\n')
        Path(tmp, 'game').write_text('cp $R/trace.ready $R/awctl/exec-trace.txt; cat $R/console.ready >> '
                                     '$R/awctl/console.log; echo "%s" > $R/statebatch\n' % state,
                                     encoding='utf-8', newline='\n')
        script = 'R=%s\n%s%s\n%s\necho done\n' % (Path(tmp).as_posix(), self.STUBS, self.block(), body)
        done = subprocess.run(['sh', '-c', script], capture_output=True, text=True, timeout=60)
        return done.stdout.splitlines()

    def test_one_file_sent_once_the_steps_judged_and_the_next_line_left_for_the_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, STEPS_B1 % 'expect 2=failed')
            taken = sorted(Path(tmp).glob('taken-*.txt'))
            self.assertEqual(len(taken), 1)       # sent once, never again
            self.assertEqual(taken[0].read_text(), 'awbatch begin b1 steps 2\necho 1\nnosuch\nawbatch end b1\n')
            kept = Path(tmp, 'logs', 'batch-b1.trace').read_text()
        self.assertNotIn('awx1 b0 ', kept)        # only this batch's lines
        self.assertIn('log batch b1 sent: 2 steps', lines)
        self.assertTrue(any(re.fullmatch(r'log batch b1 done: b1 failed 2 2 after \d+ s', l) for l in lines), lines)
        self.assertIn('log batch b1 1/2 completed took=0.000: echo 1 (-) sounds fx/a.wav', lines)
        self.assertIn('log batch b1 2/2 failed took=0.000: nosuch (unknown command "nosuch") sounds -', lines)
        self.assertIn('log batch b1: PASS, 2 of 2 steps as expected', lines)
        self.assertEqual(lines[-2:], ['rest cmd after', 'done'])

    def test_settings_go_on_the_first_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.run_sh(tmp, STEPS_B1 % 'onerror continue timeout 30 hang 5 expect 2=failed')
            taken = sorted(Path(tmp).glob('taken-*.txt'))[0].read_text()
        self.assertTrue(taken.startswith('awbatch begin b1 steps 2 onerror continue timeout 30 hang 5\n'), taken)

    def test_a_screen_record_is_never_a_step_end(self):
        # screen73's screen records (the coordinator 2026-12-11): "screen" under K/N, even one written after the step's
        # end line, never becomes that step's result
        rec = 'awx1 b1 1/2 screen t=1.000 f=10 took=0.000 | screen seq=3 why=push top=messagebox | - | -\n'
        trace = TRACE_B1.replace('fx/a.wav\n', 'fx/a.wav\n' + rec)
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, STEPS_B1 % 'expect 2=failed', trace=trace)
        self.assertIn('log batch b1 1/2 completed took=0.000: echo 1 (-) sounds fx/a.wav', lines)
        self.assertIn('log batch b1: PASS, 2 of 2 steps as expected', lines)

    def test_an_event_line_is_never_a_step_end(self):
        # aw_exec.h EVENTS: a message box during a waitfor with no handler ("event ...: no handler"), and a handler's
        # start and the resume, all under the waiting step's K/N, never its result
        ev = ('awx1 b1 1/2 event t=1.000 f=10 took=0.000 | event messagebox: no handler | - | -\n'
              'awx1 b1 1/2 event t=1.000 f=10 took=0.000 | event death: handler m.awdbg | - | -\n'
              'awx1 b1 1/2 event t=1.000 f=10 took=0.000 | resume step 1/2: echo 1 | handler m.awdbg completed in 1.000 s '
              '| -\n')
        trace = TRACE_B1.replace('fx/a.wav\n', 'fx/a.wav\n' + ev)
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, STEPS_B1 % 'expect 2=failed', trace=trace)
        self.assertIn('log batch b1 1/2 completed took=0.000: echo 1 (-) sounds fx/a.wav', lines)
        self.assertIn('log batch b1: PASS, 2 of 2 steps as expected', lines)

    def test_a_retry_line_may_run_again_and_its_last_end_is_the_result(self):
        steps = ('{ batch_run b1 expect 2=failed; read -r rest <&3; echo "rest $rest"; } 3<<\'EOF\'\n'
                 'retry 3 echo 1\nnosuch\nend\ncmd after\nEOF')
        tries = ('awx1 b1 1/2 failed t=1.000 f=10 took=0.000 | echo 1 | x | -\n'
                 'awx1 b1 1/2 running t=1.050 f=11 took=0.000 | try 2/3: echo 1 | - | -\n')
        trace = TRACE_B1.replace('awx1 b1 1/2 completed ', tries + 'awx1 b1 1/2 completed ')
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, steps, trace=trace)
        self.assertIn('log batch b1: PASS, 2 of 2 steps as expected', lines)

    def test_an_until_block_keeps_its_end_and_its_steps_may_run_again(self):
        # the session script's batch block ends at a bare "end" only outside the steps' own blocks
        steps = ('{ batch_run u1; read -r rest <&3; echo "rest $rest"; } 3<<\'EOF\'\n'
                 'until loaded tries 2\necho a\nif loaded\necho b\nend\nend\nend\ncmd after\nEOF')
        run = 'awx1 u1 %d/6 running t=1.000 f=1 took=0.000 | %s | - | -\nawx1 u1 %d/6 %s t=1.000 f=1 took=0.000 | %s | - | -\n'
        trace = ''.join(run % (k, t, k, st, t) for k, t, st in (
            (1, 'until loaded tries 2', 'completed'), (2, 'echo a', 'completed'), (3, 'if loaded', 'completed'),
            (4, 'echo b', 'completed'), (5, 'end', 'completed'), (6, 'end', 'completed'),
            (2, 'try 2/2: echo a', 'completed'), (3, 'try 2/2: if loaded', 'completed'),
            (4, 'try 2/2: echo b', 'completed'), (5, 'try 2/2: end', 'completed'), (6, 'try 2/2: end', 'completed')))
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, steps, trace=trace, state='u1 completed 6 6')
            sent = sorted(Path(tmp).glob('taken-*.txt'))[0].read_text()
        self.assertEqual(sent, 'awbatch begin u1 steps 6\nuntil loaded tries 2\necho a\nif loaded\necho b\nend\nend\n'
                               'awbatch end u1\n')
        self.assertIn('log batch u1: PASS, 6 of 6 steps as expected', lines)
        self.assertEqual(lines[-2:], ['rest cmd after', 'done'])
        # the same two runs of a step outside the until fail the run
        twice = trace + run % (1, 'until loaded tries 2', 1, 'completed', 'until loaded tries 2')
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, steps, trace=twice, state='u1 completed 6 6')
        self.assertEqual(lines[-1], 'finish FAIL batch u1: step 1 ran 2 times: until loaded tries 2')

    def test_a_skipped_branch_is_judged_by_its_own_line(self):
        steps = ('{ batch_run s1 expect 2=skipped; read -r rest <&3; echo "rest $rest"; } 3<<\'EOF\'\n'
                 'if map nowhere\necho a\nendif\nend\ncmd after\nEOF')
        trace = ('awx1 s1 1/3 running t=1.000 f=1 took=0.000 | if map nowhere | - | -\n'
                 'awx1 s1 1/3 completed t=1.000 f=1 took=0.000 | if map nowhere | false, to its end: map seyda | -\n'
                 'awx1 s1 2/3 skipped t=1.000 f=1 took=0.000 | echo a | - | -\n'
                 'awx1 s1 3/3 running t=1.050 f=2 took=0.000 | endif | - | -\n'
                 'awx1 s1 3/3 completed t=1.050 f=2 took=0.000 | endif | - | -\n')
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, steps, trace=trace, state='s1 completed 3 3')
        self.assertIn('log batch s1: PASS, 3 of 3 steps as expected', lines)

    def test_a_step_in_another_state_fails_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, STEPS_B1 % '')
        self.assertIn('shot batch-b1-fail', lines)
        self.assertEqual(lines[-1], 'finish FAIL batch b1: step 2 failed, expected completed: nosuch '
                                    '(unknown command "nosuch")')

    def test_a_step_that_ran_twice_fails_the_run(self):
        twice = TRACE_B1.replace('awx1 b1 1/2 completed', 'awx1 b1 1/2 running t=1.000 f=10 took=0.000 | echo 1 | - | -\n'
                                 'awx1 b1 1/2 completed')
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, STEPS_B1 % 'expect 2=failed', trace=twice)
        self.assertEqual(lines[-1], 'finish FAIL batch b1: step 1 ran 2 times: echo 1')

    def test_a_step_without_a_result_fails_the_run(self):
        cut = ''.join(l + '\n' for l in TRACE_B1.splitlines() if ' b1 2/2 failed ' not in l and ' b1 0/2 ' not in l)
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, STEPS_B1 % 'expect 2=failed', trace=cut)
        self.assertEqual(lines[-1], 'finish FAIL batch b1: step 2 has no result in the trace')

    def test_a_refused_batch_fails_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, STEPS_B1 % '', trace='', state='a0 completed 1 1',
                                console='batch b1 refused: a batch named b1 already ran (completed); a batch never '
                                        'runs twice\n')
        self.assertEqual(lines[-1], 'finish FAIL batch b1 refused: a batch named b1 already ran (completed); a batch '
                                    'never runs twice')

    def test_no_end_within_the_timeout_and_a_minute_fails_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, STEPS_B1 % 'timeout 1', state='b1 running 1 2')
        self.assertIn('shot batch-b1-no-end', lines)
        self.assertRegex(lines[-1], r'^finish FAIL batch b1: no end in \d+ s \(state: b1 running 1 2; '
                                    r'map maps/seyda\.bsp, screen game\)$')

    def test_a_batch_over_the_command_file_is_not_sent(self):
        body = '{ batch_run big; } 3<<\'EOF\'\necho %s\nend\nEOF' % ('x' * 4100)
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, body)
            self.assertEqual(list(Path(tmp).glob('taken-*.txt')), [])
        size = len('awbatch begin big steps 1\n') + len('echo ' + 'x' * 4100 + '\n') + len('awbatch end big\n')
        self.assertEqual(lines[-1], "finish FAIL batch big: its file is %d bytes, over the command file's 4096" % size)

    def test_the_script_loop_dispatches_batch(self):
        self.assertIn('batch\\ *) set -- ${line#batch }; batch_run "$@";;', engine_smoke.PROBE)
        self.assertIn('rtt\\ *) set -- ${line#rtt }; rtt_run "$@";;', engine_smoke.PROBE)
        self.assertIn('bulk\\ *) set -- ${line#bulk }; bulk_run "$@";;', engine_smoke.PROBE)
        self.assertLess(engine_smoke.PROBE.index('# BATCH-STEPS-END'), engine_smoke.PROBE.index('# SCRIPT:'))

    # the channel benchmark: a fake game that answers each command file it takes the way the real one does (a plain
    # file: its echoes in console.log; a batch: one end line a step and its done line in the trace)
    # (its own variable names: the probe's are shell globals too). Its echo is Quake's: each word followed by a space,
    # so the line ends "WORD " (the first session's folder round trip waited for "WORD" at the line end and timed out)
    BENCH_GAME = ('gf=$R/taken-$N.txt\n'
                  'if head -n 1 $gf | grep -q "^awbatch begin"; then set -- $(head -n 1 $gf); gid=$3; gn=$5; gk=0\n'
                  '  for gx in $(sed -n "s/^echo //p" $gf); do gk=$((gk+1)); echo "awx1 $gid $gk/$gn completed t=1.000 '
                  'f=1 took=0.000 | echo $gx | - | -" >> $R/awctl/exec-trace.txt; done\n'
                  '  echo "awx1 $gid 0/$gn completed t=1.000 f=1 took=0.000 | awbatch end $gid | - | -" >> '
                  '$R/awctl/exec-trace.txt\n'
                  'else sed -n "s/^echo \\(.*\\)$/\\1 /p" $gf >> $R/awctl/console.log; fi\n')

    def run_bench(self, tmp, body):
        for sub in ('awctl', 'logs'):
            Path(tmp, sub).mkdir(exist_ok=True)
        Path(tmp, 'awctl', 'console.log').write_text('rtt-a-10\n', encoding='utf-8', newline='\n')   # not rtt-a-1
        Path(tmp, 'game').write_text(self.BENCH_GAME, encoding='utf-8', newline='\n')
        script = 'R=%s\n%s%s\n%s\necho done\n' % (Path(tmp).as_posix(), self.STUBS, self.block(), body)
        done = subprocess.run(['sh', '-c', script], capture_output=True, text=True, timeout=60)
        return done.stdout.splitlines()

    @unittest.skipUnless(shutil.which('date') and shutil.which('sed'), 'GNU date and sed are required')
    def test_rtt_times_each_command_to_its_acknowledgement_one_at_a_time(self):
        for mode in ('folder', 'batch'):
            with tempfile.TemporaryDirectory() as tmp:
                lines = self.run_bench(tmp, 'rtt_run %s 3 a' % mode)
                taken = sorted(Path(tmp).glob('taken-*.txt'), key=lambda p: int(p.stem.split('-')[1]))
                rows = Path(tmp, 'logs', 'rtt-a.txt').read_text().splitlines()
                first = taken[0].read_text()
            self.assertEqual(len(taken), 3, mode)                        # one file a command, each sent once
            self.assertEqual(first, 'echo rtt-a-1\n' if mode == 'folder' else
                             'awbatch begin rtt-a-1 steps 1\necho rtt-a-1\nawbatch end rtt-a-1\n')
            self.assertEqual([r.split()[0] for r in rows], ['1', '2', '3'])
            self.assertTrue(all(re.fullmatch(r'\d+ \d+ \d+', r) for r in rows), rows)
            self.assertTrue(any(re.fullmatch(r'log rtt a \(%s, 3 commands one at a time\): median [\d.]+ ms, p90 \d+ ms, '
                                             r'worst \d+ ms, 3 commands in \d+ ms: [\d.]+ a second; taken by the game '
                                             r'after median [\d.]+ ms, p90 \d+ ms, worst \d+ ms' % mode, l)
                                for l in lines), lines)
            self.assertEqual(lines[-1], 'done')

    @unittest.skipUnless(shutil.which('date') and shutil.which('sed'), 'GNU date and sed are required')
    def test_bulk_sends_one_submission_and_times_the_last_acknowledgement(self):
        for mode in ('folder', 'batch'):
            with tempfile.TemporaryDirectory() as tmp:
                lines = self.run_bench(tmp, 'bulk_run %s 4 b' % mode)
                taken = list(Path(tmp).glob('taken-*.txt'))
                text = taken[0].read_text()
                row = Path(tmp, 'logs', 'bulk-b.txt').read_text()
                kept = Path(tmp, 'logs', 'batch-bulk-b.trace')
                kept = kept.read_text() if kept.exists() else None
            self.assertEqual(len(taken), 1, mode)
            body = ''.join('echo bulk-b-%d\n' % k for k in range(1, 5))
            self.assertEqual(text, body if mode == 'folder' else
                             'awbatch begin bulk-b steps 4 frame 8\n' + body + 'awbatch end bulk-b\n')
            self.assertRegex(row, r'^4 \d+ \d+\n$')
            self.assertEqual(kept is not None, mode == 'batch')
            self.assertTrue(any(re.fullmatch(r'log bulk b \(%s, 4 commands in one submission\): \d+ ms to the last '
                                             r'acknowledgement, [\d.]+ a second' % mode, l) for l in lines), lines)

    @unittest.skipUnless(shutil.which('date') and shutil.which('sed'), 'GNU date and sed are required')
    def test_the_benchmark_keeps_the_session_clock(self):
        # t0 is the probe's session start in seconds (its PASS line says "running, N s"); the benchmark's own clocks
        # once reused the name in nanoseconds, and a passing session then reported -1796957164621628815 s
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_bench(tmp, 't0=12345\nrtt_run batch 2 c\nbulk_run folder 2 d\necho "t0 $t0"')
        self.assertIn('t0 12345', lines)

    def test_the_benchmark_summary_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = Path(tmp, 'rtt.txt')
            rows.write_text('1 300\n2 100\n3 200\n4 1000\n', encoding='utf-8', newline='\n')
            done = subprocess.run(['sh', '-c', '%s\nbench_sum %s' % (self.block(), rows.as_posix())],
                                  capture_output=True, text=True, timeout=30)
        self.assertEqual(done.stdout.strip(), 'median 250 ms, p90 1000 ms, worst 1000 ms, 4 commands in 1600 ms: '
                                              '2.50 a second')


class StepGapTests(unittest.TestCase):
    LOG = ('10:00:00 cmd a\n10:00:01 cmd b\n10:00:03 cmd c\n10:00:04 shot x\n10:00:05 cmd d\n10:00:06 cmd e\n'
           'not a stamped line\n10:00:07 cmd f\n10:02:30 cmd g\n')
    TRACE = ('awx1 x 0/5 accepted t=1.000 f=1 took=0.000 | awbatch begin x | file | -\n'
             'awx1 x 1/5 running t=1.000 f=1 took=0.000 | echo 1 | - | -\n'
             'awx1 x 1/5 completed t=1.000 f=1 took=0.000 | echo 1 | - | -\n'
             'awx1 x 2/5 running t=1.125 f=2 took=0.000 | echo 2 | - | -\n'
             'awx1 x 3/5 running t=1.250 f=3 took=0.000 | sleep 1 | - | -\n'
             'awx1 x 4/5 running t=2.250 f=11 took=0.000 | echo 4 | - | -\n'
             'awx1 x 5/5 running t=2.375 f=12 took=0.000 | waitfor line 4 | - | -\n'
             'awx1 y 1/2 running t=9.000 f=60 took=0.000 | echo a | - | -\n'
             'awx1 y 2/2 running t=9.100 f=61 took=0.000 | echo b | - | -\n')

    def test_before_gaps_are_back_to_back_cmd_lines(self):
        self.assertEqual(console_step_gaps.log_gaps(self.LOG), (7, [1, 2, 1]))

    def test_after_gaps_are_command_to_command_starts_in_one_batch(self):
        commands, gaps, batches = console_step_gaps.trace_gaps(self.TRACE)
        self.assertEqual((commands, sorted(gaps), batches), (5, [0.1, 0.125], 2))

    def test_host_seconds_per_batch(self):
        log = ('20:00:00 batch x sent: 5 steps onerror continue\n20:00:01 cmd other\n'
               '20:00:07 batch x done: x completed 5 5 after 7 s\n20:00:08 batch y sent: 2 steps\n')
        self.assertEqual(console_step_gaps.batch_host_seconds(log), {'x': (5, 7)})

    def test_the_channel_benchmark_files_become_flat_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            logs = Path(tmp, 's1', 'logs')
            logs.mkdir(parents=True)
            Path(logs, 'rtt-seyda-folder.txt').write_text('1 900 400\n2 700 200\n3 1100 500\n4 500 100\n',
                                                         encoding='utf-8', newline='\n')
            Path(logs, 'bulk-seyda-batch.txt').write_text('60 6000 300\n', encoding='utf-8', newline='\n')
            out = Path(tmp, 'm-channel.json')
            args = ['channel', str(Path(logs, 'rtt-seyda-folder.txt')), str(Path(logs, 'bulk-seyda-batch.txt')),
                    '--root', tmp, '--run', 'm-channel', '--version', '0.0.73-dev2', '--commit', 'abcdef1',
                    '--out', str(out)]
            with unittest.mock.patch('sys.stdout'):
                self.assertEqual(console_step_gaps.main(args), 0)
            doc = json.loads(out.read_text(encoding='utf-8'))
        m = doc['metrics']
        self.assertEqual((m['rtt/seyda-folder/commands'], m['rtt/seyda-folder/median_ms'], m['rtt/seyda-folder/p90_ms'],
                          m['rtt/seyda-folder/worst_ms'], m['rtt/seyda-folder/per_second']), (4, 800.0, 1100, 1100, 1.25))
        self.assertEqual((m['rtt/seyda-folder/taken_median_ms'], m['rtt/seyda-folder/taken_worst_ms']), (300.0, 500))
        self.assertEqual((m['bulk/seyda-batch/commands'], m['bulk/seyda-batch/ms'], m['bulk/seyda-batch/per_second'],
                          m['bulk/seyda-batch/taken_ms']), (60, 6000, 10.0, 300))
        self.assertEqual([i['path'] for i in doc['inputs']], ['s1/logs/rtt-seyda-folder.txt',
                                                              's1/logs/bulk-seyda-batch.txt'])
        with self.assertRaises(ValueError):
            console_step_gaps.measure_channel([Path('steps.log')], None)

    def test_the_measurement_is_written_once_and_lands_in_the_perf_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp, 'sessions', 's1', 'logs', 'steps.log')
            log.parent.mkdir(parents=True)
            log.write_text(self.LOG, encoding='utf-8', newline='\n')
            out = Path(tmp, 'measures', 'm-before.json')
            args = ['before', '--root', str(Path(tmp, 'sessions')), '--newest', '5', '--run', 'm-before',
                    '--version', '0.0.73-dev2', '--commit', 'abcdef1', '--out', str(out)]
            with unittest.mock.patch('sys.stdout'):
                self.assertEqual(console_step_gaps.main(args), 0)
                with unittest.mock.patch('sys.stderr'):
                    self.assertEqual(console_step_gaps.main(args), 2)      # never overwritten
            doc = json.loads(out.read_text(encoding='utf-8'))
            self.assertEqual((doc['schema'], doc['subject'], doc['phase']), ('aw-measure-1', 'console-step-gaps',
                                                                             'before'))
            self.assertEqual({k: doc['metrics'][k] for k in ('sessions', 'command_lines', 'gaps', 'median_s',
                                                              'p90_s', 'max_s')},
                             {'sessions': 1, 'command_lines': 7, 'gaps': 3, 'median_s': 1, 'p90_s': 2, 'max_s': 2})
            self.assertEqual(doc['inputs'][0]['path'], 's1/logs/steps.log')
            db = perf_db.PerfDb(Path(tmp, 'perf.db'))
            self.assertEqual(db.ingest_path(out), [('measures/m-before.json', 'new')])
            self.assertEqual(db.db.execute("SELECT value FROM metrics WHERE scope='console-step-gaps/before' AND "
                                           "name='gaps'").fetchone(), (3.0,))
            self.assertEqual(db.db.execute("SELECT item FROM sizes WHERE run='m-before'").fetchone(),
                             ('input/s1/logs/steps.log',))
            db.close()


if __name__ == '__main__':
    unittest.main()
