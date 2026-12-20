# SPDX-License-Identifier: GPL-3.0-only
"""dbg barter: a purchase from a merchant made by a script as a player makes it (DBG-BARTER-BUY-BY-SCRIPT-75; the
maintainer's rule of 18 December 2026 that the automated main quest plays as a player plays, MSQ-FULL-GAMEPLAY-NO-
SHORTCUTS-75; docs/FS-UAE-DEVELOPMENT.md "Buying by script").

The rules (engine/aga/src/aw_barter_rules.c) run natively in tests/aga_barter_test.c over a stand-in window that keeps
the conversation's own rules: the Barter row with its Service Refusal, the Buy page's rows, the trade at the price Enter
offers (refused when the gold is short or the haggle refuses), the Back row. The word reaches that window only by its
keys, so the purchase is the page's own: the stand-in checks a purchase at the page's price takes the gold and gives the
item, COUNT times, each refusal by kind with nothing moved, and that a window or a trade that does something else fails
the word. The source checks below hold the glue in aw_dialwin.c to the same: its keys go through Key_Event, the way a
real key goes, and it calls nothing that moves gold or items itself. Before this change there was no such word: the
three main quest rungs that needed a book or a kit bought had them given (give-items); this test fails there (the
rules, the command and the catalogue row do not exist).

Rule source: OpenMW 0.53 apps/openmw/mwgui/tradewindow.cpp 412-424 (the gold checks), 446-457 (the haggle), 473-479
(the gold moved), dialogue.cpp (the Barter entry and its Service Refusal)."""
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


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def body(text, start):
    """The function that starts with START, to its closing brace at column 0."""
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


def glue():
    """aw_dialwin.c's dbg barter part: from its first window function to the command's end."""
    text = code('aw_dialwin.c')
    start = text.index('static int bw_page(void *ctx){')
    end = text.index('void AW_DialWindowInit(void){', start)
    return text[start:end]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class RuleTests(unittest.TestCase):
    def test_a_purchase_at_the_pages_price_and_every_refusal(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_barter_test.c', [SRC / 'aw_barter_rules.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])


class WiringTests(unittest.TestCase):
    def test_the_command_is_registered_and_built(self):
        win = code('aw_dialwin.c')
        self.assertIn('#include "aw_barter.h"', win)
        self.assertIn('Cmd_AddCommand("aw_barter",barter_command);', win)
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_barter_rules.c aw_dialwin.c', make)

    def test_the_window_is_worked_by_its_keys_only(self):
        part = glue()
        # the keys go the way a real key goes: keys.c, the world windows' route, the window's own key() (BARTER-UI-ICONS-62:
        # the Barter window's own keys: its arrows, End, Esc, O for Offer and the count box's digits)
        self.assertIn('Key_Event(code,true);Key_Event(code,false);', part)
        self.assertIn("static const int codes[]={0,K_HOME,K_DOWNARROW,K_ENTER,K_TAB,K_RIGHTARROW,K_LEFTARROW,K_END,K_ESCAPE,'o',"
                      "'m'};", part)
        self.assertIn("if(which>=AW_BARTER_KEY_DIGIT && which<=AW_BARTER_KEY_LAST)code='0'+(which-AW_BARTER_KEY_DIGIT);",
                      part)
        # nothing that moves gold or items, opens a window or chooses a thing is called around them
        for call in ('bw_offer(', 'bw_take(', 'bw_put(', 'bw_open(', 'AW_MwscriptTrade(', 'AW_ItemAdd(', 'AW_InventoryGive(',
                     'ask(', 'AW_MwscriptMerchantPaid(', 'paid(', 'AW_ListBoxKey(', 'AW_ListBoxClick(', 'key(',
                     'AW_BarterWinKey('):
            self.assertNotRegex(part, r'(?<![A-Za-z_])' + re.escape(call), call)
        # the player's gold is only read (a delta of 0)
        self.assertEqual(re.findall(r'AW_MwscriptPlayerGold\(([^)]*)\)', part), ['0'])
        # and the window refuses the keys while a Choice, the console or a box holds them
        self.assertIn('if(key_dest!=key_menu)return "the console or another window is over the conversation', part)
        self.assertIn('if(choice_count)return "a Choice is open in the conversation', part)
        self.assertIn('if(AW_MsgBoxActive())return', part)

    def test_the_price_read_is_the_windows(self):
        # BARTER-UI-ICONS-62: a thing's price is the window's own for one, the offer the window's balance (its Offer
        # haggles exactly that), and the rows are the grid's cells in the window's order
        part = glue()
        self.assertIn('w->count=it->count;w->asked=it->price;w->in_offer=it->offered;', part)
        self.assertIn('static long bw_balance(void *ctx){(void)ctx;return bw_on()?(long)bview->balance:0L;}', part)
        self.assertIn('it=&bitem[s][bwin->shown[s][k]];', part)
        self.assertIn('static int bw_columns(void *ctx){(void)ctx;return bw_on()?AW_BW_COLUMNS:1;}', part)
        trade = code('aw_dialwin.c')
        trade = trade[trade.index('static void bw_offer(void){'):]
        self.assertIn('mo=bview->merchant_offer;balance=bview->balance;', trade[:trade.index('\n}')])

    def test_the_catalogue_row_and_the_help(self):
        import console_commands_doc as doc
        rows = doc.entries(doc.CATALOGUE.read_text(encoding='utf-8'))
        barter = [r for r in rows if r[1] == 'barter']
        self.assertEqual(len(barter), 1)
        group, words, handler, help_text = barter[0]
        self.assertEqual((group, handler), ('PLAYTESTING', 'aw_barter'))
        for word in ('status', 'buy ITEM [COUNT]', 'close', 'Service Refusal', 'done:', 'REFUSED:', 'FAILED:'):
            self.assertIn(word, help_text)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('`dbg barter`', page)

    def test_the_lines_scripts_wait_for_are_documented(self):
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### Buying by script', dev)
        for line in ('barter: buy: done: ', 'barter: buy: REFUSED: not enough gold: ', 'dbg barter buy '):
            self.assertIn(line, dev)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('| Buying by script ([Buying by script](../FS-UAE-DEVELOPMENT.md#buying-by-script)) | `dbg barter`',
                      cost)

    def test_the_word_is_no_shortcut(self):
        # a purchase through the page is played: the macro checker finds no shortcut in it, while a given item is one
        import macro_library as ml
        found = ml.line_shortcuts(['dbg barter buy bk_progressoftruth', 'dbg barter buy p_restore_health_s 10',
                                   'dbg barter status', 'dbg barter close', 'player->additem bk_progressoftruth 1'])
        self.assertEqual(found[:4], [set(), set(), set(), set()])
        self.assertEqual(found[4], {'give-items'})

    def test_inventory_use_and_dbg_consume_are_one_shortcut(self):
        # CONSUME-SHORTCUT-INCONSISTENT-75: both call the inventory window's Use hook (aw_alchemy.c use_item, as
        # aw_worldui_use) without the window, so neither asks what opening it asks (aw_worldui.c AW_InventoryOpen: the
        # Inventory window allowed, the player's controls, alive, not a werewolf); the game has no other way to use a
        # carried thing (no quick keys): both are the consume shortcut. Before, aw_inventory use was none.
        import macro_library as ml
        found = ml.line_shortcuts(['aw_inventory use "p_levitation_q"', 'dbg consume p_restore_agility_s',
                                   'aw_inventory equip "silver war axe"', 'aw_inventory alchemy status'])
        self.assertEqual(found, [{'consume'}, {'consume'}, {'console-equip'}, set()])
        self.assertIn('consume', ml.BYPASSES)
        opened = body(code('aw_worldui.c'), 'void AW_InventoryOpen(void){')
        for refusal in ('!AW_StoryInventoryAllowed()', '!AW_ControlAllowed(AW_CONTROL_PLAYER)', 'werewolf_now()'):
            self.assertIn(refusal, opened)
        alchemy = code('aw_alchemy.c')
        self.assertIn('aw_worldui_use=use_item;', alchemy)
        for word in (body(alchemy, 'static void consume_command(void){'), body(alchemy, 'static int command(void){')):
            for refusal in ('AW_StoryInventoryAllowed', 'AW_ControlAllowed', 'werewolf'):
                self.assertNotIn(refusal, word)
        self.assertIn('dbg consume: OK (kind: the consume shortcut: the inventory window\'s Use without the window)',
                      alchemy)


if __name__ == '__main__':
    unittest.main()
