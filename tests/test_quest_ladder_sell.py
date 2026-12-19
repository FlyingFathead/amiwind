# SPDX-License-Identifier: GPL-3.0-only
"""The quest verdict's sell stage (DBG-BARTER-SELL-BY-SCRIPT-75; MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): a thing sold on a
merchant's Barter page with dbg barter sell is played, never an intervention, while gold given instead (give-items)
holds its stage only as an intervention. The runs below are console logs written the way the step executor and the word
print them (tools/quest_ladder.py STEP, START, DONE; engine/aga/src/aw_barter_rules.c the word's lines), for a quest of
two stages: the start and a stage that sells two diamonds to Ra'Virr in Balmora for the gold a purchase needs later.
Before this change tools/quest_ladder.py had no sell stage: a sell stage's verdict raised; these tests fail there."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))

import quest_ladder as ql  # noqa: E402

NAME = 'quests/test/sell_two_diamonds'
START = {'id': 'start', 'kind': 'start', 'lines': (), 'state': (), 'master': 'a save in front of the trader'}
SELL = {'id': 'diamonds', 'kind': 'sell', 'speaker': "ra'virr", 'item': 'ingred_diamond_01', 'count': 2,
        'master': "NPC ra'virr, a trader in Balmora (Barter: ingredients among others, 600 gold)"}
GIVE = {'id': 'diamonds', 'kind': 'prep', 'what': 'the gold of two diamonds given (give-items)'}

DONE = ('barter: sell: done: 2 ingred_diamond_01 ("Diamond") to Ra\'Virr (reference 132059) for 375 gold (the first '
        '187, the last 188), gold 300 -> 675, carried 2 -> 0, the merchant\'s gold 600 -> 225; the Barter page closed')
ONE = ('barter: sell: 1 of 2: ingred_diamond_01 "Diamond" for 187 gold (the page offers 187), gold 300 -> 487, carried '
       '2 -> 1, the merchant\'s gold 600 -> 413')
TWO = ('barter: sell: 2 of 2: ingred_diamond_01 "Diamond" for 188 gold (the page offers 188), gold 487 -> 675, carried '
       '1 -> 0, the merchant\'s gold 413 -> 225')
POOR = ('barter: sell: REFUSED: merchant cannot pay: ingred_diamond_01 "Diamond" sells for 188 gold, Ra\'Virr (reference '
        '132059) has 40 (the page\'s own refusal, sBarterDialog2); 1 of 2 sold for 187 gold, gold 300 -> 487, carried '
        '2 -> 1, the merchant\'s gold 227 -> 40; the Barter page closed')


def log(steps):
    """A run's console log: STEPS [(text, state, [output lines])], each step's output before its completion line."""
    out = ['dbgscript %s.awdbg started: %d steps from awdbg/%s.awdbg' % (NAME, len(steps), NAME)]
    for k, (text, state, said) in enumerate(steps, 1):
        out += said
        out.append('batch q step %d/%d %s in 0.1 s: %s' % (k, len(steps), state, text))
    failed = [s for s in steps if s[1] != 'completed']
    out.append('dbgscript %s.awdbg done: %s %d steps' % (NAME, 'failed' if failed else 'completed', len(steps)))
    return out


def sold(done=DONE, wait_state='completed', extra=(), said=None):
    """The sell stage's steps: the walk up and the talk, the word and its lines (SAID, else ONE, TWO and DONE), the
    wait for its done line (WAIT_STATE), EXTRA."""
    return [('echo ladder start: in front of the trader', 'completed', []),
            ('echo ladder diamonds: two diamonds sold on Ra\'Virr\'s Barter page', 'completed', []),
            ('dbg interact ref 132059 walk', 'completed', ['interact: done: dialogue opened: Ra\'Virr']),
            ('dbg barter sell ingred_diamond_01 2', 'completed', said if said is not None else [ONE, TWO, done]),
            ('waitfor line "barter: sell: done: 2 ingred_diamond_01 " timeout 10', wait_state, []),
            *extra]


def given():
    return [('echo ladder start: in front of the trader', 'completed', []),
            ('echo ladder diamonds: the gold of two diamonds given (give-items)', 'completed', []),
            ('player->additem gold_001 375', 'completed', [])]


def verdict(steps, second=SELL):
    run = ql.read_run(log(steps), NAME)
    quest = {'title': 'the gold of two diamonds for the next purchase', 'stages': (START, second)}
    return ql.Verdict(quest, run).judge()


class SellStageTests(unittest.TestCase):
    def test_a_sale_on_the_barter_page_is_played(self):
        v = verdict(sold())
        self.assertEqual(v.result(), 'PASS', v.lines())
        self.assertEqual(v.sales, [('diamonds', '2 ingred_diamond_01', "Ra'Virr", 375)])
        self.assertIn("; sales played: diamonds (2 ingred_diamond_01 to Ra'Virr for 375 gold)", v.result_line())
        self.assertNotIn('debug interventions', v.result_line())
        self.assertNotIn('purchases played', v.result_line())
        self.assertEqual(v.as_json()['sales'], [{'stage': 'diamonds', 'sold': '2 ingred_diamond_01', 'to': "Ra'Virr",
                                                 'received': 375}])
        self.assertEqual(v.as_json()['purchases'], [])

    def test_the_gold_given_is_an_intervention(self):
        v = verdict(given(), GIVE)
        self.assertEqual(v.result(), 'INTERVENED')
        self.assertIn('stage diamonds by give-items', v.result_line())
        # and in a sell stage too
        v = verdict(sold(extra=[('player->additem gold_001 375', 'completed', [])]))
        self.assertEqual(v.result(), 'INTERVENED')
        self.assertIn('stage diamonds by give-items', v.result_line())

    def test_a_refused_sale_fails_the_stage_with_the_refusal(self):
        v = verdict(sold(said=[ONE, POOR], wait_state='failed'))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('QUEST RESULT FAIL (stage diamonds, outside the ladder): step failed: waitfor line "barter: sell: '
                      'done: 2 ingred_diamond_01 " timeout 10', v.result_line())
        self.assertIn('; barter: sell: REFUSED: merchant cannot pay: ingred_diamond_01', v.result_line())

    def test_the_done_line_must_be_there_and_add_up(self):
        v = verdict(sold(said=[]))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('ingred_diamond_01 sold 0 of 2 on the Barter page', v.result_line())
        # the gold received is not the gold added to the player's
        v = verdict(sold(done=DONE.replace('gold 300 -> 675', 'gold 300 -> 300')))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('the sale\'s sums do not hold', v.result_line())
        # nor the gold taken from the merchant's
        v = verdict(sold(done=DONE.replace('gold 600 -> 225', 'gold 600 -> 600')))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('the sale\'s sums do not hold', v.result_line())
        # the count carried did not fall
        v = verdict(sold(done=DONE.replace('carried 2 -> 0', 'carried 2 -> 2')))
        self.assertEqual(v.result(), 'FAIL')
        # to another merchant than the stage's
        v = verdict(sold(done=DONE.replace("to Ra'Virr", 'to Jobasha')))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn("sold to Jobasha, not ra'virr", v.result_line())
        # a purchase's done line is no sale
        bought = ('barter: buy: done: 2 ingred_diamond_01 ("Diamond") from Ra\'Virr (reference 132059) for 375 gold '
                  '(each 187), gold 675 -> 300, carried 0 -> 2, the merchant\'s gold 225 -> 600; the Barter page closed')
        self.assertEqual(verdict(sold(said=[bought])).result(), 'FAIL')

    def test_fewer_than_the_count_and_several_things(self):
        one = ('barter: sell: done: 1 ingred_diamond_01 ("Diamond") to Ra\'Virr (reference 132059) for 187 gold (each '
               '187), gold 300 -> 487, carried 2 -> 1, the merchant\'s gold 600 -> 413; the Barter page closed')
        self.assertEqual(verdict(sold(done=one, said=[ONE, one])).result(), 'FAIL')   # one of two
        # an id with a space, beside the diamonds
        dagger = ('barter: sell: done: 1 iron dagger ("Iron Dagger") to Ra\'Virr (reference 132059) for 6 gold (each '
                  '6), gold 675 -> 681, carried 2 -> 1, the merchant\'s gold 225 -> 219; the Barter page closed')
        spec = dict(SELL, wares=(('ingred_diamond_01', 2), ('iron dagger', 1)))
        v = verdict(sold(extra=[('dbg barter sell "iron dagger"', 'completed', [dagger])]), spec)
        self.assertEqual(v.result(), 'PASS', v.lines())
        self.assertEqual([s[1] for s in v.sales], ['2 ingred_diamond_01', '1 iron dagger'])

    def test_the_merchant_walked_up_to_in_the_stage(self):
        spec = dict(SELL, from_map='bmravirr')
        self.assertEqual(verdict(sold(), spec).result(), 'FAIL')   # no alive and map steps
        steps = sold()
        steps[2:2] = [('waitfor alive "ra\'virr"', 'completed', []), ('assert map bmravirr', 'completed', [])]
        v = verdict(steps, spec)
        self.assertEqual(v.result(), 'PASS', v.lines())
        stage, _, ok, evidence = v.report[-1]
        self.assertEqual((stage, ok), ('diamonds', True))
        for said in ('assert map bmravirr', 'interact: done: dialogue opened', 'barter: sell: done: 2 ingred_diamond_01'):
            self.assertIn(said, evidence)

    def test_the_lines_are_the_words_own(self):
        rules = (ROOT / 'engine' / 'aga' / 'src' / 'aw_barter_rules.c').read_text(encoding='utf-8')
        rules = re.sub(r'"\s*\n\s*"', '', rules)   # the C strings joined across their lines
        self.assertIn('"barter: sell: done: %d %s (\\"%s\\") to %s (reference %lu) for %ld gold (%s), gold %ld -> %ld, '
                      'carried %ld -> %ld, the merchant\'s gold %ld -> %ld; the Barter page closed"', rules)
        self.assertIn('"barter: sell: REFUSED: %s; %d of %d sold for %ld gold', rules)
        self.assertTrue(ql.SELL_DONE.match(DONE))
        self.assertFalse(ql.BUY_DONE.match(DONE))
        self.assertTrue(ql.SELL_FAILED.match(POOR))
        self.assertFalse(ql.BUY_FAILED.match(POOR))
        self.assertTrue(ql.SELL_FAILED.match('barter: REFUSED: start or load a game first'))


if __name__ == '__main__':
    unittest.main()
