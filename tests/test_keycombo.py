# SPDX-License-Identifier: GPL-3.0-only
"""dbg sendkeycombo: keys held together for a set time by a script or over the serial debug link, through the player's
own bindings, and never left down (SERIAL-CONSOLE-PLAIN-TERMINAL-78; docs/EXPERIMENTAL-SERIAL.md "Keys sent to the
game").

tests/aga_keycombo_test.c runs the real command (aw_keycombo.c) over the real key handler (keys.c) and the real movement
buttons (cl_input.c) with a stubbed clock: the order of the keys of each combo, the hold ending on its time, every other
way it ends (exactly the pressed keys up), the player's own keys left alone, every refusal, a bad combo that presses
nothing, a second combo beside the first, and the same commands as the player's own keys give; a mouse button named for
the game (dbg sendmouse, LMB in a combo) that strikes with the debug HUD on and leaves it open; and that what a key gave
the game always ends, once: in a window that takes the key's up, with a full command buffer, for a key the player took
over and bound anew, and beside hundreds of other combos; that nothing else ends with it (the guard another key holds);
and that a Shift, Ctrl or Alt whose up was lost comes up. Each broken copy in BROKEN and BROKEN_KEYS must fail there: a
check that never fails decides nothing. The serial link's side (the link closed, a silent transfer) is
in tests/test_aw_serial_cancel.py. The source checks below hold the wiring: the hooks, the command, its help and pages;
and the blow of the session that plays the keys (tests/sessions/keys_walk_run_sneak.txt) is judged on right and wrong
runs of it (tests/aga_keycombo_session_test.c)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))

UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
# why -> (the text of aw_keycombo.c, the broken text)
BROKEN = {
    'up in the order pressed': ('for(i=count-1;i>=0;i--)if(i<count && held[i].state==HELD && held[i].combo==combo){',
                                'for(i=0;i<count;i++)if(held[i].state==HELD && held[i].combo==combo){'),
    'the time not looked at': ('    let_go(0,"time");\n', ''),
    'a map change missed': ('map_hash()!=map_now || ', ''),
    'a same-map start missed': (' || (sv.active && cls.signon!=SIGNONS)', ''),
    'the death missed': ('    if(p && p->v.health<=0)return "death";\n', ''),
    'the console missed': ('    if(key_dest==key_console)return "console opened";\n', ''),
    'a window missed': ('if(hash(screen)!=screen_now){', 'if(0){'),
    'a load missed': ('if(holding())let_go(1,"load");', ''),
    'New Game missed': ('if(holding())let_go(1,"New Game");', ''),
    'the demo missed': ('    if(cls.demoplayback)return "a demo plays";\n', ''),
    'the recorder missed': ('    if(AW_RecorderActive())return "the recorder records or plays";\n', ''),
    'the cable duel missed': ('    if(AW_PitOwnsInput())return "a cable duel has the keys";', ''),
    'a practice fight refused': ('    if(AW_PitOwnsInput())return "a cable duel has the keys";',
                                 '    {extern int AW_ArenaActive(void);if(AW_ArenaActive())return "a fight";}\n'
                                 '    if(AW_PitOwnsInput())return "a cable duel has the keys";'),
    'the link not heard': ('aw_serial_link_ended=end_link;', 'aw_serial_link_ended=NULL;'),
    'a rebound key kept': ('if(key<0){let_go(1,"a key was bound");return 0;}', 'if(key<0)return 0;'),
    'the player key taken over missed': ('        take(i);name_add(names,sizeof(names),key);\n',
                                         '        name_add(names,sizeof(names),key);\n'),
    'the keyboard Shift let go': ('if(Key_AmigaQualifierHeld(held[i].key))take(i);', 'if(0)take(i);'),
    'a window that takes the up keeps the action': ('        Cbuf_AddText(line);\n', ''),
    'an action ended twice': ('if(sending)return !down?2:i>=0 && held[i].game?4:0;',
                              'if(sending)return down && i>=0 && held[i].game?4:0;'),
    'a taken key forgotten': ('{hud_again(i);if(held[i].action[0])held[i].state=HIS;else drop(i);}', '{drop(i);}'),
    'a taken key left to its new binding': ('if(held[i].state==HIS){key_up(i);if(!count)idle();}\n        return 1;',
                                            'if(held[i].state==HIS){drop(i);if(!count)idle();return 0;}\n        return 1;'),
    'an end that waits forgotten': ('>=cmd_text.maxsize)return 0;', '>=cmd_text.maxsize){drop(i);return 1;}'),
    'an end that waits never tried again': ('    settle();\n    let_go(0,"time");\n', '    let_go(0,"time");\n'),
    'let go said while an end waits': ('else if(!key_up(i))waits=1;', 'else key_up(i);'),
    'a press while the end waits cut off': ('if(!pay(i)){hud_again(i);held[i].state=HIS;}', 'pay(i);'),
    'a number still held given again': ('    for(id=i=0;i<count;)if(held[i].state==HELD && held[i].combo==id){id++;i=0;}else i++;\n',
                                        '    {static unsigned char next;id=next++;}\n'),
    'a binding too long to keep': ('strlen(keybindings[key])>AW_KEYCOMBO_BINDING', 'strlen(keybindings[key])>99'),
    'Shift lost at another key': ('        return 1;\n    }\n    if(held[i].state==OWED', '        return 0;\n    }\n    if(held[i].state==OWED'),
    'a held key pressed again': ('else if(is_down(keys[k]) || Key_AmigaQualifierHeld(keys[k]))', 'else if(0)'),
    'the keys pressed before the combo is read': ('        keys[n++]=(unsigned char)code;\n',
                                                  '        keys[n++]=(unsigned char)code;Key_Event(code,true);\n'),
    'pressed into a full buffer': ('if(cmd_text.maxsize-cmd_text.cursize<COMMAND_ROOM){', 'if(0){'),
    'the hooks left set': ('    if(!count)idle();\n}\n/* aw_exec.c', '}\n/* aw_exec.c'),
    'the hooks set before the presses': ('    if(count){aw_keycombo_frame=frame;', '    if(0){aw_keycombo_frame=frame;'),
    'the HUD pins the game\'s click': ('        if(h.game && h.key==K_MOUSE1)AW_InspectAttackOwn(hud_owner,1);\n', ''),
    'the HUD never gets its click back': ('if(held[i].game && held[i].key==K_MOUSE1)AW_InspectAttackOwn(hud_owner,0);', ''),
    'the player\'s click kept from the HUD': ('static void take(int i){hud_again(i);', 'static void take(int i){'),
    'the HUD closed by the game\'s button': ('held[i].game?4:0;', 'held[i].game?0:0;'),
    'the first press not known as the game\'s': (
        '        aw_keycombo_key=key_seen;   /* the press itself asks it: past the debug HUD or not */\n', ''),
    'MOUSE1 not the player\'s click': (' && (game_buttons>>(key-K_MOUSE1)&1)?', '?'),
    'a button\'s name kept for the next combo': ('    game_buttons=0;\n', ''),
    'any key by dbg sendmouse': (' || (mouse && !button_named(Cmd_Argv(2)))', ''),
    'a move of any length': (' || *v>AW_KEYCOMBO_MOVE)', ')'),
    'a move into a game that loads': (
        '    if(sv.active && cls.signon!=SIGNONS){AW_KeySendRefused("the game is loading");return;}\n'
        '    IN_AWMouseReset();   /* m_filter mixes half of the last move into the next: a script\'s moves turn him alike */\n'
        '    IN_AWMouseEvent(x,y);\n',
        '    IN_AWMouseReset();   /* m_filter mixes half of the last move into the next: a script\'s moves turn him alike */\n'
        '    IN_AWMouseEvent(x,y);\n'),
    'a move into a cable duel': (
        '    if((why=AW_ScriptKeysBlocked())!=NULL){AW_KeySendRefused(why);return;}\n'
        '    if(sv.active && cls.signon!=SIGNONS){AW_KeySendRefused("the game is loading");return;}\n'
        '    IN_AWMouseReset();   /* m_filter mixes half of the last move into the next: a script\'s moves turn him alike */\n'
        '    IN_AWMouseEvent(x,y);\n',
        '    if(sv.active && cls.signon!=SIGNONS){AW_KeySendRefused("the game is loading");return;}\n'
        '    IN_AWMouseReset();   /* m_filter mixes half of the last move into the next: a script\'s moves turn him alike */\n'
        '    IN_AWMouseEvent(x,y);\n'),
    'the last move mixed into the next': ('    IN_AWMouseReset();   /* m_filter', '    /* m_filter'),
    'a script not cancelled': ('    if(AW_ExecStepRunning())AW_ExecCancel(why);\n', ''),
}
# the same for keys.c
BROKEN_KEYS = {
    'what the key is bound to now ended too': ('        if (taken)\n            return;\n', ''),
    'the HUD asked before the game\'s button': ('taken != 4 && ', ''),
    'a lost up believed held': ('return (last_qualifiers&(', 'return (raw_qualifiers&('),
    'a lost focus keeps Shift': ('raw_qualifiers=last_qualifiers=0;', 'raw_qualifiers=0;'),
}


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class HeldKeys(unittest.TestCase):
    def run_fixture(self, unit, keys=SRC / 'keys.c'):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_keycombo_test.c', [unit, keys, SRC / 'cl_input.c'],
                                               defines=['AW_PIT_LINK=1'], cflags=UBSAN)

    def test_the_real_command_over_the_real_key_handler(self):
        self.run_fixture(SRC / 'aw_keycombo.c')

    def test_each_broken_copy_fails(self):
        broken = [(why, 'aw_keycombo.c', *pair) for why, pair in BROKEN.items()]
        broken += [(why, 'keys.c', *pair) for why, pair in BROKEN_KEYS.items()]
        for why, name, old, new in broken:
            with self.subTest(why=why), tempfile.TemporaryDirectory() as tmp:
                whole = code(name)
                self.assertEqual(whole.count(old), 1, why)
                unit = Path(tmp) / name
                unit.write_text(whole.replace(old, new), encoding='utf-8')
                with self.assertRaises(AssertionError) as caught:
                    self.run_fixture(*((unit,) if name == 'aw_keycombo.c' else (SRC / 'aw_keycombo.c', unit)))
                self.assertIn('Assertion', str(caught.exception))   # the fixture's own check failed, not the build


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc') and shutil.which('sh'), 'a host C compiler and a POSIX shell are required')
class TheBlowOfTheSession(unittest.TestCase):
    """Part 5 of tests/sessions/keys_walk_run_sneak.txt, the blow while he walks: its lines through the session tool's own
    script loop (tools/engine_smoke.py), its batch through the game's own step executor. In a real run the click went to
    the Inspect snapshot of the debug HUD after W had come up, and the part's earlier lines passed."""
    LATE = 'w_came_up_before_the_button|waitfor line "sendkeycombo: let go W \\(time\\)"'   # by the frame it came up in
    WRONG = {   # the case (tests/aga_keycombo_session_test.c): what the run's last line names
        'walk-over-before-the-click': 'he_does_not_move_during_the_swing',
        'walk-over-during-the-click': LATE,
        'walk-over-with-the-click': LATE,
        'wall-in-his-way': 'he_does_not_move_during_the_swing',
        'no-speed-printed': 'assert line "Body motion: speed "',
        'standing-blow': 'waitfor line "Swing: thrust;"',
        'no-swing': 'waitfor line "Swing: thrust;"',
        'inspect-takes-the-click': 'waitfor line "Swing: thrust;"',
        'button-stays-down': 'waitfor line "sendkeycombo: let go MOUSE1 \\(time\\)"',
    }
    FRAMES = ('0.02', '0.1', '0.25')   # the frame's length in seconds

    def part(self):
        text = (ROOT / 'tests/sessions/keys_walk_run_sneak.txt').read_text(encoding='utf-8')
        return text[text.index('\n# 5. ') + 1:text.index('\n# 6. ') + 1]

    def run_part(self, tmp, trace):
        """The part's last line of the session tool's log, when the game answers its commands and leaves TRACE."""
        import engine_smoke
        probe = engine_smoke.PROBE
        start = probe.index('if [ -s $R/script.txt ]; then')
        steps = [probe[probe.index('# %s-STEPS-BEGIN' % n):probe.index('# %s-STEPS-END' % n)] for n in ('WALKER', 'BATCH')]
        run = Path(tmp) / 'run'
        for sub in ('awctl', 'logs'):
            (run / sub).mkdir(parents=True, exist_ok=True)
        (run / 'awctl/console.log').write_text('')
        (run / 'awctl/exec-trace.txt').write_text('')
        (run / 'statebatch').write_text('')
        (run / 'script.txt').write_text(self.part(), encoding='utf-8', newline='\n')
        # the game: the last record of the trace, "awx1 blow 0/N STATE", is what its state file says of the batch
        end = [line.split() for line in trace.read_text().splitlines() if line.startswith('awx1 blow 0/')][-1]
        say = 'say(){ echo "$1" >> $R/awctl/console.log; }\n'
        game = ('R=%s\nK=1\nlog(){ echo "log $*"; }\nalive(){ return 0; }\nshot(){ :; }\nplay(){ :; }\nkey(){ :; }\n'
                'finish(){ echo "finish $1"; exit 0; }\nstall(){ echo "stall $1"; exit 0; }\n' % run.as_posix() + say +
                'st(){ case "$1" in batch) cat $R/statebatch;; map) echo maps/seyda-chim.chim;; screen) echo game;; '
                'signon) echo 4;; world_leafs) echo 620;; local) echo "0 44 64";; *) echo 1;; esac; }\n'
                'sleep(){ [ -e $R/awctl/cmd.txt ] || return 0; mv $R/awctl/cmd.txt $R/taken.txt; '
                'cp %s $R/awctl/exec-trace.txt; echo "blow %s 1 1" > $R/statebatch; }\n' % (trace.as_posix(), end[3]) +
                'rc(){ case "$1" in "dbg ready fists") say "dbg ready: fists: OK";; '
                '"dbg ready none") say "dbg ready: none: OK";; '
                '"dbg hud off") say "Inspect HUD off: normal controls (release any held click).";; '
                '"dbg camera swings on") say "Swing lines: on (dbg camera swings on/off, not saved).";; '
                '"dbg combat bestattack off") say "Always use best attack: off (the attack follows your movement)";; '
                '"dbg sendkeycombo S "*) say "sendkeycombo: let go S (time)";; esac; }\n')
        done = subprocess.run(['sh', '-c', game + ''.join(steps) + probe[start:probe.index('\nfi\n', start) + 4]],
                              capture_output=True, text=True, timeout=120, input='')
        return done.stdout.splitlines()[-1], done.stderr, (run / 'taken.txt').read_text()

    def test_only_a_blow_while_he_walks_passes(self):
        import test_aga_native_source as native
        cases = [(case, dt) for case in ['walks-and-strikes', *self.WRONG] for dt in self.FRAMES]
        with tempfile.TemporaryDirectory() as tmp:
            tmp, blank = Path(tmp), Path(tmp) / 'blank'
            blank.write_text('awx1 blow 0/1 completed t=1.000 f=1 took=0.000 | awbatch end blow | - | -\n')
            batch = tmp / 'batch.txt'
            batch.write_text(self.run_part(tmp, blank)[2], encoding='utf-8')   # the batch as the session tool sends it
            native.NativeSourceTests().compile_run(
                'aga_keycombo_session_test.c', [SRC / n for n in ('aw_exec.c', 'aw_exec_rules.c', 'aw_remote.c', 'aw_script.c',
                                                                  'aw_scriptmenu_rules.c', 'aw_menudelay_rules.c')],
                cflags=UBSAN, argument_sets=[[str(batch), str(tmp / ('%s-%s' % c)), *c] for c in cases])
            for case, dt in cases:
                with self.subTest(case=case, frame=dt):
                    last, err, _ = self.run_part(tmp, tmp / ('%s-%s' % (case, dt)))
                    if case == 'walks-and-strikes':
                        self.assertTrue(last.startswith('finish PASS script'), (last, err))
                    else:
                        self.assertTrue(last.startswith('finish FAIL batch blow: step '), (last, err))
                        self.assertRegex(last, self.WRONG[case])

    def test_every_wait_is_in_whole_seconds(self):
        """The session tool counts waits in whole seconds; a fraction stops it."""
        for line in (ROOT / 'tests/sessions/keys_walk_run_sneak.txt').read_text(encoding='utf-8').splitlines():
            if not line.startswith('#'):
                self.assertNotRegex(line, r'^(wait|sleep|saw|waitfor \S+) \d*[.,]|\btimeout \d*[.,]', line)


class Wiring(unittest.TestCase):
    def test_nothing_held_costs_one_pointer_test(self):
        """The three hooks are NULL while nothing is held; each is one test where it is called."""
        self.assertIn('    if(aw_keycombo_frame)aw_keycombo_frame();', code('aw_exec.c'))
        keys = code('keys.c')
        self.assertEqual(keys.count('if (aw_keycombo_key'), 1)
        self.assertEqual(keys.count('aw_keycombo_key ? aw_keycombo_key (key, down) : 0;'), 1)
        event = keys[keys.index('void Key_Event (int key, qboolean down)'):]
        self.assertLess(event.index('aw_keycombo_key (key, down)'), event.index('AW_RecorderKey (key, down)'))
        binding = keys[keys.index('void Key_SetBinding (int keynum'):]
        self.assertLess(binding.index('aw_keycombo_key (-1, 0);'), binding.index('Z_Free (keybindings[keynum]);'))
        unit = code('aw_keycombo.c')
        self.assertIn('static void idle(void){aw_keycombo_frame=NULL;aw_keycombo_key=NULL;aw_serial_link_ended=NULL;}', unit)

    def test_the_frame_hook_runs_before_the_frames_commands(self):
        host = code('host.c')
        frame = host[host.index('void _Host_Frame (float time)'):]
        self.assertLess(frame.index('AW_ExecFrame ();'), frame.index('Cbuf_Execute ()'))
        self.assertLess(frame.index('Cbuf_Execute ()'), frame.index('CL_SendCmd ()'))

    def test_wherever_the_game_forgets_its_keys_it_clears_their_buttons_too(self):
        """A hold ends when the game let every key go (Key_ClearStates): no button may outlive that."""
        for path in sorted(SRC.glob('*.c')):
            for n, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                if 'Key_ClearStates();' in line:
                    self.assertRegex(line, r'IN_AWClearButtons\(\);\s*Key_ClearStates\(\);', '%s:%d' % (path.name, n))

    def test_the_fixtures_guard_and_view_button_are_the_games(self):
        fixture = (ROOT / 'tests/aga_keycombo_test.c').read_text(encoding='utf-8')
        for unit, line in (('aw_combat.c', 'static void alt_up(void) {guard_key=0;}\n'),
                           ('aw_view.c', 'static void pov_press(void) {if(key_dest==key_game)pov_down=pov_tapped=1;}\n'),
                           ('aw_view.c', 'static void pov_release(void) {pov_down=0;}\n')):
            self.assertIn(line, code(unit))
            self.assertIn(line, fixture)
        self.assertIn('return AW_CombatGuarding()?bits&~1:bits;', code('aw_combat.c'))

    def test_the_command_is_built_registered_and_named(self):
        self.assertIn('if(Cmd_Argc()>1 && !strcmp(Cmd_Argv(1),"sendkeycombo")){AW_KeyComboCommand();return;}',
                      code('aw_winkeys.c'))
        self.assertIn('if(Cmd_Argc()>1 && !strcmp(Cmd_Argv(1),"sendmouse")){AW_KeyComboCommand();return;}',
                      code('aw_winkeys.c'))
        self.assertIn('{void AW_KeyComboInit(void);AW_KeyComboInit();}', code('aw_debug.c'))
        self.assertIn(' aw_keycombo.c ', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        rows = [line.split('|') for line in (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
                if line.startswith('INPUT|sendkeycombo|')]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][2], 'aw_winkeys')
        for word in ('release', '10000', 'adds'):
            self.assertIn(word, rows[0][3])
        mouse = [line.split('|') for line in (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
                 if line.startswith('INPUT|sendmouse|')]
        self.assertEqual([row[2] for row in mouse], ['aw_winkeys'])
        page = (ROOT / 'docs/EXPERIMENTAL-SERIAL.md').read_text(encoding='utf-8')
        self.assertIn('## Keys sent to the game', page)
        for word in ('LMB', 'MMB', 'RMB', 'release', 'HUD', 'move'):
            self.assertIn(word, mouse[0][3])
            self.assertIn(word, page)
        commands = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg sendkeycombo` | - |', commands)
        self.assertIn('| `dbg sendmouse` | - |', commands)

    def test_the_debug_hud_asks_who_owns_the_click(self):
        """The fixture's HUD is the game's: a left click nobody owns is a pin, the right and middle ones close it."""
        inspect = code('aw_inspect.c')
        self.assertIn('if(!enabled || (k!=K_MOUSE3 && k!=K_MOUSE2))return 0;', inspect)
        self.assertIn('void AW_InspectAttackOwn(const char *who,int own)', inspect)
        self.assertIn('if (down && key_dest == key_game && taken != 4 && aw_inspect_key && aw_inspect_key(key)) return;',
                      code('keys.c'))

    def test_the_page_names_every_reason_the_command_gives(self):
        page = (ROOT / 'docs/EXPERIMENTAL-SERIAL.md').read_text(encoding='utf-8')
        unit = code('aw_keycombo.c')
        reasons = set(re.findall(r'let_go\([01],"([^"]+)"\)', unit)) | set(re.findall(r'return "([^"]+)";', unit))
        reasons |= {'serial link closed', 'serial link silent', 'map change', 'the game ended', 'window opened: ',
                    'room in the command buffer again'}
        self.assertGreater(len(reasons), 15)
        for reason in sorted(reasons):
            self.assertIn('`%s' % reason.strip(), page, reason)

    def test_the_pc_side_takes_the_command(self):
        """The PC tool's own check of a line (tools/aw_serial.py) and the console's of a word (aw_console.c) take the
        + between the keys; neither was widened for it."""
        import aw_serial
        for line in ('dbg sendkeycombo SHIFT+W 1500', 'dbg sendkeycombo release', 'dbg sendkeycombo CTRL+MOUSE1',
                     'dbg sendmouse LMB 600', 'dbg sendmouse release', 'dbg sendmouse move -340 25'):
            aw_serial.validate_command(line)   # raises on a refused line
        self.assertIn("token[k]=='-' || token[k]=='+' ||", code('aw_console.c'))


if __name__ == '__main__':
    unittest.main()
