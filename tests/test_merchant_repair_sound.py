# SPDX-License-Identifier: GPL-3.0-only
"""A merchant's Repair sounds as the original's: "Repair" once the listed item is mended, before the gold is paid and the
list is drawn again (DIALOGUE-SERVICE-SOUNDS-SILENT-73; OpenMW 0.53 apps/openmw/mwgui/merchantrepair.cpp
onRepairButtonClick 157-169: the charge set to full, the Repair sound, the gold taken and put into the merchant's pool,
the list again). The dialogue window's Repair page (engine/aga/src/aw_dialwin.c mend) asks it through the inventory
window's sound player (aw_worldui_sound: the record's own sound, aw_mwhost.c ui_sound), as the Barter page's trade asks
"Item Gold Up" (tests/test_barter_trade_sound.py); a purse too short stays silent, as OpenMW's returns before anything.
The sound table (config/sound-parity.json, docs/SOUND_PARITY.md) gives the merchant's repair a route of its own that
plays, before the dialogue's other services, which stay missing under the same register entry (a spell bought, a spell
made, a guild guide's travel). Before this change the repair was silent and the table had no such route; this test
fails there."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'


def body(text, start):
    """The function that starts with START, to its closing brace at column 0."""
    i = text.index(start)
    return text[i:text.index('\n}', i) + 2]


CALL = 'if(aw_worldui_sound)(void)aw_worldui_sound("Repair");'


class MerchantRepairSoundTests(unittest.TestCase):
    def test_the_repair_asks_the_sound_once_the_item_is_mended(self):
        text = re.sub(r'/\*.*?\*/', '', (SRC / 'aw_dialwin.c').read_text(encoding='utf-8'), flags=re.S)
        mend = body(text, 'static void mend(int k){')
        i = mend.index('if(AW_MwscriptMendCopy(wares[k].id,wares[k].row,1)){')
        self.assertLess(i, mend.index(CALL))
        self.assertLess(mend.index(CALL), mend.index('AW_MwscriptPlayerGold(-ware_price[k]);'))
        self.assertLess(mend.index(CALL), mend.index('repair_open();'))
        self.assertEqual(mend.count(CALL), 1)
        self.assertNotIn('Repair', mend[:i])   # a purse too short returns before anything, silent

    def test_the_sound_table_gives_the_repair_its_own_route(self):
        routes = json.loads((ROOT / 'config' / 'sound-parity.json').read_text(encoding='utf-8'))['routes']
        by_key = {r['key']: r for r in routes}
        repair = by_key['merchant-repair']
        self.assertEqual(repair['state'], 'plays')
        self.assertEqual(repair['match'], [{'kind': 'OPENMW', 'id': 'Repair', 'where': 'merchantrepair\\.cpp'}])
        self.assertEqual(repair['plays_at'], [['engine/aga/src/aw_dialwin.c', CALL]])
        services = by_key['dialogue-services']
        self.assertEqual(services['state'], 'missing')
        self.assertNotIn('merchantrepair', json.dumps(services['match']))
        self.assertNotIn('repair', services['event'])
        self.assertIn('DIALOGUE-SERVICE-SOUNDS-SILENT-73', services['register'])
        keys = [r['key'] for r in routes]
        self.assertLess(keys.index('merchant-repair'), keys.index('dialogue-services'))   # the first match takes a use
        page = (ROOT / 'docs' / 'SOUND_PARITY.md').read_text(encoding='utf-8')
        self.assertIn("| `merchant-repair` | A merchant's Repair service: a weapon or armour piece repaired for gold |", page)


if __name__ == '__main__':
    unittest.main()
