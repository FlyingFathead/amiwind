# SPDX-License-Identifier: GPL-3.0-only
"""A trade closed on the Barter page sounds as the original's: "Item Gold Up" once the offer is accepted and the gold has
moved, a purchase and a sale alike (DIALOGUE-SERVICE-SOUNDS-SILENT-73; OpenMW 0.53 apps/openmw/mwgui/tradewindow.cpp
onOfferButtonClicked 479, after the transfer at 467-475). The Barter window's Offer (engine/aga/src/aw_dialwin.c bw_offer,
BARTER-UI-ICONS-62; before it the page's trade) asks it
through the inventory window's sound player (aw_worldui_sound: the record's own sound, aw_mwhost.c ui_sound) right after
the trade has moved the item and the gold; a refused offer, a purse too short and the stolen goods taken back stay
silent, as OpenMW's. The sound table (config/sound-parity.json, docs/SOUND_PARITY.md) gives the trade a route of its own
that plays, before the dialogue's other services, which stay missing under the same register entry (a spell bought, a
spell made, a guild guide's travel, a merchant's repair). Before this change the trade was silent and the table had no
such route; this test fails there."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def body(text, start):
    """The function that starts with START, to its closing brace at column 0."""
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


CALL = 'if(aw_worldui_sound)(void)aw_worldui_sound("Item Gold Up");'


class TradeSoundTests(unittest.TestCase):
    def test_the_trade_asks_the_sound_once_the_gold_has_moved(self):
        # BARTER-UI-ICONS-62: the Barter window's Offer (bw_offer): the things moved, then the gold, then the sound
        trade = body((SRC / 'aw_dialwin.c').read_text(encoding='utf-8'), 'static void bw_offer(void){')
        i = trade.index('AW_MwscriptMerchantPaid(speaker_record,speaker_reference,-balance)')
        self.assertLess(trade.index('AW_MwscriptTrade('), i)
        self.assertLess(i, trade.index(CALL))
        self.assertLess(trade.index(CALL), trade.index('barter_disposition(1);'))
        self.assertEqual(trade.count(CALL), 1)
        self.assertNotIn('Item Gold Up', trade[:i])   # a refusal before the trade is silent

    def test_the_sound_table_gives_the_trade_its_own_route(self):
        routes = json.loads((ROOT / 'config' / 'sound-parity.json').read_text(encoding='utf-8'))['routes']
        by_key = {r['key']: r for r in routes}
        trade = by_key['barter-trade']
        self.assertEqual(trade['state'], 'plays')
        self.assertEqual(trade['match'], [{'kind': 'OPENMW', 'id': 'Item Gold Up', 'where': 'tradewindow\\.cpp'}])
        self.assertEqual(trade['plays_at'], [['engine/aga/src/aw_dialwin.c', CALL]])
        services = by_key['dialogue-services']
        self.assertEqual(services['state'], 'missing')
        self.assertNotIn('tradewindow', json.dumps(services['match']))
        self.assertNotIn('a trade closed', services['event'])
        self.assertIn('DIALOGUE-SERVICE-SOUNDS-SILENT-73', services['register'])
        keys = [r['key'] for r in routes]
        self.assertLess(keys.index('barter-trade'), keys.index('dialogue-services'))   # the first match takes a use
        page = (ROOT / 'docs' / 'SOUND_PARITY.md').read_text(encoding='utf-8')
        self.assertIn('| `barter-trade` | A trade on the Barter page closed: an offer accepted, a purchase or a sale |', page)


if __name__ == '__main__':
    unittest.main()
