# SPDX-License-Identifier: GPL-3.0-only
"""The gameplay recorder's contracts in the engine source (GAME-RECORDER-61, docs/GAME_RECORDER.md).

A replay retraces a recording only when the recorder sees every input at the same point of the frame as the live
game, the frame's length and the random rolls follow the game's frames, and nothing writes during play. These checks
keep those hooks where they are. The macro recorder's rules run in host C (tests/aga_macro_test.c): the frame stream's
records, the start place and its place row, the checkpoints, the recording's text form, the exact macro text written
for a stream with console commands, the field-by-field compare and its stop line, the repeat's last lines, a "here"
pass far from its start, and the library's sample, which the same code writes (run this file with --write-sample to
write it again after a format change).
"""
import os
from pathlib import Path
import re
import shutil
import sys
import unittest

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
# the library's sample of a recorded macro (tests/macros/README.md), written by the recorder's own code
SAMPLE = ROOT / 'tests' / 'macros' / 'mechanics' / 'tooling' / 'recorded_sample'


def source(name):
    text = (SRC / name).read_text(encoding='utf-8')
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)


def body(text, name):
    start = re.search(r'\b' + name + r'\s*\([^;{}]*\)\s*\{', text).end()
    depth = 1
    for end in range(start, len(text)):
        depth += (text[end] == '{') - (text[end] == '}')
        if not depth:
            return text[start:end]
    raise AssertionError('unclosed function: ' + name)


def order(text, *calls):
    """Positions of CALLS in TEXT, each after the one before."""
    at, found = 0, []
    for call in calls:
        i = text.find(call, at)
        if i < 0:
            raise AssertionError('%s not found after %s' % (call, found[-1] if found else 'the start'))
        found.append(call)
        at = i + len(call)


class GameRecorderSource(unittest.TestCase):
    def test_host_frame_order(self):
        frame = body(source('host.c'), '_Host_Frame')
        # the per-wall-clock roll only while the recorder is off; the frame's length right after it is decided; the
        # replay's keys and lines after the live input and the remote poll, before the command buffer runs
        self.assertRegex(frame, r'if\s*\(\s*!\s*AW_RecorderActive\s*\(\s*\)\s*\)\s*rand\s*\(\s*\)')
        order(frame, 'Host_FilterTime', 'AW_RecorderFrame', 'Sys_SendKeyEvents', 'IN_Commands', 'AW_RemotePoll',
              'AW_RecorderInput', 'Cbuf_Execute', 'CL_SendCmd', 'Host_ServerFrame')

    def test_keys_seen_first(self):
        event = body(source('keys.c'), 'Key_Event')
        first = event.find('AW_RecorderKey')
        self.assertGreater(first, 0)
        for later in ('keydown[key]', 'AW_MovieKey', 'Cbuf_AddText', 'K_ALTM'):
            self.assertLess(first, event.find(later), later)

    def test_move_after_mouse(self):
        send = body(source('cl_main.c'), 'CL_SendCmd')
        order(send, 'CL_BaseMove', 'IN_Move', 'AW_RecorderMove', 'CL_SendMove')

    def test_remote_lines_kept_before_they_run(self):
        run = body(source('aw_remote.c'), 'run_commands')
        order(run, 'AW_RecorderLine', 'Cbuf_AddText')

    def test_no_autosave_while_running(self):
        tick = body(source('aw_save.c'), 'AW_SaveTick')
        self.assertRegex(tick, r'if\s*\([^;]*AW_RecorderActive\s*\(\s*\)\s*\)\s*return')
        self.assertLess(tick.find('AW_RecorderActive'), tick.find('AW_SaveWrite'))

    def test_save_write_and_recorder_share_one_encoder(self):
        save = source('aw_save.c')
        self.assertIn('encode_world(label,1,', body(save, 'AW_SaveWrite'))
        self.assertIn('encode_world("Recording",0,', body(save, 'AW_SaveEncodeNow'))
        self.assertIn('load_decoded(&candidate)', body(save, 'AW_SaveRead'))
        self.assertIn('load_decoded(&candidate)', body(save, 'AW_SaveLoadBytes'))

    def test_no_file_access_in_the_frame_hooks(self):
        rec = source('aw_recorder.c')
        for hook in ('AW_RecorderFrame', 'AW_RecorderInput', 'AW_RecorderKey', 'AW_RecorderLine', 'AW_RecorderMove',
                     'AW_RecorderDraw', 'AW_RecorderTyped', 'commit', 'add_check', 'compare', 'read_frame', 'run_frame',
                     'run_checks', 'run_compare', 'run_read', 'pass_done'):
            self.assertNotRegex(body(rec, hook), r'\bf(open|write|read)\s*\(', hook)
        # the one write is at the stop, the one read at the start of a playback; a macro's two files are written at
        # its stop and its recording read when its script's begin step (or a repeat) asks for it
        self.assertRegex(body(rec, 'write_file'), r'fopen\s*\(\s*path\s*,\s*"wb"\s*\)')
        self.assertRegex(body(rec, 'play_start'), r'fopen\s*\(\s*path\s*,\s*"rb"\s*\)')
        self.assertEqual(len(re.findall(r'fopen\s*\(\s*path\s*,\s*"wb"\s*\)', body(rec, 'macro_write'))), 2)
        self.assertRegex(body(rec, 'macro_read'), r'fopen\s*\(\s*path\s*,\s*"rb"\s*\)')
        order(body(rec, 'record_end'), 'add_check()', 'macro_write(why,next)')
        self.assertIn('record_end(why,NULL);', body(rec, 'record_stop'))
        # a long recording's part ends where its frames go on: at a frame in play, never in the frame hooks' files
        self.assertIn('next_part(why)', body(rec, 'AW_RecorderFrame'))
        self.assertNotRegex(body(rec, 'next_part'), r'\bf(open|write|read)\s*\(')

    def test_version_line_words(self):
        rec = source('aw_recorder.c')
        self.assertIn('" (RECORDING)"', rec)
        self.assertIn('" (PLAYBACK)"', rec)
        self.assertIn('"AmiWind v" AMIWIND_VERSION "%s"', body(rec, 'AW_RecorderDraw'))
        self.assertIn('AW_RecorderSuffix()', body(source('aw_hud.c'), 'Sbar_Draw'))
        # the console's notify lines start below it
        self.assertIn('AW_RecorderLineShown', body(source('console.c'), 'Con_DrawNotify'))

    def test_record_key_taken_in_every_key_destination(self):
        # GAME-RECORDER-HOTKEY-DIALOGUE-61: the recorder's key while armed or running is the recorder's in a window too
        # (it once typed into the dialogue's Find field and the recording carried on); a recording starts only in play.
        # RECORDER-CTRL-R-TOGGLES-SNEAK-77: the key is its own (F7 by default, the setting aw_recorder_key; the mark F3,
        # aw_recorder_mark_key), with no modifier: Ctrl+R toggled sneak, as the Ctrl press reached the game. Which key
        # does what in which state is AW_MacroKeyAction (tests/aga_macro_test.c keys: F7 toggles in every state, Ctrl,
        # Ctrl+R and Alt+R pass, a changed setting moves the key)
        rec = source('aw_recorder.c')
        key = body(rec, 'AW_RecorderKey')
        self.assertIn('{"aw_recorder_key","F7",true}', rec)
        self.assertIn('{"aw_recorder_mark_key","F3",true}', rec)
        init = body(rec, 'AW_RecorderInit')
        self.assertIn('Cvar_RegisterVariable(&record_key_setting);', init)
        self.assertIn('Cvar_RegisterVariable(&mark_key_setting);', init)
        # both keys from their settings by one rule (F10 the console's, one key never both: tests/aga_macro_test.c;
        # the warnings and the keys armed and disarmed: tests/aga_recorder_test.c)
        self.assertIn('AW_MacroKeysPick(Key_StringToKeynum(record_key_setting.string),'
                      'Key_StringToKeynum(mark_key_setting.string),', re.sub(r'\s+', '', body(rec, 'keys_now')))
        self.assertNotIn('setting_key', rec)
        decided = key.find('act=AW_MacroKeyAction(key,down,record_key(),mark_key(),state,&keys_taken);')
        self.assertGreater(decided, 0)
        # no modifier is read or taken, and no letter is the recorder's
        for gone in ('K_CTRL', 'K_ALT', 'real_ctrl', 'real_alt', "'r'", "'R'", "'b'", "'B'", 'taken_r', 'taken_b'):
            self.assertNotIn(gone, key, gone)
        self.assertNotIn('real_ctrl', rec)
        # the toggle, read before any key destination: started only in play, stopped from anywhere
        toggle = key[key.index('if(act==AW_MACRO_KEY_TOGGLE){'):]
        toggle = toggle[:toggle.index('return 1;')]
        self.assertLess(decided, key.find('key_dest'))
        self.assertRegex(toggle, r'if\s*\(\s*key_dest\s*==\s*key_game\s*\)\s*record_start\s*\(\s*\)')
        self.assertIn('const char *key_name=record_key_name();', toggle)
        self.assertIn('record_stop(key_name)', toggle)
        self.assertIn('run_stop(key_name)', toggle)
        self.assertIn('play_end()', toggle)
        self.assertIn('if(act==AW_MACRO_KEY_MARK){mark();return 1;}', key)
        self.assertLess(key.find('if(!armed && mode==IDLE){keys_taken=0;return 0;}'), decided)   # never while not armed
        # its texts name the key from the setting, never Ctrl+R or Ctrl+B
        for word in ('Ctrl+R', 'Ctrl+B', 'Alt+R', 'Alt+B'):
            self.assertNotIn(word, re.sub(r'/\*.*?\*/', '', rec, flags=re.S), word)
        self.assertIn('" - %s: record macro %s"', body(rec, 'AW_RecorderDraw'))
        # its line is drawn over the windows, so the state and the saved file show with the dialogue open
        update = body(source('screen.c'), 'SCR_UpdateScreen')
        self.assertLess(update.find('M_Draw ()'), update.find('AW_RecorderDraw()'))

    def test_ctrl_reaches_the_game_as_sneak(self):
        # RECORDER-CTRL-R-TOGGLES-SNEAK-77: Ctrl is bound to sneak (its toggle on by default) and the recorder never
        # takes it, armed or recording: Key_Event hands it on to the binding
        keys = source('keys.c')
        self.assertRegex(keys, r'Key_SetBinding\s*\(\s*K_CTRL\s*,\s*"\+aw_sneak"\s*\)')
        event = body(keys, 'Key_Event')
        self.assertRegex(event, r'if\s*\(\s*AW_RecorderKey\s*\(\s*key\s*,\s*down\s*\)\s*\)\s*return\s*;')
        self.assertIn('{"aw_sneak_toggle","1",true}', source('aw_move.c'))

    def test_long_recording_goes_on_in_parts(self):
        # RECORDER-150-COMMAND-PARTS-77: a full part (150 commands, 40 minutes, its script near 64 KiB, its recording's
        # text near the library's 1 MB) no longer stops the recording: it is saved at the next frame in play and the
        # recording goes on in the next part from a save of the game as it is (the rules: tests/aga_macro_test.c parts;
        # the chained replay: tests/aga_exec_test.c routes/long)
        rec = source('aw_recorder.c')
        frame = body(rec, 'AW_RecorderFrame')
        self.assertNotIn('its 150 console commands or its memory are used up', rec)
        self.assertIn('AW_MacroPartFull(macro.commands,macro.cost,game_time,(unsignedlong)HEAD_BYTES+'
                      'AW_MACRO_PLACE_BYTES+save_bytes+used+(unsignedlong)check_count*check_size)',
                      re.sub(r'\s+', '', frame))
        # the recording's text bound is the library's (a part's .awr is a source text file of the macro library)
        rules = source('aw_macro_rules.h')
        self.assertIn('#define AW_MACRO_AWR_TEXT_MAX 1048576UL', rules)
        self.assertEqual(int(re.search(r'^RECORDING_MAX = (\d+)', (ROOT / 'tools/macro_library.py').read_text(
            encoding='utf-8'), re.M).group(1)), 1048576)
        self.assertIn('if(ready()){next_part(why);return;}', frame)
        nxt = body(rec, 'next_part')
        order(nxt, 'AW_MacroPartName(macro.base,part+1,next,sizeof(next))', 'AW_SaveEncodeNow(', 'record_end(why,next)',
              'IN_AWClearButtons();Key_ClearStates();', 'record_begin(s,n,profile,sequence)', 'macro.rolling=1;')
        # each command's script bytes counted, one that would pass the script file's limit not kept
        keep = body(rec, 'keep_step')
        self.assertIn('cost=AW_MacroStepCost(one,(int)strlen(macro.name));', keep)
        self.assertIn('if(macro.cost+cost>AW_MACRO_TEXT_MAX-AW_MACRO_SCRIPT_FIXED)', keep)
        self.assertNotIn('macro.commands>=AW_MACRO_STEPS_MAX', keep)
        # while the next part's save loads: no key and no remote command file reaches the game (they wait)
        self.assertIn('if(mode==REC_START && macro.rolling)return 1;', body(rec, 'AW_RecorderKey'))
        self.assertIn('return mode==REC_START && macro.rolling;', body(rec, 'AW_RecorderWaits'))
        run = body(source('aw_remote.c'), 'run_commands')
        order(run, 'if(AW_RecorderWaits())return;', 'fopen(path,"rb")', 'AW_RecorderLine')
        # a stop before the next part began makes the part before it the last
        self.assertIn('unchain(prev);', body(rec, 'record_end'))
        # the replay: the part's last step names the next, the running script goes on with it
        self.assertIn('if(!Q_strcasecmp(a,"next") && Cmd_Argc()==4){run_next(Cmd_Argv(2),Cmd_Argv(3));return;}',
                      body(rec, 'command'))
        self.assertIn('AW_ScriptGoOn(script_file)', body(rec, 'run_next'))
        script = source('aw_script.c')
        # every checked part ran and the run names its next file: the run goes on with that file, which is checked
        # whole before its first part is made (the script editor's preflight, DBGSCRIPT-EDITOR-IN-GAME-77)
        self.assertIn('if(script.part==script.parts && script.next[0] && !go_on())return 0;', body(script, 'part_submit'))
        self.assertIn('steps=check_file(script.path,why,sizeof(why),1);', body(script, 'go_on'))
        self.assertIn('dbg recorder next %s %s\\n', source('aw_macro_rules.c'))

    def test_every_random_stream_follows_the_recording(self):
        # GAME-RECORDER-FIGHT-SEED-61: a fight recorded replayed 1 of 8 checkpoints (its seed came from the replaying
        # game's own count of fights); every stream the game logic draws from is set from the recording's seed
        rec = source('aw_recorder.c')
        streams = body(rec, 'seed_streams')
        for call in ('AW_CombatRecorderSeed(', 'AW_MwvmSeed(', 'aw_levelled_seed='):
            self.assertIn(call, streams)
        frame = body(rec, 'AW_RecorderFrame')
        order(frame, 'seed_streams()', 'mode==RECORDING', 'frame_seed(frames)', 'read_frame()', 'frame_seed(frames)', 'frames++')
        self.assertNotRegex(frame, r'\bsrand\s*\(\s*seed\s*\)')
        self.assertRegex(body(rec, 'frame_seed'), r'srand\s*\(')
        self.assertIn('AW_CombatRecorderSeed(0)', body(rec, 'release'))
        combat = source('aw_combat.c')
        begin = body(combat, 'begin_encounter')
        self.assertLess(begin.find('recorder_seed'), begin.find('encounters+1'))
        self.assertIn('AW_CombatSeed(&rng', body(combat, 'AW_CombatRecorderSeed'))
        self.assertRegex(body(source('aw_mwvm.c'), 'AW_MwvmSeed'), r'vm\.rng\s*=')

    def test_catalogue_route_and_makefile(self):
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertRegex(catalogue, r'(?m)^PLAYTESTING\|recorder\|aw_recorder\|')
        self.assertIn('aw_recorder.c', (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'))
        self.assertIn('Cmd_AddCommand("aw_recorder"', source('aw_recorder.c'))

    def test_macro_hooks(self):
        # a console command typed while a macro records is kept as a step, before it runs (both console modes)
        keys = source('keys.c')
        self.assertEqual(len(re.findall(r'AW_RecorderTyped\s*\(', keys)), 2)
        for typed in re.finditer(r'AW_RecorderTyped\s*\(', keys):
            self.assertLess(typed.start(), keys.find('Cbuf_AddText', typed.end()))
        # the recorder holds the world while a macro records with the console open and between a run's stretches,
        # through the one rule that decides whether a window holds the world
        ui = source('aw_ui.c')
        self.assertIn('AW_RecorderHolds()', body(ui, 'window_open'))
        self.assertRegex(body(ui, 'AW_ModalWorldFrozen'), r'return\s*\(\s*AW_RecorderHolds\s*\(\s*\)\s*\|\|')
        rec = source('aw_recorder.c')
        self.assertRegex(body(rec, 'AW_RecorderHolds'), r'mode\s*==\s*RUN_HOLD')
        # New Game and dbg restartgame put its settings back (the game-state reset, docs/GAME_STATE_RESET.md)
        self.assertIn('AW_ResetRegister("the macro recorder\'s settings",macro_reset,macro_digest)',
                      body(rec, 'AW_RecorderInit'))
        # one executor: a macro is run by dbg script, a repeat's pass too; its steps never start a second one
        self.assertIn('AW_ScriptCommand(line)', body(rec, 'run_frame'))
        rules = source('aw_macro_rules.c')
        self.assertIn('"a script inside the macro\'s own script (one runs at a time)"', body(rules, 'refusal'))
        self.assertIn('"a batch inside the macro\'s own script (one runs at a time)"', body(rules, 'refusal'))
        # the step names and the help say the macro words
        self.assertIn('repeat [TYPE/]NAME [N | until CONDITION] [here] [max N]', rec)
        self.assertIn('aw_macro_rules.c', (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'))

    def test_the_animation_follows_the_recorded_frames(self):
        # GAME-RECORDER-WORLD-CLOCK-73: the world's clock (the actors' animation picks and forced groups) is the
        # recorder's while it records or plays (its own behaviour: tests/aga_menu_pause_test.c recorder_clock)
        ui = source('aw_ui.c')
        self.assertIn('if(AW_RecorderClock(&t)){', body(ui, 'AW_WorldClock'))
        rec = source('aw_recorder.c')
        self.assertRegex(body(rec, 'AW_RecorderClock'), r'mode!=RECORDING && mode!=PLAYING && mode!=RUN_HOLD && '
                                                         r'mode!=RUN_PLAY')
        # the clock goes on by the frames kept (recording) and played (playback, a macro's stretches)
        self.assertIn('else world_time+=cur.dt/FRAME_UNIT;', body(rec, 'AW_RecorderFrame'))
        self.assertIn('world_time+=world_last;world_last=host_frametime;', body(rec, 'AW_RecorderFrame'))
        self.assertIn('world_time+=world_last;world_last=host_frametime;', body(rec, 'run_frame'))
        self.assertIn('world_time+=world_last;world_last=0;', body(rec, 'run_frame'))   # a hold
        # frame 0 of a recording, a playback and a run from its save: the picks afresh, after the seed
        self.assertIn('AW_AnimPickServerReset();', body(rec, 'start_world_clock'))
        for name in ('AW_RecorderFrame', 'run_frame'):
            frame = body(rec, name)
            self.assertLess(frame.index('seed_streams();'), frame.index('start_world_clock();'))
        # the place's land is read beside the map tables; the recorder takes no copy of them (aw_maps.h's tables)
        self.assertNotIn('#include "aw_maps.h"', rec)
        self.assertIn('int AW_SaveMapGame(const char *map)\n{', source('aw_save_codec.c'))


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class MacroRulesNative(unittest.TestCase):
    def test_macro_rules_and_the_library_sample(self):
        native.NativeSourceTests().compile_run('aga_macro_test.c', [SRC / 'aw_macro_rules.c'], cflags=UBSAN,
                                               arguments=(str(SAMPLE) + '.awdbg', str(SAMPLE) + '.awr'))


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class RecorderPartsNative(unittest.TestCase):
    def test_parts_room_late_and_never_in_play_and_the_keys(self):
        # RECORDER-150-COMMAND-PARTS-77, RECORDER-CTRL-R-TOGGLES-SNEAK-77: the real recorder and remote transport on
        # host frames (tests/aga_recorder_test.c): a save that leaves a part no room begins none, a late next part
        # keeps the command file that waited, one never in play is given up, and F10, F9 and one key for both
        native.NativeSourceTests().compile_run('aga_recorder_test.c',
                                               [SRC / 'aw_recorder.c', SRC / 'aw_macro_rules.c',
                                                SRC / 'aw_segment_rules.c', SRC / 'aw_remote.c'], cflags=UBSAN)


def write_sample():
    """The library's sample written again by the fixture (after a change of the macro or recording format)."""
    SAMPLE.parent.mkdir(parents=True, exist_ok=True)
    native.NativeSourceTests().compile_run('aga_macro_test.c', [SRC / 'aw_macro_rules.c'], cflags=UBSAN,
                                           arguments=('write', str(SAMPLE) + '.awdbg', str(SAMPLE) + '.awr'))
    print('wrote', SAMPLE.relative_to(ROOT).as_posix() + '.awdbg', 'and .awr')


if __name__ == '__main__':
    if sys.argv[1:] == ['--write-sample']:
        write_sample()
    else:
        unittest.main()
