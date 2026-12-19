# SPDX-License-Identifier: GPL-3.0-only
"""dbg watchpace on|off (TOOLKIT-LIVE-TEST-VIEW-73): an automated playthrough at a pace a person can follow on a live
view. The rules natively (tests/aga_watchpace_test.c: the turn at the watch rate and the one-frame turn with the pace
off, the reading pause's length from a text, the pause in dbg menudelay's queue); the step executor's hold natively
(tests/aga_exec_test.c part 12, run by tests/test_exec.py: no step starts while it holds, the waits never run out
because of it); here the engine's wiring: the command, off by default and costing nothing while off, not saved, the
automation's view turns through the move hook and the aim commands, its clocks held for the turn, the reading surfaces
it reads, the catalogue row, the console page and the docs. Fails on an engine without the command."""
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


def function(text, head):
    start = text.index(head)
    return text[start:text.index('\n}', start) + 2]


def ix_doubles():
    """Every double of aw_interact.c's run state ix (walk's own two by their struct, aw_interact.h)."""
    text = code('aw_interact.c')
    end = text.index('\n} ix;')
    body = text[text.rindex('\nstatic struct {', 0, end):end]
    body = re.sub(r'/\*.*?\*/', '', body, flags=re.S)
    names = []
    for decl in re.findall(r'\bdouble\s+([^;]+);', body):
        names += [n.strip() for n in decl.split(',')]
    walk = re.search(r'typedef struct \{double ([^;]+);[^}]*\} aw_ix_walk_t;', code('aw_interact.h'))
    if re.search(r'\baw_ix_walk_t\s+walk;', body):
        names += ['walk.' + n.strip() for n in walk.group(1).split(',')]
    return names


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_the_turn_and_the_reading_pause(self):
        native.NativeSourceTests().compile_run('aga_watchpace_test.c',
                                               [SRC / 'aw_watchpace_rules.c', SRC / 'aw_menudelay_rules.c'],
                                               cflags=UBSAN)


class EngineWiring(unittest.TestCase):
    def test_command_catalogue_console_page_and_docs(self):
        glue = code('aw_watchpace.c')
        self.assertIn('Cmd_AddCommand("aw_watchpace",command);', glue)
        debug = code('aw_debug.c')
        self.assertIn('{void AW_WatchPaceInit(void);AW_WatchPaceInit();}', debug)
        # after the load hook's other owners (dbg menudelay, dbg charactermenu), so none of them replaces it
        self.assertLess(debug.index('AW_MenuDelayInit();'), debug.index('AW_WatchPaceInit();'))
        self.assertLess(debug.index('AW_CharMenuInit();'), debug.index('AW_WatchPaceInit();'))
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_menudelay_rules.c aw_menudelay.c aw_watchpace_rules.c aw_watchpace.c', makefile)
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        row = [r for r in catalogue.splitlines() if r.startswith('INPUT|watchpace|aw_watchpace|')]
        self.assertEqual(len(row), 1)
        self.assertIn('[on / off; no argument: status]', row[0])
        self.assertIn('(cost when on: ', row[0])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg watchpace` |', page)
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### A watchable pace', dev)
        self.assertIn('[A watchable pace](#a-watchable-pace)', dev)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('../FS-UAE-DEVELOPMENT.md#a-watchable-pace', cost)
        self.assertIn('`dbg watchpace on`', cost)
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_watchpace.c', 'engine/aga/src/aw_watchpace.h',
                     'engine/aga/src/aw_watchpace_rules.c', 'tests/aga_watchpace_test.c', 'tests/test_watchpace.py'):
            self.assertIn('"%s"' % name, files)

    def test_off_by_default_and_costs_nothing_while_off(self):
        glue = code('aw_watchpace.c')
        self.assertRegex(glue, r'\nstatic struct \{\n    int on,turning;')   # zero: off
        on = function(glue, 'static void watchpace_set(int on)')
        # every hook only while on, and put back when off
        for part in ('move_before=aw_walkto_move;aw_walkto_move=paced_move;',
                     'aw_watchpace_hold=hold;aw_menudelay_rest=reading_rest;aw_watchpace_turned=turned;',
                     'if(aw_walkto_move==paced_move)aw_walkto_move=move_before;',
                     'aw_watchpace_hold=NULL;aw_menudelay_rest=NULL;aw_watchpace_turned=NULL;aw_fight_watch_rate=0;'):
            self.assertIn(part, on)
        self.assertNotIn('aw_walkto_move=', glue.replace(on, ''))
        # the consumers: one pointer or number test each while off, and today's path after it
        frame = function(code('aw_exec.c'), 'void AW_ExecFrame(void)')
        self.assertLess(frame.index('if(running())return;'),
                        frame.index('if(aw_watchpace_hold && aw_watchpace_hold())return;'))
        self.assertLess(frame.index('if(aw_watchpace_hold && aw_watchpace_hold())return;'), frame.index('next_step()'))
        self.assertIn('if(aw_watchpace_hold && aw_watchpace_hold())return;', function(code('aw_exec.c'),
                                                                                      'static void chain(void)'))
        md = code('aw_menudelay.c')
        self.assertIn('static int reading_rest(void){return aw_menudelay_rest?aw_menudelay_rest(1):0;}', md)
        for name in ('AW_ScriptKey', 'AW_ScriptButton'):
            body = function(md, 'int %s(' % name)
            self.assertLess(body.index('if(r>0)return resting(&e,r);'), body.index('if(AW_MdImmediate(&md)){'), name)
        self.assertNotIn('reading_rest', function(md, 'int AW_ScriptMove('))   # a pointer move never waits to read
        self.assertIn('int AW_ScriptNow(void){return AW_MdImmediate(&md) && !(aw_menudelay_rest && '
                      'aw_menudelay_rest(0)>0);}', md)
        read = function(md, 'int AW_ScriptRead(int tag)')
        self.assertIn('if(r<=0)return 1;', read)   # no pause due: at once, as the reader did without it
        self.assertIn('need+=e->rest/1000.0;', code('aw_menudelay_rules.c'))
        fight = code('aw_fight.c')
        self.assertIn('if(aw_fight_watch_rate>0 && aw_fight_watch_rate<AW_FIGHT_TURN_RATE)', function(fight,
                      'static float turn_step(void)'))
        self.assertEqual(fight.count('AW_FIGHT_TURN_RATE*(float)host_frametime'), 1)   # the mouse's rate, once
        self.assertEqual(fight.count('turn_step()'), 2)                                 # both turns of the helper

    def test_not_saved_new_game_and_a_load_set_it_off(self):
        glue = code('aw_watchpace.c')
        self.assertIn('AW_ResetRegister("the watchable pace (dbg watchpace)",watchpace_reset,watchpace_digest);', glue)
        self.assertIn('watchpace_set(0);', function(glue, 'static void watchpace_reset(int new_game)'))
        load = function(glue, 'static void watchpace_load_started(void)')
        self.assertIn('watchpace_set(0);', load)
        self.assertIn('if(load_before)load_before();', load)
        self.assertGreaterEqual(int(re.search(r'#define AW_RESET_MODULES (\d+)', code('aw_reset.h')).group(1)), 34)

    def test_the_automation_waits_for_its_turn(self):
        glue = code('aw_watchpace.c')
        move = function(glue, 'static void paced_move(usercmd_t *cmd)')
        # a turn under way takes the frame before the automation runs; a jump it made becomes a turn
        self.assertLess(move.index('if(wp.turning && turn_frame(cmd))'), move.index('move_before(cmd);'))
        self.assertLess(move.index('move_before(cmd);'), move.index('if(AW_WpBeyond(from,to,'))
        turn = function(glue, 'static int turn_frame(usercmd_t *cmd)')
        for part in ('cmd->forwardmove=0;cmd->sidemove=0;cmd->upmove=0;', 'AW_InteractHold(d);AW_ScriptHeld(d);',
                     'AW_WpTurn(v,wp.want,pitch_rate(),yaw_rate(),host_frametime)', 'AW_WP_FOREIGN'):
            self.assertIn(part, turn)
        # the rates: the watch rate under the game's own turn keys (cl_input.c's defaults)
        self.assertIn('AW_WpRate(AW_WP_TURN_RATE,cl_yawspeed.value)', glue)
        self.assertIn('AW_WpRate(AW_WP_TURN_RATE,cl_pitchspeed.value)', glue)
        rate = float(re.search(r'#define AW_WP_TURN_RATE ([\d.]+)f', code('aw_watchpace.h')).group(1))
        keys = code('cl_input.c')
        for name in ('cl_yawspeed', 'cl_pitchspeed'):
            self.assertLessEqual(rate, float(re.search(r'\{"%s","([\d.]+)"\}' % name, keys).group(1)))
        # the aim commands that set the view at once hand the turn over, after their own set
        aim = code('aw_debug.c')
        aim = aim[aim.index('static void aim(void) {'):aim.index('static void help(void)')]
        once = code('aw_aimat.c')
        once = once[once.index('int AW_AimAtCommand(void){'):once.index('void AW_AimAtFrame(void){')]
        for body in (aim, once):
            self.assertLess(body.index('p->v.fixangle=1;'),
                            body.index('if(aw_watchpace_turned)aw_watchpace_turned(before);'))

    def test_every_clock_of_the_interact_run_moves_on_by_the_turn(self):
        hold = function(code('aw_interact.c'), 'void AW_InteractHold(double seconds){')
        listed = set(re.findall(r'&ix\.([a-z_.]+)', hold))
        not_clocks = {'watched'}   # the game's time since the use: the world ran on during the turn
        doubles = ix_doubles()
        self.assertGreater(len(doubles), 20)
        self.assertEqual(sorted(set(doubles) - not_clocks - listed), [], 'a clock of ix not held for the turn')
        self.assertEqual(sorted(listed - set(doubles)), [])
        self.assertIn('if(*clocks[i]!=0)', hold)   # an unset clock (0) stays unset

    def test_the_reading_surfaces(self):
        glue = function(code('aw_watchpace.c'), 'static int unread(int take,const char **what)')
        for part in ('AW_MsgBoxScreenMark()', 'AW_MsgBoxText()', 'AW_ReaderPageText(&t)', 'AW_DialWindowActive()',
                     'AW_DialWindowWords()', 'AW_UINoticeLatest(&mark)', 'AW_UISubtitleIs(t)'):
            self.assertIn(part, glue)
        self.assertIn('const char *AW_MsgBoxText(void) {return AW_MsgBoxActive()?box.text:"";}', code('aw_msgbox.c'))
        dialwin = code('aw_dialwin.c')
        self.assertIn('count_words(text,len);', function(dialwin, 'static void append_spans('))
        reader = code('aw_reader.c')
        self.assertIn('int AW_ReaderPageText(const char **out)\n{', reader)
        command = function(reader, 'static void reader_command(void)')
        self.assertLess(command.index('r=AW_ScriptRead(AW_SI_READER);'), command.index('reader_act(take);'))
        self.assertIn('AW_ScriptOnDone(AW_SI_READER,reader_read);', command)
        self.assertIn('WEAK int AW_ScriptRead(int tag){(void)tag;return 1;}',
                      (ROOT / 'tests' / 'aga_hook_stubs.c').read_text(encoding='utf-8'))
        for banned in ('AW_StateSet', 'AW_CharacterSet', 'Cbuf_', 'Key_Event'):   # only timing: nothing given here
            self.assertNotIn(banned, code('aw_watchpace.c'))


if __name__ == '__main__':
    unittest.main()
