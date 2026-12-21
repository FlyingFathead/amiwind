# SPDX-License-Identifier: GPL-3.0-only
"""BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the Barter window's Sell side lists a carried kind with copies worn: the other
copies as their cell and the worn ones as a cell of their own, sold too; a worn copy is taken off as it is offered and
that very copy (its own condition) is the one sold.

The fixture (tests/aga_barter_worn_test.c) runs the engine's own inventory rules (aw_inventory.c, aw_state.c) over a
catalogue the real builder stage wrote from a synthetic master, and the script host's list of the player's wares cut out
of aw_mwhost.c as it is. The source checks below hold the wiring the fixture cannot reach: the window takes a worn copy
off as it is offered (aw_dialwin.c bw_put), the sale removes the copy it took off (aw_mwhost.c AW_MwscriptTrade), the
worn cell's picture is the inventory's worn one, and a summoned thing and a kind the merchant does not buy keep the
original's refusals (since BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75 as cells the window refuses when chosen).

Rule source: OpenMW 0.53 apps/openmw/mwgui/inventoryitemmodel.cpp update (an equipped stack is its own row,
Type_Equipped), tradeitemmodel.cpp 197-203 (only the merchant's worn things are hidden), inventorywindow.cpp 304-322
(sBarterDialog9 for a bound thing, sBarterDialog4 for a kind not bought), sellItem 430-432 and
ensureSelectedItemUnequipped 383-414 (InventoryStore::unequipItemQuantity: a stack only when all of it is offered),
sortfilteritemmodel.cpp Compare (Type_Equipped first), itemwidget.cpp setItem (the Equip state's backdrop),
tradewindow.cpp getEffectiveValue 38-45. Before this change the list left a kind with one copy worn out whole: this
test fails there (the inventory's worn-copy functions do not exist and the list skips the dagger)."""
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):   # src first (TEST-WORKER-SYSPATH-32)
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'

HEADS = ('static int ware_of(const char *id,aw_dial_ware_t *w){',
         'int AW_MwscriptPlayerWares(aw_dial_ware_t *out,int max){')


def body(text, head):
    """The function that starts at HEAD, to its closing brace, as the engine has it."""
    start = text.index(head)
    depth, at = 0, text.index('{', start)
    while True:
        depth += {'{': 1, '}': -1}.get(text[at], 0)
        at += 1
        if not depth:
            return text[start:at]


def code(name):
    return (SRC / name).read_text(encoding='utf-8', errors='replace')


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class WornWaresNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_aga_native_source import NativeSourceTests
        from test_inventory_actions import catalogue
        from test_weapon_kit import master
        host = code('aw_mwhost.c')
        with tempfile.TemporaryDirectory(prefix='aw-barter-worn-') as tmp:
            tmp = Path(tmp)
            id1 = catalogue(tmp, master())
            (tmp / 'worn_slice.c').write_text('\n'.join(body(host, h) for h in HEADS) + '\n', encoding='utf-8')
            out = tmp / 'out.txt'
            NativeSourceTests.compile_run(
                cls('test_the_list_shows_the_worn_copies_apart'), 'aga_barter_worn_test.c',
                [SRC / n for n in ('aw_inventory.c', 'aw_state.c', 'aw_ledger.c', 'aw_ledger_drops.c', 'mathlib.c',
                                   'aw_combat_rules.c')],
                cflags=['-I' + str(tmp), '-fsanitize=address,undefined', '-fno-sanitize-recover=all'],
                arguments=[str(id1), str(out)])
            cls.out = out.read_text(encoding='ascii').splitlines()

    def line(self, head):
        return next((l[len(head) + 1:] for l in self.out if l.startswith(head + ' ')), '(no line %s)' % head)

    def test_the_worn_copies_are_counted_as_the_slots_hold_them(self):
        # the dagger: one copy in the right hand at half; the arrows: the ammunition slot's whole stack; the fork and a
        # thing not carried: none worn
        self.assertEqual(self.line('worn'), 'dagger 1 wear 0.50 stack 0 arrow 10 wear 1.00 stack 1 fork 0 wear 1.00 '
                                            'stack 0 none 0')

    def test_the_list_shows_the_worn_copies_apart(self):
        # the dagger's other copy at its full value (10), the worn one a ware of its own (WORN 1) at half (5); the
        # arrows only as their worn stack (WORN 2); the fork as before. Before the fix: neither the dagger nor the arrows
        self.assertEqual(self.line('list'), 'iron dagger:1:0:10 iron dagger:1:1:5 iron arrow:10:2:1 iron fork:1:0:1')

    def test_the_worn_copy_is_taken_off_and_that_copy_sold(self):
        # taken off: the hand empty, the copy kept apart by its serial (its state differs from the other's), still
        # carried; a list made now has no worn cell for it (the open window keeps its cell and the serial)
        self.assertEqual(self.line('off'), 'hand - serial 1 worn 0 carried 2')
        self.assertEqual(self.line('list-off'), 'iron dagger:2:0:10 iron arrow:10:2:1 iron fork:1:0:1')
        # sold by its serial: the half-worn copy went, the full one stays, no instance left
        self.assertEqual(self.line('sold'), 'carried 1 instances 0 condition 1.00')
        # without the serial the plain copy would go and the worn one stay (why the sale carries the serial)
        self.assertEqual(self.line('plain'), 'carried 1 instances 1')

    def test_a_worn_stack_comes_off_whole(self):
        self.assertEqual(self.line('arrows'), 'slot - serial 0 carried 10 again 0')
        self.assertEqual(self.line('none'), '0')
        self.assertEqual(self.out[-1], 'done')

    def test_the_window_takes_a_worn_copy_off_as_it_is_offered(self):
        dial = code('aw_dialwin.c')
        put = body(dial, 'static void bw_put(int side,int k,int n){')
        self.assertIn('if(side==AW_BW_PLAYER && bextra[side][k].worn)bw_take_off(k,it->offered+n);', put)
        self.assertLess(put.index('bw_take_off('), put.index('it->offered+=n;'))
        off = body(dial, 'static void bw_take_off(int k,int want){')
        self.assertIn('if(e->worn==2)want=want>=it->count?1:0;', off)    # a stack: when all of it is offered
        self.assertIn('AW_InventoryTakeOffOne(&aw_state,it->id,&serial)', off)
        self.assertIn('AW_CombatEquipmentChanged();', off)
        # the sale takes the copy it took off (its serial through the ware)
        self.assertIn('w->serial=bextra[side][k].serial;', body(dial, 'static void bw_ware_of(int side,int k,aw_dial_ware_t *w){'))
        trade = body(code('aw_mwhost.c'),
                     'int AW_MwscriptTrade(const char *record,unsigned long reference,const aw_dial_ware_t *w,int buy,int price){')
        self.assertIn('(void)AW_InventoryRemoveCopy(&aw_state,w->id,(uint32_t)w->serial);', trade)
        self.assertNotIn('AW_ItemAdd(&aw_state,w->id,-1)', trade)

    def test_the_grid_keeps_the_original_refusals_and_the_worn_picture(self):
        dial = code('aw_dialwin.c')
        fill = body(dial, 'static int bw_fill(int side,')
        # BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75: listed and refused when chosen (sBarterDialog9, sBarterDialog4)
        self.assertIn('it->refused=AW_InventoryBoundLine(tmp[i].id)?AW_BW_REFUSE_SUMMONED:!buys?AW_BW_REFUSE_NOT_BOUGHT:',
                      fill)
        self.assertIn('it->worn=tmp[i].worn;', fill)
        icon = body(dial, 'static int bw_item_icon(')
        self.assertIn('AW_IconLoadItemWorn(t,id)', icon)
        icons = code('aw_icons.c')
        self.assertIn('sprintf(key,"inv:%s:equip",id);', body(icons, 'int AW_IconLoadItemWorn(aw_icon_t *slot,const char *id){'))
        self.assertIn('if((a->worn!=0)!=(b->worn!=0))return a->worn!=0;', code('aw_barterwin.c'))


if __name__ == '__main__':
    unittest.main()
