# SPDX-License-Identifier: GPL-3.0-only
"""dbg inventory use, dbg inventory equip and dbg magic select: a carried thing used or put on, and a scroll or a spell
selected to cast, by a script as a player does it, through the game's own windows opened with their own keys
(DBG-WINDOW-KEYS-75; CONSUME-SHORTCUT-INCONSISTENT-75, where dbg consume and aw_inventory use were ruled the consume
shortcut because each calls the window's Use without the window; docs/FS-UAE-DEVELOPMENT.md "Using, equipping and
selecting by script").

The rules (engine/aga/src/aw_winkeys_rules.c) run natively three ways: over stand-in windows (tests/aga_winkeys_test.c:
every refusal and failure by kind), over the inventory window's own code (tests/aga_inventory_ui_test.c, aw_worldui.c:
a potion drunk and a ring put on with the window's keys, the reasons a shut window gives) and over the Magic window's
(tests/aga_statswin_test.c, aw_statswin.c). The source checks below hold the engine's glue (aw_winkeys.c) to pressing
keys only: the opening key through Key_Event, its binding's command run as the key put it in the command buffer, every
other key through Key_Event; it calls nothing that uses, equips or selects. The macro checker finds no shortcut in the
words (dbg consume, aw_inventory use and aw_inventory equip stay ones), and the quest verdict's use stage reads their
done lines as played. Before this change none of it existed: the rules, the command, the catalogue rows, the windows'
accessors and the use stage were missing; these tests fail there."""
import os
import re
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))

import quest_ladder as ql  # noqa: E402


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, start):
    """The function that starts with START, to its closing brace at column 0."""
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


def joined(text):
    """C source with its string literals joined across their lines."""
    return re.sub(r'"\s*\n\s*"', '', text)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class RuleTests(unittest.TestCase):
    def test_the_words_over_stand_in_windows(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_winkeys_test.c', [SRC / 'aw_winkeys_rules.c'],
                                               cflags=['-Wall', '-Wextra', '-Wno-unused-parameter', '-fsanitize=undefined',
                                                       '-fno-sanitize-recover=all'])


class WiringTests(unittest.TestCase):
    def test_the_command_is_registered_built_and_routed(self):
        self.assertIn('void AW_WinKeysInit(void){Cmd_AddCommand("aw_winkeys",winkeys_command);}', code('aw_winkeys.c'))
        self.assertIn('AW_DialWindowInit();AW_WinKeysInit();', code('aw_debug.c'))
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_winkeys_rules.c aw_winkeys.c', make)
        # dbg inventory use ITEM -> aw_winkeys use ITEM: the route keeps the word after the window's
        self.assertIn('(!strcmp(r->command,"aw_winkeys") && strchr(r->words,\' \')) ||', code('aw_console.c'))
        rows = [l.split('|') for l in (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
                if '|aw_winkeys|' in l]
        self.assertEqual(sorted(r[1] for r in rows), ['exitmenu', 'inventory equip', 'inventory repair', 'inventory use',
                                                      'magic select', 'menu pick', 'menurows', 'sendkey',
                                                      'sendkeycombo', 'sendkeys', 'sendmouse'])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        for words in ('dbg inventory use', 'dbg inventory equip', 'dbg magic select', 'dbg inventory repair',
                      'dbg exitmenu', 'dbg menu pick', 'dbg menurows'):
            self.assertIn('| `%s` | - |' % words, page)

    def test_the_menus_words_are_handed_to_the_menu(self):
        """DBG-NEWGAME-MAINMENU-ALIASES-77: dbg menu pick LABEL -> aw_winkeys pick LABEL (the row of two words keeps its
        second, the label quoted again when it has a space); dbg exitmenu and dbg menurows, rows of one word, keep it
        (aw_winkeys exitmenu, aw_winkeys menurows); the window keys command hands the three to the menu (aw_menu.c),
        which presses its own keys through the scripted input (dbg menudelay's pace) with a tag of its own."""
        console = code('aw_console.c')
        self.assertIn('if(!strcmp(r->command,"aw_winkeys") && !strchr(r->words,\' \')){', console)
        glue = code('aw_winkeys.c')
        self.assertIn('if(Cmd_Argc()>1 && (!strcmp(Cmd_Argv(1),"menurows") || !strcmp(Cmd_Argv(1),"pick") || '
                      '!strcmp(Cmd_Argv(1),"exitmenu"))){\n        menu_words();return;}', glue)
        self.assertIn('AW_MenuScriptWords(what,label);', body(glue, 'static void menu_words(void){'))
        menu = code('aw_menu.c')
        self.assertIn('r=AW_ScriptKey(key,0,AW_SI_MENU);', menu)
        self.assertIn('AW_ScriptOnDone(AW_SI_MENU,menu_script_given);', menu)
        self.assertIn('AW_SI_MENU,AW_SI_TAGS};', code('aw_menudelay.h'))
        self.assertIn('void AW_MenuScriptWords(const char *what,const char *label);', code('quakedef.h'))

    def test_the_glue_presses_keys_and_does_nothing_itself(self):
        glue = code('aw_winkeys.c')
        # every key goes through Key_Event, the way a real key goes
        self.assertIn('static void key(int k){Key_Event(k,true);Key_Event(k,false);}', glue)
        opening = body(glue, 'static int press_open(int k){')
        self.assertIn('Key_Event(k,true);Key_Event(k,false);', opening)
        # the command run is exactly what the key put at the buffer's end (its binding and a line end), taken off it
        self.assertIn('memcmp(cmd_text.data+before,keybindings[k],(size_t)n)', opening)
        self.assertIn("cmd_text.data[before+n]!='\\n'", opening)
        self.assertIn('cmd_text.cursize=before;', opening)
        self.assertIn('Cmd_ExecuteString(line,src_command);', opening)
        self.assertIn('bound_key(command)', glue)
        self.assertIn('command=magic?"aw_magicmenu":"aw_inventory";', glue)
        # nothing used, equipped, selected, opened or given by the glue itself (its code, the comments left out)
        bare = re.sub(r'/\*.*?\*/', '', glue, flags=re.S)
        for call in ('inventory_action', 'AW_InventoryEquip', 'AW_InventoryUnequip', 'aw_worldui_use', 'AW_ItemAdd',
                     'aw_magic_select', 'AW_MagicMenuOpen', 'AW_InventoryOpen', 'AW_StateSet', 'aw_inventory_use'):
            self.assertIsNone(re.search(r'\b%s\s*\(' % call, bare), call)
        rules = code('aw_winkeys_rules.c')
        self.assertNotIn('#include "quakedef.h"', rules)   # the rules alone, host-tested

    def test_the_opening_asks_what_it_asked_and_says_why_it_stayed_shut(self):
        ui = code('aw_worldui.c')
        opened = body(ui, 'void AW_InventoryOpen(void){')
        # the opening's checks are unchanged; the reason is noted before them
        self.assertIn('inventory_asks++;inventory_shut=inventory_shut_check();', opened)
        # the inventory is a player panel: the linked Arena keeps it open (MULTIPLAYER-ARENA-DUEL-76)
        self.assertIn('if(!allowed_in_play(1) || !AW_StoryInventoryAllowed() || !AW_ControlAllowed(AW_CONTROL_PLAYER) ||\n'
                      '       svs.clients[0].edict->v.health<=0 || werewolf_now())return;', opened)
        check = body(ui, 'static const char *inventory_shut_check(void){')
        for needle in ('allowed_in_play(1)', 'AW_StoryInventoryAllowed()', 'AW_ControlAllowed(AW_CONTROL_PLAYER)',
                       'werewolf_now()'):
            self.assertIn(needle, check)
        menu = body(ui, 'int AW_WorldUIOpenMenuPanel(')
        self.assertIn('menu_asks++;menu_shut=menu_shut_check(menu);', menu)
        self.assertIn('if(!draw || !key || !menu_allowed(menu))return 0;', menu)
        # the accessors read the window, never change it
        for name in ('AW_InventoryWindowRows', 'AW_InventoryWindowRow', 'AW_InventoryWindowKind', 'AW_InventoryWindowBox',
                     'AW_InventoryWindowNotice', 'AW_InventoryWindowUseKey'):
            self.assertIn(name + '(', ui)
        kind = body(ui, 'int AW_InventoryWindowKind(void){')
        self.assertIn('switch(inventory_primary(it)){', kind)   # the use key's own choice of action
        stats = code('aw_statswin.c')
        for name in ('AW_MagicWindowRows', 'AW_MagicWindowRow', 'AW_MagicWindowCursor', 'AW_MagicWindowSelected',
                     'AW_MagicWindowCastable'):
            self.assertIn('int %s(' % name, stats)

    def test_the_docs_name_the_words(self):
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### Using, equipping and selecting by script', dev)
        self.assertIn('- [Using, equipping and selecting by script](#using-equipping-and-selecting-by-script)', dev)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg inventory use`, `dbg inventory equip`, `dbg magic select` |', cost)


class CheckerTests(unittest.TestCase):
    def test_the_words_are_no_shortcut_and_the_shortcuts_stay(self):
        import macro_library as ml
        found = ml.line_shortcuts(['dbg inventory use p_restore_agility_s', 'dbg inventory use p_levitation_q 2',
                                   'dbg inventory equip "chitin cuirass"', 'dbg magic select sc_ondusisunhinging',
                                   'aw_winkeys use bread', 'dbg ready magic',
                                   'dbg consume p_restore_agility_s', 'aw_inventory use "p_levitation_q"',
                                   'aw_inventory equip "silver war axe"', 'dbg cast now'])
        self.assertEqual(found[:6], [set()] * 6)
        self.assertEqual(found[6:], [{'consume'}, {'consume'}, {'console-equip'}, {'force-cast'}])


NAME = 'quests/test/drink_the_agility'
START = {'id': 'start', 'kind': 'start', 'lines': (), 'state': (), 'master': 'a save with the potions carried'}
USE = {'id': 'agility', 'kind': 'use', 'item': 'p_restore_agility_s',
       'master': 'ALCH p_restore_agility_s, Restore Agility, carried'}
# the lines as the rules print them (tests/aga_winkeys_test.c and tests/aga_inventory_ui_test.c check the same text)
DRANK = ('inventory: use: done: 1 p_restore_agility_s ("Restore Agility") with the inventory window\'s own keys (row 4 of '
         '12, All; E), carried 5 -> 4; the window said "Drank Restore Agility"; the inventory window closed')
WORN = ('inventory: equip: done: 1 chitin_cuirass ("Chitin Cuirass") with the inventory window\'s own keys (row 2 of 12, '
        'All; E), worn 0 -> 1; the window said "Equipped Chitin Cuirass"; the inventory window closed')
# DBG-INVENTORY-USE-SCROLL-75: a scroll cast by the window's own Use, and the cast's refusal
CAST = ('inventory: use: done: 1 sc_ondusisunhinging ("Ondusi\'s Unhinging") with the inventory window\'s own keys (row 9 '
        'of 12, All; E), carried 1 -> 0; the scroll was cast; the inventory window closed')
NOT_CAST = ('inventory: use: REFUSED: not cast: sc_ondusisunhinging ("Ondusi\'s Unhinging"): the player is paralysed (the '
            'use key E), carried 1 -> 1; the inventory window closed')
SHUT = ('inventory: use: REFUSED: window shut: the inventory key (I) opened nothing: the player is a werewolf (the '
        'inventory stays shut)')
CHOSEN = ('magic: select: done: sc_ondusisunhinging ("Ondusi\'s Unhinging"), a magic item, with the Magic window\'s own '
          'keys (row 9 of 9; Enter); the window says "Ondusi\'s Unhinging: cast once, 1 carried"; the Magic window closed')


def log(steps):
    """A run's console log: STEPS [(text, state, [output lines])], each step's output before its completion line."""
    out = ['dbgscript %s.awdbg started: %d steps from awdbg/%s.awdbg' % (NAME, len(steps), NAME)]
    for k, (text, state, said) in enumerate(steps, 1):
        out += said
        out.append('batch q step %d/%d %s in 0.1 s: %s' % (k, len(steps), state, text))
    failed = [s for s in steps if s[1] != 'completed']
    out.append('dbgscript %s.awdbg done: %s %d steps' % (NAME, 'failed' if failed else 'completed', len(steps)))
    return out


def drunk(said=None, wait_state='completed', extra=()):
    return [('echo ladder start: the potions carried', 'completed', []),
            ('echo ladder agility: a Restore Agility potion drunk with the inventory window', 'completed', []),
            ('dbg inventory use p_restore_agility_s', 'completed', [DRANK] if said is None else said),
            ('waitfor line "inventory: use: done: 1 p_restore_agility_s " timeout 10', wait_state, []),
            *extra]


def verdict(steps, second=USE):
    run = ql.read_run(log(steps), NAME)
    quest = {'title': 'a Restore Agility potion drunk', 'stages': (START, second)}
    return ql.Verdict(quest, run).judge()


class LadderTests(unittest.TestCase):
    def test_a_use_with_the_window_is_played(self):
        v = verdict(drunk())
        self.assertEqual(v.result(), 'PASS', v.lines())
        self.assertEqual(v.uses, [('agility', 'use 1 p_restore_agility_s')])
        self.assertIn('; items used played: agility (use 1 p_restore_agility_s)', v.result_line())
        self.assertNotIn('debug interventions', v.result_line())
        self.assertEqual(v.as_json()['uses'], [{'stage': 'agility', 'used': 'use 1 p_restore_agility_s'}])

    def test_an_equip_with_the_window_is_played(self):
        spec = dict(USE, how='equip', item='chitin_cuirass')
        steps = drunk(said=[WORN])
        steps[2] = ('dbg inventory equip chitin_cuirass', 'completed', [WORN])
        steps[3] = ('waitfor line "inventory: equip: done: 1 chitin_cuirass " timeout 10', 'completed', [])
        v = verdict(steps, spec)
        self.assertEqual(v.result(), 'PASS', v.lines())
        self.assertEqual(v.uses, [('agility', 'equip 1 chitin_cuirass')])

    def test_a_scroll_used_with_the_window_is_played(self):
        spec = dict(USE, item='sc_ondusisunhinging')
        steps = drunk(said=[CAST])
        steps[2] = ('dbg inventory use sc_ondusisunhinging', 'completed', [CAST])
        steps[3] = ('waitfor line "inventory: use: done: 1 sc_ondusisunhinging " timeout 10', 'completed', [])
        v = verdict(steps, spec)
        self.assertEqual(v.result(), 'PASS', v.lines())
        self.assertEqual(v.uses, [('agility', 'use 1 sc_ondusisunhinging')])
        steps[2] = ('dbg inventory use sc_ondusisunhinging', 'completed', [NOT_CAST])
        steps[3] = ('waitfor line "inventory: use: done: 1 sc_ondusisunhinging " timeout 10', 'failed', [])
        v = verdict(steps, spec)
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('not cast: sc_ondusisunhinging', v.result_line())

    def test_the_scrolls_word_reads_the_players_own_cast(self):
        # the word presses the key; the cast's own function answers, each refusal named before it is asked, "" once cast
        cast = body(code('aw_cast.c'), 'static int inventory_cast(const aw_inventory_item_t *it){')
        for why, asked in (('scroll_answer="magic is off (', 'if(!AW_ControlAllowed(AW_CONTROL_PLAYER|AW_CONTROL_MAGIC))'),
                           ('scroll_answer="the player is paralysed";', 'AW_EFFECT_PARALYZE)>0'),
                           ('scroll_answer="a cast is still under way";', 'if(sv.time<lock_until || pending)return 0;'),
                           ('scroll_answer="its magic has no effect in this build";', 'return use_item(it);')):
            self.assertLess(cast.index(why), cast.index(asked))
            self.assertNotIn('return', cast[cast.index(why):cast.index(asked)].replace('return 0;}', ''))
        self.assertIn('item_uses++;scroll_answer="";', body(code('aw_cast.c'), 'static int use_item('))
        self.assertIn('return AW_CastScrollAnswer();', code('aw_winkeys.c'))
        rules = joined(code('aw_winkeys_rules.c'))
        self.assertIn('carried %ld -> %ld; the scroll was cast; the inventory window closed"', rules)

    def test_dbg_consume_in_the_stage_stays_an_intervention(self):
        v = verdict(drunk(extra=[('dbg consume p_restore_agility_s', 'completed',
                                  ['dbg consume: OK (kind: the consume shortcut: the inventory window\'s Use without '
                                   'the window)'])]))
        self.assertEqual(v.result(), 'INTERVENED')
        self.assertIn('stage agility by consume', v.result_line())

    def test_a_shut_window_fails_the_stage_with_its_reason(self):
        v = verdict(drunk(said=[SHUT], wait_state='failed'))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('step failed: waitfor line "inventory: use: done: 1 p_restore_agility_s " timeout 10',
                      v.result_line())
        self.assertIn('; inventory: use: REFUSED: window shut: the inventory key (I) opened nothing: the player is a '
                      'werewolf', v.result_line())

    def test_the_done_line_must_be_there_and_add_up(self):
        v = verdict(drunk(said=[]))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('use p_restore_agility_s: 0 of 1 with the inventory window\'s own keys', v.result_line())
        v = verdict(drunk(said=[DRANK.replace('carried 5 -> 4', 'carried 5 -> 5')]))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('the use\'s sums do not hold', v.result_line())
        v = verdict(drunk(), dict(USE, count=2))   # one of two
        self.assertEqual(v.result(), 'FAIL')

    def test_a_cast_stage_names_the_magic_windows_selection(self):
        self.assertTrue(ql.SELECT_DONE.match(CHOSEN))
        self.assertEqual(ql.SELECT_DONE.match(CHOSEN).group('id'), 'sc_ondusisunhinging')

    def test_the_lines_are_the_words_own(self):
        rules = joined(code('aw_winkeys_rules.c'))
        self.assertIn('"%s: done: %d %s (\\"%s\\") with the inventory window\'s own keys (row %d of %d, All; %s), carried '
                      '%ld -> %ld; the window said \\"%s\\"; the inventory window closed"', rules)
        self.assertIn('"%s: done: 1 %s (\\"%s\\") with the inventory window\'s own keys (row %d of %d, All; %s), worn '
                      '%ld -> %ld; the window said \\"%s\\"; the inventory window closed"', rules)
        self.assertIn('"%s: done: %s (\\"%s\\"), %s, with the Magic window\'s own keys (row %d of %d; Enter); the window '
                      'says \\"%s\\"; the Magic window closed"', rules)
        for line in (DRANK, WORN, CAST):
            self.assertTrue(ql.USE_DONE.match(line), line)
        self.assertTrue(ql.WINDOW_FAILED.match(SHUT) and ql.WINDOW_FAILED.match(NOT_CAST))
        self.assertTrue(ql.WINDOW_FAILED.match('magic: select: FAILED: the Magic window is not open'))
        self.assertTrue(ql.WINDOW_FAILED.match('winkeys: FAILED: at most three words'))


if __name__ == '__main__':
    unittest.main()
