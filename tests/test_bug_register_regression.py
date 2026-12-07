# SPDX-License-Identifier: GPL-3.0-only
"""A closed bug that comes back is a regression, never a new bug (REGISTER-REGRESSION-HANDLER-52).

The maintainer, 25 October 2026: searches go through both open and closed bugs, so that an old bug is never opened
again as a new one when it was closed but has regressed; a regression handler that says the bug was marked closed
then and is open again now. tools/bug_register.py: `find` searches the whole
register (archives included), `add` refuses a title that nearly matches a fixed or closed bug, and `reopen` puts the
bug back to open with the next entry of its reopenings (REGISTER-REGRESSIONS-UNIFIED-72, 5 December 2026: when, the
version, who as a role, where it was seen, the closing it reopens and the regression window), its Closed record moved
into its closed history, one severity step up. Both lists only grow."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import bug_register as R  # noqa: E402

CLOSING = {'by': 'developer', 'at': '2026-10-20T12:03Z', 'version': 'v0.0.45', 'approved': 'yes',
           'why': {'kind': 'fixed'}, 'commit': '036b90a7'}
NO_RELEASES = {'dates': {}, 'finals': []}


def bug(identifier, title, state='fixed', **extra):
    b = {'id': identifier, 'title': title, 'state': state, 'fixed_in': 'v0.0.45' if state == 'fixed' else None,
         'owner_accepted': None, 'status': 'Fixed in v0.0.45.', 'severity': 'medium', 'severity_reason': 'Holes.',
         'persists_in': 'fixed in v0.0.45', 'reported_by': 'owner'}
    if state == 'fixed':
        b['closed'] = dict(CLOSING)
    elif state == 'closed':
        b['closed'] = dict(CLOSING, why={'kind': 'not-a-bug'})
    b.update(extra)
    return b


class RegressionTests(unittest.TestCase):
    def test_the_search_finds_fixed_and_closed_bugs(self):
        bugs = [bug('CHUNK-HOLES-33', 'Balmora chunks fail to load and leave holes'),
                bug('OPEN-40', 'Something else entirely', state='open')]
        self.assertEqual(R.closest(bugs, 'Balmora chunks leave holes'), [])  # open only, as before
        found = R.closest(bugs, 'Balmora chunks leave holes', states=R.STATES)
        self.assertEqual(found[0][1]['id'], 'CHUNK-HOLES-33')
        self.assertGreaterEqual(found[0][0], R.SAME_TITLE)

    def test_reopen_records_the_return_and_raises_the_severity(self):
        b = bug('CHUNK-HOLES-33', 'Balmora chunks fail to load and leave holes')
        entry = R.reopen(b, 'v0.0.52-dev1', '2026-10-26 10:00 +0200', by='abc1234', note='holes at Balmora again',
                         role='developer', commit='fedcba98')
        self.assertEqual(entry, {'n': 1, 'at': '2026-10-26T08:00Z', 'version': 'v0.0.52-dev1', 'by': 'developer',
                                 'seen_in': 'fedcba98', 'was': 'fixed', 'closing': 1,
                                 'window': {'closed_version': 'v0.0.45', 'closed_commit': '036b90a7',
                                            'seen_version': 'v0.0.52-dev1', 'seen_commit': 'fedcba98'},
                                 'what': 'holes at Balmora again', 'cause': 'abc1234'})
        self.assertEqual((b['state'], b['fixed_in'], b['owner_accepted']), ('open', None, None))
        self.assertNotIn('closed', b)
        self.assertEqual(b['closed_history'], [dict(CLOSING, n=1)])     # the closing is kept, never overwritten
        self.assertEqual(b['severity'], 'high')
        self.assertTrue(b['severity_reason'].startswith('Regressed in v0.0.52-dev1 (was medium)'))
        self.assertTrue(b['status'].startswith('REGRESSED in v0.0.52-dev1 (fixed in v0.0.45 before)'))
        self.assertEqual(b['persists_in'], ['v0.0.52-dev1'])
        self.assertEqual(R.came_back(b), 'in v0.0.52-dev1 (fixed in v0.0.45 before)')
        self.assertEqual(R.window_text(entry), 'Came back between v0.0.45 (036b90a) and v0.0.52-dev1 (fedcba9)')
        self.assertEqual(R.validate_reopenings(b, b['id']), [])

    def test_only_a_fixed_or_closed_bug_can_come_back(self):
        with self.assertRaises(ValueError):
            R.reopen(bug('OPEN-40', 'x', state='open'), 'v0.0.52', '2026-10-26')
        # an open bug whose steps are not a fix (a confirmation alone) has no fix that could have failed
        b = bug('OPEN-41', 'x', state='open', closure=[{'stage': 'confirmed by a test', 'who': 'a test',
                                                        'where': 'v0.0.52 (abc)', 'when': '2026-10-26', 'how': 'h',
                                                        'why': 'w'}])
        with self.assertRaises(ValueError):
            R.reopen(b, 'v0.0.53', '2026-10-27')

    def test_an_open_bug_closed_internally_comes_back_and_its_fix_becomes_history(self):
        # a bug fixed in source and shipped (closed internally, awaiting its confirmation) and seen again in a build that
        # holds the fix: the steps of the fix that did not hold must not stay the current fix
        steps = [{'stage': 'fixed in source', 'who': 'a gated commit', 'where': 'v0.0.52-dev3 (abc12345)',
                  'when': '2026-10-26', 'how': 'gate 1', 'why': 'the ferry waits'},
                 {'stage': 'shipped', 'who': 'the v0.0.52-dev3 build', 'where': 'v0.0.52-dev3 (abc12345, build x)',
                  'when': '2026-10-27', 'how': 'the build holds it', 'why': 'players get it'}]
        b = bug('FERRY-LEAVES-52', 'The ferry leaves without its passengers', state='open', closure=steps,
                fix_commit='abc12345', fixed_date='2026-10-26', todo='FERRY-LEAVES-52')
        entry = R.reopen(b, 'v0.0.52-dev5', '2026-10-29 10:00 +0200', note='left without them again', role='tester')
        self.assertEqual((entry['was'], entry['closing'], b['state']), ('closed internally', None, 'open'))
        self.assertEqual(entry['window'], {'closed_version': 'v0.0.52-dev3', 'closed_commit': 'abc12345',
                                           'seen_version': 'v0.0.52-dev5', 'seen_commit': 'unknown'})
        self.assertNotIn('closure', b)
        self.assertFalse(R.closed_internally(b))
        self.assertEqual(R.closure_stage(b), R.closure_stage({'id': 'X', 'state': 'open'}))
        notes = [h['note'] for h in b['history']]
        self.assertTrue(any(n.startswith('Before the regression: fixed in source, v0.0.52-dev3') for n in notes))
        self.assertTrue(any(n.startswith('Before the regression: shipped') for n in notes))
        self.assertTrue(any('Came back in v0.0.52-dev5' in n for n in notes))
        self.assertEqual(R.validate_history(b, b['id']), [])
        self.assertEqual(b['reports'][-1]['version'], 'v0.0.52-dev5')
        self.assertTrue(b['status'].startswith('REGRESSED in v0.0.52-dev5 (closed internally before: v0.0.52-dev3)'))
        self.assertEqual(b['severity'], 'high')
        self.assertNotIn('fix_commit', b)
        self.assertNotIn('closed_history', b)             # it was never fixed or closed: no closing to keep
        self.assertEqual(R.validate_reopenings(b, b['id']), [])
        self.assertEqual(R.came_back(b), 'in v0.0.52-dev5 (closed internally in v0.0.52-dev3 before)')
        self.assertTrue(R.REOPENS_CLOSED_INTERNALLY)      # the intake looks for this name before it asks for the reopen

    def test_a_critical_bug_stays_critical_and_a_closed_one_says_so(self):
        b = bug('BAD-41', 'x', state='closed', severity='critical')
        R.reopen(b, 'v0.0.52', '2026-10-26')
        self.assertEqual(b['severity'], 'critical')
        self.assertEqual(R.came_back(b), 'in v0.0.52 (closed before)')

    def test_two_returns_are_both_kept_in_time_order(self):
        b = bug('BACK-AGAIN-36', 'x')
        R.reopen(b, 'v0.0.52', '2026-10-26')
        b.update(state='fixed', fixed_in='v0.0.53', closed=dict(CLOSING, at='2026-10-28T09:00Z', version='v0.0.53',
                                                                commit='def45678'))
        R.reopen(b, 'v0.0.55', '2026-11-02')
        self.assertEqual([r['version'] for r in b['reopenings']], ['v0.0.52', 'v0.0.55'])
        self.assertEqual([r['closing'] for r in b['reopenings']], [1, 2])
        self.assertEqual([c['version'] for c in b['closed_history']], ['v0.0.45', 'v0.0.53'])
        self.assertEqual(R.came_back(b), 'in v0.0.52 (fixed in v0.0.45 before); in v0.0.55 (fixed in v0.0.53 before)')
        self.assertEqual(R.validate_reopenings(b, b['id']), [])

    def test_the_reopenings_field_is_checked(self):
        good = {'n': 1, 'at': '2026-10-26', 'version': 'v0.0.52', 'by': 'tester', 'seen_in': 'v0.0.52', 'was': 'fixed',
                'closing': None, 'window': {'closed_version': 'v0.0.45', 'closed_commit': 'unknown',
                                            'seen_version': 'v0.0.52', 'seen_commit': 'unknown'}, 'what': 'x'}
        self.assertEqual(R.validate_reopenings({}, 'A-01'), [])
        self.assertEqual(R.validate_reopenings({'reopenings': [good]}, 'A-01'), [])
        later = dict(good, n=2, at='2026-10-27', version='v0.0.53', window=dict(good['window'], seen_version='v0.0.53'))
        self.assertEqual(R.validate_reopenings({'reopenings': [good, later]}, 'A-01'), [])
        for wrong in ([], [{'version': 'v0.0.52', 'at': '2026-10-26'}], [dict(good, was='open')],
                      [dict(good, n=2)], [dict(good, at='unknown')], [dict(good, by='abc1234')],
                      [dict(good, closing=1)], [dict(good, window=dict(good['window'], seen_version='v0.0.51'))],
                      [dict(good, what='two\nlines')], [dict(good, colour='red')],
                      [dict(later, n=1), dict(good, n=2)]):
            self.assertTrue(R.validate_reopenings({'reopenings': wrong}, 'A-01'), wrong)
        # the old list is refused until backfill-since turns it into reopenings
        self.assertTrue(R.validate_reopenings({'regressions': [{'version': 'v0.0.52', 'at': '2026-10-26',
                                                                'was': 'fixed', 'fixed_in': 'v0.0.45'}]}, 'A-01'))

    def test_a_regression_needs_a_reason_of_record_at_once(self):
        # the release guard runs bug_register.py persisting --fail: an open regression without a reason stops a
        # release even when it was seen in fewer than LONG_PERSISTING releases
        back = bug('BACK-33', 'x')
        R.reopen(back, 'v0.0.52', '2026-10-26')
        fresh = bug('NEW-52', 'y', state='open', persists_in=['v0.0.52'])
        rows = dict((b['id'], reason) for b, reason in R.long_persisting([back, fresh]))
        self.assertEqual(rows, {'BACK-33': None})
        back['deferred'] = '2026-10-26: after the light audit'
        self.assertIn('deferred by the maintainer', dict((b['id'], r) for b, r in R.long_persisting([back]))['BACK-33'])
        self.assertIn('on the release TODO list',
                      dict((b['id'], r) for b, r in R.long_persisting([dict(back, deferred=None)],
                                                                        '- [ ] BACK-33 regression'))['BACK-33'])

    def test_the_page_shows_that_it_came_back(self):
        b = bug('CHUNK-HOLES-33', 'Balmora chunks fail to load and leave holes', family='chim-streamer',
                where='CHIM', reproduction='always', duplicate_of=None, found_in='v0.0.33', found_date='2026-10-09')
        R.reopen(b, 'v0.0.52', '2026-10-26', role='maintainer')
        rows = R.parse_fact_table(R.facts_table(b, {b['id']: b}, {}, NO_RELEASES))
        self.assertEqual(rows['Status reason'], 'Came back (reopened 1 time; last between v0.0.45 and v0.0.52).')
        self.assertEqual(rows['Reopened'], '&bull; 26 October 2026, time not recorded, version v0.0.52')
        self.assertEqual(rows['Regression window'], 'Came back between v0.0.45 (036b90a) and v0.0.52 (commit not recorded)')
        self.assertTrue(rows['Regression guard'].startswith('No guard recorded'))
        self.assertNotIn('Came back (regression)', rows)


if __name__ == '__main__':
    unittest.main()
