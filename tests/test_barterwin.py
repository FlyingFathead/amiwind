# SPDX-License-Identifier: GPL-3.0-only
"""BARTER-UI-ICONS-62: the Barter window (engine/aga/src/aw_barterwin.c, docs/BARTER_WINDOW.md), the trade window of the
original as OpenMW 0.53 recreates it (mwgui/tradewindow.cpp, files/data/mygui/openmw_trade_window.layout,
sortfilteritemmodel.cpp): its own screen titled "Barter: <name>", the All / Weapons / Apparel / Magic / Misc tabs along
the top, the merchant's things and the player's in two grids of 32 x 32 pictures, the offer under them (the total's word,
the offer, Your Gold, Seller Gold, Offer and Cancel). Its choices and places natively (tests/aga_barterwin_test.c);
here the wiring in aw_dialwin.c: the window takes the drawing, the keys and Esc of page 4, the trade stays there and keeps
the original's rules (the haggle over the whole offer, the gold checks, a stolen thing taken back, the disposition),
Esc goes back to the conversation's topics (BARTER-ESCAPE-CLOSES-WHOLE-TALK-75), and the window's words are read in
one pass of the settings file at its open, none at an offer (BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75). The player's
grid lists every thing he carries, his gold and keys too, and refuses what the merchant does not take when it is
chosen (BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: OpenMW 0.53 inventorywindow.cpp 173 and 304-322). Before this
change the Barter pages were rows of the conversation's topic column (the maintainer's pictures of 7 November and
20 December 2026); this module fails there (no window, no wiring). Seconds."""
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
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(text, start):
    """The function that starts with START, to its closing brace at column 0."""
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class BarterWindowNativeTests(unittest.TestCase):
    def test_the_choices_and_places(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_barterwin_test.c', [SRC / 'aw_barterwin.c', SRC / 'aw_layout.c'],
                                               cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])


class BarterWindowWiringTests(unittest.TestCase):
    def setUp(self):
        self.dial = code('aw_dialwin.c')
        self.win = code('aw_barterwin.c')

    def test_built(self):
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn(' aw_enchwin.c aw_barterwin.c aw_barter_rules.c aw_dialwin.c ', make)
        files = (ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')
        for name in ('engine/aga/src/aw_barterwin.c', 'engine/aga/src/aw_barterwin.h', 'tests/aga_barterwin_test.c',
                     'tests/test_barterwin.py', 'docs/BARTER_WINDOW.md'):
            self.assertIn('"%s"' % name, files)

    def test_the_window_takes_the_drawing_the_keys_and_esc_of_page_4(self):
        self.assertIn('static int bw_on(void){return bwin && bview && active && mode==4;}', self.dial)
        self.assertIn('if(bw_on()){bw_draw();return;}', self.dial)
        self.assertIn('if(bw_on())return bw_key(k,mouse_x,mouse_y);', self.dial)
        self.assertIn('if(bw_on()){bw_dragged(mouse_x,mouse_y);return;}', self.dial)
        # BARTER-ESCAPE-CLOSES-WHOLE-TALK-75: the window holds Esc; Esc and Cancel go back to the topics (mode 0), the
        # conversation stays (the key returns 1), the next Esc ends it
        self.assertIn('if(active && bw_on())aw_worldui_panel_holds_escape=1;', self.dial)
        self.assertIn('static void bw_close(void){bw_free();mode=0;refresh();}', self.dial)
        # (BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75: the close prints its cost, tests/test_barter_open_cost.py)
        self.assertIn('case AW_BW_CLOSE:bw_close();bw_action_cost("close",&from,1);return 1;', self.dial)
        # the conversation's Barter entry opens it (after its Service Refusal), no rows of the topic column
        self.assertIn('if(CODE_SERVICE(0)-list[r]==SERVICE_BARTER){bw_open();return;}', self.dial)
        self.assertIn('}else if(mode==4){\n        listed=0;', self.dial)
        for gone in ('CODE_SWITCH', 'seller_label', 'offer_row', 'offer_shown', 'static void barter_open(',
                     'static void trade(int k){'):
            self.assertNotIn(gone, self.dial)
        # its memory goes with the conversation
        self.assertIn('bw_free();', body(self.dial, 'static void release(void){'))

    def test_the_title_the_tabs_and_both_grids(self):
        opened = body(self.dial, 'static void bw_open(void){')
        self.assertIn('Q_snprintf(bview->title,sizeof(bview->title),"%s: %s",T(AW_DIAL_TEXT_BARTER,"Barter"),who);',
                      opened)
        self.assertIn('bview->count[s]=bw_fill(s,tmp,&player,&npc,&stocked[s]);', opened)
        fill = body(self.dial, 'static int bw_fill(int side,')
        # the merchant's stock (his containers and shelves too), the kinds he buys; the player's things, all of them
        # (BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: test_the_player_grid_lists_what_the_merchant_does_not_take)
        for line in ('AW_MwscriptStock(speaker_record,speaker_reference,tmp,AW_BW_ROWS)',
                     'AW_MwscriptPlayerWares(tmp,AW_BW_ROWS)', 'if(AW_WERE_ROBE_ID(tmp[i].id))continue;',
                     'if(side==AW_BW_MERCHANT && !buys)continue;',
                     'it->price=AW_DialTradePrice(&table,tmp[i].value,side==AW_BW_MERCHANT,player,npc,disposition);'):
            self.assertIn(line, fill)

    def test_the_player_grid_lists_what_the_merchant_does_not_take(self):
        # BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75 (OpenMW 0.53 mwgui/inventorywindow.cpp 173: the player's side is the
        # trade model without a merchant, which leaves out none of his things; 304-322: a summoned thing chosen is refused
        # with sBarterDialog9, one the merchant's flags do not buy with sBarterDialog4, each with the thing's Down sound,
        # before any count; tradeitemmodel.cpp update 168-219: the merchant's grid only what he buys). The rule itself
        # runs natively (aga_barterwin_test.c AW_BarterWinBuys, the window's AW_BW_REFUSE); here the wiring. Before the
        # change the player's grid left both out, and his gold and keys with them: this test fails there.
        fill = body(self.dial, 'static int bw_fill(int side,')
        self.assertNotIn('trades(', self.dial)
        order = ['if(side==AW_BW_PLAYER && n<AW_BW_ROWS && bw_gold_ware(&tmp[n]))n++;',   # his gold, a thing of his grid
                 'if(AW_WERE_ROBE_ID(tmp[i].id))continue;',                               # showsInInventory
                 'kind=bw_kind_of(tmp[i].id,tmp[i].category,&never);',
                 'buys=AW_BarterWinBuys(services,kind,tmp[i].enchanted,never);',
                 'if(side==AW_BW_MERCHANT && !buys)continue;',
                 'it->refused=AW_InventoryBoundLine(tmp[i].id)?AW_BW_REFUSE_SUMMONED:!buys?AW_BW_REFUSE_NOT_BOUGHT:'
                 'AW_BW_REFUSE_NONE;']
        at = [fill.index(s) for s in order]
        self.assertEqual(at, sorted(at))
        self.assertNotIn('AW_InventoryBoundLine(tmp[i].id))continue;', fill)   # summoned: a cell, refused
        gold = body(self.dial, 'static int bw_gold_ware(aw_dial_ware_t *w){')
        self.assertIn('int gold=AW_MwscriptPlayerGold(0);', gold)
        self.assertIn('w->count=gold;', gold)
        # the window's kinds (the sort's order) from the table's Misc rows; a key and gold never bought (misc.cpp)
        kind = body(self.dial, 'static int bw_kind_of(const char *id,int category,int *never){')
        for line in ('{"gold_001","gold_005","gold_010","gold_025","gold_100"}', 'if(it.tool_kind==AW_TOOL_PICK)return AW_BW_KIND_LOCKPICK;',
                     'if(it.tool_kind==AW_TOOL_PROBE)return AW_BW_KIND_PROBE;',
                     'if(it.tool_kind==AW_TOOL_REPAIR)return AW_BW_KIND_REPAIR;',
                     'if((it.flags&AW_INV_ALCHEMY) && it.alchemy_kind==AW_ALCHEMY_APPARATUS)return AW_BW_KIND_APPARATUS;',
                     'if(it.flags&AW_INV_LIGHT)return AW_BW_KIND_LIGHT;', 'if(it.flags&AW_INV_KEY)*never=1;'):
            self.assertIn(line, kind)
        # the window's refusal: the thing's Down sound, the game's line over the window; nothing in, no count box
        self.assertIn('case AW_BW_REFUSE:bw_refuse(a.side,a.index);break;',
                      body(self.dial, 'static int bw_key(int k,int mouse_x,int mouse_y){'))
        refuse = body(self.dial, 'static void bw_refuse(int side,int k){')
        self.assertIn('(s=AW_InventoryItemSound(&x,0))!=NULL)(void)aw_worldui_sound(s);', refuse)
        self.assertIn('bw_tell(bw_word(it->refused==AW_BW_REFUSE_SUMMONED?BWT_SUMMONED:BWT_NOT_BOUGHT));', refuse)
        self.assertLess(refuse.index('aw_worldui_sound(s)'), refuse.index('bw_tell('))
        self.assertIn('if(n<1 || it->refused)return;', body(self.dial, 'static void bw_put(int side,int k,int n){'))
        self.assertIn('"sNotifyMessage49","sBarterDialog9","sBarterDialog4",', self.dial)
        self.assertIn('BWT_MINE,BWT_SUMMONED,BWT_NOT_BOUGHT,', self.dial)
        # no price line for a thing he does not take
        info = body(self.dial, 'static const aw_bw_info_t *bw_info(void *ctx,int side,int k){')
        self.assertIn('if(!b->refused){', info)
        self.assertLess(info.index('if(!b->refused){'), info.index('AW_BW_W_PRICE'))
        # dbg barter reads the cell's refusal (aw_barter.h REFUSED) and says it from the press
        self.assertIn('w->refused=it->refused==AW_BW_REFUSE_SUMMONED?AW_BARTER_OUT_SUMMONED:it->refused?'
                      'AW_BARTER_OUT_NOT_BOUGHT:0;', body(self.dial, 'static int bw_ware(void *ctx,int k,aw_barter_ware_t *w){'))
        # the window: a refused cell of the player's gives AW_BW_REFUSE before TAKE (choose)
        choose = body(self.win, 'static aw_bw_action_t choose(aw_barterwin_t *w,int side,int place){')
        self.assertLess(choose.index('AW_BW_REFUSE,'), choose.index('AW_BW_TAKE'))

    def test_the_offer_as_the_original(self):
        offer = body(self.dial, 'static void bw_offer(void){')
        order = ['bw_tell(bw_word(BWT_NOTHING))', 'bw_tell(bw_word(BWT_CANNOT_AFFORD))',
                 'bw_tell(bw_word(BWT_MERCHANT_CANNOT))', 'AW_MwscriptConfiscate(', 'AW_DialHaggleBalance(',
                 'barter_disposition(0);bw_tell(bw_word(BWT_REFUSED));', 'AW_MwscriptTrade(',
                 'AW_MwscriptPlayerGold(balance);', 'aw_worldui_sound("Item Gold Up")', 'barter_disposition(1);',
                 'bw_close();   ']
        at = [offer.index(step) for step in order]
        self.assertEqual(at, sorted(at), order)
        # the merchant's offer: each stack's whole value through the barter offer and the 75 % hold (updateOffer)
        mo = body(self.dial, 'static int bw_merchant_offer(int *any){')
        self.assertIn('base=it->value*it->offered;', mo)
        self.assertIn('price=AW_DialTradePrice(&table,base,s==AW_BW_MERCHANT,&player,&npc,disposition);', mo)
        # the thing's own Up sound into the offer and out of it (sellItem)
        self.assertIn('(s=AW_InventoryItemSound(&it,1))!=NULL', body(self.dial, 'static void bw_item_sound('))
        # a stack asks how many through the inventory's count box, with the game's question over the thing's name
        # (BARTER-COUNT-BOX-NO-HOW-MANY-LINE-75: OpenMW 0.53 tradewindow.cpp 306 sQuanityMenuMessage02 buying,
        # inventorywindow.cpp 343-344 sQuanityMenuMessage01 selling); Ctrl one and Shift the whole stack without it,
        # both asked before the box (tradewindow.cpp 299-302, inventorywindow.cpp 299-302 and 339)
        take = body(self.dial, 'static void bw_take(int side,int k){')
        self.assertIn('AW_WorldUICountBoxAsk(bw_word(side==AW_BW_MERCHANT?BWT_HOW_MANY_BUY:BWT_HOW_MANY_SELL),it->name,'
                      'left,bw_counted)', take)
        self.assertNotIn('AW_WorldUICountBox(it->name', take)
        order = ['if(left>1 && keydown[K_CTRL]){bw_put(side,k,1);return;}',
                 'if(left>1 && keydown[K_SHIFT]){bw_put(side,k,left);return;}', 'AW_WorldUICountBoxAsk(']
        at = [take.index(s) for s in order]
        self.assertEqual(at, sorted(at))
        keys = self.dial[self.dial.index('static const char *const bw_keys[BWT_TEXTS]={'):]
        keys = keys[:keys.index('};')]
        self.assertTrue(keys.rstrip().endswith('"sQuanityMenuMessage02","sQuanityMenuMessage01"'))
        self.assertIn('BWT_HOW_MANY_BUY,BWT_HOW_MANY_SELL,BWT_TEXTS};', self.dial)

    def test_a_window_line_stays_out_of_the_conversation(self):
        # MUDCRAB-MERCHANT-MARK-RECALL-MONEY-75: the window's lines (sBarterDialog1/2/4/9/11, sNotifyMessage9/49) are a
        # floating message over the window while it is open, never the conversation's text: OpenMW 0.53
        # WindowManager::messageBox adds to the dialogue only in GM_Dialogue (windowmanagerimp.cpp 829-840), and the
        # trade window runs in GM_Barter (dialogue.cpp 447). Until v0.0.75-dev12 (5b65ff087) bw_tell appended each one to
        # the conversation as well, so the topics' text kept "I don't buy that item." after a Cancel; this fails there.
        tell = body(self.dial, 'static void bw_tell(const char *line){')
        self.assertIn('if(bwin)AW_BarterWinStatus(bwin,line,realtime+AW_MsgBoxSeconds(line));\n    else append(line,0);',
                      tell)
        self.assertEqual(tell.count('append('), 1)
        # the refusal of a thing chosen goes through bw_tell only (the offer's lines are pinned in
        # test_the_offer_as_the_original; its one append is the engine's own notice of a partial trade, after the window)
        self.assertNotIn('append(', body(self.dial, 'static void bw_refuse(int side,int k){'))

    def test_an_offer_reads_no_file(self):
        # BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75: the words and the two values in one pass at the open
        opened = body(self.dial, 'static void bw_open(void){')
        self.assertIn('AW_LevelupGameRead(bw_keys,BWT_TEXTS,bw_text[0],BW_TEXT,values,2,v,found);', opened)
        for name in ('bw_offer(void){', 'bw_take(int side,int k){', 'bw_return(int side,int k){', 'bw_changed(void){',
                     'barter_disposition(int accepted){', 'bw_key(int k,', 'bw_refuse(int side,int k){'):
            part = body(self.dial, 'static ' + ('void ' if 'key' not in name else 'int ') + name)
            for read in ('AW_LevelupGameText(', 'AW_LevelupGameValue(', 'AW_LevelupGameRead(', 'COM_FOpenFile('):
                self.assertNotIn(read, part, name)
        levelup = code('aw_levelup.c')
        read = body(levelup, 'int AW_LevelupGameRead(')
        self.assertEqual(read.count('COM_FOpenFile('), 1)
        tool = (ROOT / 'tools' / 'prepare_levelup.py').read_text(encoding='utf-8')
        for key in ('sAllTab', 'sWeaponTab', 'sApparelTab', 'sMagicTab', 'sMiscTab', 'sTotalCost', 'sTotalSold',
                    'sYourGold', 'sBarterDialog8', 'sCancel', 'sMaxSale', 'sInventory', 'sBarterDialog11',
                    'sNotifyMessage49', 'sBarterDialog4', 'sBarterDialog9', 'sQuanityMenuMessage01',
                    'sQuanityMenuMessage02'):
            self.assertIn("'%s'" % key, tool)

    def test_the_info_box_is_the_inventorys_lines(self):
        # slice 2: the thing under the pointer (or the keys' cell) described by the inventory's own information lines
        # (aw_iteminfo.c AW_ItemInfoCompose: OpenMW's tooltip per kind), the merchant's price for one after them
        info = body(self.dial, 'static const aw_bw_info_t *bw_info(void *ctx,int side,int k){')
        for line in ('if(bw_cache->side==side && bw_cache->k==k)return o;',          # read only when the thing changes
                     'AW_ItemInfoCompose(&it,&x,text,AW_BW_INFO_LINES*AW_BW_INFO_TEXT,left);',
                     'AW_ItemInfoCaption(&it,b->count,o->caption,sizeof(o->caption));',
                     'if(side==AW_BW_PLAYER && aw_worldui_condition)x.condition_known=aw_worldui_condition(b->id,&x.condition);',
                     'x.effects=aw_worldui_enchant_lines(&it,magic,BW_MAGIC,effect,AW_ITEMINFO_EFFECTS);',
                     'aw_worldui_effect_icons(effect,x.effects,bw_cache->icon,bw_cache->ok);',
                     '"%s: %d",AW_BarterWinWord(bwin,AW_BW_W_PRICE),b->price'):
            self.assertIn(line, info)
        self.assertNotIn('book_text', info)   # the original's tooltip shows no book text
        draw = body(self.dial, 'static void bw_draw(void){')
        self.assertIn('d.info=bw_info;d.effect_icon=bw_effect_icon;', draw)
        self.assertIn('free(bw_cache);bw_cache=NULL;', body(self.dial, 'static void bw_free(void){'))

    def test_the_window_holds_no_barter_rule(self):
        for name in ('AW_Dial', 'AW_Mwscript', 'AW_Levelup', 'COM_FOpenFile', 'fopen'):
            self.assertNotIn(name, self.win)

    def test_the_pictures_are_read_a_few_a_frame(self):
        self.assertIn('#define AW_BW_READS_PER_FRAME 4', (SRC / 'aw_barterwin.h').read_text(encoding='utf-8'))
        icon = body(self.dial, 'static int bw_item_icon(')
        # BARTER-SELL-PAGE-HIDES-WORN-KIND-75: a worn cell's picture held apart from the plain one
        self.assertIn('if(worn?!AW_IconHoldsItemWorn(t,id):!AW_IconHoldsItem(t,id)){', icon)
        self.assertIn('if(!read){bw_empty(x,y);return -1;}', icon)


if __name__ == '__main__':
    unittest.main()
