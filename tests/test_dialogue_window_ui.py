# SPDX-License-Identifier: GPL-3.0-only
"""The dialogue window's screen and keys (v0.0.61): the player's chosen answer as the player's line, the
disposition after a result script, the keyboard panes, the black backdrop and the messages over the window.
The engine wiring is checked in the source; the policy parts run natively in tests/aga_modal_world_test.c
(the backdrop) and tests/aga_hud_test.c (no status bars behind the window)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, start):
    """The function that starts with START, to its closing brace at column 0."""
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


class ChoiceLine(unittest.TestCase):
    def test_chosen_answer_is_a_heading_and_no_empty_heading_follows(self):
        # DIALOGUE-CHOICE-LINE-UNMARKED-60: the answer the player picks from a Choice gets the same heading bar as a
        # picked topic's name; the NPC's reply follows under it without an empty heading of its own
        pick = body(code('aw_dialwin.c'), 'static void pick_choice(int k){')
        self.assertIn('append(choice_text[k],1);', pick)
        self.assertNotIn('append(choice_text[k],0);', pick)
        self.assertIn('answer_with(topic,answer,"",1);', pick)
        answer = body(code('aw_dialwin.c'), 'static void answer_with(int topic,int answer,const char *heading,int journal){')
        self.assertIn('if(heading && *heading)append(heading,1);', answer)
        self.assertIn('if(name[0])append(name,1);', answer)


class Choices(unittest.TestCase):
    """DIALOGUE-CHOICES-62: a result's Choice options are rows in the conversation text, picked by a click or by
    Up/Down and Enter, never by typed letters; while they are open the list, the links, Goodbye and Escape are refused
    (OpenMW 0.51 DialogueWindow while isInChoice); the pick searches the same topic again with the Choice value and
    every other filter. The pick rules run natively in tests/aga_dial_links_test.c, the branch filters in
    tests/test_dialogue_lut.py (NativeDialogue.test_choice_branches_follow_every_filter)."""

    def test_rows_in_the_text_not_the_list(self):
        win = code('aw_dialwin.c')
        refresh = body(win, 'static void refresh(void){')
        self.assertNotIn('CODE_CHOICE(i)', refresh)                  # the list no longer holds the options
        self.assertIn('aw_worldui_panel_holds_escape=choice_count>0;', refresh)
        self.assertNotIn('CODE_CHOICE', body(win, 'static const char *label(void *ctx,int r){'))
        lines = body(win, 'static int history_lines(int draw,int first){')
        self.assertIn('for(i=0;i<choice_count;i++){', lines)
        self.assertIn('h->para=(short)AW_DIAL_HIT_CHOICE;h->span=(short)i;', lines)
        self.assertIn('if(i==choice_focus)AW_UIFill(', lines)
        # the longest option of the masters fits (docs/dialogue-choices.json: tests/test_dialogue_choices.py)
        self.assertIn('#define CHOICE_CHARS 200', win)
        self.assertIn('#define CHOICES 10', win)
        self.assertIn('if(choice_count || list[r]==CODE_SEPARATOR)return 1;', body(win, 'static int greyed(int r){'))

    def test_pick_by_row_only(self):
        win = code('aw_dialwin.c')
        keys = body(win, 'static int choice_key(int k,int mouse_x,int mouse_y){')
        self.assertIn('AW_DialChoiceStep(choice_count,choice_focus,-1)', keys)
        self.assertIn('AW_DialChoiceStep(choice_count,choice_focus,1)', keys)
        self.assertIn('case K_ENTER:if(choice_focus>=0)pick_choice(choice_focus);return 1;', keys)
        self.assertIn('if((c=AW_DialChoiceAt(hits,nhits,mouse_x,mouse_y,row_h()))>=0)pick_choice(c);', keys)
        self.assertIn('default:return 1;', keys)                   # typed letters: nothing
        # Goodbye and Escape are refused too, with the hint (DIALOGUE-GOODBYE-BLOCKED-HINT-67,
        # tests/test_dialogue_text_variables.py)
        self.assertIn('case K_ESCAPE:hint_until=realtime+AW_MsgBoxSeconds(CONTINUE_FIRST);return 1;', keys)
        self.assertNotIn('AW_ListBoxType', keys)
        key = body(win, 'static int key(int k,int mouse_x,int mouse_y){')
        self.assertLess(key.index('if(choice_count){int c=choice_key('), key.index('switch(k){'))
        self.assertIn('if(r<0 || r>=listed || choice_count || list[r]==CODE_SEPARATOR)return;', body(win, 'static void ask(int r){'))
        self.assertIn('hits[h].para<0 || goodbye_only || choice_count', body(win, 'static void ask_link(int h){'))
        # a greeting's Choice holds Escape from the moment the window opens
        self.assertIn('aw_worldui_panel_holds_escape=choice_count>0;', body(win, 'int AW_DialWindowOpen('))
        self.assertIn('choice_focus=-1;scroll=0;', body(win, 'static void result_choice('))


class Disposition(unittest.TestCase):
    def test_script_change_is_followed_as_openmw_update_original_disposition(self):
        # DIALOGUE-RING-DISPOSITION-CHECK-60: a result's ModDisposition (Fargoth's +50 for the ring) changes the
        # speaker's own disposition; the conversation's bar follows it (OpenMW DialogueManager::
        # updateOriginalDisposition), persuasion writes the current one (setBaseDisposition), Goodbye syncs first
        win = code('aw_dialwin.c')
        sync = body(win, 'static void disposition_sync(void){')
        self.assertIn('AW_MwscriptSpeakerDisposition(speaker_record,speaker_reference,current_base)', sync)
        self.assertIn('if(live!=current_base)original_base=current_base=live;', sync)
        self.assertIn('disposition_sync();\n    facts.base=current_base;', body(win, 'static void dispose(void){'))
        persuade = body(win, 'static void persuade(int kind){')
        self.assertLess(persuade.index('disposition_sync();'), persuade.index('current_base+=r.temp;'))
        self.assertLess(persuade.index('current_base+=r.temp;'),
                        persuade.index('AW_MwscriptSetSpeakerDisposition(speaker_record,speaker_reference,current_base);'))
        goodbye = body(win, 'static void goodbye(void){')
        self.assertLess(goodbye.index('disposition_sync();'), goodbye.index('zero=AW_DialDisposition'))
        self.assertIn('AW_MwscriptSetSpeakerDisposition(speaker_record,speaker_reference,v);', goodbye)
        # the result script runs before the bar is worked out again
        result = body(win, 'static void run_result(int answer,int topic){')
        self.assertLess(result.index('AW_MwscriptRunResult('), result.index('dispose();'))
        host = code('aw_mwhost.c')
        live = body(host, 'int AW_MwscriptSpeakerDisposition(')
        self.assertIn('AW_ActorStat(disposition_restore(a),AWA_DISPOSITION)', live)
        self.assertIn('return disposition_kept(reference,fallback);', live)
        self.assertIn('disposition_keep(a);', body(host, 'void AW_MwscriptSetSpeakerDisposition('))


class Keys(unittest.TestCase):
    def test_up_down_work_in_the_focused_pane_and_tab_switches_it(self):
        # DIALOGUE-ARROWS-MOVE-POINTER-60: Up/Down move the highlighted topic or answer and Enter picks it; Tab moves
        # the keys to the conversation, where Up/Down scroll it and Left/Right choose a link for Enter
        key = body(code('aw_dialwin.c'), 'static int key(int k,int mouse_x,int mouse_y){')
        # DIALOGUE-LINKS-62: in the text the arrows step through the links instead of scrolling (PgUp/PgDn scroll)
        up = key[key.index('case K_UPARROW:'):key.index('case K_DOWNARROW:')]
        self.assertIn('if(pane==PANE_TEXT){step_link(-1);return 1;}', up)
        self.assertIn('AW_ListBoxKey(&box,AW_LBKEY_UP)', up)
        down = key[key.index('case K_DOWNARROW:'):key.index('case K_TAB:')]
        self.assertIn('if(pane==PANE_TEXT){step_link(1);return 1;}', down)
        self.assertIn('AW_ListBoxKey(&box,AW_LBKEY_DOWN)', down)
        self.assertIn('case K_TAB:pane=pane==PANE_TEXT?PANE_LIST:PANE_TEXT;focus=-1;return 1;', key)
        side = key[key.index('case K_LEFTARROW:case K_RIGHTARROW:'):key.index('case K_ENTER:')]
        self.assertLess(side.index('if(pane==PANE_TEXT){'), side.index('if(mode==7)'))
        enter = key[key.index('case K_ENTER:'):key.index('case K_MWHEELUP:')]
        self.assertIn('if(pane==PANE_TEXT)return 1;', enter)
        self.assertIn('AW_ListBoxKey(&box,AW_LBKEY_CHOOSE)', enter)
        # typing searches the topics (back to the list); a click on the list gives it the keys
        self.assertIn('pane=PANE_LIST;focus=-1;AW_ListBoxType(&box,k);', key)
        self.assertIn('pane=PANE_LIST;focus=-1;r=AW_ListBoxClick(', key)
        # a conversation opens with the keys on the list; the focused pane is framed, the highlight dims without it
        win = code('aw_dialwin.c')
        self.assertIn('scroll=0;pane=PANE_LIST;', body(win, 'int AW_DialWindowOpen('))
        draw = body(win, 'static void draw(void){')
        self.assertIn('int x0=pane==PANE_TEXT?', draw)
        self.assertIn('pane==PANE_LIST?pick:', draw)


class Links(unittest.TestCase):
    """DIALOGUE-LINKS-62: a word in the text is a link only to a topic of the current topic list (OpenMW
    DialogueWindow seeds its keyword search with that list); a click or Enter asks it as the list does, never after
    Goodbye or while a Choice is open; a named topic is learned only when the speaker answers it."""

    def test_only_listed_topics_are_links(self):
        win = code('aw_dialwin.c')
        self.assertIn('return link_on(p->span[k].topic)?k:-1;', body(win, 'static int span_at('))
        refresh = body(win, 'static void refresh(void){')
        # the set follows the topic list in every mode (aw_dial_links.c; the barter list too: v0.0.62-dev1)
        self.assertIn('AW_DialLinksSet(linkable,', refresh)
        self.assertLess(refresh.index('AW_DialTopicList('), refresh.index('AW_DialLinksSet(linkable,'))
        # (the topic list's branch: since DIALOGUE-WINDOW-LAYOUT-57 it opens with the special entries' comment)
        self.assertLess(refresh.index('int fixed=0,special[AW_DIAL_SPECIALS]'), refresh.index('if(linkable){'))

    def test_click_and_enter_ask_the_topic(self):
        win = code('aw_dialwin.c')
        ask = body(win, 'static void ask_link(int h){')
        self.assertIn('goodbye_only || choice_count || !link_on(hits[h].topic)', ask)
        self.assertIn('ask_topic(hits[h].topic);', ask)
        key = body(win, 'static int key(int k,int mouse_x,int mouse_y){')
        click = key[key.index('case K_MOUSE1:'):key.index('default:')]
        self.assertIn('ask_link(h);return 1;', click)
        enter = key[key.index('case K_ENTER:'):key.index('case K_MWHEELUP:')]
        self.assertIn('if(pane==PANE_TEXT && focus>=0 && focus<nhits){ask_link(focus);return 1;}', enter)
        # the list's own choice goes the same way (ask -> ask_topic)
        self.assertIn('ask_topic(list[r]);', body(win, 'static void ask(int r){'))

    def test_focus_and_stepping(self):
        win = code('aw_dialwin.c')
        step = body(win, 'static void step_link(int dir){')
        self.assertIn('focus=dir>0?(focus+1)%nhits:(focus<=0?nhits-1:focus-1);', step)
        key = body(win, 'static int key(int k,int mouse_x,int mouse_y){')
        self.assertIn('case K_TAB:pane=pane==PANE_TEXT?PANE_LIST:PANE_TEXT;focus=-1;return 1;', key)
        side = key[key.index('case K_LEFTARROW:case K_RIGHTARROW:'):key.index('case K_ENTER:')]
        self.assertIn('step_link(k==K_RIGHTARROW?1:-1)', side)
        # the focused link is drawn on a band
        self.assertIn('if(focus==nhits-1)AW_UIFill(', body(win, 'static int history_lines(int draw,int first){'))

    def test_learned_only_when_answered(self):
        win = code('aw_dialwin.c')
        self.assertIn('if(answers_topic(spans[i].topic))know(spans[i].topic);', body(win, 'static void show_answer(int answer){'))
        self.assertIn('&& answers_topic(spans[i].topic))return 0;', body(win, 'static int topic_spent(int topic){'))


class TopicColours(unittest.TestCase):
    """TOPIC-COLOURS-62: OpenMW's specific and exhausted topic colours behind one switch, on by default."""

    def test_specific_before_exhausted_and_one_switch(self):
        win = code('aw_dialwin.c')
        self.assertIn('static cvar_t topic_colours={"aw_dialogue_topic_colours","1",true};', win)
        spent = body(win, 'static int topic_spent(int topic){')
        self.assertIn('!AW_DialTopicColours()', spent)
        self.assertLess(spent.index('AW_DIAL_ENTRY_ACTOR)return TOPIC_SPECIFIC;'), spent.index('AW_DialHeardHas('))
        self.assertIn('return TOPIC_SPENT;', spent)
        self.assertIn('?topic_spent(list[i]):0', body(win, 'static void refresh(void){'))
        self.assertIn('AW_UIColor(115,128,204)', body(win, 'static void draw(void){'))
        self.assertIn('Cmd_AddCommand("aw_topic_colours",topic_colours_command);', win)
        menu = code('aw_menu.c')
        self.assertIn('case ROW_TOPICS:AW_DialTopicColoursToggle();break;', menu)
        cat = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('|ui topiccolours|aw_topic_colours|', cat)

    def test_a_results_goodbye_leaves_only_goodbye(self):
        """DIALOGUE-GOODBYE-ONLY-NOT-SEEN-67: a result script's Goodbye (OpenMW dialogueextensions.cpp OpGoodbye) reaches
        the window as a choice call without texts; the window then lists no topic row, takes no link and keeps its
        Goodbye button, and the next conversation starts without it."""
        host = code('aw_mwhost.c')
        self.assertIn('if(function==AWF_GOODBYE){aw_dial_result_choice(NULL,0,NULL,0);return 1;}', host)
        win = code('aw_dialwin.c')
        result = body(win, 'static void result_choice(const char **texts,int ntexts,const aw_mwcell_t *numbers,'
                           'int count){')
        self.assertIn('if(!texts){goodbye_only=1;choice_count=0;return;}', result)
        self.assertIn('if(goodbye_only){listed=0;}', body(win, 'static void refresh(void){'))
        self.assertIn('hits[h].para<0 || goodbye_only || choice_count', body(win, 'static void ask_link(int h){'))
        self.assertIn('if(goodbye_only)return "the conversation has ended: only its Goodbye is left";', win)
        self.assertGreaterEqual(win.count('choice_count=0;choice_topic=-1;goodbye_only=0;'), 2)

    def test_the_rows_command_names_the_state_each_row_is_drawn_in(self):
        """DIALOGUE-EXHAUSTED-TOPICS-NOT-SEEN-67: dbg dialrows ends each topic row with the state the list draws it in,
        in the draw's own order (greyed over specific over exhausted), so a scripted check in play reads an exhausted
        topic from a line, not from a colour."""
        win = code('aw_dialwin.c')
        state = body(win, 'static const char *row_state(int r){')
        self.assertLess(state.index('list[r]==CODE_SEPARATOR)return "";'), state.index('if(greyed(r))return " (greyed)";'))
        self.assertLess(state.index('" (greyed)"'), state.index('spent[r]==TOPIC_SPECIFIC?" (specific)"'))
        self.assertIn('spent[r]==TOPIC_SPENT?" (exhausted)":""', state)
        rows = body(win, 'static void rows_command(void){')
        self.assertIn('Con_Printf("Dial row %d: %d %d %d %d %s%s\\n",', rows)
        self.assertIn('label(NULL,listrow),\n                   row_state(listrow));', rows)
        # the draw takes the same three states in the same order
        draw = body(win, 'static void draw(void){')
        self.assertIn('kind==TOPIC_SPECIFIC?AW_UIColor(115,128,204):kind==TOPIC_SPENT?AW_UIColor(77,77,77)', draw)
        self.assertIn('if(greyed(box.shown[box.top+i]))g=AW_UIColor(96,90,80);', draw)
        cat = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('|dialrows|aw_dial_rows|(no argument) the open conversation\'s topic rows (rectangle x y w h, label, '
                      'state drawn: exhausted, specific, greyed)', cat)


class Layers(unittest.TestCase):
    def test_black_backdrop_without_the_hud(self):
        # DIALOGUE-BACKDROP-HUD-60: the window's hook, the world not rendered under it, no status bars behind it
        self.assertIn('aw_ui_dialogue_backdrop=AW_DialWindowActive;', body(code('aw_dialwin.c'), 'void AW_DialWindowInit(void){'))
        hidden = body(code('aw_ui.c'), 'int AW_ModalWorldHidden(void) {')
        self.assertLess(hidden.index('aw_ui_dialogue_backdrop && aw_ui_dialogue_backdrop()'),
                        hidden.index('return (AW_InventoryActive() || AW_ModalBlackBackground())'))
        sbar = body(code('aw_hud.c'), 'void Sbar_Draw(void) {')
        guard = sbar.index('if(!(aw_ui_dialogue_backdrop && aw_ui_dialogue_backdrop())){')
        self.assertLess(guard, sbar.index('AW_UIHud();'))
        self.assertLess(guard, sbar.index('compass();'))

    def test_messages_drawn_over_the_windows(self):
        # DIALOGUE-MSGBOX-BEHIND-60: the notices and a script's message box are the top layer: after the container
        # strip (AW_IntroDraw) in play, after the world windows (M_Draw) while one is open
        update = body(code('screen.c'), 'void SCR_UpdateScreen (void)')
        self.assertLess(update.index('AW_IntroDraw();'), update.index('AW_UIDraw();'))
        self.assertLess(update.index('over_window = AW_WorldUIActive ();'), update.index('AW_UIDraw();'))
        after = update[update.index('M_Draw ();'):]
        self.assertIn('if (over_window && key_dest != key_console) {', after)
        self.assertIn('AW_UIDraw ();', after)
        self.assertIn('aw_msgbox_draw ();', after)
        # the notice box leaves the strip under the view alone while over a window or the container strip
        self.assertIn('aw_ui_over_window = over_window || (aw_cstrip_open_now && aw_cstrip_open_now ());', update)
        # (and text box type 2, the default, never fills the strip: SUBTITLE-BOX-HIDES-STATS-63)
        self.assertIn('if(centered && !aw_ui_over_window && AW_UITextBoxType()==1)AW_UIFill(', body(code('aw_ui.c'), 'void AW_UIDraw(void) {'))
        # a box with buttons over a world window: drawn and given its keys before the window's
        box = code('aw_msgbox.c')
        self.assertIn('return key_dest==key_game || (key_dest==key_menu && AW_WorldUIActive());', box)
        self.assertIn('if(!AW_MsgBoxActive() || !box_here())return 0;', body(box, 'int AW_MsgBoxGameKey(int key) {'))
        self.assertIn('if(!AW_MsgBoxActive() || !box_here())return;', body(box, 'void AW_MsgBoxDraw(void) {'))
        event = body(code('keys.c'), 'void Key_Event (int key, qboolean down)')
        self.assertLess(event.index('key_dest == key_menu && aw_msgbox_key && aw_msgbox_key (key)) return;'),
                        event.index('if (AW_WorldUIKey(key,down)) return;'))


class LootWindow(unittest.TestCase):
    def test_console_font_lines_properties_and_centred_pictures(self):
        # LOOT-WINDOW-LAYOUT-60 / LOOT-WINDOW-ITEM-PROPERTIES-60 (the layout itself runs natively in
        # tests/aga_container_strip_test.c and aga_container_strip_open_test.c)
        strip = code('aw_cstrip.c')
        draw = body(strip, 'void AW_CStripDraw(void){')
        self.assertIn('AW_InventoryPropertiesLine(e->id,text_columns,line,sizeof(line))', draw)
        # CORPSE-DISPOSE-MISSING-65 / LOOT-WINDOW-LAYOUT-60: a body's Dispose of Corpse button with Take All and Close,
        # each at the layout's rectangle (their places and clicks: tests/aga_container_strip_test.c and
        # aga_container_strip_open_test.c); the name and properties lines run to the right end again
        self.assertIn('int name_right=right,text_right=right,text_columns=o.text_columns;', draw)
        self.assertIn('if(b[2])AW_UIButton(b[0],b[1],b[2],b[3],strip->dispose_word,0,white);', draw)
        self.assertNotIn('name_right=text_right=r[0]-cw;', draw)
        self.assertIn('ctext(left,o.keys_y,', draw)
        self.assertIn('ctext(left,o.name_y,', draw)
        # ITEM-ICONS-MISSING-62: centred and filling the slot by the shared fit (aw_icons.c AW_IconDrawFit, tested by number
        # in aga_hud_icons_test.c), on a black slot; the house button for Take All and Close
        self.assertIn('AW_IconDrawFit(&strip->icon[c],x,y,STRIP_CELL-2,STRIP_CELL-2,', draw)
        self.assertIn('AW_IconLoadItem(&strip->icon[c],e->id)', draw)
        self.assertIn('AW_UIButton(b[0],b[1],b[2],b[3],"Close",0,white);', draw)
        self.assertNotIn('dark', draw)                                   # no dark brown slot
        self.assertNotIn('Q_strcpy_bounded(line,e->name,5)', draw)   # no name cut to four letters
        self.assertIsNone(re.search(r'AW_UIText\(left,y\+11', draw))


class RightColumn(unittest.TestCase):
    """DIALOGUE-WINDOW-LAYOUT-57: the talk window's right column as the original's (OpenMW 0.51 mwgui/dialogue.cpp
    DialogueWindow::updateTopicsPane and updateDisposition): the disposition bar on top of the column with "N/100" (a
    person only), the special entries in the original's order and only when offered (the order and the creature rule
    run natively in tests/aga_dial_links_test.c), a separator line, the topics, Goodbye at the bottom. Before v0.0.68
    the bar ran across the whole window with the number alone, Persuasion was listed for every speaker and no line
    parted the entries from the topics."""

    def test_entries_from_the_original_order(self):
        win = code('aw_dialwin.c')
        refresh = body(win, 'static void refresh(void){')
        self.assertIn('n=AW_DialSpecialEntries(offers,person,special);', refresh)
        self.assertNotIn('list[fixed++]=CODE_PERSUASION;', refresh)        # the old rule: Persuasion for anyone
        self.assertIn('person=strcmp(pr_strings+e->v.classname,"aw_creature") &&', win)
        self.assertIn('!(aw_actor_creature && aw_actor_creature(e)==1);', win)

    def test_bar_on_top_of_the_column_and_the_separator(self):
        win = code('aw_dialwin.c')
        draw = body(win, 'static void draw(void){')
        self.assertIn('if(person){', draw)
        self.assertIn('Q_snprintf(line,sizeof(line),"%d/100",disposition);', draw)
        self.assertIn('AW_UIFill(list_x(),bar_y()-1,LIST_W,char_h()+2,dark);', draw)
        self.assertNotIn('int bw=BOX_W-2*PAD', draw)                     # the old bar across the window
        # the divider is a row of its own (one row's height, the line centred in it), not a line in the gap
        self.assertNotIn('AW_DialSeparatorUnder(', draw)
        self.assertIn('#define CODE_SEPARATOR (-3500)', win)
        self.assertIn('list[box.shown[box.top+i]]==CODE_SEPARATOR', draw)
        self.assertIn('AW_UIFill(list_x()+2,y+char_h()/2,LIST_W-AW_DIAL_BAR_W-4,1,', draw)
        self.assertNotIn('y+char_h(),LIST_W-AW_DIAL_BAR_W-4,1,', draw)
        refresh = body(win, 'static void refresh(void){')
        self.assertIn('AW_DialDividerWanted(fixed,n,goodbye_only))list[fixed]=CODE_SEPARATOR', refresh)
        self.assertIn('topics_at=fixed+sep;', refresh)                   # the linkable set stays the topics only
        self.assertIn('list[r]==CODE_SEPARATOR)return;', body(win, 'static void ask(int r){'))
        self.assertIn('static void step_over(int dir){', win)             # the arrows step over it
        self.assertIn('step_over(AW_LBKEY_DOWN)', body(win, 'static int key('))
        # the conversation text starts on the bar's row: the left side has no bar any more
        self.assertIn('static int text_y(void){return bar_y();}', win)
        self.assertIn('y=text_y()', body(win, 'static int history_lines('))

    def test_the_speakers_name_is_the_windows_header(self):
        """The name is drawn as the title of the inventory, map and magic windows: the original title bar through
        aw_title_bar inside the small-font pair, the plain centred name without the art; not in the console font."""
        win = code('aw_dialwin.c')
        draw = body(win, 'static void draw(void){')
        self.assertIn('AW_UISmallBegin();\n    if(!aw_title_bar || !aw_title_bar(BOX_X+4,BOX_Y+4,BOX_W-8,who))', draw)
        self.assertIn('AW_UITextCentred(BOX_X+4,BOX_Y+4,BOX_W-8,12,who,', draw)
        self.assertIn('AW_UISmallEnd();', draw)
        # a gap between the Find line and the first entry (the old list_y was body_y()+char_h()+6: no space above it)
        self.assertIn('static int list_y(void){return body_y()+char_h()+9;}', win)
        self.assertNotIn('static int list_y(void){return body_y()+char_h()+6;}', win)
        # the bar's row and the text start below the thin line (BOX_Y+16): the old start was BOX_Y+PAD+char_h()+4
        self.assertIn('static int bar_y(void){return BOX_Y+PAD+char_h()+7;}', win)
        self.assertNotIn('static int bar_y(void){return BOX_Y+PAD+char_h()+4;}', win)
        # the thin line along the bar's bottom edge, as the inventory's pane frames start under its bar
        self.assertIn('AW_UIFill(BOX_X+4,BOX_Y+4+12,BOX_W-8,AW_UI_THIN_LINE,AW_UIColor(120,109,87));', draw)
        self.assertNotIn('text(BOX_X+(BOX_W-w)/2,BOX_Y+PAD,who,right);', draw)   # the old name in the console font
        # the bar (12 rows from BOX_Y+4) ends above the disposition bar's row
        self.assertLess(4 + 12, 6 + 8 + 4 - 1)

    def test_the_native_rules_are_compiled(self):
        native = (ROOT / 'tests' / 'test_aga_native_source.py').read_text(encoding='utf-8')
        self.assertIn("self.compile_run('aga_dial_links_test.c', [Path(SOURCE)/'src/aw_dial_links.c']", native)
        self.assertIn('AW_DialSpecialEntries', (ROOT / 'tests' / 'aga_dial_links_test.c').read_text(encoding='utf-8'))


class TopicPagesAsSaid(unittest.TestCase):
    """JOURNAL-TOPIC-PAGES-VALUES-AT-READ-67: a topic page entry keeps its text as said (OpenMW journalentry.cpp Entry
    fills the defines with the speaker's context when the entry is made and keeps that text), so a rank, name, race or
    cell changed since reads as it was. The pool, the read and the save part run natively (tests/aga_dial_test.c 'said',
    tests/test_dialogue_lut.py); here, the window's wiring, the save's order and the readout."""

    def test_a_new_entry_keeps_its_text_as_said_before_its_result_runs(self):
        win = code('aw_dialwin.c')
        answer = body(win, 'static void answer_with(int topic,int answer,const char *heading,int journal){')
        self.assertIn('had=AW_DialHeardHas(entry)', answer)
        self.assertIn('if(got && !had)keep_said(entry);', answer)          # an entry heard again keeps its first text
        self.assertLess(answer.index('keep_said(entry);'), answer.index('run_result(answer,topic);'))
        keep = body(win, 'static void keep_said(int entry){')
        self.assertIn('!AW_DialHasDefine(plain))return;', keep)            # only a text with a define is kept
        self.assertIn('if(!fill_line(plain,filled,(int)sizeof(said_text[2]))){', keep)   # this speaker's values
        self.assertIn('AW_GlutFill(speaker,row,ranked,filled,(int)sizeof(said_text[2]));', keep)
        self.assertIn('got=AW_DialHeardKeep(entry,plain,filled);', keep)

    def test_the_page_and_its_readers_read_the_entry_as_said(self):
        win = code('aw_dialwin.c')
        marked = body(win, 'static int journal_entry_marked(int entry,char *out,int capacity,unsigned short *topics,'
                           'int max){')
        self.assertIn('AW_DialHeardText(entry,plain,out,capacity,AW_ExpandDialogue);', marked)
        self.assertNotIn('AW_ExpandDialogue(out,capacity,plain);', marked)   # base: always the values of now
        filled = body(win, 'static int journal_entry_filled(int entry,char *out,int capacity){')
        self.assertLess(filled.index('AW_DialHeardSaid(entry,out,capacity)'), filled.index('AW_ExpandDialogue('))
        self.assertIn('aw_journal_entry_how=journal_entry_how;', win)
        page = body(code('aw_worldui.c'), 'static void load_topic(int k){')
        self.assertIn('aw_journal_entry_marked(entry,said,sizeof(said)', page)

    def test_the_save_keeps_them_after_the_merchants_gold_and_the_pages_stay_as_they_were(self):
        host = code('aw_mwhost.c')
        export = body(host, 'static int actors_export(unsigned char *out,int capacity){')
        order = [export.index(s) for s in ('AW_DialHeardExport(', 'AW_GoldPoolExport(', 'AW_DialHeardExportSaid(',
                                            'aw_mwscript_packages_export(')]
        self.assertEqual(order, sorted(order))
        reads = [host.index(s) for s in ('!memcmp(p+rest,"AWTP",4)', '!memcmp(p+rest,"AWGP",4)',
                                         '!memcmp(p+rest,"AWTF",4)', '!memcmp(p+rest,"AWPK",4)')]
        self.assertEqual(reads, sorted(reads))
        self.assertIn('int k=AW_DialHeardImportSaid(p+rest,(int)(tail-rest));', host)
        dial = code('aw_dial.c')
        pages = body(dial, 'int AW_DialHeardExport(unsigned char *out,int capacity){')
        self.assertIn('need=8+6*nheard', pages)                              # AWTP's own bytes unchanged
        self.assertIn('memcpy(out,"AWTP",4)', pages)
        self.assertIn('memcpy(out,"AWTF",4);out[4]=AW_DIAL_SAID_VERSION;', dial)
        self.assertIn('if(p[4]!=AW_DIAL_SAID_VERSION)return (int)end;', dial)   # another version: skipped whole

    def test_dbg_journal_topic_prints_the_page_through_its_own_reader(self):
        ui = code('aw_worldui.c')
        self.assertIn('if(Cmd_Argc()>1 && !Q_strcasecmp(Cmd_Argv(1),"topic")){topic_page_report();return;}',
                      body(ui, 'static void open_journal(void){'))
        report = body(ui, 'static void topic_page_report(void){')
        self.assertIn('aw_journal_entry_marked(entry,said,sizeof(said),links,BOOK_LINKS)', report)
        self.assertIn('how=aw_journal_entry_how?aw_journal_entry_how(entry):"read";', report)
        self.assertIn('Con_Printf("Journal topic %s, entry %d: %s, INFO entry %d, %s: %.400s\\n"', report)
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('UI / CONSOLE|journal|aw_journal|[topic NAME] ', catalogue)


class PointerButtons(unittest.TestCase):
    """dbg pointer (aw_pointer, DBG-AUTODIALOGUE-73 slice 1; DBG-POINTER-RIGHT-BUTTON-73): each button goes in through the
    key the Amiga's own mouse handler gives it (sys_amiga.c IDCMP_MOUSEBUTTONS), so a window's click test runs as for a
    real mouse. The right button is K_MOUSE3 there (the middle one is K_MOUSE2): before, no command pressed it, so no
    session could open the inventory's item menu."""

    def amiga_key(self, code_name):
        handler = code('sys_amiga.c')
        handler = handler[handler.index('case IDCMP_MOUSEBUTTONS:'):]
        m = re.search(r'case %s:\s*Key_Event \((K_MOUSE\d), true\);' % code_name, handler)
        self.assertIsNotNone(m, code_name)
        up = re.search(r'case %s \+ IECODE_UP_PREFIX:\s*Key_Event \(%s, false\);' % (code_name, m.group(1)), handler)
        self.assertIsNotNone(up, code_name)
        return m.group(1)

    def test_left_and_right_buttons_through_the_amiga_keys(self):
        command = body(code('aw_dialwin.c'), 'static void pointer_command(void){')
        left, right = self.amiga_key('IECODE_LBUTTON'), self.amiga_key('IECODE_RBUTTON')
        self.assertEqual((left, right), ('K_MOUSE1', 'K_MOUSE3'))
        # each through pointer_button: at once while dbg menudelay is off (its line, then Key_Event, as before), else
        # through the delay's queue, which gives it by Key_Event too (DBG-MENUSPEED-75)
        for word, key, down in (('down', left, '1'), ('up', left, '0'), ('rdown', right, '1'), ('rup', right, '0')):
            m = re.search(r'if\(!Q_strcasecmp\(w,"%s"\)\)\{pointer_button\((K_MOUSE\d),(1|0),AW_SI_POINTER_\w+\);return;\}'
                          % word, command)
            self.assertIsNotNone(m, word)
            self.assertEqual((m.group(1), m.group(2)), (key, down), word)
        button = body(code('aw_dialwin.c'), 'static void pointer_button(int key,int down,int tag){')
        self.assertIn('if(AW_ScriptNow()){pointer_done(tag);Key_Event(key,down?true:false);return;}', button)
        self.assertIn('AW_ScriptButton(key,down,tag)', button)
        self.assertIn('rdown | rup', command)   # the usage line

    def test_the_inventory_menu_opens_on_the_right_button(self):
        ui = code('aw_worldui.c')
        self.assertIn('if(key==K_MOUSE3 || key==K_MOUSE2){', ui)   # the item menu over a row
        native = (ROOT / 'tests' / 'aga_inventory_ui_test.c').read_text(encoding='utf-8')
        self.assertIn('AW_WorldUIKey(K_MOUSE3,1);draw();assert(strstr(drawn,"Equip"));', native)

    def test_help_row_and_page_name_the_right_button(self):
        rows = [l for l in (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
                if l.startswith('INPUT|pointer|aw_pointer|')]
        self.assertEqual(len(rows), 1)
        self.assertIn('rdown / rup', rows[0])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg pointer` | - | move DX DY / to X Y / down / up / rdown / rup / where', page)


if __name__ == '__main__':
    unittest.main()
