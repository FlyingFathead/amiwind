# SPDX-License-Identifier: GPL-3.0-only
"""The stages of the road's rows (tools/complete_game.py, docs/feature-moves.json, ROADMAP-AUTO-SYNC-73): a row moves
missing -> built -> tested -> seen -> plays one stage at a time, each move with its evidence, and back only as a
regression naming its open register entry; a row's state is written from its stage and refused when the two disagree;
the texts that speak for rows (the next work, the main page's works lines) go stale when their rows move; what AmiWind
adds beyond the original carries its evidence; the release notes name the rows that moved; and the data of the
previous release still reads (the moves file is additive)."""
import copy
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools', ROOT / 'src'):          # src first (TEST-WORKER-SYSPATH-32): inserted last, it comes first
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import complete_game as C  # noqa: E402
import game_features as F  # noqa: E402

TEST = 'tests/test_feature_moves.py'


def ev(**kw):
    out = {'commit': 'abc1234', 'gate': None, 'test': None, 'gallery': None, 'entry': None, 'by': 'developer'}
    out.update(kw)
    return out


class Proven(dict):
    """Every row's proof in play at level 1 (one check with a played PASS): the stages' own rules tested alone. The
    proof levels' refusal of a move to seen is tests/test_proof_levels_trackers.py's."""

    def get(self, key, default=None):
        return (1, [('a check with a played pass', 1, 'PASSED')])


class Stages(unittest.TestCase):
    def setUp(self):
        self.doc = C.load()
        self.moves = C.load_moves()
        self.bugs = C.register()
        patcher = mock.patch.object(C, 'row_proofs', return_value=Proven())
        patcher.start()
        self.addCleanup(patcher.stop)

    def curated(self, doc, state='partial'):
        """A census row at STATE in DOC (a row whose state the move writes here)."""
        return next(f for f in doc['features'] if f['source']['tracker'] == 'census' and f['state'] == state)

    def fresh(self):
        """A copy of the data with a moves record of start records only, and an empty register."""
        doc = copy.deepcopy(self.doc)
        moves = C.empty_moves()
        C.ensure_start(doc, moves, force=True)
        return doc, moves, {}

    def refused(self, doc, moves, bugs, word):
        found = C.moves_problems(doc, moves, bugs)
        self.assertTrue(any(word in p for p in found), (word, found[:5]))

    def test_the_data_holds_and_the_schema_fixes_the_stages(self):
        self.assertEqual(C.moves_problems(self.doc, self.moves, self.bugs), [])
        schema = json.loads(C.MOVES_SCHEMA.read_text(encoding='utf-8'))
        self.assertEqual(tuple(schema['properties']['stages']['const']), C.MOVE_STAGES)
        self.assertEqual(tuple(schema['$defs']['move']['properties']['kind']['enum']), C.MOVE_KINDS)
        self.assertEqual(tuple(schema['$defs']['by']['enum']), C.ROLES)
        # every feature of the road has its record, and its state fits its stage
        rows = {m['row'] for m in self.moves['moves']}
        self.assertLessEqual({f['key'] for f in self.doc['features']}, rows)

    def test_a_record_carries_the_version_it_ships_in(self):
        self.assertEqual(C.next_version('0.0.73-dev2'), 'v0.0.73-dev3')
        self.assertEqual(C.next_version('0.0.73-dev10'), 'v0.0.73-dev11')
        self.assertEqual(C.next_version('0.0.73-rc1'), 'v0.0.73')
        self.assertEqual(C.next_version('0.0.73'), 'v0.0.74-dev1')
        doc, moves, bugs = self.fresh()
        self.assertEqual({m['version'] for m in moves['moves']}, {C.next_version()})

    def test_the_gallery_evidence_takes_the_gallery_id_pattern(self):
        schema = json.loads(C.MOVES_SCHEMA.read_text(encoding='utf-8'))
        gallery = ROOT / 'config' / 'schemas' / 'amiwind-gallery-1.json'
        if gallery.is_file():                   # the gallery's own schema (its entry id) once the gallery is in the tree
            entry = json.loads(gallery.read_text(encoding='utf-8'))['$defs']['entry']
            self.assertEqual(entry['properties']['id']['pattern'], schema['$defs']['gallery']['pattern'])
        pat = re.compile(schema['$defs']['gallery']['pattern'])
        self.assertTrue(pat.fullmatch('g20261210T212500-a1b2c3'))           # the form the gallery writes
        for bad in ('../x', '', 'a/b', '-x'):
            self.assertFalse(pat.fullmatch(bad), bad)

    def test_forward_one_stage_at_a_time_each_with_its_evidence(self):
        doc, moves, bugs = self.fresh()
        row = self.curated(doc)['key']                                       # partial: starts at built
        self.assertEqual(C.stages(doc, moves)[row][0], 'built')
        # tested needs a test file of the tree
        recs, bad = C.plan_move(doc, moves, bugs, row, 'tested', ev(), 'x')
        self.assertIsNone(recs)
        self.assertTrue(any('to tested' in b for b in bad), bad)
        recs, bad = C.plan_move(doc, moves, bugs, row, 'tested', ev(test='tests/no_such_test.py'), 'x')
        self.assertTrue(any('no_such_test' in b for b in bad), bad)
        # seen in one call needs both the test and the gallery entry, and writes one record per stage
        recs, bad = C.plan_move(doc, moves, bugs, row, 'seen', ev(test=TEST), 'x')
        self.assertTrue(any('to seen' in b for b in bad), bad)
        recs, bad = C.plan_move(doc, moves, bugs, row, 'seen', ev(test=TEST, gallery='g20261210T212500-a1b2c3'), 'x')
        self.assertEqual(bad, [])
        self.assertEqual([(r['from'], r['to']) for r in recs], [('built', 'tested'), ('tested', 'seen')])
        moves['moves'] += recs
        last = recs[-1]
        self.assertEqual(C.apply_move(doc, moves, None, row, 'seen'), [])
        self.assertEqual(C.moves_problems(doc, moves, bugs), [])
        # a hand-written record that skips a stage, or a move to built without its gate, is refused by the check
        skip = dict(last, **{'from': 'seen', 'to': 'missing', 'kind': 'forward'})
        self.refused(doc, dict(moves, moves=moves['moves'] + [skip]), bugs, 'one stage at a time')
        missing_row = next((f['key'] for f in doc['features'] if f['state'] == 'missing'), None)
        if missing_row:
            built = {'row': missing_row, 'from': 'missing', 'to': 'built', 'kind': 'forward', 'version': 'v0.0.73',
                     'at': '2026-12-10 21:00 UTC', 'by': 'developer', 'commit': 'abc1234', 'evidence': {'commit': 'abc1234'},
                     'why': 'x'}
            self.refused(doc, dict(moves, moves=moves['moves'] + [built]), bugs, 'a move to built names')
            recs, bad = C.plan_move(doc, moves, bugs, missing_row, 'built', ev(), 'x')
            self.assertTrue(any('to built' in b for b in bad), bad)
        # a record that starts where the row did not stand
        wrong = dict(last, **{'from': 'built', 'to': 'tested'})
        self.refused(doc, dict(moves, moves=moves['moves'] + [wrong]), bugs, 'the row stood at seen')

    def test_plays_needs_every_part_seen_and_no_open_entry(self):
        doc, moves, bugs = self.fresh()
        row = self.curated(doc)['key']
        doc.setdefault('children', []).append({'key': 'zz-test-part', 'parent': row, 'name': 'A part', 'about': 'x'})
        doc['children'].append({'key': 'zz-test-part-step', 'parent': 'zz-test-part', 'name': 'A step', 'about': 'x'})
        recs, bad = C.plan_move(doc, moves, bugs, row, 'plays', ev(test=TEST, gallery='g1'), 'x')
        self.assertTrue(any('every part of the row is seen in play first' in b and 'zz-test-part-step' in b
                            for b in bad), bad)
        recs, bad = C.plan_move(doc, moves, bugs, row, 'seen', ev(test=TEST, gallery='g1'), 'x')
        self.assertEqual(bad, [])
        moves['moves'] += recs
        # a part with no stage names where it stands, at most at its parent's stage (above it only by moves)
        recs, bad = C.plan_move(doc, moves, bugs, 'zz-test-part', 'seen', ev(gallery='g2'), 'x')
        self.assertTrue(any('--from' in b for b in bad), bad)
        recs, bad = C.plan_move(doc, moves, bugs, 'zz-test-part', 'plays', ev(), 'x', start='plays')
        self.assertTrue(any('at most at the stage of its parent' in b for b in bad), bad)
        recs, bad = C.plan_move(doc, moves, bugs, 'zz-test-part-step', 'seen', ev(), 'x', start='seen')
        self.assertTrue(any('no stage recorded' in b for b in bad), bad)          # its parent part has no record yet
        for part in ('zz-test-part', 'zz-test-part-step'):
            recs, bad = C.plan_move(doc, moves, bugs, part, 'seen', ev(), 'x', start='seen')
            self.assertEqual(bad, [])
            self.assertEqual(recs[0]['kind'], 'start')
            moves['moves'] += recs
        self.assertEqual(C.moves_problems(doc, moves, bugs), [])
        # the check: a part's record that begins above its parent's stage
        m = copy.deepcopy(moves)
        m['moves'][-2].update({'from': 'plays', 'to': 'plays'})
        self.refused(doc, m, bugs, 'begins at most at the stage of its parent')
        bugs = {'ZZ-TEST-OPEN-73': {'id': 'ZZ-TEST-OPEN-73', 'state': 'open', 'feature': 'zz-test-part-step'}}
        recs, bad = C.plan_move(doc, moves, bugs, row, 'plays', ev(), 'x')
        self.assertTrue(any('ZZ-TEST-OPEN-73' in b for b in bad), bad)
        bugs['ZZ-TEST-OPEN-73']['state'] = 'fixed'
        recs, bad = C.plan_move(doc, moves, bugs, row, 'plays', ev(), 'x')
        self.assertEqual(bad, [])
        self.assertEqual(recs[-1]['evidence']['parts'], {'zz-test-part': 'seen', 'zz-test-part-step': 'seen'})
        moves['moves'] += recs
        doc_f = next(f for f in doc['features'] if f['key'] == row)
        self.assertEqual(C.apply_move(doc, moves, None, row, 'plays', missing=''), [])
        self.assertEqual(doc_f['state'], 'plays')
        # the check refuses a row at plays whose part fell back below seen
        back = {'row': 'zz-test-part-step', 'from': 'seen', 'to': 'built', 'kind': 'regression', 'version': 'v0.0.73',
                'at': '2026-12-10 21:00 UTC', 'by': 'developer', 'commit': 'abc1234',
                'evidence': {'entry': 'ZZ-TEST-OPEN-73'}, 'why': 'x'}
        self.refused(doc, dict(moves, moves=moves['moves'] + [back]), bugs, 'while its part')

    def test_a_move_back_is_a_regression_with_its_linked_open_entry(self):
        doc, moves, bugs = self.fresh()
        row = self.curated(doc)['key']
        recs, bad = C.plan_move(doc, moves, bugs, row, 'missing', ev(), 'x')
        self.assertTrue(any('regression' in b and '--entry' in b for b in bad), bad)
        bugs = {'ZZ-TEST-OPEN-73': {'id': 'ZZ-TEST-OPEN-73', 'state': 'open', 'feature': 'no-such-row'},
                'ZZ-TEST-SHUT-73': {'id': 'ZZ-TEST-SHUT-73', 'state': 'fixed', 'feature': row}}
        recs, bad = C.plan_move(doc, moves, bugs, row, 'missing', ev(entry='ZZ-TEST-OPEN-73'), 'x')
        self.assertTrue(any('is not linked' in b for b in bad), bad)
        recs, bad = C.plan_move(doc, moves, bugs, row, 'missing', ev(entry='ZZ-TEST-SHUT-73'), 'x')
        self.assertTrue(any('is not open' in b for b in bad), bad)
        bugs['ZZ-TEST-OPEN-73']['feature'] = row
        recs, bad = C.plan_move(doc, moves, bugs, row, 'missing', ev(entry='ZZ-TEST-OPEN-73'), 'x')
        self.assertEqual(bad, [])
        self.assertEqual(recs[0]['kind'], 'regression')
        moves['moves'] += recs
        self.assertEqual(C.apply_move(doc, moves, None, row, 'missing'), [])
        self.assertEqual(C.moves_problems(doc, moves, bugs), [])
        # the check: a move back with no entry, or one that is not in the register
        for entry, word in ((None, 'none named'), ('ZZ-NO-SUCH-73', 'ZZ-NO-SUCH-73')):
            m = copy.deepcopy(moves)
            m['moves'][-1]['evidence'] = {'entry': entry} if entry else {}
            self.refused(doc, m, bugs, word)

    def test_a_state_that_does_not_fit_its_stage_is_refused_and_set_never_writes_one(self):
        doc, moves, bugs = self.fresh()
        f = self.curated(doc)
        f['state'] = 'plays'                                                 # by hand: its stage is still built
        self.refused(doc, moves, bugs, 'its state is plays but its stage is built')
        with mock.patch.object(C, 'save') as save, mock.patch('sys.stdout', new_callable=io.StringIO) as said:
            rc = C.main(['set', f['key'], 'state=plays'])
        self.assertEqual(rc, 2)
        save.assert_not_called()
        self.assertIn('never by set', said.getvalue())
        # a move on a computed row whose computed state does not fit is refused (a row its tracker computes partial
        # today, chosen before any state below is changed by hand: apply_move reads the tracker again)
        part = next((x for x in doc['features'] if x['source']['tracker'] in C.COMPUTED and x['state'] == 'partial'),
                    None)
        # a row the progress tracker computes: an open fault reads it partial; the check names the measure that records
        # the move back
        land = next((x for x in doc['features'] if x['source']['tracker'] == 'progress' and x['state'] == 'plays'), None)
        if land:
            land['state'] = 'partial'
            self.refused(doc, moves, bugs, 'records the move back')
        if part:
            self.assertTrue(C.apply_move(doc, moves, None, part['key'], 'plays'))

    def test_a_counted_row_is_moved_by_the_measure_both_ways_with_its_entry(self):
        doc, moves, _ = self.fresh()
        land = next((f for f in doc['features'] if f['source']['tracker'] == 'progress' and f['state'] == 'plays'), None)
        if land is None:
            self.skipTest('no counted row plays today')
        k = land['key']
        land['state'] = 'partial'                                           # what its tracker gives with a fault open
        n, bad = C.auto_moves(doc, moves, {})
        self.assertEqual(n, 0)
        self.assertTrue(any('file the fault' in b and k in b for b in bad), bad)
        bugs = {'ZZ-LAND-OPEN-73': {'id': 'ZZ-LAND-OPEN-73', 'state': 'open', 'feature': k}}
        self.assertEqual(C.auto_moves(doc, moves, bugs), (1, []))
        last = moves['moves'][-1]
        self.assertEqual((last['row'], last['from'], last['to'], last['kind'], last['by'], last['evidence']),
                         (k, 'plays', 'seen', 'regression', 'build-check', {'entry': 'ZZ-LAND-OPEN-73'}))
        self.assertEqual([p for p in C.moves_problems(doc, moves, bugs) if k in p], [])
        self.assertEqual(C.notes_lines(doc, moves, last['version'])[-1][0], 'Regressed')
        bugs['ZZ-LAND-OPEN-73']['state'] = 'fixed'
        land['state'] = 'plays'
        self.assertEqual(C.auto_moves(doc, moves, bugs), (1, []))
        self.assertEqual((moves['moves'][-1]['from'], moves['moves'][-1]['to']), ('seen', 'plays'))
        self.assertEqual([p for p in C.moves_problems(doc, moves, bugs) if k in p], [])
        self.assertEqual(C.auto_moves(doc, moves, bugs), (0, []))           # nothing more to record
        # the measure moves no row of its own choosing: a curated row's record by build-check is refused
        row = self.curated(doc)['key']
        m = copy.deepcopy(moves)
        m['moves'].append(dict(moves['moves'][-1], row=row, **{'from': 'built', 'to': 'tested'}))
        self.refused(doc, m, bugs, 'only a row a tracker computes')

    def test_a_game_parity_row_takes_its_state_and_its_missing_text_from_the_move(self):
        doc = copy.deepcopy(self.doc)
        gf = json.loads(C.GAME_FEATURES.read_text(encoding='utf-8'))
        f = next(x for x in doc['features'] if x['source']['tracker'] == 'game-features' and x['state'] == 'partial')
        g = next(x for x in gf['features'] if x['id'] == f['source']['ref'])
        self.assertTrue(any('clear its text' in b for b in C.apply_move(doc, {}, gf, f['key'], 'plays')))
        gf = json.loads(C.GAME_FEATURES.read_text(encoding='utf-8'))
        g = next(x for x in gf['features'] if x['id'] == f['source']['ref'])
        self.assertEqual(C.apply_move(doc, {}, gf, f['key'], 'plays', missing=''), [])
        self.assertEqual(g['state'], 'done')
        self.assertEqual(g['missing'], '')

    def test_the_texts_that_speak_for_a_row_go_stale_when_it_moves(self):
        doc, moves, bugs = self.fresh()
        row = self.curated(doc)['key']
        moves['next'] = [{'row': row, 'text': 'The rest.', 'stage': 'built', 'version': 'v0.0.73',
                          'at': '2026-12-10 21:00 UTC'}]
        land = next(f for f in doc['features'] if f['source']['tracker'] == 'progress')
        moves['works'] = [{'key': 'zz', 'title': 'Lands', 'text': '{%s.ready} of {%s.total}.' % (land['key'], land['key']),
                           'rows': {row: 'built', land['key']: C.stages(doc, moves)[land['key']][0]},
                           'version': 'v0.0.73', 'at': '2026-12-10 21:00 UTC'}]
        self.assertEqual(C.moves_problems(doc, moves, bugs), [])
        self.assertIn('{:,}'.format(land['measured']['ready']), C.fill(moves['works'][0]['text'], doc))
        # the move without a word on its texts is refused; --next or --texts-hold carries them along
        recs, _ = C.plan_move(doc, moves, bugs, row, 'tested', ev(test=TEST), 'x')
        m = copy.deepcopy(moves)
        bad = C.rebind_texts(m, row, 'tested')
        self.assertEqual(len(bad), 2, bad)
        m['moves'] += recs
        self.refused(doc, m, bugs, 'written at the stage built, the row is now at tested')
        self.refused(doc, m, bugs, 'feature-moves works zz: written with %s at the stage built' % row)
        m = copy.deepcopy(moves)
        m['moves'] += recs
        self.assertEqual(C.rebind_texts(m, row, 'tested', next_text='The last of it.', hold=True), [])
        self.assertEqual(C.moves_problems(doc, m, bugs), [])
        # a row that plays has no next work; a placeholder names a measured number of the road
        m = copy.deepcopy(moves)
        m['next'][0].update(row=land['key'], stage='plays')
        if C.stages(doc, m)[land['key']][0] == 'plays':
            self.refused(doc, m, bugs, 'so it has no next work')
        m = copy.deepcopy(moves)
        m['works'][0]['text'] = '{%s.nothing} rooms.' % land['key']
        self.refused(doc, m, bugs, 'names no measured number')
        # a text a page shows names no work item id
        m = copy.deepcopy(moves)
        m['next'][0]['text'] = 'See PICKPROBE-HELD-MODEL-70.'
        self.refused(doc, m, bugs, 'names PICKPROBE-HELD-MODEL-70')

    def test_beyond_the_original_carries_its_evidence(self):
        doc, moves, bugs = self.fresh()
        row = doc['features'][0]['key']
        base = {'row': row, 'what': 'More.', 'compared': 'Less.', 'since': 'v0.0.36', 'version': 'v0.0.73',
                'at': '2026-12-10 21:00 UTC', 'by': 'developer'}
        moves['enhanced'] = [dict(base, evidence={})]
        self.refused(doc, moves, bugs, 'names no evidence')
        moves['enhanced'] = [dict(base, evidence={'commit': 'abc1234'})]             # a commit without its gate
        self.refused(doc, moves, bugs, 'names no evidence')
        moves['enhanced'] = [dict(base, evidence={'test': 'tests/no_such_test.py'})]
        self.refused(doc, moves, bugs, 'is not a file of the tree')
        moves['enhanced'] = [dict(base, evidence={'test': TEST}, page='docs/NO_SUCH_PAGE.md')]
        self.refused(doc, moves, bugs, 'its page docs/NO_SUCH_PAGE.md')
        moves['enhanced'] = [dict(base, row='no-such-row', evidence={'test': TEST})]
        self.refused(doc, moves, bugs, 'no feature and no part')
        moves['enhanced'] = [dict(base, evidence={'commit': 'abc1234', 'gate': 1})]
        self.assertEqual(C.moves_problems(doc, moves, bugs), [])
        self.assertIn(' In 1 of them AmiWind does more than the original.', C.headline(doc, moves))
        self.assertIn('*(beyond the original)*', '\n'.join(C.block_complete(doc, self.bugs, moves)))

    def test_the_parity_tracker_lists_no_ids_by_hand(self):
        doc = F.load()
        for field, word in (('bugs', 'register entry'), ('todo', 'work item')):
            row = dict(doc['features'][0], **{field: ['ZZ-TEST-ID-73']})
            found = F.problems(dict(doc, features=[row]))
            self.assertTrue(any('lists %s ids by hand' % word in p and 'ZZ-TEST-ID-73' in p for p in found), found)

    def test_a_stale_main_page_and_notes_without_the_moved_rows_are_refused(self):
        doc = self.doc
        with tempfile.TemporaryDirectory() as tmp:
            readme = Path(tmp) / 'README.md'
            readme.write_text(C.README.read_text(encoding='utf-8').replace('<!-- END GENERATED README-WORKS -->',
                                                                           '- An old line.\n<!-- END GENERATED README-WORKS -->'),
                              encoding='utf-8')
            with mock.patch.object(C, 'README', readme):
                self.assertTrue(any('README.md is stale' in p for p in C.page_problems(doc)))
                readme.write_text('# AmiWind\n', encoding='utf-8')
                self.assertTrue(any('README.md has no generated blocks' in p for p in C.page_problems(doc)))
            notes = Path(tmp) / 'notes'
            notes.mkdir()
            row = self.curated(copy.deepcopy(doc))
            moves = copy.deepcopy(self.moves)
            moves['moves'].append({'row': row['key'], 'from': 'built', 'to': 'missing', 'kind': 'regression',
                                   'version': 'v0.0.99-dev1', 'at': '2026-12-10 21:00 UTC', 'by': 'developer',
                                   'commit': 'abc1234', 'evidence': {'entry': 'ZZ-TEST-OPEN-73'}, 'why': 'x'})
            with mock.patch.object(C, 'NOTES', notes), mock.patch.object(C, 'ROOT', Path(tmp)):
                self.assertEqual(C.notes_problems(doc, moves, '0.0.99-dev1'), [])        # no notes written yet
                (notes / 'RELEASE-v0.0.99-dev1.md').write_text('# v0.0.99-dev1\n\nNothing.\n', encoding='utf-8')
                found = C.notes_problems(doc, moves, '0.0.99-dev1')
                self.assertTrue(any('do not name %s' % row['name'] in p and 'regressed' in p for p in found), found)
                (notes / 'RELEASE-v0.0.99-dev1.md').write_text('# v0.0.99-dev1\n\n- %s, back.\n' % row['name'],
                                                                encoding='utf-8')
                self.assertEqual(C.notes_problems(doc, moves, '0.0.99-dev1'), [])
                # the release's notes take the moves of all its snapshots
                (notes / 'RELEASE-v0.0.99.md').write_text('# v0.0.99\n', encoding='utf-8')
                self.assertTrue(C.notes_problems(doc, moves, '0.0.99'))


class Compat(unittest.TestCase):
    """The moves file is additive: the previous release's readers still read this tree's data. The one known change
    since the v0.0.72 schema is new source trackers for the roadmap's rows (a new kind of row source, not a change to the
    moves): each is named here with what it reads, and the previous schema's refusal of exactly those names, on a row's
    source and nowhere else, is the only difference let through. A tracker added to the schema later fails
    test_the_added_trackers_are_named until it is named here."""

    ADDED_TRACKERS = {
        'lights': 'the light source census (tools/light_census.py --tracker docs/light-sources.json)',
        'sound-parity': 'the sound parity table (tools/sound_parity.py tracker, docs/sound-parity-figures.json); '
                        'its row joined the feature table in v0.0.76-dev4 (2462ef1aea)',
    }

    def old(self):
        return json.loads((ROOT / 'tests' / 'compat_v0.0.72_complete_game.schema.json').read_text(encoding='utf-8'))

    def test_the_previous_releases_schema_still_validates_the_data(self):
        named = '|'.join(re.escape(t) for t in sorted(self.ADDED_TRACKERS))
        allowed = re.compile(r"^\$\.features\[\d+\](\.children\[\d+\])?\.source\.tracker: '(%s)' is not one of " % named)
        self.assertEqual([p for p in C.validate(C.load(), self.old()) if not allowed.match(p)], [])

    def test_the_added_trackers_are_named(self):
        new = json.loads((ROOT / 'docs' / 'complete-game.schema.json').read_text(encoding='utf-8'))
        added = set(new['$defs']['tracker']['enum']) - set(self.old()['$defs']['tracker']['enum'])
        self.assertEqual(added, set(self.ADDED_TRACKERS))

    def test_any_other_difference_is_still_refused(self):
        doc = C.load()
        broken = copy.deepcopy(doc)
        broken['features'][0]['state'] = 'not-a-state'
        self.assertTrue([p for p in C.validate(broken, self.old()) if 'source.tracker' not in p])

    def test_the_previous_releases_parity_keys_are_all_there(self):
        required = {'id', 'name', 'area', 'state', 'what', 'reference', 'bugs', 'todo'}     # v0.0.72 REQUIRED
        for row in F.load()['features']:
            self.assertLessEqual(required, set(row), row['id'])
            self.assertIsInstance(row['bugs'], list)
            self.assertIsInstance(row['todo'], list)

    def test_a_tree_without_the_moves_file_reads_its_stages_from_its_states(self):
        doc = C.load()
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(C, 'MOVES', Path(tmp) / 'none.json'):
            moves = C.load_moves()
            self.assertEqual(moves['moves'], [])
            self.assertEqual(C.ensure_start(doc, moves), 0)                   # nothing written into no record
            st = C.stages(doc, moves)
            for f in doc['features']:
                self.assertEqual(st[f['key']][0], C.stage_of_state(f['state']))
            self.assertEqual(C.moves_problems(doc, moves, C.register()), [])


if __name__ == '__main__':
    unittest.main()
