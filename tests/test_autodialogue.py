# SPDX-License-Identifier: GPL-3.0-only
"""dbg autodialogue (DBG-AUTODIALOGUE-73; docs/FS-UAE-DEVELOPMENT.md "Talking by script"): a conversation played by
script through the dialogue window's own pointer and left button, as a player clicks: the target read by its id from
the window's part of the screen report, the pointer moved by the mouse's own entry point, the lit check a frame later
with the layout's generation, press, release, and what the window asked checked against the target and its INFO
entry; the first failure is one of TARGET NOT FOUND, HOVER FAILED, WRONG SELECTION and WRONG OUTCOME. Since v0.0.75 a
step persuades too (persuade:ACTION [until N] [max N], MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the Persuasion page's rows
clicked the same way, the window's own persuasion deciding each try.

Its rules (aw_autodial_rules.c) run natively with the screen report's rules over a stand-in window
(tests/aga_autodial_test.c); the wiring (the executor's frame hook, the window's record of what it asked, the inputs,
the New Game reset), the catalogue and the docs are read from the sources."""
import json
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


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, name):
    m = re.search(r'\n(?:static\s+)?[\w\s\*]*?\b%s\s*\([^)]*\)\s*\{' % re.escape(name), text)
    assert m, name
    start = i = m.end()
    depth = 1
    while depth and i < len(text):
        depth += {'{': 1, '}': -1}.get(text[i], 0)
        i += 1
    return text[start:i]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Rules(unittest.TestCase):
    def test_words_steps_failures_explore_branch_talk_and_lines(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_autodial_test.c', [SRC / 'aw_autodial_rules.c', SRC / 'aw_screen_rules.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_steps_typed_and_scripted_reach_the_command_whole(self):
        # AUTODIAL-STEP-COLON-SPLIT-BY-CONSOLE-74, AUTODIALOGUE-STEP-EQUALS-REFUSED-74: a guided step as the help and the
        # docs write it (topic:NAME, link:NAME, choice:N, goodbye, =INFO) through the real command buffer, tokenizer, dbg
        # router with the shipped catalogue, and the real command (tests/aga_autodial_console_test.c); up to
        # v0.0.74-dev3 Quake's parser split topic:NAME at its colon and the command refused ':'. Every macro's and
        # session's own dbg autodialogue line is one more case, run as a script's step.
        import test_aga_native_source as native
        lines = macro_lines()
        self.assertIn('dbg autodialogue guided topic:report_to_caius_cosades', lines)
        native.NativeSourceTests().compile_run(
            'aga_autodial_console_test.c', [SRC / name for name in (
                'cmd.c', 'common.c', 'aw_console.c', 'aw_console_glyphs.c', 'aw_helpwin.c', 'aw_listbox_rules.c',
                'aw_autodial.c', 'aw_autodial_rules.c', 'aw_screen_rules.c')],
            arguments=[str(ROOT / 'config'), *lines], cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])


def macro_lines():
    """The macros' and sessions' dbg autodialogue lines that start a run (guided, explore, branch), as written."""
    lines = []
    macros = ROOT / 'tests/macros'
    for path in sorted([*macros.rglob('*.awdbg'), *macros.rglob('*.session')]):
        for line in path.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if re.match(r'dbg autodialogue\b.*\b(guided|explore|branch)\b', line):
                lines.append(line)
    return lines


class Wiring(unittest.TestCase):
    def test_off_costs_one_pointer_test_beside_the_fight_hook(self):
        exec_c = uncommented(code('aw_exec.c'))
        frame = function(exec_c, 'AW_ExecFrame')
        # the hook runs before the frame's commands, a batch running or not, after the fight controller's
        hook = 'if(aw_autodial_frame)aw_autodial_frame();'
        self.assertLess(frame.index('if(aw_fight_frame)aw_fight_frame();'), frame.index(hook))
        self.assertLess(frame.index(hook), frame.index('if(!active)return;'))
        self.assertIn('\nvoid (*aw_autodial_frame)(void);', exec_c)
        engine = ''.join(uncommented(f.read_text(encoding='latin-1')) for f in sorted(SRC.glob('*.c')))
        self.assertEqual(len(re.findall(r'^void \(\*aw_autodial_frame\)\(void\);', engine, flags=re.M)), 1)
        glue = uncommented(code('aw_autodial.c'))
        # set only while a run goes on: by the command, taken away at the run's end and by New Game
        self.assertEqual(glue.count('aw_autodial_frame=frame;'), 1)
        self.assertIn('aw_autodial_frame=frame;', function(glue, 'command'))
        self.assertIn('aw_autodial_frame=NULL;', function(glue, 'finish'))
        self.assertIn('aw_autodial_frame=NULL;', function(glue, 'autodial_reset'))
        self.assertIn('AW_ResetRegister("the dialogue autoclicker (dbg autodialogue)",autodial_reset,autodial_digest);',
                      glue)
        # the host frame and the world's headers are not touched
        for keyed in ('host.c', 'quakedef.h'):
            for name in ('aw_autodial', 'AW_Autodial', 'AW_Ad'):
                self.assertNotIn(name, code(keyed), keyed)
        debug = code('aw_debug.c')
        self.assertLess(debug.index('AW_FightInit();'), debug.index('AW_AutodialInit();'))

    def test_inputs_are_the_mouse_s_own_and_nothing_is_set_directly(self):
        glue = uncommented(code('aw_autodial.c'))
        frame = function(glue, 'frame')
        # through dbg menudelay's queue (DBG-MENUSPEED-75), which gives them by the mouse's own entry points: at once
        # while the delay is off, as before
        self.assertIn('AW_ScriptMove(act.dx,act.dy,0);', frame)
        self.assertIn('AW_ScriptButton(K_MOUSE1,1,0);', frame)
        self.assertIn('AW_ScriptButton(K_MOUSE1,0,0);', function(glue, 'release'))
        self.assertLess(frame.index('if(AW_ScriptBusy())return;'), frame.index('AW_AdFrame('))
        self.assertIn('s.now=run_clock();', frame)
        give = function(uncommented(code('aw_menudelay.c')), 'give')
        self.assertIn('IN_AWMouseEvent(a->dx,a->dy);', give)
        self.assertIn('Key_Event(a->key,a->down?true:false);', give)
        self.assertIn('release();', function(glue, 'finish'))
        self.assertIn('release();', function(glue, 'autodial_reset'))
        self.assertIn('Cbuf_AddText("aw_goto_use ");', frame)   # the talk: dbg interact's own command
        # the targets from the window's own report (the rectangles its clicks test), its layout mark and its asks
        self.assertIn('AW_DialScreen(&k);', frame)
        self.assertIn('s.mark=AW_DialScreenMark();', frame)
        self.assertIn('AW_DialAsked(&s.asked_choice,&s.asked_entry,s.asked_topic,sizeof(s.asked_topic))', frame)
        # the step's line before the input, so the window's own lines of the click follow it
        self.assertLess(frame.index('say(out);'), frame.index('switch(act.kind)'))
        # nothing picks a topic, a Choice, a journal entry or a script itself
        for banned in ('ask_topic', 'pick_choice', 'ask_link', 'AW_DialWindowTalk', 'AW_DialWindowRunResult',
                       'Journal', 'aw_story', 'AW_Mwscript'):
            self.assertNotIn(banned, glue)
        # no star field width in a format (the Amiga C library prints it literally)
        for name in ('aw_autodial.c', 'aw_autodial_rules.c'):
            self.assertNotRegex(code(name), r'%[-+ #0]*\*', name)

    def test_the_window_records_what_it_asked(self):
        dial = uncommented(code('aw_dialwin.c'))
        self.assertIn('asked(topic,0,a);', function(dial, 'answer_of'))
        self.assertIn('asked(topic,k+1,answer);', function(dial, 'pick_choice'))
        self.assertIn('return asked_count;', function(dial, 'AW_DialAsked'))
        # NPC-AITRAVEL-NEVER-ENDS-BLOCKS-QUEST-74: the greeting picked is a developer line too (its INFO entry and its text's start)
        self.assertIn('Con_DPrintf("Dial greeting: topic %d, answer %d, INFO entry %ld: %s\\n"', function(dial, 'greet'))
        self.assertIn('#include "aw_autodial.h"', code('aw_dialwin.c'))

    def test_the_window_records_the_services_chosen(self):
        # DBG-TRAVEL-SERVICE-75: every row above the topics (kind "service" in the report) records its choice, after the
        # speaker's Service Refusal is asked and with its label read before the refusal's answer redraws the list
        dial = uncommented(code('aw_dialwin.c'))
        ask = function(dial, 'ask')
        self.assertIn('if(list[r]==CODE_PERSUASION){served(label(NULL,r),0);mode=1;refresh();return;}', ask)
        self.assertIn('if(list[r]==CODE_COMPANION){served(label(NULL,r),0);share_after=1;return;}', ask)
        travel = ask[ask.index('if(list[r]==CODE_TRAVEL){'):ask.index('if(list[r]==CODE_COMPANION)')]
        self.assertLess(travel.index('label(NULL,r)'), travel.index('no=service_refused();served(name,no);'))
        # since v0.0.75 the fare is kept at the conversation's disposition in the same step (TRAVEL-FARE-NOT-AS-ORIGINAL-75)
        self.assertLess(travel.index('served(name,no);'), travel.index('if(!no){travel_offer_keep();travel_after=1;}'))
        services = ask[ask.index('if(list[r]<=CODE_SERVICE(0) && list[r]>CODE_SERVICE(SERVICES)){'):]
        self.assertLess(services.index('if(service_refused()){served(name,1);return;}'), services.index('served(name,0);'))
        self.assertLess(services.index('served(name,0);'), services.index('training_open();'))
        self.assertIn('refusal_entry=answer<conv.answers?(long)conv.answer[answer].entry:-1L;', function(dial, 'service_refused'))
        self.assertIn('return served_count;', function(dial, 'AW_DialServed'))
        glue = uncommented(code('aw_autodial.c'))
        self.assertIn('s.served=AW_DialServed(s.served_name,sizeof(s.served_name),&s.served_refused,&s.served_entry);',
                      function(glue, 'frame'))

    def test_the_window_records_its_persuasions_and_the_step_only_clicks(self):
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the persuasion step reads what the window's own persuasion did (its action,
        # roll result, the disposition and both sides' gold before and after, whether the speaker attacks); the rules
        # and the glue never persuade, roll, train or set a disposition themselves
        dial = uncommented(code('aw_dialwin.c'))
        persuade = function(dial, 'persuade')
        before = persuade.index('m->kind=kind;m->before=disposition;m->gold_before=AW_MwscriptPlayerGold(0);')
        self.assertLess(before, persuade.index('AW_DialPersuade(&table,kind,&player,&npc,disposition,AW_Roll(100),'))
        self.assertLess(persuade.index('AW_MwscriptPersons(speaker_record,speaker_reference,&player,&npc,&fight,&flee);'),
                        persuade.index('m->their_before=AW_MwscriptSpeakerGold(speaker_record,speaker_reference);'))
        paid = persuade.index('AW_MwscriptGiveSpeakerGold(speaker_record,speaker_reference,bribe_gold[kind])')
        aggro = persuade.index('if(AW_MwscriptSpeakerAggro(speaker,disposition)>0)fight_started=1;')
        after = persuade.index('m->success=r.success;m->after=disposition;m->hostile=fight_started;')
        self.assertLess(paid, after)
        self.assertLess(aggro, after)
        self.assertLess(after, persuade.index('m->their_after=AW_MwscriptSpeakerGold(speaker_record,speaker_reference);'))
        self.assertLess(after, persuade.index('persuaded_count++;'))
        self.assertIn('typedef char persuade_kinds_match[AW_AD_PERSUADE_KINDS==AW_PERSUADE_KINDS?1:-1];', dial)
        told = function(dial, 'AW_DialPersuaded')
        self.assertIn('*disposition_shown=active && speaker && person?disposition:-1;', told)
        self.assertIn('return persuaded_count;', told)
        # the rows' labels are the ones label() draws (the game's words)
        labels, label = function(dial, 'AW_DialPersuasionLabel'), function(dial, 'label')
        for drawn, told_label in (('T(AW_DIAL_TEXT_ADMIRE+CODE_ACTION(0)-list[r],actions[CODE_ACTION(0)-list[r]])',
                                   'T(AW_DIAL_TEXT_ADMIRE+r,actions[r])'),
                                  ('T(AW_DIAL_TEXT_BACK,"Back")', 'T(AW_DIAL_TEXT_BACK,"Back")'),
                                  ('T(AW_DIAL_TEXT_PERSUASION,"Persuasion")', 'T(AW_DIAL_TEXT_PERSUASION,"Persuasion")')):
            self.assertIn(drawn, label)
            self.assertIn(told_label, labels)
        # the speaker's gold read without making an actor record
        mwhost = uncommented(code('aw_mwhost.c'))
        gold = function(mwhost, 'AW_MwscriptSpeakerGold')
        self.assertIn('!(a=AW_ActorGet((uint32_t)reference,row,0))', gold)
        self.assertIn('return AW_ActorGold(a);', gold)
        glue = uncommented(code('aw_autodial.c'))
        frame = function(glue, 'frame')
        self.assertIn('s.persuaded=AW_DialPersuaded(&s.persuasion,&s.disposition,&s.gold);', frame)
        self.assertIn('s.persuade_label[i]=AW_DialPersuasionLabel(i);', frame)
        for name in ('aw_autodial.c', 'aw_autodial_rules.c'):
            text = uncommented(code(name))
            for banned in (r'AW_DialPersuade\s*\(', r'\bAW_Roll\b', r'\bAW_Levelup', r'SetSpeakerDisposition',
                           r'(?<![\w>.])persuade\s*\(', r'\bdisposition\s*=[^=]'):
                self.assertNotRegex(text, banned, name)


class Catalogue(unittest.TestCase):
    def test_built_shipped_and_written_down(self):
        makefile = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        srcs = re.search(r'^SRCS = \\\n(.*?)\n\n', makefile, re.S | re.M).group(1).split()
        self.assertEqual(srcs.index('aw_autodial_rules.c') + 1, srcs.index('aw_autodial.c'))
        shipped = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for name in ('engine/aga/src/aw_autodial.c', 'engine/aga/src/aw_autodial.h', 'engine/aga/src/aw_autodial_rules.c',
                     'tests/aga_autodial_test.c', 'tests/aga_autodial_console_test.c', 'tests/test_autodialogue.py'):
            self.assertIn(name, shipped)
        rows = [r for r in (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').split('\n')
                if r.startswith('PLAYTESTING|autodialogue|')]
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0].startswith('PLAYTESTING|autodialogue|aw_autodialogue|'))
        self.assertLessEqual(len(rows[0].encode('utf-8')), 382)
        for word in ('guided', 'explore', 'branch', 'service:NAME', 'TARGET NOT FOUND', 'HOVER FAILED', 'WRONG SELECTION',
                     'WRONG OUTCOME'):
            self.assertIn(word, rows[0])
        engine = ''.join(uncommented(f.read_text(encoding='latin-1')) for f in sorted(SRC.glob('*.c')))
        self.assertEqual(engine.count('Cmd_AddCommand("aw_autodialogue"'), 1)
        self.assertIn('Cmd_AddCommand("aw_autodialogue",', code('aw_autodial.c'))
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg autodialogue` |', page)
        dev = (ROOT / 'docs/FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### Talking by script', dev)
        self.assertIn('- [Talking by script](#talking-by-script)', dev)
        for text in ('dbg autodialogue id fargoth walk', 'waitfor line "Autodialogue: done" timeout 120',
                     '`TARGET NOT FOUND`', '`HOVER FAILED`', '`WRONG SELECTION`', '`WRONG OUTCOME`',
                     'Autodialogue: done: OK (1 step, Fargoth)', '(`bar:list` in the report)',
                     'not in the whole topic list (scrolled down to its end and up to its start, 18 clicks on bar:list)',
                     '`service:NAME` (a row above the topics', 'refused by the speaker\'s Service Refusal'):
            self.assertIn(text, dev)
        # the lines the page shows are the lines the rules write (the native test asserts the same ones)
        fixture = (ROOT / 'tests/aga_autodial_test.c').read_text(encoding='utf-8')
        # AUTODIAL-TOPIC-BELOW-LIST-NOT-FOUND-74: a topic row below the rows drawn, reached by the list's bar
        for line in ('Autodialogue step 1/1 topic:ring: \\"ring\\" at 202 101 104 8, generation 1: pointer 160 100 to 254 105',
                     'Autodialogue step 1/1 topic:ring: lit under the pointer at 254 105, generation 1: press',
                     'Autodialogue step 1/1 topic:orders: drawn after 5 clicks on bar:list',
                     'Autodialogue step 1/1 topic:orders: \\"orders\\" at 202 77 96 8, generation 6: pointer 304 83 to 250 81'):
            self.assertIn(line, fixture)
            self.assertIn(line.replace('\\"', '"'), dev)
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the persuasion step in the help row, the page, the cost page and the gym's
        # macro, and the try lines the page shows are the ones the rules write
        self.assertIn('persuade:ACTION [until N] [max N]', rows[0])
        self.assertIn('### Persuading by script', dev)
        self.assertIn('- [Persuading by script](#persuading-by-script)', dev)
        self.assertIn('dbg autodialogue guided persuade:ACTION [until N] [max N]', dev)
        self.assertIn('dbg autodialogue guided persuade:admire until 70 max 25', dev)
        for line in ('Autodialogue step 1/1 persuade:admire: try 1/12: Admire: failure, disposition 40 to 39',
                     'Autodialogue step 1/1 persuade:admire: try 2/12: Admire: success, disposition 39 to 44',
                     'Autodialogue step 1/1 persuade:admire: try 8/12: Admire: success, disposition 69 to 74',
                     'Autodialogue step 1/1 persuade:admire: stopped after 8 tries: the goal reached (until 70), '
                     'disposition 40 to 74'):
            self.assertIn(line, fixture)
            self.assertIn(line, dev)
        self.assertIn('| Persuading by script ([Persuading by script](../FS-UAE-DEVELOPMENT.md#persuading-by-script)) | '
                      '`dbg autodialogue guided persuade:ACTION` |',
                      (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8'))
        macro = (ROOT / 'tests/macros/gym/persuade_each_action.awdbg').read_text(encoding='utf-8')
        self.assertIn('tests/macros/gym/persuade_each_action.awdbg', shipped)
        for action in ('admire', 'intimidate', 'taunt', 'bribe10', 'bribe100', 'bribe1000'):
            self.assertIn('\ndbg autodialogue guided persuade:%s\n' % action, macro)
        self.assertIn('`dbg autodialogue`', (ROOT / 'docs/DEBUG_SCREEN_REPORT.md').read_text(encoding='utf-8'))
        self.assertIn('| `dbg autodialogue` |', (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8'))
        self.assertIn('the dialogue autoclicker (dbg', (ROOT / 'docs/GAME_STATE_RESET.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
