# SPDX-License-Identifier: GPL-3.0-only
"""dbg stucktest on|off|auto|now (DBG-STUCK-TEST-75): "am I stuck?" by the player's own keys. The rules natively
(tests/aga_stucktest_test.c: the 24 tries' order and keys, the gain that counts, never in the air or inside a solid,
UNSTUCK, STUCK, HELD, the time limit, auto's watch); the step executor's hold and its STUCK natively
(tests/aga_exec_test.c part 13, run by tests/test_exec.py); here the engine's wiring: the hooks in the move path, the
keys only (nothing moves him), the clocks held, auto by default and on the automated walk only, the STUCK line's place
rows, the walk ending "failed: stuck", the ledger's kind of its own, the catalogue row, the console page, the docs and
the cost row. Fails on an engine without the command."""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
import macro_library as ml  # noqa: E402

UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def function(text, head):
    start = text.index(head)
    return text[start:text.index('\n}', start) + 2]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_the_tries_the_gain_and_the_verdicts(self):
        native.NativeSourceTests().compile_run('aga_stucktest_test.c', [SRC / 'aw_stucktest_rules.c'], cflags=UBSAN)


class EngineWiring(unittest.TestCase):
    def test_command_catalogue_console_page_docs_and_cost(self):
        glue = code('aw_stucktest.c')
        self.assertIn('Cmd_AddCommand("aw_stucktest",command);', glue)
        debug = code('aw_debug.c')
        self.assertIn('{void AW_StuckTestInit(void);AW_StuckTestInit();}', debug)
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_watchpace_rules.c aw_watchpace.c aw_stucktest_rules.c aw_stucktest.c', makefile)
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        row = [r for r in catalogue.splitlines() if r.startswith('PLAYTESTING|stucktest|aw_stucktest|')]
        self.assertEqual(len(row), 1)
        for part in ('[on / off / auto / now] [UNITS [SECONDS]]', 'STUCK: ', 'auto (default)', '(cost: '):
            self.assertIn(part, row[0])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg stucktest` |', page)
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### Am I stuck?', dev)
        self.assertIn('[Am I stuck?](#am-i-stuck)', dev)
        self.assertIn('failed: stuck', dev)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('../FS-UAE-DEVELOPMENT.md#am-i-stuck', cost)
        self.assertIn('`dbg stucktest`', cost)
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_stucktest.c', 'engine/aga/src/aw_stucktest.h',
                     'engine/aga/src/aw_stucktest_rules.c', 'tests/aga_stucktest_test.c', 'tests/test_stucktest.py'):
            self.assertIn('"%s"' % name, files)

    def test_the_hooks_in_the_move_path(self):
        # the test takes the frame instead of the move hook (the walk, aw_aim follow and dbg view walk wait under
        # it); the hook itself is untouched, its first test still aw_aim follow's one flag
        send = function(code('cl_input.c'), 'void CL_SendMove (usercmd_t *cmd)')
        self.assertIn('if (!(aw_stucktest_take && aw_stucktest_take(cmd)) && aw_walkto_move)\n\t\taw_walkto_move(cmd);',
                      send)
        self.assertLess(send.index('aw_stucktest_take(cmd)'), send.index('AW_IntroMove(cmd);'))
        self.assertNotIn('aw_stucktest', function(code('aw_debug.c'), 'static void walkto_move(usercmd_t *cmd){'))
        # the move as sent: after the game's locks, before it is kept and written
        self.assertLess(send.index('AW_IntroMove(cmd);'), send.index('aw_stucktest_sent(cmd);'))
        self.assertLess(send.index('aw_stucktest_sent(cmd);'), send.index('cl.cmd = *cmd;'))
        # the executor: no step starts while a test runs, in the frame and in the chain of command steps
        exe = code('aw_exec.c')
        self.assertIn('if(aw_stucktest_hold && aw_stucktest_hold())return;', function(exe, 'static void chain(void)'))
        frame = function(exe, 'void AW_ExecFrame(void)')
        self.assertLess(frame.index('if(running())return;'),
                        frame.index('if(aw_stucktest_hold && aw_stucktest_hold())return;'))
        self.assertLess(frame.index('if(aw_stucktest_hold && aw_stucktest_hold())return;'), frame.index('next_step()'))
        # the frame and the hold only while a test runs; the watch only while not off
        hooks = function(code('aw_stucktest.c'), 'static void hooks(void){')
        for part in ('aw_stucktest_sent=st.mode!=AW_ST_OFF || st.test.on?sent:NULL;',
                     'aw_stucktest_take=st.test.on?take:NULL;', 'aw_stucktest_hold=st.test.on?hold:NULL;'):
            self.assertIn(part, hooks)

    def test_the_players_own_keys_only(self):
        glue = re.sub(r'/\*.*?\*/', '', code('aw_stucktest.c'), flags=re.S)
        # nothing writes his place, his speed or his view; no teleport, no noclip, no move type
        for banned in (r'v\.origin\s*\[[^]]*\]\s*=[^=]', r'VectorCopy\s*\([^;]*,\s*\w+->v\.(origin|velocity|angles)\)',
                       r'v\.velocity\s*\[[^]]*\]\s*=[^=]', r'viewangles\s*\[[^]]*\]\s*=[^=]', r'fixangle',
                       r'SV_LinkEdict', r'movetype', r'noclip', r'aw_tp', r'AW_Teleport', r'SV_Move\s*\('):
            self.assertIsNone(re.search(banned, glue), banned)
        take = function(code('aw_stucktest.c'), 'static int take(usercmd_t *cmd){')
        # the keys as CL_BaseMove makes them, Shift and the jump key as the player's own commands
        for part in ('cmd->forwardmove=k.forward>0?cl_forwardspeed.value*run:k.forward<0?-cl_backspeed.value*run:0;',
                     'cmd->sidemove=k.side*cl_sidespeed.value*run;', 'run=k.run?cl_movespeedkey.value:1;',
                     'Cbuf_AddText("+speed\\n");', 'Cbuf_AddText("-speed\\n");', 'Cbuf_AddText("+jump\\n");',
                     'Cbuf_AddText("-jump\\n");'):
            self.assertIn(part, take)
        # the walk's and the executor's clocks stand still for the test
        self.assertIn('if(d>0){AW_InteractHold(d);AW_ScriptHeld(d);}', take)
        # the body traced each frame, so a box inside a solid or fallen through never gains
        self.assertIn('AW_BodyStateOf(p,&body,1);', take)
        # Shift and the jump key back as found
        back = function(code('aw_stucktest.c'), 'static void keys_back(void){')
        self.assertIn('if(((in_speed.state&1)!=0)!=st.speed_was)', back)
        self.assertIn('if(st.jump_down){Cbuf_AddText("-jump\\n");st.jump_down=0;}', back)

    def test_auto_by_default_and_on_the_automated_walk_only(self):
        glue = code('aw_stucktest.c')
        init = function(glue, 'void AW_StuckTestInit(void)')
        self.assertIn('st.mode=AW_ST_AUTO;st.min=AW_ST_MIN_DEFAULT;st.limit=AW_ST_SECONDS_DEFAULT;', init)
        sent = function(glue, 'static void sent(const usercmd_t *cmd){')
        self.assertIn('(st.mode==AW_ST_AUTO && !aw_interact_frame)', sent)
        self.assertIn('if(AW_StuckWatch(&st.watch,held,p->v.origin,d,st.min)){', sent)
        head = (SRC / 'aw_stucktest.h').read_text(encoding='latin-1')
        self.assertEqual(float(re.search(r'#define AW_ST_MIN_DEFAULT ([\d.]+)f', head).group(1)),
                         float(re.search(r'#define AW_IX_STALL_GAIN ([\d.]+)f', code('aw_interact.h')).group(1)))
        # auto waits longer than the walk's own stall recovery
        self.assertGreater(float(re.search(r'#define AW_ST_AUTO_SECONDS ([\d.]+)', head).group(1)),
                           float(re.search(r'#define AW_IX_STALL_SECONDS ([\d.]+)', code('aw_interact.h')).group(1)))

    def test_the_stuck_line_and_its_failure(self):
        finish = function(code('aw_stucktest.c'), 'static void finish(int v,const char *why){')
        stuck = finish[finish.index('case AW_ST_STUCK:'):finish.index('default:')]
        for part in ('"STUCK: no try moved him more than %.0f units in %.1f s', 'place(at,sizeof(at));',
                     'feet local %ld %ld %ld; body %s; fatigue %.0f of %.0f (%.0f at the start); "',
                     'gains %s; the walker\'s last refusal: %s', 'AW_BodyStateOf(p,&body,1)',
                     'AW_StuckGainWords(&st.test,gains,sizeof(gains));', 'refusal=AW_InteractRefusal();'):
            self.assertIn(part, finish if part.startswith('place(') else stuck)
        # the walk under way is told first; the step fails and the batch stops unless the walk took the assisted lane's
        # teleport (MSQ-ASSISTED-LANE-75: up to 30faf5331 both were called whatever the lane)
        self.assertIn('if(!AW_InteractStuck(detail))AW_ExecStuck(detail);', stuck)
        # the place words are the debug HUD's (map, Interior or Exterior, cell, region, local and global, facing, tilt)
        place = function(code('aw_interact.c'), 'static void place_words(edict_t *p,char *out,int size){')
        for part in ('Exterior, cell %ld,%ld (%s), local %ld %ld %ld, global %ld %ld %ld, facing %s',
                     'Interior, cell \\"%s\\", local %ld %ld %ld, facing %s'):
            self.assertIn(part, place)
        # the walk under way ends "failed: stuck" and says so (0: the batch stops); only the assisted lane's rule lets
        # it take the teleport instead (MSQ-ASSISTED-LANE-75; its cases in tests/test_lane.py)
        ix = function(code('aw_interact.c'), 'int AW_InteractStuck(const char *detail){')
        self.assertIn('fail("stuck","%s",detail && *detail?detail:"STUCK");\n    return 0;\n}', ix)
        self.assertIn('if(AW_InteractStuckFallback(ix.how,target_kind(),ix.lane,ix.teleported)){', ix)
        # the executor: never retried, the batch stopped whatever its onerror
        exe = function(code('aw_exec.c'), 'void AW_ExecStuck(const char *line)')
        for part in ('end_as=AW_EXEC_FAILED;run.on_error_continue=0;', 'if(running())step_end(AW_EXEC_FAILED,why);',
                     'else event_line(current+1,"stuck",why,1);'):
            self.assertIn(part, exe)

    def test_the_ledger_counts_a_stuck_run_as_a_failure_of_its_own(self):
        pr, ql = ml._readers()
        stuck = ('STUCK: no try moved him more than 8 units in 31.2 s (24 of 24 tries made; begun by auto: the move '
                 'keys held 3 s without 8 units): at map vf2380, Exterior, cell 18,3 (Azura\'s Coast Region), local '
                 '-644 -428 -12, global 148976 26860 -76, facing W 270 P:19; feet local -644 -428 -40; body SWIMMING; '
                 'fatigue 120 of 250 (180 at the start); gains walk F 0.0; the walker\'s last refusal: none')
        detail = 'STUCK: no try moved him more than 8 units; at map vf2380, Exterior; body SWIMMING'
        seg = [(1, 'batch s1 step 1/3 completed in 0.0 s: dbg goto ref 47977 run path at tests/macros/x.awdbg:4'),
               (2, stuck),
               (3, 'batch s1 step 2/3 failed in 34.0 s: waitfor line "goto: done" timeout 600 (%s) at '
                   'tests/macros/x.awdbg:5' % detail),
               (4, 'batch s1 step 3/3 not-run: echo after'),
               (5, 'batch s1 done: failed (1 completed, 1 failed, 1 not-run) in 34.0 s')]
        row = {'verdict': 'FAILED', 'still': None}
        f = ml.failure_of(pr, ql, Path('.'), row, ('FAIL', 'step 2'), seg, None)
        self.assertEqual((f['kind'], f['step'], f['origin'], f['line']),
                         ('stuck', '2/3', 'tests/macros/x.awdbg:5', stuck))
        # a step that failed for its own reason keeps its kind, a STUCK line elsewhere in the run or not
        other = list(seg)
        other[2] = (3, 'batch s1 step 2/3 timed-out in 600.0 s: waitfor line "goto: done" timeout 600 '
                       '(not true after 600.000 s (timeout 600.000 s): no line) at tests/macros/x.awdbg:5')
        f = ml.failure_of(pr, ql, Path('.'), row, ('FAIL', 'step 2'), other, None)
        self.assertEqual(f['kind'], 'timed-out')
        # between steps: no failed step, the event and the STUCK line
        between = [seg[0], seg[1], (3, 'batch s1 stuck (%s)' % detail), (4, 'batch s1 step 2/2 not-run: echo after'),
                   (5, 'batch s1 done: failed (1 completed, 1 not-run) in 34.0 s')]
        f = ml.failure_of(pr, ql, Path('.'), row, ('FAIL', 'x'), between, None)
        self.assertEqual((f['kind'], f['line']), ('stuck', stuck))


if __name__ == '__main__':
    unittest.main()
