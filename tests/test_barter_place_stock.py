# SPDX-License-Identifier: GPL-3.0-only
"""A merchant's Barter page lists what the original's trade window lists (BARTER-STOCK-OWNED-CONTAINERS-MISSING-75):
the merchant's own things, the contents of the containers it owns in the place it stands in, and the loose things it
owns there; a purchase takes the ware out of the container or off the shelf where it lay, and the change is kept
through a save.

What the original does: the UESP pages read through the recall index sell out of a merchant's own containers (Mebestian
Ence's Dwemer coherer "in a small locked chest ... or it may be purchased from him"; Milie Hastien's small chest of
jewelry "for sale"); OpenMW 0.53 does the same (mwgui/tradewindow.cpp setPtr 208-217 with
mwworld/worldimp.cpp getContainersOwnedBy 2488-2522, which leaves out a container without capacity as "vanilla
Morrowind does not allow"), and lists the loose things the merchant owns in the active cells (getItemsOwnedBy
2524-2534, OpenMW commit 3a6e54c4f5 "Sell owned items in the cell", 2013). No UESP page read says the original departs
from that for the loose things; they are sold here as OpenMW sells them.

The place's part runs natively in tests/aga_merchant_place_test.c over the real focus table and world change list; the
page and the trade (aw_mwhost.c AW_MwscriptStock, AW_MwscriptTrade) in tests/aga_goldpool_test.c
(tests/test_merchant_gold_native.py). Here: the place's fixture, the page's limit and the wiring. Before this change the
page offered only what the merchant's record carried, 64 of its rows at most and 32 on the page; these tests fail
there."""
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
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


def body(text, start):
    """The function that starts with START, to its closing brace at column 0."""
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class PlaceTests(unittest.TestCase):
    def test_the_merchants_containers_and_shelves_in_the_room(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run(
            'aga_merchant_place_test.c',
            [SRC / n for n in ('aw_inventory.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c', 'mathlib.c')],
            cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])


class PageTests(unittest.TestCase):
    def test_the_page_holds_a_booksellers_wares(self):
        # Jobasha's own wares are 68 kinds and Codus Callonus's 39 (the UESP pages of their wares); the page held 32
        win = code('aw_dialwin.c')
        rows = int(re.search(r'#define WARE_ROWS (\d+)', win).group(1))
        self.assertGreaterEqual(rows, 68 * 3)
        self.assertIn('#define CODE_WARE(k) (-1000-(k))', win)
        # every row of the page fits the window's list (the topics' list, AW_DIAL_MAX_TOPICS) with its switch and Back
        topics = int(re.search(r'#define AW_DIAL_MAX_TOPICS (\d+)', code('aw_dial.h')).group(1))
        self.assertLessEqual(rows + 2, topics)
        # the stock reads as many of the merchant's rows as the page holds, from the heap (64 on the stack before)
        stock = body(code('aw_mwhost.c'), 'int AW_MwscriptStock(')
        self.assertIn('n=AW_ActorItems(a,items,items+max,items+2*max,max);', stock)
        self.assertNotIn('items[64]', stock)

    def test_the_page_reads_the_place_and_the_trade_takes_from_it(self):
        host = code('aw_mwhost.c')
        stock = body(host, 'int AW_MwscriptStock(')
        self.assertIn('int m=AW_InventoryOwnedWares(record,place,max);', stock)
        self.assertIn('out[k].row=AW_DIAL_WARE_PLACE;', stock)
        trade = body(host, 'int AW_MwscriptTrade(')
        self.assertIn('else if(w->row<0 && w->row!=AW_DIAL_WARE_PLACE)return 0;', trade)
        self.assertIn('else if(w->row<0 || own || AW_ActorRemoveSpare(a,w->row,1)!=1){', trade)
        self.assertIn('if(!(got=AW_InventoryOwnedTake(record,w->id,trade_left-own)))return 0;', trade)
        # MERCHANT-RESTOCK-WARES-RUN-OUT-75: the window tells the trade how many of the offer have moved already
        offer = body(code('aw_dialwin.c'), 'static void bw_offer(void){')
        self.assertLess(offer.index('if(s==AW_BW_MERCHANT)ware.serial=(unsigned long)n;'), offer.index('AW_MwscriptTrade('))
        # a purchase out of the place is no theft: the container's change without the stolen mark, the shelf's take
        # not stolen
        inv = code('aw_inventory.c')
        take = body(inv, 'int AW_InventoryOwnedTake(')
        self.assertIn('return AW_ObjectTake(row->reference,0);', take)
        self.assertIn('if(!container_restocks(row->reference,id))return AW_ContainerChange(row->reference,id,-1,0)==1;', take)
        self.assertNotIn('theft(', take)
        self.assertIn('#define AW_DIAL_WARE_PLACE (-3)', code('aw_dial.h'))

    def test_the_documents_say_it(self):
        features = (ROOT / 'docs' / 'DIALOGUE_FEATURES.md').read_text(encoding='utf-8')
        self.assertIn('the containers the merchant owns in the place', features)


if __name__ == '__main__':
    unittest.main()
