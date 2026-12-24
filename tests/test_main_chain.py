# SPDX-License-Identifier: GPL-3.0-only
"""The main quest's chain of rungs (MSQ-RUNG-MAP-PAGE-75; tools/main_chain.py, tests/macros/main-chain.json).

The chain list is closed against the macro library (every rung starts from the save the rung before kept, every
entry placed once, the numbers 0 to N in order), the page docs/macros/quest-main.md draws "The chain, rung by rung"
(a heading, the table, an anchor and a block per rung, the Rung column of the entries table), the section fails when the
page is the old one, and every link in it reaches a file of the repo or an anchor of the page.
"""
import copy
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import macro_library as ml   # noqa: E402
import main_chain as mc      # noqa: E402

PAGE = ROOT / mc.PAGE
LINK = re.compile(r'\]\(([^)\s]+)\)')


def section(text):
    """The lines of the page from the chain's heading to the next heading of its own level."""
    start = text.index('## ' + mc.HEADING)
    nxt = re.search(r'^## ', text[start + 3:], re.M)
    return text[start:start + 3 + nxt.start()] if nxt else text[start:]


class ChainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = ml.Library()
        cls.data = mc.load(cls.lib.root)

    def test_the_chain_is_closed(self):
        self.assertEqual(mc.problems(self.lib, self.data), [])

    def test_the_numbers_run_from_0_without_a_gap(self):
        self.assertEqual([r['rung'] for r in self.data['rungs']], list(range(len(self.data['rungs']))))

    def test_the_counts(self):
        total, written = mc.counts(self.lib, self.data)
        self.assertEqual(total, len(self.data['rungs']))
        self.assertGreaterEqual(written, 74)
        self.assertLessEqual(written, total)

    def test_the_rungs_the_reports_use_keep_their_numbers(self):
        # the reports of the main quest's work number its legs from 1; rungs 64 to 66 and 71 to 74 are named by them
        by = {r['rung']: r['entry'] for r in self.data['rungs']}
        self.assertTrue(by[72].endswith('from_saryoni_keys_to_vivec_plan'))
        self.assertTrue(by[73].endswith('from_vivec_plan_to_ghostgate_kit'))
        self.assertTrue(by[74].endswith('from_ghostgate_kit_to_ghostgate'))
        self.assertTrue(by[5].endswith('from_sharn_errand_to_llevule_skull'))

    def refused(self, change, word):
        data = copy.deepcopy(self.data)
        change(data)
        errs = mc.problems(self.lib, data)
        self.assertTrue(any(word in e for e in errs), (word, errs))

    def test_a_gap_in_the_numbers_is_refused(self):
        self.refused(lambda d: d['rungs'].pop(3), 'number')

    def test_an_entry_placed_twice_is_refused(self):
        def twice(d):
            d['rungs'][4]['entry'] = d['rungs'][3]['entry']
        self.refused(twice, 'twice')

    def test_a_broken_link_of_saves_is_refused(self):
        def swap(d):
            d['rungs'][10], d['rungs'][11] = d['rungs'][11], d['rungs'][10]
            d['rungs'][10]['rung'], d['rungs'][11]['rung'] = 10, 11
        data = copy.deepcopy(self.data)
        swap(data)
        self.assertNotEqual(mc.problems(self.lib, data), [])

    def test_rung_1_plays_on_by_its_bridge(self):
        # rung 1's entry keeps caius_orders; its bridge starts there and keeps puzzle_box, where rung 2 starts
        r1 = self.data['rungs'][1]
        self.assertEqual(r1['bridge']['entry'], 'quests/main/from_caius_orders_to_puzzle_box')
        self.assertIn('quests/main/from_caius_orders_to_puzzle_box', mc.placed(self.data))
        self.assertEqual(mc.resolve(self.lib, self.data)[1]['bridge']['entry'], r1['bridge']['entry'])

    def test_a_bridge_that_does_not_join_both_ends_is_refused(self):
        def elsewhere(d):
            d['rungs'][2]['bridge'] = d['rungs'][1].pop('bridge')
        self.refused(elsewhere, 'a bridge plays on from where the rung\'s entry ends')
        self.refused(elsewhere, 'a bridge ends where the next rung starts')

    def test_a_bridge_is_an_entry_and_a_reason(self):
        def no_why(d):
            d['rungs'][1]['bridge']['why'] = ''
        self.refused(no_why, 'a bridge is {entry')

        def outside(d):
            d['rungs'][1]['bridge'] = {'entry': 'mechanics/saves/console_quicksave', 'why': 'x'}
        self.refused(outside, 'a bridge is {entry')

    def test_an_entry_the_list_leaves_out_is_refused(self):
        def drop(d):
            d['rungs'][20:21] = []
            for i, r in enumerate(d['rungs']):
                r['rung'] = i
        data = copy.deepcopy(self.data)
        drop(data)
        self.assertNotEqual(mc.problems(self.lib, data), [])


class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = ml.Library()
        cls.data = mc.load(cls.lib.root)
        cls.text = PAGE.read_text(encoding='utf-8')
        cls.part = section(cls.text)

    def test_the_section_is_drawn(self):
        self.assertIn('## ' + mc.HEADING, self.text)
        for r in self.data['rungs']:
            self.assertIn('<a id="%s"></a>' % mc.anchor(r['rung']), self.part, r['rung'])

    def test_the_old_page_fails(self):
        # the page before this section (the same text without it) has no heading and no rung anchor: the checks above fail
        old = self.text.replace(self.part, '')
        self.assertNotIn('## ' + mc.HEADING, old)
        self.assertEqual(re.findall(r'<a id="rung-\d+"></a>', old), [])
        self.assertNotEqual(self.part, '')

    def test_every_rung_block_has_its_parts(self):
        for r in self.data['rungs']:
            if r['entry'] and mc.real(self.lib, r['entry']):
                block = self.part.split('<a id="%s"></a>' % mc.anchor(r['rung']))[1].split('<a id="rung-')[0]
                self.assertIn('How to reproduce', block, r['rung'])
                self.assertIn(r['entry'], block, r['rung'])

    def test_the_entries_table_names_each_rung(self):
        self.assertIn('| Rung |', self.text)

    def test_a_bridge_is_drawn_on_its_rung(self):
        self.assertIn('in one session, then: ', section(self.text))

    def test_no_link_is_dead(self):
        anchors = set(re.findall(r'<a id="([^"]+)"></a>', self.text))
        dead = []
        for target in LINK.findall(self.part):
            if target.startswith('http'):
                continue
            if target.startswith('#'):
                if target[1:] not in anchors and target[1:] != mc.ANCHOR:
                    dead.append(target)
                continue
            path = target.split('#')[0]
            if path and not (PAGE.parent / path).resolve().exists():
                dead.append(target)
        self.assertEqual(dead, [])


if __name__ == '__main__':
    unittest.main()
