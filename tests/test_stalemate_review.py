# SPDX-License-Identifier: GPL-3.0-only
"""The Dev Tracker's stalemate review (DEV-TRACKER-STALEMATE-VIEW-76): the stalemate hunter's public results, the
register's own stalemate.json (schema aw-stalemate-public-1), as tools/dev_tracker.py serves them (the verdicts, the
leading scores, the drafts, the evidence, the signals, the lineage of each entry and the history of each nebula, the
merges, the runs, the head and the release record), the notes his answers are written as (tools/tracker_notes.py), the
endpoints of tools/toolkit_serve.py, and the review on the page amiwind-toolkit/tracker.html: the gear badge under a row's
Type chip, the cards, their groups and filters, the note each button writes, the duplicates, the launch of a run, the nebula
answer, the page as it was without the file, and the review from the public file alone, without the maintainer's notes.
The file here (tests/dev_tracker/stalemate/stalemate.json) is made up; the register's own file is read as it is, to
show that nothing of it is left out."""
import collections
import datetime
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import bug_register as br  # noqa: E402
import dev_tracker  # noqa: E402
import toolkit_serve  # noqa: E402
import tracker_notes as tn  # noqa: E402

KIT = ROOT / 'amiwind-toolkit'
FIX = ROOT / 'tests' / 'dev_tracker'
STALE = FIX / 'stalemate' / 'stalemate.json'
REAL = ROOT / 'docs' / 'bugs' / 'stalemate.json'
TAGS = {t[0] for t in tn.DEFAULT_TAGS}
DAY = datetime.datetime(2026, 12, 24, 2, 30, tzinfo=datetime.timezone.utc).timestamp()
OPEN = {'kind': 'bug', 'status': 'open', 'label': 'Open', 'priority': 'P1', 'severity': 'high', 'finished': None}
IDS = {'FIXTURE-DOOR-OPEN-01': 'bug', 'FIXTURE-DOOR-FIXED-02': 'bug', 'FIXTURE-LAMP-STALE-03': 'bug',
       'FIXTURE-LAMP-BACK-04': 'bug', 'FIXTURE-SIGN-SOURCE-05': 'bug', 'FIXTURE-GATE-ONCE-07': 'bug',
       'FIXTURE-WORK-ONE-01': 'todo'}
LAMP = {'assessed': '2026-12-23T20:00:00Z', 'suggestion': 'close-outdated', 'verdict': 'outdated'}
DOOR = {'assessed': '2026-12-23T20:01:00Z', 'suggestion': 'merge-with', 'verdict': 'part-of-bigger'}
WORK = 'The doors of the test register work as the original'
UNDATED = 'REGISTER-STALE-COUNT-UNDATED-NOTES-76'
# the rows of the made-up register the file judged (each carries the gear mark), as data-stale attributes, sorted
JUDGED_ROWS = sorted('data-stale="%s"' % i for i in ('FIXTURE-LAMP-STALE-03', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-DOOR-FIXED-02', 'FIXTURE-LAMP-BACK-04',
                                                    'FIXTURE-SIGN-SOURCE-05', 'FIXTURE-GATE-ONCE-07'))


def stale_doc(path=STALE, tags=TAGS):
    return dev_tracker.StalemateFile(path).read(tags)


def a_register(tmp, with_file=True):
    """The made-up register copied into TMP/bugs, with the made-up stalemate file beside its bugs.json (the place a
    clone has it: docs/bugs/stalemate.json), or without it."""
    folder = Path(tmp) / 'bugs'
    shutil.copytree(FIX / 'bugs', folder)
    if with_file:
        shutil.copyfile(STALE, folder / dev_tracker.STALE_NAME)
    return folder


def node_or_skip(case):
    node = shutil.which('node')
    if not node:
        case.skipTest('node is not installed')
    return node


def run_node(case, code, *args):
    """CODE run by node (on stdin: the page's text is longer than one argument may be), its printed JSON."""
    r = subprocess.run([node_or_skip(case), '-e', "eval(require('fs').readFileSync(0, 'utf8'))"] + [str(a) for a in args],
                       input=code, capture_output=True, text=True, timeout=120, env=dict(os.environ, TZ='UTC'))
    case.assertEqual(r.returncode, 0, r.stderr)
    return json.loads(r.stdout)


def iso(epoch):
    return datetime.datetime.fromtimestamp(epoch, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


class ReadTests(unittest.TestCase):
    """The public file as /tracker/stalemate.json serves it."""
    def setUp(self):
        self.doc = stale_doc()
        self.es = self.doc['entries']

    def test_the_rows_their_verdicts_and_leading_scores(self):
        d = self.doc
        self.assertEqual((d['ok'], d['schema'], d['count'], d['left_out']), (True, 'aw-stalemate-public-1', 7, 2))
        self.assertEqual(sorted(self.es), ['FIXTURE-DOOR-FIXED-02', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-GATE-ONCE-07', 'FIXTURE-LAMP-BACK-04',
                                           'FIXTURE-LAMP-STALE-03', 'FIXTURE-NOT-IN-THE-REGISTER-99', 'FIXTURE-SIGN-SOURCE-05'])
        self.assertIn('FIXTURE-BAD-SCORES-98: the four scores', d['errors'][0])
        self.assertIn('NEB-2: a nebula has two members or more', d['errors'][1])
        # the verdict's own score leads it; still live and needs a look: the highest of the four
        lead = {k: (v['verdict'], v['lead']) for k, v in self.es.items()}
        self.assertEqual(lead['FIXTURE-LAMP-STALE-03'], ('outdated', ['outdated', 81]))
        self.assertEqual(lead['FIXTURE-DOOR-OPEN-01'], ('part-of-bigger', ['bigger_picture', 77]))
        self.assertEqual(lead['FIXTURE-LAMP-BACK-04'], ('likely-fixed', ['likely_fixed', 84]))
        self.assertEqual(lead['FIXTURE-SIGN-SOURCE-05'], ('still-live', ['stale', 70]))
        self.assertEqual(lead['FIXTURE-GATE-ONCE-07'], ('needs-a-look', ['stale', 50]))
        self.assertEqual({k: v['nebula'] for k, v in self.es.items() if v['nebula']},
                         {'FIXTURE-LAMP-STALE-03': 'NEB-1', 'FIXTURE-DOOR-OPEN-01': 'NEB-1', 'FIXTURE-LAMP-BACK-04': 'NEB-1'})
        self.assertEqual([v[0] for v in d['verdicts']],
                         ['outdated', 'likely-fixed', 'part-of-bigger', 'still-live', 'needs-a-look', 'answered-by-maintainer'])
        self.assertIsNone(d['commit_url'])                                   # a commit is shown, never linked
        self.assertEqual(d['with_problems'], 1)
        self.assertEqual((self.es['FIXTURE-LAMP-STALE-03']['assessed'], self.es['FIXTURE-LAMP-STALE-03']['judged_by']),
                         ('2026-12-23T20:00:00Z', 'review'))
        # the other entries: answered by the maintainer (no card, shown as answered), not judged yet, left out
        others = d['others']
        self.assertEqual(sorted(others), ['FIXTURE-BAD-SCORES-98', 'FIXTURE-NOT-JUDGED-97', 'FIXTURE-SIGN-CLOSED-06'])
        self.assertEqual(others['FIXTURE-SIGN-CLOSED-06']['answered'], {'status': 'closed'})
        self.assertIsNone(others['FIXTURE-NOT-JUDGED-97']['answered'])
        self.assertEqual(others['FIXTURE-NOT-JUDGED-97']['signals']['days_since_look'], 120)
        # an answered judgment without his status in the file is still answered
        _, keep = dev_tracker.stale_public_entry('FIXTURE-X-01', {'judgment': {'verdict': 'answered-by-maintainer'}})
        self.assertEqual(keep['answered'], {'status': None})

    def test_the_drafts_and_the_evidence(self):
        lamp = self.es['FIXTURE-LAMP-STALE-03']
        self.assertEqual((lamp['recommend']['kind'], lamp['recommend']['tags']), ('comment', ['closed']))
        # an alternative given as a suggestion kind without tags: the note it stands for, its action beside it
        alt = lamp['alternatives'][1]
        self.assertEqual((alt['kind'], alt['tags'], alt['text'], alt['action']['kind']),
                         ('comment', ['check-in-play'], 'Recheck with the lamp macro of the test register: one run at the lamp settles it.', 'recheck'))
        rehome = self.es['FIXTURE-DOOR-OPEN-01']['alternatives'][0]          # under a work line: never a planning id
        self.assertEqual((rehome['kind'], rehome['tags'], rehome['text']),
                         ('request', [], 'Rehome under the work: ' + WORK + ': the doors work holds every door fault.'))
        gate = self.es['FIXTURE-GATE-ONCE-07']['alternatives'][0]
        self.assertEqual((gate['kind'], gate['tags'], gate['area']), ('request', ['wrong-area'], 'doors-travel'))
        door = self.es['FIXTURE-DOOR-OPEN-01']
        self.assertEqual((door['recommend']['tags'], door['recommend']['same_as']), (['same-as'], 'FIXTURE-DOOR-FIXED-02'))
        self.assertEqual(door['merge'], {'keeper': 'FIXTURE-DOOR-FIXED-02', 'reason': 'the older entry, with the fix history'})
        self.assertEqual(door['work'], [{'work': WORK, 'state': 'open'}])
        odd = self.es['FIXTURE-NOT-IN-THE-REGISTER-99']
        self.assertEqual(odd['recommend']['tags'], ['stale'])                        # a tag the tracker has not: out
        self.assertIn("'no-such-tag' is not one of the tracker's tags", odd['problems'][0])
        self.assertIn('a piece of evidence that is not {kind (commit, file, entry, work, still, log)', odd['problems'][1])   # a planning kind: out
        self.assertEqual(odd['evidence'], [])
        # the evidence: a work item is its line and its state; a name the line removed, or never held (signals.code)
        self.assertEqual([(e['kind'], e['state']) for e in door['evidence']], [('entry', None), ('work', 'open')])
        self.assertEqual([e['in_line'] for e in lamp['evidence']], [None, 'vanished', None])
        self.assertEqual([e['in_line'] for e in self.es['FIXTURE-GATE-ONCE-07']['evidence']], ['outside', 'outside'])
        problems = []
        self.assertIsNone(dev_tracker.in_line({'in_line': 'elsewhere'}, problems))
        self.assertIn("in_line 'elsewhere' is not one of present, vanished, outside", problems[0])
        # every action kind's note
        made = {k: dev_tracker.action_draft({'kind': k, 'target': 'FIXTURE-DOOR-FIXED-02', 'check': 'a still at the gate'}, 'why so')
                for k in dict(dev_tracker.STALE_ACTIONS)}
        self.assertEqual((made['merge-with']['tags'], made['merge-with']['same_as'], made['merge-with']['text']),
                         (['same-as'], 'FIXTURE-DOOR-FIXED-02', 'The same fault as FIXTURE-DOOR-FIXED-02: why so.'))
        self.assertEqual(made['close-outdated']['tags'], ['closed'])
        self.assertEqual((made['close-fixed-after-check']['tags'], made['close-fixed-after-check']['text']),
                         (['fixed', 'check-in-play'], 'Very probably fixed: why so. The check: a still at the gate.'))
        self.assertEqual((made['keep-stale']['tags'], made['recheck']['tags'], made['rehome']['kind']), (['stale'], ['check-in-play'], 'request'))
        self.assertEqual((made['park']['tags'], made['park']['text']), (['park'], 'Parked: why so.'))
        self.assertEqual(made['rehome']['text'], 'Rehome under FIXTURE-DOOR-FIXED-02: why so.')

    def test_the_signals_and_what_affects_an_entry(self):
        s = self.es['FIXTURE-LAMP-STALE-03']['signals']
        self.assertEqual(s['last_look'], {'date': '2026-11-02', 'version': 'v0.0.70', 'what': 'a sighting'})
        self.assertEqual(s['since_look'], {'finals': 3, 'release_candidates': 1, 'dev_snapshots': 9, 'from': 'v0.0.70', 'to': 'v0.0.76-dev3'})
        self.assertEqual((s['days_since_look'], s['register_finals_without_look'], s['commits_since_look']), (52, 3, 4))
        self.assertEqual(s['code'], {'existing': {'n': 1, 'names': ['src/light.c']}, 'vanished': {'n': 1, 'names': ['src/lamp.c']},
                                     'outside_history': {'n': 0, 'names': []}})
        self.assertEqual(self.es['FIXTURE-DOOR-OPEN-01']['signals']['code']['existing'], {'n': 2, 'names': []})   # a count alone
        # affected by the undated notes: the note that its age may be overstated, on the card and on the other rows
        self.assertEqual(self.es['FIXTURE-LAMP-STALE-03']['affected_notes'], [{'entry': UNDATED, 'note': 'its age may be overstated'}])
        self.assertEqual(self.doc['others']['FIXTURE-NOT-JUDGED-97']['affected_notes'][0]['entry'], UNDATED)
        self.assertEqual((self.es['FIXTURE-DOOR-FIXED-02']['affected_by'], self.es['FIXTURE-DOOR-FIXED-02']['affected_notes']),
                         (['FIXTURE-GATE-ONCE-07'], []))
        self.assertEqual(self.es['FIXTURE-LAMP-STALE-03']['gone'],
                         {'when': '2026-11-30, in v0.0.72', 'why': 'the lamp code was rewritten', 'where': 'src/lamp.c, replaced by src/light.c', 'how': 'a rewrite'})
        self.assertEqual(dev_tracker.stale_work([{'work': 'a line', 'state': 'open'}, ['another', 'done'], 'a third', {'work': ''}, 7]),
                         [{'work': 'a line', 'state': 'open'}, {'work': 'another', 'state': 'done'}, {'work': 'a third', 'state': None}])
        self.assertIsNone(dev_tracker.stale_gone({'when': ''}))

    def test_the_lineage(self):
        kept = self.es['FIXTURE-DOOR-FIXED-02']['lineage']
        self.assertEqual(kept['filed'], {'id': 'FIXTURE-DOOR-FIXED-02', 'kind': None, 'area': 'doors-travel', 'title': 'The made-up door stays shut',
                                         'version': 'v0.0.68', 'role': None, 'stamp': '2026-10-21'})
        tl = kept['timeline']
        self.assertEqual([(e['kind'], e['version']) for e in tl],                    # oldest first
                         [('filed', 'v0.0.68'), ('fixed', 'v0.0.71'), ('reopened', 'v0.0.72'), ('fixed', 'v0.0.73-dev1')])
        self.assertEqual((tl[1]['commit'], tl[1]['note'], tl[1]['at']), ('abcdef1234', 'final', '2026-11-10'))
        self.assertEqual(tl[2]['window'], 'closed in v0.0.71 at abcdef1234, seen in v0.0.72')
        self.assertEqual(kept['counts'], {'filed': 1, 'seen': 0, 'linked': 0, 'homed': 0, 'merged': 0, 'fixed': 2, 'reopened': 1})
        dup = self.es['FIXTURE-DOOR-OPEN-01']['lineage']['timeline']
        self.assertEqual([(e['kind'], e.get('note')) for e in dup], [('filed', 'The made-up door does not open'), ('seen', 'seen'), ('seen', 'the same door')])
        self.assertIsNone(self.es['FIXTURE-SIGN-SOURCE-05']['lineage'])               # none given: none
        self.assertEqual(dev_tracker.public_lineage('X-1', {}, {'reopenings': ['v0.0.70']})['reopens'], [{'version': 'v0.0.70'}])
        problems = []
        odd = dev_tracker.stale_lineage({'links': [{'entry': 'FIXTURE-DOOR-FIXED-02', 'relation': 'same-as'}], 'sightings': 'twice',
                                         'fixes': [{'commit': 'NOT A SHA', 'gate': True, 'version': 'v1'}, 'x']}, problems)
        self.assertEqual([e['kind'] for e in odd['timeline']], ['merged', 'fixed'])     # a same-as link is a merge
        self.assertNotIn('commit', odd['timeline'][1])
        self.assertEqual(len(problems), 2)
        self.assertIsNone(dev_tracker.stale_lineage([1], problems))
        self.assertIn('the lineage is not an object', problems[-1])

    def test_the_history_of_a_nebula(self):
        neb = self.doc['nebulae']['NEB-1']
        h = neb['history']
        self.assertEqual((h['age_days'], h['first_filed'], h['first_version'], h['sightings']), (64, '2026-10-20', 'v0.0.68', 4))
        self.assertEqual(h['since_first'], {'finals': 3, 'release_candidates': 1, 'dev_snapshots': 12})    # apart, never summed
        self.assertEqual(h['per_version'], {'v0.0.68': 1, 'v0.0.70': 1, 'v0.0.72': 1, 'v0.0.73-dev2': 1})
        self.assertEqual((h['last_seen'], h['last_version']), ('2026-12-10', 'v0.0.73-dev2'))
        self.assertEqual([(x['commit'], x['stage'], x['came_back'], x['came_back_in'], x['entry']) for x in h['fixes']],      # oldest first
                         [('abcdef1234', 'final', True, 'v0.0.72', 'FIXTURE-DOOR-FIXED-02'), ('fedcba98765', 'dev snapshot', False, None, 'FIXTURE-DOOR-FIXED-02')])
        self.assertEqual(h['releases'], {'finals': 3, 'release_candidates': 1, 'dev_snapshots': 12, 'from': 'v0.0.68', 'to': 'v0.0.76-dev3',
                                         'finals_list': ['v0.0.68', 'v0.0.71', 'v0.0.72']})
        self.assertEqual(h['activity'], {'commits': 17, 'from': '2026-10-20', 'to': '2026-12-20'})
        self.assertIsNone(dev_tracker.stale_history('x'))
        # the umbrella: a register entry and a work line with its state, never a planning id
        self.assertEqual(neb['umbrella'], {'entry': 'FIXTURE-DOOR-FIXED-02', 'work': WORK, 'state': 'open'})
        self.assertEqual(dev_tracker.stale_umbrella('a work line'), {'entry': None, 'work': 'a work line', 'state': None})
        self.assertEqual(dev_tracker.stale_umbrella('FIXTURE-DOOR-FIXED-02')['entry'], 'FIXTURE-DOOR-FIXED-02')
        self.assertIsNone(dev_tracker.stale_umbrella({'state': 'open'}))
        self.assertEqual(neb['rationale'], 'All three describe the same made-up room: the lamp and the door beside it.')

    def test_the_head_the_release_record_the_merges_and_the_runs(self):
        d = self.doc
        # the line as the stalemate hunter writes it ("line": {version, commit}), and the register's commit
        self.assertEqual(d['generated'], {'by': 'tools/stale_hunter.py write', 'at': '2026-12-23T20:10:00Z', 'version': 'v0.0.76-dev3', 'commit': '0123abc4567',
                                          'register_commit': '0123abc4567'})
        self.assertEqual(d['rule'], {'stale': 'open, no look in the last 3 final releases', 'window_finals': 3, 'newest_final': 'v0.0.75'})
        self.assertEqual((d['counts']['stale'], d['counts']['affected_by']), (10, {UNDATED: 2, 'FIXTURE-GATE-ONCE-07': 1}))
        rel = d['releases']
        self.assertEqual((rel['finals'], rel['release_candidates'], rel['dev_snapshots']), (3, 1, 4))
        self.assertEqual((rel['changelog_without_note'], rel['note_without_changelog_line']), (['v0.0.72-rc1'], ['v0.0.71-dev2']))
        self.assertEqual(rel['versions'][1], {'version': 'v0.0.71-dev2', 'date': '2026-11-08', 'kind': 'dev', 'in_changelog': False, 'has_note': True})
        self.assertEqual(d['merges'], [{'entry': 'FIXTURE-DOOR-OPEN-01', 'keeper': 'FIXTURE-DOOR-FIXED-02', 'reason': 'the older entry, with the fix history',
                                        'alternative': 'keep FIXTURE-DOOR-OPEN-01 instead: it was seen last'}])
        # the runs, newest first: when, on which version and commit, the scope, the counts
        self.assertEqual([(r['at'], r['version'], r['commit'], r['scope'], r['state']) for r in d['runs']],
                         [('2026-12-23T20:10:00Z', 'v0.0.76-dev3', '0123abc4567', 'unassessed', 'done'),
                          ('2026-12-20T09:00:00Z', 'v0.0.75', 'fedcba98765', 'all-stale', 'done')])
        self.assertEqual(d['runs'][0]['counts'], {'judged': 8, 'by_suggestion': {'merge-with': 1, 'close-outdated': 2}})
        self.assertEqual((d['runs'][0]['judged'], d['runs'][1]['judged']), ('2026-12-23T20:06:00Z', None))     # the line form and the flat one
        self.assertEqual(dev_tracker.stale_line({'line': {'version': 'v1.2.3', 'commit': 'abcdef1'}, 'version': 'v0', 'commit': 'zz'}), ('v1.2.3', 'abcdef1'))
        self.assertEqual(dev_tracker.stale_line({'version': 'v0.0.75', 'commit': 'fedcba98765'}), ('v0.0.75', 'fedcba98765'))
        self.assertEqual(dev_tracker.stale_line('x'), (None, None))
        self.assertEqual(dev_tracker.utc_epoch('2026-12-23T20:10:00Z'), dev_tracker.utc_epoch('x / 2026-12-23 20:10 UTC'))
        self.assertEqual(dev_tracker.stamp_at('2026-12-23T20:10:00Z'), '2026-12-23 20:10')
        self.assertEqual(dev_tracker.stamp_at('2026-12-24 02:37 +0200 / 2026-12-24 00:37 UTC'), '2026-12-24 00:37')

    def test_the_hunted_mark_and_what_was_applied(self):
        d = self.doc
        # the mark as the hunter writes it: when, the line, the run, the verdict, the proposal, the decision (none yet)
        self.assertEqual(d['entries']['FIXTURE-GATE-ONCE-07']['hunted'],
                         {'at': '2026-12-23T20:04:00Z', 'version': 'v0.0.76-dev3', 'commit': '0123abc4567', 'run': '2026-12-23T20:10:00Z',
                          'verdict': 'needs-a-look', 'proposal': {'kind': 'recheck', 'target': None, 'check': 'a still at the gate'},
                          'decision': None, 'given': True})
        # without it: made from the judgment and the file's line
        self.assertEqual(d['entries']['FIXTURE-DOOR-OPEN-01']['hunted'],
                         {'at': '2026-12-23T20:01:00Z', 'version': 'v0.0.76-dev3', 'commit': '0123abc4567', 'run': None,
                          'verdict': 'part-of-bigger', 'proposal': {'kind': 'merge-with', 'target': 'FIXTURE-DOOR-FIXED-02', 'check': None},
                          'decision': None, 'given': False})
        sign = d['others']['FIXTURE-SIGN-CLOSED-06']['hunted']                             # answered: his answer is the decision
        self.assertEqual((sign['verdict'], sign['proposal'], sign['decision']), ('answered-by-maintainer', None, {'status': 'closed', 'asks': None, 'note': None, 'at': None}))
        self.assertIsNone(d['others']['FIXTURE-NOT-JUDGED-97']['hunted'])                  # not judged: no mark
        self.assertEqual(dev_tracker.stale_hunted({'hunted': {'decision': 'agreed'}})['decision'], {'status': 'agreed', 'asks': None, 'note': None})
        self.assertIsNone(dev_tracker.stale_hunted({'hunted': {'decision': {'note': 'no status'}}})['decision'])
        # what was applied, newest first: the line form read as well as the flat one
        self.assertEqual([(x['at'], x['entry'], x['what'], x['version'], x['commit']) for x in d['applied']],
                         [('2026-12-24T02:40:00Z', 'FIXTURE-LAMP-BACK-04', 'check-failed-kept', 'v0.0.76-dev3', 'fed9876cba5'),
                          ('2026-12-24T02:30:00Z', 'FIXTURE-DOOR-OPEN-01', 'merged', 'v0.0.76-dev3', 'def5678abc9'),
                          ('2026-12-24T01:10:00Z', 'FIXTURE-SIGN-SOURCE-05', 'parked', 'v0.0.76-dev3', 'abc1234def5')])
        m = d['applied'][1]
        self.assertEqual((m['target'], m['ticket'], m['decision'], m['proposal'], m['note']),
                         ('FIXTURE-DOOR-FIXED-02', 'TICKET register FIXTURE-DOOR-OPEN-01 same as FIXTURE-DOOR-FIXED-02',
                          {'status': 'agreed', 'asks': None, 'note': 'agreed by the maintainer', 'at': None},
                          {'kind': 'merge-with', 'target': 'FIXTURE-DOOR-FIXED-02', 'check': None}, 'the older entry keeps the history'))
        self.assertIsNone(d['applied'][0]['ticket'])
        self.assertEqual(d['applied_kinds'][0], ['merged', 'merged into'])
        self.assertEqual(dev_tracker.stale_applied([{'entry': 'not an id'}, 'x', {'entry': 'A-B-01', 'ticket': ['TICKET a', 'TICKET b'], 'what': 'something new'}]),
                         [{'at': None, 'epoch': None, 'version': None, 'commit': None, 'entry': 'A-B-01', 'what': 'something new', 'target': None,
                           'ticket': 'TICKET a; TICKET b', 'decision': None, 'proposal': None, 'note': None}])
        self.assertEqual(dev_tracker.stale_applied(None), [])

    def test_what_is_refused_and_what_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = a_register(tmp) / dev_tracker.STALE_NAME
            raw = json.loads(path.read_text(encoding='utf-8'))
            f = dev_tracker.StalemateFile(path)
            self.assertTrue(f.present())
            body, packed, etag = f.answer(TAGS)
            self.assertTrue(etag.startswith('"stalemate-'))
            self.assertEqual(json.loads(body)['count'], 7)
            raw['entries'] = {'FIXTURE-SIGN-SOURCE-05': raw['entries']['FIXTURE-SIGN-SOURCE-05']}
            path.write_text(json.dumps(raw) + '\n', encoding='utf-8')       # another size: read again
            self.assertEqual(f.read(TAGS)['count'], 1)
            self.assertIsNone(f.assessment('FIXTURE-DOOR-OPEN-01', TAGS))
            self.assertEqual(f.nebula('NEB-1', TAGS)['members'][0], 'FIXTURE-LAMP-STALE-03')   # a nebula names entries
            raw['entries'] = [dict(raw['entries']['FIXTURE-SIGN-SOURCE-05'], id='FIXTURE-SIGN-SOURCE-05')]   # a list of rows too
            path.write_text(json.dumps(raw), encoding='utf-8')
            self.assertEqual(list(f.read(TAGS)['entries']), ['FIXTURE-SIGN-SOURCE-05'])
            path.write_text('{', encoding='utf-8')
            self.assertIn('not JSON', f.read(TAGS)['error'])
            path.write_text('{"schema": "aw-stalemate-1"}', encoding='utf-8')
            self.assertIn('not of the schema aw-stalemate-public-1', f.read(TAGS)['error'])
            path.write_text('{"schema": "aw-stalemate-public-1"}', encoding='utf-8')
            self.assertIn('holds no entries', f.read(TAGS)['error'])
            gone = dev_tracker.StalemateFile(Path(tmp) / 'bugs' / 'none.json')
            self.assertFalse(gone.present())
            self.assertEqual(gone.read(TAGS), {'ok': False, 'error': 'the register has no stalemate file'})
        # the register's own file: beside its bugs.json, docs/bugs/stalemate.json in a clone
        self.assertEqual(dev_tracker.stale_default(FIX / 'bugs'), (FIX / 'bugs' / 'stalemate.json').resolve())
        self.assertEqual(dev_tracker.stale_default(None), br.DATA.parent / 'stalemate.json')
        self.assertEqual(dev_tracker.stale_default(None).parts[-3:], ('docs', 'bugs', 'stalemate.json'))

    def test_the_runs_and_his_requests(self):
        runs = self.doc['runs']
        first, newest = dev_tracker.utc_epoch('2026-12-20T08:00:00Z'), dev_tracker.utc_epoch('2026-12-24T00:00:00Z')
        asked = [{'id': 'MN-20261220-001', 'stamp': 'the first', 'epoch': first, 'scope': 'all-stale', 'ids': []},
                 {'id': 'MN-20261224-002', 'stamp': 'the second', 'epoch': newest, 'scope': 'ticked', 'ids': ['FIXTURE-GATE-ONCE-07']}]
        merged = dev_tracker.stale_runs(asked, runs)
        # the first request: taken up by the first run after it; the newest: still requested, and open
        self.assertEqual([(r['request'], r['state'], r.get('version')) for r in merged['rows']],
                         [('MN-20261224-002', 'requested', None), (None, 'done', 'v0.0.76-dev3'), ('MN-20261220-001', 'done', 'v0.0.75')])
        self.assertEqual((merged['open']['request'], merged['open']['entries'], merged['open']['requested']), ('MN-20261224-002', 1, 'the second'))
        # a run record naming a request takes it up, whenever it ran
        named = dev_tracker.stale_run_rows([{'request': 'MN-20261224-002', 'at': '2026-12-20T07:00:00Z', 'scope': 'ticked', 'counts': {'judged': 1}},
                                            'x', {'at': 'no time', 'scope': 'everything'}])
        self.assertEqual([(r['request'], r['scope'], r['epoch']) for r in named], [('MN-20261224-002', 'ticked', dev_tracker.utc_epoch('2026-12-20T07:00:00Z')),
                                                                                   (None, 'everything', None)])
        merged = dev_tracker.stale_runs(asked, named)
        states = {r['request']: r['state'] for r in merged['rows'] if r['request']}
        # the newest request: taken up by the record naming it; the first: a record without a time takes up nothing
        self.assertEqual(states, {'MN-20261224-002': 'done', 'MN-20261220-001': 'requested'})
        self.assertEqual(merged['open']['request'], 'MN-20261220-001')
        self.assertIsNone(dev_tracker.stale_runs(asked[:1], runs)['open'])


class TheRegisterFileTests(unittest.TestCase):
    """The register's own stalemate file (docs/bugs/stalemate.json), as /tracker/stalemate.json serves it: no entry and
    no nebula of it is left out (its nebulae are keyed by their ids, the form the reader takes), and its counts are the
    file's own."""
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads(REAL.read_text(encoding='utf-8'))
        cls.doc = stale_doc(REAL)

    def test_nothing_of_it_is_left_out(self):
        self.assertTrue(self.doc['ok'])
        self.assertEqual((self.doc['left_out'], self.doc['errors'][:3]), (0, []))
        self.assertTrue(self.raw['nebulae'])
        self.assertEqual(sorted(self.doc['nebulae']), sorted(self.raw['nebulae']))
        named = [e['nebula'] for e in self.doc['entries'].values() if e['nebula']]
        self.assertTrue(named)
        self.assertTrue(set(named) <= set(self.doc['nebulae']))

    def test_its_counts_are_the_file_s(self):
        answered = sorted(i for i, e in self.raw['entries'].items() if e['answered'])
        self.assertEqual(self.doc['counts']['answered'], self.raw['counts']['answered'])
        self.assertEqual(self.raw['counts']['answered'], len(answered))
        self.assertEqual(sorted(i for i, o in self.doc['others'].items() if o.get('answered')), answered)
        self.assertEqual(self.doc['count'], self.raw['counts']['judged'])


class NoteTests(unittest.TestCase):
    """His answers as notes: what each kind takes and refuses, and the summary the page reads."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / 'VERSION').write_text('0.0.76-dev1\n', encoding='utf-8')
        self.store = tn.NoteStore(self.tmp, tn.Versions(self.tmp / 'VERSION'))

    def tearDown(self):
        shutil.rmtree(self.tmp, True)

    def add(self, body, entry=OPEN):
        return self.store.add(body, entry, IDS.get, now=DAY)

    def refused(self, body, entry=OPEN):
        with self.assertRaises(tn.NoteError) as e:
            self.add(body, entry)
        self.assertEqual(e.exception.status, 400, str(e.exception))
        return str(e.exception)

    @staticmethod
    def answer(**kw):
        out = {'kind': 'stalemate-answer', 'entry_kind': 'bug', 'entry_id': 'FIXTURE-DOOR-OPEN-01', 'assessment': dict(DOOR),
               'suggestion_verdict': 'agree', 'draft': 'recommended', 'as': 'comment', 'tags': ['same-as'],
               'same_as': 'FIXTURE-DOOR-FIXED-02', 'text': 'The same door fault as the other door entry.', 'nebula': 'NEB-1'}
        out.update(kw)
        return {k: v for k, v in out.items() if v is not None}

    def test_agree_with_the_suggestion_and_the_swap(self):
        rec = self.add(self.answer())
        self.assertEqual((rec['kind'], rec['suggestion_verdict'], rec['draft'], rec['as'], rec['same_as'], rec['keep'], rec['nebula']),
                         ('stalemate-answer', 'agree', 'recommended', 'comment', 'FIXTURE-DOOR-FIXED-02', 'other', 'NEB-1'))
        self.assertEqual(rec['assessment'], DOOR)                                     # the assessment it answers
        swap = self.add(self.answer(draft='swapped', keep='this', text='Keep this one, and fold FIXTURE-DOOR-FIXED-02 into it.'))
        self.assertEqual((swap['draft'], swap['keep']), ('swapped', 'this'))
        self.assertIn('the swapped draft keeps this entry', self.refused(self.answer(draft='swapped')))
        self.assertIn('the swapped draft keeps this entry', self.refused(self.answer(keep='this')))
        self.assertIn('keep is one of', self.refused(self.answer(keep='both')))
        self.assertIn('keep goes with the same-as tag', self.refused(self.answer(tags=['still-seen'], same_as=None, keep='other')))
        self.assertIn('not a duplicate of itself', self.refused(self.answer(same_as='FIXTURE-DOOR-OPEN-01')))
        self.assertIn('same_as names the entry', self.refused(self.answer(same_as='NO-SUCH-1')))
        self.assertIn('draft is one of', self.refused(self.answer(draft='mine')))
        self.assertIn('a request needs its text', self.refused(self.answer(**{'as': 'request', 'text': None, 'tags': ['needs-picture'], 'same_as': None})))
        self.assertIn('needs the reason', self.refused(self.answer(tags=['closed'], same_as=None, text=None)))
        rel = self.add(self.answer(tags=['related-to'], same_as=None, related_to=['FIXTURE-GATE-ONCE-07'], draft='changed'))
        self.assertEqual(rel['related_to'], ['FIXTURE-GATE-ONCE-07'])
        self.assertIn('related_to goes with the related-to tag', self.refused(self.answer(related_to=['FIXTURE-GATE-ONCE-07'])))
        # a parking suggestion answered
        park = self.add(self.answer(assessment=dict(DOOR, suggestion='park'), tags=['park'], same_as=None, text='Parked: not now.'))
        self.assertEqual((park['assessment']['suggestion'], park['tags']), ('park', ['park']))
        # the proposal agreed with: its kind and target (an entry, or the work's line) and its check, as a decision
        act = self.add(self.answer(action={'kind': 'merge-with', 'target': 'FIXTURE-DOOR-FIXED-02'}))
        self.assertEqual(act['action'], {'kind': 'merge-with', 'target': 'FIXTURE-DOOR-FIXED-02', 'check': None})
        home = self.add(self.answer(draft='alternative-1', tags=[], same_as=None, **{'as': 'request'},
                                    action={'kind': 'rehome', 'target': WORK}, text='Rehome under the work: ' + WORK + '.'))
        self.assertEqual(home['action'], {'kind': 'rehome', 'target': WORK, 'check': None})
        self.assertNotIn('action', rec)                                                # none sent: none kept
        for bad in ({'kind': 'burn'}, {'kind': 'recheck', 'by': 'me'}, 'merge-with'):
            self.assertIn('action is the proposal agreed with', self.refused(self.answer(action=bad)))
        self.assertIn('action.target (an entry or the work) is one line', self.refused(self.answer(action={'kind': 'rehome', 'target': 'a\nb'})))
        self.assertIn('action is the draft agreed with: it goes with suggestion_verdict agree',
                      self.refused(self.bare(suggestion_verdict='disagree', action={'kind': 'merge-with'})))

    @classmethod
    def bare(cls, **kw):
        """An answer without the draft agreed with."""
        return cls.answer(**dict({'draft': None, 'as': None, 'tags': None, 'same_as': None, 'text': None}, **kw))

    def test_disagree_and_the_rationale(self):
        no = self.add(self.bare(suggestion_verdict='disagree', comment='not the same door'))
        self.assertEqual((no['suggestion_verdict'], no['comment'], no.get('draft')), ('disagree', 'not the same door', None))
        self.assertIn('draft is the draft agreed with: it goes with suggestion_verdict agree',
                      self.refused(self.bare(suggestion_verdict='disagree', draft='recommended')))
        self.assertIn('the draft (its text and tags) goes with', self.refused(self.bare(suggestion_verdict='disagree', text='x')))
        # both parts in one note: the suggestion agreed with, the rationale disagreed with and why
        both = self.add(self.answer(rationale_verdict='disagree', rationale_why='the rewrite was elsewhere'))
        self.assertEqual((both['suggestion_verdict'], both['rationale_verdict'], both['rationale_why']), ('agree', 'disagree', 'the rewrite was elsewhere'))
        alone = self.add(self.bare(suggestion_verdict=None, rationale_verdict='agree'))
        self.assertEqual((alone['suggestion_verdict'], alone['rationale_verdict']), (None, 'agree'))
        self.assertIn('to the suggestion, to the rationale, or to both', self.refused(self.bare(suggestion_verdict=None)))
        self.assertIn('rationale_why goes with rationale_verdict', self.refused(self.answer(rationale_why='why')))
        self.assertIn('assessment names what it answers', self.refused(self.answer(assessment=dict(DOOR, by='me'))))
        self.assertIn('assessment.suggestion is one of', self.refused(self.answer(assessment=dict(DOOR, suggestion='burn'))))
        self.assertIn('nebula is a nebula id', self.refused(self.answer(nebula='CLUSTER-1')))

    def test_a_link_on_a_comment(self):
        rec = self.add({'kind': 'comment', 'entry_kind': 'bug', 'entry_id': 'FIXTURE-DOOR-OPEN-01', 'tags': ['related-to'],
                        'related_to': ['FIXTURE-GATE-ONCE-07'], 'text': 'Related to FIXTURE-GATE-ONCE-07.'})
        self.assertEqual(rec['related_to'], ['FIXTURE-GATE-ONCE-07'])
        base = {'kind': 'comment', 'entry_kind': 'bug', 'entry_id': 'FIXTURE-DOOR-OPEN-01', 'text': 'x'}
        self.assertIn('not related to itself', self.refused(dict(base, related_to=['FIXTURE-DOOR-OPEN-01'])))
        self.assertIn('no such entry to relate to', self.refused(dict(base, related_to=['NO-SUCH-1'])))
        self.assertIn('1 to 20 entry ids', self.refused(dict(base, related_to=[])))

    def test_the_nebula_and_the_run(self):
        neb = {'kind': 'stalemate-nebula', 'nebula': 'NEB-1', 'answer': 'rehome-all', 'umbrella': 'FIXTURE-DOOR-FIXED-02',
               'members': ['FIXTURE-LAMP-STALE-03', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-BACK-04']}
        rec = self.add(neb, None)
        self.assertEqual((rec['entry_id'], rec['answer'], rec['umbrella'], len(rec['members'])), (None, 'rehome-all', 'FIXTURE-DOOR-FIXED-02', 3))
        self.assertIsNone(self.add(dict(neb, umbrella=None), None)['umbrella'])          # an umbrella that is a work line alone: none named
        self.assertEqual(self.add(dict(neb, answer='rehome-some', members=['FIXTURE-LAMP-STALE-03']), None)['members'], ['FIXTURE-LAMP-STALE-03'])
        self.assertEqual(self.add(dict(neb, answer='disagree', members=[], comment='two rooms'), None)['comment'], 'two rooms')
        self.assertIn('a rehoming names the members', self.refused(dict(neb, answer='rehome-some', members=[]), None))
        self.assertIn('no such entry', self.refused(dict(neb, members=['NO-SUCH-1']), None))
        self.assertIn('is on no entry', self.refused(dict(neb, entry_kind='bug', entry_id='FIXTURE-DOOR-OPEN-01')))
        run = self.add({'kind': 'stalemate-run', 'scope': 'unassessed'}, None)
        self.assertEqual((run['scope'], run['ids'], run['entry_id']), ('unassessed', [], None))
        ticked = self.add({'kind': 'stalemate-run', 'scope': 'ticked', 'ids': ['FIXTURE-GATE-ONCE-07', 'FIXTURE-GATE-ONCE-07']}, None)
        self.assertEqual(ticked['ids'], ['FIXTURE-GATE-ONCE-07'])
        self.assertIn('needs the entries', self.refused({'kind': 'stalemate-run', 'scope': 'ticked'}, None))
        self.assertIn('only a run of the ticked entries', self.refused({'kind': 'stalemate-run', 'scope': 'all-stale', 'ids': ['FIXTURE-GATE-ONCE-07']}, None))
        self.assertIn('scope is one of', self.refused({'kind': 'stalemate-run', 'scope': 'everything'}, None))
        # the summary the page reads: by entry, by nebula, the runs, oldest first
        self.add(self.answer())
        got = self.store.stalemate()
        self.assertEqual(list(got['entries']), ['FIXTURE-DOOR-OPEN-01'])
        self.assertEqual(got['entries']['FIXTURE-DOOR-OPEN-01'][0]['same_as'], 'FIXTURE-DOOR-FIXED-02')
        self.assertIsNone(got['entries']['FIXTURE-DOOR-OPEN-01'][0]['review'])         # no reviewer's answer yet
        self.assertEqual([x['answer'] for x in got['nebulae']['NEB-1']], ['rehome-all', 'rehome-all', 'rehome-some', 'disagree'])
        self.assertEqual([x['scope'] for x in got['runs']], ['unassessed', 'ticked'])
        self.assertEqual(got['runs'][0]['epoch'], DAY)                                   # the request's time, for its run


class Served(unittest.TestCase):
    """The server with a copy of the made-up register (its stalemate.json beside bugs.json, or none: FILE) and the
    work items; NOTES: the maintainer's notes in a fresh folder, or none at all (a plain clone: no private store)."""
    NAMES = ('tracker_bugs', 'tracker_todo', 'tracker_notes', 'tracker_store', 'tracker_access', 'tracker_token', 'tracker_stale',
             'tracker_peer')
    FILE = True
    NOTES = True

    def setUp(self):
        H = toolkit_serve.Handler
        self.saved = {n: getattr(H, n) for n in self.NAMES}
        self.tmp = Path(tempfile.mkdtemp())
        self.register = a_register(self.tmp, self.FILE)
        H.tracker_bugs, H.tracker_todo = dev_tracker.BugTable(self.register), dev_tracker.TodoFile(FIX / 'todo.json')
        H.tracker_stale = None                         # the register's own stalemate.json, found on the first ask
        if self.NOTES:
            (self.tmp / 'notes').mkdir()
            (self.tmp / 'VERSION').write_text('0.0.76-dev1\n', encoding='utf-8')
            H.tracker_notes = self.tmp / 'notes'
            H.tracker_store = tn.NoteStore(self.tmp / 'notes', tn.Versions(self.tmp / 'VERSION'))
            H.tracker_access = tn.Access(self.tmp / 'notes')
            H.tracker_token = 'page-token'
        else:
            H.tracker_notes = H.tracker_store = H.tracker_access = H.tracker_token = None
        self.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        for name, value in self.saved.items():
            setattr(toolkit_serve.Handler, name, value)
        shutil.rmtree(self.tmp, True)

    def ask(self, path, headers=None, method='GET', body=None):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)
        try:
            c.request(method, path, body, headers or {})
            r = c.getresponse()
            data = r.read()
        finally:
            c.close()
        return r.status, r.headers, data

    def get(self, path):
        status, _, body = self.ask(path)
        return status, json.loads(body)

    def post(self, doc):
        status, _, body = self.ask('/tracker/notes/add', {'Content-Type': 'application/json', 'X-Tracker-Token': 'page-token'},
                                   'POST', json.dumps(doc).encode('utf-8'))
        return status, json.loads(body)

    def notes(self):
        f = self.tmp / 'notes' / tn.EDITS
        return [json.loads(x) for x in f.read_text(encoding='utf-8').splitlines()] if f.exists() else []

    def write_runs(self, runs):
        """The stalemate hunter writes the file again with RUNS as its run records."""
        f = self.register / dev_tracker.STALE_NAME
        raw = json.loads(f.read_text(encoding='utf-8'))
        raw['runs'] = runs
        f.write_text(json.dumps(raw, indent=1) + '\n', encoding='utf-8')


class RouteTests(Served):
    def test_the_assessments_and_the_answers(self):
        status, doc = self.get('/tracker/stalemate.json')
        self.assertEqual((status, doc['count'], doc['schema']), (200, 7, 'aw-stalemate-public-1'))
        self.assertTrue(self.get('/tracker/bugs.json')[1]['stalemate'])
        status, doc = self.post(NoteTests.answer())
        self.assertEqual((status, doc['note']['kind'], doc['note']['keep']), (200, 'stalemate-answer', 'other'))
        st = self.get('/tracker/notes/state.json')[1]['stalemate']
        self.assertEqual(st['entries']['FIXTURE-DOOR-OPEN-01'][0]['id'], doc['note']['id'])
        status, doc = self.post(NoteTests.answer(action={'kind': 'merge-with', 'target': 'FIXTURE-DOOR-FIXED-02'}))
        st = self.get('/tracker/notes/state.json')[1]['stalemate']
        self.assertEqual((status, st['entries']['FIXTURE-DOOR-OPEN-01'][1]['action']['target']), (200, 'FIXTURE-DOOR-FIXED-02'))
        self.assertEqual(([r['state'] for r in st['runs']], st['open']), (['done', 'done'], None))   # the file's own runs
        # an entry or a nebula the file has no card of (one answered by the maintainer too): refused, nothing written
        for entry_kind, entry_id in (('todo', 'FIXTURE-WORK-ONE-01'), ('bug', 'FIXTURE-SIGN-CLOSED-06')):
            status, doc = self.post({'kind': 'stalemate-answer', 'entry_kind': entry_kind, 'entry_id': entry_id,
                                     'assessment': dict(DOOR), 'rationale_verdict': 'agree'})
            self.assertEqual((status, doc['error']), (409, 'the stalemate review has no assessment of %s now: load the review again' % entry_id))
        status, doc = self.post({'kind': 'stalemate-nebula', 'nebula': 'NEB-9', 'answer': 'disagree'})
        self.assertEqual(status, 409)
        status, doc = self.post({'kind': 'stalemate-nebula', 'nebula': 'NEB-1', 'answer': 'rehome-all', 'members': ['FIXTURE-LAMP-STALE-03', 'FIXTURE-DOOR-OPEN-01']})
        self.assertEqual(status, 200)
        self.assertEqual([n['kind'] for n in self.notes()], ['stalemate-answer', 'stalemate-answer', 'stalemate-nebula'])

    def test_one_run_at_a_time(self):
        status, doc = self.post({'kind': 'stalemate-run', 'scope': 'unassessed'})
        self.assertEqual(status, 200)
        first, at = doc['note']['id'], doc['note']['epoch']
        st = self.get('/tracker/notes/state.json')[1]['stalemate']
        self.assertEqual((st['open']['request'], st['open']['state']), (first, 'requested'))
        status, doc = self.post({'kind': 'stalemate-run', 'scope': 'all-stale'})
        self.assertEqual((status, doc['error']), (409, 'a run is requested already (%s): one at a time' % first))
        # the stalemate hunter ran after it and wrote the file again: that run took it up, the next may be asked for
        old = json.loads((self.register / dev_tracker.STALE_NAME).read_text(encoding='utf-8'))['runs']
        self.write_runs(old + [{'at': iso(at + 60), 'version': 'v0.0.76-dev3', 'commit': '0123abc4567', 'scope': 'unassessed', 'counts': {'judged': 1}}])
        status, doc = self.post({'kind': 'stalemate-run', 'scope': 'all-stale'})
        self.assertEqual(status, 200)
        second = doc['note']['id']
        st = self.get('/tracker/notes/state.json')[1]['stalemate']
        states = {r.get('request'): r['state'] for r in st['runs'] if r.get('request')}
        self.assertEqual((states, st['open']['request']), ({first: 'done', second: 'requested'}, second))
        self.assertEqual(len(st['runs']), 4)                                     # the file's two, the one that took the first, the open one
        # a run record naming the request takes it up, whenever it ran
        self.write_runs(old + [{'at': iso(at + 60), 'scope': 'unassessed'}, {'request': second, 'at': iso(at - 3600), 'scope': 'all-stale'}])
        st = self.get('/tracker/notes/state.json')[1]['stalemate']
        self.assertIsNone(st['open'])
        self.assertEqual(self.post({'kind': 'stalemate-run', 'scope': 'unassessed'})[0], 200)

    def test_the_review_is_public(self):
        # another machine of an allowed network, without the access key: the review as the register, its notes need the key
        H = toolkit_serve.Handler
        H.tracker_access = tn.Access(self.tmp / 'notes', allow=['10.0.0.0/8'])
        H.tracker_peer = lambda handler: '10.0.0.5'
        status, doc = self.get('/tracker/stalemate.json')
        self.assertEqual((status, doc['count']), (200, 7))
        status, doc = self.get('/tracker/notes/state.json')                # read-only: no token, no notes, no run requests
        self.assertEqual((status, doc['can_write'], doc['need_key'], 'stalemate' in doc, 'token' in doc), (200, False, True, False, False))
        self.assertEqual(self.post(NoteTests.answer())[0], 403)
        self.assertEqual(self.notes(), [])


class WithoutTheFileTests(Served):
    FILE = False

    def test_nothing_of_the_review(self):
        status, doc = self.get('/tracker/stalemate.json')
        self.assertEqual(status, 404)
        self.assertIn('the register has no stalemate file (stalemate.json)', doc['error'])
        self.assertFalse(self.get('/tracker/bugs.json')[1]['stalemate'])
        self.assertIsNone(self.get('/tracker/notes/state.json')[1]['stalemate'])
        for body in (NoteTests.answer(), {'kind': 'stalemate-run', 'scope': 'unassessed'}):
            status, doc = self.post(body)
            self.assertEqual(status, 404, doc)
        self.assertEqual(self.notes(), [])


class PublicTests(Served):
    """A plain clone: the register's stalemate.json, no private store at all."""
    NOTES = False

    def test_the_file_alone(self):
        status, doc = self.get('/tracker/stalemate.json')
        self.assertEqual((status, doc['ok'], doc['count'], len(doc['runs'])), (200, True, 7, 2))
        bugs = self.get('/tracker/bugs.json')[1]
        self.assertEqual((bugs['stalemate'], bool(bugs.get('maintainer'))), (True, False))
        self.assertEqual(self.post(NoteTests.answer())[0], 404)                       # nothing can be written


class StartTests(unittest.TestCase):
    NAMES = ('tracker_bugs', 'tracker_todo', 'tracker_notes', 'tracker_store', 'tracker_access', 'tracker_token', 'tracker_stale',
             'live_dir', 'live_fixed', 'live_settings', 'gallery_settings', 'mesh_cache', 'mesh_exporter')

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.kept = {k: getattr(toolkit_serve.Handler, k) for k in self.NAMES}

    def tearDown(self):
        for k, v in self.kept.items():
            setattr(toolkit_serve.Handler, k, v)
        shutil.rmtree(self.tmp, True)

    def start(self, *args):
        with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            toolkit_serve.main(list(args) + ['--settings', str(self.tmp / 'settings.json'), '--port', '0'])
        return err.getvalue()

    def test_the_option(self):
        self.assertIn('--stalemate-file wants a file in an existing folder', self.start('--stalemate-file', str(self.tmp)))
        self.assertIn('--stalemate-file wants a file in an existing folder', self.start('--stalemate-file', str(self.tmp / 'no' / 'a.json')))
        # alone it is something to serve: the start stops only at a later, unrelated option
        said = self.start('--stalemate-file', str(self.tmp / 'stalemate.json'), '--mesh-data-files', str(self.tmp))
        self.assertIn('need --mesh-cache DIR', said)
        self.assertEqual(toolkit_serve.Handler.tracker_stale.path, (self.tmp / 'stalemate.json').resolve())
        # without it: the register's own file, found on the first ask
        self.start('--mesh-data-files', str(self.tmp))
        self.assertIsNone(toolkit_serve.Handler.tracker_stale)
        toolkit_serve.Handler.tracker_bugs = dev_tracker.BugTable(FIX / 'bugs')
        self.assertEqual(toolkit_serve.Handler.stale_file().path, (FIX / 'bugs' / 'stalemate.json').resolve())


class PageTests(unittest.TestCase):
    """The review's own functions on the page, with the made-up file."""
    @classmethod
    def setUpClass(cls):
        cls.html = (KIT / 'tracker.html').read_text(encoding='utf-8')
        cls.doc = stale_doc()
        cls.rows = json.loads(dev_tracker.BugTable(FIX / 'bugs').answer(todo=True, stalemate=True)[0])['rows'] + \
            dev_tracker.TodoFile(FIX / 'todo.json').answer()[0]['rows']
        cls.tags = [{'id': t[0], 'label': t[1], 'description': t[2], 'status': t[3]} for t in tn.DEFAULT_TAGS]

    def page(self, code, doc=None, rows=None):
        part = self.html[self.html.index("// ---- the page's own text"):self.html.index("// ---- end of the page's own text")]
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'in.json'
            f.write_text(json.dumps({'doc': self.doc if doc is None else doc, 'rows': self.rows if rows is None else rows,
                                     'tags': self.tags}), encoding='utf-8')
            return run_node(self, part + "\nconst IN = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));\n"
                            "const D = IN.doc, ROWS = IN.rows, TAGS = IN.tags, E = D.entries;\n" + code, f)

    def test_the_badge_and_the_column(self):
        got = self.page(r'''
const row = id => ROWS.find(x => x.id === id);
const r = {stale: D, full: true, label: {}, tags: [], still: new Set(['open']), status: {}, type: {}};
console.log(JSON.stringify({
  badge: staleBadge(E['FIXTURE-LAMP-STALE-03'], D),
  cells: ['FIXTURE-LAMP-STALE-03', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-DOOR-FIXED-02'].map(id => staleCell(row(id), D)),
  none: staleCell(Object.assign({}, row('FIXTURE-LAMP-STALE-03'), {id: 'UNASSESSED-01'}), D),
  answered: staleCell({id: 'FIXTURE-SIGN-CLOSED-06', status: 'stale'}, D),
  answered_closed: staleCell(row('FIXTURE-SIGN-CLOSED-06'), D),
  unjudged: staleCell({id: 'FIXTURE-NOT-JUDGED-97', status: 'stale'}, D),
  words: [huntedText({at: '2026-12-24T01:00:00Z', version: 'v0.0.76-dev3', proposal: {kind: 'recheck', check: 'check again'}, decision: null}, {status: 'open', status_text: 'Open, since 1 December'}),
          huntedText({at: '2026-12-24T01:00:00Z', version: 'v0.0.76-dev3', proposal: {kind: 'park'}, decision: {status: 'agreed', note: 'agreed by the maintainer'}},
                     {status: 'fixed-in-source', status_text: 'Fixed in source, since 10 December'}),
          huntedText({}, null), huntedText(null, null)],
  panel: ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-SIGN-CLOSED-06'].map(id => entryHtml({kind: 'bug', id, title: 'T', facts: []}, false, row(id), r).left)
    .concat([entryHtml({kind: 'bug', id: 'FIXTURE-DOOR-OPEN-01', title: 'T', facts: []}, false, row('FIXTURE-DOOR-OPEN-01'), Object.assign({}, r, {stale: null})).left]),
  head: [headHtml(['type', 'id', 'status'], []).includes('c-sm'), headHtml(['type', 'id', 'status'], []).includes(GEAR)],
  // the mark's cell in a row: under the Type chip; with no Type column, under the status; with neither, the first column
  home: [['type', 'id', 'status'], ['id', 'status'], ['id', 'title']].map(keys => {
    const h = rowHtml(row('FIXTURE-LAMP-STALE-03'), keys, r, new Set());
    return [keys.filter(k => (h.match(new RegExp('<td class="c-' + k + '"[^>]*>([\\s\\S]*?)</td>')) || ['', ''])[1].includes('data-stale=')), h.includes('c-sm'),
            (h.match(/<td class="c-([a-z]+)"[^>]*>(?:(?!<\/td>)[\s\S])*?<div class="tsm"><button type="button" class="smb smb-outdated"/) || [])[1] || null];
  }),
  type_cell: (rowHtml(row('FIXTURE-LAMP-STALE-03'), ['type', 'id'], r, new Set()).match(/<td class="c-type"[^>]*>([\s\S]*?)<\/td>/) || [])[1],
  off: rowHtml(row('FIXTURE-LAMP-STALE-03'), ['type', 'id'], Object.assign({}, r, {stale: null}), new Set()).includes('tsm'),
  group: rowsHtml([row('FIXTURE-LAMP-STALE-03')], ['id'], r, new Set(), [['fix', 1]], 10).match(/colspan="(\d+)"/)[1],
}));''')
        self.assertIn('class="smb smb-outdated" data-stale="FIXTURE-LAMP-STALE-03"', got['badge'])
        self.assertIn('title="The stalemate review: Outdated (the system it describes was replaced or rewritten). Stale 92, Outdated 81, '
                      'Likely fixed 30, Bigger picture 44. Suggests: Close as outdated. A click opens its card in the stalemate review. '
                      'Stalemate-hunted 2026-12-23 in v0.0.76-dev3: proposal close as outdated; no decision yet; the entry is not in this table."', got['badge'])
        self.assertTrue(got['badge'].endswith('<span class="sgr" aria-hidden="true">\u2699\ufe0e</span>outdated<b>81</b></button>'))   # the gear on the mark
        # the stale row: its badge, with its status now on the pointer; a judged row that is no longer stale: the quiet mark
        self.assertEqual([bool(x) for x in got['cells']], [True, True, True])
        self.assertIn('no decision yet; the entry is unknown (stale)."', got['cells'][0])
        self.assertIn('<button type="button" class="smb smb-hunted" data-stale="FIXTURE-DOOR-OPEN-01" title="Stalemate-hunted 2026-12-23 in v0.0.76-dev3: '
                      'proposal merge with FIXTURE-DOOR-FIXED-02; no decision yet; the entry is open. A click opens its card in the stalemate review."', got['cells'][1])
        self.assertIn('>hunted</button>', got['cells'][1])
        self.assertIn('proposal close as fixed, after the check: the door macro of the test register; no decision yet; the entry is fixed.', got['cells'][2])
        for cell in got['cells'][1:]:                                                      # the mark is no fix: no tick, no fixed words, no fix colour
            self.assertNotIn('saff', cell)
            for word in ('processed', 'resolved', 'smb-likely-fixed', 'class="nb'):
                self.assertNotIn(word, cell)
        # what affects it, on the row: how many, and the note that its age may be overstated
        self.assertIn('<span class="saff" title="Affected by %s. %s: its age may be overstated">affected by 1 \u00b7 age?</span>' % (UNDATED, UNDATED), got['cells'][0])
        self.assertEqual(got['none'], '')
        self.assertIn('<span class="smb smb-answered-by-maintainer" title="The stalemate review: the maintainer answered it already (closed); not judged again. '
                      'Stalemate-hunted 2026-12-23 in v0.0.76-dev3: answered by the maintainer already; decision: closed; the entry is stale">'
                      '<span class="sgr" aria-hidden="true">\u2699\ufe0e</span>answered</span>', got['answered'])
        self.assertNotIn('<button', got['answered'])
        self.assertIn('the entry is closed"', got['answered_closed'])                    # answered, and closed now: the mark, no chip
        self.assertNotIn('saff', got['answered_closed'])
        self.assertEqual(got['words'], [
            'Stalemate-hunted 2026-12-24 in v0.0.76-dev3: proposal recheck with check again; no decision yet; the entry is open',
            'Stalemate-hunted 2026-12-24 in v0.0.76-dev3: proposal park it; decision: agreed (agreed by the maintainer); the entry is fixed in source',
            'Stalemate-hunted at a time not recorded: no proposal; no decision yet; the entry is not in this table', ''])
        # the entry's panel: the mark with its status now, and the way to its card; an answered one has no card to open
        self.assertIn('<div class="shunt"><span class="gear" aria-hidden="true">\u2699\ufe0e</span> Stalemate-hunted 2026-12-23 in v0.0.76-dev3: proposal merge with '
                      'FIXTURE-DOOR-FIXED-02; no decision yet; the entry is open <button type="button" class="lnk" data-stale="FIXTURE-DOOR-OPEN-01">'
                      'Open its card in the stalemate review</button></div>', got['panel'][0])
        self.assertIn('Stalemate-hunted 2026-12-23 in v0.0.76-dev3: answered by the maintainer already; decision: closed; the entry is closed</div>', got['panel'][1])
        self.assertNotIn('data-stale', got['panel'][1])
        self.assertNotIn('shunt', got['panel'][2])                                         # without the file: nothing
        # the way in: the gear button in the header bar, beside the page's name, with its words
        self.assertIn('<div id="bar"><h2>Dev Tracker</h2><button type="button" id="stale-open" hidden', self.html)
        self.assertEqual(self.html.count('id="stale-open"'), 1)
        self.assertIn('''$('stale-open').innerHTML = '<span class="gear" aria-hidden="true">' + GEAR + '</span><span>Stalemate review</span>';''', self.html)
        self.assertTrue(got['unjudged'].startswith('<span class="saff"'))
        # no column of its own (the maintainer, 2026-12-25): no gear heading, the mark under the row's Type chip, with
        # what affects it below it; the click on it is the table's own (data-stale), so it opens the card as before
        self.assertEqual(got['head'], [False, False])
        self.assertEqual(got['home'], [[['type'], False, 'type'], [['status'], False, 'status'], [['id'], False, 'id']])
        self.assertTrue(got['type_cell'].startswith('<span class="ty ty-'))                # the Type chip first, the mark under it
        self.assertIn('</span><div class="tsm"><button type="button" class="smb smb-outdated" data-stale="FIXTURE-LAMP-STALE-03"', got['type_cell'])
        self.assertIn('<span class="saff"', got['type_cell'])
        self.assertTrue(got['type_cell'].endswith('</div>'))
        self.assertFalse(got['off'])                                                     # without the file: nothing under the chip
        self.assertEqual(got['group'], '2')                                              # the heading row spans the eye and the columns

    def test_the_history_of_what_was_applied(self):
        got = self.page(r'''
const ctx = {kindOf: () => 'bug', rowOf: id => ROWS.find(x => x.id === id) || null, st: null, can: false, card: a => ({draft: staleDraft(a, 'recommended')})};
const v = {tab: 'history', f: staleFilters(), hf: appliedFilters(), ticked: new Set(), picks: {}, ncomment: {}, scope: 'unassessed'};
console.log(JSON.stringify({
  hist: appliedHtml(D, appliedFilters(), ctx),
  merged: appliedRows(D, {what: 'merged', q: ''}).map(x => x.entry),
  q: appliedRows(D, {what: '', q: 'lamp-back'}).map(x => x.entry),
  commit: appliedRows(D, {what: '', q: 'def5678'}).map(x => x.entry),
  ticket: appliedRows(D, {what: '', q: 'same as fixture-door-fixed'}).map(x => x.entry),
  none: appliedHtml(D, {what: 'merged', q: 'nothing like it'}, ctx),
  empty: appliedHtml(Object.assign({}, D, {applied: []}), appliedFilters(), ctx),
  queue: proposedCounts(D),
  body: staleBodyHtml(D, ROWS, v, ctx),
  word: [appliedWord(D, 'parked'), appliedWord(D, 'a new kind'), appliedWord(null, 'merged')],
}));''')
        h = got['hist']
        self.assertIn('<h4 class="sug" id="sh-h">What was applied <span class="small">3</span></h4>', h)
        self.assertIn('A proposal is not a fix: each row shows the entry\u2019s status now.', h)
        # the queue: what is proposed now, by kind
        self.assertIn('Proposed now, by kind: merge 1 \u00b7 close as outdated 1 \u00b7 close as fixed after a check 2 \u00b7 keep as stale 2 \u00b7 recheck 1', h)
        self.assertEqual(got['queue'][0], ['merge-with', 'merge', 1])
        # newest first: when, version, entry, what was done, the ticket, the commit, the decision, the entry now
        rows = re.findall(r'<tr>(<td class="nw".*?)</td></tr>', h)
        self.assertEqual(len(rows), 3)
        self.assertTrue(rows[0].startswith('<td class="nw" title="2026-12-24T02:40:00Z">2026-12-24 02:40</td><td class="mid">v0.0.76-dev3</td>'
                                           '<td class="nw"><a class="mid" href="#entry=bug/FIXTURE-LAMP-BACK-04">'), rows[0])
        self.assertIn('check failed, kept open<div class="small">the lamp still goes out</div><div class="small">The proposal: Close as fixed, after the check: the lamp macro</div>', rows[0])
        self.assertIn('<td class="mid">fed9876cba</td>', rows[0])
        self.assertIn('merged into <a class="mid" href="#entry=bug/FIXTURE-DOOR-FIXED-02">', rows[1])
        self.assertIn('<td class="small tk">TICKET register FIXTURE-DOOR-OPEN-01 same as FIXTURE-DOOR-FIXED-02</td>', rows[1])
        self.assertIn('<td class="nw"><a class="mid" href="#entry=bug/FIXTURE-DOOR-OPEN-01">FIXTURE-DOOR-OPEN-01</a></td>', rows[1])   # the id on one line
        self.assertIn('<td>agreed <span class="small">agreed by the maintainer</span></td>', rows[1])
        self.assertTrue(rows[1].endswith('<span class="st st-open">open</span>'))       # the entry's own status now
        self.assertTrue(rows[2].endswith('<span class="st st-fixed-in-source">open</span>'))
        self.assertIn('<option value="merged">merged into (1)</option>', h)
        self.assertIn('data-hf="q"', h)
        self.assertEqual((got['merged'], got['q'], got['commit'], got['ticket']),
                         (['FIXTURE-DOOR-OPEN-01'], ['FIXTURE-LAMP-BACK-04'], ['FIXTURE-DOOR-OPEN-01'], ['FIXTURE-DOOR-OPEN-01']))
        self.assertIn('No row matches what is chosen.', got['none'])
        # nothing applied yet: said so, with the queue
        self.assertIn('<p><strong>Nothing applied yet.</strong></p>', got['empty'])
        self.assertIn('Proposed now, by kind: merge 1', got['empty'])
        for word in ('<table', 'data-hf'):
            self.assertNotIn(word, got['empty'])
        # the tab, beside the others
        self.assertIn('<button type="button" data-stab="history" aria-pressed="true">History (3)</button>', got['body'])
        self.assertIn('What was applied', got['body'])
        self.assertEqual(got['word'], ['parked', 'a new kind', 'merged into'])

    def test_the_cards_their_groups_and_filters(self):
        got = self.page(r'''
const st = {entries: {'FIXTURE-DOOR-OPEN-01': [{id: 'MN-1', stamp: 's', assessment: {assessed: E['FIXTURE-DOOR-OPEN-01'].assessed}, suggestion_verdict: 'agree',
  as: 'comment', tags: ['same-as'], same_as: 'FIXTURE-DOOR-FIXED-02', keep: 'other', draft: 'recommended'}],
  'FIXTURE-LAMP-STALE-03': [{id: 'MN-2', stamp: 's', assessment: {assessed: 'an older one'}, suggestion_verdict: 'agree', as: 'comment', tags: ['closed']}]}};
const ids = f => staleCards(D, ROWS, st, Object.assign(staleFilters(), f)).map(c => c.a.id);
console.log(JSON.stringify({
  first: ids({}),
  answered: ids({answered: 'answered'}),
  all: ids({answered: 'all'}).length,
  outdated: ids({verdict: 'outdated', answered: 'all'}),
  merge: ids({action: 'merge-with', answered: 'all'}),
  area: ids({area: 'doors-travel', answered: 'all'}),
  neb: ids({nebula: 'NEB-1', answered: 'all'}), none: ids({nebula: '-', answered: 'all'}),
  by_stale: ids({sort: 'stale', answered: 'all'}), by_id: ids({sort: 'id', answered: 'all'}).slice(0, 2),
  groups: staleGroups(staleCards(D, ROWS, st, Object.assign(staleFilters(), {answered: 'all'})), D, 'verdict').map(g => [g[1], g[2].length]),
  by_action: staleGroups(staleCards(D, ROWS, st, Object.assign(staleFilters(), {answered: 'all'})), D, 'action').map(g => g[0]),
  by_nebula: staleGroups(staleCards(D, ROWS, st, Object.assign(staleFilters(), {answered: 'all'})), D, 'nebula').map(g => g[1]),
  summary: staleSummary(D, ROWS, st),
  unassessed: [staleUnassessed(D, [{id: 'FIXTURE-NOT-JUDGED-97', status: 'stale'}, {id: 'FIXTURE-SIGN-CLOSED-06', status: 'stale'}]).map(x => x.id)],
  filters: staleFiltersHtml(Object.assign(staleFilters(), {verdict: 'outdated'}), D, ROWS, st),
  key: staleKey(D),
}));''')
        # the default: the cards he has not answered; an answer to an older assessment does not count
        self.assertNotIn('FIXTURE-DOOR-OPEN-01', got['first'])
        self.assertIn('FIXTURE-LAMP-STALE-03', got['first'])
        self.assertEqual(got['first'][0], 'FIXTURE-LAMP-BACK-04')                     # the leading score, largest first
        self.assertEqual(got['answered'], ['FIXTURE-DOOR-OPEN-01'])
        self.assertEqual(got['all'], 7)
        self.assertEqual(got['outdated'], ['FIXTURE-LAMP-STALE-03'])
        self.assertEqual(got['merge'], ['FIXTURE-DOOR-OPEN-01'])
        self.assertEqual(sorted(got['area']), ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-BACK-04'])      # the register's area
        self.assertEqual(sorted(got['neb']), ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-BACK-04', 'FIXTURE-LAMP-STALE-03'])
        self.assertEqual(len(got['none']), 4)
        self.assertEqual(got['by_stale'][0], 'FIXTURE-LAMP-STALE-03')                 # stale 92
        self.assertEqual(got['by_id'], ['FIXTURE-DOOR-FIXED-02', 'FIXTURE-DOOR-OPEN-01'])
        self.assertEqual(got['groups'], [['Outdated', 1], ['Likely fixed', 2], ['Part of a bigger item', 1], ['Still live', 1], ['Needs a look', 2]])
        self.assertEqual(got['by_action'], ['merge-with', 'close-outdated', 'close-fixed-after-check', 'keep-stale', 'recheck'])
        self.assertEqual(got['by_nebula'], ['NEB-1: The made-up lamp and door of the test register', 'In no nebula'])
        self.assertTrue(got['summary'].startswith('7 assessments, 1 decided (1 one by one); 1 answered earlier; made 2026-12-23T20:10:00Z on v0.0.76-dev3 at 0123abc456; '
                                                  '2 left out: '), got['summary'])
        self.assertEqual(got['unassessed'], [['FIXTURE-NOT-JUDGED-97']])               # an answered one is not "not assessed"
        self.assertIn('<option value="outdated" selected>Outdated (1)</option>', got['filters'])
        self.assertIn('both (7)', got['filters'])
        self.assertEqual(got['key'], '2026-12-23T20:10:00Z:7')

    def test_the_line_counts_the_decisions_the_file_records(self):
        """A card is decided by his answer on the page or by the decision its stalemate-hunted mark records (several
        proposals agreed at once); the line says both apart, and the entries answered before the review come from the
        file's own count, never from his page notes. On a made-up decision and on the register's own file."""
        code = r'''
const st = {entries: {}, nebulae: {}};
console.log(JSON.stringify({
  summary: staleSummary(D, ROWS, st),
  not_yet: staleCards(D, ROWS, st, Object.assign(staleFilters(), {answered: 'unanswered'})).length,
  decided: staleCards(D, ROWS, st, Object.assign(staleFilters(), {answered: 'answered'})).map(c => [c.a.id, !!c.answer, c.decision && c.decision.status]),
  filters: staleFiltersHtml(staleFilters(), D, ROWS, st),
}));'''
        doc = json.loads(json.dumps(self.doc))
        doc['entries']['FIXTURE-GATE-ONCE-07']['hunted']['decision'] = {'status': 'agreed', 'asks': None, 'note': None,
                                                                         'at': '2026-12-24T03:20Z'}
        got = self.page(code, doc)
        self.assertTrue(got['summary'].startswith('7 assessments, 1 decided (1 agreed together on 2026-12-24, 0 one by one); '
                                                  '1 answered earlier; made 2026-12-23T20:10:00Z'), got['summary'])
        self.assertEqual((got['not_yet'], got['decided']), (6, [['FIXTURE-GATE-ONCE-07', False, 'agreed']]))
        self.assertIn('answered or decided (1)', got['filters'])
        raw = json.loads(REAL.read_text(encoding='utf-8'))
        real = stale_doc(REAL)
        decisions = [e['hunted']['decision'] for e in raw['entries'].values() if e.get('hunted') and e['hunted'].get('decision')]
        n, days = collections.Counter(d['status'] for d in decisions), {}
        for d in decisions:
            days.setdefault(d['status'], set()).add(d['at'][:10])
        together = ', '.join('%d %s together %s' % (n[s], s, 'on ' + min(days[s]) if len(days[s]) == 1 else
                                                    'from %s to %s' % (min(days[s]), max(days[s])))
                             for s in ('agreed', 'disagreed', 'changed') if n[s])
        got = self.page(code, real, [])
        self.assertTrue(decisions)
        self.assertTrue(got['summary'].startswith('%d assessments, %d decided (%s, 0 one by one); %d answered earlier; made %s' % (
            real['count'], len(decisions), together, raw['counts']['answered'], raw['generated']['at'])), got['summary'])
        self.assertNotIn('left out', got['summary'])
        self.assertEqual(got['not_yet'], real['count'] - len(decisions))
        self.assertIn('answered or decided (%d)' % len(decisions), got['filters'])

    def test_the_note_each_button_writes(self):
        got = self.page(r'''
const row = id => ROWS.find(x => x.id === id);
const card = (a, over) => Object.assign({assessed: a.assessed, draft: staleDraft(a, 'recommended'), rv: null, why: '', comment: ''}, over || {});
const door = E['FIXTURE-DOOR-OPEN-01'], lamp = E['FIXTURE-LAMP-STALE-03'], gate = E['FIXTURE-GATE-ONCE-07'];
const changed = card(lamp); changed.draft.tags = ['stale']; changed.draft.changed = true;
const empty = card(lamp); empty.draft.text = '';
console.log(JSON.stringify({
  agree: answerPayload(door, row(door.id), card(door), 'agree'),
  swap: answerPayload(door, row(door.id), card(door, {draft: staleSwap(door)}), 'agree'),
  both: answerPayload(lamp, row(lamp.id), card(lamp, {rv: 'disagree', why: ' the flicker stayed ', comment: ' mine '}), 'agree'),
  rationale: answerPayload(lamp, row(lamp.id), card(lamp, {rv: 'agree'}), null),
  disagree: answerPayload(lamp, row(lamp.id), card(lamp, {comment: 'seen last week'}), 'disagree'),
  alt: answerPayload(gate, row(gate.id), card(gate, {draft: staleDraft(gate, 'alternative-1')}), 'agree'),
  changed: answerPayload(lamp, row(lamp.id), changed, 'agree').draft,
  problems: [answerProblem(card(lamp), null, ['closed']), answerProblem(empty, 'agree', ['closed']), answerProblem(card(lamp), 'agree', ['closed'])],
  keeper: [staleKeeper(door), staleKeeper(lamp)], dups: staleDuplicates(D).map(p => p.slice(0, 2).concat([!!p[2], p[3] && p[3].alternative])),
  words: [answerWords({suggestion_verdict: 'agree', as: 'comment', tags: ['same-as'], same_as: 'FIXTURE-DOOR-FIXED-02', draft: 'recommended'}, TAGS),
          answerWords({suggestion_verdict: 'agree', keep: 'this', same_as: 'FIXTURE-DOOR-FIXED-02', draft: 'swapped'}, TAGS),
          answerWords({suggestion_verdict: 'disagree', rationale_verdict: 'agree', rationale_why: 'yes'}, TAGS)],
  link: actPayload({kind: 'bug', id: 'FIXTURE-DOOR-OPEN-01'}, {kind: 'link', of: 'FIXTURE-GATE-ONCE-07', why: ''}, TAGS),
  rehome: [suggestionText({kind: 'rehome', target: 'The doors work'}), suggestionText({kind: 'rehome', target: 'FIXTURE-DOOR-FIXED-02'}), suggestionText({kind: 'park'})],
}));''')
        a = got['agree']
        self.assertEqual({k: a[k] for k in ('kind', 'entry_kind', 'entry_id', 'suggestion_verdict', 'draft', 'as', 'tags', 'same_as', 'nebula')},
                         {'kind': 'stalemate-answer', 'entry_kind': 'bug', 'entry_id': 'FIXTURE-DOOR-OPEN-01', 'suggestion_verdict': 'agree',
                          'draft': 'recommended', 'as': 'comment', 'tags': ['same-as'], 'same_as': 'FIXTURE-DOOR-FIXED-02', 'nebula': 'NEB-1'})
        self.assertEqual(a['assessment'], DOOR)                                         # the assessment it answers
        self.assertEqual(a['action'], {'kind': 'merge-with', 'target': 'FIXTURE-DOOR-FIXED-02'})   # the proposal agreed with
        self.assertNotIn('keep', a)
        self.assertEqual(got['swap']['action'], {'kind': 'merge-with', 'target': 'FIXTURE-DOOR-FIXED-02'})
        self.assertEqual(got['both']['action'], {'kind': 'close-outdated'})
        self.assertEqual(got['alt']['action'], {'kind': 'rehome', 'target': WORK})        # an alternative's own proposal
        self.assertNotIn('action', got['disagree'])
        self.assertNotIn('action', got['rationale'])
        self.assertEqual((got['swap']['draft'], got['swap']['keep'], got['swap']['same_as']), ('swapped', 'this', 'FIXTURE-DOOR-FIXED-02'))
        self.assertEqual(got['swap']['text'], 'The same fault as FIXTURE-DOOR-FIXED-02: keep this one, and fold FIXTURE-DOOR-FIXED-02 into it.')
        b = got['both']                                                                 # both parts in the one note
        self.assertEqual((b['suggestion_verdict'], b['rationale_verdict'], b['rationale_why'], b['comment'], b['tags']),
                         ('agree', 'disagree', 'the flicker stayed', 'mine', ['closed']))
        r = got['rationale']
        self.assertEqual((r.get('suggestion_verdict'), r['rationale_verdict'], 'draft' in r, 'tags' in r), (None, 'agree', False, False))
        d = got['disagree']
        self.assertEqual((d['suggestion_verdict'], d['comment'], 'tags' in d, 'text' in d), ('disagree', 'seen last week', False, False))
        alt = got['alt']
        self.assertEqual((alt['draft'], alt['as'], alt['tags'], alt['area'], alt['text']),
                         ('alternative-1', 'request', ['wrong-area'], 'doors-travel', 'Rehome under the work: ' + WORK + ': the gate may belong with the doors.'))
        self.assertEqual(got['changed'], 'changed')
        self.assertEqual(got['problems'], ['Say Agree or Disagree to the rationale first.', 'A status tag needs the reason in the text.', ''])
        self.assertEqual(got['keeper'], ['FIXTURE-DOOR-FIXED-02', ''])
        self.assertEqual(got['dups'], [['FIXTURE-DOOR-OPEN-01', 'FIXTURE-DOOR-FIXED-02', True, 'keep FIXTURE-DOOR-OPEN-01 instead: it was seen last']])
        self.assertEqual(got['words'], ['agreed: Merge with FIXTURE-DOOR-FIXED-02',
                                        'the same as FIXTURE-DOOR-FIXED-02, this one kept (FIXTURE-DOOR-FIXED-02 folded into it)',
                                        'disagreed with the suggestion; agreed with the rationale: yes'])
        self.assertEqual(got['link'], {'entry_kind': 'bug', 'entry_id': 'FIXTURE-DOOR-OPEN-01', 'kind': 'comment', 'related_to': ['FIXTURE-GATE-ONCE-07'],
                                       'text': 'Related to FIXTURE-GATE-ONCE-07.', 'tags': ['related-to']})
        self.assertEqual(got['rehome'], ['Rehome under the work: The doors work', 'Rehome under FIXTURE-DOOR-FIXED-02', 'Park it'])

    def test_the_cards_markup_the_lineage_and_the_history(self):
        got = self.page(r'''
const kinds = new Map(ROWS.map(x => [x.id, x]));
const ctx = {doc: D, tags: TAGS, can: true, kindOf: id => (kinds.get(id) || {}).kind || null, rowOf: id => kinds.get(id) || null, st: null,
  ticked: new Set(), said: {}, status: TAGS.filter(t => t.status).map(t => t.id)};
const draw = id => { const a = E[id]; return cardHtml({a, row: kinds.get(id) || null, answer: null}, {assessed: a.assessed, draft: staleDraft(a, 'recommended'), rv: null, why: '', comment: ''}, ctx); };
console.log(JSON.stringify({
  dup: draw('FIXTURE-DOOR-OPEN-01'), keeper: draw('FIXTURE-DOOR-FIXED-02'), lamp: draw('FIXTURE-LAMP-STALE-03'), gate: draw('FIXTURE-GATE-ONCE-07'),
  outside_fix: lineageEventHtml({kind: 'fixed', commit: '5555aaa', in_line: 'outside', stamp: 's', version: 'v1'}, D, x => x, null),
  neb: nebulaCardHtml(D.nebulae['NEB-1'], new Set(), '', ctx),
  dups: duplicatesHtml(D, ctx),
  commit: [commitHtml('abcdef1234', D), commitHtml('abcdef1234', {commit_url: 'https://example.org/c/{sha}'}), commitHtml('not a sha', D)],
}));''')
        dup = got['dup']
        # a duplicate suggestion: the entry kept beside it with the reason, its Same as pre-lit, the swap
        self.assertIn('<div class="skeep"><span class="small">The same as, and kept:</span> <a class="mid" href="#entry=bug/FIXTURE-DOOR-FIXED-02">', dup)
        self.assertIn('<span class="small">the older entry, with the fix history</span></div>', dup)
        self.assertIn('data-stag="same-as" aria-pressed="true"', dup)
        self.assertIn('>Same as FIXTURE-DOOR-FIXED-02</button>', dup)
        self.assertIn('data-sswap="1"', dup)
        self.assertIn('>Keep this one instead</button>', dup)
        self.assertIn('<h5>Lineage <span class="small">2 seen</span></h5>', dup)
        self.assertIn('Filed in doors-travel, in v0.0.70', dup)
        # the work: its line and state, never an id or a link
        self.assertIn('<div>The work: ' + WORK + ' (open)</div>', dup)
        self.assertIn('<span class="sevk">work:</span> ' + WORK + ' <span class="small">open</span>', dup)
        self.assertIn('<span class="sevk">entry:</span> <a class="mid" href="#entry=bug/FIXTURE-DOOR-FIXED-02">', dup)
        self.assertIn('Rehome under the work: ' + WORK, dup)
        self.assertNotIn('#entry=todo/', dup)
        # the keeper: also filed as the duplicate, its lineage folded in and marked
        keeper = got['keeper']
        self.assertIn('Also filed as <a class="mid" href="#entry=bug/FIXTURE-DOOR-OPEN-01">', keeper)
        self.assertIn('<span class="small">as FIXTURE-<wbr>DOOR-<wbr>OPEN-<wbr>01</span>', keeper)
        self.assertIn('2 seen, 2 fixed, 1 came back', keeper)
        self.assertIn('fixed in <span class="mid" title="commit abcdef1234">abcdef1234</span>: final', keeper)
        self.assertIn('came back</span> <span class="small">2026-11-20 \u00b7 v0.0.72</span><br>came back: closed in v0.0.71', keeper)
        self.assertIn('Affected by: <a class="mid" href="#entry=bug/FIXTURE-GATE-ONCE-07">', keeper)
        self.assertNotIn('data-sact="agree"', keeper)                                   # a fixed entry: answered in its panel
        lamp = got['lamp']
        self.assertNotIn('skeep', lamp)
        # the signals, each count of releases apart; what affects it and its note; the code that went
        self.assertIn('<div>Last looked at 2026-11-02 in v0.0.70 (a sighting)</div>', lamp)
        self.assertIn('<div>52 days since: 3 finals, 1 release candidate, 9 dev snapshots (v0.0.70 to v0.0.76-dev3)</div>', lamp)
        self.assertIn('<div>3 finals without a look at it</div>', lamp)
        self.assertIn('<div>The code it names: 1 there (src/light.c); 1 removed from this code (src/lamp.c)</div>', lamp)
        self.assertIn('<div>4 commits since the look</div>', lamp)
        self.assertIn('Affected by %s: its age may be overstated.' % UNDATED, lamp)
        self.assertIn('affected by 1 \u00b7 age?', lamp)
        self.assertIn('<div class="sgone"><h5>The code it names went</h5><div><strong>When:</strong> 2026-11-30, in v0.0.72</div><div><strong>Why:</strong> the lamp code was rewritten</div>', lamp)
        self.assertIn('<span>assessed 2026-12-23T20:00:00Z (review)</span>', lamp)
        # a name the line removed, and names it never held: plain text, never a commit link
        self.assertIn('<li class="sin-vanished"><span class="sevk">file:</span> <span class="mid">src/lamp.c</span> <span class="small sinw">removed from this code</span>', lamp)
        self.assertIn('<span class="sevk">commit:</span> <span class="mid" title="commit 0123abc">0123abc</span>', lamp)
        self.assertIn('<li class="sin-outside"><span class="sevk">commit:</span> <span class="mid">5555aaa</span> <span class="small sinw">never in this code</span>', got['gate'])
        self.assertIn('<span class="mid">reference/gate.cpp</span> <span class="small sinw">never in this code</span>', got['gate'])
        self.assertIn('fixed in <span class="mid">5555aaa</span> <span class="small sinw">never in this code</span>', got['outside_fix'])
        self.assertNotIn('href', got['outside_fix'])
        # the nebula: how long it has lingered (the finals, release candidates and dev snapshots apart), the releases it
        # spans, the sightings, the commits on it, its fixes with their versions and stages, the comeback marked
        neb = got['neb']
        self.assertIn('<div class="shh">Lingering 64 days over 3 finals, 1 release candidate, 12 dev snapshots</div>', neb)
        self.assertIn('first noticed 2026-10-20 in v0.0.68', neb)
        self.assertIn('Spans v0.0.68 to v0.0.76-dev3: 3 finals, 1 release candidate, 12 dev snapshots (the finals: v0.0.68, v0.0.71, v0.0.72)', neb)
        self.assertIn('4 sightings: v0.0.68 1, v0.0.70 1, v0.0.72 1, v0.0.73-dev2 1; the last 2026-12-10 in v0.0.73-dev2', neb)
        self.assertIn('17 commits on it, 2026-10-20 to 2026-12-20', neb)
        self.assertIn('class="sl sl-reopened"><span class="slk">fix, came back</span> <span class="small">2026-11-10 \u00b7 v0.0.71 \u00b7 final</span>', neb)
        self.assertIn('<strong>came back in v0.0.72</strong>', neb)
        self.assertLess(neb.index('abcdef1234'), neb.index('fedcba98765'))              # oldest first
        self.assertIn('<div>Rehome under <a class="mid" href="#entry=bug/FIXTURE-DOOR-FIXED-02">', neb)
        self.assertIn(' and the work: <strong>' + WORK + '</strong> <span class="small">open</span></div>', neb)
        self.assertIn('Duplicates <span class="small">1 pair</span>', got['dups'])
        self.assertIn('data-scard="FIXTURE-DOOR-OPEN-01"', got['dups'])
        self.assertIn('<span class="small">the older entry, with the fix history</span> <span class="small">or: keep FIXTURE-DOOR-OPEN-01 instead: it was seen last</span>', got['dups'])
        self.assertEqual(got['commit'][0], '<span class="mid" title="commit abcdef1234">abcdef1234</span>')
        self.assertTrue(got['commit'][1].startswith('<a class="mid" href="https://example.org/c/abcdef1234"'))
        self.assertEqual(got['commit'][2], '')

    def test_the_head_the_release_record_and_the_answered(self):
        got = self.page(r'''
const kinds = new Map(ROWS.map(x => [x.id, x]));
const ctx = {doc: D, tags: TAGS, can: false, kindOf: id => (kinds.get(id) || {}).kind || null, rowOf: id => kinds.get(id) || null, st: null,
  ticked: new Set(), said: {}, status: [], card: a => ({assessed: a.assessed, draft: staleDraft(a, 'recommended'), rv: null, why: '', comment: ''})};
const v = t => ({tab: t, f: Object.assign(staleFilters(), {answered: 'all'}), scope: 'unassessed', ticked: new Set(), picks: {}, ncomment: {}});
console.log(JSON.stringify({
  head: staleHeadHtml(D), releases: releasesHtml(D.releases), none: releasesHtml(null), answered: answeredHtml(D, ctx),
  entries: staleBodyHtml(D, ROWS, v('entries'), ctx), nebulae: staleBodyHtml(D, ROWS, v('nebulae'), ctx), record: staleBodyHtml(D, ROWS, v('releases'), ctx),
}));''')
        head = got['head']
        self.assertIn('<div><strong>Stale:</strong> open, no look in the last 3 final releases <span class="small">(the newest final: v0.0.75)</span></div>', head)
        self.assertIn('<div>10 stale, 8 judged, 1 answered, 1 to judge, 1 merge, 3 links, 2 nebulae</div>', head)
        self.assertIn('<div>By verdict: 2 outdated, 2 likely fixed, ', head)
        self.assertIn('<div>By suggestion: 1 merge with, 2 close as outdated, 2 close as fixed, after the check, 2 keep as stale, 1 recheck with</div>', head)
        self.assertIn('<div>Affected by: %s (2), FIXTURE-GATE-ONCE-07 (1)</div>' % UNDATED, head)
        self.assertIn('<div><strong>The last run:</strong> 2026-12-23T20:10:00Z on v0.0.76-dev3 at 0123abc456: the stale entries not assessed yet; '
                      '8 judged; by suggestion: 1 merge with, 2 close as outdated.</div>', head)
        self.assertIn('<div class="small">Made 2026-12-23T20:10:00Z by tools/stale_hunter.py write on v0.0.76-dev3 at 0123abc456.</div>', head)
        rel = got['releases']
        self.assertIn('Release record <span class="small">3 finals, 1 release candidate, 4 dev snapshots</span>', rel)
        self.assertIn('<div><strong>In the CHANGELOG without a release note:</strong> v0.0.72-rc1</div>', rel)
        self.assertIn('<div><strong>A release note without a CHANGELOG line:</strong> v0.0.71-dev2</div>', rel)
        self.assertIn('<tr><td class="mid">v0.0.71-dev2</td><td>2026-11-08</td><td>dev</td><td><strong>no</strong></td><td>yes</td></tr>', rel)
        self.assertIn('no release record', got['none'])
        ans = got['answered']
        self.assertIn('Answered by the maintainer <span class="small">1</span>', ans)
        self.assertIn('FIXTURE-<wbr>SIGN-<wbr>CLOSED-<wbr>06', ans)
        self.assertIn('<span class="small">closed</span>', ans)
        self.assertNotIn('<button', ans)
        # read-only (no notes): every card, no button to answer, tick or run; the tabs
        ent = got['entries']
        self.assertEqual(ent.count('data-card="'), 7)
        for word in ('data-sact', 'data-stick', 'data-salt', 'data-sswap', 'id="s-run"', 'data-stag', '<textarea', 'stale-ids'):
            self.assertNotIn(word, ent)
        self.assertIn('<span class="small srun-state srun-done">The last run: Done 2026-12-23T20:10:00Z on v0.0.76-dev3', ent)
        self.assertIn('<summary>Earlier runs (1)</summary><ul><li>Done 2026-12-20T09:00:00Z on v0.0.75 at fedcba9876: every stale entry, again; 5 judged.</li>', ent)
        self.assertIn('data-stab="releases" aria-pressed="false">Release record</button>', ent)
        self.assertIn('Answered by the maintainer', ent)
        self.assertNotIn('data-nact', got['nebulae'])
        self.assertIn('Lingering 64 days over 3 finals', got['nebulae'])
        self.assertIn('In the CHANGELOG without a release note', got['record'])

    def test_the_launch_and_the_nebula_answer(self):
        got = self.page(r'''
const neb = D.nebulae['NEB-1'];
console.log(JSON.stringify({
  runs: [runPayload('unassessed', ['X']), runPayload('ticked', ['FIXTURE-GATE-ONCE-07'])],
  states: [runStateText(null), runStateText({state: 'requested', requested: 'then', request: 'MN-1', scope: 'ticked', entries: 2}),
           runStateText({state: 'done', at: 'later', version: 'v0.0.76-dev3', commit: '0123abc4567', scope: 'unassessed', entries: 7, counts: {'keep-stale': 2, 'merge-with': 1}})],
  box: runBoxHtml({runs: [{state: 'requested', request: 'MN-1', requested: 'then', scope: 'ticked'}], open: {state: 'requested', request: 'MN-1', requested: 'then', scope: 'ticked'}}, 'ticked', 2, 0, true),
  nebs: [nebulaPayload(neb, 'rehome-all', [], ''), nebulaPayload(neb, 'rehome-some', ['FIXTURE-LAMP-STALE-03'], ' one '), nebulaPayload(neb, 'disagree', ['X'], ''),
         nebulaPayload(Object.assign({}, neb, {umbrella: {entry: null, work: 'a line', state: 'open'}}), 'rehome-all', [], '')],
}));''')
        self.assertEqual(got['runs'], [{'kind': 'stalemate-run', 'scope': 'unassessed'}, {'kind': 'stalemate-run', 'scope': 'ticked', 'ids': ['FIXTURE-GATE-ONCE-07']}])
        self.assertEqual(got['states'], ['No run recorded yet.', 'Requested then (MN-1): the ticked ones, 2 entries. It waits for the stalemate hunter.',
                                         'Done later on v0.0.76-dev3 at 0123abc456: the stale entries not assessed yet, 7 entries; 2 keep as stale; 1 merge with.'])
        self.assertIn('title="A run is requested already: a click shows it"', got['box'])
        self.assertIn('<option value="ticked" selected>the ticked ones (2)</option>', got['box'])
        all_, some, no, work = got['nebs']
        self.assertEqual(all_, {'kind': 'stalemate-nebula', 'nebula': 'NEB-1', 'answer': 'rehome-all', 'umbrella': 'FIXTURE-DOOR-FIXED-02',
                                'members': ['FIXTURE-LAMP-STALE-03', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-BACK-04']})
        self.assertEqual((some['members'], some['comment']), (['FIXTURE-LAMP-STALE-03'], 'one'))
        self.assertEqual(no['members'], [])
        self.assertNotIn('umbrella', work)                                               # a work line is no entry to name


# THE PAGE AS A BROWSER RUNS IT, against the server: a stand-in for the browser's document (as in tests/test_dev_tracker.py)
# whose requests go to the real server, so each click's note is written by the server and read back from the notes file
LIVE = r'''
const fs = require('fs'), http = require('http');
const html = fs.readFileSync(process.argv[1], 'utf8'), base = process.argv[2], mode = process.argv[3];
const script = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>')).replace(/^const /gm, 'var ');
const realTimeout = setTimeout;
let all = {}, pending = 0;
function el(id) {
  const e = {id, dataset: {}, listeners: {}, innerHTML: '', textContent: '', value: '', checked: false, attrs: {}, className: '', scrollTop: 0,
    style: {props: {}, setProperty(k, v) { this.props[k] = String(v); }},
    setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return this.attrs[k]; },
    addEventListener(t, f) { this.listeners[t] = f; }, contains(x) { return x === this; }, focus() {}, querySelector() { return null; },
    querySelectorAll() { return []; }};
  e.hidden = new RegExp('id="' + id + '"[^>]*\\shidden[\\s>]').test(html);
  return e;
}
const kept = {}, mem = {getItem: k => k in kept ? kept[k] : null, setItem: (k, v) => { kept[k] = String(v); }, removeItem: k => { delete kept[k]; }};
global.window = {AmiWindToolkitHeader: {mount() {}}, localStorage: mem, listeners: {}, addEventListener(t, f) { this.listeners[t] = f; }};
global.location = {protocol: 'http:', search: '', pathname: '/amiwind-toolkit/tracker.html', hash: ''};
global.history = {replaceState(_s, _t, url) { const u = String(url); location.hash = u.includes('#') ? u.slice(u.indexOf('#')) : ''; }};
global.setTimeout = () => 0; global.clearTimeout = () => {};
const docListeners = {};
global.document = {getElementById: id => all[id] = all[id] || el(id), documentElement: {dataset: {}}, visibilityState: 'visible', activeElement: null,
  addEventListener(t, f) { docListeners[t] = f; }, body: {appendChild() {}}, querySelectorAll: () => [], createElement: () => ({style: {}, setAttribute() {}})};
const asked = [];
function request(path, opts) {
  return new Promise((done, fail) => {
    const o = opts || {}, body = o.body == null ? null : Buffer.from(String(o.body)), headers = Object.assign({}, o.headers || {});
    if (body) headers['Content-Length'] = body.length;
    headers['Connection'] = 'close';
    asked.push((o.method || 'GET') + ' ' + path);
    const q = http.request(base + path, {method: o.method || 'GET', headers}, res => {
      const parts = []; res.on('data', c => parts.push(c)); res.on('end', () => done({status: res.statusCode, headers: res.headers, text: Buffer.concat(parts).toString('utf8')}));
    });
    q.on('error', fail); if (body) q.write(body); q.end();
  });
}
global.fetch = async (path, opts) => {
  pending++;
  try {
    const r = await request(path, opts);
    return {ok: r.status >= 200 && r.status < 300, status: r.status, headers: {get: k => r.headers[k.toLowerCase()] || null}, json: async () => JSON.parse(r.text)};
  } finally { pending--; }
};
const settle = async () => {
  for (let quiet = 0, n = 0; quiet < 3 && n < 2000; n++) {
    await new Promise(r => realTimeout(r, 5)); for (let i = 0; i < 20; i++) await new Promise(r => setImmediate(r));
    quiet = pending ? 0 : quiet + 1;
  }
};
const open = async () => { all = {}; (0, eval)(script); await settle(); };
// a click's target: closest(selector) answers for the selectors given, with their data
const at = m => ({dataset: {}, closest: s => m[s] ? {dataset: m[s], disabled: false} : null});
const body = () => all['stale-body'].innerHTML;
const cards = () => (body().match(/data-card="([^"]+)"/g) || []).map(x => x.slice(11, -1));
const cardOfId = id => { const b = body(), j = b.indexOf('data-card="' + id + '"'); return j < 0 ? '' : b.slice(j, b.indexOf('</article>', j)); };
const click = async m => { await all.stale.listeners.click({target: at(m)}); await settle(); };
(async () => {
  const out = {};
  await open();
  // column: the marks sit in the Type cells (no gear column of their own: no c-sm anywhere)
  out.first = {button: all['stale-open'].hidden, column: /<td class="c-type"[^>]*>(?:(?!<\/td>)[\s\S])*?data-stale=/.test(all.rows.innerHTML) &&
    !(all.head.innerHTML + all.rows.innerHTML).includes('c-sm'), badges: (all.rows.innerHTML.match(/data-stale="[^"]+"/g) || []).sort(),
    review: all.stale.hidden};
  out.label = all['stale-open'].innerHTML;
  out.marks = (all.rows.innerHTML.match(/class="smb smb-[a-z-]+" data-stale="[^"]+" title="[^"]*"/g) || []).sort();
  if (mode === 'off') { console.log(JSON.stringify(out)); return; }
  // the badge of the stale row: the review, at its card, every card shown
  await all.rows.listeners.click({target: at({'[data-stale]': {stale: 'FIXTURE-LAMP-STALE-03'}})}); await settle();
  out.opened = {hidden: all.stale.hidden, cards: cards(), summary: all['stale-sum'].textContent, at: R.at};
  out.dup = cardOfId('FIXTURE-DOOR-OPEN-01');
  if (mode === 'public') {
    // the file alone: every card, its lineage and signals, the head, the runs, the nebulae, the release record; nothing to write
    out.body = body(); out.chips = all.rows.innerHTML.match(/class="saff"[^>]*>[^<]*/g) || [];
    await click({'[data-card]': {card: 'FIXTURE-DOOR-OPEN-01'}, '[data-sact]': {sact: 'agree'}});
    out.after_agree = R.said['FIXTURE-DOOR-OPEN-01'] || null;
    await click({'[data-stab]': {stab: 'nebulae'}}); out.nebulae = body();
    await click({'[data-stab]': {stab: 'releases'}}); out.releases = body();
    // the History tab: what was applied, then one kind, then a search by id
    await click({'[data-stab]': {stab: 'history'}}); out.history = body();
    all.stale.listeners.change({target: {dataset: {hf: 'what'}, value: 'merged'}}); out.history_merged = body();
    all.stale.listeners.change({target: {dataset: {hf: 'what'}, value: ''}});
    all.stale.listeners.input({target: {dataset: {hf: 'q'}, value: 'lamp-back'}}); out.history_q = body();
    out.asked = asked.filter(x => !x.startsWith('GET /tracker/bugs.json') && !x.startsWith('GET /tracker/todo.json'));
    console.log(JSON.stringify(out)); return;
  }
  // Agree on the duplicate: the Same as note, in one click
  await click({'[data-card]': {card: 'FIXTURE-DOOR-OPEN-01'}, '[data-sact]': {sact: 'agree'}});
  out.after_agree = {said: R.said['FIXTURE-DOOR-OPEN-01'], answered: cardOfId('FIXTURE-DOOR-OPEN-01').includes('Your answer')};
  // the Nebulae tab: the duplicates, then that card again, and keep this one instead
  await click({'[data-stab]': {stab: 'nebulae'}});
  out.nebulae = body();
  await click({'[data-scard]': {scard: 'FIXTURE-DOOR-OPEN-01'}});
  out.back = [R.tab, R.f.answered, R.at];
  await click({'[data-card]': {card: 'FIXTURE-DOOR-OPEN-01'}, '[data-sswap]': {sswap: '1'}});
  // the rationale disagreed with, and why, then Agree: both parts in the one note
  await click({'[data-card]': {card: 'FIXTURE-LAMP-STALE-03'}, '[data-srv]': {srv: 'disagree'}});
  all.stale.listeners.input({target: {dataset: {swhy: 'FIXTURE-LAMP-STALE-03'}, value: 'the rewrite did not touch the flicker'}});
  await click({'[data-card]': {card: 'FIXTURE-LAMP-STALE-03'}, '[data-sact]': {sact: 'agree'}});
  // an alternative in one click
  await click({'[data-card]': {card: 'FIXTURE-GATE-ONCE-07'}, '[data-salt]': {salt: '0'}});
  // the rationale alone, then a disagreement with his words
  await click({'[data-card]': {card: 'FIXTURE-SIGN-SOURCE-05'}, '[data-sact]': {sact: 'rationale'}});
  out.rationale_first = R.said['FIXTURE-SIGN-SOURCE-05'];
  await click({'[data-card]': {card: 'FIXTURE-SIGN-SOURCE-05'}, '[data-srv]': {srv: 'agree'}});
  await click({'[data-card]': {card: 'FIXTURE-SIGN-SOURCE-05'}, '[data-sact]': {sact: 'rationale'}});
  all.stale.listeners.input({target: {dataset: {scomment: 'FIXTURE-SIGN-SOURCE-05'}, value: 'still seen in the last run'}});
  await click({'[data-card]': {card: 'FIXTURE-SIGN-SOURCE-05'}, '[data-sact]': {sact: 'disagree'}});
  // Enter on a card: Agree, and the next card
  await all.stale.listeners.keydown({key: 'Enter', target: {dataset: {card: 'FIXTURE-LAMP-BACK-04'}, closest: () => null}, preventDefault() {}, stopPropagation() {}});
  await settle();
  out.enter = R.said['FIXTURE-LAMP-BACK-04'];
  // the nebula: one member picked, rehomed
  await click({'[data-stab]': {stab: 'nebulae'}});
  all.stale.listeners.change({target: {dataset: {nmem: 'FIXTURE-LAMP-STALE-03', neb: 'NEB-1'}, checked: true}});
  await click({'[data-ncard]': {ncard: 'NEB-1'}, '[data-nact]': {nact: 'rehome-some'}});
  out.nebula = [R.said['NEB-1'], body().includes('Your answer')];
  // the launch: nothing ticked, then every stale entry; a second click shows the one requested
  await click({'[data-stab]': {stab: 'entries'}});
  all.stale.listeners.change({target: {id: 's-scope', value: 'ticked', dataset: {}}});
  await click({'[data-sact="run"]': {sact: 'run'}});
  out.run_none = R.said.run;
  all.stale.listeners.change({target: {id: 's-scope', value: 'all-stale', dataset: {}}});
  await click({'[data-sact="run"]': {sact: 'run'}});
  out.run = R.said.run;
  await click({'[data-sact="run"]': {sact: 'run'}});
  out.run_again = R.said.run;
  out.state = body().match(/srun-state srun-(\w+)/)[1];
  out.summary = all['stale-sum'].textContent;
  all.stale.listeners.keydown({key: 'Escape', target: {dataset: {}}, preventDefault() {}, stopPropagation() {}});
  out.closed = all.stale.hidden;
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
'''


class LiveTests(Served):
    def live(self, mode='on'):
        return run_node(self, LIVE, KIT / 'tracker.html', 'http://127.0.0.1:%d' % self.port, mode)

    def test_the_review_through_the_page(self):
        got = self.live()
        self.assertEqual(got['first'], {'button': False, 'column': True, 'badges': JUDGED_ROWS, 'review': True})
        self.assertEqual(got['label'], '<span class="gear" aria-hidden="true">\u2699\ufe0e</span><span>Stalemate review</span>')
        self.assertFalse(got['opened']['hidden'])
        self.assertEqual(len(got['opened']['cards']), 7)
        self.assertEqual(got['opened']['at'], '[data-card="FIXTURE-LAMP-STALE-03"]')
        self.assertTrue(got['opened']['summary'].startswith('7 assessments, 0 decided (0 one by one); 1 answered earlier; made 2026-12-23T20:10:00Z'))
        self.assertIn('>Same as FIXTURE-DOOR-FIXED-02</button>', got['dup'])
        self.assertRegex(got['after_agree']['said'], r'^Saved as MN-\d{8}-001, .* It waits for the reviewer\.$')
        self.assertTrue(got['after_agree']['answered'])                               # his answer on the card
        self.assertIn('Duplicates <span class="small">1 pair</span>', got['nebulae'])
        self.assertIn('answered: agreed: Merge with FIXTURE-DOOR-FIXED-02', got['nebulae'])
        self.assertIn('Lingering 64 days over 3 finals, 1 release candidate, 12 dev snapshots', got['nebulae'])
        self.assertEqual(got['back'], ['entries', 'all', '[data-card="FIXTURE-DOOR-OPEN-01"]'])
        self.assertEqual(got['rationale_first'], 'Say Agree or Disagree to the rationale first.')
        self.assertRegex(got['enter'], r'^Saved as MN-')
        self.assertRegex(got['nebula'][0], r'^Saved as MN-')
        self.assertTrue(got['nebula'][1])
        self.assertEqual(got['run_none'], 'Tick the cards to run on first.')
        self.assertRegex(got['run'], r'^Requested as MN-')
        self.assertTrue(got['run_again'].startswith('A run is requested already: Requested '), got['run_again'])
        self.assertEqual(got['state'], 'requested')
        self.assertTrue(got['closed'])
        # what the server wrote, click by click
        notes = self.notes()
        said = [(n['kind'], n.get('entry_id') or n.get('nebula') or n.get('scope')) for n in notes]
        self.assertEqual(said, [('stalemate-answer', 'FIXTURE-DOOR-OPEN-01'), ('stalemate-answer', 'FIXTURE-DOOR-OPEN-01'),
                                ('stalemate-answer', 'FIXTURE-LAMP-STALE-03'), ('stalemate-answer', 'FIXTURE-GATE-ONCE-07'),
                                ('stalemate-answer', 'FIXTURE-SIGN-SOURCE-05'), ('stalemate-answer', 'FIXTURE-SIGN-SOURCE-05'),
                                ('stalemate-answer', 'FIXTURE-LAMP-BACK-04'), ('stalemate-nebula', 'NEB-1'), ('stalemate-run', 'all-stale')])
        dup, swap, lamp, gate, rat, dis, enter, neb, run = notes
        self.assertEqual((dup['draft'], dup['tags'], dup['same_as'], dup['keep'], dup['assessment']),
                         ('recommended', ['same-as'], 'FIXTURE-DOOR-FIXED-02', 'other', DOOR))
        # every agreed note carries the proposal it decides: its kind, its target, its check
        self.assertEqual(dup['action'], {'kind': 'merge-with', 'target': 'FIXTURE-DOOR-FIXED-02', 'check': None})
        self.assertEqual(gate['action'], {'kind': 'rehome', 'target': WORK, 'check': None})
        self.assertEqual(enter['action'], {'kind': 'close-fixed-after-check', 'target': None, 'check': 'the lamp macro of the test register'})
        self.assertNotIn('action', dis)
        self.assertEqual((swap['draft'], swap['keep'], swap['same_as']), ('swapped', 'this', 'FIXTURE-DOOR-FIXED-02'))
        self.assertEqual((lamp['suggestion_verdict'], lamp['tags'], lamp['rationale_verdict'], lamp['rationale_why'], lamp['assessment']),
                         ('agree', ['closed'], 'disagree', 'the rewrite did not touch the flicker', LAMP))
        self.assertEqual((gate['draft'], gate['kind'], gate['as'], gate['tags'], gate['area']),
                         ('alternative-1', 'stalemate-answer', 'request', ['wrong-area'], 'doors-travel'))
        self.assertEqual((rat['suggestion_verdict'], rat['rationale_verdict']), (None, 'agree'))
        self.assertEqual((dis['suggestion_verdict'], dis['comment'], dis['tags']), ('disagree', 'still seen in the last run', []))
        self.assertEqual((enter['suggestion_verdict'], enter['tags']), ('agree', ['fixed', 'check-in-play']))
        self.assertEqual((neb['answer'], neb['members'], neb['umbrella']), ('rehome-some', ['FIXTURE-LAMP-STALE-03'], 'FIXTURE-DOOR-FIXED-02'))
        self.assertEqual((run['scope'], run['ids']), ('all-stale', []))


class LiveWithoutTheFileTests(Served):
    FILE = False

    def test_the_page_as_it_was(self):
        got = run_node(self, LIVE, KIT / 'tracker.html', 'http://127.0.0.1:%d' % self.port, 'off')
        self.assertEqual(got['first'], {'button': True, 'column': False, 'badges': [], 'review': True})


class LivePublicTests(Served):
    """THE REVIEW FROM THE PUBLIC FILE ALONE: a plain clone's register with its stalemate.json, the private store
    removed (no notes folder, no key, no token): everything the file says is shown, nothing can be written, no error."""
    NOTES = False

    def test_the_review_from_the_file_alone(self):
        self.assertFalse((self.tmp / 'notes').exists())
        got = run_node(self, LIVE, KIT / 'tracker.html', 'http://127.0.0.1:%d' % self.port, 'public')
        self.assertEqual(got['first'], {'button': False, 'column': True, 'badges': JUDGED_ROWS, 'review': True})
        self.assertEqual(got['label'], '<span class="gear" aria-hidden="true">\u2699\ufe0e</span><span>Stalemate review</span>')
        # the gear mark on every judged row: the stale one's badge, the others' quiet mark, each with its status now
        marks = dict(re.match(r'class="smb smb-([a-z-]+)" data-stale="([^"]+)"', m).group(2, 1) for m in got['marks'])
        self.assertEqual(marks, {'FIXTURE-LAMP-STALE-03': 'outdated', 'FIXTURE-DOOR-OPEN-01': 'hunted', 'FIXTURE-DOOR-FIXED-02': 'hunted',
                                 'FIXTURE-LAMP-BACK-04': 'hunted', 'FIXTURE-SIGN-SOURCE-05': 'hunted', 'FIXTURE-GATE-ONCE-07': 'hunted'})
        fixed = next(m for m in got['marks'] if 'FIXTURE-DOOR-FIXED-02' in m)
        self.assertIn('; no decision yet; the entry is fixed. A click opens its card', fixed)
        # the card carries the mark too, the hunter's own one where it wrote it
        self.assertIn('<div class="shunt"><span class="gear" aria-hidden="true">\u2699\ufe0e</span> Stalemate-hunted 2026-12-23 in v0.0.76-dev3: '
                      'proposal recheck with a still at the gate; no decision yet; the entry is open</div>', got['body'])
        # the History tab: newest first, one kind, a search by id
        self.assertIn('<button type="button" data-stab="history" aria-pressed="true">History (3)</button>', got['history'])
        entry = r'<td class="mid">v0\.0\.76-dev3</td><td class="nw"><a class="mid" href="#entry=bug/(FIXTURE-[A-Z0-9-]+)">'
        self.assertEqual(re.findall(entry, got['history']), ['FIXTURE-LAMP-BACK-04', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-SIGN-SOURCE-05'])
        self.assertEqual(len(re.findall(r'<tr><td class="nw"', got['history_merged'])), 1)
        self.assertIn('<option value="merged" selected>merged into (1)</option>', got['history_merged'])
        self.assertEqual(re.findall(entry, got['history_q']), ['FIXTURE-LAMP-BACK-04'])
        self.assertIn('value="lamp-back"', got['history_q'])
        self.assertEqual(got['opened']['hidden'], False)
        self.assertEqual(len(got['opened']['cards']), 7)
        self.assertTrue(got['opened']['summary'].startswith('7 assessments, 0 decided (0 one by one); 1 answered earlier; made 2026-12-23T20:10:00Z on v0.0.76-dev3 at 0123abc456'))
        b = got['body']
        # the head: the rule, the counts, when and from which commit, the last run
        self.assertIn('<strong>Stale:</strong> open, no look in the last 3 final releases', b)
        self.assertIn('Made 2026-12-23T20:10:00Z by tools/stale_hunter.py write on v0.0.76-dev3 at 0123abc456.', b)
        self.assertIn('<strong>The last run:</strong> 2026-12-23T20:10:00Z on v0.0.76-dev3', b)
        # the cards: verdicts, suggestions, rationale, the merge with its keeper, the lineage, the signals, affected by
        self.assertIn('<h4 class="sug" id="sc-h-FIXTURE-DOOR-OPEN-01">Merge with <a class="mid" href="#entry=bug/FIXTURE-DOOR-FIXED-02">', b)
        self.assertIn('The same as, and kept:', b)
        self.assertIn('<h5>Why</h5><div class="etext"><p>Both entries describe the same made-up door', b)
        self.assertIn('<h5>Lineage', b)
        self.assertIn('52 days since: 3 finals, 1 release candidate, 9 dev snapshots', b)
        self.assertIn('Affected by %s: its age may be overstated.' % UNDATED, b)
        self.assertIn('The code it names went', b)
        self.assertIn('Answered by the maintainer', b)
        self.assertIn('The last run: Done 2026-12-23T20:10:00Z', b)
        self.assertIn('<summary>Earlier runs (1)</summary>', b)
        # nothing to write: no answer, tick, tag, alternative, swap or run button
        for word in ('data-sact', 'data-stick', 'data-stag', 'data-salt', 'data-sswap', 'id="s-run"', '<textarea'):
            self.assertNotIn(word, b)
        self.assertIsNone(got['after_agree'])                                          # a click where a button would be: nothing
        self.assertEqual(got['chips'], ['class="saff" title="Affected by %s. %s: its age may be overstated">affected by 1 \u00b7 age?' % (UNDATED, UNDATED)])
        n = got['nebulae']
        self.assertIn('Lingering 64 days over 3 finals, 1 release candidate, 12 dev snapshots', n)
        self.assertIn('17 commits on it', n)
        self.assertIn('Duplicates <span class="small">1 pair</span>', n)
        self.assertNotIn('data-nact', n)
        r = got['releases']
        self.assertIn('<strong>In the CHANGELOG without a release note:</strong> v0.0.72-rc1', r)
        self.assertIn('<strong>A release note without a CHANGELOG line:</strong> v0.0.71-dev2', r)
        # what the page asked for: the file, never a note written
        self.assertIn('GET /tracker/stalemate.json', got['asked'])
        self.assertFalse([x for x in got['asked'] if x.startswith('POST')])
        self.assertFalse([x for x in got['asked'] if 'notes' in x])


if __name__ == '__main__':
    unittest.main()
