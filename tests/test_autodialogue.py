# SPDX-License-Identifier: GPL-3.0-only
"""dbg autodialogue (DBG-AUTODIALOGUE-73; docs/FS-UAE-DEVELOPMENT.md "Talking by script"): a conversation played by
script through the dialogue window's own pointer and left button, as a player clicks: the target read by its id from
the window's part of the screen report, the pointer moved by the mouse's own entry point, the lit check a frame later
with the layout's generation, press, release, and what the window asked checked against the target and its INFO
entry; the first failure is one of TARGET NOT FOUND, HOVER FAILED, WRONG SELECTION and WRONG OUTCOME. Since v0.0.75 a
step persuades too (persuade:ACTION [until N] [max N], MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): the Persuasion page's rows
clicked the same way, the window's own persuasion deciding each try. Since v0.0.76 a step picks a row of the Training,
Spells or Repair page by its name (row:NAME, AUTODIAL-NO-SERVICE-ROW-STEP-76), pressed only when the window's own hover
names it, the window's own training, spell sale or repair deciding it, and a training passing only with the skill one
up and the original's two hours passed.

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
        # session's own dbg autodialogue line is one more case, run as a script's step. The same way in for every row of
        # the catalogue whose words begin with another row's (combat ways on and off, beside combat): its word is kept.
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

    def test_the_window_records_the_rows_picked_and_the_step_only_clicks(self):
        # AUTODIAL-NO-SERVICE-ROW-STEP-76: the row step reads what the window's own training, spell sale or repair did
        # (the row's label and price, done or why not, the gold, a trained skill and the hours before and after), the page
        # shown and the row the window's own hover names, the same answer as the "Dial hover: list row" line
        dial = uncommented(code('aw_dialwin.c'))
        train = function(dial, 'train')
        begin = train.index('aw_ad_pick_t *p=pick_begin(AW_AD_PAGE_TRAINING,train_label[k],train_price[k]);')
        self.assertLess(begin, train.index('if(AW_MwscriptPlayerGold(0)<train_price[k]){pick_end(p,0,"not enough gold");return;}'))
        self.assertLess(train.index('AW_RestPass(2,0);'),
                        train.index('p->skill_after=AW_MwscriptPlayerSkillBase(which);pick_end(p,1,NULL);'))
        self.assertLess(train.index('pick_end(p,1,NULL);'), train.index('leave_after=1;'))
        for refusal in ('pick_end(p,0,"the trainer knows it no better than the player");return;',
                        'pick_end(p,0,"the skill is at its governing attribute");return;'):
            self.assertIn(refusal, train)
        spell = function(dial, 'buy_spell')
        self.assertLess(spell.index('aw_ad_pick_t *p=pick_begin(AW_AD_PAGE_SPELLS,sale_label[k],sale_price[k]);'),
                        spell.index('if(AW_MwscriptPlayerGold(0)<sale_price[k])'))
        self.assertLess(spell.index('paid(sale_price[k]);'), spell.index('pick_end(p,1,NULL);'))
        self.assertLess(spell.index('pick_end(p,1,NULL);'), spell.index('spells_open();'))
        mend = function(dial, 'mend')
        self.assertLess(mend.index('pick_begin(AW_AD_PAGE_REPAIR,ware_label?ware_label[k]:"",ware_price[k]);'),
                        mend.index('if(AW_MwscriptPlayerGold(0)<ware_price[k])'))
        self.assertIn('paid(ware_price[k]);AW_TX_SERVICE_END();\n        pick_piece(p,&wares[k],1);pick_end(p,1,NULL);repair_open();',
                      mend)
        self.assertIn('p->gold_before=p->gold_after=AW_MwscriptPlayerGold(0);', function(dial, 'pick_begin'))
        self.assertIn('p->gold_after=AW_MwscriptPlayerGold(0);p->hours_after=AW_LedgerGameHours();', function(dial, 'pick_end'))
        self.assertIn('return picked_count;', function(dial, 'AW_DialPicked'))
        # the hover line and the step read one answer: hover_find's, as draw lights the row
        hover = function(dial, 'AW_DialHoverRow')
        self.assertLess(hover.index('hover_find();'), hover.index('if(hover_kind!=HOVER_LIST)return -1;'))
        report = function(dial, 'hover_report')
        self.assertIn('int lr=AW_DialHoverRow(name,sizeof(name));', report)
        self.assertIn('if(lr>=0)Con_Printf("Dial hover: list row %d %s (%s)\\n",lr,name,', report)
        # the pages by the modes their own openers set
        page = function(dial, 'AW_DialPage')
        for opener, mode, name in (('training_open', 2, 'TRAINING'), ('spells_open', 3, 'SPELLS'), ('repair_open', 6, 'REPAIR')):
            self.assertIn('mode=%d;' % mode, function(dial, opener))
            self.assertIn('case %d:return AW_AD_PAGE_%s;' % (mode, name), page)
        glue = uncommented(code('aw_autodial.c'))
        frame = function(glue, 'frame')
        for line in ('s.page=AW_DialPage();', 's.hover_row=s.open?AW_DialHoverRow(s.hover_label,sizeof(s.hover_label)):-1;',
                     's.picked=AW_DialPicked(&s.pick);'):
            self.assertIn(line, frame)
        # the rules and the glue only click: they never train, buy, mend, pay or pass the hours themselves
        for name in ('aw_autodial.c', 'aw_autodial_rules.c'):
            text = uncommented(code(name))
            for banned in (r'(?<![\w>.])train\s*\(', r'\bbuy_spell\b', r'(?<![\w>.])mend\s*\(', r'AW_MwscriptPlayerGold',
                           r'\bAW_RestPass\b', r'\bAW_LevelupRaise\b'):
                self.assertNotRegex(text, banned, name)

    def test_a_training_is_judged_by_its_skill_and_hours_not_only_printed(self):
        # AUTODIAL-NO-SERVICE-ROW-STEP-76: a training the window records as done passes only with the base skill exactly
        # one up and the original's hours passed (OpenMW 0.53 trainingwindow.cpp 194 skillLevelUp, 222-223 rest(2) and
        # advanceTime(2)); up to v0.0.76-dev4 the step printed both and passed whatever they were. The hours the rules ask
        # for are the hours the window rests (aw_dialwin.c train), so the two cannot drift apart.
        header = code('aw_autodial.h')
        hours = int(re.search(r'#define AW_AD_TRAIN_HOURS (\d+)', header).group(1))
        self.assertEqual(hours, 2)
        self.assertEqual(float(re.search(r'#define AW_AD_HOURS_OFF ([0-9.]+)', header).group(1)), 0.01)
        self.assertIn('AW_RestPass(%d,0);' % hours, function(uncommented(code('aw_dialwin.c')), 'train'))
        released = function(uncommented(code('aw_autodial_rules.c')), 'row_released')
        verdict = released.index('if(!p->back && p->page==AW_AD_PAGE_TRAINING){')
        self.assertLess(released.index('paid!=(long)p->price'), verdict)
        for check in ('if(p->skill_before<0 || p->skill_after!=p->skill_before+1)', 'if(p->hours_before<=0.0f)',
                      'if(hours<AW_AD_TRAIN_HOURS-AW_AD_HOURS_OFF || hours>AW_AD_TRAIN_HOURS+AW_AD_HOURS_OFF)'):
            at = released.index(check)
            self.assertLess(verdict, at)
            self.assertTrue(released[at + len(check):].lstrip().startswith('return end(r,s,AW_AD_WRONG_OUTCOME,'), check)
            # the verdict comes before the step's record and its OK line
            self.assertLess(at, released.index('k=&r->rec[r->at];'))

    def test_a_spell_bought_and_a_piece_mended_are_judged_as_the_original_s(self):
        # AUTODIAL-NO-SERVICE-ROW-STEP-76: the row step's first form judged a spell bought and a piece mended by the
        # player's gold only. The window now records, while a run is on, the speaker's trading gold, the spell or the
        # piece, whether the player knew the spell and the piece's condition, before and after; the rules pass them only
        # as the original leaves them (OpenMW 0.53 spellbuyingwindow.cpp 129, 188, 191-193; merchantrepair.cpp 60-67,
        # 156-157, 165-167). The native test's stand-in page shows each case.
        dial = uncommented(code('aw_dialwin.c'))
        # read only while a run is on: a pick in play reads nothing more than before
        begin = function(dial, 'pick_begin')
        self.assertIn('p->pool_before=p->pool_after=-1;p->known_before=p->known_after=p->slot=-1;', begin)
        self.assertIn('if(aw_autodial_frame)p->pool_before=p->pool_after=AW_MwscriptMerchantGold(speaker_record,speaker_reference);',
                      begin)
        self.assertIn('if(aw_autodial_frame)p->pool_after=AW_MwscriptMerchantGold(speaker_record,speaker_reference);',
                      function(dial, 'pick_end'))
        for helper in ('pick_spell', 'pick_piece'):
            text = function(dial, helper)
            self.assertLess(text.index('if(!aw_autodial_frame)return;'), text.index('AW_Mwscript'), helper)
        # the spell read before the sale and after it; the piece before the mend and after it, before the page is listed
        # again (repair_open rebuilds the rows)
        spell = function(dial, 'buy_spell')
        self.assertLess(spell.index('pick_spell(p,sale_spell[k],0);'), spell.index('AW_MwscriptBuySpell(sale_spell[k])'))
        self.assertLess(spell.index('paid(sale_price[k]);'), spell.index('pick_spell(p,sale_spell[k],1);pick_end(p,1,NULL);'))
        mend = function(dial, 'mend')
        self.assertLess(mend.index('pick_piece(p,&wares[k],0);'), mend.index('AW_MwscriptMendCopy(wares[k].id,wares[k].row,1)'))
        self.assertLess(mend.index('paid(ware_price[k]);'), mend.index('pick_piece(p,&wares[k],1);'))
        self.assertLess(mend.index('pick_piece(p,&wares[k],1);'), mend.index('repair_open();'))
        # the readers are read only (no record made, nothing set)
        host = uncommented(code('aw_mwhost.c'))
        knows = function(host, 'AW_MwscriptPlayerKnowsSpell')
        self.assertIn('return p?AW_ActorHasSpell(p,spell)!=0:-1;', knows)
        cond = function(host, 'AW_MwscriptCopyCondition')
        for line in ('AW_InventoryConditionPoints(AW_InventorySlotCondition(&aw_state,row),it.health)',
                     'AW_InventoryConditionPoints(AW_InventoryCondition(id),it.health)'):
            self.assertIn(line, cond)
        for text in (knows, cond):
            self.assertNotRegex(text, r'Set|Add|Mend|Remove|Changed')
        # the rules: each check a WRONG OUTCOME, all before the step's record and its OK line, after the price check
        released = function(uncommented(code('aw_autodial_rules.c')), 'row_released')
        call = released.index('if(!service_kept(r,s,out,capacity,id,&rc))return rc;')
        self.assertLess(released.index('paid!=(long)p->price'), call)
        self.assertLess(released.index('if(!p->back && p->page==AW_AD_PAGE_TRAINING){'), call)
        self.assertLess(call, released.index('k=&r->rec[r->at];'))
        kept = function(uncommented(code('aw_autodial_rules.c')), 'service_kept')
        for check in ('if(got!=(long)p->price){', 'if(p->known_before){', 'if(!p->known_after){',
                      'if(p->condition_before>=p->condition_max){', 'if(p->condition_after<0){',
                      'if(p->condition_after!=p->condition_max){'):
            at = kept.index(check)
            self.assertTrue(kept[at + len(check):].lstrip().startswith('*rc=end(r,s,AW_AD_WRONG_OUTCOME,'), check)
        # a field not read is not measured, never a pass
        self.assertLess(kept.index('if(!p->thing[0] || p->pool_before<0 || p->pool_after<0 ||'), kept.index('if(got!='))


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
        # AUTODIAL-NO-SERVICE-ROW-STEP-76: the row step in the help row, the page and the cost page, and the lines the
        # page shows are the ones the rules write
        self.assertIn('row:NAME', rows[0])
        self.assertIn('### Training, spells and repairs by script', dev)
        self.assertIn('- [Training, spells and repairs by script](#training-spells-and-repairs-by-script)', dev)
        self.assertIn('`row:NAME` (a row of the Training, Spells or Repair page', dev)
        for line in ('Autodialogue step 1/1 row:axe: \\"Axe - 300gp\\" at 202 53 104 8, generation 1: pointer 160 100 to 254 57',
                     'Autodialogue step 1/1 row:axe: lit under the pointer at 254 57 (Dial hover: list row 0 Axe - 300gp), ',
                     'Autodialogue step 1/1 row:axe: OK: trained \\"Axe - 300gp\\": skill 30 to 31, gold 1000 to 700 (300 paid), ',
                     'Autodialogue step 1/2 row:shield: OK: bought \\"Shield - 30gp\\": the spell shield, the player\'s after it, gold ',
                     'Autodialogue step 2/2 row:back: OK: \\"Back\\": the Spells page left, the conversation still open, ',
                     'Autodialogue step 1/1 row:iron war axe: OK: mended \\"Iron War Axe - 12gp\\": iron war axe (worn in slot 16), ',
                     # a spell bought or a piece mended not as the original's
                     'WRONG OUTCOME: row:shield bought shield: the speaker\'s gold ',
                     'WRONG OUTCOME: row:shield: the spell shield was the player\'s before it: the original\'s page lists none he ',
                     'WRONG OUTCOME: row:shield: the spell shield is not among the player\'s spells after it: the original adds it ',
                     'WRONG OUTCOME: row:iron war axe: the piece iron war axe (worn in slot 16) condition 450 to 899: the original ',
                     'WRONG OUTCOME: row:iron war axe: the piece iron war axe (worn in slot 16) at its maximum before it, condition ',
                     'WRONG OUTCOME: row:iron war axe mended, not measured: the window read no piece or its condition (piece \\"\\", '):
            self.assertIn(line, fixture)
            self.assertIn(line.replace('\\"', '"'), dev)
        for words in ('greyed: \\"Blunt Weapon - 450gp\\" costs more than the player\'s gold',
                      'the window\'s hover: list row 1 ', 'the click picked no row (lit: row:axe - 300gp)',
                      'refused by the Training page: the trainer ',
                      # a training not as the original's: the skill, the hours, the clock not running
                      'WRONG OUTCOME: row:axe trained, the skill 30 to 30: the original ',
                      'WRONG OUTCOME: row:axe trained, 0.00 hours passed: the original ',
                      'WRONG OUTCOME: row:axe trained, its hours not measured: the '):
            self.assertIn(words, fixture)
            self.assertIn(words.replace('\\"', '"'), dev)
        self.assertIn('| Training, spells and repairs by script ([Training, spells and repairs by script](../FS-UAE-DEVELOPMENT.md'
                      '#training-spells-and-repairs-by-script)) | `dbg autodialogue guided row:NAME` |',
                      (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
