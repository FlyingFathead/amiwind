# SPDX-License-Identifier: GPL-3.0-only
"""The merchants' gold as the original keeps it (TRANSACTIONS-AS-ORIGINAL-75 fix c, BARTER-TRADE-WINDOW-MISSING-67;
the maintainer's decision of 18 December 2026: every transaction follows the original's and OpenMW's logic and what
the game remembers passes a saved game).

The fixture (tests/aga_goldpool_test.c) runs the engine's own code: the live actor records and the gold table
(aw_actorstate.c over a table the builder's own writer made, tests/test_actorstate.py build), and the script host's
merchant calls and the barter step cut out of aw_mwhost.c as they are. The source checks below hold the wiring the
fixture cannot reach: the restock as a conversation opens, every service's price into the speaker's gold, the
refusals in the game's own words, the travel fare into the provider's gold, and the gold in the saved game.

Rule source: OpenMW 0.53 apps/openmw/mwgui/tradewindow.cpp 412-424 and 473-474 (the refusals, the pool less the
balance), mwgui/dialogue.cpp 519-541 (restock, fBarterGoldResetDelay, at every conversation), merchantrepair.cpp 167,
spellbuyingwindow.cpp 193, spellcreationdialog.cpp 661, trainingwindow.cpp 201, travelwindow.cpp 197, enchanting.cpp
414 (each service's price into the pool), mwmechanics/creaturestats.cpp (mGoldPool and mLastRestock saved with the
actor). Before this change a merchant paid any sum, its gold never ran out and never came back: this test fails there
(the slice's functions and the gold table do not exist)."""
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga')))
SRC = ENGINE / 'src'

HEADS = ('static int disposition_key_ok(uint32_t ref){',
         'static void disposition_keep(aw_actor_t *a){',
         'static aw_actor_t *disposition_restore(aw_actor_t *a){',
         'static aw_actor_t *speaker_actor(const char *record,unsigned long reference){',
         'int AW_MwscriptPlayerGold(int delta){',
         'static int merchant_base(const char *record){',
         'static long merchant_minute(void){',
         'int AW_MwscriptMerchantRestock(const char *record,unsigned long reference,int barters){',
         'int AW_MwscriptMerchantGold(const char *record,unsigned long reference){',
         'int AW_MwscriptMerchantPaid(const char *record,unsigned long reference,int delta){',
         'static int ware_of(const char *id,aw_dial_ware_t *w){',
         'int AW_MwscriptStock(const char *record,unsigned long reference,aw_dial_ware_t *out,int max){',
         'static int trade_restocks(const aw_actor_t *a,int item){',
         'int AW_MwscriptTrade(const char *record,unsigned long reference,const aw_dial_ware_t *w,int buy,int price){',
         'int AW_MwscriptStolenFrom(const char *record,unsigned long reference,const char *id){',
         'int AW_MwscriptConfiscate(const char *record,unsigned long reference,const aw_dial_ware_t *w,int count){',
         'int AW_MwscriptGiveSpeakerGold(const char *record,unsigned long reference,int gold){',
         'int AW_MwscriptSpeakerGold(const char *record,unsigned long reference){')


def cut(text, head):
    """HEAD's function, from its head to its closing brace, as the engine has it."""
    start = text.index(head)
    depth, at = 0, start + len(head) - 1
    while True:
        depth += {'{': 1, '}': -1}.get(text[at], 0)
        at += 1
        if not depth:
            return text[start:at]


def body(text, head):
    """The function that starts at HEAD (its first line, or the start of it), to its closing brace."""
    start = text.index(head)
    depth, at = 0, text.index('{', start)
    while True:
        depth += {'{': 1, '}': -1}.get(text[at], 0)
        at += 1
        if not depth:
            return text[start:at]


def goldpool_slice():
    text = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
    opened = re.search(r'^static long merchant_opened;.*$', text, re.M).group(0)
    parts = [cut(text, head) for head in HEADS]
    parts.insert(HEADS.index('int AW_MwscriptMerchantRestock(const char *record,unsigned long reference,int barters){'),
                 opened)
    return '\n'.join(parts) + '\n'


def booksellers():
    """BARTER-STOCK-OWNED-CONTAINERS-MISSING-75: Jobasha and Codus Callonus as records carrying nothing: the masters keep
    the main quest's two books only on their shelves, owned loose things (Progress of Truth, reference 218312 in
    "Vivec, Jobasha's Rare Books"; Words of the Wind, reference 294914 in "Ald-ruhn, Codus Callonus: Bookseller"), never
    in a record or a container. After merchant_bytes(), whose race and class they share."""
    import struct
    import test_actorstate as t
    race, flag, npdt = t.MERCHANT[1], t.MERCHANT[2], t.MERCHANT[3]
    return b''.join(t.record('NPC_', t.sub('NAME', ident), t.sub('RNAM', race), t.sub('CNAM', 'Worn Class'),
                             t.sub('NPDT', bytes.fromhex(npdt)), t.sub('FLAG', struct.pack('<I', flag)),
                             t.aidt(30, 0, 0, 0))
                    for ident in ('jobasha', 'codus callonus'))


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a C compiler is required')
class MerchantGoldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_actorstate
        from test_aga_native_source import NativeSourceTests
        # with Milie Hastien's restocking list, and the two booksellers of the main quest's books
        _, raw, _ = test_actorstate.build(test_actorstate.merchant_bytes() + booksellers())
        with tempfile.TemporaryDirectory(prefix='aw-goldpool-') as tmp:
            tmp = Path(tmp)
            (tmp / 'a.awm').write_bytes(raw)
            (tmp / 'goldpool_slice.c').write_text(goldpool_slice(), encoding='utf-8')
            out = tmp / 'out.txt'
            case = cls('test_a_sale_is_paid_out_of_the_merchants_gold')
            NativeSourceTests.compile_run(
                case, 'aga_goldpool_test.c',
                [SRC / 'aw_actorstate.c', SRC / 'aw_ledger.c', SRC / 'aw_ledger_drops.c'],
                cflags=['-Wall', '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I' + str(tmp)],
                arguments=[str(out), str(tmp / 'a.awm')])
            cls.out = out.read_text(encoding='ascii').splitlines()

    def line(self, head):
        return next((l[len(head) + 1:] for l in self.out if l.startswith(head + ' ')), '(no line %s)' % head)

    def test_a_restocking_ware_is_never_used_up(self):
        # row 9 of the audit (OpenMW 0.53 containeritemmodel.cpp removeItem 133-138): two purchases of a restocking
        # ware, both made, its count stays; a ware that does not restock goes one a purchase
        self.assertEqual(self.line('restocking'), '1 1 left 1 1 bought 2')
        self.assertEqual(self.line('stock'), '2 1 left 1')

    def test_a_restocking_ware_of_its_containers_is_never_used_up(self):
        # MERCHANT-RESTOCK-WARES-RUN-OUT-75 (OpenMW 0.53 containeritemmodel.cpp removeItem 122-161): two restocking
        # potions in the chest, three in the box that do not restock. Two offers of one leave both as they were; one
        # offer of four takes two out of the box; the next offer of four gets three (the chest's two, the box's last)
        self.assertEqual(self.line('restock-place'), '1 1 left 2 3 bought 2')
        self.assertEqual(self.line('restock-offer'), '4 left 2 1')
        self.assertEqual(self.line('restock-short'), '3 left 2 0')
        # the merchant's own restocking pair, then her chest's two that do not restock: two in one offer take one of
        # the chest's, two offers of one take none
        self.assertEqual(self.line('restock-own'), '2 own 1 chest 1')
        self.assertEqual(self.line('restock-singles'), '1 1 own 1 chest 1')

    def test_a_stolen_thing_offered_to_its_owner_is_taken_back(self):
        # row 10 of the audit (OpenMW 0.53 tradewindow.cpp 426-443, mechanicsmanagerimp.cpp isItemStolenFrom 982-1002,
        # confiscateStolenItemToOwner 1004-1046): stolen from the fixed NPC, not from the clothier; one of the two
        # carried goes back, the pair goes, the theft of its value (12) is reported against the fixed NPC
        self.assertEqual(self.line('stolen'), '1 0 confiscated 1 left 1 pair 0 crime fixed_npc 0 12')
        self.assertEqual(self.line('stolen-after'), '0')

    def test_a_bribe_goes_to_the_speaker(self):
        # row 22 of the audit (OpenMW 0.53 dialoguemanagerimp.cpp persuade 549-563): a bribe of 100 taken: the speaker
        # carries 100 more gold, its barter gold (the pool, 35 here) stays; no gold, nothing
        self.assertEqual(self.line('bribe'), '35 carried 35 1 135 nothing 0 pool 35')
        # MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75: the speaker's gold as dbg autodialogue's persuasion lines read it (theirs
        # A to B): the same gold the bribe went into; -1 (not known) for a record or reference with no actor state,
        # none made by the read
        self.assertEqual(self.line('bribe-read'), '35 135 -1 -1 made 0')
        persuade = body((SRC / 'aw_dialwin.c').read_text(encoding='utf-8'), 'static void persuade(int kind){')
        paid = persuade.index('AW_MwscriptPlayerGold(-bribe_gold[kind]);')
        self.assertLess(persuade.index('if(r.success && bribe_gold[kind]){'), paid)
        self.assertLess(paid, persuade.index(
            'AW_MwscriptGiveSpeakerGold(speaker_record,speaker_reference,bribe_gold[kind])'))

    def test_the_sale_page_takes_a_stolen_thing_back(self):
        # BARTER-UI-ICONS-62: the Barter window's Offer (bw_offer) over the whole offer: every thing of the player's in it
        # stolen from the merchant or its faction is taken back, all of it, before the haggle
        trade = body((SRC / 'aw_dialwin.c').read_text(encoding='utf-8'), 'static void bw_offer(void){')
        stolen = trade.index('if(it->offered<1 || !AW_MwscriptStolenFrom(speaker_record,speaker_reference,it->id))continue;')
        self.assertLess(trade.index('AW_MwscriptMerchantGold(speaker_record,speaker_reference)<balance'), stolen)
        self.assertLess(stolen, trade.index('answer=AW_DialHaggleBalance('))
        part = trade[stolen:trade.index('answer=AW_DialHaggleBalance(')]
        self.assertLess(trade.index('const char *form=bw_word(BWT_MINE)'), stolen)   # the game's line, sNotifyMessage49
        for step in ('AW_MwscriptConfiscate(speaker_record,speaker_reference,&ware,it->offered);',
                     'AW_UIPickupNotice(line,AW_MsgBoxSeconds(line));', 'bw_close();leave_after=1;'):
            self.assertIn(step, part)

    def test_a_sale_is_paid_out_of_the_merchants_gold(self):
        self.assertIn('done', self.out)
        self.assertEqual(self.line('base'), '30 7 rows 0')          # the records' gold, nothing kept
        self.assertEqual(self.line('open'), '30 rows 1')            # a merchant's first conversation: its restock minute
        self.assertEqual(self.line('sell'), '1 merchant 10 player 120 things 2')
        # one it cannot pay for: refused, nothing changes hands (tradewindow.cpp 421-424, sBarterDialog2)
        self.assertEqual(self.line('short'), '0 merchant 10 player 120 things 2')
        self.assertEqual(self.line('exact'), '1 merchant 0 player 130 things 1')

    def test_every_price_paid_to_it_goes_in(self):
        self.assertEqual(self.line('buy'), '1 merchant 25 player 105 things 2')
        self.assertEqual(self.line('service'), '1 merchant 65')

    def test_the_gold_comes_back_a_day_after_the_last_restock(self):
        # fBarterGoldResetDelay 24 hours from the restock minute, not a minute before; the new restock minute kept
        self.assertEqual(self.line('early'), '65')
        self.assertEqual(self.line('restocked'), '30 rows 1')
        self.assertEqual(self.line('spent'), '1 merchant 0')
        self.assertEqual(self.line('next'), '0')
        # an actor that does not buy keeps what it was paid until its day is up; then no row is kept for it
        self.assertEqual(self.line('trainer'), '1 57 rows 2')
        self.assertEqual(self.line('trainer-day'), '7 rows 1')

    def test_the_saved_game_carries_the_gold_and_the_restock_minute(self):
        self.assertEqual(self.line('fresh'), '30 7')
        self.assertEqual(self.line('load'), '18 1 merchant 0')
        self.assertEqual(self.line('loaded-next'), '30')

    def test_every_value_the_game_reaches_is_saved(self):
        # SAVE-REFUSED-VALUE-RANGE-NIBANI-75: the gold held at the i32 top, the clock's last minute; never a refusal
        self.assertEqual(self.line('top'), '1 2147483647')
        self.assertEqual(self.line('over'), '1 2147483647')
        self.assertEqual(self.line('paid-out'), '0 2147483647')
        self.assertEqual(self.line('load-top'), '1 1 2147483647')
        self.assertEqual(self.line('top-restock'), '2147483647')

    def test_a_full_table_refuses_neither_a_trade_nor_a_save(self):
        # the row at its record's gold gives way first, then the one restocked longest ago (the maintainer approved
        # the table's bound, 18 December 2026: 1,024 rows of 12 bytes)
        self.assertEqual(self.line('full'), '1 rows 1024 gone 1 kept 6 merchant 37')
        self.assertEqual(self.line('full-again'), '1 rows 1024 oldest 5')
        self.assertEqual(self.line('full-save'), '12294 1 rows 1024')
        self.assertEqual(self.line('bad'), '-1 rows 0')
        self.assertEqual(self.line('forget'), '1 5')

    def test_the_page_sells_what_the_merchant_owns_in_the_place(self):
        # BARTER-STOCK-OWNED-CONTAINERS-MISSING-75 (OpenMW 0.53 tradewindow.cpp setPtr 208-217, containeritemmodel.cpp
        # update 163-216 and removeItem 122-161). Its own page first: one ring of its record, the thing sold to it; the
        # sword it wears is not offered
        self.assertEqual(self.line('place-own'), 'test_ring 1 1 misc_thing 2 0')
        # the chest's two rings stack onto its own ring row; the chest's sword and the shelf's quill are rows of the place
        # (AW_DIAL_WARE_PLACE, -3)
        self.assertEqual(self.line('place-stock'), 'ring 3 own 1 sword 1 row -3 quill 1 row -3')
        # its own ring is sold first, then the chest's; the chest's sword, the worn one staying on it; the quill comes
        # off the shelf once, then none is left; every price into its gold (30 + 4 x 5)
        self.assertEqual(self.line('place-ring'), '1 own 0 takes 0 then 1 takes 1 chest 1')
        self.assertEqual(self.line('place-sword'), '1 worn 1 chest 0 takes 2')
        self.assertEqual(self.line('place-quill'), '1 shelf 0 again 0 carried 1 gold 80 merchant 50')
        # the page again: the chest's last ring is a row of the place now; no sword, no quill; another merchant owns none
        self.assertEqual(self.line('place-after'), 'ring 1 row -3 sword -1 quill -1')
        self.assertEqual(self.line('place-other'), '-1')

    def test_the_table_is_counted_and_sized_from_the_data(self):
        head = (SRC / 'aw_actorstate.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_GOLDPOOL_MAX 1024', head)
        self.assertIn('#define AW_GOLDPOOL_BYTES 12', head)
        code = (SRC / 'aw_actorstate.c').read_text(encoding='utf-8')
        self.assertIn('AW_RESIDENT_GROWS("merchants\' gold (TRANSACTIONS-AS-ORIGINAL-75)",AW_GOLDPOOL_MAX,AW_GOLDPOOL_BYTES);',
                      code)


class MerchantGoldWiringTests(unittest.TestCase):
    """The places the fixture does not run: each one is where OpenMW does the same."""

    @classmethod
    def setUpClass(cls):
        cls.dialwin = (SRC / 'aw_dialwin.c').read_text(encoding='utf-8', errors='replace')
        cls.host = (SRC / 'aw_mwhost.c').read_text(encoding='utf-8', errors='replace')
        cls.scene = (SRC / 'aw_scene.c').read_text(encoding='utf-8', errors='replace')

    def test_a_conversation_restocks_its_speaker(self):
        opening = self.dialwin[self.dialwin.index('services=AW_DialServices(&table,row,read_file,NULL);'):]
        opening = opening[:opening.index('AW_DialConverse(&conv,&table,row,&cond,read_file,NULL,buffer,AW_DIAL_BUFFER)')]
        self.assertIn('AW_MwscriptMerchantRestock(speaker_record,speaker_reference,(services&0x37FF)!=0);', opening)

    def test_every_service_pays_the_speaker(self):
        for head, paid in (('static void mend(int k){', 'paid(ware_price[k]);'),
                           ('static void buy_spell(int k){', 'paid(sale_price[k]);'),
                           ('static void train(int k){', 'paid(train_price[k]);')):
            self.assertIn(paid, body(self.dialwin, head), head)
        # spellmaking and enchanting: the price paid in the same statement that takes it from the player
        self.assertGreaterEqual(self.dialwin.count('AW_MwscriptPlayerGold(-price);paid(price);'), 2)
        self.assertNotRegex(self.dialwin, r'AW_MwscriptPlayerGold\(-(?:ware_price\[k\]|sale_price\[k\]|train_price\[k\]|'
                                          r'price)\);(?!paid)')

    def test_the_refusals_are_the_games_words(self):
        trade = body(self.dialwin, 'static void bw_offer(void){')
        self.assertLess(trade.index('bw_tell(bw_word(BWT_CANNOT_AFFORD))'), trade.index('AW_MwscriptTrade('))
        self.assertLess(trade.index('bw_tell(bw_word(BWT_MERCHANT_CANNOT))'), trade.index('AW_MwscriptTrade('))
        # the game's own lines, read with the window's other words in one pass when it opens
        keys = self.dialwin[self.dialwin.index('static const char *const bw_keys[BWT_TEXTS]={'):]
        keys = keys[:keys.index('};')]
        for key in ('"sBarterDialog1"', '"sBarterDialog2"', '"sSellerGold"', '"sNotifyMessage9"', '"sNotifyMessage49"'):
            self.assertIn(key, keys)

    def test_an_accepted_trade_changes_the_disposition_for_the_conversation(self):
        # OpenMW 0.53 tradewindow.cpp 449-456 and DialogueManager::applyBarterDispositionChange: an NPC merchant's
        # current disposition moves by iBarterSuccessDisposition, written as its own the way a persuasion's is; the
        # goodbye writes the original and the permanent change back (the original game: a temporary change)
        trade = body(self.dialwin, 'static void bw_offer(void){')
        change = body(self.dialwin, 'static void barter_disposition(int accepted){')
        self.assertLess(change.index('if(!person)return;'), change.index('current_base+=(int)bw_disp[accepted?1:0];'))
        # the two values read with the window's words when it opens (BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75)
        self.assertIn('static const char *const values[2]={"iBarterFailDisposition","iBarterSuccessDisposition"};',
                      body(self.dialwin, 'static void bw_open(void){'))
        self.assertLess(change.index('current_base+=(int)bw_disp[accepted?1:0];'),
                        change.index('AW_MwscriptSetSpeakerDisposition(speaker_record,speaker_reference,current_base);'))
        self.assertIn('dispose();', change)
        self.assertNotIn('permanent_change', change)
        # accepted: after the trade, before the window closes; refused: before the refusal's line, no trade
        self.assertLess(trade.index('AW_MwscriptTrade('), trade.index('barter_disposition(1);'))
        self.assertLess(trade.index('barter_disposition(1);'), trade.index('bw_close();   '))
        refused = trade[trade.index('if(answer<=0){'):trade.index('AW_MwscriptTrade(')]
        self.assertLess(refused.index('barter_disposition(0);'), refused.index('bw_tell(bw_word(BWT_REFUSED));'))
        self.assertIn('return;', refused)

    def test_the_offer_and_the_haggle(self):
        # BARTER-UI-ICONS-62: the Barter window's offer over everything in it (OpenMW mCurrentBalance against
        # mCurrentMerchantOffer); the purses asked first, the haggle with the roll drawn only when it is needed; the
        # line for a macro; nothing traded on a refusal
        trade = body(self.dialwin, 'static void bw_offer(void){')
        self.assertIn('mo=bview->merchant_offer;balance=bview->balance;', trade)
        self.assertLess(trade.index('mo=bview->merchant_offer'), trade.index('AW_MwscriptPlayerGold(0)<-balance'))
        self.assertIn('AW_MwscriptMerchantGold(speaker_record,speaker_reference)<balance', trade)
        self.assertLess(trade.index('answer=AW_DialHaggleBalance(&table,mo,balance,&player,&npc,disposition,0,&x);'),
                        trade.index('roll=AW_Roll(100)+1'))
        self.assertLess(trade.index('if(answer==AW_HAGGLE_ACCEPTED || answer==AW_HAGGLE_REFUSED)'),
                        trade.index('roll=AW_Roll(100)+1'))
        self.assertLess(trade.index('aw_event_barter('), trade.index('if(answer<=0){'))
        self.assertLess(trade.index('if(answer<=0){'), trade.index('AW_MwscriptTrade('))
        # the merchant's offer moves the player's by as much whenever a thing goes in or out (updateOffer)
        self.assertIn('AW_BarterWinOfferChanged(bview,mo,any);', body(self.dialwin, 'static void bw_changed(void){'))
        for head in ('static void bw_put(int side,int k,int n){', 'static void bw_return(int side,int k){'):
            self.assertIn('bw_changed();', body(self.dialwin, head))

    def test_the_barter_pages_price_as_openmw_does(self):
        # row 1 of the audit: the 75 % hold of updateOffer on the pages (aw_dial.c AW_DialTradePrice, its figures in
        # tests/test_dialogue_lut.py TradePriceRules), a creature merchant's base prices (getBarterOffer), and a worn
        # thing's value by its condition (tradewindow.cpp getEffectiveValue 38-45)
        self.assertIn('it->price=AW_DialTradePrice(&table,tmp[i].value,side==AW_BW_MERCHANT,player,npc,disposition);',
                      body(self.dialwin, 'static int bw_fill(int side,'))
        persons = body(self.host, 'int AW_MwscriptPersons(const char *record,unsigned long reference,')
        self.assertIn('npc->creature=b.kind==1;', persons)
        self.assertLess(persons.index('memset(player,0,sizeof(*player));memset(npc,0,sizeof(*npc));'),
                        persons.index('npc->creature='))
        wares = body(self.host, 'int AW_MwscriptPlayerWares(aw_dial_ware_t *out,int max){')
        # BARTER-SELL-PAGE-HIDES-WORN-KIND-75: the worn copies a ware of their own, valued by the worn copy's condition
        self.assertIn('if(AW_InventoryRead(v->id,&it) && it.health>0)\n                out[k].value=(int)((float)'
                      'out[k].value*(pass?wear:AW_InventoryCondition(v->id)));', wares)
        self.assertIn('if(base==0 || npc->creature)return base;',
                      body((SRC / 'aw_dial.c').read_text(encoding='utf-8'), 'int AW_DialBarterOffer('))

    def test_the_fare_goes_to_the_provider(self):
        ride = body(self.scene, 'static void travel_ride(int i) {')
        self.assertLess(ride.index('AW_ItemAdd(&aw_state,"gold_001",-travel_price[i])'),
                        ride.index('AW_MwscriptMerchantPaid('))

    def test_the_gold_is_in_the_saved_game(self):
        export = body(self.host, 'static int actors_export(unsigned char *out,int capacity){')
        self.assertLess(export.index('AW_GoldPoolExport('), export.index('aw_mwscript_packages_export('))
        self.assertGreater(export.index('AW_GoldPoolExport('), export.index('AW_ChargesExport('))
        imp = body(self.host, 'static void actors_import(const unsigned char *data,int bytes){')
        self.assertLess(imp.index('AW_GoldPoolReset();'), imp.index('if(data && bytes>=8'))
        self.assertLess(imp.index('"AWGP"'), imp.index('"AWPK"'))
        self.assertGreater(imp.index('"AWGP"'), imp.index('"AWNC"'))
        # a respawned or freed actor starts again from its record's gold
        self.assertIn('AW_GoldPoolForget(reference);', body(self.host, 'static int actor_forget(uint32_t reference){'))


if __name__ == '__main__':
    unittest.main()
