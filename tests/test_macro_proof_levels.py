# SPDX-License-Identifier: GPL-3.0-only
"""The proof levels of play (tools/macro_library.py review, approve, level and the pages; tests/macros/README.md "Proof
levels"; the schema config/schemas/amiwind-proof-levels-1.json; PROOF-LEVELS-AUTO-TRIES-75).

Every claim that something was seen in play carries a level computed from typed records, never typed: 0 not seen in
play, 1 seen in play by an automated run (a PASS try of the tries ledger), 2 confirmed by a reviewer (a review record
on that try), 3 approved by the maintainer (an approval of that review). The run folders and tries here are those of
tests/test_macro_tries.py (a FAILED quest run, a PASS of a side quest's conversation); the reviews and approvals are
written by the tools, refused where the records do not allow them, and a typed, edited or misplaced record raises no
level. The index, the quest pages, the checks of each row and the claims page show each level with its version.
"""
import datetime
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'tests'))
import macro_library as ml  # noqa: E402
from test_macro_tries import AT, BUILD5, Lab, QUEST, SIDE  # noqa: E402

NOW = datetime.datetime(2026, 12, 18, 6, 30, tzinfo=datetime.timezone.utc)
SAW = 'Fargoth took the ring back and the journal moved to index 100'
STILL = 'shots/x0-at-fargoth.png'
CLIP = 'shots/autodial-explore.mp4'
NOTES = 'docs/releases/notes/RELEASE-v0.0.74.md#company'


class Base(unittest.TestCase):
    def setUp(self):
        self.lab = Lab(self)

    def passed(self):
        """The PASS try of SIDE (run autodial_explore) recorded; its ledger row."""
        ml.record_try(self.lab.lib(), SIDE, self.lab.explore_run(), 'v0.0.74-dev5', 'de10711')
        return [r for r in ml.ledger(self.lab.lib())[0] if r['entry'] == SIDE][-1]

    def failed(self):
        ml.record_try(self.lab.lib(), QUEST, self.lab.opening_run(), 'v0.0.74-dev3', 'd3b490c')
        return [r for r in ml.ledger(self.lab.lib())[0] if r['entry'] == QUEST][-1]

    def review(self, **kw):
        args = dict(by='worker', saw=SAW, read=[STILL, CLIP, 'logs/console.log:1-20'], now=NOW)
        args.update(kw)
        return ml.record_review(self.lab.lib(), SIDE, 'autodial_explore', args['by'], args['saw'], args['read'],
                                now=args['now'])

    def approve(self, **kw):
        args = dict(date='2026-12-19', version='v0.0.75-dev2', what='The ring returned to Fargoth as the original does')
        args.update(kw)
        return ml.record_approval(self.lab.lib(), SIDE, 'autodial_explore', args['date'], args['version'],
                                  args['what'])

    def level(self, name=SIDE):
        return ml.proof_level(self.lab.lib(), name)

    def records_text(self):
        return (self.lab.base / 'reviews.json').read_text(encoding='utf-8')

    def write_records(self, recs):
        (self.lab.base / 'reviews.json').write_text(ml.reviews_text(recs), encoding='utf-8', newline='\n')


class LevelTests(Base):
    def test_levels_rise_only_through_the_records(self):
        self.assertEqual(self.level()['level'], 0)
        self.assertEqual(self.level()['name'], 'not seen in play')
        row = self.passed()
        lv = self.level()
        self.assertEqual((lv['level'], lv['name'], lv['source']), (1, 'seen in play by an automated run', 'tries'))
        self.assertEqual((lv['version'], lv['run'], lv['date'], lv['commit'], lv['build'], lv['try']),
                         ('v0.0.74-dev5', 'autodial_explore', '2026-12-15', 'de10711', BUILD5, row['seal']))
        self.assertIsNone(lv['review'])
        report = self.review()
        self.assertTrue(report[0].startswith('REVIEW: %s run autodial_explore (v0.0.74-dev5, 2026-12-15) confirmed '
                                             'by a worker: ' % SIDE), report)
        lv = self.level()
        self.assertEqual((lv['level'], lv['name']), (2, 'confirmed by a reviewer'))
        self.assertEqual(lv['review'], {'by': 'worker', 'date': '2026-12-18', 'time': '06:30', 'saw': SAW,
                                        'read': [STILL, CLIP, 'logs/console.log:1-20']})
        report = self.approve()
        self.assertIn('approved by the maintainer in v0.0.75-dev2 (2026-12-19)', report[0])
        lv = self.level()
        self.assertEqual((lv['level'], lv['name']), (3, 'approved by the maintainer'))
        self.assertEqual(lv['approval'], {'date': '2026-12-19', 'version': 'v0.0.75-dev2',
                                          'what': 'The ring returned to Fargoth as the original does'})
        self.assertEqual(self.lab.lib().check(), [])
        # the records, as the tools wrote them: sealed, one a line, the role and never a name, the time by the tool
        text = self.records_text()
        self.assertEqual(text, ml.reviews_text(json.loads(text)['records'][:-1]))
        recs = json.loads(text)['records'][:-1]
        self.assertEqual([r['kind'] for r in recs], ['review', 'approval'])
        self.assertEqual(recs[0]['try'], row['seal'])
        self.assertEqual(recs[1]['review'], recs[0]['seal'])
        self.assertEqual(recs[1]['by'], 'maintainer')
        for r in recs:
            self.assertEqual(r['seal'], ml.seal_of(r))

    def test_the_level_object_fits_its_schema(self):
        defs = ml.proof_schema(self.lab.lib())['$defs']
        self.passed()
        self.review()
        for lv in (self.level(), self.level(QUEST), ml.proof_level(self.lab.lib(), {'id': 'x', 'macro': None,
                                                                                    'why': 'no entry yet, to be written'})):
            self.assertEqual(ml.validate(json.loads(json.dumps(lv)), defs['level'], defs, 'level'), [], lv)

    def test_a_failed_try_after_the_level_is_named_with_it(self):
        self.passed()
        self.review()
        ml.record_try(self.lab.lib(), SIDE, self.lab.other_run(), 'v0.0.74-dev5', 'de10711')
        lv = self.level()
        self.assertEqual(lv['level'], 2)
        self.assertEqual(lv['failed_since'], {'version': 'v0.0.74-dev5', 'date': '2026-12-15', 'run': 'autodial_other'})
        self.assertTrue(ml.proof_text(lv).endswith('; FAILED since in v0.0.74-dev5 (2026-12-15, run autodial_other)'))

    def test_a_pass_recorded_before_the_ledger_is_level_one_and_cannot_be_reviewed(self):
        q = self.lab.base / AT
        q.write_text(q.read_text(encoding='utf-8').replace('last-pass: unrecorded',
                                                           'last-pass: v0.0.74-dev1 ddea2a49b 2026-12-14 run1'),
                     encoding='utf-8')
        lv = self.level(QUEST)
        self.assertEqual((lv['level'], lv['source'], lv['version'], lv['run'], lv['try']),
                         (1, 'last-pass', 'v0.0.74-dev1', 'run1', ''))
        self.assertIn('recorded before the tries ledger', ml.proof_text(lv))
        with self.assertRaises(ml.MacroError) as err:
            ml.record_review(self.lab.lib(), QUEST, 'run1', 'worker', SAW, ['logs/console.log'], now=NOW)
        self.assertIn('is no recorded PASS try', str(err.exception))


class RefusalTests(Base):
    def test_review_refuses(self):
        self.failed()
        self.passed()
        lib = self.lab.lib
        cases = (
            ((QUEST, 'quest_opening', 'worker', SAW, [STILL]), 'no recorded PASS try of %s' % QUEST),
            ((QUEST, 'quest_opening', 'worker', SAW, [STILL]), 'it is a FAILED try'),
            ((SIDE, 'no_such_run', 'worker', SAW, [STILL]), 'no recorded PASS try'),
            (('quests/side/no_such', 'autodial_explore', 'worker', SAW, [STILL]), 'is no entry'),
            ((SIDE, 'autodial_explore', 'a reviewer called Sam', SAW, [STILL]), 'a role, never a name'),
            ((SIDE, 'autodial_explore', 'maintainer', SAW, [STILL]), 'a role, never a name'),
            ((SIDE, 'autodial_explore', 'worker', '', [STILL]), '--saw is one plain line'),
            ((SIDE, 'autodial_explore', 'worker', '   ', [STILL]), '--saw is one plain line'),
            ((SIDE, 'autodial_explore', 'worker', 'looked fine', [STILL]), '--saw is one plain line'),
            ((SIDE, 'autodial_explore', 'worker', 'it looked\nfine to me', [STILL]), 'is one line'),
            ((SIDE, 'autodial_explore', 'worker', SAW, []), '--read names'),
            ((SIDE, 'autodial_explore', 'worker', SAW, ['shots/not-in-this-run.png']), 'no still or clip of the run'),
            ((SIDE, 'autodial_explore', 'worker', SAW, ['/srv/runs/shots/final.png']), 'no still or clip of the run'),
            ((SIDE, 'autodial_explore', 'worker', SAW, ['logs/console.log:9-2']), 'no still or clip of the run'),
            ((SIDE, 'autodial_explore', 'worker', SAW, ['logs/console.log', 'logs/steps.log']),
             'names none of the 3 stills and clips'),
        )
        for args, words in cases:
            with self.assertRaises(ml.MacroError, msg=args) as err:
                ml.record_review(lib(), *args, now=NOW)
            self.assertIn(words, str(err.exception), args)
        self.assertFalse((self.lab.base / 'reviews.json').exists())
        self.assertEqual(self.level()['level'], 1)

    def test_approve_refuses(self):
        self.passed()
        with self.assertRaises(ml.MacroError) as err:
            self.approve()
        self.assertIn('has no review record', str(err.exception))
        self.review()
        before = self.records_text()
        for kw, words in (({'what': 'The note read "it works" on the screen'}, 'never a quote'),
                          ({'what': 'The note read “it works”'}, 'never a quote'),
                          ({'what': ''}, '--what is one plain line'),
                          ({'date': '2026-13-45'}, 'no day of the calendar'),
                          ({'date': '19.12.2026'}, '--date is the day of the approval'),
                          ({'date': '2026-12-17'}, 'before the review it approves'),
                          ({'version': 'latest'}, '--version is the version')):
            with self.assertRaises(ml.MacroError, msg=kw) as err:
                self.approve(**kw)
            self.assertIn(words, str(err.exception), kw)
        self.assertEqual(self.records_text(), before)
        self.approve()
        with self.assertRaises(ml.MacroError) as err:
            self.approve()
        self.assertIn('is approved already', str(err.exception))
        self.assertEqual(self.level()['level'], 3)

    def test_an_intervened_pass_is_no_played_pass(self):
        row = self.passed()
        rows = ml.ledger(self.lab.lib())[0]
        bent = dict(row, ladder='QUEST RESULT INTERVENED (every rung has its evidence, some only through a declared '
                                'intervention)')
        bent['seal'] = ml.seal_of(bent)
        (self.lab.base / 'tries.json').write_text(ml.ledger_text([bent]), encoding='utf-8', newline='\n')
        self.assertEqual(ml.ledger(self.lab.lib())[1], [])
        self.assertEqual(self.level()['level'], 0)
        with self.assertRaises(ml.MacroError) as err:
            self.review()
        self.assertIn('not a played pass', str(err.exception))
        self.assertTrue(rows)


class NeverHigherTests(Base):
    """A level is never higher than its records allow: a record typed, edited, put on the wrong try, out of order or in
    another form is refused by the check and raises nothing."""

    def sealed(self, rec):
        rec = dict(rec)
        rec.pop('seal', None)
        rec['seal'] = ml.seal_of(rec)
        return rec

    def good_records(self):
        self.passed()
        self.review()
        self.approve()
        return json.loads(self.records_text())['records'][:-1]

    def test_a_typed_or_edited_record_is_refused_and_raises_nothing(self):
        review, approval = self.good_records()
        # edited: what was seen changed after it was sealed
        self.write_records([dict(review, saw='Something else was seen on the screen')])
        errs = self.lab.lib().check()
        self.assertTrue(any('record 1: its seal is not the SHA-256 of its fields' in e for e in errs), errs)
        self.assertEqual(self.level()['level'], 1)
        # typed: an approval with a made-up seal on a good review
        self.write_records([review, dict(approval, seal='1' * 64)])
        self.assertTrue(any('record 2: its seal is not' in e for e in self.lab.lib().check()))
        self.assertEqual(self.level()['level'], 2)
        # a record outside the schema, sealed: a name for the role, a field it does not have
        self.write_records([self.sealed(dict(review, by='Sam'))])
        self.assertTrue(any("record 1.by: 'Sam' is not one of" in e for e in self.lab.lib().check()))
        self.assertEqual(self.level()['level'], 1)
        self.write_records([self.sealed(dict(review, level=3))])
        self.assertTrue(any('level is not a field of the schema' in e for e in self.lab.lib().check()))
        self.assertEqual(self.level()['level'], 1)
        # the good records again: both hold
        self.write_records([review, approval])
        self.assertEqual(self.lab.lib().check(), [])
        self.assertEqual(self.level()['level'], 3)

    def test_a_record_on_the_wrong_try_or_out_of_order_is_refused(self):
        review, approval = self.good_records()
        failed = self.failed()
        # a review sealed on the FAILED try of another entry
        on_failed = self.sealed(dict(review, entry=QUEST, run=failed['run'], **{'try': failed['seal']},
                                     read=['logs/console.log']))
        self.write_records([on_failed])
        self.assertTrue(any('names no PASS try' in e for e in self.lab.lib().check()))
        self.assertEqual(self.level(QUEST)['level'], 0)
        # a review naming a try that is not in the ledger
        self.write_records([self.sealed(dict(review, **{'try': '0' * 64}))])
        self.assertTrue(any('names no PASS try' in e for e in self.lab.lib().check()))
        self.assertEqual(self.level()['level'], 1)
        # a review whose entry and run are not its try's
        self.write_records([self.sealed(dict(review, run='autodial_other'))])
        self.assertTrue(any('are not those of the try it names' in e for e in self.lab.lib().check()))
        # an approval with no review, one above its review, one dated before it, one twice
        self.write_records([approval])
        self.assertTrue(any('names no review above it' in e for e in self.lab.lib().check()))
        self.assertEqual(self.level()['level'], 1)
        self.write_records([approval, review])
        self.assertTrue(any('names no review above it' in e for e in self.lab.lib().check()))
        self.assertEqual(self.level()['level'], 2)
        self.write_records([review, self.sealed(dict(approval, date='2026-12-01'))])
        self.assertTrue(any('before the review it approves' in e for e in self.lab.lib().check()))
        self.assertEqual(self.level()['level'], 2)
        self.write_records([review, approval, self.sealed(dict(approval, what='Approved a second time as well'))])
        self.assertTrue(any('that review is approved already' in e for e in self.lab.lib().check()))
        self.write_records([review, review])
        self.assertTrue(any('record 2: the same record as record 1' in e for e in self.lab.lib().check()))

    def test_the_file_in_another_form_is_refused(self):
        review, approval = self.good_records()
        p = self.lab.base / 'reviews.json'
        good = self.records_text()
        p.write_text(json.dumps(json.loads(good), indent=2) + '\n', encoding='utf-8')
        self.assertTrue(any('is not in the form tools/macro_library.py review and approve write it' in e
                            for e in self.lab.lib().check()))
        p.write_text(good.replace('  "the end of the list', '  "the end of the list').replace(
            ml.REVIEWS_END, 'no end line here'), encoding='utf-8')
        self.assertTrue(any('its list ends with its end line' in e for e in self.lab.lib().check()))
        self.assertEqual(self.level()['level'], 0 + 1)
        p.write_text(good, encoding='utf-8')
        self.assertEqual(self.lab.lib().check(), [])


class PageTests(Base):
    def claims(self):
        (self.lab.base / 'claims.json').write_text(json.dumps({'schema': 'claims 1', 'claims': [
            {'id': 'ring-returned', 'source': NOTES, 'what': 'Fargoth takes his ring back and thanks the player',
             'row': 'quest-side-vvardenfell', 'register': [], 'todo': [], 'macro': SIDE, 'proof': []},
            {'id': 'no-entry-yet', 'source': NOTES, 'what': 'A follower goes through a load door with the player',
             'row': 'followers', 'register': [], 'todo': [], 'macro': None, 'proof': [],
             'why': 'no entry yet: one that walks a follower through a door is to be written'}]}, indent=1),
            encoding='utf-8')

    def test_the_index_shows_each_entry_level_with_its_version(self):
        self.failed()
        self.passed()
        index = ml.render_index(self.lab.lib(), 'v0.0.75-dev2')
        self.assertIn('| Proof in play | Last try |', index)
        self.assertNotIn('| Last try | Last pass |', index)
        self.assertNotIn('| not tried |', index)
        self.assertNotIn('| not recorded |', index)
        self.assertNotIn('not recorded yet', index)
        self.assertIn('| 1, seen in play by an automated run: v0.0.74-dev5 (2026-12-15, run autodial_explore) | '
                      'PASS v0.0.74-dev5 (2026-12-15) |', index)
        self.assertIn('| 0, not seen in play | FAILED v0.0.74-dev3 (2026-12-15) |', index)
        self.assertIn('2 entries: 0 approved by the maintainer, 0 confirmed by a reviewer, 1 seen in play by an '
                      'automated run, 1 not seen in play.', index)
        self.review()
        index = ml.render_index(self.lab.lib(), 'v0.0.75-dev2')
        self.assertIn('| 2, confirmed by a reviewer (a worker, 2026-12-18): v0.0.74-dev5 (2026-12-15, run '
                      'autodial_explore) |', index)
        self.approve()
        index = ml.render_index(self.lab.lib(), 'v0.0.75-dev2')
        self.assertIn('| 3, approved by the maintainer (v0.0.75-dev2, 2026-12-19): v0.0.74-dev5 (2026-12-15, run '
                      'autodial_explore) |', index)
        self.assertIn('### 3, approved by the maintainer', index)
        self.assertIn('2 entries: 1 approved by the maintainer, 0 confirmed by a reviewer, 0 seen in play by an '
                      'automated run, 1 not seen in play.', index)

    def test_the_quest_pages_and_the_checks_show_the_level(self):
        self.failed()
        self.passed()
        self.review()
        rows = ml.ledger(self.lab.lib())[0]
        page = ml.render_quest_page(self.lab.lib(), 'quest-side-vvardenfell', rows, 'v0.0.75-dev2')
        self.assertIn('| Entry | What it tests | Tries | Last try | Proof in play |', page)
        self.assertIn('| 2, confirmed by a reviewer (a worker, 2026-12-18): v0.0.74-dev5 (2026-12-15, run '
                      'autodial_explore) |', page)
        main = ml.render_quest_page(self.lab.lib(), 'quest-main', rows, 'v0.0.75-dev2')
        self.assertIn('| 0, not seen in play |', main)
        feats = ml.render_features_page(self.lab.lib(), rows, 'v0.0.75-dev2')
        self.assertIn('| Check | Named by | Status | Proof in play |', feats)
        self.assertIn('| `%s` | its feature | **PASSED**: ' % SIDE, feats)
        self.assertIn('| 2, confirmed by a reviewer (a worker, 2026-12-18): v0.0.74-dev5', feats)
        self.assertIn('Proof in play of these checks: 0 approved by the maintainer, 1 confirmed by a reviewer, 0 seen '
                      'in play by an automated run, 1 not seen in play.', feats)

    def test_the_claims_page_shows_each_claim_level(self):
        self.passed()
        self.review()
        self.approve()
        self.claims()
        lib = self.lab.lib()
        lv = ml.proof_level(lib, 'claim:ring-returned')
        self.assertEqual((lv['level'], lv['claim'], lv['entry']), (3, 'ring-returned', SIDE))
        none = ml.proof_level(lib, 'claim:no-entry-yet')
        self.assertEqual((none['level'], none['entry'], none['why']),
                         (0, None, 'no entry yet: one that walks a follower through a door is to be written'))
        with self.assertRaises(ml.MacroError):
            ml.proof_level(lib, 'claim:no-such-claim')
        with self.assertRaises(ml.MacroError):
            ml.proof_level(lib, 'quests/side/no_such')
        pages = ml.render_pages(lib, 'v0.0.75-dev2')
        self.assertIn(ml.CLAIMS_PAGE, pages)
        page = pages[ml.CLAIMS_PAGE]
        self.assertIn('_Generated from `%s` with AmiWind v0.0.75-dev2._' % ml.TRIES, page)
        self.assertIn('2 claims: 1 approved by the maintainer, 0 confirmed by a reviewer, 0 seen in play by an '
                      'automated run, 1 not seen in play; 1 of them with no entry yet.', page)
        self.assertIn('| `ring-returned` | %s (`quest-side-vvardenfell`) | Fargoth takes his ring back and thanks the '
                      'player | [%s](../../%s) | 3, approved by the maintainer (v0.0.75-dev2, 2026-12-19): '
                      'v0.0.74-dev5 (2026-12-15, run autodial_explore) |' % (
                          lib.features()['quest-side-vvardenfell'], SIDE, lib.get(SIDE)['path']), page)
        self.assertIn('| `no-entry-yet` | %s (`followers`) | A follower goes through a load door ' % lib.features()[
                          'followers'] +
                      'with the player | none yet: no entry yet: one that walks a follower through a door is to be '
                      'written | 0, not seen in play |', page)


class CommandLineTests(unittest.TestCase):
    def run_tool(self, *args):
        return subprocess.run([sys.executable, '-B', str(ROOT / 'tools/macro_library.py')] + list(args),
                              capture_output=True, text=True, cwd=ROOT)

    def test_the_commands_say_how(self):
        out = self.run_tool('review', 'smoke/in_play')
        self.assertEqual(out.returncode, 2)
        self.assertIn('review NAME RUN --by ROLE --saw', out.stdout)
        out = self.run_tool('approve', 'smoke/in_play', 'run1')
        self.assertEqual(out.returncode, 2)
        self.assertIn('approve NAME RUN --date YYYY-MM-DD --version V --what', out.stdout)
        out = self.run_tool('level', 'smoke/in_play', '--json')
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        lv = json.loads(out.stdout)
        self.assertIn(lv['level'], (0, 1, 2, 3))
        self.assertEqual(lv['name'], ml.PROOF_LEVELS[lv['level']])
        out = self.run_tool('level', 'smoke/no_such_entry')
        self.assertEqual(out.returncode, 2)
        claims = ml.Library(ROOT).claims()['claims']
        out = self.run_tool('level', 'claim:' + claims[0]['id'])
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertTrue(out.stdout.startswith('LEVEL claim:%s' % claims[0]['id']), out.stdout)
        for words in ('review NAME RUN --by ROLE', 'approve NAME RUN --date', 'level NAME|claim:ID'):
            self.assertIn(words, ml.__doc__)


class RealRecordsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = ml.Library(ROOT)

    def test_the_schema_is_the_tool_s(self):
        schema = json.loads((ROOT / ml.PROOF_SCHEMA).read_text(encoding='utf-8'))
        self.assertEqual(schema['$schema'], 'https://json-schema.org/draft/2020-12/schema')
        self.assertEqual(schema['$id'], 'amiwind-proof-levels-1')
        self.assertEqual(schema['properties']['format']['const'], ml.PROOF_FORMAT)
        self.assertEqual(schema['$defs']['end']['const'], ml.REVIEWS_END)
        self.assertEqual(schema['$defs']['level_name']['enum'], list(ml.PROOF_LEVELS))
        self.assertEqual(schema['$defs']['review']['properties']['by']['enum'], list(ml.REVIEW_ROLES))
        self.assertEqual(schema['$defs']['approval']['properties']['by']['const'], ml.APPROVER)
        for d in ('review', 'approval'):
            self.assertEqual(sorted(schema['$defs'][d]['required']), sorted(schema['$defs'][d]['properties']), d)
        level = schema['$defs']['level']
        self.assertEqual(sorted(level['required']), sorted(ml.no_level(None)))

    def test_the_real_records_hold_and_ship(self):
        rows, bad = ml.ledger(self.lib)
        reviews, approvals, errs = ml.proof_records(self.lib, rows)
        self.assertEqual(errs, [])
        self.assertTrue((ROOT / ml.REVIEWS).is_file())
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        for name in (ml.REVIEWS, ml.PROOF_SCHEMA, ml.CLAIMS_PAGE, 'tests/test_macro_proof_levels.py'):
            self.assertIn(name, listed)

    def test_the_real_index_shows_every_entry_level(self):
        page = (ROOT / ml.INDEX).read_text(encoding='utf-8')
        self.assertIn('| Proof in play | Last try |', page)
        levels = ml.proof_levels(self.lib)
        entries = [e for e in self.lib.entries.values() if e['header'] and not e['errors']]
        counts = ml.level_counts([levels.get(e['name'].lower()) or ml.no_level(e['name']) for e in entries])
        self.assertIn('%d entries: %s.' % (len(entries), ml.level_counts_text(counts)), page)


if __name__ == '__main__':
    unittest.main()
