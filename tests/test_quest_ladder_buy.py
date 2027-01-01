# SPDX-License-Identifier: GPL-3.0-only
"""The quest verdict's buy stage (DBG-BARTER-BUY-BY-SCRIPT-75; MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75): a ware bought on a
merchant's Barter page with dbg barter buy is played, never an intervention, while the same ware given (give-items)
holds its stage only as an intervention. The runs below are console logs written the way the step executor and the
word print them (tools/quest_ladder.py STEP, START, DONE; engine/aga/src/aw_barter_rules.c the word's lines), for a
quest of two stages: the start and the stage that gets the book Caius asks for before the report (rung 12, the copy of
Progress of Truth). Before this change tools/quest_ladder.py had no buy stage: a buy stage's verdict raised, and a rung
could only be held by the book given; these tests fail there."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))

import quest_ladder as ql  # noqa: E402

NAME = 'quests/test/buy_the_truth_book'
START = {'id': 'start', 'kind': 'start', 'lines': (), 'state': (), 'master': 'a save in front of the bookseller'}
BUY = {'id': 'truthbook', 'kind': 'buy', 'speaker': 'jobasha', 'item': 'bk_progressoftruth',
       'master': 'NPC jobasha, a bookseller (Barter: books): bk_progressoftruth on his page'}
GIVE = {'id': 'truthbook', 'kind': 'prep', 'what': 'a copy of Progress of Truth given (give-items)'}

DONE = ('barter: buy: done: 1 bk_progressoftruth ("Progress of Truth") from Jobasha (reference 12345) for 60 gold '
        '(each 60), gold 300 -> 240, carried 0 -> 1, the merchant\'s gold 1000 -> 1060; the Barter page closed')
ONE = ('barter: buy: 1 of 1: bk_progressoftruth "Progress of Truth" for 60 gold (the page asks 60), gold 300 -> 240, '
       'carried 0 -> 1')
SHORT = ('barter: buy: REFUSED: not enough gold: bk_progressoftruth "Progress of Truth" costs 60 gold, the player has 50 '
         '(the page\'s own refusal); 0 of 1 bought for 0 gold, gold 50 -> 50, carried 0 -> 0; the Barter page closed')


def log(steps):
    """A run's console log: STEPS [(text, state, [output lines])], each step's output before its completion line."""
    out = ['dbgscript %s.awdbg started: %d steps from awdbg/%s.awdbg' % (NAME, len(steps), NAME)]
    for k, (text, state, said) in enumerate(steps, 1):
        out += said
        out.append('batch q step %d/%d %s in 0.1 s: %s' % (k, len(steps), state, text))
    failed = [s for s in steps if s[1] != 'completed']
    out.append('dbgscript %s.awdbg done: %s %d steps' % (NAME, 'failed' if failed else 'completed', len(steps)))
    return out


def bought(done=DONE, wait_state='completed', extra=(), said=None):
    """The buy stage's steps: the walk up and the talk, the word and its lines (SAID, else ONE and DONE), the wait for
    its done line (WAIT_STATE), EXTRA, the book read carried."""
    return [('echo ladder start: in front of the bookseller', 'completed', []),
            ('echo ladder truthbook: a copy of Progress of Truth bought on Jobasha\'s Barter page', 'completed', []),
            ('dbg interact ref 12345 walk', 'completed', ['interact: done: dialogue opened: Jobasha']),
            ('dbg barter buy bk_progressoftruth', 'completed', said if said is not None else [ONE, done]),
            ('waitfor line "barter: buy: done: 1 bk_progressoftruth " timeout 10', wait_state, []),
            *extra,
            ('waitfor item bk_progressoftruth >= 1 timeout 10', 'completed', [])]


def given():
    return [('echo ladder start: in front of the bookseller', 'completed', []),
            ('echo ladder truthbook: a copy of Progress of Truth given (give-items)', 'completed', []),
            ('player->additem bk_progressoftruth 1', 'completed', []),
            ('waitfor item bk_progressoftruth >= 1 timeout 10', 'completed', [])]


def verdict(steps, second=BUY):
    run = ql.read_run(log(steps), NAME)
    quest = {'title': 'a copy of Progress of Truth for the report to Caius', 'stages': (START, second)}
    return ql.Verdict(quest, run).judge()


class BuyStageTests(unittest.TestCase):
    def test_a_purchase_on_the_barter_page_is_played(self):
        v = verdict(bought())
        self.assertEqual(v.result(), 'PASS', v.lines())
        self.assertEqual(v.purchases, [('truthbook', '1 bk_progressoftruth', 'Jobasha', 60)])
        self.assertIn('; purchases played: truthbook (1 bk_progressoftruth from Jobasha for 60 gold)', v.result_line())
        self.assertNotIn('debug interventions', v.result_line())
        self.assertEqual(v.as_json()['purchases'], [{'stage': 'truthbook', 'bought': '1 bk_progressoftruth',
                                                     'from': 'Jobasha', 'paid': 60}])

    def test_the_same_book_given_is_an_intervention(self):
        # the rung that buys instead of gives: given, its stage is held only by the declared intervention
        v = verdict(given(), GIVE)
        self.assertEqual(v.result(), 'INTERVENED')
        self.assertIn('stage truthbook by give-items (needs: no capability named)', v.result_line())

    def test_a_ware_given_in_a_buy_stage_stays_an_intervention(self):
        v = verdict(bought(extra=[('player->additem bk_progressoftruth 1', 'completed', [])]))
        self.assertEqual(v.result(), 'INTERVENED')
        self.assertIn('stage truthbook by give-items', v.result_line())

    def test_a_refused_purchase_fails_the_stage_with_the_refusal(self):
        v = verdict(bought(said=[SHORT], wait_state='failed'))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('QUEST RESULT FAIL (stage truthbook, outside the ladder): step failed: waitfor line "barter: buy: '
                      'done: 1 bk_progressoftruth " timeout 10', v.result_line())
        self.assertIn('; barter: buy: REFUSED: not enough gold: bk_progressoftruth', v.result_line())

    def test_the_done_line_must_be_there_and_add_up(self):
        # no done line at all (the wait passed on something else): nothing bought
        v = verdict(bought(said=[]))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('bk_progressoftruth bought 0 of 1 on the Barter page', v.result_line())
        # the gold paid is not the gold taken
        v = verdict(bought(done=DONE.replace('gold 300 -> 240', 'gold 300 -> 300')))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('the purchase\'s sums do not hold', v.result_line())
        # the count carried did not rise
        v = verdict(bought(done=DONE.replace('carried 0 -> 1', 'carried 0 -> 0')))
        self.assertEqual(v.result(), 'FAIL')
        # from another merchant than the stage's
        v = verdict(bought(done=DONE.replace('from Jobasha', 'from Codus Callonus')))
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('bought from Codus Callonus, not jobasha', v.result_line())

    def test_a_count_and_several_wares(self):
        two = DONE.replace('done: 1 bk_progressoftruth', 'done: 2 bk_progressoftruth').replace(
            'for 60 gold (each 60), gold 300 -> 240, carried 0 -> 1', 'for 119 gold (the first 60, the last 59), gold '
            '300 -> 181, carried 0 -> 2')
        spec = dict(BUY, count=2)
        self.assertEqual(verdict(bought(done=two), spec).result(), 'PASS')
        self.assertEqual(verdict(bought(), spec).result(), 'FAIL')   # one of two
        potions = ('barter: buy: done: 10 p_restore_health_s ("Restore Health") from Jobasha (reference 12345) for 300 '
                   'gold (each 30), gold 600 -> 300, carried 0 -> 10, the merchant\'s gold 1000 -> 1300; the Barter page '
                   'closed')
        spec = dict(BUY, wares=(('bk_progressoftruth', 1), ('p_restore_health_s', 10)))
        v = verdict(bought(extra=[('dbg barter buy p_restore_health_s 10', 'completed', [potions])]), spec)
        self.assertEqual(v.result(), 'PASS', v.lines())
        self.assertEqual([p[1] for p in v.purchases], ['1 bk_progressoftruth', '10 p_restore_health_s'])

    def test_the_merchant_walked_up_to_in_the_stage(self):
        spec = dict(BUY, from_map='vfq011')
        self.assertEqual(verdict(bought(), spec).result(), 'FAIL')   # no alive and map steps
        extra = [('waitfor alive "jobasha"', 'completed', []), ('assert map vfq011', 'completed', [])]
        steps = bought()
        steps[2:2] = extra
        self.assertEqual(verdict(steps, spec).result(), 'PASS')

    @staticmethod
    def two_trades(start, end, last_read, first_read=300, reads=True):
        """The book bought from 300 to 240, then a potion from START to END, the purse read FIRST_READ before the trades
        and LAST_READ after them (the independent reads of the budget review of 2026-12-31)."""
        cost = start - end
        potion = ('barter: buy: done: 1 p_restore_health_q ("Quality Restore Health") from Jobasha (reference 12345) for %d '
                  'gold (each %d), gold %d -> %d, carried 0 -> 1, the merchant\'s gold 1060 -> %d; the Barter page closed' % (
                      cost, cost, start, end, 1060 + cost))
        steps = bought(extra=[('dbg barter buy p_restore_health_q', 'completed', [potion])])
        if reads:
            steps.insert(2, ('player->getitemcount gold_001', 'completed', ['getitemcount gold_001 -> %d' % first_read]))
            steps.append(('player->getitemcount gold_001', 'completed', ['getitemcount gold_001 -> %d' % last_read]))
        return steps

    TWO = dict(BUY, wares=(('bk_progressoftruth', 1), ('p_restore_health_q', 1)), merchant_gold=1000)
    KEEPS = dict(TWO, reserve=33)

    def test_the_purse_runs_on_from_trade_to_trade_and_keeps_the_reserve(self):
        # 300 -> 240 -> 33: one purse, and 33 of it stays
        v = verdict(self.two_trades(240, 33, 33), self.KEEPS)
        self.assertEqual(v.result(), 'PASS', v.lines())
        # 300 -> 240 -> 32: one purse, one gold under the reserve; a stage that names none is not held to one
        v = verdict(self.two_trades(240, 32, 32), self.KEEPS)
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('a trade left the player 32 gold, under the reserve of 33 this stage keeps', v.result_line())
        self.assertEqual(verdict(self.two_trades(240, 32, 32), self.TWO).result(), 'PASS')

    def test_a_trade_that_starts_from_a_purse_no_trade_left_fails(self):
        # 300 -> 240, then 241 -> 33, the reads 300 and 32: the prices add up to the reads and every line to itself
        for spec in (self.TWO, self.KEEPS):
            v = verdict(self.two_trades(241, 33, 32), spec)
            self.assertEqual(v.result(), 'FAIL')
            self.assertIn('a trade does not start from the player\'s purse of 240 gold that the trade before it left: barter: '
                          'buy: done: 1 p_restore_health_q', v.result_line())

    def test_the_first_and_the_last_trade_are_held_to_the_independent_reads(self):
        # both reads one gold off, their difference right: the first trade does not start from the purse read
        v = verdict(self.two_trades(240, 33, 34, first_read=301), self.TWO)
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('a trade does not start from the player\'s purse of 301 gold that getitemcount read before the trades',
                      v.result_line())
        # the read after alone off: the sum already says so
        v = verdict(self.two_trades(240, 33, 34), self.TWO)
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('the player\'s purse fell by 266 gold (getitemcount 300 -> 34), not by the 267', v.result_line())

    def test_a_reserve_alone_asks_for_the_reads(self):
        spec = {k: v for k, v in self.KEEPS.items() if k != 'merchant_gold'}
        self.assertEqual(verdict(self.two_trades(240, 33, 33), spec).result(), 'PASS')
        self.assertEqual(verdict(self.two_trades(240, 32, 32), spec).result(), 'FAIL')
        v = verdict(self.two_trades(240, 33, 33, reads=False), spec)
        self.assertEqual(v.result(), 'FAIL')
        self.assertIn('the player\'s purse is not read before and after the trades', v.result_line())

    def test_the_lines_are_the_words_own(self):
        # the verdict reads the lines the word prints: the pattern the engine's rules write (aw_barter_rules.c)
        rules = (ROOT / 'engine' / 'aga' / 'src' / 'aw_barter_rules.c').read_text(encoding='utf-8')
        rules = re.sub(r'"\s*\n\s*"', '', rules)   # the C strings joined across their lines
        self.assertIn('"barter: buy: done: %d %s (\\"%s\\") from %s (reference %lu) for %ld gold (%s), gold %ld -> %ld, '
                      'carried %ld -> %ld, the merchant\'s gold %ld -> %ld; the Barter page closed"', rules)
        self.assertIn('"barter: buy: REFUSED: %s; %d of %d bought for %ld gold', rules)
        self.assertTrue(ql.BUY_DONE.match(DONE))
        self.assertTrue(ql.BUY_FAILED.match(SHORT))
        self.assertTrue(ql.BUY_FAILED.match('barter: REFUSED: start or load a game first'))


if __name__ == '__main__':
    unittest.main()
