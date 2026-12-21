# SPDX-License-Identifier: GPL-3.0-only
"""dbg barter sell: a sale to a merchant made by a script as a player makes it (DBG-BARTER-SELL-BY-SCRIPT-75; the
maintainer's rule of 18 December 2026 that the automated main quest plays as a player plays, MSQ-FULL-GAMEPLAY-NO-
SHORTCUTS-75; docs/FS-UAE-DEVELOPMENT.md "Selling by script").

The rules (engine/aga/src/aw_barter_rules.c AW_BarterSell) run natively in tests/aga_barter_test.c (test_barter_buy.py
RuleTests compiles and runs it): over a stand-in window with the Sell page's own rules, a sale at the price the page
offers moves the thing, the gold to the player and out of the merchant's gold, COUNT times; every refusal by kind
(not carried, more than carried, summoned, not bought here, worn, the merchant's gold short, an offer refused) moves
nothing and closes the page; a thing stolen from the merchant is taken back and the conversation ends; a sale that pays
another sum fails the word. The source checks below hold the glue in aw_dialwin.c to the same: the sale is the Sell
page's own trade() reached by the window's keys, and the two members the sale adds (why the page leaves a thing out,
whether a thing is stolen from the speaker) only read, in the order the page and the original ask. Since
BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75 a summoned thing and one the merchant does not buy are cells of the player's
grid: the word chooses the cell and presses Enter, the window refuses it, the word closes it and says why. Before this change
`dbg barter` had no sell word: this test fails there (no AW_BarterSell, no dispatch, no members).

Rule source: OpenMW 0.53 apps/openmw/mwgui/tradewindow.cpp 421-426 (the merchant's gold), 428-444 (stolen goods taken
back), 446-463 (the haggle), 465-479 (the gold moved and Item Gold Up); inventorywindow.cpp 304-321 (summoned, a kind
the merchant does not buy) and 383-414 (a worn thing is taken off as it is offered: BARTER-SELL-PAGE-HIDES-WORN-KIND-75,
the page's difference the word reports as it is)."""
import re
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
    return text[start:text.index('void AW_DialWindowInit(void){', start)]


class WiringTests(unittest.TestCase):
    def test_the_word_reaches_the_sale(self):
        part = glue()
        self.assertIn('else if(a.what==AW_BARTER_SELL)(void)AW_BarterSell(&w,a.item,a.count,a.offer,a.max);', part)
        self.assertIn('w.left_out=bw_left_out;w.stolen=bw_stolen;', part)
        header = code('aw_barter.h')
        self.assertIn('int AW_BarterSell(const aw_barter_window_t *w,const char *item,int count,int offer,int max);', header)
        self.assertIn('AW_BARTER_SELL}', header)
        rules = code('aw_barter_rules.c')
        self.assertIn('int AW_BarterSell(const aw_barter_window_t *w,const char *item,int count,int offer,int max){', rules)
        # the words the console takes: five at most (BARTER-UI-ICONS-62: the offer N or max), the sell form among them
        self.assertIn('at most five words: buy ITEM [COUNT] [offer N], sell ITEM [COUNT] [offer N | max], "\n'
                      '                    "status or close', part)

    def test_the_sale_is_the_pages_own_by_its_keys(self):
        part = glue()
        # the same keys as a purchase, the way a real key goes; nothing around them moves gold or items, takes a thing
        # back, takes a worn thing off or opens a window (BARTER-UI-ICONS-62: the Barter window's keys)
        self.assertIn('Key_Event(code,true);Key_Event(code,false);', part)
        for call in ('bw_offer(', 'bw_take(', 'bw_put(', 'AW_MwscriptTrade(', 'AW_ItemAdd(', 'AW_InventoryGive(', 'bw_open(',
                     'paid(', 'AW_MwscriptMerchantPaid(', 'AW_MwscriptConfiscate(', 'AW_InventoryUnequip(',
                     'AW_InventoryEquip(', 'AW_StateSet(', 'AW_ListBoxKey(', 'key('):
            self.assertNotRegex(part, r'(?<![A-Za-z_])' + re.escape(call), call)
        rules = code('aw_barter_rules.c')
        self.assertIn('int AW_BarterSell(const aw_barter_window_t *w,const char *item,int count,int offer,int max){\n'
                      '    return trade_word(w,1,item,count,offer,max);}', rules)
        sell = body(rules, 'static int trade_word(const aw_barter_window_t *w,int selling,const char *item,int count,int offer,'
                           'int max){')
        # the window's one member that changes anything is press (every other only reads: aw_barter.h); the sale is the
        # thing's cell, Enter (and the count box), then the window's Offer
        self.assertIn('w->press(w->ctx,AW_BARTER_KEY_ENTER);', body(rules, 'static int put_in_offer('))
        self.assertIn('w->press(w->ctx,AW_BARTER_KEY_OFFER);', sell)
        # a sale is counted only when the window paid what it offered: the things out, the gold in, the merchant's out
        self.assertIn('selling?c2==c0-count && g2-g0==total && m0-m2==total', sell)
        # whether the thing is stolen is read before the Offer: the window takes such a thing back and ends the talk
        self.assertLess(sell.index('w->stolen(w->ctx,first.id)'), sell.index('w->press(w->ctx,AW_BARTER_KEY_OFFER);'))

    def test_the_sell_page_trade_keeps_the_originals_order_and_sound(self):
        trade = body(code('aw_dialwin.c'), 'static void bw_offer(void){')
        order = ['AW_MwscriptMerchantGold(speaker_record,speaker_reference)<balance',             # sBarterDialog2
                 'AW_MwscriptStolenFrom(speaker_record,speaker_reference,it->id)',                 # sNotifyMessage49
                 'answer=AW_DialHaggleBalance(',                                                    # the haggle
                 'AW_MwscriptTrade(speaker_record,speaker_reference,&ware,s==AW_BW_MERCHANT,0)',   # the things moved
                 'AW_MwscriptMerchantPaid(speaker_record,speaker_reference,-balance)',              # the gold moved
                 'aw_worldui_sound("Item Gold Up")']                                                # its sound
        at = [trade.index(s) for s in order]
        self.assertEqual(at, sorted(at))
        self.assertIn('"I cannot afford this transaction."', code('aw_dialwin.c'))
        self.assertIn('bw_tell(bw_word(BWT_MERCHANT_CANNOT))', trade)
        self.assertIn('const char *form=bw_word(BWT_MINE)', trade)

    def test_why_the_page_leaves_a_thing_out_is_read_as_the_page_decides(self):
        left = body(code('aw_dialwin.c'), 'static int bw_left_out(void *ctx,const char *item,aw_barter_ware_t *w){')
        # BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: a summoned thing, gold and a kind the merchant does not buy are
        # cells of the player's grid the window refuses when chosen (OpenMW 0.53 inventorywindow.cpp 173 and 304-322),
        # so they are no reason to leave a thing out any more: only not carried, or the grid's own (another reason)
        self.assertIn('return AW_BARTER_OUT_NOT_CARRIED;', left)
        self.assertIn('return AW_BARTER_OUT_OTHER;', left)
        for gone in ('AW_InventoryBoundLine(', 'trades(', 'AW_BARTER_OUT_SUMMONED', 'AW_BARTER_OUT_NOT_BOUGHT', '"gold_001"'):
            self.assertNotIn(gone, left)
        # BARTER-SELL-PAGE-HIDES-WORN-KIND-75: a worn copy is a cell of the page (OpenMW 0.53 tradeitemmodel.cpp 197-203
        # hides only the merchant's worn things), so it is no reason any more
        self.assertNotIn('AW_InventoryEquipped', left)
        self.assertNotIn('AW_BARTER_OUT_EQUIPPED', code('aw_barter.h'))
        # the window's own: the player's grid (bw_fill) lists them, refused in the original's order (summoned first)
        page = body(code('aw_dialwin.c'), 'static int bw_fill(int side,')
        for rule in ('AW_BarterWinBuys(services,kind,tmp[i].enchanted,never)', 'AW_WERE_ROBE_ID(tmp[i].id)',
                     'it->refused=AW_InventoryBoundLine(tmp[i].id)?AW_BW_REFUSE_SUMMONED:!buys?AW_BW_REFUSE_NOT_BOUGHT:'):
            self.assertIn(rule, page)
        wares = body(code('aw_mwhost.c'), 'int AW_MwscriptPlayerWares(aw_dial_ware_t *out,int max){')
        self.assertNotIn('AW_InventoryEquipped(&aw_state,v->id)', wares)
        self.assertIn('worn=AW_InventoryWornCopies(&aw_state,v->id,&wear,&stack);', wares)
        self.assertIn('"gold_001"', wares)   # the list's other callers keep the gold out; the window adds it
        self.assertIn('bw_gold_ware(&tmp[n])', page)

    def test_a_refused_cell_is_pressed_as_the_player_presses_it(self):
        # BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: the word chooses the cell and presses Enter; the window refuses it
        # (no count box, nothing in the offer), then the word closes the window and says why; asked before the count
        rules = code('aw_barter_rules.c')
        sell = body(rules, 'static int trade_word(const aw_barter_window_t *w,int selling,const char *item,int count,int offer,'
                           'int max){')
        self.assertIn('if(selling && first.refused)return refused_cell(w,r,k,&first,who,ref);', sell)
        self.assertLess(sell.index('refused_cell('), sell.index('if(first.count<count){'))
        cell = body(rules, 'static int refused_cell(')
        order = ['select_row(w,r,why,sizeof(why))', 'w->press(w->ctx,AW_BARTER_KEY_ENTER);', 'w->count_box(w->ctx)',
                 'y.in_offer>0', 'close_page(w,why,sizeof(why))', '"barter: sell: REFUSED: %s; the Barter page closed"']
        at = [cell.index(s) for s in order]
        self.assertEqual(at, sorted(at))
        self.assertNotIn('AW_BARTER_KEY_OFFER', cell)
        header = code('aw_barter.h')
        self.assertIn('int count,asked,in_offer,worn,refused;} aw_barter_ware_t;', header)
        stolen = body(code('aw_dialwin.c'), 'static int bw_stolen(void *ctx,const char *id){')
        self.assertIn('AW_MwscriptStolenFrom(speaker_record,speaker_reference,id)', stolen)

    def test_the_refusals_name_the_games_lines(self):
        rules = code('aw_barter_rules.c')
        for kind, line in (('summoned', 'sBarterDialog9'), ('not bought here', 'sBarterDialog4'),
                           ('merchant cannot pay', 'sBarterDialog2'), ('stolen goods', 'sNotifyMessage49')):
            self.assertRegex(rules, re.escape(kind) + r':[^"]*"[^;]*' + re.escape(line), kind)
        # BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the window's own worn refusal went with the worn cell (the original takes a
        # worn thing off as it is offered)
        self.assertNotIn('"equipped: ', rules)

    def test_the_catalogue_row_the_help_and_the_page(self):
        import console_commands_doc as doc
        rows = [r for r in doc.entries(doc.CATALOGUE.read_text(encoding='utf-8')) if r[1] == 'barter']
        self.assertEqual(len(rows), 1)
        help_text = rows[0][3]
        for word in ('sell ITEM [COUNT]', 'buy ITEM [COUNT]', "the merchant's or player's grid", 'Service Refusal',
                     'done:', 'REFUSED:', 'FAILED:'):
            self.assertIn(word, help_text)
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('[status / buy ITEM [COUNT] [offer N] / sell ITEM [COUNT] [offer N or max] / close]', page)

    def test_the_lines_scripts_wait_for_are_documented(self):
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        self.assertIn('### Selling by script', dev)
        self.assertIn('  - [Selling by script](#selling-by-script)', dev)
        for line in ('dbg barter sell ', 'barter: sell: done: ', 'barter: sell: REFUSED: merchant cannot pay: ',
                     'barter: sell: REFUSED: not bought here: ',
                     'barter: sell: REFUSED: stolen goods: ', 'BARTER-SELL-PAGE-HIDES-WORN-KIND-75'):
            self.assertIn(line, dev)
        cost = (ROOT / 'docs' / 'performance' / 'DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('| Selling by script ([Selling by script](../FS-UAE-DEVELOPMENT.md#selling-by-script)) | '
                      '`dbg barter sell` |', cost)

    def test_the_documented_lines_are_the_words_own(self):
        # every example line in "Selling by script" has the form the rules print (the numbers an example's)
        dev = (ROOT / 'docs' / 'FS-UAE-DEVELOPMENT.md').read_text(encoding='utf-8')
        part = dev[dev.index('### Selling by script'):]
        part = part[:part.index('\n### ')]
        lines = [l for l in part.splitlines() if l.startswith('barter: sell: ')]
        self.assertGreaterEqual(len(lines), 6)
        rules = code('aw_barter_rules.c')
        # the C formats joined across their string pieces, each %... a wildcard
        formats = [re.sub(r'"\s*\n\s*"', '', m) for m in re.findall(r'"(barter: sell: (?:[^"\\]|\\.|"\s*\n\s*")*)"', rules)]
        formats += [re.sub(r'"\s*\n\s*"', '', m) for m in re.findall(r'"((?:not carried|summoned|not bought here|equipped|'
                                                                     r'not offered|merchant cannot pay|offer refused): '
                                                                     r'(?:[^"\\]|\\.|"\s*\n\s*")*)"', rules)]

        def pattern(fmt):
            out, i = '', 0
            for m in re.finditer(r'%(?:\.\d+)?l?[sdu]|\\"|\\n', fmt):
                out += re.escape(fmt[i:m.start()])
                token = m.group(0)
                out += '"' if token == '\\"' else '' if token == '\\n' else '.+?'
                i = m.end()
            return out + re.escape(fmt[i:])
        generic = 'barter: sell: REFUSED: %s'   # the refusal's frame: its kind's own words go in its %s
        whole = [re.compile('^' + pattern(f) + '$') for f in formats
                 if f.startswith('barter: sell: ') and not f.startswith(generic)]
        framed = [re.compile('^' + pattern(f) + '$') for f in formats if f.startswith(generic)]
        parts = [re.compile(pattern(f)) for f in formats if not f.startswith('barter: sell: ')]
        # six kinds' own words (the "equipped" kind went with BARTER-SELL-PAGE-HIDES-WORN-KIND-75)
        self.assertTrue(whole and framed and len(parts) >= 6)
        for line in lines:
            ok = any(p.match(line) for p in whole) or (any(p.match(line) for p in framed) and
                                                       any(p.search(line) for p in parts))
            self.assertTrue(ok, line)

    def test_the_word_is_no_shortcut(self):
        import macro_library as ml
        found = ml.line_shortcuts(['dbg barter sell ingred_diamond_01 2', 'dbg barter sell "iron dagger"'])
        self.assertEqual(found, [set(), set()])


if __name__ == '__main__':
    unittest.main()
