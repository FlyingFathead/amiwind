# SPDX-License-Identifier: GPL-3.0-only
"""The Dev Tracker's maintainer notes (tools/tracker_notes.py; TOOLKIT-TRACKER-TAB-76): a note's checks and the fields the
server fills in, the per-day ids, threads and the reviews that answer them, flags, reactions, the confirmation on a
finished entry, attachments, who may read and write, and the /tracker/notes/ endpoints of tools/toolkit_serve.py. The
entries are the made-up register of tests/dev_tracker/."""
import datetime
import http.client
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import dev_tracker  # noqa: E402
import toolkit_serve  # noqa: E402
import tracker_notes as tn  # noqa: E402

FIX = ROOT / 'tests' / 'dev_tracker'
UTC = datetime.timezone.utc
WINTER = datetime.datetime(2026, 1, 15, 12, 0, tzinfo=UTC).timestamp()
SUMMER = datetime.datetime(2026, 7, 15, 12, 0, tzinfo=UTC).timestamp()
DAY = datetime.datetime(2026, 12, 23, 2, 30, tzinfo=UTC).timestamp()
PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 40
OPEN = {'kind': 'bug', 'status': 'open', 'label': 'Open', 'priority': 'P0', 'severity': 'critical', 'finished': None}
DONE = {'kind': 'bug', 'status': 'fixed', 'label': 'Fixed', 'priority': 'P1', 'severity': 'high', 'finished': 'Fixed',
        'since': '2026-11-25 09:00', 'version': 'v9.9.1'}
IDS = {'FIXTURE-DOOR-OPEN-01': 'bug', 'FIXTURE-DOOR-FIXED-02': 'bug', 'FIXTURE-LAMP-STALE-03': 'bug',
       'FIXTURE-WORK-ONE-01': 'todo'}


def known(x):
    return IDS.get(x)


def note(**kw):
    out = {'kind': 'comment', 'entry_kind': 'bug', 'entry_id': 'FIXTURE-DOOR-OPEN-01'}
    out.update(kw)
    return out


class Folder(unittest.TestCase):
    """A fresh notes folder with a public version file."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.dir = self.tmp / 'notes'
        self.dir.mkdir()
        (self.tmp / 'VERSION').write_text('0.0.76-dev1\n', encoding='utf-8')
        self.store = tn.NoteStore(self.dir, tn.Versions(self.tmp / 'VERSION'), datetime.timezone(datetime.timedelta(hours=2)))

    def add(self, body, entry=OPEN, now=DAY, **kw):
        return self.store.add(body, entry, known, now=now, **kw)

    def refused(self, body, entry=OPEN, status=400):
        with self.assertRaises(tn.NoteError) as e:
            self.add(body, entry)
        self.assertEqual(e.exception.status, status, str(e.exception))
        return str(e.exception)

    def review(self, rid, note_id, outcome, why='', now=DAY + 60, **kw):
        rec = {'format': tn.REVIEW_FORMAT, 'id': rid, 'note': note_id, 'outcome': outcome, 'why': why,
               'stamp': tn.stamp_of(now, datetime.timezone(datetime.timedelta(hours=2)))[0], 'epoch': now,
               'who': 'reviewer-tool', 'who_label': 'The Reviewer', 'public_version': 'v0.0.76-dev1', 'filed': ['TICKET x']}
        rec.update(kw)
        with open(self.dir / tn.APPLIED, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec) + '\n')
        return rec

    def lines(self):
        return [json.loads(x) for x in (self.dir / tn.EDITS).read_text(encoding='utf-8').splitlines()]


class StampTests(unittest.TestCase):
    def test_the_project_form_in_winter_and_summer(self):
        try:
            zone = tn.zone_named('Europe/Paris')
        except ValueError:
            self.skipTest('no time zone data here')
        self.assertEqual(tn.stamp_of(WINTER, zone), ('2026-01-15 13:00 +0100 / 2026-01-15 12:00 UTC', '20260115'))
        self.assertEqual(tn.stamp_of(SUMMER, zone), ('2026-07-15 14:00 +0200 / 2026-07-15 12:00 UTC', '20260715'))
        for epoch in (WINTER, SUMMER):
            self.assertRegex(tn.stamp_of(epoch, zone)[0], tn.STAMP_RE)
        with self.assertRaises(ValueError):
            tn.zone_named('Nowhere/Atall')


class VersionTests(unittest.TestCase):
    def test_the_sources_in_their_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / 'docs').mkdir()
            (tmp / 'docs' / 'CHANGELOG.md').write_text('# Changelog\n\n## v0.0.70: a title\n\n## v0.0.69\n', encoding='utf-8')
            self.assertEqual(tn.Versions(root=tmp).now(), {'public_version': 'v0.0.70',
                                                           'public_version_from': 'the newest release of the changelog'})
            (tmp / 'VERSION').write_text('0.0.71-dev2\n', encoding='utf-8')
            self.assertEqual(tn.Versions(root=tmp).now()['public_version'], 'v0.0.71-dev2')
            (tmp / 'PUBLIC').write_text('v0.0.72\n', encoding='utf-8')
            (tmp / 'line.json').write_text('{"version": "v0.0.73-dev1", "head": "x"}', encoding='utf-8')
            got = tn.Versions(tmp / 'PUBLIC', tmp / 'line.json', root=tmp).now()
            self.assertEqual(got, {'public_version': 'v0.0.72', 'public_version_from': 'the public version file PUBLIC',
                                   'line_version': 'v0.0.73-dev1', 'line_version_from': 'the line version file line.json'})
            (tmp / 'PUBLIC').write_text('not a version\n', encoding='utf-8')
            self.assertEqual(tn.Versions(tmp / 'PUBLIC', root=tmp).now()['public_version'], 'v0.0.71-dev2')   # the next source
            empty = tmp / 'empty'
            empty.mkdir()
            self.assertEqual(tn.Versions(root=empty).now()['public_version'], 'not recorded')
            # a JSON record without "version": its first field named *_version; a long record is read whole
            (tmp / 'rec.json').write_text(json.dumps({'some_version': '0.0.76-dev2', 'note': 'x' * 9000, 'head': 'y'}), encoding='utf-8')
            self.assertEqual(tn.read_version(tmp / 'rec.json'), 'v0.0.76-dev2')
            for bad in ('[1]', '{"version": 7}', '{"head": "0.0.1"}', '{'):
                (tmp / 'bad.json').write_text(bad, encoding='utf-8')
                self.assertIsNone(tn.read_version(tmp / 'bad.json'), bad)


class NoteTests(Folder):
    def test_a_comment_and_what_the_server_fills_in(self):
        rec = self.add(note(text='Still there in FIXTURE-LAMP-STALE-03 and FIXTURE-WORK-ONE-01, not NOT-AN-ID-1.',
                            tags=['still-seen']))
        self.assertEqual(rec['id'], 'MN-20261223-001')
        self.assertEqual((rec['who'], rec['stamp'], rec['epoch']), ('maintainer', '2026-12-23 04:30 +0200 / 2026-12-23 02:30 UTC', DAY))
        self.assertEqual((rec['public_version'], rec['public_version_from']), ('v0.0.76-dev1', 'the public version file VERSION'))
        self.assertEqual(rec['mentions'], ['FIXTURE-LAMP-STALE-03', 'FIXTURE-WORK-ONE-01'])
        self.assertEqual(rec['status_seen'], {'status': 'open', 'label': 'Open', 'priority': 'P0', 'severity': 'critical'})
        self.assertEqual(self.lines(), [rec])                       # one line, the whole record: it parses alone
        self.assertEqual(self.add(note(text='again'))['id'], 'MN-20261223-002')
        self.assertEqual(self.add(note(text='the next day'), now=DAY + 86400)['id'], 'MN-20261224-001')
        self.assertNotIn('line_version', rec)                       # no line version file given: none recorded

    def test_never_typed(self):
        for key in ('who', 'by', 'author', 'stamp', 'epoch', 'id', 'public_version', 'version', 'status_seen', 'attachments'):
            self.assertIn('filled in by the server', self.refused(note(text='x', **{key: 'typed'})), key)
        self.assertIn('not a field of a comment', self.refused(note(text='x', field='title')))
        self.assertFalse((self.dir / tn.EDITS).exists())

    def test_text_or_a_tag(self):
        self.assertIn('needs its text or at least one tag', self.refused(note(text='   ')))
        rec = self.add(note(tags=['needs-picture']))                 # tags only: taken
        self.assertEqual((rec['text'], rec['tags']), ('', ['needs-picture']))
        self.assertIn('needs the reason', self.refused(note(tags=['stale', 'fixed'])))    # a status tag needs its why
        self.assertEqual(self.add(note(text='old, gone', tags=['closed', 'stale']))['tags'], ['closed', 'stale'])
        self.assertIn('no such tag', self.refused(note(text='x', tags=['made-up'])))
        self.assertIn('a question needs its text', self.refused(note(kind='question')))

    def test_a_new_tag_needs_no_code(self):
        (self.dir / tn.TAGS).write_text(json.dumps({'tags': [{'id': 'wrong-room', 'label': 'Wrong room', 'status': True},
                                                             {'id': 'Bad Id'}]}), encoding='utf-8')
        tags = self.store.read()['tags']
        self.assertEqual(tags, [{'id': 'wrong-room', 'label': 'Wrong room', 'description': '', 'status': True}])
        self.assertIn('needs the reason', self.refused(note(tags=['wrong-room'])))
        self.assertEqual(self.add(note(text='the cellar', tags=['wrong-room']))['tags'], ['wrong-room'])
        self.assertIn('no such tag', self.refused(note(text='x', tags=['stale'])))      # the file replaces the defaults
        (self.dir / tn.TAGS).write_text('{', encoding='utf-8')
        self.assertEqual(len(self.store.read()['tags']), len(tn.DEFAULT_TAGS))
        self.assertIn('tags.json cannot be read', self.store.read()['problems'][0])

    def test_tags_of_his_own(self):
        rec = self.add(note(free_tags=['  wrong   lamp ', 'Wrong Lamp', 'stale'], tags=['park'], text='the cellar one'))
        self.assertEqual((rec['tags'], rec['free_tags']), (['park', 'stale'], ['wrong lamp']))   # a label is its tag
        self.assertEqual(self.add(note(free_tags=['dusty']))['free_tags'], ['dusty'])          # alone, a comment too
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['free_tags'], ['wrong lamp', 'dusty'])
        self.assertIn('one line', self.refused(note(free_tags=['two\nlines'])))
        self.assertIn('is needed', self.refused(note(free_tags=['  '])))
        self.assertIn('at most 40', self.refused(note(free_tags=['x' * 41]), status=413))
        self.assertIn('at most 10', self.refused(note(free_tags=['t%d' % i for i in range(11)])))
        self.assertNotIn('free_tags', self.add(note(text='plain')))

    def test_the_default_tags_in_their_order(self):
        self.assertEqual([t['label'] for t in self.store.read()['tags']][:3], ['Stale', 'Fixed', 'Closed'])
        # 16 since the stalemate review: Related to... beside Same as..., the one link tag he and the stalemate hunter share
        self.assertEqual(len(self.store.read()['tags']), 16)
        ids = [t['id'] for t in self.store.read()['tags']]
        self.assertEqual(ids.index('related-to'), ids.index('same-as') + 1)

    def test_an_entry_it_is_on(self):
        self.assertIn('no such entry', self.refused(note(text='x'), entry=None, status=404))
        self.assertIn('entry_kind', self.refused({'kind': 'comment', 'text': 'x'}))
        self.assertIn('kind is one of', self.refused(note(kind='verdict', text='x')))
        self.assertIn('no such entry to mention', self.refused(note(text='x', mentions=['NOT-THERE-1'])))

    def test_additions_nest_and_a_review_answers_its_part(self):
        first = self.add(note(text='first'))
        second = self.add(note(kind='addition', adds_to=first['id'], text='more'), now=DAY + 10)
        third = self.add(note(kind='addition', adds_to=second['id'], text='more still'), now=DAY + 20)
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['awaiting'], 3)
        self.review('MR-20261223-001', second['id'], 'accept', now=DAY + 30)
        idx = self.store.index()['FIXTURE-DOOR-OPEN-01']
        self.assertEqual((idx['notes'], idx['awaiting'], idx['review']['outcome']), (3, 2, 'accept'))
        th = self.store.thread('FIXTURE-DOOR-OPEN-01')
        top = th['threads'][0]
        self.assertEqual((top['id'], top['awaiting']), (first['id'], True))
        self.assertEqual(top['children'][0]['id'], second['id'])
        self.assertFalse(top['children'][0]['awaiting'])
        self.assertEqual(top['children'][0]['reviews'][0]['outcome'], 'accept')
        self.assertEqual(top['children'][0]['children'][0]['id'], third['id'])         # an addition to an addition
        self.assertEqual(th['awaiting'], 2)
        self.assertIn('adds_to names an earlier note', self.refused(note(kind='addition', adds_to='MN-20990101-001', text='x')))
        other = self.add(note(entry_id='FIXTURE-LAMP-STALE-03', text='elsewhere'))
        self.assertIn('another entry', self.refused(note(kind='addition', adds_to=other['id'], text='x')))
        # an addition to the reviewer's answer
        self.assertEqual(self.add(note(kind='addition', adds_to='MR-20261223-001', text='thanks'))['adds_to'], 'MR-20261223-001')
        self.assertIn('own notes', self.refused(note(kind='revision', adds_to='MR-20261223-001', text='x')))

    def test_revised_and_withdrawn_stay_in_the_file(self):
        first = self.add(note(text='frist'))
        self.add(note(kind='revision', adds_to=first['id'], text='first'), now=DAY + 5)
        self.add(note(kind='withdrawn', adds_to=first['id']), now=DAY + 9)
        top = self.store.thread('FIXTURE-DOOR-OPEN-01')['threads'][0]
        self.assertEqual((top['text'], top['revised']['text'], top['awaiting']), ('frist', 'first', False))
        self.assertIn('withdrawn', top)
        self.assertEqual([r['kind'] for r in self.lines()], ['comment', 'revision', 'withdrawn'])

    def test_his_newest_closing_or_opening_note_decides(self):
        # TRACKER-HIDE-MARKED-CLOSED-76: the index's 'closing' is his newest note that marks the entry closed or asks
        # for it open; the Dev Tracker leaves out the entries where it says closed
        self.assertEqual(tn.closing_said({'kind': 'reopen', 'why': 'x'}), 'open')
        self.assertEqual(tn.closing_said({'kind': 'comment', 'tags': ['closed', 'still-seen']}), 'open')    # both: in sight
        self.assertEqual(tn.closing_said({'kind': 'comment', 'tags': ['accept-closing']}), 'closed')
        self.assertEqual(tn.closing_said({'kind': 'comment', 'free_tags': [' Closed ']}), 'closed')
        self.assertEqual(tn.closing_said({'kind': 'withdrawn', 'tags': ['closed']}), '')
        self.assertEqual(tn.closing_said({'kind': 'comment', 'tags': ['stale', 'park']}), '')
        self.add(note(text='old one', tags=['stale']))
        self.assertIsNone(self.store.index()['FIXTURE-DOOR-OPEN-01']['closing'])
        shut = self.add(note(text='gone long ago', tags=['stale', 'closed']), now=DAY + 10)
        c = self.store.index()['FIXTURE-DOOR-OPEN-01']['closing']
        self.assertEqual((c['said'], c['id'], c['epoch']), ('closed', shut['id'], DAY + 10))
        self.add(note(text='a plain word'), now=DAY + 15)                                     # says neither: unchanged
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['closing']['id'], shut['id'])
        back = self.add(note(text='still there', tags=['open']), now=DAY + 20)
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['closing']['said'], 'open')
        self.add(note(kind='withdrawn', adds_to=back['id']), now=DAY + 25)                   # taken back: the closing stands
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['closing']['id'], shut['id'])

    def test_the_review_records_and_their_rules(self):
        first = self.add(note(text='close it'))
        self.review('MR-20261223-001', first['id'], 'reject', why='')       # a reject without its why: not taken
        self.review('MR-20261223-002', first['id'], 'vetoed', why='old word')   # not an outcome
        data = self.store.read()
        self.assertEqual(data['reviews'], [])
        self.assertIn('2 lines of applied.jsonl left out', data['problems'][0])
        self.review('MR-20261223-003', first['id'], 'question', why='which build?')
        idx = self.store.index()['FIXTURE-DOOR-OPEN-01']
        self.assertTrue(idx['question'])
        rv = self.store.thread('FIXTURE-DOOR-OPEN-01')['threads'][0]['reviews'][0]
        self.assertEqual((rv['who'], rv['who_label'], rv['outcome'], rv['why'], rv['filed']),
                         ('reviewer-tool', 'The Reviewer', 'question', 'which build?', ['TICKET x']))
        self.add(note(kind='addition', adds_to='MR-20261223-003', text='v0.0.75'), now=DAY + 120)
        self.assertFalse(self.store.index()['FIXTURE-DOOR-OPEN-01']['question'])        # answered since

    def test_a_request_and_a_plain_answer(self):
        # a request is what he wants done: its text is needed, a tag alone is not enough
        self.assertIn('a request needs its text', self.refused(note(kind='request', text='  ', tags=['stale'])))
        req = self.add(note(kind='request', text='Give the loot window its key help back.'))
        self.assertEqual((req['kind'], req['who'], req['id']), ('request', 'maintainer', 'MN-20261223-001'))
        idx = self.store.index()['FIXTURE-DOOR-OPEN-01']
        self.assertEqual((idx['notes'], idx['awaiting'], idx['answers'], idx['last_who']), (1, 1, 0, 'maintainer'))
        # the reply from our side: outcome "answer", its text in why (needed), under the request; no longer awaiting
        self.review('MR-20261223-001', req['id'], 'answer', why='')                      # an answer without its text
        self.assertEqual(self.store.read()['reviews'], [])
        self.review('MR-20261223-002', req['id'], 'answer', why='On it in the next line.', who='developer', who_label='The Reviewer')
        idx = self.store.index()['FIXTURE-DOOR-OPEN-01']
        self.assertEqual((idx['awaiting'], idx['answers'], idx['last_who'], idx['question']), (0, 1, 'The Reviewer', False))
        top = self.store.thread('FIXTURE-DOOR-OPEN-01')['threads'][0]
        self.assertFalse(top['awaiting'])
        self.assertEqual((top['reviews'][0]['outcome'], top['reviews'][0]['why'], top['reviews'][0]['who']),
                         ('answer', 'On it in the next line.', 'developer'))
        # he writes again: the newest is his, and it waits
        self.add(note(kind='addition', adds_to='MR-20261223-002', text='Thanks.'), now=DAY + 200)
        idx = self.store.index()['FIXTURE-DOOR-OPEN-01']
        self.assertEqual((idx['notes'], idx['awaiting'], idx['answers'], idx['last_who']), (2, 1, 1, 'maintainer'))

    def test_a_contract_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'contract.json'
            f.write_text(json.dumps({'outcomes': ['accept', 'decline'], 'why_required_for': ['decline'], 'veto': 'x'}),
                         encoding='utf-8')
            self.assertEqual(tn.read_contract(f), (('accept', 'decline'), ('decline',)))
            f.write_text(json.dumps({'outcomes': ['accept'], 'why_required_for': ['decline']}), encoding='utf-8')
            with self.assertRaises(ValueError):
                tn.read_contract(f)
        self.assertEqual(tn.read_contract(None), (tn.OUTCOMES, tn.WHY_REQUIRED_FOR))


class KindTests(Folder):
    def test_flags(self):
        self.add(note(kind='flag', level='urgent', set=True, why='blocks the release'))
        self.add(note(kind='flag', level='showstopper', set=True), now=DAY + 1)
        self.add(note(kind='flag', level='nudge', set=True), now=DAY + 2)
        flags = self.store.index()['FIXTURE-DOOR-OPEN-01']['flags']
        self.assertEqual([f['level'] for f in flags], ['showstopper', 'urgent', 'nudge'])       # strongest first
        self.assertEqual((flags[1]['why'], flags[1]['stamp']), ('blocks the release', '2026-12-23 04:30 +0200 / 2026-12-23 02:30 UTC'))
        self.add(note(kind='flag', level='urgent', set=False), now=DAY + 3)
        self.assertEqual([f['level'] for f in self.store.index()['FIXTURE-DOOR-OPEN-01']['flags']], ['showstopper', 'nudge'])
        self.assertIn('level is one of', self.refused(note(kind='flag', level='doom', set=True)))
        self.assertIn('set is true', self.refused(note(kind='flag', level='urgent')))
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['notes'], 0)          # a flag is not a comment
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['awaiting'], 3)       # a set flag is answered
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['his'], 4)            # but every one is his record

    def test_reactions(self):
        first = self.add(note(text='x'))
        self.assertIn('reviewer', self.refused(note(kind='reaction', on=first['id'], emoji='\U0001F44D', set=True)))
        self.review('MR-20261223-001', first['id'], 'accept')
        finger = '\U0001F595'
        self.add(note(kind='reaction', on='MR-20261223-001', emoji=finger, set=True), now=DAY + 100)
        rv = self.store.thread('FIXTURE-DOOR-OPEN-01')['threads'][0]['reviews'][0]
        self.assertEqual([r['emoji'] for r in rv['reactions']], [finger])
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['awaiting'], 1)       # it asks to look again
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['his'], 2)            # the comment and the reaction
        self.add(note(kind='reaction', on='MR-20261223-001', emoji=finger, set=False), now=DAY + 101)
        self.assertEqual(self.store.thread('FIXTURE-DOOR-OPEN-01')['threads'][0]['reviews'][0]['reactions'], [])
        self.add(note(kind='reaction', on='MR-20261223-001', emoji='\u2764', set=True), now=DAY + 102)   # the plain heart
        self.assertEqual(self.lines()[-1]['emoji'], '\u2764\ufe0f')
        self.assertIn('emoji is one of', self.refused(note(kind='reaction', on='MR-20261223-001', emoji='x', set=True)))

    def test_a_priority_proposed(self):
        rec = self.add(note(kind='priority', to='P2', why='a corner case'))
        self.assertEqual((rec['from'], rec['to']), ('P0', 'P2'))                          # from: what the entry is now
        self.assertIn('not a field of a priority', self.refused(note(kind='priority', to='P1', why='x', **{'from': 'P3'})))
        self.assertIn('already', self.refused(note(kind='priority', to='P0', why='x')))
        self.assertIn('why is needed', self.refused(note(kind='priority', to='P1')))
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['prio']['to'], 'P2')

    def test_the_same_as(self):
        self.assertIn('not a duplicate of itself', self.refused(note(kind='duplicate', of='FIXTURE-DOOR-OPEN-01')))
        self.assertIn('of names the entry', self.refused(note(kind='duplicate', of='NOT-THERE-1')))
        rec = self.add(note(kind='duplicate', of='FIXTURE-LAMP-STALE-03'))
        self.assertEqual(self.store.index()['FIXTURE-DOOR-OPEN-01']['dup']['of'], 'FIXTURE-LAMP-STALE-03')
        self.review('MR-20261223-001', rec['id'], 'reject', why='different lamps')
        self.assertIsNone(self.store.index()['FIXTURE-DOOR-OPEN-01']['dup'])            # answered: no longer pending

    def test_a_suggested_field(self):
        self.assertIn('set by the tools', self.refused(note(kind='suggestion', field='status', to='closed')))
        self.assertIn('takes suggestions for', self.refused(note(kind='suggestion', field='colour', to='red')))
        rec = self.add(note(kind='suggestion', field='where', to='the upper door', text='seen there', **{'from': 'the door'}))
        self.assertEqual((rec['field'], rec['from'], rec['to']), ('where', 'the door', 'the upper door'))
        self.assertIn('to is needed', self.refused(note(kind='suggestion', field='where')))

    def test_a_finished_entry_asks_first(self):
        self.assertIn('confirm the warning first', self.refused(note(entry_id='FIXTURE-DOOR-FIXED-02', text='x'), DONE, 409))
        rec = self.add(note(entry_id='FIXTURE-DOOR-FIXED-02', text='x', on_finished={'confirmed': True, 'state': 'typed'}), DONE)
        self.assertEqual(rec['on_finished'], {'state': 'Fixed', 'since': '2026-11-25 09:00', 'version': 'v9.9.1', 'confirmed': True})
        for body in (note(entry_id='FIXTURE-DOOR-FIXED-02', kind='flag', level='urgent', set=True),
                     note(entry_id='FIXTURE-DOOR-FIXED-02', kind='priority', to='P0', why='x'),
                     note(entry_id='FIXTURE-DOOR-FIXED-02', kind='duplicate', of='FIXTURE-LAMP-STALE-03'),
                     note(entry_id='FIXTURE-DOOR-FIXED-02', kind='addition', adds_to=rec['id'], text='x'),
                     note(entry_id='FIXTURE-DOOR-FIXED-02', kind='reopen', why='back in v0.0.76')):
            self.refused(body, DONE, 409)
        self.assertIn('needed', self.refused(note(entry_id='FIXTURE-DOOR-FIXED-02', kind='reopen', on_finished={'confirmed': True}), DONE))
        self.assertEqual(self.add(note(entry_id='FIXTURE-DOOR-FIXED-02', kind='reopen', why='seen again in v0.0.76-dev1',
                                       on_finished={'confirmed': True}), DONE)['kind'], 'reopen')
        self.assertIn('not finished', self.refused(note(kind='reopen', why='x', on_finished={'confirmed': True}), OPEN, 409))
        rec = self.add(note(text='open entries never ask', on_finished={'confirmed': True}))
        self.assertNotIn('on_finished', rec)
        self.review('MR-20261223-001', self.lines()[0]['id'], 'accept')
        self.assertNotIn('on_finished', self.add(note(entry_id='FIXTURE-DOOR-FIXED-02', kind='reaction', on='MR-20261223-001',
                                                      emoji='\U0001F44D', set=True), DONE))       # a reaction never asks

    def test_a_new_issue(self):
        rec = self.add({'kind': 'new-issue', 'issue_type': 'regression', 'title': 'The lamp is dark again',
                        'text': 'It worked in the dev1 snapshot.', 'priority': 'P1', 'area_new': 'Lamps and lights',
                        'place': {'map': 'Seyda Neen', 'xyz': '1 2 3', 'tilt': '-10'}, 'worked_in': 'v0.0.76-dev1'}, None)
        self.assertEqual((rec['entry_id'], rec['issue_type'], rec['area'], rec['area_new'], rec['place']['map'], rec['worked_in']),
                         (None, 'regression', None, 'Lamps and lights', 'Seyda Neen', 'v0.0.76-dev1'))
        self.assertNotIn('status_seen', rec)
        base = {'kind': 'new-issue', 'issue_type': 'bug', 'title': 'x', 'text': 'y'}
        self.assertEqual(self.add(dict(base, area='lighting', entry_kind='bug', entry_id='FIXTURE-DOOR-OPEN-01'))['area'], 'lighting')
        self.assertIn('the title is needed', self.refused(dict(base, title=' '), None))
        self.assertIn('what happens', self.refused(dict(base, text=''), None))
        self.assertIn('not both', self.refused(dict(base, area='lighting', area_new='Lights'), None))
        self.assertIn('place takes', self.refused(dict(base, place={'colour': 'red'}), None))
        self.assertIn('issue_type is one of', self.refused(dict(base, issue_type='feature'), None))
        self.assertIn('one line', self.refused(dict(base, title='two\nlines'), None))
        for kind in ('todo', 'comment', 'question'):                       # the quick types of the page's form
            self.assertEqual(self.add(dict(base, issue_type=kind), None)['issue_type'], kind)

    def test_filed_from_the_page(self):
        # the new issues on no entry, newest first, with their answers; a new issue on an entry is that entry's
        one = self.add({'kind': 'new-issue', 'issue_type': 'bug', 'title': 'The gate is shut', 'text': 'Seen near FIXTURE-DOOR-OPEN-01.',
                        'priority': 'P1', 'area': 'doors', 'place': {'map': '-2,-9', 'tilt': '-12'}, 'free_tags': ['night']}, None, now=DAY)
        two = self.add({'kind': 'new-issue', 'issue_type': 'question', 'title': 'Why so dark?', 'text': 'At night.'}, None, now=DAY + 10)
        self.add({'kind': 'new-issue', 'issue_type': 'todo', 'title': 'On an entry', 'text': 'x', 'entry_kind': 'bug',
                  'entry_id': 'FIXTURE-DOOR-OPEN-01'}, now=DAY + 20)
        self.review('MR-20261223-001', one['id'], 'accept', why='Filed.', entry_id='GATE-SHUT-76', now=DAY + 30)
        f = self.store.filed(render=lambda text, _links: '<p>%s</p>' % text)
        self.assertEqual([x['id'] for x in f['filed']], [two['id'], one['id']])
        self.assertEqual((f['count'], f['awaiting']), (2, 1))
        old = f['filed'][1]
        self.assertEqual((old['issue_type'], old['title'], old['priority'], old['area'], old['place']['map'], old['free_tags']),
                         ('bug', 'The gate is shut', 'P1', 'doors', '-2,-9', ['night']))
        self.assertEqual((old['mentions'], old['html'], old['public_version'], old['awaiting']),
                         (['FIXTURE-DOOR-OPEN-01'], '<p>Seen near FIXTURE-DOOR-OPEN-01.</p>', 'v0.0.76-dev1', False))
        a = old['answers'][0]
        self.assertEqual((a['outcome'], a['who_label'], a['why_html'], a['filed'], a['entry_id']),
                         ('accept', 'The Reviewer', '<p>Filed.</p>', ['TICKET x'], 'GATE-SHUT-76'))
        self.assertTrue(f['filed'][0]['awaiting'])
        self.assertEqual(self.store.filed_summary(), {'count': 2, 'awaiting': 1, 'last': f['filed'][0]['epoch']})
        # the thread of no entry holds the filed issues and their own answers, never the answers to other entries' notes
        # that name no entry of their own
        self.review('MR-20261223-002', two['id'], 'answer', why='Because.', now=DAY + 40)
        self.review('MR-20261223-003', 'MN-20261223-003', 'answer', why='On the door.', now=DAY + 50)
        th = self.store.thread(None)['threads']
        self.assertEqual([t['id'] for t in th], [one['id'], two['id']])
        self.assertEqual([r['id'] for r in th[1]['reviews']], ['MR-20261223-002'])
        door = self.store.thread('FIXTURE-DOOR-OPEN-01')['threads']
        self.assertEqual([(t['id'], [r['id'] for r in t['reviews']]) for t in door], [('MN-20261223-003', ['MR-20261223-003'])])
        self.assertEqual(self.store.index().get('FIXTURE-DOOR-OPEN-01', {}).get('notes'), 1)


class AttachmentTests(Folder):
    def test_a_picture_kept_under_its_note(self):
        up = self.store.stage([PNG[:10], PNG[10:]], 'C:\\shots\\door.png')
        self.assertEqual((up['type'], up['ext'], up['size'], up['name']), ('image/png', 'png', len(PNG), 'door.png'))
        rec = self.add(note(text='see the picture', uploads=[up['upload']]))
        a = rec['attachments'][0]
        self.assertEqual(a['stored'], 'attachments/%s/1-%s.png' % (rec['id'], up['sha256'][:16]))
        self.assertEqual((self.dir / a['stored']).read_bytes(), PNG)
        self.assertEqual(self.store.attachment(rec['id'], a['stored'].split('/')[-1])[1], 'image/png')
        self.assertIsNone(self.store.attachment(rec['id'], '../edits.jsonl'))
        self.assertIn('already taken', self.refused(note(text='again', uploads=[up['upload']])))

    def test_types_by_their_bytes(self):
        for name, data, kind in (('a.mp4', b'\x00\x00\x00\x18ftypisom' + b'\x00' * 20, 'video/mp4'),
                                 ('a.mov', b'\x00\x00\x00\x14ftypqt  ' + b'\x00' * 20, 'video/quicktime'),
                                 ('a.webm', b'\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01\x42\x82\x84webm', 'video/webm'),
                                 ('a.log', 'les ouvertures \u00e9\n'.encode('utf-8'), 'text/plain'),
                                 ('a.json', b'{}', 'application/json')):
            self.assertEqual(self.store.stage([data], name)['type'], kind, name)
        for name, data, status in (('a.exe', b'MZ\x90\x00', 415), ('a.png', b'MZ\x90\x00', 415),
                                   ('a.txt', b'\xff\xfe\x00', 415), ('a.txt', b'', 400)):
            with self.assertRaises(tn.NoteError) as e:
                self.store.stage([data], name)
            self.assertEqual(e.exception.status, status, name)
        self.assertEqual(len(list((self.dir / tn.ATTACH / tn.INCOMING).glob('*.part'))), 5)       # the ones taken
        self.assertEqual(len(list((self.dir / tn.ATTACH / tn.INCOMING / 'set-aside').iterdir())), 4)   # moved, not deleted

    def test_at_most_ten(self):
        ups = [self.store.stage([PNG + bytes([i])], 'p%d.png' % i)['upload'] for i in range(11)]
        self.assertIn('at most 10', self.refused(note(text='x', uploads=ups)))
        self.assertIn('takes no attachments', self.refused(note(kind='flag', level='urgent', set=True, uploads=ups[:1])))


class AccessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_this_machine_and_an_allowed_network(self):
        a = tn.Access(self.tmp, ['192.168.1.0/24'], ['172.17.0.1'])
        self.assertEqual([a.peer(x) for x in ('127.0.0.1', '::1', '::ffff:127.0.0.1', '172.17.0.1', '192.168.1.20', '10.0.0.1')],
                         ['local', 'local', 'local', 'local', 'allowed', None])
        self.assertEqual(a.may('127.0.0.1', None), (True, None))
        self.assertEqual(a.may('10.0.0.1', None)[0], False)
        self.assertEqual(a.may('192.168.1.20', None), (False, 'the access key is needed'))
        key = a.key()
        self.assertEqual(len(key), 43)
        if os.name == 'posix':
            self.assertEqual(stat.S_IMODE(os.stat(self.tmp / tn.KEY_NAME).st_mode), 0o600)
        self.assertEqual(a.key(), key)                                       # made once
        self.assertEqual(a.may('192.168.1.20', 'x=1; %s=%s' % (tn.KEY_COOKIE, key)), (True, None))
        self.assertEqual(a.may('192.168.1.20', '%s=%s' % (tn.KEY_COOKIE, key[:-1] + ('B' if key[-1] == 'A' else 'A')))[0], False)

    def test_ten_wrong_keys_lock_out(self):
        a = tn.Access(self.tmp, ['192.168.1.0/24'])
        key = a.key()
        for n in range(1, 10):
            self.assertEqual(a.try_key('192.168.1.20', 'wrong', now=1000 + n), (False, n))
        self.assertEqual(a.try_key('192.168.1.20', 'wrong', now=1010), (False, 10))
        with self.assertRaises(tn.NoteError) as e:
            a.try_key('192.168.1.20', key, now=1020)                       # even the right key, while locked out
        self.assertEqual(e.exception.status, 429)
        self.assertEqual(a.may('192.168.1.20', '%s=%s' % (tn.KEY_COOKIE, key), now=1020)[0], False)
        self.assertEqual(a.try_key('192.168.1.20', key, now=1010 + tn.KEY_LOCKOUT + 1), (True, 0))
        self.assertEqual(a.try_key('192.168.1.21', 'wrong', now=5000), (False, 1))                # per address
        self.assertEqual(a.try_key('192.168.1.21', 'wrong', now=5000 + tn.KEY_WINDOW + 1), (False, 1))  # old tries age out
        with self.assertRaises(tn.NoteError):
            a.try_key('10.0.0.1', key)                                       # not an allowed network: no tries at all

    def test_every_address_is_refused(self):
        for bad in ('0.0.0.0/0', '::/0', 'nonsense'):
            with self.assertRaises(ValueError):
                tn.Access(self.tmp, [bad])
        with self.assertRaises(ValueError):
            tn.Access(self.tmp, [], ['172.17.0.0/16'])                      # this machine is one address


class LockTests(Folder):
    def test_ids_stay_unique_under_many_writers(self):
        errors = []

        def write(n):
            try:
                self.add(note(text='writer %d' % n), now=DAY + n)
            except Exception as e:                                          # noqa: BLE001 - reported below
                errors.append(e)
        threads = [threading.Thread(target=write, args=(n,)) for n in range(20)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        ids = [r['id'] for r in self.lines()]
        self.assertEqual(sorted(ids), ['MN-20261223-%03d' % n for n in range(1, 21)])


class RouteTests(unittest.TestCase):
    NAMES = ('tracker_bugs', 'tracker_todo', 'tracker_notes', 'tracker_store', 'tracker_access', 'tracker_token')

    def setUp(self):
        H = toolkit_serve.Handler
        self.saved = {n: getattr(H, n) for n in self.NAMES}
        self.tmp = Path(tempfile.mkdtemp())
        H.tracker_bugs, H.tracker_todo = dev_tracker.BugTable(FIX / 'bugs'), dev_tracker.TodoFile(FIX / 'todo.json')
        H.tracker_notes, H.tracker_store, H.tracker_access, H.tracker_token = None, None, None, None
        self.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        for name, value in self.saved.items():
            setattr(toolkit_serve.Handler, name, value)

    def notes_on(self):
        H = toolkit_serve.Handler
        (self.tmp / 'VERSION').write_text('0.0.76-dev1\n', encoding='utf-8')
        H.tracker_notes = self.tmp
        H.tracker_store = tn.NoteStore(self.tmp, tn.Versions(self.tmp / 'VERSION'))
        H.tracker_access = tn.Access(self.tmp)
        H.tracker_token = 'page-token'

    def ask(self, path, headers=None, method='GET', body=None):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)
        try:
            c.request(method, path, body, headers or {})
            r = c.getresponse()
            data = r.read()
        finally:
            c.close()
        return r.status, r.headers, data

    def post(self, path, doc, token='page-token', **extra):
        headers = {'Content-Type': 'application/json', 'X-Tracker-Token': token}
        headers.update(extra)
        status, _, body = self.ask(path, headers, 'POST', json.dumps(doc).encode('utf-8'))
        return status, json.loads(body)

    def test_nothing_without_the_folder(self):
        for path in ('/tracker/notes/state.json', '/tracker/notes/thread/FIXTURE-DOOR-OPEN-01.json',
                     '/tracker/notes/file/MN-20261223-001/1-0123456789abcdef.png'):
            status, _, body = self.ask(path)
            self.assertEqual((status, json.loads(body)), (404, {'ok': False, 'error': 'not found'}), path)
        for path in ('/tracker/notes/add', '/tracker/notes/upload', '/tracker/notes/key'):
            self.assertEqual(self.post(path, note(text='x')), (404, {'ok': False, 'error': 'not found'}), path)
        self.assertEqual(os.listdir(self.tmp), [])

    def test_a_note_through_the_page(self):
        self.notes_on()
        status, _, body = self.ask('/tracker/notes/state.json')
        state = json.loads(body)
        self.assertEqual((status, state['can_write'], state['token'], state['files']), (200, True, 'page-token', True))
        self.assertEqual([t['id'] for t in state['tags']][:3], ['stale', 'fixed', 'closed'])
        self.assertEqual(state['versions']['public_version'], 'v0.0.76-dev1')
        self.assertEqual(self.post('/tracker/notes/add', note(text='x'), token='old')[0], 403)
        status, doc = self.post('/tracker/notes/add', note(text='Seen beside FIXTURE-LAMP-STALE-03.', tags=['still-seen']))
        self.assertEqual((status, doc['ok'], doc['note']['who'], doc['note']['mentions']),
                         (200, True, 'maintainer', ['FIXTURE-LAMP-STALE-03']))
        self.assertEqual(doc['note']['status_seen']['status'], 'open')
        status, doc = self.post('/tracker/notes/add', note(text='x', who='someone'))
        self.assertEqual((status, doc['error']), (400, 'who is filled in by the server, never typed'))
        status, doc = self.post('/tracker/notes/add', note(entry_id='FIXTURE-DOOR-FIXED-02', text='x'))
        self.assertEqual(status, 409)
        status, doc = self.post('/tracker/notes/add', {'kind': 'comment', 'entry_kind': 'todo', 'entry_id': 'FIXTURE-WORK-ONE-01', 'text': 'on a work item'})
        self.assertEqual((status, doc['note']['entry_kind']), (200, 'todo'))
        idx = json.loads(self.ask('/tracker/notes/state.json')[2])['index']
        self.assertEqual((idx['FIXTURE-DOOR-OPEN-01']['notes'], idx['FIXTURE-DOOR-OPEN-01']['awaiting']), (1, 1))
        th = json.loads(self.ask('/tracker/notes/thread/FIXTURE-DOOR-OPEN-01.json')[2])
        self.assertIn('#entry=bug/FIXTURE-LAMP-STALE-03', th['threads'][0]['html'])        # an id in a note is a link
        # not JSON, another site's page, another address
        self.assertEqual(self.ask('/tracker/notes/add', {'Content-Type': 'text/plain', 'X-Tracker-Token': 'page-token'},
                                  'POST', b'{}')[0], 415)
        self.assertEqual(self.post('/tracker/notes/add', note(text='x'), Origin='http://elsewhere.example')[0], 403)
        self.assertEqual(self.post('/tracker/notes/add', note(text='x'), Host='evil.example')[0], 403)

    def test_a_new_issue_through_the_page(self):
        self.notes_on()
        state = json.loads(self.ask('/tracker/notes/state.json')[2])
        self.assertEqual((state['issue_types'], state['filed']), (list(tn.ISSUE_TYPES), {'count': 0, 'awaiting': 0, 'last': 0}))
        self.assertEqual(state['place_keys'][:4], ['map', 'interior', 'cell', 'xyz'])
        # the fields the page offers a suggestion on (its speech bubbles), as the server's check takes them
        self.assertEqual(state['suggest'], {k: list(v) for k, v in tn.SUGGEST.items()})
        self.assertFalse(set(state['suggest']['bug'] + state['suggest']['todo']) & set(tn.TOOL_SET))
        status, doc = self.post('/tracker/notes/add', {'kind': 'new-issue', 'issue_type': 'comment', 'title': 'A remark',
                                                       'text': 'See FIXTURE-LAMP-STALE-03.', 'area_new': 'Lights at night'})
        self.assertEqual((status, doc['note']['entry_id'], doc['note']['area_new']), (200, None, 'Lights at night'))
        filed = json.loads(self.ask('/tracker/notes/filed.json')[2])
        self.assertEqual((filed['count'], filed['awaiting'], filed['filed'][0]['title']), (1, 1, 'A remark'))
        self.assertIn('#entry=bug/FIXTURE-LAMP-STALE-03', filed['filed'][0]['html'])        # an id in it is a link
        self.assertEqual(json.loads(self.ask('/tracker/notes/state.json')[2])['filed']['count'], 1)
        a = toolkit_serve.Handler.tracker_access
        a.peer = lambda address: 'allowed'
        self.assertEqual(self.ask('/tracker/notes/filed.json')[0], 403)            # another machine: the key first

    def test_an_attachment_through_the_page(self):
        self.notes_on()
        headers = {'Content-Type': 'application/octet-stream', 'X-Tracker-Token': 'page-token', 'X-File-Name': 'door%20shot.png'}
        status, _, body = self.ask('/tracker/notes/upload', headers, 'POST', PNG)
        up = json.loads(body)['upload']
        self.assertEqual((status, up['name'], up['type']), (200, 'door shot.png', 'image/png'))
        self.assertEqual(self.ask('/tracker/notes/upload', dict(headers, **{'Content-Type': 'image/png'}), 'POST', PNG)[0], 415)
        self.assertEqual(self.ask('/tracker/notes/upload', dict(headers, **{'X-Tracker-Token': 'x'}), 'POST', PNG)[0], 403)
        status, doc = self.post('/tracker/notes/add', note(text='the picture', uploads=[up['upload']]))
        stored = doc['note']['attachments'][0]['stored']
        status, h, data = self.ask('/tracker/notes/file/%s/%s' % (doc['note']['id'], stored.split('/')[-1]))
        self.assertEqual((status, h['Content-Type'], data), (200, 'image/png', PNG))

    def test_another_machine_needs_the_key(self):
        self.notes_on()
        a = toolkit_serve.Handler.tracker_access
        a.peer = lambda address: 'allowed'                                 # as if from the allowed network
        state = json.loads(self.ask('/tracker/notes/state.json')[2])
        self.assertEqual((state['can_write'], state['need_key'], 'token' in state, 'index' in state), (False, True, False, False))
        self.assertEqual(self.ask('/tracker/notes/thread/FIXTURE-DOOR-OPEN-01.json')[0], 403)
        self.assertEqual(self.post('/tracker/notes/add', note(text='x'))[0], 403)
        self.assertEqual(self.post('/tracker/notes/key', {'key': 'wrong'})[0], 403)
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)
        c.request('POST', '/tracker/notes/key', json.dumps({'key': a.key()}), {'Content-Type': 'application/json'})
        r = c.getresponse()
        r.read()
        c.close()
        cookie = r.headers['Set-Cookie']
        self.assertEqual(r.status, 200)
        self.assertIn('HttpOnly', cookie)
        self.assertIn('SameSite=Strict', cookie)
        jar = cookie.split(';')[0]
        state = json.loads(self.ask('/tracker/notes/state.json', {'Cookie': jar})[2])
        self.assertEqual((state['can_write'], state['files']), (True, False))
        self.assertEqual(self.post('/tracker/notes/add', note(text='from the phone'), Cookie=jar)[0], 200)


if __name__ == '__main__':
    unittest.main()
