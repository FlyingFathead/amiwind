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

    # WALK-WEDGED-BALMORA-CAIUS-77: rung 1 played again from a stop on its road, never from Seyda Neen
    RESUMES = ('quests/main/from_road_pelagiad_to_caius', 'quests/main/from_road_moonmoth_to_caius')

    def test_rung_1_has_its_two_resumes(self):
        r1 = self.data['rungs'][1]
        self.assertEqual(tuple(v['entry'] for v in r1['resumes']), self.RESUMES)
        own = self.lib.entries['quests/main/opening_seyda_to_caius']['header']['saves']
        for name, save in zip(self.RESUMES, ('road_pelagiad', 'road_moonmoth')):
            self.assertIn(name, mc.placed(self.data))
            st = self.lib.entries[name]['header']['start']
            self.assertEqual((st['kind'], st['save'], st['from'], st.get('file')),
                             ('save', save, 'quests/main/opening_seyda_to_caius', True))
            self.assertIn(save, own)
        # the stops: after leg 5 and after leg 7, each written once
        lines = mc.own_lines(self.lib.entries['quests/main/opening_seyda_to_caius'])
        at = {save: lines.index(mc.NAMED_SAVE_CALL + save) for save in ('road_pelagiad', 'road_moonmoth')}
        leg = lambda n: next(i for i, x in enumerate(lines) if x.startswith('echo ladder road: leg %d of 9,' % n))
        self.assertTrue(leg(5) < at['road_pelagiad'] < leg(6) < leg(7) < at['road_moonmoth'] < leg(8))

    def test_a_resume_that_leaves_the_rungs_lines_is_refused(self):
        lib, r1 = self.lib, mc.resolve(self.lib, self.data)[1]
        name = self.RESUMES[0]
        text = Path(lib.entries[name]['abs']).read_text(encoding='utf-8')
        self.assertEqual(mc.resume_problems(lib, r1), [])
        # a line of the road changed in the resume alone
        changed = text.replace('call quests/main/seg_road_point -6576 -41520 375',
                               'call quests/main/seg_road_point -6576 -41520 376')
        self.assertNotEqual(changed, text)
        errs = mc.resume_problems(lib, r1, {name: changed})
        self.assertTrue(any('does not repeat' in e and 'seg_road_point -6576 -41520 375' in e for e in errs), errs)
        # the rung's lines alone, with no start of its own
        tail = text[text.index('waitfor loaded timeout 300'):]
        errs = mc.resume_problems(lib, r1, {name: '#% end\n' + tail})
        self.assertTrue(any('no start of its own' in e for e in errs), errs)
        # the rung's stop changed: the resume no longer repeats it
        rung = 'quests/main/opening_seyda_to_caius'
        rtext = Path(lib.entries[rung]['abs']).read_text(encoding='utf-8')
        errs = mc.resume_problems(lib, r1, {rung: rtext.replace('assert item bk_a1_1_caiuspackage = 1\nassert health > 0\n'
                                                                'echo ladder road: leg 8 of 9',
                                                                'assert health > 0\necho ladder road: leg 8 of 9')})
        self.assertTrue(any(self.RESUMES[0].split('/')[-1] in e for e in errs), errs)
        # the save written twice, or not at all
        errs = mc.resume_problems(lib, r1, {rung: rtext.replace(mc.NAMED_SAVE_CALL + 'road_moonmoth\n', '')})
        self.assertTrue(any('at 0 places' in e for e in errs), errs)

    def test_a_resume_from_another_save_is_refused(self):
        def quick(d):
            d['rungs'][1]['resumes'].append({'entry': 'quests/main/from_caius_orders_to_puzzle_box', 'why': 'x'})
            d['rungs'][1].pop('bridge')
        self.refused(quick, 'a resume starts from a named save file the rung\'s own entry')

        def no_why(d):
            d['rungs'][1]['resumes'][0]['why'] = ''
        self.refused(no_why, 'a resume is {entry')

        def gone(d):
            d['rungs'][1].pop('resumes')
        self.refused(gone, 'from_road_pelagiad_to_caius is in the library and starts from a save or keeps one')

    def test_an_entry_the_list_leaves_out_is_refused(self):
        def drop(d):
            d['rungs'][20:21] = []
            for i, r in enumerate(d['rungs']):
                r['rung'] = i
        data = copy.deepcopy(self.data)
        drop(data)
        self.assertNotEqual(mc.problems(self.lib, data), [])


class HandoverTests(unittest.TestCase):
    """MSQ-HANDOVER-KEEPS-UNKEPT-76: what a rung's start reads of the save it loads, the rung before reads at its keep,
    after the save's load, at least as strictly (main_chain.handover), on every rung and no list of exceptions."""
    ARYON_KEEP = 'quests/main/seg_kept_aryon_vote'           # rung 61's keep: rung 62 starts with 78 gold
    BERO_ENTRY = 'quests/main/from_bero_vote_to_urshilaku_nerevarine'   # rung 48: reads after its full keep segment
    GOLD_62 = 'assert item gold_001 >= 78'

    @classmethod
    def setUpClass(cls):
        import quest_ladder as ql
        cls.ql = ql
        cls.lib = ml.Library()
        cls.data = mc.load(cls.lib.root)

    def text(self, name):
        return Path(self.lib.get(name)['abs']).read_text(encoding='utf-8')

    def refusals(self, texts):
        return mc.handover(self.lib, self.ql, self.data, texts=texts)

    def test_every_start_read_is_read_at_the_keep_before(self):
        self.assertEqual(mc.handover(self.lib, self.ql, self.data), [])

    def test_the_check_is_part_of_the_chain_check(self):
        self.assertEqual(mc.main(['check']), 0)

    def test_a_keep_without_a_read_its_successor_makes_is_refused(self):
        text = self.text(self.ARYON_KEEP)
        self.assertEqual(text.count('\n%s\n' % self.GOLD_62), 1)
        errs = self.refusals({self.ARYON_KEEP: text.replace('\n%s\n' % self.GOLD_62, '\n')})
        self.assertEqual(errs, ['rung 62: from_aryon_vote_to_telvanni_kit reads "waitfor item gold_001 >= 78 timeout 10" '
                                'of the save at its start, and rung 61\'s keep (from_dratha_vote_to_aryon_vote, stage '
                                'aryonkept) reads nothing of it'])

    def test_a_keep_that_reads_it_less_strictly_is_refused(self):
        text = self.text(self.ARYON_KEEP)
        errs = self.refusals({self.ARYON_KEEP: text.replace(self.GOLD_62, 'assert item gold_001 >= 77')})
        self.assertEqual(len(errs), 1)
        self.assertTrue(errs[0].endswith('stage aryonkept) reads it only as >= 77'), errs)
        # a stricter read holds it: a purse of 79 or more, or exactly 78
        for line in ('assert item gold_001 >= 79', 'assert item gold_001 = 78', 'waitfor item gold_001 >= 78 timeout 5'):
            self.assertEqual(self.refusals({self.ARYON_KEEP: text.replace(self.GOLD_62, line)}), [], line)

    def test_a_read_before_the_kept_stage_is_no_keep(self):
        # the read moved above the keep's marker: it reads the purse before the save, in the stage before
        text = self.text(self.ARYON_KEEP).replace('\n%s\n' % self.GOLD_62, '\n')
        mark = text.index('echo ladder aryonkept: ')
        errs = self.refusals({self.ARYON_KEEP: text[:mark] + self.GOLD_62 + '\n' + text[mark:]})
        self.assertEqual(len(errs), 1)
        self.assertIn('reads nothing of it', errs[0])

    def test_the_reads_the_keeper_plays_after_its_keep_segment_count(self):
        # rung 48's keep segment is one executor part of 64 steps already: rung 49's start reads follow its call
        text = self.text(self.BERO_ENTRY)
        call = text.index('call quests/main/seg_kept_urshilaku_nerevarine\n')
        after = text[call:text.index('call quests/main/seg_end', call)]
        self.assertIn('assert item bonebiter_bow_unique = 1\n', after)
        errs = self.refusals({self.BERO_ENTRY: text.replace('assert item bonebiter_bow_unique = 1\n', '')})
        self.assertEqual(len(errs), 1)
        self.assertIn('rung 49: from_urshilaku_nerevarine_to_sinnammu_asked reads "assert item bonebiter_bow_unique = 1"',
                      errs[0])

    def test_a_keeper_without_its_kept_stage_is_refused(self):
        text = self.text(self.ARYON_KEEP)
        errs = self.refusals({self.ARYON_KEEP: text.replace('echo ladder aryonkept: ', 'echo ladder aryonsaved: ')})
        self.assertEqual(len(errs), 1)
        self.assertIn('rung 61: the keeper quests/main/from_dratha_vote_to_aryon_vote has no kept stage', errs[0])

    def test_a_variant_of_a_rung_is_held_too(self):
        # rung 76's variant without the map marks starts from the same save: its start reads are held like the rung's
        names = [v['entry'] for v in self.data['rungs'][76]['variants']]
        self.assertEqual(names, ['quests/main/from_ghostgate_blessed_to_ghostfence_unmarked'])
        keep = 'quests/main/seg_kept_ghostgate_blessed'
        text = self.text(keep)
        line = 'assert journal B8_All_Nerevarine >= 50'
        self.assertIn('\n%s\n' % line, text)
        errs = self.refusals({keep: text.replace('\n%s\n' % line, '\n')})
        self.assertEqual(sorted(e.split(' reads ')[0] for e in errs), [
            'rung 76: from_ghostgate_blessed_to_ghostfence', 'rung 76: from_ghostgate_blessed_to_ghostfence_unmarked'])

    def test_a_variant_that_keeps_the_save_is_held_too(self):
        # rung 76's variant without the map marks writes the save ghostfence rung 77 starts from: its keep is held as
        # the rung's own keeper's is. Its keep segment played in its own text with one read left out refuses it alone.
        variant = 'quests/main/from_ghostgate_blessed_to_ghostfence_unmarked'
        keep = 'quests/main/seg_kept_ghostfence'
        self.assertIn('ghostfence', mc.saves_of(mc.real(self.lib, variant)))
        line = 'assert item sunder = 0'
        seg = self.text(keep)
        self.assertEqual(seg.count('\n%s\n' % line), 1)
        text = self.text(variant)
        self.assertEqual(text.count('\ncall %s\n' % keep), 1)
        inline = '\n'.join(t for t in seg.replace('\n%s\n' % line, '\n').split('\n') if not t.startswith('#%'))
        errs = self.refusals({variant: text.replace('\ncall %s\n' % keep, '\n%s\n' % inline)})
        self.assertEqual(errs, ['rung 77: from_ghostfence_to_sunder reads "%s" of the save at its start, and rung 76\'s '
                                'keep (from_ghostgate_blessed_to_ghostfence_unmarked, stage fencekept) reads nothing of '
                                'it' % line])

    def test_the_reads_are_compared_by_what_they_allow(self):
        cases = [('journal', [('=', 50)], '>=', 50, True), ('journal', [('>=', 50)], '=', 50, False),
                 ('journal', [('>=', 50), ('<=', 50)], '=', 50, True), ('item', [('>=', 79)], '>', 78, True),
                 ('item', [('>', 78)], '>=', 79, True), ('item', [('=', 0)], '=', 1, False),
                 ('item', [('<=', 0)], '=', 0, True), ('item', [('=', 1)], '!=', 0, True),
                 ('item', [('>=', 0)], '!=', 0, False), ('health', [('>', 0)], '>', 0, True),
                 ('health', [('>=', 0)], '>', 0, False), ('bounty', [], '=', 0, False),
                 ('map', [], '=', None, False), ('map', [('=', None)], '=', None, True),
                 ('dead', [('=', None)], '=', None, True)]
        for kind, keeps, op, v, held in cases:
            self.assertEqual(mc.allows_only(kind, keeps, op, v), held, (kind, keeps, op, v))

    def test_the_save_reads_of_a_stage(self):
        lines = ['assert screen game', 'assert map vf2052', 'assert journal B7_AryonHort = 55',
                 'assert item "silver war axe" >= 1', 'waitfor item gold_001 >= 78 timeout 10', 'assert dead "gothren"',
                 'waitfor alive "falura llervu" timeout 30', 'assert bounty = 0', 'assert health > 0',
                 'aw_mwscript_status call getglobal HeartDestroyed', 'waitfor line "HeartDestroyed = 1 (data start " '
                 'timeout 5', 'waitfor line "goto: done" timeout 60', 'player->getitemcount gold_001']
        self.assertEqual([r[:4] for r in mc.save_reads(lines)], [
            ('map', 'vf2052', '=', None), ('journal', 'b7_aryonhort', '=', 55), ('item', 'silver war axe', '>=', 1),
            ('item', 'gold_001', '>=', 78), ('dead', 'gothren', '=', None), ('alive', 'falura llervu', '=', None),
            ('bounty', '', '=', 0), ('health', '', '>', 0), ('global', 'heartdestroyed', '=', 1)])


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
