# SPDX-License-Identifier: GPL-3.0-only
"""tools/stale_hunter.py and its public file docs/bugs/stalemate.json: the file passes its own check against the
register (shape, every id a register entry, no merge chains, plain text), carries no tracking query, and its counts are
the counts of its rows; the check refuses each kind of fault on a small file made here; a window of releases is
counted apart by kind. The nebulae are keyed and named by their ids (NEB-), the one form the writer, the schema, the
Dev Tracker's reader and its notes share, and a file written before is keyed by them in place. The stalemate-hunted mark: every judged entry carries one that is its judgment; the register
keeps it as a look for the staleness rule only and shows it beside the entry's own status; bug_lookup shows it. The
applied log and the plan: rows in order, ids that are no register entry kept out of tickets; merges first, parks,
then the checks in batches by kind, nothing closed before its check, entries the register moved on from left out."""
import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools'), str(ROOT / 'tests')]
import bug_lookup as L  # noqa: E402
import bug_register as br  # noqa: E402
import stale_hunter as H  # noqa: E402
from test_public_tree_tracking_links import tracking_links  # noqa: E402

FILE = ROOT / 'docs' / 'bugs' / 'stalemate.json'
REGISTER = {'TEST-ONE-01', 'TEST-TWO-02', 'TEST-THREE-03', 'TEST-FOUR-04'}
AT = '2026-12-24T02:00Z'


def judgment(**kw):
    j = {'verdict': 'needs-a-look', 'scores': {'stale': 50, 'outdated': 0, 'likely_fixed': 10, 'bigger_picture': 0},
         'suggestion': {'kind': 'recheck', 'check': 'One look in play at the hall lamp.'}, 'alternatives': [],
         'rationale': ['Not seen or checked since v0.0.1.', 'The code it names still exists.'], 'evidence': [],
         'links': [], 'merge': None, 'nebula': None, 'work': [], 'judged': {'by': 'review', 'at': AT}}
    j.update(kw)
    return j


LINE = {'version': 'v0.0.4', 'commit': 'abcdef1'}


def row(j=None, gone=None, answered=None):
    j = j if j is not None else judgment()
    hunted = None if answered or not j else H.mark(j, None, LINE, AT)
    return {'title': 'A test entry', 'area': 'tooling', 'group': 'unknown-stale', 'answered': answered,
            'hunted': hunted,
            'register_now': None,
            'signals': {'last_look': {'date': '2026-10-01', 'version': 'v0.0.1', 'what': 'first noticed'},
                        'days_since_look': 84,
                        'since_look': {'finals': 3, 'release_candidates': 0, 'dev_snapshots': 1, 'from': 'v0.0.2',
                                       'to': 'v0.0.4'},
                        'register_finals_without_look': 3, 'affected_by': [],
                        'code': {'existing': 1, 'vanished': 0, 'outside_history': 0}, 'commits_since_look': 0,
                        'page_sha256': None},
            'lineage': {'filed': {'version': 'v0.0.1', 'date': '2026-10-01'}, 'sightings': [], 'checks': [],
                        'fixes': [], 'reopenings': [], 'gone': gone},
            'judgment': j}


def rejudge(doc, i, **kw):
    """Change an entry's judgment, and its mark with it (the write makes both)."""
    doc['entries'][i]['judgment'].update(kw)
    doc['entries'][i]['hunted'] = H.mark(doc['entries'][i]['judgment'], None, LINE, AT)


def small_doc():
    doc = {'schema': H.FORMAT,
           'generated': {'by': 'test', 'at': AT, 'line': {'version': 'v0.0.4', 'commit': 'abcdef1'},
                         'register_commit': 'abcdef1'},
           'rule': {'stale': 'open, and no look in the last 3 final releases', 'window_finals': 3,
                    'newest_final': 'v0.0.4'},
           'counts': {},
           'releases': {'source': 'test', 'finals': 0, 'release_candidates': 0, 'dev_snapshots': 0, 'versions': [],
                        'changelog_without_note': [], 'note_without_changelog_line': []},
           'entries': {'TEST-ONE-01': row(), 'TEST-TWO-02': row()}, 'nebulae': {}, 'merges': [], 'runs': [],
           'applied': []}
    doc['counts'] = H.counts(doc)
    return doc


def refused(doc):
    return H.check_doc(doc, REGISTER)


class ThePublicFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(FILE.read_text(encoding='utf-8'))
        cls.register = {b['id'] for b in br.load()}

    def test_the_file_passes_its_check_against_the_register(self):
        problems = H.check_doc(self.doc, self.register)
        self.assertEqual(problems, [], '; '.join(problems[:10]))

    def test_the_check_command_passes(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = H.main(['check', '--file', str(FILE)])
        self.assertEqual(rc, 0, out.getvalue()[-2000:])

    def test_no_tracking_query_in_the_file(self):
        self.assertEqual(tracking_links(FILE.read_bytes()), [])

    def test_the_counts_are_the_counts_of_its_rows(self):
        self.assertEqual(self.doc['counts'], H.counts(self.doc))
        c = self.doc['counts']
        self.assertEqual(c['answered'] + c['to_judge'], c['stale'])

    def test_answered_rows_carry_only_the_register_status(self):
        for i, r in self.doc['entries'].items():
            if r['answered']:
                self.assertEqual(set(r['answered']), {'status'}, i)
                self.assertEqual(set(r['judgment']), {'verdict', 'judged'}, i)

    def test_every_run_names_its_line(self):
        self.assertTrue(self.doc['runs'])
        for run in self.doc['runs']:
            self.assertEqual(set(run['line']), {'version', 'commit'})


class TheCheckRefuses(unittest.TestCase):
    def test_a_small_file_passes(self):
        self.assertEqual(refused(small_doc()), [])

    def test_an_id_in_a_text_that_is_no_register_entry(self):
        doc = small_doc()
        doc['entries']['TEST-ONE-01']['judgment']['rationale'].append('Its work item WORK-ITEM-ONLY-76 is open.')
        self.assertTrue(any('WORK-ITEM-ONLY-76 is no register entry' in p for p in refused(doc)))

    def test_an_entry_or_link_that_is_no_register_entry(self):
        doc = small_doc()
        doc['entries']['TEST-NONE-09'] = row()
        doc['entries']['TEST-ONE-01']['judgment']['links'] = [
            {'entry': 'TEST-GONE-08', 'relation': 'the same lamp', 'reason': 'both name the hall lamp'}]
        p = refused(doc)
        self.assertTrue(any('TEST-NONE-09: no register entry' in x for x in p), p)
        self.assertTrue(any('TEST-GONE-08 is no register entry' in x for x in p), p)

    def test_a_merge_into_an_entry_that_itself_merges(self):
        doc = small_doc()
        doc['entries']['TEST-THREE-03'] = row()
        for a, b in (('TEST-ONE-01', 'TEST-TWO-02'), ('TEST-TWO-02', 'TEST-THREE-03')):
            doc['entries'][a]['judgment'].update(suggestion={'kind': 'merge-with', 'target': b},
                                                 merge={'keeper': b, 'reason': 'The same fault.'})
            doc['merges'].append({'entry': a, 'keeper': b, 'reason': 'The same fault.'})
        self.assertTrue(any('which itself merges' in p for p in refused(doc)))

    def test_a_merge_that_is_not_in_the_merges_list(self):
        doc = small_doc()
        doc['entries']['TEST-ONE-01']['judgment'].update(suggestion={'kind': 'merge-with', 'target': 'TEST-TWO-02'},
                                                         merge={'keeper': 'TEST-TWO-02', 'reason': 'The same.'})
        self.assertTrue(any('is not in merges' in p for p in refused(doc)))

    def test_close_outdated_without_code_shown_gone(self):
        doc = small_doc()
        doc['entries']['TEST-ONE-01']['judgment']['suggestion'] = {'kind': 'close-outdated'}
        self.assertTrue(any('no code of it is shown gone' in p for p in refused(doc)))
        doc['entries']['TEST-ONE-01']['lineage']['gone'] = {'look_date': '2026-10-01', 'names': [
            {'name': 'tools/gone.py', 'kind': 'file', 'how': 'deleted'}]}
        self.assertFalse(any('shown gone' in p for p in refused(doc)))

    def test_an_answered_row_with_more_than_the_register_status(self):
        doc = small_doc()
        doc['entries']['TEST-TWO-02'] = row(judgment(verdict='answered-by-maintainer'), answered={'status': 'Open.'})
        self.assertTrue(any('only the register' in p for p in refused(doc)))
        doc['entries']['TEST-TWO-02']['judgment'] = {'verdict': 'answered-by-maintainer',
                                                     'judged': {'by': 'review', 'at': AT}}
        self.assertEqual(refused(doc), [])

    def test_private_wording_and_machine_details(self):
        for text, why in (('We checked it on the line.', 'first person'),
                          ('It was seen at /home/someone/game.', 'machine detail'),
                          ('It works now!', 'exclamation'),
                          ('The box reads "Trapped" there.', 'double quotes')):
            doc = small_doc()
            doc['entries']['TEST-ONE-01']['judgment']['rationale'] = [text]
            self.assertTrue(any(why in p for p in refused(doc)), text)

    def test_a_game_string_in_backticks_is_the_game_s_own_words(self):
        doc = small_doc()
        doc['entries']['TEST-ONE-01']['judgment']['rationale'] = ['The subtitle `All right, I\'m listening` shows.']
        self.assertEqual(refused(doc), [])

    def test_more_than_two_alternatives(self):
        doc = small_doc()
        alt = {'suggestion': {'kind': 'keep-stale'}, 'reason': 'Until a check can be run.'}
        doc['entries']['TEST-ONE-01']['judgment']['alternatives'] = [copy.deepcopy(alt) for _ in range(3)]
        self.assertTrue(any('at most 2' in p for p in refused(doc)))

    def test_a_nebula_member_that_names_another_nebula(self):
        doc = small_doc()
        doc['entries']['TEST-ONE-01']['judgment']['nebula'] = 'NEB-lamps'
        doc['nebulae'] = {'NEB-lamps': lamps()}
        self.assertEqual(refused(doc), [])
        doc['entries']['TEST-TWO-02']['judgment']['nebula'] = 'NEB-other'
        p = refused(doc)
        self.assertTrue(any('names nebula NEB-other' in x for x in p), p)


def lamps():
    return {'title': 'Hall lamps', 'members': ['TEST-ONE-01', 'TEST-TWO-02'], 'umbrella': None, 'proposed_item': None,
            'rationale': 'Both are the hall lamp.', 'scores': None,
            'history': {'age': {}, 'sightings': {}, 'fixes': [], 'activity': {},
                        'releases': {'finals': 0, 'release_candidates': 0, 'dev_snapshots': 0, 'from': None,
                                     'to': None}}}


class TheNebulaIds(unittest.TestCase):
    """One contract for the writer, the schema, the Dev Tracker's reader and its notes: a nebula is keyed and named by
    its id, NEB- and letters, digits or -."""

    def test_the_check_refuses_a_nebula_keyed_or_named_by_anything_but_its_id(self):
        doc = small_doc()
        doc['entries']['TEST-ONE-01']['judgment']['nebula'] = 'lamps'
        doc['nebulae'] = {'lamps': lamps()}
        p = refused(doc)
        self.assertTrue(any(x.startswith("$.nebulae: key 'lamps' does not match") for x in p), p)
        self.assertTrue(any(x.startswith("$.entries.TEST-ONE-01.judgment.nebula: 'lamps' does not match") for x in p), p)
        doc['entries']['TEST-ONE-01']['judgment']['nebula'] = 'NEB-lamps'
        doc['nebulae'] = {'NEB-lamps': lamps()}
        self.assertEqual(refused(doc), [])

    def test_the_same_pattern_as_the_reader_and_the_notes(self):
        import dev_tracker
        import tracker_notes
        schema = json.loads(H.SCHEMA.read_text(encoding='utf-8'))
        self.assertEqual(H.NEBULA_ID.pattern, dev_tracker.NEBULA_ID.pattern)
        self.assertEqual(H.NEBULA_ID.pattern, tracker_notes.NEBULA_ID.pattern)
        self.assertEqual(schema['$defs']['nebula_id']['pattern'], H.NEBULA_ID.pattern)
        self.assertEqual(schema['$defs']['judgment']['properties']['nebula']['pattern'], H.NEBULA_ID.pattern)
        self.assertEqual(schema['properties']['nebulae']['propertyNames'], {'$ref': '#/$defs/nebula_id'})

    def test_the_writer_puts_neb_before_a_name_that_is_no_id(self):
        self.assertEqual([H.nebula_id(x) for x in ('lamps', 'cluster-8', 'NEB-1', 'NEB-lamps')],
                         ['NEB-lamps', 'NEB-cluster-8', 'NEB-1', 'NEB-lamps'])
        for bad in ('', 'two words', 'x' * 40, '-lamps', None):
            with self.assertRaises(SystemExit):
                H.nebula_id(bad)
        js = [{'nebula': 'lamps'}, {'nebula': None}, {'nebula': 'NEB-2'}]
        self.assertEqual(list(H.with_nebula_ids({'lamps': 1, 'NEB-2': 2}, js)), ['NEB-lamps', 'NEB-2'])
        self.assertEqual([j['nebula'] for j in js], ['NEB-lamps', None, 'NEB-2'])
        with self.assertRaises(SystemExit):
            H.with_nebula_ids({'lamps': 1, 'NEB-lamps': 2}, [])

    def test_nebula_ids_keys_the_file_written_before_the_ids_in_place_once(self):
        """The committed file with its nebulae named as the review named them (the form written before the ids) comes
        back as the committed file, and a second run changes nothing."""
        text = FILE.read_text(encoding='utf-8')
        doc = json.loads(text)
        self.assertTrue(doc['nebulae'])
        self.assertTrue(all(H.NEBULA_ID.match(k) for k in doc['nebulae']))
        old = json.loads(text)
        old['nebulae'] = {k[4:]: n for k, n in old['nebulae'].items()}
        for r in old['entries'].values():
            if (r.get('judgment') or {}).get('nebula'):
                r['judgment']['nebula'] = r['judgment']['nebula'][4:]
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'stalemate.json'
            f.write_text(H.dump(old), encoding='utf-8', newline='\n')
            self.assertNotEqual(H.check_doc(json.loads(f.read_text(encoding='utf-8')), {b['id'] for b in br.load()}),
                                [])
            for said in ('%d of %d nebulae keyed by their ids' % (len(doc['nebulae']), len(doc['nebulae'])),
                         'have their ids already'):
                out = io.StringIO()
                with redirect_stdout(out):
                    self.assertEqual(H.main(['nebula-ids', '--file', str(f)]), 0)
                self.assertIn(said, out.getvalue())
                self.assertEqual(f.read_text(encoding='utf-8'), text)


class TheMark(unittest.TestCase):
    def test_every_judged_entry_of_the_public_file_is_marked_with_its_judgment(self):
        doc = json.loads(FILE.read_text(encoding='utf-8'))
        for i, r in doc['entries'].items():
            if r['answered']:
                self.assertIsNone(r['hunted'], i)
            elif r['judgment']:
                self.assertEqual(r['hunted']['proposal'], H.proposal_of(r['judgment']), i)
                self.assertEqual(r['hunted']['verdict'], r['judgment']['verdict'], i)

    def test_a_judged_entry_without_its_mark_or_with_another_one(self):
        doc = small_doc()
        doc['entries']['TEST-ONE-01']['hunted'] = None
        self.assertTrue(any('no stalemate-hunted mark' in p for p in refused(doc)))
        doc = small_doc()
        doc['entries']['TEST-ONE-01']['judgment']['suggestion'] = {'kind': 'park', 'check': 'Until it is lifted.'}
        self.assertTrue(any('mark is not its judgment' in p for p in refused(doc)))

    def test_an_answered_entry_is_not_marked(self):
        doc = small_doc()
        doc['entries']['TEST-TWO-02'] = row(judgment(verdict='answered-by-maintainer'), answered={'status': 'Open.'})
        doc['entries']['TEST-TWO-02']['judgment'] = {'verdict': 'answered-by-maintainer',
                                                     'judged': {'by': 'review', 'at': AT}}
        doc['entries']['TEST-TWO-02']['hunted'] = H.mark(judgment(), None, LINE, AT)
        self.assertTrue(any('carries no stalemate-hunted mark' in p for p in refused(doc)))

    def test_a_kept_judgment_keeps_its_mark_and_takes_a_decision(self):
        j = judgment()
        first = H.mark(j, None, LINE, '2026-12-24T01:00Z')
        again = H.mark(j, first, {'version': 'v0.0.5', 'commit': '1234567'}, '2026-12-25T01:00Z',
                       {'status': 'agreed', 'at': '2026-12-24T03:20:00Z', 'note': 'agreed by the maintainer'})
        self.assertEqual((again['run'], again['line']), (first['run'], first['line']))
        self.assertEqual(again['decision'], {'status': 'agreed', 'at': '2026-12-24T03:20Z',
                                             'note': 'agreed by the maintainer'})
        new = H.mark(judgment(verdict='likely-fixed'), first, LINE, '2026-12-25T01:00Z')
        self.assertEqual((new['run'], new['decision']), ('2026-12-25T01:00Z', None))


def hunted_bug(**kw):
    b = {'id': 'TEST-ONE-01', 'state': 'open', 'found_date': '2026-10-01', 'found_in': 'v0.0.31',
         'hunted': [{'at': '2026-12-24T03:12Z', 'version': 'v0.0.76-dev3', 'run': '2026-12-24T03:12Z',
                     'verdict': 'needs-a-look', 'proposal': {'kind': 'recheck'}, 'decision': 'agreed'}]}
    b.update(kw)
    return b


class TheRegisterKeepsTheMark(unittest.TestCase):
    REL = {'finals': ['v0.0.70', 'v0.0.72', 'v0.0.74', 'v0.0.75'],
           'dates': {'v0.0.70': '2026-11-30', 'v0.0.72': '2026-12-06', 'v0.0.74': '2026-12-17', 'v0.0.75': '2026-12-22'}}

    def test_the_mark_is_a_look_for_the_stale_rule_only(self):
        b = hunted_bug()
        self.assertEqual(br.releases_without_look(b, self.REL), [])
        self.assertEqual(len(br.releases_without_look(b, self.REL, hunted=False)), 4)
        self.assertEqual(br.reason_kind(b, self.REL), 'hunted')
        self.assertEqual(br.last_checked_text(b), br.last_checked_text(dict(b, hunted=None)))
        self.assertIsNone(br.stale_since(b, self.REL))
        self.assertIsNotNone(br.stale_since(dict(b, hunted=None), self.REL))

    def test_the_row_says_it_was_looked_at_beside_the_entry_s_own_status(self):
        text = br.hunted_text(hunted_bug(), None, self.REL)
        self.assertIn('24 December 2026 03:12 UTC, in v0.0.76-dev3: proposal check again', text)
        self.assertTrue(text.endswith('agreed by the maintainer; still open'), text)
        for word in ('solved', 'resolved', 'processed', 'done', 'fixed'):
            self.assertNotIn(word, text.lower())
        self.assertIn('not checked in play since', br.reason_text(hunted_bug(), {}, self.REL))

    def test_the_field_s_shape(self):
        ids = {'TEST-ONE-01', 'TEST-TWO-02'}
        self.assertEqual(br.validate_hunted(hunted_bug(), ids, 'x'), [])
        for bad in ({'at': '2026-12-24 03:12'}, {'verdict': 'solved'}, {'proposal': {'kind': 'merge-with',
                                                                                     'target': 'TEST-NONE-09'}},
                    {'decision': 'yes'}, {'note': 'typed'}):
            b = hunted_bug()
            b['hunted'][0].update(bad)
            self.assertTrue(br.validate_hunted(b, ids, 'x'), bad)
        b = hunted_bug()
        b['hunted'].append(dict(b['hunted'][0]))
        self.assertTrue(br.validate_hunted(b, ids, 'x'), 'the same run twice')

    def test_the_hunted_command_appends_once_per_run_and_adds_a_late_decision(self):
        doc = {'schema': H.FORMAT, 'entries': {'TEST-ONE-01': {'hunted': H.mark(judgment(), None, LINE, AT)},
                                               'TEST-TWO-02': {'hunted': H.mark(judgment(), None, LINE, AT)}}}
        bugs = [{'id': 'TEST-ONE-01', 'state': 'open'}, {'id': 'TEST-TWO-02', 'state': 'closed'}]
        by_id = {b['id']: b for b in bugs}
        self.assertIn('1 marked', br.copy_hunts(bugs, by_id, doc))
        self.assertEqual(by_id['TEST-ONE-01']['hunted'][0]['decision'], None)
        self.assertNotIn('hunted', by_id['TEST-TWO-02'])
        doc['entries']['TEST-ONE-01']['hunted']['decision'] = {'status': 'agreed', 'at': AT, 'note': None}
        self.assertIn('1 decisions added', br.copy_hunts(bugs, by_id, doc))
        self.assertIn('1 already recorded', br.copy_hunts(bugs, by_id, doc))
        self.assertEqual(len(by_id['TEST-ONE-01']['hunted']), 1)
        self.assertEqual(br.validate_hunted(by_id['TEST-ONE-01'], set(by_id), 'x'), [])


class TheLookupShowsTheMark(unittest.TestCase):
    def test_the_lines_under_a_bug(self):
        h = H.mark(judgment(suggestion={'kind': 'merge-with', 'target': 'TEST-TWO-02', 'check': None}), None, LINE, AT)
        review = {'entries': {'TEST-ONE-01': {'hunted': h}},
                  'applied': [{'at': AT, 'version': 'v0.0.4', 'entry': 'TEST-ONE-01', 'what': 'merged',
                               'target': 'TEST-TWO-02', 'ticket': None}]}
        lines = L.review_lines({'id': 'TEST-ONE-01', 'state': 'open'}, review)
        self.assertEqual(lines[0].strip(), 'stalemate-hunted 2026-12-24 02:00 UTC in v0.0.4: proposal merge into '
                                           'TEST-TWO-02; not asked yet; still open')
        self.assertIn('merged TEST-TWO-02', lines[1])
        self.assertEqual(L.review_lines({'id': 'TEST-TWO-02', 'state': 'open'}, review), [])

    def test_the_public_file_is_read_by_the_lookup(self):
        doc = json.loads(FILE.read_text(encoding='utf-8'))
        i = next(i for i, r in sorted(doc['entries'].items()) if r['hunted'])
        out = io.StringIO()
        with redirect_stdout(out):
            L.main([i, '--review'])
        self.assertIn('stalemate-hunted ', out.getvalue())


class TheAppliedLogAndThePlan(unittest.TestCase):
    def test_an_applied_row_is_checked(self):
        doc = small_doc()
        good = {'at': AT, 'version': 'v0.0.4', 'entry': 'TEST-ONE-01', 'what': 'merged', 'target': 'TEST-TWO-02',
                'ticket': H.public_ticket('TICKET register:TEST-ONE-01 todo:WORK-ITEM-ONLY-76', REGISTER),
                'commit': None, 'decision': {'status': 'agreed', 'asks': None},
                'proposal': {'kind': 'recheck', 'target': None, 'check': None}, 'note': None}
        self.assertEqual(good['ticket'], 'TICKET register:TEST-ONE-01 todo:a work item')
        doc['applied'] = [good]
        self.assertEqual(refused(doc), [])
        for bad, why in (({'entry': 'TEST-THREE-03'}, 'not an entry of the file'),
                         ({'what': 'solved'}, 'is not one of'),
                         ({'decision': {'status': 'agreed', 'asks': 'a message id'}}, 'want null'),
                         ({'note': 'We merged it!'}, 'first person')):
            doc['applied'] = [dict(good, **bad)]
            self.assertTrue(any(why in p for p in refused(doc)), (bad, refused(doc)))
        doc['applied'] = [dict(good, at='2026-12-24T03:00Z'), dict(good, at='2026-12-24T02:00Z')]
        self.assertTrue(any('not in the order' in p for p in refused(doc)))

    def test_the_kind_of_check(self):
        for text, kind in (('Read the next full build of the line for it: the image step.', 'build or build log'),
                           ('Run the tests in tests/test_bug_lookup.py.', 'test module'),
                           ('A look in play at the pier (dbg hud on), or a run of the npc-ai macro x.',
                            'macro on the dev image'),
                           ('One run of the tool it names on the line head.', 'code read'),
                           ('Stand in St. Olms and look across the cantons.', 'session at place rows')):
            self.assertEqual(H.check_kind(text), kind, text)

    def test_the_plan_orders_merges_parks_then_checks_and_leaves_out_what_moved_on(self):
        doc = small_doc()
        for i in ('TEST-THREE-03', 'TEST-FOUR-04'):
            doc['entries'][i] = row()
        rejudge(doc, 'TEST-ONE-01', suggestion={'kind': 'merge-with', 'target': 'TEST-TWO-02'},
                merge={'keeper': 'TEST-TWO-02', 'reason': 'The same fault.'})
        doc['merges'].append({'entry': 'TEST-ONE-01', 'keeper': 'TEST-TWO-02', 'reason': 'The same fault.'})
        rejudge(doc, 'TEST-THREE-03', suggestion={'kind': 'park', 'check': 'Until the walk is turned on again.'})
        rejudge(doc, 'TEST-TWO-02', suggestion={'kind': 'close-fixed-after-check',
                                                'check': 'Run the tests in tests/test_lamp.py.'})
        for r in doc['entries'].values():
            r['hunted']['decision'] = {'status': 'agreed', 'at': AT, 'note': None}
        doc['counts'] = H.counts(doc)
        self.assertEqual(refused(doc), [])
        bugs = {'TEST-ONE-01': {'id': 'TEST-ONE-01', 'state': 'open'},
                'TEST-TWO-02': {'id': 'TEST-TWO-02', 'state': 'fixed'},
                'TEST-THREE-03': {'id': 'TEST-THREE-03', 'state': 'open'},
                'TEST-FOUR-04': {'id': 'TEST-FOUR-04', 'state': 'closed'}}
        keep = H.register_ids
        H.register_ids = lambda ref=None: bugs
        try:
            with tempfile.TemporaryDirectory() as tmp:
                f, out = Path(tmp) / 'stalemate.json', Path(tmp) / 'plan.json'
                f.write_text(H.dump(doc), encoding='utf-8')
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(H.main(['plan', '--file', str(f), '--out', str(out)]), 0)
                p = json.loads(out.read_text(encoding='utf-8'))
        finally:
            H.register_ids = keep
        ops = [s['op'] for s in p['steps']]
        self.assertEqual(ops, ['copy-marks', 'merge', 'park'])
        merge = p['steps'][1]
        self.assertEqual([w['do'] for w in merge['writes']], ['link', 'close'], 'a fixed keeper takes no sighting')
        self.assertEqual(merge['writes'][1]['kind'], 'duplicate')
        self.assertEqual(sorted(s['entry'] for s in p['skipped']), ['TEST-FOUR-04', 'TEST-TWO-02'])
        self.assertEqual(p['counts']['merges'], 1)


PASS = {'stage': 'confirmed by a test', 'who': H.CHECK_WHO, 'where': 'v0.0.4 line (abcdef1)', 'when': '2026-12-24',
        'how': 'its test module', 'why': 'OK'}


def a_register(tmp, bugs):
    """BUGS as the register in TMP/bugs, held as docs/bugs holds it (bugs.json, archive/)."""
    d = Path(tmp) / 'bugs'
    (d / 'archive').mkdir(parents=True)
    (d / 'bugs.json').write_text(json.dumps(bugs), encoding='utf-8')
    return d


class TheBackfillFromTheRegister(unittest.TestCase):
    """applied --from-register: the rows the register's own records written after the file show for its decided
    proposals, each with the record's own time and version, and each once."""

    def doc(self):
        doc = small_doc()
        for i in ('TEST-THREE-03', 'TEST-FOUR-04'):
            doc['entries'][i] = row()
        rejudge(doc, 'TEST-THREE-03', suggestion={'kind': 'merge-with', 'target': 'TEST-FOUR-04'},
                merge={'keeper': 'TEST-FOUR-04', 'reason': 'The same fault.'})
        doc['merges'].append({'entry': 'TEST-THREE-03', 'keeper': 'TEST-FOUR-04', 'reason': 'The same fault.'})
        rejudge(doc, 'TEST-FOUR-04', suggestion={'kind': 'close-fixed-after-check', 'check': 'Run its test module.'})
        for r in doc['entries'].values():
            r['hunted']['decision'] = {'status': 'agreed', 'at': AT, 'note': None}
        doc['counts'] = H.counts(doc)
        return doc

    def register(self):
        return [{'id': 'TEST-ONE-01', 'state': 'open', 'closure': [PASS]},
                {'id': 'TEST-TWO-02', 'state': 'open',
                 'reports': [{'at': '2026-12-23 09:00 +0200', 'version': 'v0.0.4', 'who': 'test', 'note': 'Before.'},
                             {'at': '2026-12-24 09:46 +0200', 'version': 'v0.0.4', 'who': 'test', 'note': 'Seen.'},
                             {'at': '2026-12-24 10:00 +0200', 'version': 'v0.0.4', 'who': 'maintainer', 'note': 'His.'},
                             {'at': '2026-12-24 11:00 +0200', 'version': 'v0.0.3', 'who': 'test', 'note': 'Elsewhere.'}]},
                {'id': 'TEST-THREE-03', 'state': 'closed',
                 'closed': {'at': '2026-12-24T04:20Z', 'by': 'developer', 'version': 'v0.0.4', 'approved': 'yes',
                            'why': {'kind': 'duplicate', 'of': 'TEST-FOUR-04'}}},
                {'id': 'TEST-FOUR-04', 'state': 'fixed', 'closure': [PASS],
                 'closed': {'at': '2026-12-24T05:00Z', 'by': 'developer', 'version': 'v0.0.4', 'approved': 'yes',
                            'why': {'kind': 'fixed'}}}]

    def run_it(self, f, d):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(H.main(['applied', '--from-register', str(d), '--file', str(f)]), 0)
        return out.getvalue()

    def test_the_rows_of_the_records_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            f, d = Path(tmp) / 'stalemate.json', a_register(tmp, self.register())
            f.write_text(H.dump(self.doc()), encoding='utf-8')
            said = self.run_it(f, d)
            got = json.loads(f.read_text(encoding='utf-8'))
            self.assertEqual([(a['at'], a['entry'], a['what'], a['target'], a['version']) for a in got['applied']],
                             [('2026-12-24', 'TEST-ONE-01', 'check-added', None, 'v0.0.4'),
                              ('2026-12-24T04:20Z', 'TEST-THREE-03', 'merged', 'TEST-FOUR-04', 'v0.0.4'),
                              ('2026-12-24T05:00Z', 'TEST-FOUR-04', 'check-passed-closed', None, 'v0.0.4'),
                              ('2026-12-24T07:46Z', 'TEST-TWO-02', 'check-failed-kept', None, 'v0.0.4')])
            self.assertIn('4 new rows', said)
            for a in got['applied']:
                self.assertEqual((a['decision'], a['commit'], a['ticket']), ({'status': 'agreed', 'asks': None}, None,
                                                                             None))
                self.assertEqual(a['proposal'], got['entries'][a['entry']]['hunted']['proposal'])
            self.assertEqual(got['counts']['applied'], {'check-added': 1, 'merged': 1, 'check-passed-closed': 1,
                                                        'check-failed-kept': 1})
            self.assertEqual(H.check_doc(got, REGISTER), [])
            text = f.read_text(encoding='utf-8')
            self.assertIn('0 new rows', self.run_it(f, d))                 # a second run adds nothing
            self.assertEqual(f.read_text(encoding='utf-8'), text)

    def test_what_is_not_its_proposal_or_keeps_no_time_is_said_and_left_out(self):
        bugs = self.register()
        bugs[2] = {'id': 'TEST-THREE-03', 'state': 'open',
                   'links': {'TEST-FOUR-04': {'kind': 'variant', 'why': 'The same fault.'}}}
        bugs[0] = {'id': 'TEST-ONE-01', 'state': 'closed',
                   'closed': {'at': '2026-12-24T06:00Z', 'by': 'developer', 'version': 'v0.0.4',
                              'approved': 'not-asked', 'why': {'kind': 'outdated'}}}
        with tempfile.TemporaryDirectory() as tmp:
            f, d = Path(tmp) / 'stalemate.json', a_register(tmp, bugs)
            f.write_text(H.dump(self.doc()), encoding='utf-8')
            said = self.run_it(f, d)
            got = json.loads(f.read_text(encoding='utf-8'))
        self.assertEqual(sorted((a['entry'], a['what']) for a in got['applied']),
                         [('TEST-FOUR-04', 'check-passed-closed'), ('TEST-TWO-02', 'check-failed-kept')])
        self.assertIn('LEFT OUT TEST-ONE-01: closed as outdated at 2026-12-24T06:00Z, which is not its proposal '
                      '(recheck); left out', said)
        self.assertIn('LEFT OUT TEST-THREE-03: linked with TEST-FOUR-04 in the register, which keeps no time for a '
                      'link; left out', said)

    def test_the_register_s_own_file(self):
        """The committed file's log: every row names an entry of the file and a register entry, and so does its
        target; the backfill from the register of this tree run twice adds nothing the second time."""
        doc = json.loads(FILE.read_text(encoding='utf-8'))
        register = {b['id'] for b in br.load()}
        self.assertTrue(doc['applied'])
        for a in doc['applied']:
            self.assertIn(a['entry'], doc['entries'])
            self.assertIn(a['entry'], register)
            if a['target']:
                self.assertIn(a['target'], register)
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'stalemate.json'
            f.write_text(FILE.read_text(encoding='utf-8'), encoding='utf-8')
            self.run_it(f, br.DATA.parent)
            text = f.read_text(encoding='utf-8')
            self.assertIn('0 new rows', self.run_it(f, br.DATA.parent))
            self.assertEqual(f.read_text(encoding='utf-8'), text)


class ReleaseWindows(unittest.TestCase):
    INDEX = {'versions': [{'version': v, 'date': d, 'kind': H.kind_of(v), 'in_changelog': True, 'has_note': True}
                          for v, d in (('v0.0.1', '2026-10-01'), ('v0.0.2-dev1', '2026-10-02'),
                                       ('v0.0.2-rc1', '2026-10-03'), ('v0.0.2', '2026-10-04'),
                                       ('v0.0.3-dev1', None), ('v0.0.3', None), ('v0.0.4', '2026-10-09'))]}

    def test_counted_apart_by_kind_after_a_version(self):
        w = H.window(self.INDEX, v_from='v0.0.1', after=True)
        self.assertEqual((w['finals'], w['release_candidates'], w['dev_snapshots']), (3, 1, 2))
        self.assertEqual(w['undated_finals'], ['v0.0.3'])
        self.assertEqual(H.window_text(w), '3 finals, 1 release candidate and 2 dev snapshots')

    def test_a_look_with_a_date_only_starts_after_that_date(self):
        w = H.window(self.INDEX, d_from='2026-10-03', after=True)
        self.assertEqual(w['from'], 'v0.0.2')
        self.assertEqual(w['finals'], 3)

    def test_the_version_order(self):
        order = sorted(['v0.0.2', 'v0.0.2-rc1', 'v0.0.10-dev1', 'v0.0.2-dev3'], key=H.vkey)
        self.assertEqual(order, ['v0.0.2-dev3', 'v0.0.2-rc1', 'v0.0.2', 'v0.0.10-dev1'])


if __name__ == '__main__':
    unittest.main()
