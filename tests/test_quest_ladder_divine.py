"""Rung 27's way back from Tel Fyr by Divine Intervention (MSQ-ALT-ROUTE-DIVINE-INTERVENTION-75): the variant
quests/main/from_corprus_cured_to_caius_recalled_divine beside the rung's swim, over the same saves (corprus_cured to
caius_recalled). Caius's Scroll of Divine Intervention is cast on Divayth Fyr's floor of the Hall of Fyr once dbg mark
spell has said that the scripts allow teleporting and that the search leads to Wolverine Hall's DivineMarker (reference
270723, cell 18,3); from the marker the rung's own last three legs to the hall's Mages Guild, its guild guide to
Balmora, the scroll bought again on Galbedir's Barter page (the gold read before and after), then Caius as in the rung.
The run model is tests/quest_ladder_data.py DivineRun; the rung's own tests are tests/test_quest_ladder.py
CaiusRecalledTests (reached as tql.NAME, never imported, so that discovery runs each once)."""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / p) for p in ('tests', 'tools', 'src')]
import quest_ladder_data as qld  # noqa: E402
import test_quest_ladder as tql  # noqa: E402
from quest_ladder_data import (CURED, MERCHANT_GOLD, RECALLED, RECALLED_TALKS, ROOT, WARES, chain_lines,  # noqa: E402
                               held_by, judge, ladder_chain, ledger, ledger_points, paid, ql, saved_gold, script_lines,
                               stage_fare)

DIVINE = RECALLED + '_divine'
DIVINE_MARKER = 270723
MAIN = ROOT / 'tests' / 'macros' / 'quests' / 'main'
CAST = MAIN / 'seg_divine_to_wolverine_hall.awdbg'
BUY = MAIN / 'seg_buy_galbedir_divine.awdbg'


def divine_pass():
    """The variant's pass: the road's seven legs walked (the shrine's three, the guild guide's one, Caius's three), the
    scroll cast, the guide ridden, the scroll bought again."""
    return held_by([], 'the road 7 legs, 7 without a teleport; magic items cast: divine (sc_divineintervention); '
                       'services used: guideback (Travel to Balmora, Guild of Mages, %d gold); purchases played: '
                       'scrollbuy (1 sc_divineintervention from Galbedir for %d gold)' % (
                           stage_fare(DIVINE, 'guideback'), paid('galbedir', 'sc_divineintervention', 1, DIVINE)))


def library():
    import macro_library as ml
    return ml, ml.Library(ROOT)


class DivineInterventionTests(unittest.TestCase):
    """The variant as a waypoint entry, its route, its verdict, its gold and its place in the chain and the chart."""

    SAVED = tql.CaiusRecalledTests.SAVED

    def run_divine(self, saved=None, **kw):
        kw.setdefault('talks', RECALLED_TALKS)
        return qld.DivineRun(quest=DIVINE, total=qld.DIVINE_STEPS, saved=saved or self.SAVED, **kw).log()

    def assertFailsAt(self, lines, stage, *words):
        v, line = judge(lines)
        self.assertIsNotNone(v, 'no run read')
        self.assertTrue(line.startswith('QUEST RESULT FAIL (stage %s, ' % stage), '%s\n%s' % ('\n'.join(v.lines()), line))
        for w in words:
            self.assertIn(w, line)
        return line

    def test_the_variant_starts_and_keeps_the_rungs_saves(self):
        ml, lib = library()
        e, rung = lib.get(DIVINE), lib.get(RECALLED)
        self.assertEqual(e['errors'], [])
        self.assertEqual(e['header']['start'], {'kind': 'save', 'save': 'corprus_cured', 'from': CURED})
        self.assertEqual(e['header']['start'], rung['header']['start'])
        self.assertEqual(e['header']['saves'], rung['header']['saves'])
        self.assertEqual(ladder_chain(DIVINE), ladder_chain(RECALLED)[:-1] + [DIVINE])
        steps = chain_lines(ROOT / 'tests' / 'macros' / (DIVINE + '.awdbg'))
        marks = [re.match(r'^echo ladder ([a-z]+):', t).group(1) for _, t in steps if t.startswith('echo ladder ')]
        order = [m for i, m in enumerate(marks) if not i or marks[i - 1] != m]
        self.assertEqual(order, [s['id'] for s in ql.QUESTS[DIVINE]['stages']])
        self.assertEqual(sum(1 for _, t in steps if not t.startswith('on ')), qld.DIVINE_STEPS)
        # the rung's stages, the cast in place of the swim, the scroll bought after the guide
        rung_ids = [s['id'] for s in ql.QUESTS[RECALLED]['stages']]
        self.assertEqual(order, rung_ids[:1] + ['divine', 'shrineroad'] + rung_ids[2:4] + ['scrollbuy'] + rung_ids[4:])
        self.assertEqual(ql.QUESTS[DIVINE]['variant_of'], RECALLED)
        for sid in rung_ids[2:4] + rung_ids[4:]:
            self.assertIs([s for s in ql.QUESTS[DIVINE]['stages'] if s['id'] == sid][0],
                          [s for s in ql.QUESTS[RECALLED]['stages'] if s['id'] == sid][0], sid)

    def test_the_chain_places_it_as_the_rungs_variant(self):
        import main_chain
        ml, lib = library()
        data = main_chain.load(ROOT)
        rung = [r for r in data['rungs'] if r['entry'] == RECALLED][0]
        self.assertEqual([v['entry'] for v in rung['variants']], [DIVINE])
        self.assertIn('swim', rung['variants'][0]['why'])
        self.assertEqual(main_chain.problems(lib, data), [])
        # the swim stays the rung: the next rung starts from the rung's save, named by the rung
        nxt = [r for r in data['rungs'] if r['rung'] == rung['rung'] + 1][0]
        self.assertEqual(lib.get(nxt['entry'])['header']['start']['from'], RECALLED)

    def test_the_route_is_played_without_a_shortcut(self):
        texts = [x for _, x in chain_lines(ROOT / 'tests' / 'macros' / (DIVINE + '.awdbg'))]
        self.assertEqual([x for x in texts if re.search(r'^dbg (goto|interact) .*\s(tp|auto|fly)\b', x) or
                          x.startswith(('tp ', 'dbg tp', 'dbg travel ride 1', 'aw_inventory', 'aw_magic',
                                        'dbg cast now', 'player->additem', 'dbg give', 'coc '))], [])
        way = [x for x in texts if x.startswith(('dbg interact ref ', 'waitfor map ', 'dbg travel ride', '+attack'))]
        self.assertEqual(way, [
            '+attack', 'waitfor map vf2380 timeout 300',
            'dbg interact ref 47976 walk path', 'waitfor map ri3b3af8cbbc timeout 300',
            'dbg interact ref 479599 walk path', 'waitfor map ri1fde52a8fa timeout 300',
            'dbg interact ref 361234 walk path', 'waitfor map rib0a7ba650e timeout 300',
            'dbg interact ref 385404 walk path', 'dbg travel ride balmora guild of mages',
            'waitfor map bmmages timeout 300', 'dbg interact ref 67621 walk path',
            'dbg interact ref 41910 walk path', 'waitfor map balmora timeout 300',
            'dbg interact ref 32637 walk path', 'waitfor map bmcaius timeout 300', 'dbg interact ref 67647 walk path'])
        # no swim, no road point: the cast is the way out of Tel Fyr
        self.assertFalse([x for x in texts if x.startswith('dbg goto point ') or '370712' in x or '370824' in x])

    def test_where_it_leads_is_read_before_the_scroll_is_spent(self):
        steps = [t for _, t in script_lines(CAST)]
        cast = steps.index('+attack')
        self.assertLess(steps.index('waitfor line "Teleporting allowed by the scripts" timeout 10'), cast)
        self.assertLess(steps.index('waitfor line "(marker %d, " timeout 10' % DIVINE_MARKER), cast)
        # each wait after its own dbg mark spell (a line wait sees only the step before it)
        for want in ('waitfor line "Teleporting allowed by the scripts" timeout 10',
                     'waitfor line "(marker %d, " timeout 10' % DIVINE_MARKER):
            self.assertEqual(steps[steps.index(want) - 1], 'dbg mark spell')
        # the scroll selected with the Magic window's keys, cast with magic readied and the HUD off; the map before the
        # load, the readied hands put away
        self.assertEqual(steps[cast - 4:cast + 6], [
            'waitfor line "magic: select: done: sc_divineintervention " timeout 10', 'sleep 1', 'dbg ready magic',
            'waitfor line "dbg ready: magic: OK" timeout 30', '+attack',
            'waitfor line "Used Scroll of Divine Intervention (cast once): " timeout 30', '-attack',
            'waitfor map vf2380 timeout 300', 'waitfor loaded timeout 300', 'dbg ready none'])
        hud = [t for t in steps[:cast] if t.startswith('dbg hud ')]
        self.assertEqual(hud[-1], 'dbg hud off')
        spec = [s for s in ql.QUESTS[DIVINE]['stages'] if s['id'] == 'divine'][0]
        self.assertEqual((spec['kind'], spec['item'], spec['map'], spec['to']),
                         ('cast', 'sc_divineintervention', 'ri7f818982ea', 'vf2380'))

    def test_the_marker_row_is_the_tables_landing(self):
        # the cast segment's and the entry's place rows of the marker: its master position (global), the map's local
        # (the global over 4 less vf2380's origin, read from the rung's row of door 47976 in the same map) and the
        # facing the image's table gives (the engine's yaw 90 for the marker's rotation 0); the model's answer lands 32
        # above its feet (tools/intervention_markers.py LIFT)
        import intervention_markers as im
        rung = (ROOT / 'tests' / 'macros' / (RECALLED + '.awdbg')).read_text(encoding='utf-8')
        door = re.search(r'^#% place: map vf2380 .* local (\S+) (\S+) (\S+) global (\S+) (\S+) (\S+) ref 47976 ', rung,
                         re.M)
        origin = [float(door.group(4 + k)) / 4 - float(door.group(1 + k)) for k in range(2)]
        for path in (CAST, ROOT / 'tests' / 'macros' / (DIVINE + '.awdbg')):
            text = path.read_text(encoding='utf-8')
            m = re.search(r'^#% place: map vf2380 exterior base cell "18,3" region "Azura\'s Coast Region" local (\S+) '
                          r'(\S+) (\S+) global (\S+) (\S+) (\S+) facing 90 tilt 0 ref ' + str(DIVINE_MARKER) +
                          r' object divinemarker$', text, re.M)
            self.assertTrue(m, path)
            loc, glob = [float(v) for v in m.group(1, 2, 3)], [float(v) for v in m.group(4, 5, 6)]
            self.assertEqual((im.grid(glob[0]), im.grid(glob[1])), (18, 3))
            for k in range(2):
                self.assertAlmostEqual(loc[k], glob[k] / 4 - origin[k], delta=0.06)
            self.assertAlmostEqual(loc[2], glob[2] / 4, delta=0.06)
            self.assertEqual(qld.DIVINE_MARKER, DIVINE_MARKER)
            land = re.search(r'map global (\S+) (\S+) (\S+), facing (\S+)\)', qld.DIVINE_LEADS[0])
            self.assertAlmostEqual(float(land.group(3)) - im.LIFT, glob[2], delta=0.06)
            self.assertEqual(float(land.group(4)), 90.0)
        # the ring search from the Onyx Hall's door outdoors (grid cell 15,1): Wolverine Hall's marker on ring 6,
        # Ebonheart's (cell 1,-13) on ring 28
        self.assertEqual(im.ring(18 - 15, 3 - 1)[0], 6)
        self.assertEqual(im.ring(1 - 15, -13 - 1)[0], 28)

    def test_the_variant_passes(self):
        lines = self.run_divine()
        v, line = judge(lines)
        self.assertEqual(line, divine_pass(), '\n'.join(v.lines()))
        self.assertIn('Used Scroll of Divine Intervention (cast once): 1 effects, 0 left.', lines)
        # the shrine's outer door walked to from the marker, in the map the cast landed in; nothing teleported
        self.assertTrue([x for x in lines if x.startswith('interact: done: door used: ex_imp_loaddoor_02 (reference '
                                                          '47976); ') and '; waypoint-assisted; ' in x])
        self.assertFalse([x for x in lines if 'teleport-assisted' in x])
        # the gold read before and after the purchase, lower by its price
        price = paid('galbedir', 'sc_divineintervention', 1, DIVINE)
        reads = [int(x.rsplit(' ', 1)[1]) for x in lines if x.startswith('getitemcount gold_001 -> ')]
        self.assertEqual(reads[2] - reads[3], price)
        self.assertIn('the merchant\'s gold %d -> %d' % (MERCHANT_GOLD['galbedir'], MERCHANT_GOLD['galbedir'] + price),
                      '\n'.join(lines))

    def test_the_price_and_the_purse(self):
        # the scroll on Galbedir's page at the ladder's terms (aw_dial.c AW_DialTradePrice): 71 gold, more than three
        # quarters of its value 63; the ledger takes it after the guide's fare and before Caius's 750
        price = paid('galbedir', 'sc_divineintervention', 1, DIVINE)
        self.assertEqual(price, 71)
        self.assertGreaterEqual(price, int(0.75 * WARES['galbedir']['sc_divineintervention'][1]))
        self.assertEqual(MERCHANT_GOLD['galbedir'], 900)
        spec = [s for s in ql.QUESTS[DIVINE]['stages'] if s['id'] == 'scrollbuy'][0]
        self.assertEqual(spec['merchant_gold'], MERCHANT_GOLD['galbedir'])
        rows = dict(ledger(DIVINE))
        self.assertNotIn(RECALLED, rows)
        mine =[(st, c) for st, c, _, _ in rows[DIVINE]]
        fare = stage_fare(DIVINE, 'guideback')
        self.assertEqual(mine, [('guideback', -fare), ('scrollbuy', -price), ('operative', 750)])
        start = saved_gold(DIVINE)
        self.assertEqual(start, saved_gold(RECALLED))
        points = ledger_points(DIVINE)
        self.assertEqual(points[(DIVINE, 'recalledkept')], start - fare - price + 750)
        self.assertEqual(points[(DIVINE, 'recalledkept')],
                         ledger_points(RECALLED)[(RECALLED, 'recalledkept')] - price)
        # each entry reads its own purse after the load; the kept segment both call reads none
        text = (ROOT / 'tests' / 'macros' / (DIVINE + '.awdbg')).read_text(encoding='utf-8')
        self.assertIn('assert item gold_001 >= %d\n' % points[(DIVINE, 'recalledkept')], text)
        self.assertIn('assert item gold_001 >= %d\n' % ledger_points(RECALLED)[(RECALLED, 'recalledkept')],
                      (ROOT / 'tests' / 'macros' / (RECALLED + '.awdbg')).read_text(encoding='utf-8'))
        self.assertFalse([t for _, t in script_lines(MAIN / 'seg_kept_caius_recalled.awdbg') if 'gold_001' in t])
        # the purchase's gold read before and after it (the verdict's merchant_purse)
        steps = [t for _, t in script_lines(BUY)]
        buy = steps.index('dbg barter buy sc_divineintervention 1')
        reads = [i for i, t in enumerate(steps) if t == 'player->getitemcount gold_001']
        self.assertTrue(reads and reads[0] < buy < reads[-1], reads)

    def test_teleporting_disabled_fails_before_the_scroll_is_spent(self):
        lines = self.run_divine(teleporting=False)
        self.assertFailsAt(lines, 'divine', 'waitfor line "Teleporting allowed by the scripts"')
        self.assertFalse([x for x in lines if x.startswith('Used Scroll of Divine Intervention')])

    def test_another_marker_fails_before_the_scroll_is_spent(self):
        lines = self.run_divine(leads=qld.EBONHEART_LEADS)
        self.assertFailsAt(lines, 'divine', 'waitfor line "(marker 270723, "')
        self.assertFalse([x for x in lines if x.startswith('Used Scroll of Divine Intervention')])

    def test_no_scroll_carried_fails_at_the_cast(self):
        saved = dict(self.SAVED, items=dict(self.SAVED['items'], sc_divineintervention=0))
        self.assertFailsAt(self.run_divine(saved=saved), 'divine', 'assert item sc_divineintervention >= 1')

    def test_galbedir_without_the_scroll_fails_the_purchase(self):
        wares = {k: v for k, v in WARES['galbedir'].items() if k != 'sc_divineintervention'}
        with mock.patch.dict(WARES, {'galbedir': wares}):
            lines = self.run_divine()
        self.assertFailsAt(lines, 'scrollbuy', 'barter: buy: done: 1 sc_divineintervention')

    def test_a_purse_that_does_not_fall_by_the_price_fails_the_purchase(self):
        # the fourth gold read of the run is the one after the purchase (the guide's two come first)
        gold = saved_gold(DIVINE) - stage_fare(DIVINE, 'guideback')
        lines = self.run_divine(change={('player->getitemcount gold_001', 4): {'out': [
            'getitemcount gold_001 -> %d' % gold]}})
        self.assertFailsAt(lines, 'scrollbuy', 'the player\'s purse fell by 0 gold')

    def test_the_chart_shows_it_as_a_check_of_its_row(self):
        ml, lib = library()
        self.assertNotIn(DIVINE, ml.chart_cover(ql))
        self.assertIn(RECALLED, ml.chart_cover(ql))
        it = [x for x in ml.chart_rows(lib, rows=[]) if x['row']['id'] == 'prophecies'][0]
        self.assertIn(RECALLED, it['rungs'])
        self.assertNotIn(DIVINE, it['rungs'])
        self.assertEqual([(c['check']['id'], c['rungs']) for c in it['checks']], [('divine', [DIVINE])])


if __name__ == '__main__':
    unittest.main()
