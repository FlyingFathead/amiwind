# SPDX-License-Identifier: GPL-3.0-only
"""dbg events [on [KIND ...] / off / status] (DBG-GAME-EVENT-LINES-73): the game's own changes of its state as console
lines with their record ids, so a test or a quest macro reads what the game did (engine/aga/src/aw_events.h).

Natively (tests/aga_events_test.c, the real aw_state.c and aw_pcstanding.c): the item and standing hooks are NULL by
default, told every real change once with the right id, before and after, and nothing that is no change. Here: each
hook sits at the one place where the game makes its change and nowhere else (no second copy of a rule), the hooks are
bound only while the feed is on and every one is NULL again when it is off, the printing only reads, the command is
registered with its debug help row and the generated page, and the build and release lists carry the new files."""
import os
import re
import shutil
import unittest
from pathlib import Path

import test_aga_native_source as native

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
CHECKED = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']
HOOKS = ('aw_event_journal', 'aw_event_journal_notice', 'aw_event_topic', 'aw_item_count_changed', 'aw_standing_changed',
         'aw_actor_spell_changed', 'aw_actor_died', 'aw_mwvm_global_changed',
         # PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: box, dialogue, attack
         'aw_event_box', 'aw_event_box_pressed', 'aw_event_dialogue', 'aw_event_attack', 'aw_event_placed',
         # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: the player's kill, the death kind
         'aw_event_player_kill')


def code(name):
    return (SRC / name).read_text(encoding='latin-1')


def uncommented(text):
    return re.sub(r'/\*.*?\*/', '', text, flags=re.S)


def function(text, head, end='\n}\n'):
    start = text.index(head)
    return text[start:text.index(end, start) + len(end)]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Native(unittest.TestCase):
    def test_item_and_standing_hooks_tell_each_real_change_once(self):
        native.NativeSourceTests().compile_run(
            'aga_events_test.c', [SRC / n for n in ('aw_state.c', 'aw_pcstanding.c', 'aw_jhist.c', 'aw_ledger.c',
                                                    'aw_questbook.c', 'aw_save_codec.c', 'mathlib.c')],
            cflags=CHECKED)

    def test_box_dialogue_and_attack_lines(self):
        # PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74, on the real aw_events.c: the kinds' words bind only their hooks, each
        # line exact with the player's place, a box's whole text on one line, an attacker's placer (fails on
        # v0.0.74-dev7: no such kind)
        native.NativeSourceTests().compile_run('aga_events_lines_test.c', [SRC / 'aw_events.c'], cflags=CHECKED)


class OnePlaceEach(unittest.TestCase):
    """Each line comes from the place where the game makes the change, once; the caller passes what it changed."""

    def test_journal_lines_beside_the_games_notice_and_set_index(self):
        body = uncommented(function(code('aw_mwhost.c'), 'static void host_journal_set(int topic,int32_t index,int advance){'))
        # the Journal command: the line goes out exactly when the game's own notice does, after it
        notice = body.index('if((r&AW_JH_NOTICE) && aw_journal_updated)aw_journal_updated();')
        self.assertGreater(body.index('if((r&AW_JH_NOTICE) && aw_event_journal)aw_event_journal(name,index,current,0);'),
                           notice)
        # SetJournalIndex: a line only when the kept index really moves
        self.assertIn('if(aw_event_journal && was!=index)aw_event_journal(name,index,was,1);', body)
        # JOURNAL-NO-ROW-NOTICE-76: a Journal to a stage the table has no row for raises the index alone, with no
        # notice; its line is the set index's ("Journal index set"), before the notice's place
        alone = body.index('if((r&AW_JH_RAISE) && !(r&(AW_JH_NOTICE|AW_JH_SILENT))){')
        line = body.index('if(aw_event_journal)aw_event_journal(name,index,current,1);')
        self.assertLess(alone, line)
        self.assertLess(line, notice)
        # JOURNAL-NOTICE-EMPTY-ENTRY-67: an entry with empty text is dated without the notice; its line is the set
        # index's too, after the notice's place (the entry has no page to show)
        silent = body.index('if((r&AW_JH_SILENT) && aw_event_journal)aw_event_journal(name,index,current,1);')
        self.assertGreater(silent, notice)
        self.assertEqual(body.count('aw_event_journal('), 4)
        self.assertEqual(uncommented(code('aw_mwhost.c')).count('aw_event_journal('), 4)

    def test_journal_chain_notice_entry_and_quest_row(self):
        # DBG-AUTODIALOGUE-73: the notice's line goes out where the notice is put on the screen, after it, once
        win = uncommented(code('aw_dialwin.c'))
        body = function(win, 'static void journal_updated(void){')
        self.assertLess(body.index('AW_MsgBoxShow(words,NULL,0);'),
                        body.index('if(aw_event_journal_notice)aw_event_journal_notice(words,AW_UISubtitleIs(words));'))
        self.assertEqual(win.count('aw_event_journal_notice('), 1)
        # the entry and the quest's row after "Journal updated", read by the journal book's own readers; the quest
        # kind's finished or restarted line before the row; SetJournalIndex gives neither (no entry, no notice)
        events = uncommented(code('aw_events.c'))
        on = function(events, 'static void on_journal(const char *quest,int32_t index,int32_t was,int how){')
        self.assertLess(on.index('"Journal updated (id: %s, index %ld)"'), on.index('journal_page(quest,index);'))
        set_index = on.index('if(how){')
        self.assertLess(set_index, on.index('"Journal index set'))
        self.assertLess(on.index('"Journal index set'), on.index('quest_marks(quest,index);\n        return;\n    }'))
        self.assertLess(on.index('return;\n    }'), on.index('journal_page(quest,index);'))
        page = function(events, 'static void journal_page(const char *quest,int32_t index){')
        self.assertIn('r=AW_JournalEntryShown(quest,index,text,ENTRY_TEXT,name,sizeof(name),&finished)', page)
        self.assertLess(page.index('Event: Journal entry (id: %s, index %ld, text: %s)%s'), page.index('quest_marks(quest,index);'))
        self.assertLess(page.index('quest_marks(quest,index);'), page.index('"Quest status (id: %s, name: %s, %s)"'))
        self.assertIn('if(text[i]==\'\\n\' || text[i]==\'\\r\' || text[i]==\'\\t\')text[i]=\' \';', page)   # one line
        self.assertIn('counts[0]++;', page)
        ui = uncommented(code('aw_worldui.c'))
        shown = function(ui, 'int AW_JournalEntryShown(const char *id,int32_t index,char *text,int capacity,char *name,'
                             'int name_capacity,int *finished){')
        self.assertIn('found=entry_text(low,(int)index,raw,(int)sizeof(book->raw));', shown)
        self.assertIn('AW_TextDefinesPlayer(&v);found=AW_TextDefines(text,capacity,raw,&v)<capacity-1?1:2;', shown)
        self.assertIn('free(raw);', shown)
        replay = function(ui, 'static int dated_finished(const char *id){')
        self.assertIn('if(s&AW_QB_FINISHED)finished=1;\n        else if(s&AW_QB_RESTART)finished=0;', replay)

    def test_topics_through_one_function_the_save_import_silent(self):
        host = uncommented(code('aw_mwhost.c'))
        know = function(host, 'static void topic_know(int row){')
        self.assertIn('if(aw_event_topic && !AW_MwscriptTopicKnown(row)){topic_mark(row);aw_event_topic(row);}', know)
        self.assertIn('void AW_MwscriptTopicLearn(int row){if(row>=0 && row<topic_rows && known_topics)topic_know(row);}', host)
        self.assertIn('topic_know(numbers[0].i);topics_added++;', host)       # AddTopic
        self.assertEqual(host.count('aw_event_topic('), 1)
        # the one bit write; the save's import marks its rows with it alone (a load: no line)
        self.assertEqual(len(re.findall(r'known_topics\[[^]]*\]\|=', host)), 1)
        self.assertIn('topic_mark(i);', function(host, 'static void script_import(const aw_ledger_t *l){'))
        self.assertNotIn('topic_know(', function(host, 'static void script_import(const aw_ledger_t *l){'))

    def test_items_at_item_set_for_the_players_state_only(self):
        state = uncommented(code('aw_state.c'))
        body = function(state, 'static int item_set(aw_state_t *s,const char *name,int32_t value)\n{')
        self.assertIn('before=r->value;\n    row_value(t,r,value);\n    if(before!=value && s==&aw_state && '
                      'aw_item_count_changed)aw_item_count_changed(name,before,value);', body)
        self.assertEqual(state.count('aw_item_count_changed('), 1)

    def test_standing_setters_tell_after_the_change(self):
        standing = uncommented(code('aw_pcstanding.c'))
        self.assertIn('if(before!=after && aw_standing_changed)aw_standing_changed(what,faction,before,after);', standing)
        for setter in ('AW_StandingSetCrime', 'AW_StandingModCrime', 'AW_StandingSetReputation', 'AW_StandingJoin',
                       'AW_StandingRaise', 'AW_StandingLower', 'AW_StandingSetExpelled', 'AW_StandingSetFactionReputation'):
            start = standing.index('void %s(' % setter)
            following = re.search(r'\n(?:int|void) ', standing[start + 1:])
            body = standing[start:start + 1 + following.start()] if following else standing[start:]
            self.assertIn('told(', body, setter)
        for quiet in ('void AW_StandingReset(void){', 'int AW_StandingImport('):
            self.assertNotIn('told(', function(standing, quiet), quiet)

    def test_death_and_spells_in_the_actor_records(self):
        actors = uncommented(code('aw_actorstate.c'))
        kill = function(actors, 'void AW_ActorKill(aw_actor_t *a){')
        self.assertLess(kill.index('if(aw_actor_killed)aw_actor_killed(a);'), kill.index('if(aw_actor_died)aw_actor_died(a);'))
        self.assertEqual(actors.count('aw_actor_died('), 1)
        change = function(actors, 'static int spell_change(aw_actor_t *a,int spell,int has){')
        self.assertIn('if(!aw_actor_spell_changed)return spell_set(a,spell,has);', change)
        self.assertIn('if(r && had!=(has!=0))aw_actor_spell_changed(a,spell,has!=0);', change)
        self.assertEqual(actors.count('aw_actor_spell_changed('), 1)
        # the player's saved spells come back without a line (the import writes its list itself)
        self.assertNotIn('spell_change(', function(actors, 'int AW_ActorPlayerSpellsImport('))

    def test_globals_at_the_scripts_set_only(self):
        vm = uncommented(code('aw_mwvm.c'))
        self.assertIn('int32_t was=g->i;g->i=v;changed=1;vm.generation++;', vm)
        self.assertIn('aw_mwvm_global_changed((int)(g-vm.globals),was,v,AW_MwvmScriptName(in->script));', vm)
        self.assertEqual(vm.count('aw_mwvm_global_changed('), 1)
        set_bits = [l for l in vm.splitlines() if l.startswith('void AW_MwvmGlobalSetBits(')]
        self.assertEqual(len(set_bits), 1)
        self.assertNotIn('aw_mwvm_global_changed', set_bits[0])

    # PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74: box, dialogue, attack, each where the game does it, each call behind a test of
    # its pointer (a kind off costs that one test)

    def test_boxes_where_they_open_and_their_buttons_where_pressed(self):
        box = uncommented(code('aw_msgbox.c'))
        show = function(box, 'void AW_MsgBoxShow(const char *raw,const char *const *buttons,int count) {')
        # the timed notice after it is put up, the box after it opens; each once, with its raiser or the engine
        self.assertLess(show.index('AW_UIPickupNotice(text,AW_MsgBoxSeconds(text));'),
                        show.index('if(aw_event_box)aw_event_box(raiser[0]?raiser:"the engine",text,NULL,0);'))
        self.assertLess(show.index('AW_MsgBoxOpen(&box,text,buttons,count);'), show.index('aw_event_box(owner,box.text,labels,i);'))
        self.assertLess(show.index('if(aw_event_box){'), show.index('aw_event_box(owner,'))
        self.assertEqual(box.count('aw_event_box('), 2)
        # a box a tutorial row hides is no box: its raiser forgotten, no line
        hidden = show[show.index('if(aw_msgbox_tutorial && (row=aw_msgbox_tutorial('):show.index('return;}')]
        self.assertNotIn('aw_event_box', hidden)
        key = function(box, 'int AW_MsgBoxGameKey(int key) {')
        self.assertLess(key.index('if(AW_MsgBoxKey(&box,k)>=0){'), key.index('aw_event_box_pressed(owner[0]?owner:"the engine",'
                                                                            'box.pressed,box.button[box.pressed],box.count);'))
        self.assertEqual(box.count('aw_event_box_pressed('), 1)
        # a script's MessageBox names its script; the journal's notice its update
        host = uncommented(code('aw_mwhost.c'))
        message = function(host, 'static void host_message(int instance,int text,const float *numbers,int number,')
        self.assertLess(message.index('if(aw_event_box){char who[96];script_who(instance,who,sizeof(who));'
                                      'AW_MsgBoxRaisedBy(who);}'), message.index('AW_MsgBoxShow(shown,list,count);'))
        journal = function(uncommented(code('aw_dialwin.c')), 'static void journal_updated(void){')
        self.assertLess(journal.index('if(aw_event_box)AW_MsgBoxRaisedBy("the engine\'s journal update");'),
                        journal.index('AW_MsgBoxShow(words,NULL,0);'))
        # the rest's interruption (a subtitle, not a box) and the level-up box (a world window) tell it themselves
        wait = uncommented(code('aw_wait.c'))
        self.assertEqual(wait.count('if(aw_event_box)aw_event_box("the engine\'s rest interruption",line,NULL,0);'), 1)
        self.assertEqual(wait.count('aw_event_box('), 1)
        levelup = uncommented(code('aw_levelup.c'))
        opened = function(levelup, 'static int box_open(void)\n{')
        self.assertLess(opened.index('AW_MusicTriumph();'), opened.index('aw_event_box("the engine\'s level-up box",shown,ok,1);'))
        ok = function(levelup, 'static int box_ok(void)\n{')
        self.assertLess(ok.index('Con_Printf("Level up: level %ld'),
                        ok.index('if(aw_event_box_pressed)aw_event_box_pressed("the engine\'s level-up box",0,"OK",1);'))

    def test_dialogue_where_the_window_opens_and_where_it_asks(self):
        win = uncommented(code('aw_dialwin.c'))
        opened = function(win, 'int AW_DialWindowOpen(edict_t *e,const char *greeting,int again){')
        # the opener its caller named is taken first, whatever comes of the open; the line after the window is open
        self.assertLess(opened.index('Q_snprintf(open_how,sizeof(open_how),"%s",opened_how);opened_how[0]=0;'),
                        opened.index('if(active || !e)return 0;'))
        self.assertLess(opened.index('greeted_topic=-1;greeted_entry=-1;'), opened.index('if(!greet()){'))
        self.assertLess(opened.index('Con_Printf("Dialogue: window open in %d ms'),
                        opened.index('aw_event_dialogue(0,open_how[0]?open_how:"the player\'s activation",'))
        self.assertEqual(opened.count('aw_event_dialogue('), 1)
        greet = function(win, 'static int greet(void){')
        self.assertIn('greeted_topic=topic;greeted_entry=answer<conv.answers?(long)conv.answer[answer].entry:-1L;', greet)
        asked = function(win, 'static void asked(int topic,int choice_row,int answer){')
        self.assertIn('if(aw_event_dialogue){', asked)
        self.assertIn('aw_event_dialogue(2,NULL,speaker_record,speaker_reference,choice_text[choice_row-1],', asked)
        self.assertIn('aw_event_dialogue(1,NULL,speaker_record,speaker_reference,name,0,asked_entry);', asked)
        self.assertEqual(win.count('aw_event_dialogue('), 3)
        # every opener other than the player's use: set before its open, cleared after it
        host = uncommented(code('aw_mwhost.c'))
        forced = host[host.index('case AWF_FORCEGREETING:'):]
        forced = forced[:forced.index('return 1;}')]
        self.assertLess(forced.index('snprintf(how,sizeof(how),"a script\'s ForceGreeting from %s",who);'
                                     'AW_DialWindowOpenedBy(how);'), forced.index('script_greeting(n>0?edict_of(n):NULL);'))
        self.assertLess(forced.index('script_greeting(n>0?edict_of(n):NULL);'),
                        forced.index('if(named)AW_DialWindowOpenedBy(NULL);'))
        activate = function(host, 'static void object_activate(uint32_t reference){')
        self.assertLess(activate.index('AW_DialWindowOpenedBy("a script\'s Activate");'), activate.index('AW_DialWindowTalkTo(e);'))
        crime = function(uncommented(code('aw_crime.c')), 'static void pursuers(void){')
        self.assertLess(crime.index('AW_DialWindowOpenedBy("a crime: the guard\'s arrest");'),
                        crime.index('if(aw_crime_greet && aw_crime_greet(e)){'))
        talk = function(win, 'void AW_DialWindowTalk(const char *want){')
        self.assertLess(talk.index('AW_DialWindowOpenedBy("dbg npcs talk");'), talk.index('AW_DialWindowTalkTo(best)'))

    def test_attack_where_a_fight_against_the_player_starts(self):
        combat = uncommented(code('aw_combat.c'))
        engage = function(combat, 'int AW_CombatEngage(edict_t *e,const aw_fighter_t *fighter,const char *layout) {')
        call = 'if(aw_event_attack && !passive && !target[0])aw_event_attack(e,cause[0]?cause:"a caller that did not say why");'
        self.assertLess(engage.index('passive?"none":target[0]?target:"the player");'), engage.index(call))
        self.assertLess(engage.index(call), engage.index('fight_warm(e);'))
        self.assertEqual(combat.count('aw_event_attack('), 1)
        # a script's StartCombat reads its script's name for the line too; its placements are told to it
        host = uncommented(code('aw_mwhost.c'))
        self.assertIn('if(!aw_event_attack && !Cvar_VariableValue("aw_combat_readout"))return;',
                      function(host, 'static void script_cause(int instance,const aw_actor_t *a){'))
        self.assertIn('if(made && (aw_event_placed || AW_RestWatching()))placed_tell(instance,&r,function);', host)
        self.assertIn('if(aw_event_placed && r->kind==PLACE_ACTOR && placed_last)aw_event_placed(placed_last,id,who,verb);',
                      function(host, 'static void placed_tell(int instance,const place_row_t *r,int function){'))
        self.assertIn('aw_event_placed(key,id,list,"the rest\'s wilderness roll");',
                      function(host, 'static void rest_creature(const char *sleep_list){'))
        self.assertEqual(host.count('aw_event_placed('), 2)

    def test_the_players_kill_where_the_combat_tells_it(self):
        # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76: one call, in the hook the combat calls at each of the player's own kills
        # (aw_combat.c: his blow, his shot, his harmful spell), behind a test of its pointer; the combat itself unchanged
        # (aw_combat.h keys the CHIM world)
        host = uncommented(code('aw_mwhost.c'))
        were = function(host, 'static void were_kill_hook(edict_t *e){')
        self.assertIn('if(aw_event_player_kill)aw_event_player_kill(e);', were)
        self.assertEqual(host.count('aw_event_player_kill('), 1)
        self.assertIn('aw_combat_player_kill=were_kill_hook;', host)
        combat = uncommented(code('aw_combat.c'))
        self.assertIn('if(killed && aw_combat_player_kill)aw_combat_player_kill(killed);', combat)   # the blow
        self.assertIn('if(aw_combat_player_kill)aw_combat_player_kill(t);', combat)                   # the shot
        self.assertIn('if(harmful && aw_combat_player_kill)aw_combat_player_kill(s->e);', combat)     # the spell
        self.assertEqual(combat.count('aw_combat_player_kill('), 3)
        self.assertNotIn('aw_event_player_kill', combat)

    def test_every_new_call_tests_its_pointer(self):
        # a kind off: one test of its pointer at each call, nothing read or formatted
        for name in ('aw_msgbox.c', 'aw_wait.c', 'aw_levelup.c', 'aw_dialwin.c', 'aw_combat.c', 'aw_mwhost.c'):
            text = uncommented(code(name))
            for hook in ('aw_event_box', 'aw_event_box_pressed', 'aw_event_dialogue', 'aw_event_attack', 'aw_event_placed',
                         'aw_event_player_kill'):
                for m in re.finditer(r'\b%s\(' % hook, text):
                    before = text[max(0, m.start() - 400):m.start()]
                    guard = max(before.rfind('if(%s' % hook), before.rfind('if(%s)' % hook))
                    self.assertGreaterEqual(guard, 0, '%s: %s without a test of it' % (name, hook))


class SwitchOnly(unittest.TestCase):
    """Off is the game as without it: every hook NULL; the lines only read."""

    def test_hooks_bound_only_while_on(self):
        events = uncommented(code('aw_events.c'))
        bind = function(events, 'static void bind(void){')
        for hook in HOOKS:
            self.assertRegex(bind, r'\b%s=m&\(?AW_EV_[A-Z|_]+\)?\?on_\w+:NULL;' % hook, hook)
        init = function(events, 'void AW_EventsInit(void){')
        self.assertIn('Cmd_AddCommand("aw_events",events_command);', init)
        self.assertIn('aw_events_mask=0;bind();', init)
        self.assertIn('aw_events_mask=0;bind();Con_Printf("Events: off\\n");', events)
        # every hook is defined once, NULL until bound (no initialiser)
        for hook in HOOKS:
            defined = [n for n in os.listdir(SRC) if n.endswith('.c') and
                       re.search(r'^void \(\*%s\)\([^;]*\);' % hook, (SRC / n).read_text(encoding='latin-1'), re.M)]
            self.assertEqual(len(defined), 1, (hook, defined))
        self.assertIn('AW_EventsInit();', code('aw_debug.c'))

    def test_the_lines_only_read(self):
        events = uncommented(code('aw_events.c'))
        for word in ('AW_StateSet(', 'AW_ItemAdd(', 'AW_Standing', 'AW_ActorKill(', 'AW_ActorAddSpell(', 'AW_MwvmGlobalSetBits(',
                     'Cvar_Set(', 'Cbuf_AddText(', 'Cbuf_InsertText(', 'S_StartSound', 'S_LocalSound', 'AW_Journal('):
            self.assertNotIn(word, events, word)
        self.assertNotIn('AW_ResetRegister', events)      # a debug switch: not game state, not saved

    def test_documented_lines_are_the_printed_ones(self):
        header = code('aw_events.h')
        events = code('aw_events.c')
        for text in ('Journal updated (id: ', 'Journal index set (id: ', 'Quest finished (id: ', 'Quest restarted (id: ',
                     'Topic added (id: ', 'Item added (id: ', 'Item removed (id: ', 'Bounty changed (now ',
                     'Reputation changed (now ', 'Faction rank changed (id: ', 'Faction reputation changed (id: ',
                     'Faction expelled (id: ', 'Faction expulsion cleared (id: ', 'Global set (id: ', 'Death (id: ',
                     'Journal notice (text: ', 'Journal entry (id: ', 'Quest status (id: ',
                     # PLAYTHROUGH-LOGS-WAKE-AND-BOXES-74
                     'Message box (by ', 'Message box notice (by ', 'Message box button (by ', 'Dialogue opened (by ',
                     'Dialogue topic (speaker: ', 'Dialogue choice (speaker: ', 'Attack (attacker: ',
                     # TRANSACTIONS-AS-ORIGINAL-75
                     'Barter offer (speaker: ',
                     # QUEST-VERDICT-FIGHT-KILLER-UNREAD-76
                     'Killed by the player (id: '):
            self.assertIn('Event: ' + text, header, text)
            self.assertIn(text, events, text)
        self.assertIn('Con_Printf("Event: %s\\n",text);', events)


class Catalogue(unittest.TestCase):
    def test_debug_help_row_page_and_lists(self):
        rows = [l for l in (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8').splitlines()
                if l.startswith('DIAGNOSTICS|events|aw_events|')]
        self.assertEqual(len(rows), 1)
        for kind in ('journal', 'quest', 'topic', 'item', 'bounty', 'faction', 'spell', 'global', 'death', 'box', 'dialogue',
                     'attack'):
            self.assertIn(kind, rows[0], kind)
        self.assertIn('| `dbg events` |', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        self.assertIn(' aw_events.c ', (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8'))
        listed = (ROOT / 'tools/release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_events.c', 'engine/aga/src/aw_events.h', 'tests/aga_events_test.c',
                     'tests/aga_events_lines_test.c', 'tests/test_events.py'):
            self.assertIn('"%s"' % name, listed, name)


if __name__ == '__main__':
    unittest.main()
