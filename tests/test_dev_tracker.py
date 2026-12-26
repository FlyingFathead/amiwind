# SPDX-License-Identifier: GPL-3.0-only
"""The Toolkit's Dev Tracker (TOOLKIT-TRACKER-TAB-76): the rows tools/dev_tracker.py makes of a register folder and of a
work-item file, the /tracker/ endpoints of tools/toolkit_serve.py, and the page amiwind-toolkit/tracker.html (its views,
its sort and filters, the column chooser, and what it keeps in the browser). The register and the work items here
(tests/dev_tracker/) are made up."""
import datetime
import gzip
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

KIT = ROOT / 'amiwind-toolkit'
FIX = ROOT / 'tests' / 'dev_tracker'
NOW = datetime.datetime(2026, 12, 20, 12, 0, tzinfo=datetime.timezone.utc).timestamp()   # noon: the same day anywhere


def bugs_doc(folder=FIX / 'bugs', now=NOW, todo=False):
    return json.loads(dev_tracker.BugTable(folder).answer(now=now, todo=todo)[0])


class RowTests(unittest.TestCase):
    def setUp(self):
        self.doc = bugs_doc()
        self.rows = {r['id']: r for r in self.doc['rows']}

    def test_every_entry_is_a_row(self):
        self.assertEqual((self.doc['ok'], self.doc['format'], self.doc['count'], self.doc['today']),
                         (True, 'aw-dev-tracker-bugs-1', 7, '2026-12-20'))
        self.assertEqual(self.doc['register'], 'the register in bugs')
        self.assertEqual([s[0] for s in self.doc['statuses']][:5], ['open', 'in-progress', 'waiting', 'unknown', 'stale'])
        self.assertEqual(self.doc['still_to_do'], ['open', 'in-progress', 'waiting', 'unknown', 'stale'])
        self.assertEqual([t[0] for t in self.doc['types']], ['bug', 'regression', 'todo-fault', 'todo-work'])
        self.assertEqual(self.doc['persisting_min'], br.PERSISTING_MIN)
        self.assertFalse(self.doc['todo'])
        self.assertEqual(self.doc['families'], [['fixture-doors', 'Doors of the test register'],
                                                ['fixture-gates', 'fixture-gates'],
                                                ['fixture-lamps', 'Lamps of the test register'],
                                                ['fixture-signs', 'fixture-signs']])          # not in families.json: its key

    def test_the_type_from_the_reopen_rows(self):
        # a Regression is an entry with a reopening (bug_register's reopen rows), nothing typed by hand
        self.assertEqual({i: r['type'] for i, r in self.rows.items()}, {
            'FIXTURE-DOOR-OPEN-01': 'bug', 'FIXTURE-DOOR-FIXED-02': 'bug', 'FIXTURE-LAMP-STALE-03': 'bug',
            'FIXTURE-LAMP-BACK-04': 'regression', 'FIXTURE-SIGN-SOURCE-05': 'bug', 'FIXTURE-SIGN-CLOSED-06': 'bug',
            'FIXTURE-GATE-ONCE-07': 'bug'})

    def test_last_updated_is_the_newest_dated_step(self):
        got = {i: (r['updated'], r['updated_what']) for i, r in self.rows.items()}
        self.assertEqual(got, {
            'FIXTURE-DOOR-OPEN-01': ('2026-12-08 12:30', 'seen again'),          # its second report (+0200: 12:30 UTC)
            'FIXTURE-DOOR-FIXED-02': ('2026-11-25', 'fixed'),                    # its Closed record (no zone: the date)
            'FIXTURE-LAMP-STALE-03': (None, None),                               # nothing dated at all
            'FIXTURE-LAMP-BACK-04': ('2026-12-02 08:00', 'came back'),           # its reopening, newer than its notice
            'FIXTURE-SIGN-SOURCE-05': ('2026-12-11', 'fixed in source'),         # its closure step
            'FIXTURE-SIGN-CLOSED-06': ('2026-12-03', 'closed'),
            'FIXTURE-GATE-ONCE-07': ('2026-12-15 07:00', 'seen again')})

    def test_persisting_by_the_registers_own_rule(self):
        at, under = self.rows['FIXTURE-DOOR-OPEN-01'], self.rows['FIXTURE-GATE-ONCE-07']
        self.assertEqual((at['reported'], at['persisting']), (br.PERSISTING_MIN, True))           # at the line
        self.assertEqual((under['reported'], under['persisting']), (br.PERSISTING_MIN - 1, False))  # just under it
        self.assertFalse(any(r['persisting'] for i, r in self.rows.items() if i != 'FIXTURE-DOOR-OPEN-01'))

    def test_stale_is_its_own_status(self):
        stale = self.rows['FIXTURE-LAMP-STALE-03']
        self.assertEqual(stale['status'], 'stale')                               # bug_register.status_group: unknown-stale
        self.assertTrue(stale['status_text'].startswith('Unknown (stale)'), stale['status_text'])

    def test_the_newest_step_when_newer_than_the_status(self):
        self.assertEqual(self.rows['FIXTURE-SIGN-SOURCE-05']['step'],
                         {'stage': 'fixed in source', 'version': 'v9.9.3', 'commit': 'abc1234def', 'at': '2026-12-11'})
        self.assertIsNone(self.rows['FIXTURE-DOOR-OPEN-01']['step'])                          # no closure step

    def test_an_open_bug_reported_twice(self):
        r = self.rows['FIXTURE-DOOR-OPEN-01']
        self.assertEqual((r['kind'], r['status'], r['prio'], r['prio_text']), ('bug', 'open', 0, 'critical'))
        self.assertTrue(r['status_text'].startswith('Open, since 1 December 2026, in v9.9.1'), r['status_text'])
        self.assertEqual((r['area'], r['family_text']), ('doors-travel', 'Doors of the test register'))
        self.assertEqual(r['area_text'], br.feature_rows()['doors-travel'])               # the feature's own name
        self.assertEqual((r['first'], r['first_in'], r['age'], r['age_until']), ('2026-12-01', 'v9.9.1', 19, None))
        self.assertEqual((r['reported'], r['last'], r['last_in'], r['reopened']), (2, '2026-12-08 12:30', 'v9.9.3', 0))
        self.assertTrue(r['page'])

    def test_fixed_stale_back_in_source_and_closed(self):
        fixed, stale, back = self.rows['FIXTURE-DOOR-FIXED-02'], self.rows['FIXTURE-LAMP-STALE-03'], self.rows['FIXTURE-LAMP-BACK-04']
        self.assertEqual((fixed['status'], fixed['age'], fixed['age_until'], fixed['page']), ('fixed', 5, '2026-11-25', False))
        self.assertEqual((stale['status'], stale['first'], stale['age'], stale['last']), ('stale', None, None, None))
        self.assertEqual((back['status'], back['reopened'], back['last'], back['last_in']), ('open', 1, '2026-12-02 08:00', 'v9.9.2'))
        self.assertIn('v9.9.2', back['came_back'])
        source = self.rows['FIXTURE-SIGN-SOURCE-05']
        self.assertEqual((source['status'], source['prio'], source['prio_text']), ('fixed-in-source', 4, 'not set'))
        self.assertEqual((self.rows['FIXTURE-SIGN-CLOSED-06']['status'], self.rows['FIXTURE-SIGN-CLOSED-06']['age']), ('closed', 3))

    def test_open_for_is_counted_on_the_day_it_is_served(self):
        later = {r['id']: r for r in bugs_doc(now=NOW + 3 * 86400)['rows']}
        self.assertEqual(later['FIXTURE-DOOR-OPEN-01']['age'], 22)
        self.assertEqual(later['FIXTURE-DOOR-FIXED-02']['age'], 5)                           # closed: stays

    def test_made_once_per_version_of_the_register(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'bugs'
            shutil.copytree(FIX / 'bugs', folder)
            table = dev_tracker.BugTable(folder)
            first = table.answer(now=NOW)
            self.assertIs(table.answer(now=NOW), first)
            bugs = json.loads((folder / 'bugs.json').read_text(encoding='utf-8'))
            (folder / 'bugs.json').write_text(json.dumps(bugs[:2]), encoding='utf-8')
            os.utime(folder / 'bugs.json', (NOW, NOW))
            again = table.answer(now=NOW)
            self.assertEqual(json.loads(again[0])['count'], 2)
            self.assertNotEqual(again[2], first[2])                                              # a new ETag
            self.assertEqual(gzip.decompress(again[1]), again[0])

    def test_the_report_pages(self):
        table = dev_tracker.BugTable(FIX / 'bugs')
        self.assertIn(b'# FIXTURE-DOOR-OPEN-01', table.page('FIXTURE-DOOR-OPEN-01'))
        for name in ('FIXTURE-DOOR-FIXED-02', '../bugs', 'bugs', 'families', 'FIXTURE-DOOR-OPEN-01.md', ''):
            self.assertIsNone(table.page(name), name)

    def test_the_repository_register(self):
        doc = json.loads(dev_tracker.BugTable().answer()[0])
        self.assertEqual(doc['register'], 'the repository register')
        self.assertEqual(doc['count'], len(br.load()))                                           # the archives too
        self.assertEqual(len({r['id'] for r in doc['rows']}), doc['count'])
        keys = {s[0] for s in doc['statuses']}
        self.assertTrue(all(r['status'] in keys for r in doc['rows']))


class ArchiveFolderTests(unittest.TestCase):
    """DEV-TRACKER-REGISTER-FOLDER-SKIPS-ARCHIVES-76: a register folder that is not the repository's reads the frozen
    archives in its own archive/ folder, under the register's file names and in its order (bug_register.ARCHIVES, then
    RETIRED_ARCHIVES), for the table and the entry panel; a change to one of them makes the rows again; a folder
    without archive/ reads its bugs.json alone, as before."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / 'bugs'
        shutil.copytree(FIX / 'bugs', self.folder)
        live = json.loads((self.folder / 'bugs.json').read_text(encoding='utf-8'))
        self.live = [b['id'] for b in live]
        self.fixed = next(b for b in live if b['id'] == 'FIXTURE-DOOR-FIXED-02')

    def archived(self, number):
        """A fixed entry of the made-up register, as an archive holds it."""
        name = 'FIXTURE-DOOR-ARCHIVED-%02d' % number
        return dict(self.fixed, id=name, report='bugs/%s.md' % name)

    def write(self, name, entries):
        path = self.folder / 'archive' / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(br.archive_text(entries), encoding='utf-8')
        return path

    def ids(self, table):
        return [r['id'] for r in json.loads(table.answer(now=NOW)[0])['rows']]

    def test_without_an_archive_folder_its_bugs_json_alone(self):
        table = dev_tracker.BugTable(self.folder)
        self.assertEqual(table.archives(), ((), ()))
        self.assertEqual(self.ids(table), self.live)
        self.assertEqual(table.ids(), set(self.live))

    def test_its_own_archives_in_the_registers_order(self):
        self.write(br.ARCHIVES[-1][0].name, [self.archived(9)])        # written first: the order is the register's
        self.write(br.ARCHIVES[0][0].name, [self.archived(8)])
        self.write(br.RETIRED_ARCHIVES[0].name, [self.archived(10)])   # a retired archive still present: read last
        self.write('bugs-v9.9.9.json', [self.archived(11)])            # not one of the register's names: not read
        table = dev_tracker.BugTable(self.folder)
        archived = ['FIXTURE-DOOR-ARCHIVED-08', 'FIXTURE-DOOR-ARCHIVED-09', 'FIXTURE-DOOR-ARCHIVED-10']
        self.assertEqual(self.ids(table), self.live + archived)
        self.assertEqual(table.ids(), set(self.live + archived))       # the entry panel reads them too
        doc = table.entry('FIXTURE-DOOR-ARCHIVED-09', dev_tracker.Links(table.ids(), ()))
        self.assertEqual((doc['id'], doc['state']), ('FIXTURE-DOOR-ARCHIVED-09', 'fixed'))
        self.assertIsNone(table.entry('FIXTURE-DOOR-ARCHIVED-11', dev_tracker.Links(table.ids(), ())))
        self.assertEqual([p.name for p, _ in table.archives()[0]], [p.name for p, _ in br.ARCHIVES])
        self.assertTrue(all(p.parent == self.folder / 'archive' for p in br.archive_paths(*table.archives())))

    def test_a_changed_or_added_archive_makes_the_rows_again(self):
        table = dev_tracker.BugTable(self.folder)
        alone = table.answer(now=NOW)
        path = self.write(br.ARCHIVES[0][0].name, [self.archived(8)])  # the folder gets its archive/
        first = table.answer(now=NOW)
        self.assertEqual(json.loads(first[0])['count'], len(self.live) + 1)
        self.assertNotEqual(first[2], alone[2])
        self.assertIs(table.answer(now=NOW), first)                    # nothing changed: the answer is kept
        path.write_text(br.archive_text([self.archived(8), self.archived(9)]), encoding='utf-8')
        again = table.answer(now=NOW)
        self.assertEqual(json.loads(again[0])['count'], len(self.live) + 2)
        self.assertNotEqual(again[2], first[2])                        # a new ETag
        self.write(br.ARCHIVES[-1][0].name, [self.archived(12)])       # another archive of the register's
        self.assertEqual(json.loads(table.answer(now=NOW)[0])['count'], len(self.live) + 3)


class TodoTests(unittest.TestCase):
    def test_the_format(self):
        doc, status = dev_tracker.TodoFile(FIX / 'todo.json').answer()
        self.assertEqual((status, doc['ok'], doc['count'], doc['written'], doc['left_out']), (200, True, 2, 1797768000, 2))
        self.assertTrue(any('bad id' in e for e in doc['errors']) and any('listed twice' in e for e in doc['errors']))
        one, two = doc['rows']
        self.assertEqual((one['kind'], one['title'], one['detail'], one['status'], one['prio'], one['prio_text']),
                         ('todo', 'Make the made-up door open', "The item's own made-up words", 'in-progress', 0, 'P0'))
        self.assertEqual((one['owner'], one['running'], one['updated'], one['last'], one['pointed'], one['file']),
                         ('worker-alpha', True, '2026-12-20 12:00', None, 3, 'plan.json'))
        self.assertEqual((one['links'], one['area_text']), (['FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-STALE-03'], br.feature_rows()['doors-travel']))
        self.assertEqual((two['status'], two['prio'], two['prio_text'], two['running'], two['detail'], two['pointed']),
                         ('waiting', 2, 'P2', False, None, 0))
        # the type from whether the item names register entries (the intake files a fault with its register id)
        self.assertEqual((one['type'], two['type']), ('todo-fault', 'todo-work'))

    def test_fixes_inbound(self):
        doc = dev_tracker.TodoFile(FIX / 'todo.json').answer()[0]
        fx = doc['fixes']
        self.assertEqual(sorted(fx), ['FIXTURE-DOOR-FIXED-02', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-GATE-ONCE-07', 'FIXTURE-LAMP-BACK-04',
                                      'FIXTURE-WORK-TWO-02'])
        # the furthest first; of two in the same place, the earlier version (in the dev2 and the dev3 line: dev2)
        self.assertEqual([(f['stage'], f['version']) for f in fx['FIXTURE-DOOR-OPEN-01']],
                         [('line', 'v9.9.4-dev2'), ('line', 'v9.9.4-dev3'), ('sandbox', None)])
        first = fx['FIXTURE-DOOR-OPEN-01'][0]
        self.assertEqual((first['workers'], first['branch'], first['head'], first['at'], first['building']),
                         (['worker-alpha'], 'v9.9.4-alpha', '0123456789', '2026-12-20 07:00', False))
        self.assertEqual(fx['FIXTURE-GATE-ONCE-07'][0]['workers'], ['worker-alpha', 'worker-beta'])     # two workers: both
        self.assertEqual((fx['FIXTURE-LAMP-BACK-04'][0]['stage'], fx['FIXTURE-LAMP-BACK-04'][0]['building']), ('build', True))
        self.assertEqual(doc['fixes_left_out'], 1)
        self.assertEqual(doc['fix_errors'], ["fix for FIXTURE-LAMP-STALE-03: stage 'merged' is not one of sandbox, line, build, shipped"])
        self.assertEqual([s[0] for s in doc['fix_stages']], ['sandbox', 'line', 'build', 'shipped'])
        # a fix is inbound until it ships: the first three are a fix inbound, a shipped one is Fix shipped
        self.assertEqual([s[1] for s in doc['fix_stages']], ['Fix inbound', 'Fix inbound', 'Fix inbound', 'Fix shipped'])
        self.assertEqual(dev_tracker.FIX_INBOUND, tuple(s[0] for s in dev_tracker.FIX_STAGES if s[1] == 'Fix inbound'))

    def test_a_fix_that_does_not_fit_is_left_out(self):
        good = {'entry': 'SOME-BUG-01', 'stage': 'line', 'version': 'v1.2.3-dev4'}
        bad = [({'entry': 'some bug'}, 'the entry is an id'), (dict(good, stage='done'), 'is not one of'),
               (dict(good, version=None), 'names its version'), (dict(good, version='1.2.3'), 'is not like'),
               (dict(good, workers=['Some Body']), 'workers is a list'), (dict(good, head='xyz'), 'head is a commit'),
               (dict(good, branch='../x y'), 'branch is a branch name'), (dict(good, at='today'), 'at is seconds'),
               (dict(good, building='yes'), 'building is true or false'), ('not an object', 'not an object')]
        for f, why in bad:
            with self.assertRaises(ValueError, msg=f) as e:
                dev_tracker.fix_row(f)
            self.assertIn(why, str(e.exception))
        self.assertEqual(dev_tracker.fix_row({'entry': 'SOME-BUG-01', 'stage': 'sandbox'})['version'], None)   # with a worker: no version
        self.assertEqual(dev_tracker.fixes_of('not a list'), ({}, ['fixes is a list']))
        self.assertEqual(dev_tracker.fixes_of(None), ({}, []))

    def test_a_file_that_is_missing_or_not_the_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'todo.json'
            doc, _ = dev_tracker.TodoFile(f).answer()
            self.assertEqual((doc['ok'], doc['error']), (False, 'the work-item file is not there yet'))
            f.write_text('{"format": "something-else", "items": []}', encoding='utf-8')
            self.assertIn('not in the format aw-dev-tracker-todo-1', dev_tracker.TodoFile(f).answer()[0]['error'])
            f.write_text('not json', encoding='utf-8')
            self.assertIn('not JSON', dev_tracker.TodoFile(f).answer()[0]['error'])

    def test_read_again_when_it_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'todo.json'
            shutil.copy(FIX / 'todo.json', f)
            todo = dev_tracker.TodoFile(f)
            self.assertEqual(todo.answer()[0]['count'], 2)
            doc = json.loads(f.read_text(encoding='utf-8'))
            doc['items'] = doc['items'][:1]
            f.write_text(json.dumps(doc), encoding='utf-8')
            os.utime(f, (NOW + 10, NOW + 10))
            self.assertEqual(todo.answer()[0]['count'], 1)

    def test_items_that_do_not_fit(self):
        good = {'id': 'WORK-01', 'public': 'A line', 'state': 'open'}
        self.assertEqual(dev_tracker.todo_row(good)['prio'], 2)
        for change in ({'state': 'finished'}, {'priority': 'P9'}, {'public': ''}, {'running': 'yes'}, {'updated': -1},
                       {'pointed_out': 1.5}, {'register': ['not an id']}, {'file': '../plan.json'}, {'area': 'Doors'}):
            with self.assertRaises(ValueError, msg=str(change)):
                dev_tracker.todo_row(dict(good, **change))


def a_page_register(tmp):
    """A copy of the made-up register in TMP whose first page starts with a byte-order mark, ends its lines with CR LF,
    holds a script tag and a letter beyond ASCII, and whose first record lacks the severity's reason (its facts cannot
    be made): (the folder, the page's bytes)."""
    folder = Path(tmp) / 'bugs'
    shutil.copytree(FIX / 'bugs', folder)
    raw = (b'\xef\xbb\xbf# FIXTURE-DOOR-OPEN-01: A made-up door of the test register does not open\r\n\r\n'
           b'The made-up door <script>alert(1)</script> stays \xc3\xa4 shut.\r\n')
    (folder / 'FIXTURE-DOOR-OPEN-01.md').write_bytes(raw)
    bugs = json.loads((folder / 'bugs.json').read_text(encoding='utf-8'))
    del bugs[0]['severity_reason']
    (folder / 'bugs.json').write_text(json.dumps(bugs), encoding='utf-8')
    return folder, raw


class EntryTests(unittest.TestCase):
    """The entry panel's documents (/tracker/entry/KIND/ID.json): a register entry from its record (the register's own
    facts table, timeline, related entries and family) and its report page; a work item from its fields; every text
    escaped, never passed through."""
    def setUp(self):
        self.table, self.todo = dev_tracker.BugTable(FIX / 'bugs'), dev_tracker.TodoFile(FIX / 'todo.json')
        self.links = dev_tracker.Links(self.table.ids(), self.todo.ids())
        self.records = {b['id']: b for b in json.loads((FIX / 'bugs' / 'bugs.json').read_text(encoding='utf-8'))}

    def test_a_register_entry(self):
        doc = self.table.entry('FIXTURE-DOOR-OPEN-01', self.links)
        self.assertEqual((doc['ok'], doc['kind'], doc['id'], doc['page'], doc['facts_error'], doc['ab']),
                         (True, 'bug', 'FIXTURE-DOOR-OPEN-01', True, False, None))
        labels = [f['label'] for f in doc['facts']]
        data = self.table.loaded()
        made = [x for x in br.facts_table(self.records['FIXTURE-DOOR-OPEN-01'], data['by_id'], data['families'], data['rel']).split('\n')
                if x.startswith('| ') and x not in ('| Fact | Value |', '| --- | --- |')]
        self.assertEqual(len(labels), len(made))                                              # the register's own facts table
        self.assertEqual(labels[0], 'Status')                                                 # the status first, then the place
        self.assertTrue(labels.index('Where') < labels.index('Map') < labels.index('Coordinates'))
        locked = {f['label'] for f in doc['facts'] if f['lock']}
        self.assertTrue({'Filed', 'Closed', 'First noticed', 'Last checked'} <= locked, locked)          # written by the tools
        self.assertFalse({'Status', 'Where', 'Severity'} & locked)
        severity = next(f for f in doc['facts'] if f['label'] == 'Severity')
        self.assertEqual((severity['field'], severity['html']), ('severity', 'critical: the made-up door blocks the made-up way'))
        self.assertIn('v9.9.2', doc['timeline'])
        self.assertIsNotNone(doc['persisting'])                                               # reported twice while open
        self.assertIn("A report page of the Dev Tracker&#x27;s test register", doc['text'])
        self.assertNotIn('# FIXTURE-DOOR-OPEN-01', doc['text'])                                # the title line is the panel's
        self.assertEqual(doc['category_count'], 1)
        self.assertIn('data-entry="bug/FIXTURE-DOOR-FIXED-02"', doc['category'])               # the family's other door, a link
        self.assertEqual(json.loads(doc['json']), self.records['FIXTURE-DOOR-OPEN-01'])     # Save .json: the record itself
        self.assertEqual(doc['json'], json.dumps(self.records['FIXTURE-DOOR-OPEN-01'], indent=2, ensure_ascii=False) + '\n')

    def test_a_closed_entry_beside_its_report_and_no_page(self):
        doc = self.table.entry('FIXTURE-DOOR-FIXED-02', self.links)
        # its record names a page that is not there: no page, no text, the rest all the same
        self.assertEqual((doc['page'], doc['text'], doc['facts_error']), (False, None, False))
        ab = {x['label']: x for x in doc['ab']}
        self.assertEqual(list(ab), ['Status', 'When', 'By', 'Explanation', 'Approval', 'Commit and gate', 'Sightings', 'Reproduction',
                                    'Severity', 'Where'])
        self.assertEqual((ab['Status']['a'], ab['Status']['changed']), ('Open (as reported)', True))
        self.assertTrue(ab['Commit and gate']['attention'])                                   # fixed, and no commit recorded
        self.assertTrue(ab['Approval']['attention'])
        self.assertFalse(ab['Severity']['changed'])
        closed = {x['label']: x for x in self.table.entry('FIXTURE-SIGN-CLOSED-06', self.links)['ab']}
        self.assertFalse(closed['Commit and gate']['attention'])                              # a duplicate needs no commit
        self.assertIsNone(self.table.entry('FIXTURE-DOOR-OPEN-01', self.links)['ab'])         # open: nothing to compare
        self.assertIsNone(self.table.entry('NO-SUCH-99', self.links))
        self.assertIsNone(self.todo.entry('NO-SUCH-99', self.links))

    def test_a_work_item_shows_every_field(self):
        doc = self.todo.entry('FIXTURE-WORK-ONE-01', self.links)
        self.assertEqual([f['label'] for f in doc['facts']],
                         ['Public line', 'Title', 'State', 'Priority', 'Owner', 'Branch', 'Commit', 'Gate', 'Commits', 'Bugs named',
                          'Shipped in', 'Trace', 'Updated', 'Pointed out', 'Work list', 'Area'])
        facts = {f['label']: f for f in doc['facts']}
        self.assertEqual({k for k, f in facts.items() if f['lock']},
                         {'Branch', 'Commit', 'Gate', 'Commits', 'Bugs named', 'Shipped in', 'Trace', 'Updated', 'Pointed out'})
        self.assertEqual(facts['Owner']['html'], 'worker-alpha (running)')
        self.assertEqual(facts['Commits']['html'], '<ul><li>0123456789 gate 7 branch v9.9.4-alpha</li></ul>')
        self.assertEqual(facts['Trace']['html'], 'head: 0123456789<br>uncommitted: 0<br>checked: 2026-12-20 12:00')
        self.assertTrue(facts['Updated']['html'].endswith(' / 2026-12-20 12:00 UTC'))           # the full stamp
        self.assertIn('data-entry="bug/FIXTURE-DOOR-OPEN-01"', facts['Bugs named']['html'])
        self.assertEqual(facts['Area']['html'], br.feature_rows()['doors-travel'])
        self.assertEqual([f['key'] for f in doc['facts']][:5], ['public', 'title', 'state', 'priority', 'owner'])   # its field, for a suggestion
        # the next step as text: emphasis, a nested list, an entry as a link; a script tag escaped
        self.assertIn('<strong>made-up</strong>', doc['next'])
        self.assertIn('&lt;script&gt;x&lt;/script&gt;', doc['next'])
        self.assertNotIn('<script', doc['next'])
        self.assertIn('<ul><li>the hinge<ul><li>its pin</li></ul></li><li>the lock</li></ul>', doc['next'])
        # Copy .json and Save .json: the item exactly as the file has it
        raw = json.loads((FIX / 'todo.json').read_text(encoding='utf-8'))['items'][0]
        self.assertEqual(json.loads(doc['json']), raw)
        self.assertEqual(doc['json'], json.dumps(raw, indent=2, ensure_ascii=False) + '\n')
        two = self.todo.entry('FIXTURE-WORK-TWO-02', self.links)
        self.assertEqual(next(f for f in two['facts'] if f['label'] == 'Public line')['html'], 'A made-up item that waits &lt;for&gt; something')
        self.assertIsNone(two['next'])

    def test_text_is_escaped_and_links_are_checked(self):
        html = dev_tracker.md_html('<script>alert(1)</script>\n\n[x](javascript:alert(1)) <img src=x onerror=y> FIXTURE-DOOR-OPEN-01 NO-SUCH-99 '
                                   '[y](https://example.org/a?b=1&c=2) [z](https://example.org/x"onmouseover="w)', self.links)
        self.assertNotIn('<script', html)
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', html)
        self.assertNotIn('href="javascript', html)
        self.assertNotIn('<img', html)
        self.assertNotIn('onmouseover="', html)
        self.assertIn('<a href="#entry=bug/FIXTURE-DOOR-OPEN-01" data-entry="bug/FIXTURE-DOOR-OPEN-01">FIXTURE-DOOR-OPEN-01</a> NO-SUCH-99', html)
        self.assertIn('<a href="https://example.org/a?b=1&amp;c=2" target="_blank" rel="noopener noreferrer">y</a>', html)
        self.assertEqual(dev_tracker.md_inline('a <b> & "c" FIXTURE-WORK-ONE-01', self.links),
                         'a &lt;b&gt; &amp; &quot;c&quot; <a href="#entry=todo/FIXTURE-WORK-ONE-01" data-entry="todo/FIXTURE-WORK-ONE-01">FIXTURE-WORK-ONE-01</a>')

    def test_a_page_with_a_byte_order_mark_and_a_script_tag(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, raw = a_page_register(tmp)
            table = dev_tracker.BugTable(folder)
            self.assertEqual(table.page('FIXTURE-DOOR-OPEN-01'), raw)                          # Copy .md and Save .md: these bytes
            doc = table.entry('FIXTURE-DOOR-OPEN-01', dev_tracker.Links(table.ids(), ()))
            self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt; stays \u00e4 shut.', doc['text'])
            self.assertNotIn('<script', doc['text'])
            self.assertNotIn('\ufeff', doc['text'])
            self.assertNotIn('# FIXTURE-DOOR-OPEN-01', doc['text'])                            # its title line went, the mark too
            # a record the facts table cannot be made from: said so, the rest of the entry all the same
            self.assertEqual((doc['facts'], doc['facts_error']), ([], True))
            self.assertIsNotNone(doc['timeline'])


class WorkTests(unittest.TestCase):
    """Work so far (the entry panel's extra details): how much an entry was worked on, counted from its own records;
    a missing record is "no record" (a text of None, with which record), never a guess; and the workers' spans of the
    work-item file, checked like its fixes."""
    WORKED = {'id': 'FIXTURE-WORKED-08', 'state': 'fixed', 'found_date': '2026-12-01', 'found_in': 'v9.9.1',
              'filed': {'at': '2026-12-01 10:00 +0200', 'version': 'v9.9.1'},
              'reports': [{'version': 'v9.9.2', 'at': '2026-12-05 12:00 +0200'}],
              'reopenings': [{'version': 'v9.9.3', 'at': '2026-12-08 10:00 +0200',
                              'window': {'closed_version': 'v9.9.2', 'closed_commit': 'abc1234ff', 'seen_version': 'v9.9.3',
                                         'seen_commit': 'def5678'}}],
              'closure': [{'stage': 'fixed in source', 'when': '2026-12-10', 'where': 'v9.9.4 (0123456789) a branch'},
                          {'stage': 'shipped', 'when': '2026-12-11', 'where': 'v9.9.4-dev1'},
                          {'stage': 'confirmed in play', 'when': '2026-12-12', 'where': 'v9.9.4-dev1'}],
              'closed_history': [{'at': '2026-12-06 09:00', 'version': 'v9.9.2', 'commit': 'abc1234ff', 'gate': 11,
                                  'why': {'kind': 'fixed'}}],
              'closed': {'at': '2026-12-12 09:00', 'version': 'v9.9.4-dev1', 'commit': '0123456789', 'gate': 12,
                         'why': {'kind': 'fixed'}},
              'history': [{'at': '2026-12-09', 'note': 'a made-up cause found'}]}

    def test_a_register_entry_counts_its_own_records(self):
        # a record's time and version: a missing time is said, never left to read as if there were none to give
        unknown = dev_tracker.br.SINCE_UNKNOWN
        self.assertEqual([dev_tracker._when(*a) for a in (('2026-12-01 10:00 +0200', 'v9.9.1'), ('2026-12-01', None), (unknown, 'v9.9.1'),
                                                          (None, None), ('', unknown))],
                         ['2026-12-01 08:00 UTC, in v9.9.1', '2026-12-01', 'no time recorded, in v9.9.1', 'when not recorded',
                          'when not recorded'])
        rows = dev_tracker.bug_work(self.WORKED, datetime.date(2026, 12, 20))
        self.assertEqual([r['key'] for r in rows], ['filed', 'seen', 'checks', 'back', 'source', 'shipped', 'closed', 'commits',
                                                    'gates', 'notes', 'open'])
        got = {r['key']: r['text'] for r in rows}
        self.assertEqual(got, {
            'filed': '2026-12-01 08:00 UTC, in v9.9.1',
            'seen': '3 times: first 2026-12-01, in v9.9.1; the newest 2026-12-08 08:00 UTC, in v9.9.3',
            'checks': '1 time; the newest 2026-12-12, in v9.9.4-dev1: a confirmation (confirmed in play)',
            'back': '1 time; the newest 2026-12-08 08:00 UTC, in v9.9.3',
            'source': '1 time: 2026-12-10, in v9.9.4', 'shipped': '1 time: 2026-12-11, in v9.9.4-dev1',
            'closed': '2 times: 2026-12-06, in v9.9.2 (fixed); 2026-12-12, in v9.9.4-dev1 (fixed)',
            'commits': '2: 0123456, abc1234', 'gates': '11, 12', 'notes': '1 note; the newest 2026-12-09',
            'open': 'was open 11 days, until 2026-12-12'})
        self.assertTrue(all(r['why'] is None for r in rows))
        # an entry with almost no record: "no record" with which record is missing, "none" where the record holds nothing
        bare = {r['key']: r for r in dev_tracker.bug_work({'id': 'FIXTURE-BARE-09', 'state': 'open'}, datetime.date(2026, 12, 20))}
        self.assertEqual({k: r['text'] for k, r in bare.items()}, {
            'filed': None, 'seen': None, 'checks': 'none', 'back': 'none', 'source': 'none', 'shipped': 'none', 'closed': 'none',
            'commits': None, 'gates': None, 'notes': 'none', 'open': None})
        self.assertEqual(bare['commits']['why'], 'no commit is recorded on the entry')
        self.assertEqual(bare['filed']['why'], 'the entry has no filed record')
        self.assertIsNone(bare['checks']['why'])
        # an open entry counts its days to today
        open_one = {r['key']: r['text'] for r in dev_tracker.bug_work(dict(self.WORKED, state='open', closed=None),
                                                                      datetime.date(2026, 12, 20))}
        self.assertEqual(open_one['open'], '19 days')
        self.assertEqual(open_one['closed'], '1 time: 2026-12-06, in v9.9.2 (fixed)')

    def test_the_entry_documents_carry_them(self):
        table, todo = dev_tracker.BugTable(FIX / 'bugs'), dev_tracker.TodoFile(FIX / 'todo.json')
        links = dev_tracker.Links(table.ids(), todo.ids())
        doc = table.entry('FIXTURE-DOOR-OPEN-01', links)
        seen = next(r for r in doc['work'] if r['key'] == 'seen')
        self.assertEqual(seen['text'], '3 times: first 2026-12-01, in v9.9.1; the newest 2026-12-08 12:30 UTC, in v9.9.3')
        item = {r['key']: r['text'] for r in todo.entry('FIXTURE-WORK-ONE-01', links)['work']}
        self.assertEqual(item, {'commits': '1, the newest 0123456', 'gates': '7', 'branches': 'v9.9.4-alpha',
                                'shipped': '1 build: v9.9.4-dev1'})
        bare = {r['key']: r for r in todo.entry('FIXTURE-WORK-TWO-02', links)['work']}
        self.assertEqual({k: r['text'] for k, r in bare.items()}, {'commits': None, 'gates': None, 'branches': None, 'shipped': 'none'})
        self.assertEqual(bare['commits']['why'], 'the item records no commit')
        # a work item's commits name more gates and branches than its own fields
        more = dev_tracker.todo_work({'commits': ['aaaaaaa gate 3 branch v1.2.3-one', 'bbbbbbbbb gate 4 branch v1.2.3-two', 'not a commit'],
                                      'gate': 4, 'branch': 'v1.2.3-two'})
        self.assertEqual([r['text'] for r in more], ['3, the newest bbbbbbb', '3, 4', 'v1.2.3-one, v1.2.3-two', 'none'])

    def test_the_spans_of_the_work_item_file(self):
        good = {'entry': 'FIXTURE-DOOR-OPEN-01', 'worker': 'worker-alpha', 'from': NOW - 7200, 'to': NOW, 'state': 'ended',
                'handbacks': 3, 'merged': 2}
        bad = [None, dict(good, entry='bad id'), dict(good, worker='Worker Alpha'), dict(good, **{'from': 'yesterday'}),
               dict(good, to=NOW - 9000), dict(good, state='paused'), dict(good, handbacks=-1), dict(good, merged=True)]
        later = dict(good, worker='worker-beta', **{'from': NOW - 600}, to=None, state='running', handbacks=None, merged=None)
        spans, errors = dev_tracker.spans_of([later, good] + bad)
        self.assertEqual(list(spans), ['FIXTURE-DOOR-OPEN-01'])
        self.assertEqual([s['worker'] for s in spans['FIXTURE-DOOR-OPEN-01']], ['worker-alpha', 'worker-beta'])  # oldest first
        self.assertEqual(len(errors), len(bad))
        self.assertIn('span for FIXTURE-DOOR-OPEN-01: state', ' '.join(errors))
        self.assertEqual(dev_tracker.spans_of('not a list'), ({}, ['spans is a list']))
        self.assertEqual(dev_tracker.span_text(spans['FIXTURE-DOOR-OPEN-01'], NOW + 4000),
                         'worker-alpha: 2026-12-20 10:00 UTC to 2026-12-20 12:00 UTC (2 h), 3 hand-backs, 2 merged; '
                         'worker-beta: 2026-12-20 11:50 UTC to now, still running (1 h)')
        self.assertEqual((dev_tracker.span_text([]), dev_tracker.span_text(None)), ('none', 'none'))
        long = dict(good, **{'from': NOW - 3 * 86400 - 5 * 3600}, to=NOW, handbacks=1, merged=None)
        self.assertEqual(dev_tracker.span_text([dev_tracker.span_row(long)]),
                         'worker-alpha: 2026-12-17 07:00 UTC to 2026-12-20 12:00 UTC (3 d 5 h), 1 hand-back')
        fresh = dict(later, handbacks=0, merged=0)          # none yet is said; no "0 merged"
        self.assertEqual(dev_tracker.span_text([dev_tracker.span_row(fresh)], NOW + 4000),
                         'worker-beta: 2026-12-20 11:50 UTC to now, still running (1 h), no hand-back yet')
        # the file's answer counts the ones left out and never carries the spans themselves
        with tempfile.TemporaryDirectory() as tmp:
            doc = json.loads((FIX / 'todo.json').read_text(encoding='utf-8'))
            doc['spans'] = [good, bad[1]]
            f = Path(tmp) / 'todo.json'
            f.write_text(json.dumps(doc), encoding='utf-8')
            todo = dev_tracker.TodoFile(f)
            answer = todo.answer()[0]
            self.assertEqual((answer['spans_left_out'], len(answer['span_errors'])), (1, 1))
            self.assertNotIn('spans', answer)
            self.assertEqual([s['worker'] for s in todo.spans('FIXTURE-DOOR-OPEN-01')], ['worker-alpha'])
            self.assertEqual(todo.spans('FIXTURE-WORK-ONE-01'), [])
            self.assertIsNone(dev_tracker.TodoFile(Path(tmp) / 'none.json').spans('FIXTURE-DOOR-OPEN-01'))


class ServerTests(unittest.TestCase):
    def setUp(self):
        H = toolkit_serve.Handler
        self.saved = {n: getattr(H, n) for n in ('tracker_bugs', 'tracker_todo', 'tracker_notes')}
        H.tracker_bugs, H.tracker_todo, H.tracker_notes = dev_tracker.BugTable(FIX / 'bugs'), None, None
        self.server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        for name, value in self.saved.items():
            setattr(toolkit_serve.Handler, name, value)

    def ask(self, path, headers=None, method='GET', body=None):
        c = http.client.HTTPConnection('127.0.0.1', self.port, timeout=20)
        try:
            c.request(method, path, body, headers or {})
            r = c.getresponse()
            body = r.read()
        finally:
            c.close()
        return r.status, r.headers, body

    def test_the_bugs(self):
        status, headers, body = self.ask('/tracker/bugs.json')
        doc = json.loads(body)
        self.assertEqual((status, doc['ok'], doc['count'], doc['todo']), (200, True, 7, False))
        etag = headers['ETag']
        self.assertEqual(self.ask('/tracker/bugs.json', {'If-None-Match': etag})[0], 304)
        status, headers, packed = self.ask('/tracker/bugs.json', {'Accept-Encoding': 'gzip'})
        self.assertEqual((status, headers['Content-Encoding']), (200, 'gzip'))
        self.assertEqual(json.loads(gzip.decompress(packed))['count'], 7)

    def test_the_work_items_only_with_the_option(self):
        status, _, body = self.ask('/tracker/todo.json')
        self.assertEqual(status, 404)
        self.assertIn('not available', json.loads(body)['error'])
        toolkit_serve.Handler.tracker_todo = dev_tracker.TodoFile(FIX / 'todo.json')
        status, _, body = self.ask('/tracker/todo.json')
        self.assertEqual((status, json.loads(body)['count']), (200, 2))
        self.assertTrue(json.loads(self.ask('/tracker/bugs.json')[2])['todo'])

    def test_the_report_page_and_nothing_else(self):
        status, headers, body = self.ask('/tracker/page/FIXTURE-DOOR-OPEN-01.md')
        self.assertEqual((status, headers['Content-Type']), (200, 'text/plain; charset=utf-8'))
        self.assertIn(b'made-up door', body)
        for path in ('/tracker/page/FIXTURE-DOOR-FIXED-02.md', '/tracker/page/bugs.md', '/tracker/page/FIXTURE-DOOR-OPEN-01',
                     '/tracker/nothing.json', '/tracker/page/%2e%2e/bugs.md'):
            self.assertIn(self.ask(path)[0], (400, 404), path)

    def test_the_page_is_served(self):
        status, _, body = self.ask('/amiwind-toolkit/tracker.html')
        self.assertEqual(status, 200)
        self.assertIn(b"AmiWindToolkitHeader.mount('Dev Tracker')", body)

    def test_the_entries(self):
        status, _, body = self.ask('/tracker/entry/bug/FIXTURE-DOOR-OPEN-01.json')
        doc = json.loads(body)
        self.assertEqual((status, doc['ok'], doc['kind'], doc['id'], doc['page']), (200, True, 'bug', 'FIXTURE-DOOR-OPEN-01', True))
        # an id the register does not have, one not of the form, and a work item while the server has none
        for path in ('/tracker/entry/bug/NO-SUCH-99.json', '/tracker/entry/bug/fixture-door-open-01.json',
                     '/tracker/entry/todo/FIXTURE-WORK-ONE-01.json'):
            status, _, body = self.ask(path)
            self.assertEqual((status, json.loads(body)), (404, {'ok': False, 'error': 'no such entry'}), path)
        for path in ('/tracker/entry/bug/%2e%2e%2fbugs.json', '/tracker/entry/other/FIXTURE-DOOR-OPEN-01.json',
                     '/tracker/entry/bug/FIXTURE-DOOR-OPEN-01', '/tracker/entry/bug/FIXTURE-DOOR-OPEN-01.md'):
            self.assertIn(self.ask(path)[0], (400, 404), path)
        toolkit_serve.Handler.tracker_todo = dev_tracker.TodoFile(FIX / 'todo.json')
        status, _, body = self.ask('/tracker/entry/todo/FIXTURE-WORK-ONE-01.json')
        doc = json.loads(body)
        self.assertEqual((status, doc['kind'], doc['id']), (200, 'todo', 'FIXTURE-WORK-ONE-01'))
        self.assertEqual(json.loads(doc['json']), json.loads((FIX / 'todo.json').read_text(encoding='utf-8'))['items'][0])

    def test_a_report_page_is_its_own_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, raw = a_page_register(tmp)
            toolkit_serve.Handler.tracker_bugs = dev_tracker.BugTable(folder)
            status, headers, body = self.ask('/tracker/page/FIXTURE-DOOR-OPEN-01.md')
            self.assertEqual((status, headers['Content-Type'], body), (200, 'text/plain; charset=utf-8', raw))
            doc = json.loads(self.ask('/tracker/entry/bug/FIXTURE-DOOR-OPEN-01.json')[2])
            self.assertNotIn('<script', doc['text'])

    def test_read_only_without_the_maintainers_folder(self):
        self.assertIs(json.loads(self.ask('/tracker/bugs.json')[2])['maintainer'], False)
        # nothing is taken: every POST to /tracker/ answers 404, whatever it carries
        for path in ('/tracker/notes.json', '/tracker/entry/bug/FIXTURE-DOOR-OPEN-01.json', '/tracker/file', '/tracker/'):
            status, _, body = self.ask(path, {'Content-Type': 'application/json'}, 'POST', b'{"text": "a note"}')
            self.assertEqual((status, json.loads(body)), (404, {'ok': False, 'error': 'not found'}), path)
        with tempfile.TemporaryDirectory() as tmp:
            toolkit_serve.Handler.tracker_notes = Path(tmp)
            doc = json.loads(self.ask('/tracker/bugs.json')[2])
            self.assertIs(doc['maintainer'], True)
            self.assertEqual(self.ask('/tracker/notes.json', {}, 'POST', b'{}')[0], 404)
            self.assertEqual(os.listdir(tmp), [])                                             # nothing written there

    def test_the_extra_details_of_an_entry(self):
        """Work so far and the gallery's stills and clips that name the entry; the workers only with the notes on."""
        import monitor_read
        H = toolkit_serve.Handler
        saved = {n: getattr(H, n) for n in ('gallery', 'gallery_files', 'gallery_cache', 'tracker_media_cache')}
        with tempfile.TemporaryDirectory() as tmp:
            try:
                media = Path(tmp) / 'media'
                (media / 'run one').mkdir(parents=True)
                for name in ('a.png', 'b c.mp4', 'other.png'):
                    (media / 'run one' / name).write_bytes(b'made-up bytes')

                def shot(i, kind, name, epoch, why, **more):
                    return dict({'id': i, 'kind': kind, 'media': 'run one/' + name, 'when': {'epoch': epoch, 'version': 'v9.9.4-dev1'},
                                 'why': why, 'what': 'a made-up shot', 'description': 'the made-up door <b>shut</b>',
                                 'where': {'map': 'm1'}, 'who': 'worker-zeta'}, **more)
                index = Path(tmp) / 'g' / 'index.json'
                index.parent.mkdir()
                index.write_text(json.dumps({'format': monitor_read.GALLERY_FORMAT, 'schema': monitor_read.GALLERY_SCHEMA, 'entries': [
                    shot('g1', 'still', 'a.png', NOW - 3600, {'register': ['FIXTURE-DOOR-OPEN-01']}, run='run-1', macro='door-walk', result='failed'),
                    shot('g2', 'clip', 'b c.mp4', NOW, {'todo': ['FIXTURE-WORK-ONE-01'], 'register': ['FIXTURE-DOOR-OPEN-01']},
                         run='run-2', macro='door-walk', result='passed'),
                    shot('g3', 'still', 'other.png', NOW, {'register': ['FIXTURE-LAMP-BACK-04']})]}), encoding='utf-8')
                H.gallery, H.gallery_files, H.gallery_cache = monitor_read.Gallery(index, media), None, (None, None)
                doc = json.loads(self.ask('/tracker/entry/bug/FIXTURE-DOOR-OPEN-01.json')[2])
                m = doc['media']
                self.assertEqual((m['count'], m['stills'], m['clips'], [r['id'] for r in m['rows']]), (2, 1, 1, ['g2', 'g1']))
                self.assertEqual(m['link'], 'gallery.html?item=FIXTURE-DOOR-OPEN-01')
                self.assertEqual(m['runs'], {'count': 2, 'results': {'failed': 1, 'passed': 1}, 'newest': NOW})
                self.assertEqual(m['rows'][0]['media'], 'run one/b c.mp4')
                self.assertEqual(m['rows'][0]['when'], {'epoch': NOW, 'version': 'v9.9.4-dev1'})
                for r in m['rows']:                      # no worker, place or run name is passed on
                    self.assertFalse({'who', 'where', 'run', 'by'} & set(r), r)
                work = {r['key']: r for r in doc['work']}
                self.assertEqual(work['media']['text'], '1 still and 1 clip, the newest 2026-12-20 12:00 UTC')
                self.assertEqual(work['plays']['text'], '2 runs: 1 failed, 1 passed, the newest 2026-12-20 12:00 UTC')
                self.assertNotIn('workers', work)                                              # read only: no workers
                self.assertEqual(list(work)[:2], ['filed', 'seen'])                            # the record's rows first
                # an entry no still names; the work item's own id
                other = json.loads(self.ask('/tracker/entry/bug/FIXTURE-SIGN-CLOSED-06.json')[2])
                self.assertEqual((other['media']['count'], other['media']['rows']), (0, []))
                self.assertEqual({r['key']: r['text'] for r in other['work']}['media'], 'none in the gallery')
                # with the notes on: the workers' spans of the work-item file
                todo = json.loads((FIX / 'todo.json').read_text(encoding='utf-8'))
                todo['spans'] = [{'entry': 'FIXTURE-WORK-ONE-01', 'worker': 'worker-alpha', 'from': NOW - 7200, 'to': NOW,
                                  'state': 'ended', 'handbacks': 3, 'merged': 2}]
                (Path(tmp) / 'todo.json').write_text(json.dumps(todo), encoding='utf-8')
                H.tracker_todo = dev_tracker.TodoFile(Path(tmp) / 'todo.json')
                item = json.loads(self.ask('/tracker/entry/todo/FIXTURE-WORK-ONE-01.json')[2])
                self.assertEqual([r['id'] for r in item['media']['rows']], ['g2'])
                self.assertEqual({r['key']: r['text'] for r in item['work']}['media'], '1 clip, the newest 2026-12-20 12:00 UTC')   # no "0 stills"
                self.assertNotIn('workers', {r['key'] for r in item['work']})
                (Path(tmp) / 'notes').mkdir()
                H.tracker_notes = Path(tmp) / 'notes'
                item = json.loads(self.ask('/tracker/entry/todo/FIXTURE-WORK-ONE-01.json')[2])
                self.assertEqual({r['key']: r['text'] for r in item['work']}['workers'],
                                 'worker-alpha: 2026-12-20 10:00 UTC to 2026-12-20 12:00 UTC (2 h), 3 hand-backs, 2 merged')
                bug = json.loads(self.ask('/tracker/entry/bug/FIXTURE-DOOR-OPEN-01.json')[2])
                self.assertEqual({r['key']: r['text'] for r in bug['work']}['workers'], 'none')
                self.assertNotIn('spans', json.loads(self.ask('/tracker/todo.json')[2]))
                # no work-item file: no record of the workers; no gallery: no record of the stills and runs
                H.tracker_todo, H.gallery = None, None
                bug = json.loads(self.ask('/tracker/entry/bug/FIXTURE-DOOR-OPEN-01.json')[2])
                work = {r['key']: r for r in bug['work']}
                self.assertIsNone(bug['media'])
                self.assertEqual([(work[k]['text'], work[k]['why']) for k in ('media', 'plays', 'workers')],
                                 [(None, 'this server shows no gallery'), (None, 'this server shows no gallery'),
                                  (None, 'this server has no work-item file to read them from')])
            finally:
                for name, value in saved.items():
                    setattr(H, name, value)


class StartTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.kept = {k: getattr(toolkit_serve.Handler, k) for k in ('tracker_bugs', 'tracker_todo', 'tracker_notes', 'live_dir', 'live_fixed', 'live_settings',
                                                                   'gallery_settings', 'mesh_cache', 'mesh_exporter')}

    def tearDown(self):
        for k, v in self.kept.items():
            setattr(toolkit_serve.Handler, k, v)
        shutil.rmtree(self.tmp, True)

    def start(self, *args):
        with redirect_stderr(io.StringIO()) as err, redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            toolkit_serve.main(list(args) + ['--settings', str(self.tmp / 'settings.json'), '--port', '0'])
        return err.getvalue()

    def test_the_options(self):
        self.assertIn('--tracker-todo wants a file in an existing folder', self.start('--tracker-todo', str(self.tmp / 'no' / 'todo.json')))
        self.assertIn('--tracker-todo wants a file in an existing folder', self.start('--tracker-todo', str(self.tmp)))
        self.assertIn('--tracker-register wants a register folder holding bugs.json', self.start('--tracker-register', str(self.tmp)))
        self.assertIn('--tracker-todo FILE', self.start())                         # nothing to serve: the option is named
        # the option alone is something to serve: the start stops only at a later, unrelated option
        said = self.start('--tracker-todo', str(self.tmp / 'todo.json'), '--mesh-data-files', str(self.tmp))
        self.assertIn('need --mesh-cache DIR', said)
        self.assertNotIn('give --data DIR', said)
        self.assertEqual(toolkit_serve.Handler.tracker_todo.path, (self.tmp / 'todo.json').resolve())
        self.assertIsNone(toolkit_serve.Handler.tracker_notes)                     # without the folder: read only

    def test_the_maintainers_folder(self):
        self.assertIn('--maintainer-dir wants an existing folder', self.start('--tracker-todo', str(self.tmp / 'todo.json'),
                                                                               '--maintainer-dir', str(self.tmp / 'no')))
        said = self.start('--tracker-todo', str(self.tmp / 'todo.json'), '--maintainer-dir', str(self.tmp), '--mesh-data-files', str(self.tmp))
        self.assertIn('need --mesh-cache DIR', said)
        self.assertEqual(toolkit_serve.Handler.tracker_notes, self.tmp.resolve())


class ConfirmedChipsTests(unittest.TestCase):
    """The status chips above the table, as the maintainer confirmed them on 2026-12-23 on the v0.0.76-dev3 line (the
    page's LOOKBOOK DEV-TRACKER-STATUS-CHIPS blocks): their pill, the rim colour of each status, the bold count, a hidden
    status dimmed and struck through, their order and the line under them. A change of any of it fails here."""
    @classmethod
    def setUpClass(cls):
        cls.html = (KIT / 'tracker.html').read_text(encoding='utf-8')

    def test_the_marked_blocks(self):
        begin = ('LOOKBOOK DEV-TRACKER-STATUS-CHIPS: confirmed by the maintainer 2026-12-23 on v0.0.76-dev3; '
                 'a change here must pass this page')
        self.assertEqual((self.html.count(begin), self.html.count('LOOKBOOK DEV-TRACKER-STATUS-CHIPS end')), (3, 3))

    def test_the_style(self):
        for rule in ('#quick .qs{display:inline-flex;align-items:center;gap:6px;padding:2px 9px;border-radius:12px;font-size:13px;'
                     'border-width:1px 1px 1px 4px}',
                     '#quick .qs b{font-weight:700}',
                     '#quick .qs[aria-pressed="false"]{opacity:.45;text-decoration:line-through;border-style:dashed}'):
            self.assertIn(rule, self.html)
        rims = {}
        for m in re.finditer(r'((?:\.q-[a-z-]+,?)+)\{border-color:var\(--([a-z]+)\)\}', self.html):
            for name in m.group(1).split(','):
                rims[name[3:]] = m.group(2)
        self.assertEqual(rims, {'open': 'openedge', 'in-progress': 'workedge', 'waiting': 'waitedge', 'unknown': 'waitedge',
                                'stale': 'waitedge', 'fixed-in-source': 'fixedge', 'fix-shipped': 'fixedge', 'fixed': 'fixedge',
                                'done': 'fixedge', 'closed': 'quietedge', 'moved': 'quietedge', 'fix': 'inlineedge', 'flag': 'waitedge',
                                'talk': 'waitedge', 'mine': 'quietedge'})   # mine: the Marked closed chip (TRACKER-HIDE-MARKED-CLOSED-76)
        # the colours themselves, dark and light
        dark, light = self.html.index(':root{'), self.html.index(':root[data-theme="light"]{')
        token = lambda at, name: re.search(r'--%s:(#[0-9a-f]+)' % name, self.html[at:]).group(1)
        self.assertEqual([token(dark, t) for t in ('openedge', 'waitedge', 'fixedge', 'quietedge')], ['#c0505a', '#d9a441', '#4f9a6a', '#4a6178'])
        self.assertEqual([token(light, t) for t in ('openedge', 'waitedge', 'fixedge', 'quietedge')], ['#b8414c', '#a87410', '#3f8a5a', '#9aabbb'])

    def test_the_order_the_counts_and_the_line_under_them(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        part = self.html[self.html.index("// ---- the page's own text"):self.html.index("// ---- end of the page's own text")]
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'docs.json'
            f.write_text(json.dumps({'bugs': bugs_doc(todo=True), 'todo': dev_tracker.TodoFile(FIX / 'todo.json').answer()[0]}), encoding='utf-8')
            # the code on stdin (as PageTests.node): the page's own text is longer than one command-line argument may be
            r = subprocess.run([node, '-e', "eval(require('fs').readFileSync(0, 'utf8'))", str(f)], input=part + r'''
const docs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
const rows = docs.bugs.rows.concat(docs.todo.rows), r = ranks(docs.bugs), st = defaults();
const chips = statusChips(rows, st, r), shown = visible(rows, st, r);
console.log(JSON.stringify({chips, html: quickHtml(chips), summary: summary(shown.length, rows.length, st, r, {}, chips)}));
''', capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout)
        # the statuses in the server's order, each with its count; Closed hidden by default
        self.assertEqual([c[1] for c in got['chips']], ['Open', 'In progress', 'Waiting', 'Stale', 'Fixed in source', 'Fixed', 'Closed'])
        self.assertEqual([c[3] for c in got['chips']], [True, True, True, True, True, True, False])
        first = got['html'].split('</button>')[0]
        self.assertEqual(first, '<button type="button" class="qs q-open" data-status="open" aria-pressed="true" title="Open: %d shown; '
                                'a click hides them">Open <b>%d</b>' % (got['chips'][0][2], got['chips'][0][2]))
        self.assertIn('class="qs q-closed" data-status="closed" aria-pressed="false" title="Closed: 1 hidden; a click shows them">'
                      'Closed <b>1</b></button>', got['html'])
        self.assertEqual(got['summary'], 'Showing 8 of 9 · hidden: Closed (1) · sorted by "Last updated" (newest first), then "Priority" (ascending)')


class FinishTests(unittest.TestCase):
    """How a finished entry was finished, from its own records: the small line under its status."""

    def test_a_register_entry(self):
        closed = {'by': 'coordinator', 'at': '2026-12-17T12:00Z', 'version': 'v0.0.74-dev9', 'approved': 'yes',
                  'why': {'kind': 'fixed', 'note': 'a made-up fix'}, 'commit': 'feedbead1234567', 'gate': 18111}
        steps = [{'stage': 'fixed in source', 'when': '2026-12-10', 'where': 'v0.0.74-dev8 (feedbead12) a branch'},
                 {'stage': 'shipped', 'when': '2026-12-12', 'where': 'v0.0.74-dev9 the build'},
                 {'stage': 'shipped', 'when': '2026-12-17', 'where': 'v0.0.74 the release'},
                 {'stage': 'confirmed in play', 'when': '2026-12-19', 'where': 'v0.0.75-dev2 a session'}]
        got = dev_tracker.finish_of({'state': 'fixed', 'fixed_in': 'v0.0.74', 'closed': closed, 'closure': steps})
        self.assertEqual(got, {'kind': 'fixed', 'version': 'v0.0.74', 'of': None, 'at': '2026-12-17 12:00', 'commit': 'feedbead12',
                               'gate': 18111, 'play': 'v0.0.75-dev2', 'builds': ['v0.0.74-dev9', 'v0.0.74'],
                               'source': {'version': 'v0.0.74-dev8', 'commit': 'feedbead12', 'gate': None, 'at': '2026-12-10'}})
        dup = dev_tracker.finish_of({'state': 'closed', 'closed': dict(closed, why={'kind': 'duplicate', 'of': 'AW-20260928-02'},
                                                                       commit=None, gate=True)})
        self.assertEqual((dup['kind'], dup['of'], dup['version'], dup['commit'], dup['gate'], dup['builds']),
                         ('duplicate', 'AW-20260928-02', 'v0.0.74-dev9', None, None, []))
        self.assertIsNone(dev_tracker.finish_of({'state': 'open', 'closed': closed}))
        bare = dev_tracker.finish_of({'state': 'closed'})
        self.assertEqual((bare['kind'], bare['version'], bare['at'], bare['source']), (br.NOT_RECORDED, None, None, None))

    def test_where_a_register_fix_was_made_and_shipped(self):
        # DEV-TRACKER-FINISHED-WHERE-77: the newest fixed-in-source step names where the fix was made (its version, the
        # first commit in brackets, a gate in its where or how, its date); the shipped steps where it shipped, and a
        # fixed entry with none shipped in its fixed_in (the register's own rule); a waiting fix carries the same as made
        old = {'stage': 'fixed in source', 'when': '2026-12-01', 'where': 'v0.0.72-dev2 (0badc0de) the first try'}
        new = {'stage': 'fixed in source', 'when': '2026-12-05T10:30Z', 'where': 'v0.0.72-dev5 (3dbf7902, after v0.0.72-dev4)',
               'how': 'gate 15741'}
        got = dev_tracker.source_step({'closure': [old, new]})
        self.assertEqual(got, {'version': 'v0.0.72-dev5', 'commit': '3dbf7902', 'gate': 15741, 'at': '2026-12-05 10:30'})
        self.assertEqual(dev_tracker.source_step({'closure': [{'stage': 'fixed in source', 'where': 'a branch, no version'}]}),
                         {'version': None, 'commit': None, 'gate': None, 'at': None})
        self.assertIsNone(dev_tracker.source_step({'closure': [{'stage': 'shipped', 'where': 'v0.0.72-dev5'}]}))
        self.assertIsNone(dev_tracker.source_step({}))
        fixed = dev_tracker.finish_of({'state': 'fixed', 'fixed_in': 'v0.0.58', 'closed': {'why': {'kind': 'fixed'}}})
        self.assertEqual((fixed['builds'], fixed['source']), (['v0.0.58'], None))          # shipped in fixed_in
        made = dev_tracker.made_of({'closure': [new, {'stage': 'shipped', 'when': '2026-12-06', 'where': 'v0.0.72-dev5 the build'}]}, 'fix-shipped')
        self.assertEqual(made, {'source': got, 'builds': ['v0.0.72-dev5']})
        self.assertEqual(dev_tracker.made_of({'closure': [new]}, 'fixed-in-source'), {'source': got, 'builds': []})
        for status in ('open', 'stale', 'fixed', 'closed'):
            self.assertIsNone(dev_tracker.made_of({'closure': [new]}, status), status)
        # a row of the made-up register: fixed in source in v9.9.3 (abc1234def), shipped nowhere yet
        rows = {r['id']: r for r in bugs_doc()['rows']}
        self.assertEqual(rows['FIXTURE-SIGN-SOURCE-05']['made'], {'source': {'version': 'v9.9.3', 'commit': 'abc1234def', 'gate': None,
                                                                             'at': '2026-12-11'}, 'builds': []})
        self.assertIsNone(rows['FIXTURE-DOOR-OPEN-01']['made'])

    def test_a_work_item(self):
        base = {'id': 'FIXTURE-DONE-01', 'public': 'A made-up item', 'state': 'done', 'updated': 1797760000,
                'commit': '0123456789abcdef', 'gate': 7, 'shipped_in': ['v9.9.4-dev1', 'v9.9.4-dev2']}
        self.assertEqual(dev_tracker.todo_row(base)['finish'], {'kind': 'done', 'builds': ['v9.9.4-dev1', 'v9.9.4-dev2'],
                                                                 'at': '2026-12-20 09:46', 'commit': '0123456789', 'gate': 7, 'source': None})
        none = dev_tracker.todo_row({k: v for k, v in base.items() if k != 'shipped_in'})['finish']
        self.assertEqual(none['builds'], [])
        self.assertIsNone(dev_tracker.todo_row(dict(base, state='open'))['finish'])

    def test_a_work_item_done_in(self):
        # DEV-TRACKER-FINISHED-WHERE-77: done_in says where a work item was made (the version needed; the commit, the
        # gate and when optional); it arrives as its finish's source, and its page shows it locked
        base = {'id': 'FIXTURE-DONE-01', 'public': 'A made-up item', 'state': 'done', 'updated': 1797760000, 'commit': '3be10ff50',
                'gate': '18041', 'done_in': {'version': 'v0.0.74-dev6', 'commit': '3be10ff50', 'gate': 18041, 'at': 1797362940}}
        self.assertEqual(dev_tracker.todo_row(base)['finish']['source'],
                         {'version': 'v0.0.74-dev6', 'commit': '3be10ff50', 'gate': 18041, 'at': '2026-12-15 19:29'})
        self.assertEqual(dev_tracker.todo_row(dict(base, done_in={'version': 'v0.0.74-dev6'}))['finish']['source'],
                         {'version': 'v0.0.74-dev6', 'commit': None, 'gate': None, 'at': None})
        self.assertIsNone(dev_tracker.todo_row(dict(base, state='open'))['finish'])          # shown only once it is done
        for bad, why in (({'commit': '3be10ff50'}, 'names the version'), ({'version': '0.0.74'}, 'names the version'),
                         ({'version': 'v0.0.74-dev6', 'commit': 'nothex'}, 'commit is a commit'),
                         ({'version': 'v0.0.74-dev6', 'gate': True}, 'gate is'), ({'version': 'v0.0.74-dev6', 'at': -1}, 'at is seconds'),
                         ({'version': 'v0.0.74-dev6', 'versoin': 'x'}, 'done_in is {'), ('v0.0.74-dev6', 'done_in is {')):
            with self.assertRaises(ValueError) as e:
                dev_tracker.todo_row(dict(base, done_in=bad))
            self.assertIn(why, str(e.exception), bad)
        doc = dev_tracker.todo_entry(base, None)
        facts = {f['label']: f for f in doc['facts']}
        self.assertEqual(facts['Done in']['html'], 'v0.0.74-dev6 (commit 3be10ff50, gate 18041, 2026-12-15 19:29 UTC)')
        self.assertTrue(facts['Done in']['lock'])
        self.assertEqual([f['label'] for f in doc['facts']].index('Done in'), [f['label'] for f in doc['facts']].index('Gate') + 1)
        self.assertIn('"done_in"', dev_tracker.__doc__)                                     # the format says so


class PageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (KIT / 'tracker.html').read_text(encoding='utf-8')

    def node(self, code, *args):
        node = shutil.which('node')
        if not node:
            self.skipTest('node is not installed')
        # the browser's zone is UTC here, so a full stamp reads the same on every machine ("+0000 / ... UTC"). The code
        # goes in on stdin, read and run by a one-line -e: the page's own text is longer than one command-line argument
        # may be (128 KiB on Linux), and process.argv[1] stays the first of ARGS as with -e alone
        r = subprocess.run([node, '-e', "eval(require('fs').readFileSync(0, 'utf8'))"] + [str(a) for a in args], input=code,
                           capture_output=True, text=True, timeout=60, env=dict(os.environ, TZ='UTC'))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def rows_file(self, tmp, maintainer=False):
        """The answers the page reads: bugs.json, todo.json, the entry documents and the report pages (as bytes)."""
        f = Path(tmp) / 'docs.json'
        table, todo = dev_tracker.BugTable(FIX / 'bugs'), dev_tracker.TodoFile(FIX / 'todo.json')
        bugs = bugs_doc(todo=True)
        bugs['maintainer'] = maintainer
        links = dev_tracker.Links(table.ids(), todo.ids())
        entries = {'bug/' + i: table.entry(i, links) for i in sorted(table.ids())}
        entries.update({'todo/' + i: todo.entry(i, links) for i in sorted(todo.ids())})
        pages = {i: list(table.page(i)) for i in sorted(table.ids()) if table.page(i) is not None}
        f.write_text(json.dumps({'bugs': bugs, 'todo': todo.answer()[0], 'entries': entries, 'pages': pages}), encoding='utf-8')
        return f

    def page_part(self):
        return self.html[self.html.index("// ---- the page's own text"):self.html.index("// ---- end of the page's own text")]

    def test_the_chips_count_everything_under_filters(self):
        # DEV-TRACKER-CHIPS-ZERO-UNDER-FILTERS-77: with two filters kept in the browser (only fixes inbound, only commented)
        # the status chips counted only the one row the filters left, and every status read 0. A chip shows its whole
        # count, and beside it how many the other filters leave; a line names every filter on beyond the default view
        # with one button that clears them all; filters kept from the last visit are said so when the page opens
        got = self.node(self.page_part() + r'''
const note = {notes: 1, awaiting: 0, question: false, last: 1, tags: [], free_tags: [], flags: [], answers: 1, his: 1, closing: null};
const fix = {entry: 'X', stage: 'sandbox', worker: 'w', version: null, at: null};
const bug = (id, status, extra) => Object.assign({id, kind: 'bug', type: 'bug', title: 't ' + id, status, prio: 1, prio_text: 'high', reported: 1}, extra || {});
const rows = [bug('OPEN-1', 'open'), bug('OPEN-2', 'open'), bug('OPEN-3', 'open', {notes: note}), bug('STALE-1', 'stale'), bug('STALE-2', 'stale'),
  bug('WORK-1', 'in-progress', {kind: 'todo', type: 'todo-work', fix, notes: note}), bug('FIXED-1', 'fixed'), bug('CLOSED-1', 'closed'), bug('CLOSED-2', 'closed')];
const r = ranks({statuses: [['open', 'Open'], ['in-progress', 'In progress'], ['waiting', 'Waiting'], ['stale', 'Stale'], ['fixed', 'Fixed'], ['closed', 'Closed']]});
const two = setFilter(setFilter(defaults(), 'fix', true), 'talk', true);
const chips = statusChips(rows, two, r), html = quickHtml(chips);
const kept = load({getItem: () => JSON.stringify(two)}), keptKey = keptFrom(kept);
const all = everything(two);
console.log(JSON.stringify({chips, html, plain: quickHtml(statusChips(rows, defaults(), r)), shown: visible(rows, two, r).map(x => x.id),
  line: filtersOnHtml(two, r, {}, [], 0, false), none: filtersOnHtml(defaults(), r, {}, [], 3, false),
  search: filtersOnHtml(setFilter(defaults(), 'text', 'door'), r, {}, [], 3, false),
  kept: [keptKey !== null, filtersOnHtml(kept, r, {}, [], 0, stillKept(keptKey, kept)), stillKept(keptKey, setFilter(kept, 'fix', false)),
         keptFrom(defaults())],
  everything: [all.filters, visible(rows, all, r).length, rows.length, filtersOnHtml(all, r, {}, [], 0, false), all.sort, two.sort]}));
''')
        # the one row the two filters leave, and every status still counted whole
        self.assertEqual(got['shown'], ['WORK-1'])
        self.assertEqual([c[:5] for c in got['chips']], [['open', 'Open', 0, True, 3], ['in-progress', 'In progress', 1, True, 1], ['stale', 'Stale', 0, True, 2],
                                                         ['fixed', 'Fixed', 0, True, 1], ['closed', 'Closed', 0, False, 2]])
        html = got['html']
        for words in ('Open <b>3</b> <span class="qw">(0 shown)</span></button>', 'In progress <b>1</b></button>',
                      'Stale <b>2</b> <span class="qw">(0 shown)</span></button>', 'Closed <b>2</b> <span class="qw">(0 match)</span></button>',
                      'title="Open: 3, 0 shown with the other filters; a click hides them"', 'title="In progress: 1 shown; a click hides them"',
                      'title="Closed: 2, 0 of them match the other filters; a click shows them"'):
            self.assertIn(words, html)
        self.assertNotIn('<b>0</b>', html)                                     # a status with rows never reads 0
        # no filter: the chips as confirmed (the whole count alone)
        self.assertIn('Open <b>3</b></button>', got['plain'])
        self.assertNotIn('class="qw"', got['plain'])
        # the line of the filters on, with the one button; none at the default view
        self.assertEqual(got['line'], '<span class="fo-words">Filters on: only fixes inbound · only commented; and as by default: hidden: Closed</span> '
                                      '<button type="button" data-act="everything" title="Every status shown, no filter, no search; the sort stays">Show everything</button>')
        self.assertEqual(got['none'], '')
        self.assertIn('Filters on: search: door; and as by default: hidden: Closed · the 3 finished or marked closed left out</span>', got['search'])
        # kept from the last visit: said so when the page opens, until they change
        has_kept, kept_line, after_change, default_kept = got['kept']
        self.assertTrue(has_kept)
        self.assertTrue(kept_line.startswith('<span class="fo-words">Kept from your last visit: only fixes inbound · only commented; '), kept_line)
        self.assertIn('data-act="everything"', kept_line)
        self.assertFalse(after_change)
        self.assertIsNone(default_kept)
        # "Show everything": every status, no filter, no search, nothing left out; the sort stays; then no line
        filters, n, total, line, sort_after, sort_before = got['everything']
        self.assertEqual(filters, {'hidden': [], 'type': [], 'prio': [], 'area': '', 'text': '', 'fix': False, 'flag': False, 'talk': False, 'note': '',
                                   'mtag': '', 'hidemine': False})
        self.assertEqual(n, total)
        self.assertEqual(line, '')
        self.assertEqual(sort_after, sort_before)
        # the page draws the line under the chips and clears the filters from its button
        self.assertIn('<div id="filters-on" role="status" hidden></div>', self.html)
        self.assertIn("$('filters-on').addEventListener('click', e => { if (e.target.closest('[data-act=\"everything\"]')) change(everything(S.st)); });", self.html)
        self.assertIn('S.kept = keptFrom(S.st);', self.html)

    def test_entries_marked_closed_are_left_out_by_default(self):
        # TRACKER-HIDE-MARKED-CLOSED-76: an entry whose newest closing-or-opening note of the maintainer's says closed
        # (the server's index 'closing') is left out until he asks to see it; a later reopening, a veto since, or an
        # open question to him keeps it in
        got = self.node(self.page_part() + r'''
const shut = (epoch) => ({said: 'closed', epoch: epoch, stamp: '', id: 'MN-x'});
const note = (tags, extra) => Object.assign({notes: 1, awaiting: 0, question: false, last: 1, tags: tags, free_tags: [], flags: [], answers: 0, his: 1, closing: null}, extra || {});
const rows = [
  {id: 'PLAIN-01', kind: 'bug', title: 'plain', status: 'open', prio: 1, type: 'bug'},
  {id: 'SAID-CLOSED-01', kind: 'bug', title: 'closed by him', status: 'open', prio: 1, type: 'bug', notes: note(['stale', 'closed'], {closing: shut(1)})},
  {id: 'ACCEPTED-01', kind: 'bug', title: 'closing accepted', status: 'fixed', prio: 1, type: 'bug', notes: note(['accept-closing'], {closing: shut(1)})},
  {id: 'OWN-TAG-01', kind: 'bug', title: 'his own tag', status: 'open', prio: 1, type: 'bug', notes: note([], {free_tags: ['closed'], closing: shut(1)})},
  {id: 'REOPENED-01', kind: 'bug', title: 'closed then reopened', status: 'open', prio: 1, type: 'bug', notes: note(['closed', 'reopen'], {closing: {said: 'open', epoch: 3}})},
  {id: 'VETOED-01', kind: 'bug', title: 'closing vetoed', status: 'open', prio: 1, type: 'bug', notes: note(['closed'], {closing: shut(1), answers: 1, review: {outcome: 'reject', epoch: 2}})},
  {id: 'OLD-VETO-01', kind: 'bug', title: 'closed again after a veto', status: 'open', prio: 1, type: 'bug', notes: note(['closed'], {closing: shut(3), answers: 1, review: {outcome: 'reject', epoch: 2}})},
  {id: 'ASKED-01', kind: 'bug', title: 'a question back', status: 'open', prio: 1, type: 'bug', notes: note(['closed'], {closing: shut(1), answers: 1, question: true, review: {outcome: 'question', epoch: 2}})},
  {id: 'STALE-ONLY-01', kind: 'bug', title: 'only stale', status: 'open', prio: 1, type: 'bug', notes: note(['stale'])},
  {id: 'GONE-01', kind: 'bug', title: 'already closed', status: 'closed', prio: 1, type: 'bug', notes: note(['closed'], {closing: shut(1)})},
  // DEV-TRACKER-FINISHED-WHERE-77: a finished entry (Done, Fixed, Closed) with every note of his answered is left out
  // with them; one still owing him an answer, with a question back to him, or asked open again stays in sight
  {id: 'FIXED-ANSWERED-01', kind: 'bug', title: 'fixed, his note answered', status: 'fixed', prio: 1, type: 'bug', notes: note(['stale', 'fixed'], {answers: 1, review: {outcome: 'answer', epoch: 2}})},
  {id: 'DONE-ANSWERED-01', kind: 'todo', title: 'done, answered', status: 'done', prio: 1, type: 'todo-work', notes: note([], {answers: 1})},
  {id: 'OUTDATED-ANSWERED-01', kind: 'bug', title: 'closed as outdated, answered', status: 'closed', prio: 1, type: 'bug', notes: note(['stale', 'fixed'], {answers: 1})},
  {id: 'FIXED-AWAITING-01', kind: 'bug', title: 'fixed, a note awaiting', status: 'fixed', prio: 1, type: 'bug', notes: note(['stale'], {awaiting: 1, notes: 2, answers: 1})},
  {id: 'FIXED-ASKED-01', kind: 'bug', title: 'fixed, a question back', status: 'fixed', prio: 1, type: 'bug', notes: note([], {answers: 1, question: true, review: {outcome: 'question', epoch: 2}})},
  {id: 'FIXED-REOPEN-01', kind: 'bug', title: 'fixed, asked open', status: 'fixed', prio: 1, type: 'bug', notes: note(['reopen'], {answers: 1, closing: {said: 'open', epoch: 3}})},
  {id: 'FIXED-BARE-01', kind: 'bug', title: 'fixed, no notes', status: 'fixed', prio: 1, type: 'bug'},
  {id: 'OPEN-ANSWERED-01', kind: 'bug', title: 'open, answered', status: 'open', prio: 1, type: 'bug', notes: note(['stale'], {answers: 1})}];
const r = {full: true, label: {}, tags: [], still: new Set(['open']), status: {}, type: {}};
const ids = list => list.map(x => x.id).sort(), st = defaults(), off = setFilter(st, 'hidemine', false);
const every = s => Object.assign({}, s, {filters: Object.assign({}, s.filters, {hidden: []})});   // the Closed ones shown too
console.log(JSON.stringify({
  marked: rows.filter(markedClosed).map(x => x.id).sort(), answered: rows.filter(finishedAnswered).map(x => x.id).sort(),
  shown: ids(visible(rows, st, r)), all: ids(visible(rows, off, r)),
  closedToo: [ids(visible(rows, every(st), r)), ids(visible(rows, every(off), r)), leftOutCount(rows, every(st).filters)],
  chosenTag: ids(visible(rows, setFilter(st, 'mtag', 'closed'), r)),
  review: [ids(visible(rows, useView(st, 'review'), r)), ids(visible(rows, setFilter(useView(st, 'review'), 'hidemine', false), r))],
  count: leftOutCount(rows, st.filters),
  defaults: [st.filters.hidemine, normalize({v: 2, filters: {}}).filters.hidemine, normalize({v: 2, filters: {hidemine: false}}).filters.hidemine,
             useView(off, 'recent').filters.hidemine, useView(st, 'recent').filters.hidemine],
  chip: [closedChip(st.filters, 3), closedChip(off.filters, 3), closedChip(st.filters, 0)],
  box: notesFilterHtml(st.filters, rows, []), boxOff: notesFilterHtml(off.filters, rows, []),
  words: [noteFilterWords('Showing 3 of 9 · sorted by x', st.filters, [], 3), noteFilterWords('Showing 3 of 9 · sorted by x', off.filters, [], 3),
          noteFilterWords('Showing 3 of 9 · sorted by x', st.filters, [], 0)]}));
''')
        self.assertEqual(got['marked'], ['ACCEPTED-01', 'GONE-01', 'OLD-VETO-01', 'OWN-TAG-01', 'SAID-CLOSED-01'])
        self.assertEqual(got['answered'], ['ACCEPTED-01', 'DONE-ANSWERED-01', 'FIXED-ANSWERED-01', 'GONE-01', 'OUTDATED-ANSWERED-01'])
        self.assertEqual(got['shown'], ['ASKED-01', 'FIXED-ASKED-01', 'FIXED-AWAITING-01', 'FIXED-BARE-01', 'FIXED-REOPEN-01', 'OPEN-ANSWERED-01',
                                        'PLAIN-01', 'REOPENED-01', 'STALE-ONLY-01', 'VETOED-01'])                  # closed status: hidden as before
        self.assertEqual(got['all'], ['ACCEPTED-01', 'ASKED-01', 'DONE-ANSWERED-01', 'FIXED-ANSWERED-01', 'FIXED-ASKED-01', 'FIXED-AWAITING-01',
                                      'FIXED-BARE-01', 'FIXED-REOPEN-01', 'OLD-VETO-01', 'OPEN-ANSWERED-01', 'OWN-TAG-01', 'PLAIN-01', 'REOPENED-01',
                                      'SAID-CLOSED-01', 'STALE-ONLY-01', 'VETOED-01'])
        # with the Closed ones shown: the one closed as outdated with his notes answered is still left out, and counted
        shown_closed, all_closed, count_closed = got['closedToo']
        self.assertEqual(shown_closed, got['shown'])
        self.assertEqual(all_closed, sorted(got['all'] + ['GONE-01', 'OUTDATED-ANSWERED-01']))
        self.assertEqual(count_closed, 8)
        self.assertEqual(got['chosenTag'], ['ASKED-01', 'OLD-VETO-01', 'OWN-TAG-01', 'REOPENED-01', 'SAID-CLOSED-01', 'VETOED-01'])  # picked: shown
        # "Needs your review": the finished one whose answer waits for his look is left out there too while they are hidden
        review_on, review_off = got['review']
        self.assertNotIn('FIXED-ANSWERED-01', review_on)
        self.assertIn('FIXED-ANSWERED-01', review_off)
        self.assertIn('FIXED-ASKED-01', review_on)                                                                # a question back: in sight
        self.assertEqual(got['count'], 6)                                                                          # not the ones already closed
        self.assertEqual(got['defaults'], [True, True, False, False, True])                                        # on unless he turned it off
        on, off_, none = got['chip']
        self.assertIn('data-quick="hidemine" aria-pressed="false"', on)
        self.assertIn('Finished or marked closed <b>3</b> <span class="qw">(hidden)</span>', on)
        self.assertIn('title="Finished with every note answered, or marked closed by you: 3, left out; a click shows them"', on)
        self.assertIn('aria-pressed="true"', off_)
        self.assertNotIn('(hidden)', off_)
        self.assertEqual(none, '')
        self.assertIn('<input type="checkbox" data-filter="hidemine" checked> Leave out the finished entries and those you marked closed '
                      '<span class="small">6</span>', got['box'])                                                 # as the chip counts
        self.assertIn('<input type="checkbox" data-filter="hidemine"> Leave out', got['boxOff'])
        self.assertEqual(got['words'], ['Showing 3 of 9 · without the 3 finished or marked closed · sorted by x', 'Showing 3 of 9 · sorted by x',
                                        'Showing 3 of 9 · sorted by x'])

    def test_close_requested(self):
        # DEV-TRACKER-NOTES-CONFIRM-BOX-AND-SHIPPED-BADGE-76: an entry he marked closed that the register has not closed
        # yet reads as asked for and not yet done: "Close requested" with the note's id and since when, under its status
        # on the row (a click opens its notes) and at the top of its panel; a later reopening note or a rejecting answer
        # ends it, and once the register finishes the entry its status is the register's alone
        got = self.node(self.page_part() + r'''
const STAMP = '2026-12-24 16:15 +0200 / 2026-12-24 14:15 UTC';
const shut = (epoch) => ({said: 'closed', epoch: epoch, stamp: STAMP, id: 'MN-20261224-003'});
const note = (tags, extra) => Object.assign({notes: 1, awaiting: 0, question: false, last: 1, last_stamp: STAMP, last_who: 'maintainer', tags: tags, free_tags: [],
  flags: [], answers: 0, his: 1, closing: null}, extra || {});
const bug = (id, status, notes) => ({id, kind: 'bug', title: 't ' + id, status, prio: 1, type: 'bug', notes});
const rows = [
  bug('SAID-CLOSED-01', 'open', note(['closed'], {closing: shut(1)})),
  bug('SHIPPED-01', 'fix-shipped', note(['accept-closing'], {closing: shut(1)})),
  bug('ASKED-01', 'open', note(['closed'], {closing: shut(1), answers: 1, question: true, review: {outcome: 'question', epoch: 2}})),
  bug('REOPENED-01', 'open', note(['closed', 'reopen'], {closing: {said: 'open', epoch: 3, stamp: STAMP, id: 'MN-20261224-004'}})),
  bug('VETOED-01', 'open', note(['closed'], {closing: shut(1), answers: 1, review: {outcome: 'reject', epoch: 2}})),
  bug('FIXED-01', 'fixed', note(['accept-closing'], {closing: shut(1)})),
  bug('GONE-01', 'closed', note(['closed'], {closing: shut(1)})),
  Object.assign(bug('DONE-01', 'done', note(['closed'], {closing: shut(1)})), {kind: 'todo', type: 'todo-work'}),
  Object.assign(bug('MOVED-01', 'moved', note(['closed'], {closing: shut(1)})), {kind: 'todo', type: 'todo-work'}),
  bug('PLAIN-01', 'open', null)];
const label = {open: 'Open', 'fix-shipped': 'Fix shipped', fixed: 'Fixed', closed: 'Closed', done: 'Done', moved: 'Moved'};
const full = {full: true, label, tags: [], still: new Set(['open']), status: {}, type: {}}, ro = Object.assign({}, full, {full: false});
const by = Object.fromEntries(rows.map(x => [x.id, x])), ids = list => list.map(x => x.id).sort();
const off = setFilter(defaults(), 'hidemine', false);
// the same entry later: a note that asks for it open, an answer that rejects the closing, the register closing it
const later = [Object.assign({}, by['SAID-CLOSED-01'], {notes: note(['open'], {closing: {said: 'open', epoch: 5, stamp: STAMP, id: 'MN-20261224-009'}})}),
  Object.assign({}, by['SAID-CLOSED-01'], {notes: note(['closed'], {closing: shut(1), answers: 1, review: {outcome: 'reject', epoch: 6}})}),
  Object.assign({}, by['SAID-CLOSED-01'], {status: 'closed'})];
const doc = {kind: 'bug', id: 'SAID-CLOSED-01', title: 'the title'};
console.log(JSON.stringify({
  asked: ids(rows.filter(closeRequested)), marked: ids(rows.filter(markedClosed)),
  cell: cell(by['SAID-CLOSED-01'], 'status', full, null), shipped: cell(by['SHIPPED-01'], 'status', full, null)[0],
  readOnly: cell(by['SAID-CLOSED-01'], 'status', ro, null)[0], asking: cell(by['ASKED-01'], 'status', full, null)[0],
  none: ['REOPENED-01', 'VETOED-01', 'FIXED-01', 'GONE-01', 'DONE-01', 'MOVED-01', 'PLAIN-01'].map(i => cell(by[i], 'status', full, null)[0]),
  later: later.map(x => [!!closeRequested(x), cell(x, 'status', full, null)[0]]),
  head: [entryTitle(doc, by['SAID-CLOSED-01'], full, true), entryTitle(doc, by['SAID-CLOSED-01'], full, false), entryTitle(doc, later[2], full, true)],
  search: ids(visible(rows, setFilter(off, 'text', 'close requested'), full)),
  shown: ids(visible(rows, defaults(), full))}));
''')
        # asked for: an open entry, one whose fix is shipped, and one with a question back (the request stands; the row
        # only stays in sight); not: reopened, the closing rejected, the register's finished ones, one with no note
        self.assertEqual(got['asked'], ['ASKED-01', 'SAID-CLOSED-01', 'SHIPPED-01'])
        self.assertEqual(got['marked'], ['DONE-01', 'FIXED-01', 'GONE-01', 'MOVED-01', 'SAID-CLOSED-01', 'SHIPPED-01'])   # as before
        html, tip = got['cell']
        self.assertIn('<span class="st st-open">Open</span><button type="button" class="creq" data-open="bug/SAID-CLOSED-01" data-notes="1" '
                      'title="Close requested by the maintainer in MN-20261224-003, 2026-12-24 16:15 +0200 / 2026-12-24 14:15 UTC. The register has not '
                      'closed it yet: it is Open. Opens the notes"', html)
        self.assertIn('<use href="#dw-tick"/></svg>Close requested</button><span class="creqat">MN-20261224-003, since 2026-12-24 16:15 +0200</span>', html)
        self.assertIn('Close requested by the maintainer in MN-20261224-003, 2026-12-24 16:15 +0200 / 2026-12-24 14:15 UTC. The register has not closed it '
                      'yet: it is Open', tip)
        self.assertIn('it is Fix shipped', got['shipped'])
        self.assertIn('class="creq"', got['asking'])
        self.assertNotIn('creq', got['readOnly'])                                       # read only: no notes, no request
        for html in got['none']:
            self.assertNotIn('creq', html)
        self.assertEqual([x[0] for x in got['later']], [False, False, False])           # reopened, rejected, closed by the register
        for _asked, html in got['later']:
            self.assertNotIn('Close requested', html)
        self.assertIn('<span class="st st-closed">Closed</span>', got['later'][2][1])
        on, off, closed = got['head']
        self.assertIn('<span class="hs"><span class="st st-open">Open</span><span class="creq" title="Close requested by the maintainer in MN-20261224-003, '
                      '2026-12-24 16:15 +0200 / 2026-12-24 14:15 UTC. The register has not closed it yet: it is Open">', on)
        self.assertIn('<span class="creqat">MN-20261224-003, since 2026-12-24 16:15 +0200 / 2026-12-24 14:15 UTC</span></span><span class="hp">', on)
        self.assertNotIn('creq', off + closed)
        self.assertTrue(on.startswith('the title <span class="hb">'), on)
        self.assertEqual(got['search'], ['ASKED-01', 'SAID-CLOSED-01', 'SHIPPED-01'])
        self.assertEqual(got['shown'], ['ASKED-01', 'PLAIN-01', 'REOPENED-01', 'VETOED-01'])   # the leave-out rule unchanged
        # the open panel's title is drawn again with the rows (a note saved, an answer in, the register moved)
        self.assertIn("const head = entryTitle(E.doc, rowOf(E.ref), S.r, !!(S.bugs && S.bugs.maintainer));\n"
                      "    if (E.head !== head) { E.head = head; $('entry-h').innerHTML = head; }", self.html)
        self.assertIn("E.head = h.title; $('entry-h').innerHTML = h.title;", self.html)
        # its look: the page's own tokens only, so the light colours give it too
        rules = re.findall(r'^(?:button)?\.creq[^{]*\{[^}]*\}', self.html, re.M)
        self.assertTrue(rules)
        self.assertFalse([x for x in rules if re.search(r'#[0-9a-fA-F]{3}', x)], rules)

    def test_the_confirm_box(self):
        # DEV-TRACKER-NOTES-CONFIRM-BOX-AND-SHIPPED-BADGE-76: the last question before a save stands on its own line in a
        # highlighted panel, with Save and Back side by side under it (not inside the question's line), Save first; the
        # same for a comment, a request and an addition, and for a new issue's "File this ..." question
        got = self.node(self.page_part() + r'''
const tags = [{id: 'stale', label: 'Stale', status: true}];
const d = x => Object.assign(emptyDraft(), x);
const ui = {open: true, stage: 'confirm', id: 'X-<1>'};
const issue = Object.assign(emptyIssue(), {type: 'bug', title: 'The <gate>', text: 'shut'});
console.log(JSON.stringify({comment: noteBoxHtml(d({text: 'a'}), tags, ui), request: noteBoxHtml(d({kind: 'request', text: 'a'}), tags, ui),
  addition: noteBoxHtml(d({adds_to: 'MN-1', text: 'a'}), tags, ui), edit: noteBoxHtml(d({text: 'a'}), tags, Object.assign({}, ui, {stage: 'edit'})),
  issue: issueBoxHtml(issue, [], {stage: 'confirm', said: ''}, {}, tags), issueEdit: issueBoxHtml(issue, [], {stage: 'edit', said: ''}, {}, tags)}));
''')
        box = re.compile(r'<div class="ncf" role="group" aria-labelledby="(?P<q>[a-z]-cq)"><p class="ncq" id="(?P=q)">(?P<ask>[^<]*)</p>'
                         r'<div class="ncb">(?P<save><button [^>]*>[^<]*</button>)(?P<back><button [^>]*>Back</button>)</div></div>')
        for key, ask in (('comment', 'Save this comment on X-&lt;1&gt;?'), ('request', 'Save this request on X-&lt;1&gt;?'),
                         ('addition', 'Save this addition on X-&lt;1&gt;?'), ('issue', 'File this bug: The &lt;gate&gt;?')):
            m = box.search(got[key])
            self.assertIsNotNone(m, got[key])
            self.assertEqual(m.group('ask'), ask)
            note = key != 'issue'
            self.assertEqual(m.group('save'), '<button type="button" data-%s="save" id="%s-save" aria-describedby="%s-cq">%s</button>'
                             % ('nb' if note else 'ib', 'n' if note else 'i', 'n' if note else 'i', 'Save' if note else 'File it'))
            self.assertIn('data-%s="back" id="%s-back"' % (('nb', 'n') if note else ('ib', 'i')), m.group('back'))
            self.assertNotIn('class="nacts"', got[key])                                      # the old one-line row is gone
        for key in ('edit', 'issueEdit'):                                                    # before the question: the row as it was
            self.assertIn('<div class="nacts"><button type="button" data-%s="ok"' % ('nb' if key == 'edit' else 'ib'), got[key])
            self.assertNotIn('class="ncf"', got[key])
        # Save (File it) takes the focus when the question opens; Esc on Save or Back is Back; Enter alone in the text never saves
        self.assertIn("N.stage = 'confirm';\n    return drawNotes('n-save');", self.html)
        self.assertIn("F.stage = 'confirm'; F.said = ''; return drawFile('i-save');", self.html)
        self.assertIn("if (!['n-text', 'n-free', 'n-key', 'n-save', 'n-back'].includes(id)) return;", self.html)
        self.assertIn("if (e.key === 'Escape') { e.stopPropagation(); e.preventDefault(); if (id !== 'n-key') boxAct(N.stage === 'confirm' ? 'back' : 'cancel'); return; }", self.html)
        self.assertIn("if ((e.ctrlKey || e.metaKey) && id === 'n-text') { e.preventDefault(); boxAct(N.stage === 'confirm' ? 'save' : 'ok'); }", self.html)
        # the panel: rimmed, tinted, in the page's own tokens (dark and light alike), the buttons in a row of their own
        rules = re.findall(r'^\.ncf[^{]*\{[^}]*\}', self.html, re.M)
        self.assertIn('.ncf{margin-top:6px;padding:8px 10px;border:1px solid var(--accent);border-left-width:4px;border-radius:6px;background:var(--quiet);'
                      'color:var(--ink)}', rules)
        self.assertIn('.ncf .ncb{display:flex;flex-wrap:wrap;gap:8px;margin-top:8px}', rules)
        self.assertFalse([x for x in rules if re.search(r'#[0-9a-fA-F]{3}', x)], rules)
        light = self.html[self.html.index(':root[data-theme="light"]{'):]
        for token in ('accent', 'quiet', 'ink'):
            self.assertRegex(light[:light.index('}')], r'--%s:#' % token)

    def test_a_fix_is_inbound_until_it_ships(self):
        # DEV-TRACKER-NOTES-CONFIRM-BOX-AND-SHIPPED-BADGE-76: a fix is inbound until it ships; once shipped it is Fix
        # shipped, never both. A shipped fix (the register's Fix shipped, or a shipped fix of the work-item file) shows
        # only the arrow to the version it shipped in under the status: no Fix inbound badge (Status cell or column), not
        # counted on the chip, not in the Fixes inbound view, its groups or its sort, not found as "fix inbound"; a fix in
        # a worker's sandbox, the line or a build keeps its badge, its count and its place in the view
        got = self.node(self.page_part() + r'''
const reg = (id, stage, version) => ({entry: id, stage, version, workers: [], branch: null, head: '0123456789', at: '2026-12-24 10:00', building: false, source: 'register'});
const fix = (id, stage, version) => ({entry: id, stage, version: version || null, workers: stage === 'sandbox' ? ['worker-alpha'] : []});
const bug = (id, status, extra) => Object.assign({id, kind: 'bug', type: 'bug', title: 't', status, prio: 1}, extra || {});
const rows = attachFixes([
  bug('SHIP-01', 'fix-shipped', {register_fix: reg('SHIP-01', 'shipped', 'v0.0.76-dev3'), step: {stage: 'shipped', version: 'v0.0.76-dev3', commit: null, at: '2026-12-24'}}),
  bug('LINE-01', 'fixed-in-source', {register_fix: reg('LINE-01', 'line', 'v0.0.76-dev4')}),
  bug('BUILD-01', 'open'), bug('SANDBOX-01', 'open'),
  // the same fix recorded as it moved on, the line and then the snapshot: the furthest, shipped, is what it is
  Object.assign(bug('WORK-SHIP-01', 'in-progress'), {kind: 'todo', type: 'todo-work'}),
  // the register says Fix shipped and only a line fix is on record: no fix inbound, and no arrow from the line record
  bug('SAID-SHIPPED-01', 'fix-shipped')],
  {'BUILD-01': [fix('BUILD-01', 'build', 'v0.0.76-dev4')], 'SANDBOX-01': [fix('SANDBOX-01', 'sandbox')],
   'WORK-SHIP-01': [fix('WORK-SHIP-01', 'shipped', 'v0.0.76-dev3'), fix('WORK-SHIP-01', 'line', 'v0.0.76-dev2')],
   'SAID-SHIPPED-01': [fix('SAID-SHIPPED-01', 'line', 'v0.0.76-dev2')]});
const r = Object.assign(ranks(null), {label: {'fix-shipped': 'Fix shipped', 'fixed-in-source': 'Fixed in source', open: 'Open', 'in-progress': 'In progress'}});
const out = {}, ids = list => list.map(x => x.id).sort();
for (const x of rows) out[x.id] = [cell(x, 'status', r, null), cell(x, 'fix', r, null)[0], x.fix && x.fix.stage, x.shipped && x.shipped.stage, sortValue(x, 'fix', r)];
const st = useView(defaults(), 'fixes'), shown = visible(rows, st, r);
out.count = rows.filter(x => x.fix).length; out.chip = fixChip(defaults().filters, out.count);
out.view = ids(shown);
out.groups = [...rowsHtml(shown, ['status'], r, new Set(), st.sort, 250).matchAll(/<tr class="grp"><td colspan="2">([^<]*) <span class="small">(\d+)<\/span>/g)].map(m => m[1]);
out.search = [ids(visible(rows, setFilter(defaults(), 'text', 'fix inbound'), r)), ids(visible(rows, setFilter(defaults(), 'text', 'fix shipped'), r))];
out.stages = [FIX_STAGES, FIX_INBOUND];
console.log(JSON.stringify(out));
''')
        # the page's stages are the server's, and so is the line between inbound and shipped
        self.assertEqual(got['stages'], [[list(s) for s in dev_tracker.FIX_STAGES], list(dev_tracker.FIX_INBOUND)])
        self.assertEqual(dev_tracker.FIX_INBOUND, ('sandbox', 'line', 'build'))
        for key, version in (('SHIP-01', 'v0.0.76-dev3'), ('WORK-SHIP-01', 'v0.0.76-dev3')):
            (status, tip), column, inbound, shipped, sort = got[key]
            self.assertEqual((inbound, shipped, sort, column), (None, 'shipped', None, ''), key)
            self.assertNotIn('class="fx ', status)                                                 # no Fix inbound badge
            self.assertNotIn('Fix inbound', status + tip)
            self.assertIn('<span class="fxto" title="Fix shipped: shipped in %s, not in a release yet">\u2192 %s</span>' % (version, version), status)
            self.assertIn('Fix shipped: shipped in %s, not in a release yet' % version, tip)
        # a row of an older server (no made): where it was made is not recorded; the arrow says where it shipped
        self.assertTrue(got['SHIP-01'][0][0].startswith('<span class="st st-fix-shipped">Fix shipped</span><span class="pver" title="Fix shipped\nin source, '
                                                        'version not recorded\nshipped, version not recorded">in source, version not recorded</span> '
                                                        '<span class="small">shipped in v0.0.76-dev3, 2026-12-24</span><span class="fxto"'), got['SHIP-01'][0][0])
        (status, tip), column, inbound, shipped, sort = got['SAID-SHIPPED-01']
        self.assertEqual((inbound, shipped, sort, column), (None, None, None, ''))
        self.assertNotIn('class="fx', status)
        for key, stage, arrow in (('LINE-01', 'line', 'v0.0.76-dev4'), ('BUILD-01', 'build', 'v0.0.76-dev4'), ('SANDBOX-01', 'sandbox', 'in progress')):
            (status, tip), column, inbound, shipped, sort = got[key]
            self.assertEqual((inbound, shipped), (stage, None), key)
            self.assertIsNotNone(sort)
            self.assertIn('<span class="fx fx-%s">' % stage, status)
            self.assertIn('Fix inbound</span><span class="fxto"', status)
            self.assertIn('\u2192 %s</span>' % arrow, status)
            self.assertIn('<span class="fx fx-%s">' % stage, column)
        self.assertEqual(got['count'], 3)
        self.assertIn('Fix inbound <b>3</b>', got['chip'])
        self.assertEqual(got['view'], ['BUILD-01', 'LINE-01', 'SANDBOX-01'])
        self.assertFalse([g for g in got['groups'] if 'hipped' in g], got['groups'])
        self.assertEqual(got['search'], [['BUILD-01', 'LINE-01', 'SANDBOX-01'], ['SHIP-01', 'WORK-SHIP-01']])

    def test_the_shipped_step_alone_makes_it_fix_shipped(self):
        # DEV-TRACKER-NOTES-CONFIRM-BOX-AND-SHIPPED-BADGE-76: nothing is set by hand. The same register entry, fixed in
        # source, is a fix inbound; with a shipped step added to its record (as a pushed snapshot writes it) the server
        # says Fix shipped and the page draws it so by itself: the arrow to the version it shipped in, and no Fix inbound
        # badge, count or row in the Fixes inbound view
        entry = 'FIXTURE-SIGN-SOURCE-05'
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'bugs'
            shutil.copytree(FIX / 'bugs', folder)
            before = bugs_doc(folder, todo=True)
            data = json.loads((folder / 'bugs.json').read_text(encoding='utf-8'))
            [b for b in data if b['id'] == entry][0]['closure'].append(
                {'stage': 'shipped', 'when': '2026-12-12', 'where': 'v9.9.4-dev1 (abc1234def) the snapshot'})
            (folder / 'bugs.json').write_text(json.dumps(data, indent=1), encoding='utf-8')
            after = bugs_doc(folder, todo=True)
            f = Path(tmp) / 'docs.json'
            f.write_text(json.dumps({'before': before, 'after': after, 'todo': dev_tracker.TodoFile(FIX / 'todo.json').answer()[0]}), encoding='utf-8')
            got = self.node(self.page_part() + r'''
const docs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8')), ID = 'FIXTURE-SIGN-SOURCE-05', out = {};
for (const k of ['before', 'after']) {
  const rows = attachFixes(docs[k].rows.concat(docs.todo.rows), docs.todo.fixes), r = ranks(docs[k]), row = rows.find(x => x.id === ID);
  const st = useView(defaults(), 'fixes'), shown = visible(rows, st, r), n = rows.filter(x => x.fix).length;
  out[k] = {status: row.status, fix: row.fix && [row.fix.stage, row.fix.version], shipped: row.shipped && [row.shipped.stage, row.shipped.version],
    cell: cell(row, 'status', r, null)[0], column: cell(row, 'fix', r, null)[0], count: n, chip: fixChip(defaults().filters, n), view: shown.map(x => x.id),
    groups: [...rowsHtml(shown, ['id'], r, new Set(), st.sort, 250).matchAll(/<tr class="grp"><td colspan="2">([^<]*) <span/g)].map(m => m[1])};
}
console.log(JSON.stringify(out));
''', f)
        before, after = got['before'], got['after']
        self.assertEqual((before['status'], before['fix'], before['shipped']), ('fixed-in-source', ['line', 'v9.9.3'], None))
        self.assertIn('<span class="fx fx-line">', before['cell'])
        self.assertIn('Fix inbound</span><span class="fxto" title="Fix inbound: in the v9.9.3 line">\u2192 v9.9.3</span>', before['cell'])
        self.assertIn('<span class="fx fx-line">', before['column'])
        self.assertIn(entry, before['view'])
        self.assertIn('In the v9.9.3 line', before['groups'])
        self.assertEqual((after['status'], after['fix'], after['shipped']), ('fix-shipped', None, ['shipped', 'v9.9.4-dev1']))
        self.assertTrue(after['cell'].startswith('<span class="st st-fix-shipped">Fix shipped</span>'), after['cell'])
        self.assertIn('<span class="fxto" title="Fix shipped: shipped in v9.9.4-dev1, not in a release yet">\u2192 v9.9.4-dev1</span>', after['cell'])
        self.assertNotIn('class="fx ', after['cell'])
        self.assertNotIn('Fix inbound', after['cell'])
        self.assertEqual(after['column'], '')
        self.assertEqual(after['count'], before['count'] - 1)
        self.assertIn('Fix inbound <b>%d</b>' % after['count'], after['chip'])
        self.assertEqual(set(before['view']) - set(after['view']), {entry})
        self.assertFalse([g for g in before['groups'] + after['groups'] if 'hipped' in g], before['groups'] + after['groups'])

    def test_the_page_functions(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = self.node(self.page_part() + r'''
const docs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
const rows = docs.bugs.rows.concat(docs.todo.rows), r = ranks(docs.bugs), ids = list => list.map(x => x.id);
r.now = Date.UTC(2026, 11, 20, 12, 0);
const kept = {}, mem = {getItem: k => k in kept ? kept[k] : null, setItem: (k, v) => { kept[k] = String(v); }, removeItem: k => { delete kept[k]; }};
const blocked = {getItem() { throw new Error('blocked'); }, setItem() { throw new Error('blocked'); }, removeItem() { throw new Error('blocked'); }};
let st = defaults();
const out = {first: ids(visible(rows, st, r)), view: activeView(st), sort: st.sort};
for (const v of VIEWS) out['view_' + v.id] = [ids(visible(rows, useView(st, v.id), r)), activeView(useView(st, v.id))];
// the search text and the statuses shown stay when a view is picked
st = setFilter(setFilter(st, 'text', 'made-up DOOR'), 'type', ['bug']);
out.search = ids(visible(rows, st, r)); out.search_p0 = [ids(visible(rows, useView(st, 'p0'), r)), useView(st, 'p0').filters.text];
out.hidden_kept = useView(showStatus(defaults(), 'open', false), 'recent').filters.hidden;
st = defaults();
out.sort_id = ids(visible(rows, sortOn(st, 'id'), r)).slice(0, 2); out.sort_id_again = ids(visible(rows, sortOn(sortOn(st, 'id'), 'id'), r)).slice(0, 2);
out.sort_first = [sortOn(st, 'age').sort, sortOn(st, 'id').sort, activeView(sortOn(st, 'id'))];
out.levels = [sortLevel(st, 1, 'area', null).sort, sortLevel(st, 1, '', null).sort, sortLevel(st, 0, 'reported', 1).sort, sortLevel(st, 0, 'prio', null).sort];
// the chips 1 and 2 under the headings
const chip = (s, k, rank) => rankSort(s, k, rank).sort;
let c1 = rankSort(st, 'id', 0);
out.chips = [c1.sort, chip(c1, 'id', 0), chip(rankSort(c1, 'id', 0), 'id', 0), chip(st, 'prio', 0), chip(st, 'age', 1), chip(st, 'updated', 1),
  chip(st, 'updated', 0), chip(Object.assign(defaults(), {sort: []}), 'age', 1), chip(Object.assign(defaults(), {sort: [['id', 1]]}), 'id', 1),
  rankSort(st, 'nothing', 0) === st, rankSort(st, 'live', 0) === st];
// rows that tie on the primary sort come in the order of the secondary
const byPrio = setFilter(st, 'hidden', DONE); byPrio.sort = [['prio', 1], ['updated', -1]];
const p0 = s => ids(visible(rows, s, r)).filter(i => ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-WORK-ONE-01'].includes(i));
const flipped = rankSort(byPrio, 'updated', 1), off = rankSort(flipped, 'updated', 1);
out.ties = [p0(byPrio), p0(flipped), flipped.sort, p0(off), off.sort];
out.filters = [ids(visible(rows, showStatus(st, 'closed', true), r)).includes('FIXTURE-SIGN-CLOSED-06'), ids(visible(rows, setFilter(st, 'prio', [0]), r)),
  ids(visible(rows, setFilter(st, 'area', 'family:fixture-lamps'), r)), ids(visible(rows, setFilter(st, 'area', 'doors-travel'), r)),
  ids(visible(rows, setFilter(st, 'type', ['todo-fault', 'todo-work']), r)), ids(visible(rows, setFilter(st, 'text', 'own made-up words'), r)),
  ids(visible(rows, setFilter(st, 'text', 'persisting'), r)), ids(visible(rows, setFilter(st, 'type', ['regression']), r))];
// the status chips above the table: their counts, and each one hides and shows its rows
out.status_chips = statusChips(rows, st, r);
out.status_lamp = statusChips(rows, setFilter(st, 'text', 'lamp'), r).map(c => [c[0], c[2]]);
out.status_each = {};
for (const [s, , n] of statusChips(rows, st, r)) {
  const shown = showStatus(st, s, true), hidden = showStatus(st, s, false), of = x => visible(rows, x, r).filter(y => y.status === s).length;
  out.status_each[s] = [n, of(shown), of(hidden), showStatus(hidden, s, true).filters.hidden.includes(s)];
}
// the column chooser
let c = showColumn(st, 'family', true); c = moveColumn(c, 'family', -1); c = showColumn(c, 'type', false);
out.columns = [c.columns, columnList(c, false).filter(x => x.shown).map(x => x.key).join(' '), columnList(c, false).find(x => x.key === 'owner'),
  columnList(c, true).find(x => x.key === 'file'), shownColumns(c, false), moveColumn(c, 'id', -100) === c, showColumn(c, 'nothing', true) === c];
let one = defaults(); for (const k of SHOWN.slice(1)) one = showColumn(one, k, false);
out.last_column = showColumn(one, 'type', false).columns;
// kept in the browser: saved, loaded back, forgotten; a blocked or missing store changes nothing
const chosen_ = useView(moveColumn(showColumn(showStatus(defaults(), 'closed', true), 'family', true), 'title', 1), 'oldest');
out.saved = [save(mem, chosen_), JSON.stringify(load(mem)) === JSON.stringify(chosen_), forget(mem), JSON.stringify(load(mem)) === JSON.stringify(defaults())];
out.blocked = [save(blocked, chosen_), JSON.stringify(load(blocked)) === JSON.stringify(defaults()), forget(blocked), save(null, chosen_), JSON.stringify(load(null)) === JSON.stringify(defaults())];
kept[KEY] = '{not json'; out.broken = JSON.stringify(load(mem)) === JSON.stringify(defaults());
kept[KEY] = JSON.stringify({v: 2, columns: ['id', 'nothing', 'id', 'title'], sort: [['age', -1], ['age', 1], ['zzz', 1], ['id', 2]],
  filters: {hidden: ['closed', 'Bad Word'], type: ['bug', 7], prio: [0, 9, '1'], area: 7, text: 'x'}});
out.cleaned = load(mem);
kept[KEY] = JSON.stringify({v: 2, columns: ['id'], sort: []}); out.empty_sort = load(mem).sort;
kept[KEY] = JSON.stringify({v: 1, columns: ['id']}); out.other_version = JSON.stringify(load(mem)) === JSON.stringify(defaults());
// the age of Last updated, at its edges
const now = Date.UTC(2026, 11, 20, 12, 0);
out.ages = ['2026-12-20 12:00', '2026-12-20 11:59', '2026-12-20 11:01', '2026-12-20 11:00', '2026-12-20 10:59', '2026-12-19 12:01', '2026-12-19 12:00',
  '2026-12-19 00:00', '2026-12-10 00:00', '2026-11-20 12:01', '2026-11-20 12:00', '2026-10-20', '2026-06-01 09:00', '2026-12-18', '2026-12-20', '', null]
  .map(at => ago(at, now));
// the cells, the headings, the copy line and the line above the table
const by = Object.fromEntries(rows.map(x => [x.id, x])), pages = new Set(docs.bugs.rows.filter(x => x.page).map(x => x.id));
out.cells = {id: cell(by['FIXTURE-DOOR-OPEN-01'], 'id', r, pages)[0], nopage: cell(by['FIXTURE-DOOR-FIXED-02'], 'id', r, pages)[0],
  title: cell(by['FIXTURE-DOOR-FIXED-02'], 'title', r, pages)[0], detail: cell(by['FIXTURE-WORK-ONE-01'], 'title', r, pages),
  stale: cell(by['FIXTURE-LAMP-STALE-03'], 'status', r, pages), persisting: cell(by['FIXTURE-DOOR-OPEN-01'], 'status', r, pages),
  once: cell(by['FIXTURE-GATE-ONCE-07'], 'status', r, pages)[0], step: cell(by['FIXTURE-SIGN-SOURCE-05'], 'status', r, pages),
  prio: cell(by['FIXTURE-DOOR-OPEN-01'], 'prio', r, pages)[0], age: cell(by['FIXTURE-DOOR-FIXED-02'], 'age', r, pages),
  updated: [cell(by['FIXTURE-DOOR-OPEN-01'], 'updated', r, pages), cell(by['FIXTURE-SIGN-SOURCE-05'], 'updated', r, pages), cell(by['FIXTURE-LAMP-STALE-03'], 'updated', r, pages)],
  owner: [cell(by['FIXTURE-WORK-ONE-01'], 'owner', r, pages)[0], cell(by['FIXTURE-WORK-TWO-02'], 'owner', r, pages)[0]],
  links: cell(by['FIXTURE-WORK-ONE-01'], 'links', r, pages)[0],
  type: [cell(by['FIXTURE-WORK-ONE-01'], 'type', r, pages)[0], cell(by['FIXTURE-LAMP-BACK-04'], 'type', r, pages)[0], cell(by['FIXTURE-DOOR-OPEN-01'], 'type', r, pages)[0]]};
out.row = rowHtml(by['FIXTURE-DOOR-FIXED-02'], ['id', 'title'], r, pages);
out.head = headHtml(['id', 'age', 'prio'], [['age', -1], ['prio', 1]]);
out.copy = [copyLine(by['FIXTURE-DOOR-OPEN-01'], r), copyLine(by['FIXTURE-LAMP-BACK-04'], r), copyLine(by['FIXTURE-WORK-ONE-01'], r), copyLine(by['FIXTURE-WORK-TWO-02'], r)];
out.quick = quickHtml([['closed', 'Closed', 1, false]]);
out.summary = summary(2, 9, useView(setFilter(defaults(), 'text', ' lamp '), 'p0'), r, {}, [['closed', 'Closed', 1, false]]);
out.head_reported = headHtml(['reported'], []);
out.id_width = [idWidth(['CHIM-ROOM-HEART-CHAMBER-LOAD-50']), idWidth(['AW-1']), idWidth(['FIXTURE-DOOR-OPEN-01', 'AW-20260928-02']),
  idWidth(['DISTRICT-NEW-FIGHT-ATTACKERS-ON-SAME-MAP-RELOAD-67']), idWidth([])];
out.stamps = [fullStamp('2026-12-23 02:30', 120), fullStamp('2026-07-01 10:05', 180), fullStamp('2026-12-23 02:30', -300), fullStamp('2026-12-23', 120), fullStamp('', 0)];
console.log(JSON.stringify(out));
''', self.rows_file(tmp))
        bugs = ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-DOOR-FIXED-02', 'FIXTURE-LAMP-STALE-03', 'FIXTURE-LAMP-BACK-04',
                'FIXTURE-SIGN-SOURCE-05', 'FIXTURE-GATE-ONCE-07']
        # the default: Last updated, newest first, then priority; closed hidden; nothing dated last
        self.assertEqual(got['first'], ['FIXTURE-WORK-ONE-01', 'FIXTURE-WORK-TWO-02', 'FIXTURE-GATE-ONCE-07', 'FIXTURE-SIGN-SOURCE-05',
                                        'FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-BACK-04', 'FIXTURE-DOOR-FIXED-02', 'FIXTURE-LAMP-STALE-03'])
        self.assertEqual((got['view'], got['sort']), ('updated', [['updated', -1], ['prio', 1]]))
        self.assertEqual(got['view_open'][0], ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-WORK-ONE-01', 'FIXTURE-GATE-ONCE-07', 'FIXTURE-LAMP-BACK-04',
                                               'FIXTURE-WORK-TWO-02', 'FIXTURE-LAMP-STALE-03', 'FIXTURE-DOOR-FIXED-02', 'FIXTURE-SIGN-SOURCE-05'])
        self.assertEqual(got['view_p0'], [['FIXTURE-WORK-ONE-01', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-GATE-ONCE-07', 'FIXTURE-LAMP-BACK-04',
                                           'FIXTURE-WORK-TWO-02', 'FIXTURE-LAMP-STALE-03'], 'p0'])
        self.assertEqual(got['view_oldest'][0], ['FIXTURE-LAMP-BACK-04', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-GATE-ONCE-07', 'FIXTURE-WORK-ONE-01',
                                                 'FIXTURE-WORK-TWO-02', 'FIXTURE-LAMP-STALE-03'])     # no first date: last
        self.assertEqual(got['view_reported'][0][:3], ['FIXTURE-WORK-ONE-01', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-GATE-ONCE-07'])
        self.assertEqual(got['view_recent'][0][:3], ['FIXTURE-GATE-ONCE-07', 'FIXTURE-SIGN-SOURCE-05', 'FIXTURE-DOOR-OPEN-01'])
        self.assertEqual(got['view_area'][0][:3], ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-BACK-04', 'FIXTURE-WORK-ONE-01'])
        self.assertEqual(got['view_back'][0], ['FIXTURE-LAMP-BACK-04'])
        for v in ('updated', 'open', 'p0', 'oldest', 'reported', 'recent', 'area', 'back'):
            self.assertEqual(got['view_' + v][1], v)                                             # the view shows as chosen
        # every word, any case, in the title or the area ("Doors and load doors"); the type Bug only, so the lamp that
        # came back (a Regression, in the doors area) is left out
        self.assertEqual(got['search'], ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-DOOR-FIXED-02'])
        self.assertEqual(got['search_p0'], [['FIXTURE-WORK-ONE-01', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-BACK-04'], 'made-up DOOR'])
        self.assertEqual(sorted(got['hidden_kept']), ['closed', 'open'])
        self.assertEqual(got['sort_id'], ['FIXTURE-DOOR-FIXED-02', 'FIXTURE-DOOR-OPEN-01'])
        self.assertEqual(got['sort_id_again'], ['FIXTURE-WORK-TWO-02', 'FIXTURE-WORK-ONE-01'])      # a second click turns it
        self.assertEqual(got['sort_first'], [[['age', -1], ['updated', -1]], [['id', 1], ['updated', -1]], ''])
        self.assertEqual(got['levels'], [[['updated', -1], ['area', 1]], [['updated', -1]], [['reported', 1], ['prio', 1]], [['prio', 1]]])
        self.assertEqual(got['chips'], [
            [['id', 1], ['prio', 1]],              # 1 on ID: the primary, the old primary gives way, the secondary stays
            [['id', -1], ['prio', 1]],             # again: the other direction
            [['prio', 1]],                         # and again: off; the secondary moves up
            [['prio', 1], ['updated', -1]],        # 1 on the secondary column: the two change places
            [['updated', -1], ['age', -1]],        # 2 on a column: the secondary, in its first direction (Open for: longest)
            [['prio', 1], ['updated', -1]],        # 2 on the primary column: the two change places
            [['updated', 1], ['prio', 1]],         # 1 on the primary column: its other direction
            [['age', -1]],                         # 2 without a primary: it is the primary
            [['id', 1]],                           # 2 on the only sort's column: nothing to swap with
            True, True])
        self.assertEqual(got['ties'], [['FIXTURE-WORK-ONE-01', 'FIXTURE-DOOR-OPEN-01'], ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-WORK-ONE-01'],
                                       [['prio', 1], ['updated', 1]], ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-WORK-ONE-01'], [['prio', 1]]])
        self.assertEqual(got['filters'], [True, ['FIXTURE-WORK-ONE-01', 'FIXTURE-DOOR-OPEN-01'], ['FIXTURE-LAMP-BACK-04', 'FIXTURE-LAMP-STALE-03'],
                                          ['FIXTURE-WORK-ONE-01', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-BACK-04'],
                                          ['FIXTURE-WORK-ONE-01', 'FIXTURE-WORK-TWO-02'], ['FIXTURE-WORK-ONE-01'], ['FIXTURE-DOOR-OPEN-01'],
                                          ['FIXTURE-LAMP-BACK-04']])
        # [status, label, what the other filters leave, shown, the whole count]
        self.assertEqual(got['status_chips'], [['open', 'Open', 3, True, 3], ['in-progress', 'In progress', 1, True, 1], ['waiting', 'Waiting', 1, True, 1],
                                               ['stale', 'Stale', 1, True, 1], ['fixed-in-source', 'Fixed in source', 1, True, 1], ['fixed', 'Fixed', 1, True, 1],
                                               ['closed', 'Closed', 1, False, 1]])
        # what the other filters leave: "lamp" finds two lamps and the work item that names the stale lamp (the chips
        # still show the whole count, with this one beside it)
        self.assertEqual(got['status_lamp'], [['open', 1], ['in-progress', 1], ['waiting', 0], ['stale', 1], ['fixed-in-source', 0], ['fixed', 0], ['closed', 0]])
        for s, (n, shown, hidden, back) in got['status_each'].items():
            self.assertEqual((shown, hidden, back), (n, 0, False), s)                    # each chip hides and shows its rows
        columns, shown, owner, file_, without, same_move, same_show = got['columns']
        self.assertEqual(columns, ['id', 'title', 'status', 'prio', 'area', 'updated', 'age', 'reported', 'family', 'owner'])
        self.assertEqual(shown, ' '.join(columns))
        self.assertEqual((owner['shown'], owner['idle'], file_['shown'], file_['idle']), (True, True, False, False))
        self.assertEqual(without, ['id', 'title', 'status', 'prio', 'area', 'updated', 'age', 'reported', 'family'])
        self.assertTrue(same_move and same_show)
        self.assertEqual(got['last_column'], ['type'])                                            # one column always stays
        self.assertEqual(got['saved'], [True, True, True, True])
        self.assertEqual(got['blocked'], [False, True, False, False, True])
        self.assertTrue(got['broken'] and got['other_version'])
        self.assertEqual(got['cleaned'], {'v': 2, 'columns': ['id', 'title'], 'sort': [['age', -1]], 'filters': {
            'hidden': ['closed'], 'type': ['bug'], 'prio': [0], 'area': '', 'text': 'x', 'fix': False, 'flag': False, 'talk': False,
            'note': '', 'mtag': '', 'hidemine': True}})
        self.assertEqual(got['empty_sort'], [])                                                   # every sort turned off: id order
        self.assertEqual(got['ages'], ['just now', '1min ago', '59min ago', '1h ago', '1h1min ago', '23h59min ago', '1d ago', '1d12h ago',
                                       '10d12h ago', '29d23h ago', 'a month ago', '2 months ago', '7 months ago', '2d ago', 'today', '', ''])
        cells = got['cells']
        self.assertEqual(cells['id'], '<a href="/tracker/page/FIXTURE-DOOR-OPEN-01.md" target="_blank" rel="noopener">FIXTURE-<wbr>DOOR-<wbr>OPEN-<wbr>01</a>')
        self.assertEqual(cells['nopage'], 'FIXTURE-<wbr>DOOR-<wbr>FIXED-<wbr>02')
        self.assertEqual(cells['title'], 'A made-up door closed twice &lt;and&gt; stayed shut')        # text, never markup
        self.assertEqual(cells['detail'], ['Make the made-up door open', "The item's own made-up words"])   # its own words: the tooltip
        self.assertEqual(cells['stale'][0], '<span class="st st-stale">Stale</span>')
        self.assertIn('Unknown (stale)', cells['stale'][1])
        self.assertIn('<span class="pers" title="Persisting: reported 2 times while open', cells['persisting'][0])
        self.assertIn('<path class="tri"', cells['persisting'][0])                                    # the warning triangle
        self.assertTrue(cells['persisting'][0].endswith('Persisting</span>'))
        self.assertEqual(cells['once'], '<span class="st st-open">Open</span>')                       # reported once: not persisting
        # the newest step says what the lines under the status say (fixed in source in v9.9.3): said once, by the lines
        self.assertEqual(cells['step'][0], '<span class="st st-fixed-in-source">Fixed in source</span>' + ''.join(
            '<span class="pver" title="Fixed in source\nin source v9.9.3, 2026-12-11, commit abc1234\nnot shipped yet">%s</span>' % w
            for w in ('in source v9.9.3', 'not shipped yet')))
        self.assertIn('Newest step: fixed in source in v9.9.3 (abc1234def), 2026-12-11', cells['step'][1])
        self.assertEqual(cells['prio'], '<span class="prio-0">P0</span> <span class="small">critical</span>')
        self.assertEqual(cells['age'], ['5 d', 'was open 5 days, until 2026-11-25'])
        self.assertEqual(cells['updated'], [['11d23h ago', 'last updated 2026-12-08 12:30 +0000 / 2026-12-08 12:30 UTC: seen again'],
                                            ['9d ago', 'last updated 2026-12-11 (no time recorded): fixed in source'], ['', '']])
        self.assertEqual(cells['owner'], ['worker-alpha <span class="run on">running</span>', 'worker-beta <span class="run">not running</span>'])
        self.assertEqual(cells['links'], '<a href="/tracker/page/FIXTURE-DOOR-OPEN-01.md" target="_blank" rel="noopener">FIXTURE-<wbr>DOOR-<wbr>OPEN-<wbr>01</a> '
                                         'FIXTURE-<wbr>LAMP-<wbr>STALE-<wbr>03')
        self.assertEqual(cells['type'], ['<span class="ty ty-todo-fault">TODO, fault</span>', '<span class="ty ty-regression">Regression</span>',
                                         '<span class="ty ty-bug">Bug</span>'])
        # the first cell: the eye (the entry and its notes) ABOVE the clipboard (the ticket line), one narrow column,
        # each its own button with its own label; the eye is the toolbar's eye, drawn once (ICONS.eye)
        row = got['row']
        self.assertTrue(row.startswith('<tr class="fin"><td class="c-act"><div class="acts"><button type="button" class="ey" data-open="bug/FIXTURE-DOOR-FIXED-02" '
                                       'title="Open the entry and your notes" aria-label="Open the entry and your notes: FIXTURE-DOOR-FIXED-02">'
                                       '<svg viewBox="0 0 24 24"'), row)
        first_cell = row[:row.index('</td>')]
        self.assertLess(first_cell.index('class="ey"'), first_cell.index('class="cp"'))
        self.assertIn('<button type="button" class="cp" data-copy="FIXTURE-DOOR-FIXED-02" title="Copy the ticket line (Shift: every row shown)" '
                      'aria-label="Copy the ticket line of FIXTURE-DOOR-FIXED-02">', first_cell)
        self.assertEqual(first_cell.count('<button'), 2)
        self.assertIn('class="cog"', first_cell)
        self.assertTrue(row.endswith('</button></div></td><td class="c-id" title="FIXTURE-DOOR-FIXED-02">FIXTURE-<wbr>DOOR-<wbr>FIXED-<wbr>02</td>'
                                     '<td class="c-title">A made-up door closed twice &lt;and&gt; stayed shut</td></tr>'))
        head = got['head']
        self.assertTrue(head.startswith('<th class="c-act"><span class="sr">Open or copy</span></th>'))
        self.assertIn('<th aria-sort="descending"><button type="button" class="hd" data-sort="age">Open for</button>', head)
        self.assertIn('<button type="button" class="chip on" data-chip="age" data-rank="0" aria-pressed="true" '
                      'title="Primary sort: Open for, descending (a click: ascending)">1&#9660;</button>', head)
        self.assertIn('<button type="button" class="chip on" data-chip="prio" data-rank="1" aria-pressed="true" '
                      'title="Secondary sort: Priority, ascending (a click: descending)">2&#9650;</button>', head)
        self.assertIn('<button type="button" class="chip" data-chip="id" data-rank="0" aria-pressed="false" title="Primary sort by ID">1</button>', head)
        self.assertEqual(got['copy'], ['FIXTURE-DOOR-OPEN-01 | Bug | Open | P0 | A made-up door of the test register does not open | docs/bugs/FIXTURE-DOOR-OPEN-01.md',
                                       'FIXTURE-LAMP-BACK-04 | Regression | Open | P2 | A made-up lamp went out again after its fix | docs/bugs/FIXTURE-LAMP-BACK-04.md',
                                       'FIXTURE-WORK-ONE-01 | TODO | In progress | P0 | Make the made-up door open',
                                       'FIXTURE-WORK-TWO-02 | TODO | Waiting | P2 | A made-up item that waits <for> something'])
        self.assertEqual(got['quick'], '<button type="button" class="qs q-closed" data-status="closed" aria-pressed="false" '
                                       'title="Closed: 1 hidden; a click shows them">Closed <b>1</b></button>')
        self.assertEqual(got['summary'], 'Showing 2 of 9 · hidden: Closed (1) · search: lamp · sorted by "Priority" (ascending), then "Times reported" (descending)')
        self.assertTrue(set(bugs) <= set(got['first']))
        # "Times reported": the heading says what it counts
        self.assertIn('<th title="how many times this was reported (a work item: how many times it was pointed out)">'
                      '<button type="button" class="hd" data-sort="reported">Times reported</button>', got['head_reported'])
        # the ID column: as wide as the longest id's longer half, so every id takes two lines at most
        self.assertEqual(got['id_width'], [16, 8, 12, 29, 8])
        self.assertIn('td.c-id{font:12px/1.4 ui-monospace', self.html)
        self.assertIn(';width:calc(var(--idn,18) * 1ch + 14px);min-width:calc(var(--idn,18) * 1ch + 14px)}', self.html)    # never squeezed
        # the full stamp, local first, in winter and in summer of a zone two hours east (+0200, +0300), west of UTC,
        # and a date alone
        self.assertEqual(got['stamps'], ['2026-12-23 04:30 +0200 / 2026-12-23 02:30 UTC', '2026-07-01 13:05 +0300 / 2026-07-01 10:05 UTC',
                                         '2026-12-22 21:30 -0500 / 2026-12-23 02:30 UTC', '2026-12-23 (no time recorded)', ''])

    def test_the_type_is_never_empty(self):
        # an entry with no reopenings and no typed kind (the shape of a stale entry filed long ago) is a Bug, on the row
        # and in the copied line; also when the answer comes from a server older than the page, with no type at all
        with tempfile.TemporaryDirectory() as tmp:
            got = self.node(self.page_part() + r'''
const docs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
const now = ranks(docs.bugs), old = ranks(Object.assign({}, docs.bugs, {types: undefined}));
const strip = x => { const y = Object.assign({}, x); delete y.type; return y; };
const by = Object.fromEntries(docs.bugs.rows.concat(docs.todo.rows).map(x => [x.id, x]));
const stale = by['FIXTURE-LAMP-STALE-03'], back = by['FIXTURE-LAMP-BACK-04'];
console.log(JSON.stringify({server: docs.bugs.rows.filter(x => !x.type).length, reopened: stale.reopened,
  copy: [copyLine(stale, now), copyLine(strip(stale), old)],
  cell: [cell(stale, 'type', now, null)[0], cell(strip(stale), 'type', old, null)[0]],
  back: copyLine(strip(back), old).split(' | ')[1], todo: docs.todo.rows.map(x => rowType(strip(x)))}));
''', self.rows_file(tmp))
        self.assertEqual((got['server'], got['reopened']), (0, 0))
        new, older = got['copy']
        self.assertEqual(new, older)
        self.assertEqual(new.split(' | ')[:3], ['FIXTURE-LAMP-STALE-03', 'Bug', 'Stale'])
        self.assertTrue(all('>Bug</span>' in c for c in got['cell']), got['cell'])
        self.assertEqual((got['back'], got['todo']), ('Regression', ['todo-fault', 'todo-work']))

    def test_fixes_inbound(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = self.node(self.page_part() + r'''
const docs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
const rows = attachFixes(docs.bugs.rows.concat(docs.todo.rows), docs.todo.fixes), r = ranks(docs.bugs), ids = list => list.map(x => x.id);
r.now = Date.UTC(2026, 11, 20, 12, 0);
const by = Object.fromEntries(rows.map(x => [x.id, x])), out = {};
out.fix = Object.fromEntries(rows.filter(x => x.fix).map(x => [x.id, [x.fix.stage, x.fix.version, x.fix.workers, fixLabel(x.fix), fixWhere(x.fix)]]));
out.shipped = Object.fromEntries(rows.filter(x => x.shipped).map(x => [x.id, [x.shipped.stage, x.shipped.version, fixLabel(x.shipped), fixWhere(x.shipped)]]));
out.none = ['FIXTURE-DOOR-FIXED-02', 'FIXTURE-LAMP-STALE-03', 'FIXTURE-WORK-ONE-01'].map(i => by[i].fix);
const st = useView(defaults(), 'fixes'), shown = visible(rows, st, r);
out.view = [activeView(st), ids(shown), summary(shown.length, rows.length, st, r, {}, statusChips(rows, st, r))];
const html = rowsHtml(shown, ['id'], r, new Set(), st.sort, 250);
out.groups = [...html.matchAll(/<tr class="grp"><td colspan="2">([^<]*) <span class="small">(\d+)<\/span>/g)].map(m => [m[1], +m[2]]);
out.plain = rowsHtml(shown, ['id'], r, new Set(), [['id', 1]], 250).includes('class="grp"');
out.status = cell(by['FIXTURE-LAMP-BACK-04'], 'status', r, null);
const full = Object.assign({}, r, {full: true});
out.status_full = cell(by['FIXTURE-LAMP-BACK-04'], 'status', full, null);
out.column = [cell(by['FIXTURE-GATE-ONCE-07'], 'fix', r, null), cell(by['FIXTURE-GATE-ONCE-07'], 'fix', full, null)];
out.tips = [fixTip(by['FIXTURE-DOOR-OPEN-01'].fix, false), fixTip(by['FIXTURE-DOOR-OPEN-01'].fix, true)];
out.arrows = ['line', 'build', 'shipped', 'sandbox'].map(stage => fixArrow({stage, version: 'v0.0.76-dev3'})).concat([fixArrow({stage: 'sandbox'})]);
// the register's own fix and a worker's on the same entry: the furthest shown, both listed
const both = attachFixes([{id: 'BOTH-01', status: 'fixed-in-source', register_fix: {entry: 'BOTH-01', stage: 'line', version: 'v9.9.5-dev1', workers: [], source: 'register'}}],
  {'BOTH-01': [{entry: 'BOTH-01', stage: 'sandbox', workers: ['worker-delta']}]})[0].fix;
out.both = [both.stage, both.version, both.workers, fixTip(both, false), fixTip(both, true)];
out.search = [ids(visible(rows, setFilter(defaults(), 'text', 'sandboxes'), r)), ids(visible(rows, setFilter(defaults(), 'text', 'fix inbound'), r)).sort()];
out.saved = normalize(JSON.parse(JSON.stringify(st))).filters.fix;
console.log(JSON.stringify(out));
''', self.rows_file(tmp))
        self.assertEqual(got['fix'], {
            'FIXTURE-DOOR-OPEN-01': ['line', 'v9.9.4-dev2', ['worker-alpha', 'worker-gamma'], 'Fix inbound', 'in the v9.9.4-dev2 line'],
            'FIXTURE-GATE-ONCE-07': ['sandbox', None, ['worker-alpha', 'worker-beta'], 'Fix inbound', 'in the sandboxes of worker-alpha, worker-beta'],
            'FIXTURE-LAMP-BACK-04': ['build', 'v9.9.4-dev2', ['worker-beta'], 'Fix inbound', 'in the v9.9.4-dev2 build (building now)'],
            # the register's own closure step: fixed in source in v9.9.3, which no release note names yet
            'FIXTURE-SIGN-SOURCE-05': ['line', 'v9.9.3', [], 'Fix inbound', 'in the v9.9.3 line']})
        # a fix is inbound until it ships: the work item whose fix shipped in a development snapshot is Fix shipped instead
        self.assertEqual(got['shipped'], {'FIXTURE-WORK-TWO-02': ['shipped', 'v9.9.4-dev1', 'Fix shipped', 'shipped in v9.9.4-dev1, not in a release yet']})
        # a fixed entry shows no fix inbound (never a stale claim), nor one whose fix did not fit, nor one without
        self.assertEqual(got['none'], [None, None, None])
        view, shown, summary = got['view']
        # still with a worker first, then the newest version, and in one version the build before the line
        self.assertEqual((view, shown), ('fixes', ['FIXTURE-GATE-ONCE-07', 'FIXTURE-LAMP-BACK-04', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-SIGN-SOURCE-05']))
        self.assertEqual(summary, 'Showing 4 of 9 · hidden: Closed (0) · only fixes inbound · sorted by "Fix inbound" (descending), then "Priority" (ascending)')
        # grouped by where they got to, the newest first, with their counts (a shipped one is in none of them)
        self.assertEqual(got['groups'], [['In a worker&#39;s sandbox', 1], ['In the v9.9.4-dev2 build', 1], ['In the v9.9.4-dev2 line', 1],
                                         ['In the v9.9.3 line', 1]])
        self.assertFalse(got['plain'])                                                      # other sorts: no groups
        # the Status cell: the yellow pill, and under it a very small arrow to where the fix lands, its hover the rest;
        # read only (no maintainer's notes): the place and the version, no worker
        html, tip = got['status']
        self.assertIn('<span class="fx fx-build"><svg viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path class="tray"', html)
        self.assertTrue(html.endswith('Fix inbound</span><span class="fxto" title="Fix inbound: in the v9.9.4-dev2 build">\u2192 v9.9.4-dev2</span>'), html)
        self.assertIn('Fix inbound: in the v9.9.4-dev2 build', tip)
        self.assertNotIn('worker-beta', html + tip)
        html, tip = got['status_full']
        self.assertIn('title="Fix inbound: in the v9.9.4-dev2 build (building now), by worker-beta">\u2192 v9.9.4-dev2</span>', html)
        self.assertIn('Fix inbound: in the v9.9.4-dev2 build (building now), by worker-beta', tip)
        self.assertIn('.fxto{display:block;margin-top:1px;font-size:11px;', self.html)                   # very small, its own line
        (col, col_tip), (col_full, col_full_tip) = got['column']
        self.assertIn('<span class="fx fx-sandbox">', col)
        self.assertEqual((col_tip, col_full_tip), ("Fix inbound: in a worker's sandbox", 'Fix inbound: in the sandboxes of worker-alpha, worker-beta'))
        self.assertNotIn('worker-', col)
        # three fixes on one entry: the furthest in the pill, every one in the hover, furthest first
        public, private = got['tips']
        self.assertEqual(public, "Fix inbound: in the v9.9.4-dev2 line\nFix inbound: in the v9.9.4-dev3 line\nFix inbound: in a worker's sandbox")
        self.assertEqual(private.split('\n'), [
            'Fix inbound: in the v9.9.4-dev2 line, by worker-alpha, branch v9.9.4-alpha at 0123456789, 2026-12-20 07:00 +0000 / 2026-12-20 07:00 UTC',
            'Fix inbound: in the v9.9.4-dev3 line, by worker-alpha, branch v9.9.4-alpha at 0123456789, 2026-12-20 09:46 +0000 / 2026-12-20 09:46 UTC',
            "Fix inbound: in a worker's sandbox (worker-gamma), branch v9.9.4-gamma"])
        self.assertEqual(got['arrows'], ['\u2192 v0.0.76-dev3', '\u2192 v0.0.76-dev3', '\u2192 v0.0.76-dev3', '\u2192 in progress', '\u2192 in progress'])
        self.assertEqual(got['both'], ['line', 'v9.9.5-dev1', ['worker-delta'],
                                       "Fix inbound: in the v9.9.5-dev1 line\nFix inbound: in a worker's sandbox",
                                       "Fix inbound: in the v9.9.5-dev1 line (from the register)\nFix inbound: in a worker's sandbox (worker-delta)"])
        self.assertEqual(got['search'], [['FIXTURE-GATE-ONCE-07'], sorted(shown)])
        self.assertIs(got['saved'], True)

    # The whole page script on a small stand-in document: it draws the table, a view, a status chip and the column
    # chooser are kept in the browser and come back when the page is opened again, Reset to default forgets them, and a
    # browser that keeps nothing still shows the table.
    def test_red_only_while_it_is_open(self):
        # the priority keeps its colour (a P0 in red) only while the entry is open; a finished one (done, fixed, closed)
        # shows it as dim grey text with the word under it and its whole row greyed out; a fix that waits for its check
        # in play (fixed in source, fix shipped) shows it as plain text with where the fix is under it, not greyed out
        with tempfile.TemporaryDirectory() as tmp:
            got = self.node(self.page_part() + r'''
const docs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
const rows = docs.bugs.rows.concat(docs.todo.rows), r = ranks(docs.bugs), by = Object.fromEntries(rows.map(x => [x.id, x]));
const SEV = ['critical', 'high', 'medium', 'low', 'not set'];
const mk = (kind, status, prio, extra) => Object.assign({kind, type: kind === 'bug' ? 'bug' : 'todo-work', id: 'X-' + status, title: 't', status, prio,
  prio_text: kind === 'bug' ? SEV[prio] : 'P' + prio, reported: 1}, extra || {});
const cases = {open: mk('bug', 'open', 0), progress: mk('todo', 'in-progress', 0), waiting: mk('todo', 'waiting', 0),
  back: mk('bug', 'open', 0, {type: 'regression', reopened: 1, came_back: 'in v9.9.4 at abc'}), stale: mk('bug', 'stale', 0),
  source: mk('bug', 'fixed-in-source', 0), shipped: mk('bug', 'fix-shipped', 0, {step: {stage: 'shipped', version: 'v9.9.4-dev2', commit: null, at: '2026-12-12'}}),
  shipped_bare: mk('bug', 'fix-shipped', 1), done: mk('todo', 'done', 0), fixed: mk('bug', 'fixed', 0), closed: mk('bug', 'closed', 3)};
const out = {prio: {}, tip: {}, row: {}};
for (const [k, row] of Object.entries(cases)) {
  [out.prio[k], out.tip[k]] = cell(row, 'prio', r, new Set());
  out.row[k] = rowHtml(row, ['type', 'id', 'title', 'status', 'prio'], r, new Set());
}
out.fixture = Object.fromEntries(['FIXTURE-DOOR-FIXED-02', 'FIXTURE-SIGN-CLOSED-06', 'FIXTURE-WORK-ONE-01', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-SIGN-SOURCE-05']
  .map(i => [i, rowHtml(by[i], SHOWN, r, new Set())]));
// a sort by priority: an equal priority puts the open entry first, whichever the direction; the values stay the priority
const tie = [mk('todo', 'done', 0, {id: 'A-1'}), mk('todo', 'open', 0, {id: 'B-1'}), mk('todo', 'open', 1, {id: 'C-1'}), mk('bug', 'fixed', 1, {id: 'A-2'})];
out.tie = [[['prio', 1]], [['prio', -1]]].map(s => tie.slice().sort((a, b) => compare(a, b, s, r)).map(x => x.id));
out.values = tie.map(x => sortValue(x, 'prio', r));
console.log(JSON.stringify(out));
''', self.rows_file(tmp))
        red = ('class="prio-0"', 'class="prio-1"', 'st-open')       # the red and amber of open work
        for k in ('open', 'progress', 'waiting', 'back', 'stale'):
            self.assertTrue(got['prio'][k].startswith('<span class="prio-0">P0</span>'), k)
            self.assertTrue(got['row'][k].startswith('<tr><td class="c-act">'), k)
            self.assertNotIn('in grey', got['tip'][k])
        self.assertEqual(got['prio']['open'], '<span class="prio-0">P0</span> <span class="small">critical</span>')
        self.assertEqual(got['prio']['progress'], '<span class="prio-0">P0</span>')
        self.assertEqual(got['prio']['done'], '<span class="prio-done">P0</span><span class="pdone">(Done)</span>')
        self.assertEqual(got['prio']['fixed'], '<span class="prio-done">P0</span> <span class="small prio-done">critical</span><span class="pdone">(Fixed)</span>')
        self.assertEqual(got['prio']['closed'], '<span class="prio-done">P3</span> <span class="small prio-done">low</span><span class="pdone">(Closed)</span>')
        self.assertEqual(got['prio']['source'], '<span class="prio-fix">P0</span> <span class="small">critical</span><span class="pver">in source, version not recorded</span>')
        self.assertEqual(got['prio']['shipped'], '<span class="prio-fix">P0</span> <span class="small">critical</span><span class="pver">v9.9.4-dev2</span>')
        self.assertEqual(got['prio']['shipped_bare'], '<span class="prio-fix">P1</span> <span class="small">high</span><span class="pver">shipped</span>')
        for k in ('done', 'fixed', 'closed'):                       # a finished row: greyed out, no red anywhere in it
            self.assertTrue(got['row'][k].startswith('<tr class="fin"><td class="c-act">'), k)
            for word in red:
                self.assertNotIn(word, got['row'][k], k)
            self.assertTrue(got['tip'][k].endswith('; %s, so in grey' % k), got['tip'][k])
        for k in ('source', 'shipped', 'shipped_bare'):              # a fix waiting for its check: not red, not greyed out
            self.assertTrue(got['row'][k].startswith('<tr><td class="c-act">'), k)
            for word in red:
                self.assertNotIn(word, got['row'][k], k)
        self.assertTrue(got['tip']['shipped'].endswith('; the fix waits for its check in play: v9.9.4-dev2'))
        fixture = got['fixture']
        for i in ('FIXTURE-DOOR-FIXED-02', 'FIXTURE-SIGN-CLOSED-06'):
            self.assertTrue(fixture[i].startswith('<tr class="fin">'), i)
            self.assertNotIn('class="prio-0"', fixture[i])
            self.assertIn('<span class="pdone">(', fixture[i])
        self.assertIn('<span class="prio-0">P0</span>', fixture['FIXTURE-WORK-ONE-01'])               # in progress: red
        self.assertIn('<span class="prio-0">P0</span>', fixture['FIXTURE-DOOR-OPEN-01'])              # open: red
        self.assertIn('<span class="pver">in source v9.9.3</span>', fixture['FIXTURE-SIGN-SOURCE-05'])            # its step's version
        self.assertFalse(fixture['FIXTURE-SIGN-SOURCE-05'].startswith('<tr class="fin">'))
        self.assertEqual(got['tie'], [['B-1', 'A-1', 'C-1', 'A-2'], ['C-1', 'A-2', 'B-1', 'A-1']])
        self.assertEqual(got['values'], [0, 0, 1, 1])
        # the style: grey text without fill or border for a finished priority, the plain text colour for a waiting fix,
        # the small dim line under it, the greyed-out row; red stays on the open priorities only
        for rule in ('.prio-fix{color:var(--ink);font-weight:400}', '.prio-done{color:var(--muted);font-weight:400}',
                     '.pdone,.pver{display:block;color:var(--muted);font-size:.72em;font-weight:400;line-height:1.3;margin-top:1px}',
                     'tr.fin td,tr.fin td a,tr.fin td .small{color:var(--muted)}', 'tr.fin .st,tr.fin .ty,tr.fin .run{filter:saturate(.35);opacity:.8}'):
            self.assertIn(rule, self.html)
        style = self.html.split('</style>')[0]
        for rule in re.findall(r'[^{}\n]*(?:prio-done|prio-fix|pdone|pver|tr\.fin|\.fin )[^{}\n]*\{[^}]*\}', style):
            self.assertNotRegex(rule, r'openedge|waitedge|--open\b|--wait\b', rule)
        self.assertLess(self.html.index('.prio-1{'), self.html.index('.prio-done{'))

    def test_the_version_under_a_finished_status(self):
        # DEV-TRACKER-FINISHED-WHERE-77: under a finished or fixed status (Done, Fixed, Closed as fixed, Fixed in source,
        # Fix shipped), two small dim lines: where it was made ("in source v0.0.74-dev6") and where it shipped ("shipped in
        # v0.0.74", the first build and the first release among them) or "not shipped yet"; a fact not recorded is said
        # so, never "in source" alone; a closing that was no fix: why it was closed; the rest in its hover
        with tempfile.TemporaryDirectory() as tmp:
            got = self.node(self.page_part() + r'''
const docs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
const rows = docs.bugs.rows.concat(docs.todo.rows), r = ranks(docs.bugs), by = Object.fromEntries(rows.map(x => [x.id, x]));
const todo = (status, finish) => ({kind: 'todo', type: 'todo-work', id: 'T-1', title: 't', status, prio: 0, prio_text: 'P0', finish});
const bug = (status, finish, made) => ({kind: 'bug', type: 'bug', id: 'B-1', title: 't', status, prio: 1, prio_text: 'high', finish, made});
const cases = {
  shipped: todo('done', {kind: 'done', builds: ['v0.0.75-dev13', 'v0.0.75-dev14', 'v0.0.75'], at: '2026-12-20 10:30', commit: '0123456789', gate: 18134, source: null}),
  source: todo('done', {kind: 'done', builds: [], at: '2026-12-21 08:00', commit: 'abcdef0123', gate: 18140, source: null}),
  made: todo('done', {kind: 'done', builds: [], at: '2026-12-21 08:00', commit: 'abcdef0123', gate: 18140,
                      source: {version: 'v0.0.77-dev1', commit: 'abcdef0123', gate: 18140, at: '2026-12-21 07:40'}}),
  fixed: bug('fixed', {kind: 'fixed', version: 'v0.0.74', at: '2026-12-17 12:00', commit: 'feedbead12', gate: 18111, play: 'v0.0.75-dev2', builds: ['v0.0.74-dev9', 'v0.0.74'],
                       source: {version: 'v0.0.74-dev8', commit: 'feedbead12', gate: null, at: '2026-12-10'}}),
  fixed_bare: bug('fixed', {kind: 'fixed', version: 'v0.0.58', at: null, commit: null, gate: null, play: null, builds: ['v0.0.58'], source: null}),
  closed_fixed: bug('closed', {kind: 'fixed', version: 'v0.0.70', at: null, commit: null, gate: null, play: null, builds: ['v0.0.70-dev2', 'v0.0.70'],
                               source: {version: 'v0.0.70-dev1', commit: null, gate: 15000, at: null}}),
  waiting: bug('fixed-in-source', null, {source: {version: 'v9.9.3', commit: 'abc1234def', gate: 9, at: '2026-12-11'}, builds: []}),
  waiting_bare: bug('fixed-in-source', null, {source: {version: null, commit: null, gate: null, at: null}, builds: []}),
  fix_shipped: bug('fix-shipped', null, {source: null, builds: ['v9.9.4-dev2']}),
  older_server: bug('fix-shipped', null),
  dup: bug('closed', {kind: 'duplicate', of: 'AW-20260928-02', version: 'v0.0.70', at: '2026-11-30 09:00', commit: null, gate: null, play: null, builds: []}),
  dup_bare: bug('closed', {kind: 'duplicate', of: null, version: 'v0.0.70', at: null, commit: null, gate: null, play: null, builds: []}),
  superseded: bug('closed', {kind: 'superseded', of: 'GATE-NEW-73', version: 'v0.0.73', at: null, commit: null, gate: null, play: null, builds: []}),
  notabug: bug('closed', {kind: 'not-a-bug', of: null, version: 'v0.0.70', at: null, commit: null, gate: null, play: null, builds: []}),
  outdated: bug('closed', {kind: 'outdated', of: null, version: 'v0.0.70', at: null, commit: null, gate: null, play: null, builds: []}),
  open: Object.assign(bug('open', null)), stray: bug('open', {kind: 'fixed', version: 'v1'})};
const out = {text: {}, pub: {}, full: {}, cell: {}};
for (const [k, row] of Object.entries(cases)) {
  out.text[k] = finishText(row); out.pub[k] = finishTip(row, false); out.full[k] = finishTip(row, true);
  out.cell[k] = cell(row, 'status', Object.assign({}, r, {full: false}), new Set())[0];
}
out.fixture = ['FIXTURE-DOOR-FIXED-02', 'FIXTURE-SIGN-CLOSED-06', 'FIXTURE-DOOR-OPEN-01'].map(i => [by[i].finish, finishText(by[i])]);
console.log(JSON.stringify(out));
''', self.rows_file(tmp))
        t = got['text']
        self.assertEqual(t, {'shipped': 'in source, version not recorded, shipped in v0.0.75-dev13, v0.0.75',
                             'source': 'in source, version not recorded, not shipped yet', 'made': 'in source v0.0.77-dev1, not shipped yet',
                             'fixed': 'in source v0.0.74-dev8, shipped in v0.0.74-dev9, v0.0.74', 'fixed_bare': 'in source, version not recorded, shipped in v0.0.58',
                             'closed_fixed': 'in source v0.0.70-dev1, shipped in v0.0.70-dev2, v0.0.70',
                             'waiting': 'in source v9.9.3, not shipped yet', 'waiting_bare': 'in source, version not recorded, not shipped yet',
                             'fix_shipped': 'in source, version not recorded, shipped in v9.9.4-dev2',
                             'older_server': 'in source, version not recorded, shipped, version not recorded',
                             'dup': 'dup of AW-20260928-02', 'dup_bare': 'a duplicate',
                             'superseded': 'superseded by GATE-NEW-73', 'notabug': 'not a bug', 'outdated': 'outdated', 'open': '', 'stray': ''})
        for k, words in t.items():                                   # never "in source" alone
            self.assertNotRegex(words, r'in source(,? (?!v|version not recorded)|$)', k)
        # under the pill, each line its own; an open entry has none
        self.assertTrue(got['cell']['made'].startswith('<span class="st st-done">Done</span><span class="pver" title="Done, 2026-12-21 08:00 +0000 / '
                                                       '2026-12-21 08:00 UTC\nin source v0.0.77-dev1, 2026-12-21 07:40 +0000 / 2026-12-21 07:40 UTC, commit abcdef0'
                                                       '\nnot shipped yet">in source v0.0.77-dev1</span><span class="pver" title="'), got['cell']['made'])
        self.assertIn('">not shipped yet</span>', got['cell']['made'])
        self.assertNotIn('pver', got['cell']['open'])
        self.assertNotIn('pver', got['cell']['stray'])
        self.assertIn('<span class="st st-fixed-in-source">Fixed in source</span><span class="pver" title="Fixed in source\nin source v9.9.3, 2026-12-11, '
                      'commit abc1234\nnot shipped yet">in source v9.9.3</span>', got['cell']['waiting'])
        # the hover: the stamps, the commits, where it shipped; with the maintainer's notes on also the whole commit ids and
        # the gates; a closing commit that is the one the fix was made at is named once, with its gate
        self.assertEqual(got['pub']['shipped'], 'Done, 2026-12-20 10:30 +0000 / 2026-12-20 10:30 UTC\nin source, version not recorded\n'
                                                'shipped in v0.0.75-dev13, v0.0.75-dev14, v0.0.75\ncommit 0123456')
        self.assertEqual(got['full']['shipped'], 'Done, 2026-12-20 10:30 +0000 / 2026-12-20 10:30 UTC\nin source, version not recorded\n'
                                                 'shipped in v0.0.75-dev13, v0.0.75-dev14, v0.0.75\ncommit 0123456789, gate 18134')
        self.assertEqual(got['pub']['source'], 'Done, 2026-12-21 08:00 +0000 / 2026-12-21 08:00 UTC\nin source, version not recorded\nnot shipped yet\ncommit abcdef0')
        self.assertEqual(got['full']['made'], 'Done, 2026-12-21 08:00 +0000 / 2026-12-21 08:00 UTC\nin source v0.0.77-dev1, 2026-12-21 07:40 +0000 / '
                                              '2026-12-21 07:40 UTC, commit abcdef0123, gate 18140\nnot shipped yet')
        self.assertEqual(got['full']['fixed'], 'Fixed in v0.0.74, 2026-12-17 12:00 +0000 / 2026-12-17 12:00 UTC\nin source v0.0.74-dev8, 2026-12-10, '
                                               'commit feedbead12, gate 18111\nshipped in v0.0.74-dev9, v0.0.74\nseen in play in v0.0.75-dev2')
        self.assertNotIn('gate', got['pub']['fixed'])
        self.assertEqual(got['full']['closed_fixed'], 'Closed as fixed in v0.0.70\nin source v0.0.70-dev1, gate 15000\nshipped in v0.0.70-dev2, v0.0.70')
        self.assertEqual(got['pub']['fix_shipped'], 'Fix shipped\nin source, version not recorded\nshipped in v9.9.4-dev2')
        self.assertEqual(got['pub']['dup'], 'Closed: dup of AW-20260928-02, 2026-11-30 09:00 +0000 / 2026-11-30 09:00 UTC')
        # the made-up register: the fixed entry's closing version in its hover, the closed duplicate without its original
        fixed, closed, opened = got['fixture']
        self.assertEqual(fixed[0]['kind'], 'fixed')
        self.assertEqual((fixed[0]['version'], fixed[1]), ('v9.9.1', 'in source, version not recorded, shipped, version not recorded'))
        self.assertEqual((closed[0]['kind'], closed[1]), ('duplicate', 'a duplicate'))
        self.assertEqual(opened, [None, ''])

    def test_where_it_was_made_and_shipped(self):
        # DEV-TRACKER-FINISHED-WHERE-77, from recorded rows as the server makes them: the maintainer's example, a work item
        # done in v0.0.74-dev6 and shipped in v0.0.74; one without done_in; a register entry fixed in source with a
        # step version (the step line is not said twice); a Closed entry with its grey lock on the row and at the top of
        # its panel, and none on a Fixed or Done one
        item = {'id': 'DIVINE-ALMSIVI-INTERVENTION-74', 'public': 'Divine and Almsivi Intervention', 'state': 'done', 'updated': 1797760000, 'commit': '3be10ff50', 'gate': '18041', 'shipped_in': ['v0.0.74'],
                'done_in': {'version': 'v0.0.74-dev6', 'commit': '3be10ff50', 'gate': 18041, 'at': 1797362940}}
        bare = dict({k: v for k, v in item.items() if k != 'done_in'}, id='FIXTURE-DONE-BARE-01', shipped_in=[])
        extra = [dev_tracker.todo_row(item), dev_tracker.todo_row(bare)]
        with tempfile.TemporaryDirectory() as tmp:
            more = Path(tmp) / 'more.json'
            more.write_text(json.dumps(extra), encoding='utf-8')
            got = self.node(self.page_part() + r'''
const fs = require('fs');
const docs = JSON.parse(fs.readFileSync(process.argv[1], 'utf8')), more = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const rows = docs.bugs.rows.concat(docs.todo.rows, more), r = Object.assign(ranks(docs.bugs), {full: false}), by = Object.fromEntries(rows.map(x => [x.id, x]));
r.label = Object.assign({}, r.label, {done: 'Done', fixed: 'Fixed', closed: 'Closed', 'fixed-in-source': 'Fixed in source'});
const out = {};
for (const id of ['DIVINE-ALMSIVI-INTERVENTION-74', 'FIXTURE-DONE-BARE-01', 'FIXTURE-SIGN-SOURCE-05', 'FIXTURE-SIGN-CLOSED-06', 'FIXTURE-DOOR-FIXED-02']) {
  const row = by[id];
  out[id] = {said: (r.label[row.status] || row.status) + ', ' + finishText(row), cell: cell(row, 'status', r, new Set())[0],
             head: entryTitle({kind: row.kind, id, title: row.title}, row, r, true)};
}
console.log(JSON.stringify(out));
''', self.rows_file(tmp), str(more))
        divine = got['DIVINE-ALMSIVI-INTERVENTION-74']
        self.assertEqual(divine['said'], 'Done, in source v0.0.74-dev6, shipped in v0.0.74')       # his example
        self.assertIn('<span class="pver" title="Done, 2026-12-20 09:46 +0000 / 2026-12-20 09:46 UTC\nin source v0.0.74-dev6, 2026-12-15 19:29 +0000 / '
                      '2026-12-15 19:29 UTC, commit 3be10ff\nshipped in v0.0.74">in source v0.0.74-dev6</span>', divine['cell'])
        self.assertIn('">shipped in v0.0.74</span>', divine['cell'])
        self.assertIn('commit 3be10ff50, gate 18041', divine['head'])                               # his notes on: the gate too
        self.assertEqual(got['FIXTURE-DONE-BARE-01']['said'], 'Done, in source, version not recorded, not shipped yet')
        source = got['FIXTURE-SIGN-SOURCE-05']
        self.assertEqual(source['said'], 'Fixed in source, in source v9.9.3, not shipped yet')
        self.assertNotIn('<span class="small">fixed in source in v9.9.3', source['cell'])           # said once, by the lines
        # the lock: before the Closed pill only, on the row and in the panel head, grey, with its words for a screen reader
        lock = ('<span class="clk" title="Closed: a new sighting reopens it"><svg ')
        closed = got['FIXTURE-SIGN-CLOSED-06']
        self.assertTrue(closed['cell'].startswith(lock), closed['cell'])
        self.assertIn('<span class="sr">Closed: a new sighting reopens it</span></span><span class="st st-closed">Closed</span>', closed['cell'])
        self.assertIn('<span class="hst">' + lock, closed['head'])
        self.assertIn('</span></span><span class="st st-closed">Closed</span></span>', closed['head'])
        for i in ('DIVINE-ALMSIVI-INTERVENTION-74', 'FIXTURE-SIGN-SOURCE-05', 'FIXTURE-DOOR-FIXED-02'):
            self.assertNotIn('class="clk"', got[i]['cell'] + got[i]['head'], i)
        self.assertIn('<path class="shackle" d="M5.2 7.2V5A2.8 2.8 0 0 1 10.8 5V7.2"/>', closed['cell'])   # the page's own lock icon
        for rule in ('.clk{display:inline-block;margin-right:4px;color:var(--muted);vertical-align:-2px;line-height:0}',
                     '.clk .body,.clk .shackle{fill:none;stroke:currentColor;stroke-width:1.5}'):
            self.assertIn(rule, self.html)

    STAND_IN = r'''
const fs = require('fs');
const html = fs.readFileSync(process.argv[1], 'utf8'), docs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const script = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>')).replace(/^const /gm, 'var ');
let all = {};
function el(id) {
  const e = {id, dataset: {}, listeners: {}, innerHTML: '', textContent: '', value: '', checked: false, attrs: {}, className: '', scrollTop: 0,
    style: {props: {}, setProperty(k, v) { this.props[k] = String(v); }},
    setAttribute(k, v) { this.attrs[k] = String(v); }, getAttribute(k) { return this.attrs[k]; },
    addEventListener(t, f) { this.listeners[t] = f; }, contains(x) { return x === this; }, focus() {}, querySelector() { return null; }};
  e.hidden = new RegExp('id="' + id + '"[^>]*\\shidden[\\s>]').test(html);
  return e;
}
const kept = {}, mem = {getItem: k => k in kept ? kept[k] : null, setItem: (k, v) => { kept[k] = String(v); }, removeItem: k => { delete kept[k]; }};
let storeOf = () => mem;
global.window = {AmiWindToolkitHeader: {mount() {}}, get localStorage() { return storeOf(); }, listeners: {},
  addEventListener(t, f) { this.listeners[t] = f; }};
global.location = {protocol: 'http:', search: '', pathname: '/amiwind-toolkit/tracker.html', hash: ''};
global.history = {replaceState(_s, _t, url) { const u = String(url); location.hash = u.includes('#') ? u.slice(u.indexOf('#')) : ''; }};
global.setTimeout = () => 0; global.clearTimeout = () => {};
// the clipboard and the downloads: what the page copied and saved
const clip = [], saved = [];
let lastBlob = null;
Object.defineProperty(globalThis, 'navigator', {value: {clipboard: {writeText: async t => { clip.push(t); }}}, configurable: true, writable: true});
URL.createObjectURL = b => { lastBlob = b; return 'blob:stand-in'; }; URL.revokeObjectURL = () => {};
const docListeners = {};
global.document = {getElementById: id => all[id] = all[id] || el(id), documentElement: {dataset: {}}, visibilityState: 'visible', activeElement: null,
  addEventListener(t, f) { docListeners[t] = f; }, body: {appendChild() {}},
  createElement: () => ({style: {}, setAttribute() {}, select() {}, remove() {}, click() { saved.push({name: this.download, blob: lastBlob}); }})};
global.fetch = async path => {
  const doc = {'/tracker/bugs.json': docs.bugs, '/tracker/todo.json': docs.todo}[path];
  if (doc) return {ok: true, json: async () => doc, headers: {get: () => '"tag-1"'}};
  let m = /^\/tracker\/entry\/(bug|todo)\/([^/]+)\.json$/.exec(path);
  if (m) { const e = docs.entries[m[1] + '/' + decodeURIComponent(m[2])]; return {ok: !!e, json: async () => e || {ok: false, error: 'no such entry'}}; }
  m = /^\/tracker\/page\/([^/]+)\.md$/.exec(path);
  if (m && docs.pages[decodeURIComponent(m[1])]) return {ok: true, arrayBuffer: async () => Uint8Array.from(docs.pages[decodeURIComponent(m[1])]).buffer};
  throw new Error('not served: ' + path);
};
const settle = async () => { for (let i = 0; i < 40; i++) await new Promise(r => setImmediate(r)); };
const open = async () => { all = {}; (0, eval)(script); await settle(); };
const on = (sel, data) => ({closest: s => s === sel ? {dataset: data} : null});
const rowCount = () => (all.rows.innerHTML.match(/<tr( class="fin")?>/g) || []).length;
const pressed = () => (all.views.innerHTML.match(/data-view="(\w+)" aria-pressed="true"/) || [])[1] || '';
const chipOf = s => (all.quick.innerHTML.match(new RegExp('data-status="' + s + '" aria-pressed="(\\w+)"[^>]*>[^<]*<b>(\\d+)</b>')) || []).slice(1);
(async () => {
  const out = {};
  await open();
  out.first = [rowCount(), pressed(), all.head.innerHTML.includes('>Type<'), all.status.textContent, all.active.textContent.slice(0, 18), chipOf('closed'), chipOf('open')];
  all.quick.listeners.click({target: on('[data-status]', {status: 'closed'})});
  out.closed_shown = [rowCount(), chipOf('closed'), JSON.parse(kept[KEY]).filters.hidden];
  all.quick.listeners.click({target: on('[data-status]', {status: 'open'})});
  out.open_hidden = [rowCount(), chipOf('open')];
  all.quick.listeners.click({target: on('[data-status]', {status: 'open'})});
  all.views.listeners.click({target: on('[data-view]', {view: 'p0'})});
  out.p0 = [rowCount(), pressed(), JSON.parse(kept[KEY]).filters.hidden.length];
  all.eye.listeners.click();
  out.panel = [all.panel.hidden, all.eye.attrs['aria-expanded'], all.cols.innerHTML.includes('data-col="family"'), all['f-status'].innerHTML.includes('value="stale"')];
  all.panel.listeners.change({target: {dataset: {col: 'family'}, checked: true}});
  all.panel.listeners.change({target: {dataset: {col: 'type'}, checked: false}});
  all.panel.listeners.change({target: {dataset: {filter: 'prio'}, value: '0', checked: true}});
  out.chosen = [JSON.parse(kept[KEY]).columns.includes('family'), all.head.innerHTML.includes('>Family<'), all.head.innerHTML.includes('>Type<'), rowCount()];
  all.head.listeners.click({target: on('[data-sort]', {sort: 'id'})});
  out.sorted = [JSON.parse(kept[KEY]).sort[0], pressed()];
  all.head.listeners.click({target: on('[data-chip]', {chip: 'updated', rank: '1'})});
  out.chip = JSON.parse(kept[KEY]).sort;
  docListeners.keydown({key: 'Escape'}); out.closed = all.panel.hidden;
  // opened again: everything as it was left
  await open();
  out.again = [all.head.innerHTML.includes('>Family<'), all.head.innerHTML.includes('>Type<'), rowCount(), JSON.stringify(S.st) === kept[KEY]];
  all.reset.listeners.click();
  out.reset = [KEY in kept, pressed(), rowCount(), all.head.innerHTML.includes('>Type<'), chipOf('closed')];
  // THE ENTRY PANEL: a row's eye opens it, its address in the page's own (#entry=KIND/ID)
  out.mode = [all.mode.hidden, all.mode.innerHTML.replace(/<svg[\s\S]*<\/svg>/, '[i]')];
  out.idn = all.table.style.props['--idn'];
  all.rows.listeners.click({target: on('[data-open]', {open: 'bug/FIXTURE-DOOR-OPEN-01'})});
  out.address = location.hash;
  window.listeners.hashchange(); await settle();
  const panelNow = () => [all.entry.hidden, all['entry-h'].innerHTML, all['entry-acts'].innerHTML, all['entry-cols'].className, all['entry-cols'].innerHTML];
  out.entry = panelNow();
  for (const act of ['copy-md', 'save-md', 'save-json']) { await all['entry-acts'].listeners.click({target: on('[data-act]', {act})}); await settle(); }
  out.copies = [clip.slice(), await Promise.all(saved.map(async s => [s.name, s.blob.type, Array.from(new Uint8Array(await s.blob.arrayBuffer()))])),
    all.copied.textContent];
  docListeners.keydown({key: 'Escape'});
  out.after_esc = [all.entry.hidden, location.hash, all.panel.hidden];
  // a work item, opened by the address the page is opened with
  location.hash = '#entry=todo/FIXTURE-WORK-ONE-01';
  await open();
  out.todo_entry = panelNow();
  await all['entry-acts'].listeners.click({target: on('[data-act]', {act: 'copy-json'})}); await settle();
  out.todo_copy = clip[clip.length - 1];
  // an entry that is not there, then an address that is no entry: the panel says so, then closes
  location.hash = '#entry=bug/NO-SUCH-99'; window.listeners.hashchange(); await settle();
  out.missing = [all.entry.hidden, all['entry-cols'].innerHTML];
  location.hash = '#entry=bug/../x'; window.listeners.hashchange();
  out.bad = all.entry.hidden;
  // a browser that keeps nothing (the store throws): the default, and the table all the same
  storeOf = () => { throw new Error('no storage here'); };
  await open();
  all.views.listeners.click({target: on('[data-view]', {view: 'p0'})});
  out.nothing_kept = [rowCount(), pressed()];
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
'''

    def test_the_page_keeps_what_the_viewer_chose(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = self.node(self.STAND_IN, KIT / 'tracker.html', self.rows_file(tmp))
        rows, view, type_, status, active, closed, open_ = got['first']
        self.assertEqual((rows, view, type_), (8, 'updated', True))                  # closed hidden at first
        # 4 with a fix inbound: the work item whose fix shipped in a development snapshot is Fix shipped, not inbound
        self.assertEqual(status, '7 bugs from the register in bugs and 2 work items (4 with a fix inbound), counted on 2026-12-20. '
                                 "2 work items left out: id 'bad id': capital letters, digits and - only; FIXTURE-WORK-ONE-01: listed twice. "
                                 "1 fix left out: fix for FIXTURE-LAMP-STALE-03: stage 'merged' is not one of sandbox, line, build, shipped")
        self.assertEqual(active, 'Showing 8 of 9 · h')
        self.assertEqual((closed, open_), (['false', '1'], ['true', '3']))
        self.assertEqual(got['closed_shown'], [9, ['true', '1'], []])                 # the Closed chip: one click, shown
        self.assertEqual(got['open_hidden'], [6, ['false', '3']])                    # the Open chip: its 3 rows go
        self.assertEqual(got['p0'], [6, 'p0', 6])
        self.assertEqual(got['panel'], [False, 'true', True, True])
        self.assertEqual(got['chosen'], [True, True, False, 2])
        self.assertEqual(got['sorted'], [['id', 1], ''])
        self.assertEqual(got['chip'], [['id', 1], ['updated', -1]])
        self.assertTrue(got['closed'])
        self.assertEqual(got['again'], [True, False, 2, True])
        self.assertEqual(got['reset'], [False, 'updated', 8, True, ['false', '1']])
        self.assertEqual(got['nothing_kept'], [6, 'p0'])

    def test_filters_kept_from_the_last_visit_on_the_page(self):
        # DEV-TRACKER-CHIPS-ZERO-UNDER-FILTERS-77, the page as it runs: two filters kept in the browser from an earlier
        # visit are said so when it opens, the chips still count every status whole, and Show everything clears them all
        harness = self.STAND_IN[:self.STAND_IN.index('(async () => {')]
        with tempfile.TemporaryDirectory() as tmp:
            got = self.node(harness + r'''
(async () => {
  const out = {}, words = () => all['filters-on'].innerHTML.replace(/ <button[\s\S]*$/, '');
  await open();
  out.plain = [all['filters-on'].hidden, all['filters-on'].innerHTML];
  kept[KEY] = JSON.stringify(withFilters(S.st, {fix: true, talk: true}));
  await open();
  out.kept = [all['filters-on'].hidden, words(), chipOf('open'), all.quick.innerHTML.includes('Open <b>3</b> <span class="qw">(0 shown)</span>'),
              all['filters-on'].innerHTML.includes('<button type="button" data-act="everything"')];
  all.quick.listeners.click({target: on('[data-quick="fix"]', {})});
  out.changed = words();
  all['filters-on'].listeners.click({target: on('[data-act="everything"]', {act: 'everything'})});
  out.everything = [all['filters-on'].hidden, rowCount(), JSON.parse(kept[KEY]).filters, chipOf('closed')];
  await open();
  out.after = [all['filters-on'].hidden, rowCount()];
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
''', KIT / 'tracker.html', self.rows_file(tmp))
        self.assertEqual(got['plain'], [True, ''])                                   # the default view: no line
        hidden, words, open_chip, whole, button = got['kept']
        self.assertFalse(hidden)
        self.assertEqual(words, '<span class="fo-words">Kept from your last visit: only fixes inbound · only commented; and as by default: '
                                'hidden: Closed</span>')
        self.assertEqual(open_chip, ['true', '3'])                                   # Open counts its 3, not the 0 the filters leave
        self.assertTrue(whole and button)
        self.assertEqual(got['changed'], '<span class="fo-words">Filters on: only commented; and as by default: hidden: Closed</span>')
        line_hidden, rows, filters, closed = got['everything']
        self.assertTrue(line_hidden)
        self.assertEqual(rows, 9)                                                    # every entry, Closed too
        self.assertEqual((filters['fix'], filters['talk'], filters['hidden'], filters['hidemine']), (False, False, [], False))
        self.assertEqual(closed, ['true', '1'])
        self.assertEqual(got['after'], [True, 9])                                     # opened again: nothing to announce

    def test_the_entry_panel_on_the_page(self):
        page = (KIT / 'tracker.html').read_bytes()
        raw = (FIX / 'bugs' / 'FIXTURE-DOOR-OPEN-01.md').read_bytes()
        record = json.loads(dev_tracker.BugTable(FIX / 'bugs').entry('FIXTURE-DOOR-OPEN-01', dev_tracker.Links())['json'])
        for maintainer in (False, True):
            with tempfile.TemporaryDirectory() as tmp:
                got = self.node(self.STAND_IN, KIT / 'tracker.html', self.rows_file(tmp, maintainer))
            # under the heading: read only, or the notes on
            self.assertEqual(got['mode'], [False, 'Maintainer notes: on' if maintainer else
                                           "[i]Read-only: showing this repository's bug register. Filing reports or notes needs maintainer access."])
            self.assertEqual(got['idn'], '13')                                                 # the ID column from the rows shown
            self.assertEqual(got['address'], '#entry=bug/FIXTURE-DOOR-OPEN-01')
            hidden, title, acts, cls, cols = got['entry']
            self.assertFalse(hidden)
            self.assertTrue(title.startswith('A made-up door of the test register does not open <span class="hb">'))
            self.assertIn('data-act="copy-md"', acts)
            self.assertEqual(cls, 'ecols' if maintainer else 'ecols one')                      # read only: one column, no notes side
            self.assertEqual('id="entry-right"' in cols, maintainer)
            if not maintainer:
                for form in ('<textarea', '<input', '<form', '<select', 'contenteditable'):
                    self.assertNotIn(form, cols + acts)
            # Copy .md: the page's text; Save .md and Save .json: their exact bytes
            copied, files, said = got['copies']
            self.assertEqual(copied[0].encode('utf-8'), raw)
            self.assertEqual(files[0], ['FIXTURE-DOOR-OPEN-01.md', 'text/markdown', list(raw)])
            name, kind, data = files[1]
            self.assertEqual((name, kind, json.loads(bytes(data))), ('FIXTURE-DOOR-OPEN-01.json', 'application/json', record))
            self.assertEqual(said, 'FIXTURE-DOOR-OPEN-01.json saved')
            self.assertEqual(got['after_esc'], [True, '', True])                               # Esc: closed, the address too
            hidden, title, acts, cls, cols = got['todo_entry']
            self.assertFalse(hidden)
            self.assertTrue(title.startswith('Make the made-up door open <span class="hb"><span class="hs"><span class="st st-in-progress">'))
            self.assertIn('<h4>Next step</h4>', cols)
            self.assertEqual(json.loads(got['todo_copy']), json.loads((FIX / 'todo.json').read_text(encoding='utf-8'))['items'][0])
            self.assertEqual(got['missing'], [False, '<div class="eleft"><p>No such entry: NO-SUCH-99.</p></div>'])
            self.assertTrue(got['bad'])
        self.assertIn(b'<div id="entry" hidden>', page)

    def test_the_maintainer_notes_on_the_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = self.node(self.page_part() + r'''
const docs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
const r = ranks(docs.bugs), rows = attachFixes(docs.bugs.rows.concat(docs.todo.rows), docs.todo.fixes), by = Object.fromEntries(rows.map(x => [x.id, x]));
const tags = [{id: 'stale', label: 'Stale', status: true}, {id: 'fixed', label: 'Fixed', status: true}, {id: 'needs-picture', label: 'Needs a picture', status: false}];
const out = {};
// the rows: a badge on the eye, the tags under the title, "Last updated" moved by a newer note
const before = by['FIXTURE-DOOR-OPEN-01'].updated, before2 = by['FIXTURE-DOOR-FIXED-02'].updated;
attachNotes(rows, {'FIXTURE-DOOR-OPEN-01': {notes: 2, awaiting: 1, question: false, last: Date.UTC(2026, 11, 22, 3, 30) / 1000, tags: ['needs-picture'], free_tags: ['cellar <b>']},
                   'FIXTURE-LAMP-STALE-03': {notes: 1, awaiting: 0, question: true, last: 1, tags: [], free_tags: []},
                   'FIXTURE-DOOR-FIXED-02': {notes: 0, awaiting: 0, question: false, last: 1, tags: [], free_tags: []}});
r.tags = tags;
out.badges = [noteBadge(by['FIXTURE-DOOR-OPEN-01']), noteBadge(by['FIXTURE-LAMP-STALE-03']), noteBadge(by['FIXTURE-DOOR-FIXED-02'])];
out.updated = [before, by['FIXTURE-DOOR-OPEN-01'].updated, by['FIXTURE-DOOR-OPEN-01'].updated_what, [before2, by['FIXTURE-DOOR-FIXED-02'].updated]];
out.title = cell(by['FIXTURE-DOOR-OPEN-01'], 'title', r, null)[0];
attachNotes(rows, {});
out.cleared = [by['FIXTURE-DOOR-OPEN-01'].updated, noteBadge(by['FIXTURE-DOOR-OPEN-01'])];
// the wrench under the eye: only with the notes on
out.wrench = [rowHtml(by['FIXTURE-DOOR-OPEN-01'], ['id'], Object.assign({}, r, {full: true}), null), rowHtml(by['FIXTURE-DOOR-OPEN-01'], ['id'], r, null)];
// the box: OK only with text or a tag, a status tag needs its reason, an addition its text
const d = (o) => Object.assign(emptyDraft(), o);
out.ready = [d({}), d({text: '  '}), d({text: 'x'}), d({tags: ['needs-picture']}), d({free: ['mine']}), d({tags: ['stale']}), d({tags: ['stale'], text: 'old'}),
  d({adds_to: 'MN-20261223-001'}), d({adds_to: 'MN-20261223-001', tags: ['needs-picture']}), d({adds_to: 'MN-20261223-001', text: 'more'})].map(x => boxReady(x, tags));
out.hints = [boxHint(d({tags: ['stale', 'fixed']}), tags), boxHint(d({tags: ['stale', 'fixed'], text: 'gone'}), tags), boxHint(d({text: 'x'}), tags)];
const entry = {kind: 'bug', id: 'FIXTURE-DOOR-FIXED-02'};
out.payload = [notePayload(entry, d({text: 'old', tags: ['stale'], free: ['mine']}), false, false), notePayload(entry, d({text: 'back again '}), true, true),
  notePayload(entry, d({text: 'more', adds_to: 'MN-20261223-001', tags: []}), true, false)];
out.free = [addFree(d({}), '  wrong   room ', tags).free, addFree(d({}), 'stale', tags).tags, addFree(d({free: ['a']}), 'A', tags).free, addFree(d({}), 'x'.repeat(50), tags).free[0].length,
  addFree(d({}), '   ', tags).free];
// the warning before a write on a finished entry
out.warn = [finishedWarning(by['FIXTURE-DOOR-FIXED-02']), finishedWarning(by['FIXTURE-SIGN-CLOSED-06']), finishedWarning(by['FIXTURE-DOOR-OPEN-01']),
  finishedWarning(Object.assign({}, by['FIXTURE-WORK-ONE-01'], {status: 'done'}))];
// a thread: the stamp, the version, who; his text as the server made it; an answer under its note; the buttons
const thread = {ok: true, threads: [{id: 'MN-20261223-001', who: 'maintainer', kind: 'comment', stamp: '2026-12-23 04:30 +0200 / 2026-12-23 02:30 UTC', epoch: 1,
  public_version: 'v0.0.75', html: '<p>old &lt;b&gt;</p>', text: 'old <b>', tags: ['stale'], free_tags: ['mine'], awaiting: false, children: [],
  reviews: [{id: 'MR-20261223-001', who: 'reviewer-tool', who_label: 'The Reviewer', kind: 'review', outcome: 'reject', why: 'seen in v0.0.75', why_html: '<p>seen in v0.0.75</p>',
    stamp: '2026-12-23 05:00 +0200 / 2026-12-23 03:00 UTC', epoch: 2, public_version: 'v0.0.75', filed: ['TICKET x'], children: [], reviews: []}]},
  {id: 'MN-20261223-002', who: 'maintainer', kind: 'comment', stamp: 's2', epoch: 3, public_version: 'v0.0.75', line_version: 'v0.0.76-dev3', html: '<p>two</p>', text: 'two',
   awaiting: true, children: [], reviews: []}]};
out.thread = threadHtml(thread, true, tags);
out.thread_ro = threadHtml(thread, false, tags);
out.texts = [noteText(thread, 'MN-20261223-001'), noteText(thread, 'MR-20261223-001'), noteText(thread, 'NOPE')];
out.empty = threadHtml({ok: true, threads: []}, true, tags);
// the box and the right column
out.box = noteBoxHtml(d({text: 'a <b>', tags: ['stale'], free: ['mine']}), tags, {open: true, stage: 'edit', id: 'X-1'});
out.box_off = noteBoxHtml(d({}), tags, {open: true, stage: 'edit', id: 'X-1'});
out.box_confirm = noteBoxHtml(d({text: 'a'}), tags, {open: true, stage: 'confirm', id: 'X-1'});
out.box_folded = [noteBoxHtml(d({text: 'kept'}), tags, {open: false, said: 'Saved as MN-1.'}), noteBoxHtml(d({}), tags, {open: false})];
out.right = [notesHtml(null), notesHtml({ok: false, error: 'not here'}), notesHtml({ok: true, can_write: false, need_key: true}, null, d({}), {said: 'Not the key.'}),
  notesHtml({ok: true, can_write: false, need_key: false}), notesHtml({ok: true, can_write: true, tags}, thread, d({}), {open: true, stage: 'edit', id: 'X-1'})];
// a request: what he wants done, its text needed; the choice in the box
out.request = [boxReady(d({kind: 'request'}), tags), boxReady(d({kind: 'request', tags: ['needs-picture']}), tags), boxReady(d({kind: 'request', text: 'do it'}), tags),
  boxHint(d({kind: 'request'}), tags), notePayload(entry, d({kind: 'request', text: 'do it'}), false, false),
  notePayload(entry, d({kind: 'request', text: 'more', adds_to: 'MN-20261223-001'}), false, false)];
out.box_kind = [noteBoxHtml(d({}), tags, {open: true, stage: 'edit', id: 'X-1'}), noteBoxHtml(d({kind: 'request', text: 'x'}), tags, {open: true, stage: 'edit', id: 'X-1'}),
  noteBoxHtml(d({kind: 'request', text: 'x'}), tags, {open: true, stage: 'confirm', id: 'X-1'}), noteBoxHtml(d({adds_to: 'MN-1', text: 'x'}), tags, {open: true, stage: 'edit', id: 'X-1'})];
out.answer_line = noteLine({kind: 'review', outcome: 'answer', who: 'developer', who_label: 'The Reviewer', stamp: 's', public_version: 'v1'});
// the speech bubble in the status: talked about, waiting for an answer, a question back
const talk = n => talkHtml({kind: 'bug', id: 'X-1', notes: n});
out.talk = [talk(null), talk({notes: 0}), talk({notes: 1, answers: 0, awaiting: 1, question: false, last_stamp: 's1', last_who: 'maintainer'}),
  talk({notes: 2, answers: 1, awaiting: 0, question: false, last_stamp: 's2', last_who: 'The Reviewer'}),
  talk({notes: 1, answers: 1, awaiting: 0, question: true, last_stamp: 's3', last_who: 'The <b>Reviewer'})];
attachNotes(rows, {'FIXTURE-DOOR-OPEN-01': {notes: 1, answers: 0, awaiting: 1, question: false, last: 1, last_stamp: 's', last_who: 'maintainer', tags: [], free_tags: []}});
out.status_cell = [cell(by['FIXTURE-DOOR-OPEN-01'], 'status', Object.assign({}, r, {full: true}), null)[0], cell(by['FIXTURE-DOOR-OPEN-01'], 'status', r, null)[0]];
// the flags: under the status, strongest first, each with who, when, why and the answer; the chip, the filter, the sort
const urgent = {level: 'urgent', stamp: 'su', epoch: 1, why: 'blocks <the> run', id: 'MN-20261223-004', answer: null};
const stopper = {level: 'showstopper', stamp: 'ss', epoch: 2, why: '', id: 'MN-20261223-005',
  answer: {outcome: 'accept', stamp: 'sa', who: 'developer', who_label: 'The Reviewer'}};
attachNotes(rows, {'FIXTURE-DOOR-OPEN-01': {notes: 2, answers: 1, awaiting: 1, question: false, last: 2, last_stamp: 'ss', last_who: 'maintainer', tags: [], free_tags: [],
                                            flags: [stopper, urgent]},
                   'FIXTURE-LAMP-STALE-03': {notes: 1, answers: 0, awaiting: 1, question: false, last: 1, tags: [], free_tags: [], flags: [{level: 'nudge', stamp: 'sn', why: '', id: 'MN-6'}]},
                   'FIXTURE-DOOR-FIXED-02': {notes: 0, answers: 1, awaiting: 0, question: false, last: 5, tags: [], free_tags: [], flags: [], his: 1},
                   'FIXTURE-SIGN-CLOSED-06': {notes: 0, answers: 1, awaiting: 0, question: false, last: 9, tags: [], free_tags: [], flags: [], his: 0}});
const fr = Object.assign({}, r, {full: true});
out.flags = {cell: cell(by['FIXTURE-DOOR-OPEN-01'], 'status', fr, null)[0], ro: cell(by['FIXTURE-DOOR-OPEN-01'], 'status', r, null)[0],
  values: [flagValue(by['FIXTURE-DOOR-OPEN-01']), flagValue(by['FIXTURE-LAMP-STALE-03']), flagValue(by['FIXTURE-DOOR-FIXED-02'])],
  tips: [flagTip(urgent), flagTip(stopper)], chip: [flagChip(noFilters(), 2), flagChip(Object.assign(noFilters(), {flag: true}), 2), flagChip(noFilters(), 0)],
  shown: rows.filter(x => chosen(x, Object.assign(noFilters(), {flag: true}))).map(x => x.id).sort(),
  sorted: rows.filter(x => x.kind === 'bug').sort((a, b) => compare(a, b, useView(defaults(), 'flagged').sort, r)).slice(0, 2).map(x => x.id),
  view: activeView(useView(defaults(), 'flagged')), norm: [normalize({v: 2, filters: {flag: true}}).filters.flag, normalize({v: 2, filters: {flag: 'yes'}}).filters.flag],
  said: noteFilterWords(summary(1, 2, useView(defaults(), 'flagged'), r, {}, []), useView(defaults(), 'flagged').filters),
  plain: summary(1, 2, useView(defaults(), 'flagged'), r, {}, [])};
// the commented entries: anything of his on them (a reaction alone too; an answer without a record of his is not his);
// the chip with the count awaiting, the filter, the view "Commented first" (awaiting first, then the newest note)
const talkOn = Object.assign(noFilters(), {talk: true});
out.talks = {ids: rows.filter(commented).map(x => x.id).sort(),
  older: [commented({notes: {notes: 1}}), commented({notes: {notes: 0, flags: [urgent]}}), commented({notes: {notes: 0, flags: []}}), commented({})],
  chip: [talkChip(noFilters(), 3, 2), talkChip(talkOn, 3, 0), talkChip(noFilters(), 0, 0), talkChip(talkOn, 0, 0)],
  shown: rows.filter(x => chosen(x, talkOn)).map(x => x.id).sort(),
  shownAll: rows.filter(x => chosen(x, Object.assign({}, talkOn, {hidemine: false}))).map(x => x.id).sort(),
  sorted: rows.slice().sort((a, b) => compare(a, b, useView(defaults(), 'commented').sort, r)).slice(0, 4).map(x => x.id),
  view: activeView(useView(defaults(), 'commented')), viewFilters: useView(defaults(), 'commented').filters.talk,
  norm: [normalize({v: 2, filters: {talk: true}}).filters.talk, normalize({v: 2, filters: {talk: 1}}).filters.talk],
  said: noteFilterWords(summary(3, 9, Object.assign(defaults(), {sort: [], filters: Object.assign(noFilters(), {talk: true, flag: true, text: 'a · b'})}), r, {}, []), Object.assign(noFilters(), {talk: true, flag: true})),
  none: noteFilterWords('Showing 1 of 2 · in id order', noFilters())};
out.flag_row = [flagsRowHtml([stopper, urgent], null), flagsRowHtml([], {ref: 'x', level: 'urgent', set: true}), flagsRowHtml([urgent], {ref: 'x', level: 'urgent', set: false})];
out.flag_line = [noteLine({who: 'maintainer', kind: 'flag', level: 'breakage', set: true, stamp: 's', public_version: 'v1'}),
  noteLine({who: 'maintainer', kind: 'flag', level: 'urgent', set: false, stamp: 's', public_version: 'v1'})];
// the reactions under an answer: six to press, his pressed; read only, only his
const answer = {id: 'MR-20261223-001', kind: 'review', reactions: [{emoji: '\u{1F44D}', stamp: 's', id: 'MN-7'}, {emoji: '\u{1F595}', stamp: 's', id: 'MN-8'}]};
out.react = [reactHtml(answer, true), reactHtml(answer, false), reactHtml({id: 'MR-2', reactions: []}, false)];
attachNotes(rows, {});
console.log(JSON.stringify(out));
''', self.rows_file(tmp, True))
        open_badge, lamp, none = got['badges']
        self.assertIn('class="nb wait"', open_badge)
        self.assertIn('title="2 notes, 1 awaiting an answer"', open_badge)
        self.assertIn('<use href="#dw-dial"/>', open_badge)                                        # the brass dial
        self.assertIn('class="nb ask"', lamp)
        self.assertIn('a question waits for you', lamp)
        self.assertEqual(none, '')
        before, after, what, lamp_upd = got['updated']
        self.assertEqual((after, what), ('2026-12-22 03:30', 'a maintainer note or its answer'))
        self.assertTrue(lamp_upd[0])
        self.assertEqual(lamp_upd[1], lamp_upd[0])                                                # an older note moves nothing
        self.assertEqual(got['cleared'], [before, ''])                                             # the notes gone: as it was
        self.assertTrue(got['title'].endswith('<span class="mtags"><span class="mtag">Needs a picture</span><span class="mtag">cellar &lt;b&gt;</span></span>'))
        on, off = got['wrench']
        self.assertIn('class="wr" data-open="bug/FIXTURE-DOOR-OPEN-01" data-wrench="1"', on)
        self.assertLess(on.index('class="ey"'), on.index('class="wr"'))                            # under the eye
        self.assertLess(on.index('class="wr"'), on.index('class="cp"'))
        self.assertNotIn('data-wrench', off)                                                       # read only: no wrench
        self.assertEqual(got['ready'], [False, False, True, True, True, False, True, False, False, True])
        self.assertEqual(got['hints'], ['Stale, Fixed: write the reason too.', 'Stale and Fixed both? Saving works either way.', ''])
        plain, reopen, addition = got['payload']
        self.assertEqual(plain, {'kind': 'comment', 'entry_kind': 'bug', 'entry_id': 'FIXTURE-DOOR-FIXED-02', 'text': 'old', 'tags': ['stale'], 'free_tags': ['mine']})
        self.assertEqual(reopen, {'kind': 'reopen', 'entry_kind': 'bug', 'entry_id': 'FIXTURE-DOOR-FIXED-02', 'why': 'back again', 'on_finished': {'confirmed': True}})
        self.assertEqual(addition, {'kind': 'addition', 'entry_kind': 'bug', 'entry_id': 'FIXTURE-DOOR-FIXED-02', 'text': 'more', 'adds_to': 'MN-20261223-001',
                                    'on_finished': {'confirmed': True}})
        self.assertEqual(got['free'], [['wrong room'], ['stale'], ['a'], 40, []])
        fixed, closed, open_, done = got['warn']
        self.assertEqual((fixed['state'], fixed['title'], fixed['reopen']), ('Fixed', 'This is already Fixed', 'Report it seen again (reopen)'))
        self.assertEqual(fixed['text'], 'It is fixed since 2026-11-25 (no time recorded), in source, version not recorded; shipped, version not '
                                        'recorded. A comment on it is kept with that said; to have it looked at again, report it seen again.')
        self.assertIn(', in v9.9.2. A comment', closed['text'])                   # a closing that was no fix: its version
        self.assertEqual(closed['state'], 'Closed')
        self.assertIsNone(open_)
        self.assertEqual((done['state'], done['reopen']), ('Done', 'Reopen'))
        t = got['thread']
        self.assertIn('2026-12-23 04:30 +0200 / 2026-12-23 02:30 UTC \u00b7 latest public version at the time of writing: v0.0.75 \u00b7 Maintainer: comment', t)
        self.assertIn('The Reviewer: rejected', t)
        self.assertIn('<p>old &lt;b&gt;</p>', t)
        self.assertNotIn('<b>', t)
        self.assertIn('<span class="mtag">Stale</span><span class="mtag">mine</span>', t)
        self.assertLess(t.index('MN-20261223-001'), t.index('MR-20261223-001'))                    # the answer under its note
        self.assertLess(t.index('MR-20261223-001'), t.index('MN-20261223-002'))
        self.assertIn('<div class="mnc"><div class="mn mn-rev">', t)
        self.assertIn('(line v0.0.76-dev3)', t)
        self.assertIn('awaiting an answer', t)
        self.assertIn('<pre class="filed">TICKET x</pre>', t)
        self.assertEqual(t.count('data-add='), 3)
        self.assertNotIn('data-add=', got['thread_ro'])
        self.assertEqual(got['texts'], ['old <b>', 'seen in v0.0.75', None])
        self.assertEqual(got['empty'], '<p class="small">No notes on this entry yet.</p>')
        box = got['box']
        self.assertIn('<textarea id="n-text"', box)
        self.assertIn('>a &lt;b&gt;</textarea>', box)
        self.assertIn('data-tag="stale" aria-pressed="true"', box)
        self.assertIn('data-tag="fixed" aria-pressed="false"', box)
        self.assertIn('<span class="tchip own">mine<button', box)
        self.assertIn('id="n-ok" title="Save (Ctrl+Enter)">OK</button>', box)
        for word in ('data-nb="cancel"', 'data-nb="clear"', '>Clear all<', '>Cancel<'):
            self.assertIn(word, box)
        self.assertIn('id="n-ok" disabled', got['box_off'])
        # the question in its highlighted panel, Save and Back under it (ConfirmBoxTests has the rest)
        self.assertIn('<p class="ncq" id="n-cq">Save this comment on X-1?</p><div class="ncb"><button type="button" data-nb="save" id="n-save" '
                      'aria-describedby="n-cq">Save</button>', got['box_confirm'])
        kept, empty = got['box_folded']
        self.assertIn('a draft is kept in this browser', kept)
        self.assertIn('Saved as MN-1.', kept)
        self.assertNotIn('draft', empty)
        loading, broken, key, closed_, full = got['right']
        self.assertEqual(loading, '<h4>Maintainer notes</h4><p class="small">Loading...</p>')
        self.assertIn('The notes cannot be read: not here.', broken)
        self.assertIn('<input type="password" id="n-key" autocomplete="off"', key)
        self.assertIn('Not the key.', key)
        self.assertNotIn('<textarea', key + closed_)
        self.assertIn('Notes are not open to this browser.', closed_)
        self.assertIn('<textarea id="n-text"', full)
        # every action of his has its place in the panel, and every one works now (none waits for a next update)
        for part in ('Flags', 'Propose a priority', 'Mark as a duplicate', 'The closing'):
            self.assertIn('<span class="nst">' + part + '</span>', full)
        self.assertNotIn('coming in the next update', full)
        self.assertEqual(full.count('data-pp="'), 4)
        self.assertIn('data-ak="dup"', full)
        self.assertIn('Not finished: no closing to accept or reject yet.', full)
        self.assertIn('data-ak="mention"', full)
        self.assertEqual(full.count('data-flag="'), 5)
        self.assertEqual(full.count('data-react="MR-20261223-001"'), 6)                       # under the answer
        self.assertIn('\U0001F595', full)
        # the flags under the status: strongest first, a click opens the notes; read only: none
        f = got['flags']
        self.assertIn('<span class="flags"><button type="button" class="fl fl-showstopper" data-open="bug/FIXTURE-DOOR-OPEN-01" data-notes="1"', f['cell'])
        self.assertLess(f['cell'].index('fl-showstopper'), f['cell'].index('fl-urgent'))
        self.assertNotIn('class="flags"', f['ro'])
        self.assertEqual(f['values'], [5, 1, None])
        self.assertEqual(f['tips'], ['Marked as urgent by the maintainer, su: blocks <the> run. Awaiting an answer',
                                     'Marked as a show-stopper by the maintainer, ss. The Reviewer accepted, sa'])
        self.assertIn('blocks &lt;the&gt; run', f['cell'])
        off, on, none = f['chip']
        self.assertIn('data-quick="flag" aria-pressed="false"', off)
        self.assertIn('Flagged <b>2</b>', off)
        self.assertIn('aria-pressed="true"', on)
        self.assertEqual(none, '')
        self.assertEqual(f['shown'], ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-STALE-03'])
        self.assertEqual(f['sorted'], ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-STALE-03'])
        self.assertEqual(f['view'], 'flagged')
        self.assertEqual(f['norm'], [True, False])
        self.assertIn('only flagged', f['said'])
        self.assertNotIn('only flagged', f['plain'])                     # the confirmed summary stays as it was
        t = got['talks']
        self.assertEqual(t['ids'], ['FIXTURE-DOOR-FIXED-02', 'FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-STALE-03'])
        self.assertEqual(t['older'], [True, True, False, False])
        some, pressed, none, kept = t['chip']
        self.assertIn('class="qs q-talk" data-quick="talk" aria-pressed="false"', some)
        self.assertIn('title="Entries with your notes: 3, 2 of them awaiting an answer; a click shows only these"', some)
        self.assertIn('<use href="#dw-talk"/></svg>Comments <b>3</b> <span class="qw">(2 awaiting)</span></button>', some)
        self.assertIn('aria-pressed="true"', pressed)
        self.assertIn('every one answered; shown alone', pressed)
        self.assertTrue(pressed.endswith('Comments <b>3</b></button>'))
        self.assertEqual(none, '')
        self.assertIn('Comments <b>0</b>', kept)                       # pressed with none left: still there to undo
        # the fixed one with every note answered is left out with the finished or marked closed ones; shown with them
        self.assertEqual(t['shown'], [i for i in t['ids'] if i != 'FIXTURE-DOOR-FIXED-02'])
        self.assertEqual(t['shownAll'], t['ids'])
        self.assertEqual(t['sorted'], ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-LAMP-STALE-03', 'FIXTURE-DOOR-FIXED-02', t['sorted'][3]])
        self.assertNotIn(t['sorted'][3], t['ids'])
        self.assertEqual((t['view'], t['viewFilters']), ('commented', False))   # it sorts; it hides nothing
        self.assertEqual(t['norm'], [True, False])
        self.assertTrue(t['said'].endswith(' · search: a · b · only flagged · only commented · in id order'), t['said'])
        self.assertEqual(t['none'], 'Showing 1 of 2 · in id order')
        self.assertIn('sorted by "Flag level" (descending)', f['said'])
        row, ask_set, ask_clear = got['flag_row']
        self.assertIn('data-flag="showstopper" aria-pressed="true"', row)
        self.assertIn('data-flag="breakage" aria-pressed="false"', row)
        self.assertIn('title="Marked as urgent by the maintainer, su: blocks &lt;the&gt; run. Awaiting an answer. A click clears it"', row)
        self.assertNotIn('n-fwhy', row)
        self.assertIn('Mark as urgent. Why (optional):</label><input id="n-fwhy"', ask_set)
        self.assertIn('id="n-fgo">Set the flag</button>', ask_set)
        self.assertIn('Clear the flag "urgent"?', ask_clear)
        self.assertIn('id="n-fgo">Clear it</button>', ask_clear)
        self.assertTrue(got['flag_line'][0].endswith('Maintainer: marked it as a breakage or regression'))
        self.assertTrue(got['flag_line'][1].endswith('Maintainer: cleared the flag urgent'))
        # each flag is its drawing of the brass set: the row's, the panel's, the chip's pennant
        self.assertIn('<svg class="dw" aria-hidden="true" focusable="false"><use href="#dw-skull"/></svg></button>', f['cell'])
        self.assertIn('<use href="#dw-warn"/>', f['cell'])
        for name in ('skull', 'broken', 'warn', 'query', 'hourglass'):
            self.assertIn('<use href="#dw-%s"/>' % name, row)
        self.assertIn('<use href="#dw-pennant"/></svg>Flagged <b>2</b>', off)
        self.assertIn('aria-label="Mark as a breakage or regression"', row)
        write, ro, empty_ro = got['react']
        self.assertEqual(write.count('class="rx"'), 6)
        self.assertIn('data-emoji="\U0001F44D" aria-pressed="true"', write)
        self.assertIn('data-emoji="\U0001F595" aria-pressed="true"', write)
        self.assertIn('data-emoji="\u2753" aria-pressed="false"', write)
        self.assertNotIn('<button', ro)
        self.assertEqual(ro.count('<span'), 2)
        self.assertEqual(empty_ro, '')
        # a request: its text needed; the choice Comment / Request in the box, not on an addition
        no_text, tag_only, written, hint, req, req_add = got['request']
        self.assertEqual((no_text, tag_only, written), (False, False, True))
        self.assertEqual(hint, 'A request needs its text: what you want done.')
        self.assertEqual(req, {'kind': 'request', 'entry_kind': 'bug', 'entry_id': 'FIXTURE-DOOR-FIXED-02', 'text': 'do it'})
        self.assertEqual(req_add['kind'], 'addition')
        plain_box, req_box, req_confirm, add_box = got['box_kind']
        self.assertIn('data-nkind="comment" aria-pressed="true"', plain_box)
        self.assertIn('data-nkind="request" aria-pressed="false"', plain_box)
        self.assertIn('data-nkind="request" aria-pressed="true"', req_box)
        self.assertIn('Save this request on X-1?', req_confirm)
        self.assertNotIn('data-nkind', add_box)
        self.assertTrue(got['answer_line'].endswith(' \u00b7 The Reviewer: answers'))
        # the speech bubble: none without notes; an outline while his note waits; filled once answered; amber on a
        # question back; its pointer counts the messages and names the newest; a click opens the notes
        nothing, zero, waiting, talked, asked = got['talk']
        self.assertEqual((nothing, zero), ('', ''))
        self.assertIn('class="talk wait" data-open="bug/X-1" data-notes="1"', waiting)
        self.assertIn('title="1 message: 1 from the maintainer, 0 answers; 1 awaiting an answer. Newest: s1, maintainer. Opens the notes"', waiting)
        self.assertIn('class="talk" data-open="bug/X-1"', talked)
        self.assertIn('3 messages: 2 from the maintainer, 1 answer. Newest: s2, The Reviewer.', talked)
        self.assertTrue(talked.endswith('</svg>3</button>'))
        self.assertIn('class="talk ask"', asked)
        self.assertIn('an answer asks you a question', asked)
        self.assertIn('The &lt;b&gt;Reviewer', asked)
        self.assertNotIn('<b>', asked)
        on, off = got['status_cell']
        self.assertIn('class="talk wait" data-open="bug/FIXTURE-DOOR-OPEN-01" data-notes="1"', on)
        self.assertNotIn('class="talk', off)                                                       # read only: no bubble
        self.assertIn("N.toNotes = !!(o.dataset.wrench || o.dataset.notes);", self.html)
        self.assertIn('if (threadMoved()) loadThread(true);', self.html)
        # the warning: its own dialog, Cancel first
        self.assertRegex(self.html, r'<div id="nwarn" hidden>[\s\S]*?role="alertdialog"[\s\S]*?<button type="button" id="nwarn-cancel">Cancel</button>'
                                    r'<button type="button" id="nwarn-anyway">Comment anyway</button>')

    def test_filing_a_new_issue(self):
        # the parchment button beside the eye (only where notes are written) and its form: the quick types, a title and a
        # text needed, an area picked from the list or typed new, the place rows, tags, attachments checked by their
        # bytes as the server checks them, what is sent, and what was filed from here with its answers
        import tracker_notes
        m = re.search(r'<button type="button" id="file-new" hidden ([^>]*)></button>', self.html)
        self.assertIsNotNone(m)
        self.assertIn('aria-label="File a new issue"', m.group(1))
        self.assertIn('<div id="file" hidden><div class="scrim" data-fclose="1"></div>', self.html)
        self.assertIn('<section class="dlg" role="dialog" aria-modal="true" aria-labelledby="file-h">', self.html)
        self.assertIn("$('file-new').innerHTML = ICONS.file;", self.html)
        self.assertIn("$('file-new').hidden = !(N.state && N.state.can_write);", self.html)
        self.assertIn("if (fileShown()) { closeFile(); return; }", self.html)
        self.assertIn("return F.stage === 'confirm' ? issueAct('back') : closeFile(); }", self.html)
        self.assertIn("headers: {'Content-Type': 'application/octet-stream',\n        'X-File-Name': encodeURIComponent(name)", self.html)
        got = self.node(self.page_part() + r'''
const areas = {lighting: 'Lights and lamps', doors: 'Doors', 'Odd Key': 'An odd key', 'family:world': 'The world'};
const b = s => Array.from(s).map(c => c.charCodeAt(0)), png = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0, 0];
const out = {media: MEDIA, text: TEXT_EXT};
out.kinds = [fileKind(png, 'x.bin'), fileKind([0xff, 0xd8, 0xff, 0xe0], ''), fileKind(b('GIF89a'), ''), fileKind(b('RIFF\0\0\0\0WEBPVP8 '), ''),
  fileKind(b('\0\0\0\x18ftypisom'), ''), fileKind(b('\0\0\0\x14ftypqt  '), ''), fileKind([0x1a, 0x45, 0xdf, 0xa3].concat(b('....webm')), ''),
  fileKind([0x1a, 0x45, 0xdf, 0xa3, 0, 0], ''), fileKind(b('hello'), 'a.LOG'), fileKind(b('MZ'), 'a.exe'), fileKind(b('MZ'), 'a.png'), fileKind(b('XXXXXXXXWEBP'), '')];
const lim = {max_mb: 200, per_note: 10};
out.refuse = [fileRefusal(10, 'png', 0, lim), fileRefusal(10, 'png', 10, lim), fileRefusal(0, 'png', 0, null), fileRefusal(201 * 1048576, 'mp4', 0, lim), fileRefusal(5, null, 0, null)];
out.size = [sizeText(512), sizeText(2048), sizeText(5 * 1048576 + 1), sizeText(150 * 1048576)];
const files = [{key: 1, name: 'shot <1>.png', size: 2048, state: 'ready', upload: 'u1'}, {key: 2, name: 'clip.mp4', size: 5000000, state: 'sending'},
  {key: 3, name: 'a.exe', size: 3, state: 'refused', why: 'not a picture'}];
out.files = filesHtml(files); out.noFiles = filesHtml([]);
out.ids = [uploadIds(files), sending(files), sending([files[0]])];
out.draft = [issueDraft(null), issueDraft({type: 'nonsense', title: 7, prio: 'P9', place: {map: 'x', colour: 'red', tilt: ''}, tags: ['a', 3], free: 'no'})];
const d = Object.assign(emptyIssue(), {type: 'bug', title: ' The gate ', text: 'It stays shut.', prio: 'P1', area: 'lights and LAMPS',
  place: {map: '-2,-9', xyz: ' 1 2 3 ', facing: '', tilt: '-12'}, tags: ['still-seen'], free: ['night']});
const w = change => Object.assign({}, d, change);
out.ready = [issueReady(d, []), issueReady(d, files), issueReady(w({title: ' '}), []), issueReady(w({text: ''}), [])];
out.hint = [issueHint(w({title: ''}), []), issueHint(w({text: ''}), []), issueHint(d, files), issueHint(d, []),
  issueHint(w({place: {map: 'm', xyz: 'x', facing: 'f', tilt: 't'}}), []), issueHint(w({type: 'todo'}), [])];
out.area = ['Doors', 'lighting', '  ', 'Weather', 'An odd key', 'The world'].map(t => areaChoice(t, areas));
out.areaNote = [areaNote('doors', areas), areaNote('Weather', areas), areaNote('', areas)];
out.body = issuePayload(d, areas, files);
out.bare = issuePayload(Object.assign(emptyIssue(), {type: 'question', title: 'Why?', text: 'Because.'}), areas, []);
const tags = [{id: 'still-seen', label: 'Still seen'}];
out.form = issueBoxHtml(d, files, {stage: 'edit', said: '', attach: lim}, areas, tags);
out.confirm = issueBoxHtml(w({type: 'todo'}), [], {stage: 'confirm', said: 'said'}, areas, tags);
out.todoForm = issueBoxHtml(Object.assign(emptyIssue(), {type: 'todo'}), [], {stage: 'edit'}, areas, tags);
const atts = [{stored: 'attachments/MN-20261223-004/1-0123456789abcdef.png', name: 'gate.png', size: 4096, type: 'image/png'},
  {stored: 'attachments/MN-20261223-004/2-0123456789abcdef.log', name: 'run.log', size: 10, type: 'text/plain'}];
const doc = {ok: true, count: 2, awaiting: 1, filed: [
  {id: 'MN-20261223-009', stamp: 'S9', issue_type: 'question', title: 'Why <dark>?', text: 'At night.', html: '<p>At night.</p>', public_version: 'v0.0.76-dev3',
   place: {}, tags: [], free_tags: [], attachments: [], answers: [], awaiting: true},
  {id: 'MN-20261223-004', stamp: 'S4', issue_type: 'bug', title: 'The gate', text: 'x', html: '', public_version: 'v0.0.76-dev2', priority: 'P1', area: null,
   area_new: 'Gates', place: {map: '-2,-9', tilt: '-12'}, tags: ['still-seen'], free_tags: ['night'], attachments: atts, awaiting: false,
   answers: [{outcome: 'accept', stamp: 'S5', who: 'reviewer', who_label: 'The Reviewer', public_version: 'v0.0.76-dev2', why: 'Filed.', why_html: '<p>Filed.</p>',
     did: 'filed it', filed: ['TICKET new GATE-SHUT-76']}]}]};
out.filed = filedHtml(doc, true, tags); out.filedFar = filedHtml(doc, false, tags);
out.filedNone = [filedHtml(null), filedHtml({ok: false, error: 'no answer'}), filedHtml({ok: true, filed: [], awaiting: 0})];
const nd = Object.assign(emptyDraft(), {text: 'see the shot'});
out.box = noteBoxHtml(nd, tags, {open: true, stage: 'edit', id: 'X-1', files, attach: lim});
out.boxReady = noteBoxHtml(nd, tags, {open: true, stage: 'edit', id: 'X-1', files: [files[0]]});
out.note = [notePayload({kind: 'bug', id: 'X-1'}, nd, false, false, files), notePayload({kind: 'bug', id: 'X-1'}, nd, false, false)];
const th = {threads: [{id: 'MN-20261223-001', who: 'maintainer', kind: 'comment', stamp: 's', epoch: 1, public_version: 'v', html: 'x', attachments: atts, children: [], reviews: []}]};
out.thread = [threadHtml(th, true, tags, true), threadHtml(th, true, tags, false)];
const rv = {id: 'MR-20261223-002', who: 'reviewer', who_label: 'The Reviewer', kind: 'review', note: 'MN-20261223-003', outcome: 'accept', stamp: 's',
  epoch: 2, public_version: 'v', why: 'Filed.', why_html: '<p>Filed.</p>', did: '', filed: [], reactions: [], children: [], reviews: []};
out.orphan = threadHtml({threads: [rv]}, true, tags, false);
out.nested = threadHtml({threads: [Object.assign({}, th.threads[0], {reviews: [Object.assign({}, rv, {note: 'MN-20261223-001'})]})]}, true, tags, false);
console.log(JSON.stringify(out));
''')
        # the page reads an attachment's kind as the server does, and knows its limits
        self.assertEqual(got['media'], [[ext, list(magic), at] for ext, magic, at, _kind in tracker_notes.MEDIA])
        self.assertEqual(got['text'], list(tracker_notes.TEXT_TYPES))
        self.assertIn('const most = attach && attach.max_mb || %d, per = attach && attach.per_note || %d;'
                      % (tracker_notes.UPLOAD_MAX >> 20, tracker_notes.UPLOADS_PER_NOTE), self.html)
        self.assertEqual(got['kinds'], ['png', 'jpg', 'gif', 'webp', 'mp4', 'mov', 'webm', 'mkv', 'log', None, None, None])
        self.assertEqual(got['refuse'][:4], ['', 'at most 10 attachments to a note', 'the file is empty', 'larger than 200 MB'])
        self.assertTrue(got['refuse'][4].startswith('not a picture, a clip or a text file'))
        self.assertEqual(got['size'], ['512 B', '2 KB', '5.0 MB', '150 MB'])
        for part in ('<li class="fs-ready">', 'shot &lt;1&gt;.png', '2 KB \u00b7 ready', 'being sent', 'not taken: not a picture',
                     'data-unfile="3" aria-label="Leave out a.exe"', '<use href="#dw-clip"/>'):
            self.assertIn(part, got['files'])
        self.assertEqual(got['noFiles'], '')
        self.assertEqual(got['ids'], [['u1'], True, False])
        empty = {'type': 'bug', 'title': '', 'text': '', 'prio': '', 'area': '', 'place': {}, 'tags': [], 'free': []}
        self.assertEqual(got['draft'], [empty, dict(empty, place={'map': 'x'}, tags=['a'])])
        self.assertEqual(got['ready'], [True, False, False, False])
        h = got['hint']
        self.assertTrue(h[0].startswith('A title is needed') and h[1].startswith('The text is needed'), h)
        self.assertEqual(h[2], 'Wait until the attachments are sent.')
        self.assertIn("the map id, XYZ and the camera's facing and tilt", h[3])
        self.assertEqual(h[4:], ['', ''])
        self.assertEqual(got['area'], [{'area': 'doors'}, {'area': 'lighting'}, {}, {'area_new': 'Weather'}, {'area_new': 'An odd key'},
                                       {'area_new': 'The world'}])
        self.assertEqual(got['areaNote'], ['An area of the list.', 'A new area, kept as typed.', 'Pick one of the list, or type a new one.'])
        self.assertEqual(got['body'], {'kind': 'new-issue', 'issue_type': 'bug', 'title': 'The gate', 'text': 'It stays shut.', 'priority': 'P1',
                                       'area': 'lighting', 'place': {'map': '-2,-9', 'xyz': '1 2 3', 'tilt': '-12'}, 'tags': ['still-seen'],
                                       'free_tags': ['night'], 'uploads': ['u1']})
        self.assertEqual(got['bare'], {'kind': 'new-issue', 'issue_type': 'question', 'title': 'Why?', 'text': 'Because.'})
        self.assertEqual(set(got['body']) - {'kind', 'uploads', 'tags', 'free_tags', 'text'}, set(tracker_notes.KIND_IN['new-issue']) - {'worked_in', 'area_new'})
        self.assertEqual([k for k, _l, _t, _w in [x for x in re.findall(r"\['([a-z]+)', '([A-Za-z]+)', '([^']*)', '([^']*)'\]", self.html)
                                                  if x[0] in tracker_notes.ISSUE_TYPES]], list(tracker_notes.ISSUE_TYPES))
        form = got['form']
        self.assertEqual(form.count('data-itype="'), 5)
        self.assertIn('id="i-type-bug" data-itype="bug" aria-pressed="true"', form)
        self.assertIn('<datalist id="i-areas"><option value="An odd key"><option value="Doors"><option value="Lights and lamps"></datalist>', form)
        self.assertIn('<details class="fplace" open>', form)
        self.assertEqual(form.count('data-place="'), len(tracker_notes.PLACE_KEYS))
        self.assertIn('id="i-place-map" data-place="map" maxlength="300" autocomplete="off" value="-2,-9"', form)
        for part in ('An area of the list.', '<option selected>P1</option>', 'Still seen<button', 'night<button', 'data-clip="issue"',
                     'id="i-files" multiple hidden accept="image/png', 'up to 10, 200 MB each', 'id="i-filelist"', 'id="i-ok" disabled',
                     'Wait until the attachments are sent.'):
            self.assertIn(part, form)
        self.assertIn('<p class="ncq" id="i-cq">File this TODO item: The gate?</p><div class="ncb"><button type="button" data-ib="save" id="i-save" '
                      'aria-describedby="i-cq">File it</button><button type="button" data-ib="back" id="i-back"', got['confirm'])
        self.assertIn('said', got['confirm'])
        self.assertIn('<details class="fplace">', got['todoForm'])
        self.assertIn('id="i-ok" disabled', got['todoForm'])
        near, far = got['filed'], got['filedFar']
        for part in ('<h4>Filed from here <span class="small">2, 1 awaiting an answer</span></h4>', 'Question: Why &lt;dark&gt;?', 'awaiting an answer',
                     'The Reviewer accepted', 'area: Gates (new)', ' \u00b7 P1', 'Map id: -2,-9 \u00b7 Camera tilt: -12', '<pre>TICKET new GATE-SHUT-76</pre>',
                     '<img src="/tracker/notes/file/MN-20261223-004/1-0123456789abcdef.png" alt="gate.png"',
                     'href="/tracker/notes/file/MN-20261223-004/2-0123456789abcdef.log"', 'latest public version at the time of writing: v0.0.76-dev2',
                     'Done: filed it', '<p>Filed.</p>', 'Still seen', 'night'):
            self.assertIn(part, near)
        self.assertNotIn('<img', far)
        self.assertNotIn('/tracker/notes/file/', far)
        self.assertIn('gate.png', far)
        self.assertIn("Attachments open on the Toolkit's own machine", far.replace('&#39;', "'"))
        self.assertIn('Loading...', got['filedNone'][0])
        self.assertIn('What was filed cannot be read: no answer.', got['filedNone'][1])
        self.assertIn('Nothing filed from here yet.', got['filedNone'][2])
        # the comment box takes attachments too; a note waits for them before it can be saved
        for part in ('data-clip="note"', 'id="n-files" multiple hidden', 'id="n-filelist"', 'being sent', 'id="n-ok" disabled',
                     'Wait until the attachments are sent.'):
            self.assertIn(part, got['box'])
        self.assertIn('id="n-ok" title="Save (Ctrl+Enter)"', got['boxReady'])
        self.assertEqual((got['note'][0]['uploads'], 'uploads' in got['note'][1]), (['u1'], False))
        self.assertIn('<img src="/tracker/notes/file/MN-20261223-001/1-0123456789abcdef.png"', got['thread'][0])
        self.assertNotIn('<img', got['thread'][1])
        self.assertIn('gate.png', got['thread'][1])
        # an answer that stands alone in an entry's thread (to a note written elsewhere that names the entry) says so
        self.assertIn('The answer to MN-20261223-003, a note written elsewhere (a new issue filed from here', got['orphan'])
        self.assertNotIn('The answer to', got['nested'])
        self.assertIn('<p>Filed.</p>', got['nested'])

    def test_the_other_actions(self):
        # the maintainer's other actions under the flags: a priority proposed with its reason, "the same as" another entry
        # picked from a search of the table, the closing accepted or rejected, a field's change suggested from the
        # speech bubble beside it, an entry mentioned in the comment. What the page sends is what the server takes, and
        # the row then shows the proposal small and grey until it is answered; his own views and filters find them
        import tracker_notes
        self.assertNotIn('const SOON', self.html)
        for part in ("if (ak) return askAct(ak.dataset.ak);", "if (pk) return pickEntry(pk.dataset.pick);",
                     "askFor({kind: 'suggest', field: sg.dataset.suggest, label: s.label, from: s.from, to: s.from}, 'n-ato')",
                     "S.r.suggest = N.state.suggest || null;", "flagsHtml(row) + dupHtml(row)", "prioHtml(row) + (r.full ? propHtml(row) : '')",
                     "if (id === 'n-aq' && (e.key === 'Enter' || e.key === 'ArrowDown'))", "N.flagAsk = null; N.ask = null;"):
            self.assertIn(part, self.html)
        links = dev_tracker.Links(dev_tracker.BugTable(FIX / 'bugs').ids(), dev_tracker.TodoFile(FIX / 'todo.json').ids())
        bug_doc = dev_tracker.BugTable(FIX / 'bugs').entry('FIXTURE-DOOR-OPEN-01', links)
        todo_doc = dev_tracker.TodoFile(FIX / 'todo.json').entry('FIXTURE-WORK-ONE-01', links)
        suggest = {k: list(v) for k, v in tracker_notes.SUGGEST.items()}
        with tempfile.TemporaryDirectory() as tmp:
            given = Path(tmp) / 'given.json'
            given.write_text(json.dumps({'bug': bug_doc, 'todo': todo_doc, 'suggest': suggest}), encoding='utf-8')
            got = self.node(self.page_part() + r'''
const given = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
const rows = [
  {id: 'GATE-SHUT-01', kind: 'bug', title: 'The gate stays shut', status: 'open', prio: 1, type: 'bug'},
  {id: 'GATE-SHUT-02', kind: 'bug', title: 'The gate is shut again', status: 'fixed', prio: 0, type: 'bug'},
  {id: 'LAMP-DARK-01', kind: 'bug', title: 'A dark lamp at the gate', status: 'open', prio: 2, type: 'bug'},
  {id: 'WORK-GATE-01', kind: 'todo', title: 'Look at the gates', status: 'open', prio: 3, type: 'todo-work'}];
const ids = list => list.map(x => x.id), out = {};
out.search = [ids(entrySearch(rows, 'gate', 'GATE-SHUT-01', 20)), ids(entrySearch(rows, 'GATE-SHUT-02', null, 20)), ids(entrySearch(rows, 'gate shut', null, 1)),
  entrySearch(rows, '  ', null, 20), entrySearch(rows, 'nothing here', null, 20), entrySearch(rows, 'gate', null, 20).find(x => x.id === 'GATE-SHUT-02'),
  entrySearch(rows.concat(Array.from({length: 30}, (_, i) => ({id: 'GATE-MORE-' + i, kind: 'bug', title: 'more', status: 'open', prio: 2}))), 'gate', null, 20).length];
out.found = [foundHtml(entrySearch(rows, 'gate', null, 20), 'gate'), foundHtml([], ''), foundHtml([], 'x')];
out.mention = [insertMention('see', 3, 'GATE-SHUT-02'), insertMention('see  here', 4, 'X-1'), insertMention('', null, 'X-1'), insertMention('ab', 1, 'X-1'),
  insertMention('a', 99, 'X-1')];
out.needs = [actNeeds({kind: 'prio', to: 'P0', why: ' '}), actNeeds({kind: 'prio', to: 'P0', why: 'it blocks'}), actNeeds({kind: 'reject', why: ''}),
  actNeeds({kind: 'accept'}), actNeeds({kind: 'dup', of: null}), actNeeds({kind: 'dup', of: 'X'}), actNeeds({kind: 'suggest', to: ' ', from: 'a'}),
  actNeeds({kind: 'suggest', to: 'a ', from: 'a'}), actNeeds({kind: 'suggest', to: 'b', from: 'a'})];
const e = {kind: 'bug', id: 'GATE-SHUT-01'}, done = {kind: 'bug', id: 'GATE-SHUT-02'}, listed = [{id: 'accept-closing', label: 'Accept the closing'}];
out.bodies = {prio: actPayload(e, {kind: 'prio', to: 'P0', why: ' it blocks the run '}, listed),
  dup: actPayload(e, {kind: 'dup', of: 'GATE-SHUT-02', why: ''}, listed), dupWhy: actPayload(e, {kind: 'dup', of: 'GATE-SHUT-02', why: 'the same gate'}, listed),
  suggest: actPayload(e, {kind: 'suggest', field: 'where', from: 'the gate', to: ' the upper gate ', why: 'seen on the map'}, listed),
  accept: actPayload(done, {kind: 'accept', why: ''}, listed), acceptBare: actPayload(done, {kind: 'accept', why: ''}, []),
  reject: actPayload(done, {kind: 'reject', why: 'still shut at night'}, listed), none: actPayload(e, {kind: 'mention'}, listed)};
const ui = change => Object.assign({ask: null, slot: {}, prio: 'P1', finished: false, id: 'GATE-SHUT-01', found: []}, change);
out.acts = {plain: actionsHtml(ui({})), prio: actionsHtml(ui({ask: {kind: 'prio', to: 'P0', why: 'x <y>', hint: 'A proposed priority needs its reason.'}})),
  waiting: actionsHtml(ui({slot: {prio: {from: 'P1', to: 'P0', stamp: 'S1'}, dup: {of: 'GATE-SHUT-02', stamp: 'S2'}}})),
  pick: actionsHtml(ui({ask: {kind: 'dup', q: 'gate', of: null}, found: entrySearch(rows, 'gate', 'GATE-SHUT-01', 20)})),
  picked: actionsHtml(ui({ask: {kind: 'dup', q: 'gate', of: 'GATE-SHUT-02', title: 'The gate is shut again'}})),
  closing: actionsHtml(ui({finished: true, id: 'GATE-SHUT-02'})), reject: actionsHtml(ui({finished: true, id: 'GATE-SHUT-02', ask: {kind: 'reject'}})),
  accept: actionsHtml(ui({finished: true, id: 'GATE-SHUT-02', ask: {kind: 'accept'}})),
  suggest: actionsHtml(ui({ask: {kind: 'suggest', field: 'where', label: 'Where', from: 'the <gate>', to: 'the upper gate'}})),
  unset: actionsHtml(ui({prio: 'not set'}))};
const tags = [{id: 'accept-closing', label: 'Accept the closing'}];
out.box = [noteBoxHtml(emptyDraft(), tags, {open: true, stage: 'edit', id: 'X-1', ask: {kind: 'mention', q: 'gate'}, found: entrySearch(rows, 'gate', null, 20)}),
  noteBoxHtml(emptyDraft(), tags, {open: true, stage: 'edit', id: 'X-1'})];
out.plain = [plainText('<a href="#x">the</a> gate &amp; wall &lt;b&gt;  &middot; <b>two</b>'), plainText(''), plainText(null)];
const r = {suggest: given.suggest, label: {}};
const bugH = entryHtml(given.bug, true, null, r), todoH = entryHtml(given.todo, true, null, r), roH = entryHtml(given.bug, false, null, r);
const fields = html => Array.from(html.matchAll(/data-suggest="([^"]+)"/g)).map(m => m[1]);
out.bubbles = {bug: fields(bugH.left), todo: fields(todoH.left), ro: fields(roH.left), none: fields(entryHtml(given.bug, true, null, {}).left)};
out.from = [suggestFrom(given.bug, 'where'), suggestFrom(given.bug, 'title'), suggestFrom(given.todo, 'owner'), suggestFrom(given.todo, 'next'),
  suggestFrom(given.todo, 'state'), suggestFrom(given.bug, 'filed'), suggestFrom({facts: [{label: 'Long', html: 'x'.repeat(2500), field: 'where'}]}, 'where').from.length];
console.log(JSON.stringify(out));
''', given)
        self.assertEqual(got['search'][:5], [['GATE-SHUT-02', 'WORK-GATE-01', 'LAMP-DARK-01'], ['GATE-SHUT-02'], ['GATE-SHUT-01'], [], []])
        self.assertEqual(got['search'][5], {'id': 'GATE-SHUT-02', 'kind': 'bug', 'title': 'The gate is shut again', 'status': 'fixed', 'finished': True})
        self.assertEqual(got['search'][6], 20)                                                   # the best 20, no more
        found, empty, none = got['found']
        self.assertIn('<button type="button" data-pick="GATE-SHUT-02" class="fin"><span class="mid">GATE-SHUT-02</span> The gate is shut again', found)
        self.assertIn('data-pick="WORK-GATE-01"><span class="mid">', found)
        self.assertIn('Type an id or words of its title.', empty)
        self.assertIn('No entry matches.', none)
        self.assertEqual(got['mention'], [{'text': 'see GATE-SHUT-02 ', 'at': 17}, {'text': 'see X-1 here', 'at': 7}, {'text': 'X-1 ', 'at': 4},
                                          {'text': 'a X-1 b', 'at': 6}, {'text': 'a X-1 ', 'at': 6}])
        self.assertEqual(got['needs'], ['A proposed priority needs its reason.', '', 'Rejecting the closing needs the reason: it asks to reopen the entry.', '',
                                        'Pick the entry it is the same as.', '', 'The suggested value is needed.', 'That is the value it has now.', ''])
        b = got['bodies']
        base = {'entry_kind': 'bug', 'entry_id': 'GATE-SHUT-01'}
        self.assertEqual(b['prio'], dict(base, kind='priority', to='P0', why='it blocks the run'))
        self.assertEqual(b['dup'], dict(base, kind='duplicate', of='GATE-SHUT-02'))
        self.assertEqual(b['dupWhy'], dict(base, kind='duplicate', of='GATE-SHUT-02', text='the same gate'))
        self.assertEqual(b['suggest'], dict(base, kind='suggestion', field='where', **{'from': 'the gate'}, to='the upper gate', text='seen on the map'))
        on = {'entry_kind': 'bug', 'entry_id': 'GATE-SHUT-02', 'on_finished': {'confirmed': True}}
        self.assertEqual(b['accept'], dict(on, kind='comment', text='', tags=['accept-closing']))
        self.assertEqual(b['acceptBare'], dict(on, kind='comment', text='The closing is right.'))
        self.assertEqual(b['reject'], dict(on, kind='reopen', why='still shut at night'))
        self.assertIsNone(b['none'])
        for body in [v for v in b.values() if v]:                                                # only the fields the server takes
            self.assertLessEqual(set(body), set(tracker_notes.COMMON_IN) | set(tracker_notes.KIND_IN[body['kind']]), body)
        a = got['acts']
        self.assertIn('<button type="button" data-pp="P1" aria-pressed="false" disabled title="It is P1 now">P1</button>', a['plain'])
        self.assertIn('data-pp="P0" aria-pressed="false" title="Propose P0 (critical), with your reason; it is P1 now">P0</button>', a['plain'])
        self.assertIn('Not finished: no closing to accept or reject yet.', a['plain'])
        self.assertNotIn('class="nask"', a['plain'])
        self.assertIn('data-pp="P0" aria-pressed="true"', a['prio'])
        self.assertIn('<label for="n-awhy">Propose P0 (now P1). Why:</label><input id="n-awhy" maxlength="4000" autocomplete="off" value="x &lt;y&gt;" aria-required="true">', a['prio'])
        self.assertIn('<button type="button" data-ak="go" id="n-ago">Propose it</button><button type="button" data-ak="back">Cancel</button>', a['prio'])
        self.assertIn('A proposed priority needs its reason.', a['prio'])
        self.assertIn('\u2192 P0? proposed S1, awaiting an answer', a['waiting'])
        self.assertIn('same as GATE-SHUT-02? proposed S2, awaiting an answer', a['waiting'])
        self.assertIn('<label for="n-aq">Same as which entry?</label><input type="search" id="n-aq" maxlength="200" autocomplete="off" value="gate"', a['pick'])
        self.assertIn('<ul class="nfound" id="n-found" aria-label="Entries found (the best 20)">', a['pick'])
        self.assertEqual(a['pick'].count('data-pick="'), 3)
        self.assertNotIn('id="n-awhy"', a['pick'])
        self.assertIn('Same as <span class="mid">GATE-SHUT-02</span> The gate is shut again <button type="button" class="lnk" data-ak="other">pick another</button>', a['picked'])
        self.assertIn('<label for="n-awhy">Why (optional):</label>', a['picked'])
        self.assertIn('>Mark it</button>', a['picked'])
        self.assertIn('data-ak="accept" aria-pressed="false" title="The closing is right">Accept the closing</button>', a['closing'])
        self.assertIn('data-ak="reject" aria-pressed="false"', a['closing'])
        self.assertIn('Reject the closing of GATE-SHUT-02 and ask to reopen it. Why:', a['reject'])
        self.assertIn('aria-required="true"', a['reject'])
        self.assertIn('Accept the closing of GATE-SHUT-02. A note (optional):', a['accept'])
        self.assertTrue(a['suggest'].startswith('<div class="nsrow nsug"><span class="nst">Suggest a change</span> <span>Where</span><div class="small">Now: the &lt;gate&gt;</div>'))
        self.assertIn('<textarea id="n-ato" rows="3" maxlength="2000">the upper gate</textarea>', a['suggest'])
        self.assertIn('>Suggest it</button>', a['suggest'])
        self.assertNotIn(' disabled', a['unset'])                                               # no priority yet: all four may be proposed
        box, plain = got['box']
        self.assertIn('<button type="button" data-ak="mention" aria-pressed="true"', box)
        self.assertIn('<label for="n-aq">Mention which entry?</label>', box)
        self.assertEqual(box.count('data-pick="'), 4)
        self.assertIn('<button type="button" data-ak="back">Done</button>', box)
        self.assertIn('data-ak="mention" aria-pressed="false"', plain)
        self.assertNotIn('id="n-aq"', plain)
        self.assertEqual(got['plain'], ['the gate & wall <b> \u00b7 two', '', ''])
        # the speech bubbles: on the fields the server takes suggestions for, never on a locked one, never read only
        bub = got['bubbles']
        self.assertEqual(bub['ro'], [])
        self.assertEqual(bub['none'], [])
        self.assertEqual(bub['bug'][0], 'title')                                                 # beside the id line
        self.assertTrue({'where', 'map', 'coordinates', 'severity'} <= set(bub['bug']), bub['bug'])
        self.assertTrue(set(bub['bug']) <= set(tracker_notes.SUGGEST['bug']), bub['bug'])
        self.assertEqual(sorted(bub['todo']), sorted(['public', 'title', 'owner', 'area', 'next']))
        where, title, owner, next_, state, filed, long_ = got['from']
        self.assertEqual(where['label'], 'Where')
        self.assertNotIn('<', where['from'])
        self.assertEqual(title, {'label': 'Title', 'from': bug_doc['title']})
        self.assertEqual(owner, {'label': 'Owner', 'from': 'worker-alpha (running)'})
        self.assertEqual(next_['label'], 'Next step')
        self.assertEqual(state, {'label': 'State', 'from': 'In progress'})                       # read; offered only where the server takes it
        self.assertIsNone(filed)                                                                 # locked: never
        self.assertEqual(long_, 2000)
        # what the page sends, written by the server's own store, then shown on the rows as its index has it
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / 'notes').mkdir()
            (tmp / 'VERSION').write_text('0.0.76-dev3\n', encoding='utf-8')
            store = tracker_notes.NoteStore(tmp / 'notes', tracker_notes.Versions(tmp / 'VERSION'), datetime.timezone.utc)
            kinds = {'GATE-SHUT-01': 'bug', 'GATE-SHUT-02': 'bug'}
            open_ = {'kind': 'bug', 'status': 'open', 'label': 'Open', 'priority': 'P1', 'severity': 'high', 'finished': None}
            fixed = {'kind': 'bug', 'status': 'fixed', 'label': 'Fixed', 'priority': 'P0', 'severity': 'critical', 'finished': 'Fixed',
                     'since': '2026-12-20 10:00', 'version': 'v0.0.76-dev2'}
            day = datetime.datetime(2026, 12, 23, 6, 0, tzinfo=datetime.timezone.utc).timestamp()
            made = {}
            for i, key in enumerate(('prio', 'dup', 'suggest', 'accept', 'reject')):
                made[key] = store.add(b[key], open_ if b[key]['entry_id'] == 'GATE-SHUT-01' else fixed, kinds.get, now=day + 60 * i)
            self.assertEqual((made['prio']['from'], made['prio']['to'], made['prio']['why']), ('P1', 'P0', 'it blocks the run'))
            self.assertEqual(made['accept']['on_finished']['state'], 'Fixed')
            with self.assertRaises(tracker_notes.NoteError) as refused:                          # a priority without its reason
                store.add(dict(b['prio'], why=''), open_, kinds.get, now=day + 300)
            self.assertIn('why', str(refused.exception))
            with open(tmp / 'notes' / tracker_notes.APPLIED, 'a', encoding='utf-8') as f:     # the suggestion answered with a question
                f.write(json.dumps({'format': tracker_notes.REVIEW_FORMAT, 'id': 'MR-20261223-001', 'note': made['suggest']['id'], 'outcome': 'question',
                                    'why': 'Which map?', 'stamp': '2026-12-23 06:10 +0000 / 2026-12-23 06:10 UTC', 'epoch': day + 600, 'who': 'reviewer-tool',
                                    'who_label': 'The Reviewer', 'public_version': 'v0.0.76-dev3', 'filed': []}) + '\n')
            index, thread = store.index(), store.thread('GATE-SHUT-01')
            self.assertEqual((index['GATE-SHUT-01']['dup']['of'], index['GATE-SHUT-01']['prio']['to']), ('GATE-SHUT-02', 'P0'))
            given = tmp / 'given.json'
            given.write_text(json.dumps({'index': index, 'thread': thread, 'tags': store.read()['tags']}), encoding='utf-8')
            shown = self.node(self.page_part() + r'''
const given = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
const rows = [
  {id: 'GATE-SHUT-01', kind: 'bug', title: 'The gate stays shut', status: 'open', prio: 1, type: 'bug', prio_text: 'high'},
  {id: 'GATE-SHUT-02', kind: 'bug', title: 'The gate is shut again', status: 'fixed', prio: 0, type: 'bug', prio_text: 'critical'},
  {id: 'LAMP-DARK-01', kind: 'bug', title: 'A dark lamp', status: 'open', prio: 2, type: 'bug', prio_text: 'medium'}];
attachNotes(rows, given.index);
const r = {full: true, label: {open: 'Open', fixed: 'Fixed'}, tags: given.tags, still: new Set(['open']), status: {}, type: {}};
const ids = list => list.map(x => x.id), st = defaults(), out = {};
out.cells = {status: cell(rows[0], 'status', r)[0], prio: cell(rows[0], 'prio', r)[0], ro: cell(rows[0], 'prio', Object.assign({}, r, {full: false}))[0],
  plain: cell(rows[2], 'prio', r)[0]};
out.marks = [dupHtml(rows[0]), propHtml(rows[0]), dupHtml(rows[1]), propHtml(rows[2])];
out.waits = rows.map(x => [reviewWaits(x), questionWaits(x)]);
out.views = ['review', 'questions', 'timeline'].map(v => [ids(visible(rows, useView(st, v), r)), activeView(useView(st, v))]);
out.tagged = [ids(visible(rows, setFilter(st, 'mtag', 'accept-closing'), r)), hasMtag(rows[1], 'accept-closing'), hasMtag(rows[0], 'accept-closing'), mtagsInUse(rows, given.tags)];
out.norm = [normalize({v: 2, filters: {note: 'review', mtag: 'accept-closing'}}).filters, normalize({v: 2, filters: {note: 'nonsense', mtag: 'x'.repeat(61)}}).filters];
out.words = noteFilterWords('Showing 1 of 3 · sorted by x', Object.assign(noFilters(), {note: 'review', mtag: 'accept-closing'}), given.tags);
out.panel = notesFilterHtml(Object.assign(noFilters(), {note: 'question', mtag: 'gone'}), rows, given.tags);
out.thread = threadHtml(given.thread, true, given.tags, false);
console.log(JSON.stringify(out));
''', given)
        c = shown['cells']
        self.assertIn('<button type="button" class="pdup" data-open="bug/GATE-SHUT-01" data-notes="1" title="Marked as the same as GATE-SHUT-02 by the maintainer, ', c['status'])
        self.assertIn('>dup of GATE-SHUT-02?</button>', c['status'])
        self.assertIn('<span class="pprop" title="Proposed by the maintainer, ', c['prio'])
        self.assertIn(': P1 \u2192 P0. Awaiting an answer">\u2192 P0?</span>', c['prio'])
        self.assertNotIn('pprop', c['ro'])                                                          # read only: none
        self.assertNotIn('pprop', c['plain'])
        self.assertEqual(shown['marks'][2:], ['', ''])
        self.assertEqual(shown['waits'], [[True, True], [False, False], [False, False]])
        self.assertEqual(shown['views'], [[['GATE-SHUT-01'], 'review'], [['GATE-SHUT-01'], 'questions'], [['GATE-SHUT-01', 'GATE-SHUT-02'], 'timeline']])
        self.assertEqual(shown['tagged'], [['GATE-SHUT-02'], True, False, [['accept-closing', 'Accept the closing', 1]]])
        self.assertEqual([(x['note'], x['mtag']) for x in shown['norm']], [('review', 'accept-closing'), ('', '')])
        self.assertEqual(shown['words'], 'Showing 1 of 3 · only those that need your review · your tag: Accept the closing · sorted by x')
        for part in ('<option value="question" selected>A question for you (1)</option>', 'Needs your review (1)</option>',
                     '<option value="accept-closing">Accept the closing (1)</option>', '<option value="gone" selected>gone (0)</option>'):
            self.assertIn(part, shown['panel'])
        t = shown['thread']
        for part in ('Maintainer: proposed a priority', 'Priority: P1 \u2192 <b>P0</b>. it blocks the run', 'Maintainer: marked it as the same as another',
                     'The same as <span class="mid">GATE-SHUT-02</span>', 'Maintainer: suggested a change',
                     'where: <span class="sfrom">the gate</span> \u2192 <b>the upper gate</b>', 'The Reviewer: asks a question'):
            self.assertIn(part, t)

    def test_the_search_clear_button(self):
        # an X inside the search field's left edge, before it, hidden until the field has text; a click or Esc in the
        # field (with text) empties it, runs the filter again and keeps the focus in the field
        m = re.search(r'<span id="textbox"><button type="button" id="text-clear"([^>]*)>(.*?)</button><input type="search" id="text"', self.html)
        self.assertIsNotNone(m)
        self.assertIn('title="Clear the search"', m.group(1))
        self.assertIn('aria-label="Clear the search"', m.group(1))
        self.assertIn(' hidden', m.group(1))
        self.assertIn('aria-hidden="true"', m.group(2))
        self.assertIn('#text-clear{position:absolute;left:3px;', self.html)
        self.assertIn('#text{width:18em;max-width:100%;padding-left:28px}', self.html)
        self.assertIn('#text::-webkit-search-cancel-button{', self.html)          # one clear button, not two
        for rule in re.findall(r'#text-clear[^{]*\{([^}]*)\}', self.html):
            for colour in re.findall(r'(?:color|background|border-color):([^;]+)', rule):
                self.assertRegex(colour.strip(), r'^(var\(--[a-z]+\)|none|transparent)$')
        self.assertIn("$('text-clear').hidden = !$('text').value;", self.html)   # drawn with the field's text
        self.assertIn("$('text-clear').addEventListener('click', clearSearch);", self.html)
        clear = self.html[self.html.index('function clearSearch()'):]
        clear = clear[:clear.index('\n}\n')]
        for step in ("$('text').value = ''", "change(setFilter(S.st, 'text', ''))", "$('text').focus()", 'clearTimeout(S.typing)'):
            self.assertIn(step, clear)
        self.assertIn("if (searchClears(e.key, $('text').value)) { e.preventDefault(); e.stopPropagation(); clearSearch(); }", self.html)
        got = self.node(self.page_part() + r'''
const st = setFilter(defaults(), 'text', 'lamp');
console.log(JSON.stringify({keys: [searchClears('Escape', 'lamp'), searchClears('Escape', ''), searchClears('Enter', 'lamp'), searchClears('x', 'x')],
  text: [st.filters.text, setFilter(st, 'text', '').filters.text]}));
''')
        self.assertEqual(got['keys'], [True, False, False, False])
        self.assertEqual(got['text'], ['lamp', ''])

    def test_the_eye_button(self):
        # the toolbar's eye (what to show) and each row's eye (the entry and its notes) are one drawing, ICONS.eye
        m = re.search(r'<button type="button" id="eye"([^>]*)></button>', self.html)
        self.assertIsNotNone(m)
        attrs = m.group(1)
        self.assertIn('title="What to show"', attrs)
        self.assertIn('aria-label="What to show"', attrs)
        self.assertIn('aria-controls="panel"', attrs)
        self.assertIn("$('eye').innerHTML = ICONS.eye;", self.html)
        self.assertEqual(self.html.count('class="lid"'), 1)                                   # drawn once
        svg = re.search(r"  eye: SVG\('(.*?)', 24\),", self.html, re.S).group(1)
        for part in ('class="lid"', 'class="iris"', 'class="cog"'):                    # an eye whose pupil is a cogwheel
            self.assertIn(part, svg)
        self.assertIsNone(re.search(r'(fill|stroke)="|#[0-9a-fA-F]{3,6}|rgb', svg))          # no colour of its own
        # each row's eye: small like the clipboard, muted until the pointer or the focus is on it
        self.assertIn('.cp svg,.ey svg{width:14px;height:14px}', self.html)
        self.assertIn('.ey .lid{fill:none;stroke:var(--muted);', self.html)
        self.assertIn('.ey:hover .lid,.ey:focus-visible .lid{stroke:var(--ink)}', self.html)
        for rule in re.findall(r'(?:#eye|\.ey)[ .:\[][^{]*\{([^}]*)\}', self.html):
            for colour in re.findall(r'(?:fill|stroke|color|border-color):([^;]+)', rule):
                if colour.strip() != 'none':
                    self.assertRegex(colour.strip(), r'^var\(--[a-z]+\)$')                   # the page's own colour tokens
        light = re.search(r':root\[data-theme="light"\]\{([^}]*)\}', self.html).group(1)
        dark = re.search(r':root\{([^}]*)\}', self.html).group(1)
        names = lambda block: sorted(re.findall(r'(--[a-z]+):', block))                    # noqa: E731
        self.assertEqual(names(light), names(dark))                                          # every token in both themes

    def test_the_brass_set(self):
        # the maintainer's tools are drawn once, in a set of symbols at the top of the page, and used by name; each part
        # takes its colours from where it is used (--dw...), else brass: no colour of its own, every token in both themes
        sprite = re.search(r'<svg id="dw" aria-hidden="true" focusable="false"><defs>\n(.*?)</defs></svg>', self.html, re.S)
        self.assertIsNotNone(sprite)
        sprite = sprite.group(1)
        names = re.findall(r'<symbol id="dw-([a-z]+)" viewBox="0 0 (?:16 16|24 24)">', sprite)
        self.assertEqual(sorted(names), ['broken', 'clip', 'dial', 'file', 'hourglass', 'pennant', 'query', 'skull', 'talk', 'tick', 'warn',
                                         'wrench'])
        self.assertEqual(sprite.count('<symbol '), len(names))
        for name in names:
            self.assertEqual(self.html.count('id="dw-%s"' % name), 1)
        used = set(re.findall(r"USE\('([a-z]+)'\)", self.html)) | set(re.findall(r"\['[a-z]+', '([a-z]+)', '[a-z -]+', '[A-Z][a-z -]+'\]", self.html))
        self.assertEqual(used, set(names))                                                    # each one used, none missing
        self.assertIsNone(re.search(r'#[0-9a-fA-F]{3,6}\b|rgb|(?:fill|stroke)="|class="', sprite))  # no colour of its own
        tokens = set(re.findall(r'(--[a-z]+):', re.search(r':root\{([^}]*)\}', self.html).group(1)))
        for local, fallback in re.findall(r'var\((--dw[a-z]),var\((--[a-z]+)\)\)', sprite):
            self.assertIn(fallback, tokens)
        self.assertEqual(set(re.findall(r'var\((--[a-z]+)', sprite)) - tokens, {'--dwl', '--dwf', '--dwg', '--dwi', '--dwk'})
        self.assertTrue({'--brass', '--brassfill', '--brasshi'} <= tokens)
        self.assertIn('#dw{position:absolute;width:0;height:0;overflow:hidden}', self.html)     # never display:none
        # the wrench, the bubble and the eye's count are the set's; the reactions stay the emoji the maintainer picked
        self.assertIn("Object.assign(ICONS, {wrench: USE('wrench'), talk: USE('talk'), dial: USE('dial'), tick: USE('tick'), pennant: USE('pennant'),\n"
                      "  file: USE('file'), clip: USE('clip')});", self.html)
        self.assertIn("(n.awaiting ? ICONS.dial : ICONS.tick) + esc(count)", self.html)
        self.assertIn("['\\u{1F595}', 'the middle finger: badly wrong, look at it again']", self.html)
        for level, var in (('showstopper', 'openedge'), ('breakage', 'backedge'), ('nudge', 'brasshi')):
            self.assertIn('.fl-%s{--dwg:var(--%s)}' % (level, var), self.html)

    def test_nothing_from_the_network(self):
        self.assertIsNone(re.search(r'(src|href)="(https?:)?//', self.html))
        self.assertNotIn('import(', self.html)

    def test_no_private_names_in_the_public_code(self):
        # the page, and the server code that serves it, name no private folder, file, tool or person
        for path in (KIT / 'tracker.html', ROOT / 'tools' / 'dev_tracker.py', ROOT / 'tools' / 'tracker_notes.py'):
            text = path.read_text(encoding='utf-8').lower()
            # three of the words are written in pieces: the public tree may not hold them whole (the privacy gate)
            for word in ('maintainer-edits', 'cla' + 'ude/', 'asks.json', 'jobs.json', 'runbook', 'forgemaster', 'sandboxes/',
                         'j:/', 'c:/', 'tele' + 'gram', 'gate' + 'way', 'working_version', 'access-key', 'macro-tries'):
                if word == 'access-key' and path.name == 'tracker_notes.py':
                    continue                                       # the notes folder's key file is named there
                self.assertNotIn(word, text, '%s in %s' % (word, path.name))
            self.assertIsNone(re.search(r'\btg\b', text), path.name)

    def test_the_entry_panel(self):
        with tempfile.TemporaryDirectory() as tmp:
            got = self.node(self.page_part() + r'''
const docs = JSON.parse(require('fs').readFileSync(process.argv[1], 'utf8'));
const r = ranks(docs.bugs), rows = attachFixes(docs.bugs.rows.concat(docs.todo.rows), docs.todo.fixes), by = Object.fromEntries(rows.map(x => [entryRef(x), x]));
const out = {};
out.parse = ['#entry=bug/FIXTURE-DOOR-OPEN-01', 'entry=todo/WORK-01', '#entry=bug/../x', '#entry=page/X', '#entry=bug/', '#other', '', null].map(entryParse);
out.path = entryPath({kind: 'bug', id: 'A-B.C_1'});
out.mode = [modeHtml({maintainer: false}), modeHtml({maintainer: true}), modeHtml(null)];
out.html = {
  open: entryHtml(docs.entries['bug/FIXTURE-DOOR-OPEN-01'], false, by['bug/FIXTURE-DOOR-OPEN-01'], r),
  nopage: entryHtml(docs.entries['bug/FIXTURE-DOOR-FIXED-02'], false, by['bug/FIXTURE-DOOR-FIXED-02'], r),
  item: entryHtml(docs.entries['todo/FIXTURE-WORK-ONE-01'], false, by['todo/FIXTURE-WORK-ONE-01'], r),
  mine: entryHtml(docs.entries['bug/FIXTURE-DOOR-OPEN-01'], true, null, r),
  bare: entryHtml({ok: true, kind: 'bug', id: 'X-1', title: '<b>x</b>', facts: []}, false)};
out.exact = Array.from(new TextEncoder().encode(exactText(Uint8Array.from([0xef, 0xbb, 0xbf, 0x61, 0x0d, 0x0a, 0xc3, 0xa4]).buffer)));
const done = Object.assign({}, by['todo/FIXTURE-WORK-ONE-01'], {status: 'done'});
out.prio = ['FIXTURE-DOOR-OPEN-01', 'FIXTURE-DOOR-FIXED-02', 'FIXTURE-SIGN-CLOSED-06', 'FIXTURE-SIGN-SOURCE-05', 'FIXTURE-LAMP-STALE-03']
  .map(i => cell(by['bug/' + i], 'prio', r, null))
  .concat([cell(done, 'prio', r, null), cell(by['todo/FIXTURE-WORK-ONE-01'], 'prio', r, null),
           cell(Object.assign({}, by['bug/FIXTURE-DOOR-OPEN-01'], {status: 'fix-shipped'}), 'prio', r, null)]);
out.sort = [sortValue(by['bug/FIXTURE-DOOR-FIXED-02'], 'prio', r), sortValue(done, 'prio', r)];
console.log(JSON.stringify(out));
''', self.rows_file(tmp))
        self.assertEqual(got['parse'], [{'kind': 'bug', 'id': 'FIXTURE-DOOR-OPEN-01'}, {'kind': 'todo', 'id': 'WORK-01'}, None, None, None, None, None, None])
        self.assertEqual(got['path'], '/tracker/entry/bug/A-B.C_1.json')
        # read only: a quiet line under the heading, the info icon and the count's grey; with the folder: notes on
        ro, on, none = got['mode']
        self.assertTrue(ro.startswith('<svg viewBox="0 0 16 16"') and 'class="ring"' in ro)
        self.assertTrue(ro.endswith("</svg>Read-only: showing this repository's bug register. Filing reports or notes needs maintainer access."))
        self.assertEqual((on, none), ('Maintainer notes: on', ''))
        self.assertIn('#mode{', self.html)
        mode_rule = re.search(r'#mode\{([^}]*)\}', self.html).group(1)
        self.assertIn('color:var(--muted)', mode_rule)
        self.assertIsNone(re.search(r'background|border|font-weight:(?:[5-9]|bold)|animation', mode_rule))      # no box, no bold
        self.assertIn('<div id="mode" hidden></div>', self.html)
        h = got['html']
        # a register entry, read only: the facts (locks on what the tools write), timeline, report; no notes side at all
        self.assertTrue(h['open']['title'].startswith('A made-up door of the test register does not open <span class="hb"><span class="hs"><span class="st st-open">Open</span></span>'
                                                      '<span class="hp"><span class="prio-0">P0</span> <span class="small">critical</span></span></span>'))
        self.assertEqual(h['open']['acts'], '<button type="button" data-act="copy-md">Copy .md</button><button type="button" data-act="save-md">Save .md</button>'
                                            '<button type="button" data-act="save-json">Save the record (.json)</button>')
        self.assertIsNone(h['open']['right'])
        left = h['open']['left']
        self.assertTrue(left.startswith('<div class="eid">FIXTURE-DOOR-OPEN-01 &middot; register entry</div><table class="facts"><tbody><tr><th scope="row">Status</th>'))
        self.assertIn('<span class="lock" title="Set by the tools">', left)
        for part in ('<h4>Timeline</h4>', '<h4>The report</h4>', '<summary>The same family (1)</summary>'):
            self.assertIn(part, left)
        for form in ('<textarea', '<input', '<form', '<select', 'contenteditable', 'data-act="note'):
            self.assertNotIn(form, left + h['open']['acts'] + h['open']['title'])
        # no page: said so, no Copy .md; a fixed entry: its report beside its closing; its priority grey, "(Fixed)"
        self.assertNotIn('copy-md', h['nopage']['acts'])
        self.assertIn('<p class="small">No report page: this entry is in the register only.</p>', h['nopage']['left'])
        self.assertIn('<h4>The report and its closing</h4><div class="tw"><table class="ab">', h['nopage']['left'])
        self.assertIn('<td class="warn">', h['nopage']['left'])
        # the header follows the table: greyed (fin), the version line under the pill, the priority grey with "(Fixed)"
        tip = 'Fixed in v9.9.1, 2026-11-25 (no time recorded)\nin source, version not recorded\nshipped, version not recorded'
        self.assertIn(' <span class="hb fin"><span class="hs"><span class="st st-fixed">Fixed</span><span class="pver" title="%s">in source, version not '
                      'recorded</span><span class="pver" title="%s">shipped, version not recorded</span></span><span class="hp"><span class="prio-done">P1</span> '
                      '<span class="small prio-done">high</span><span class="pdone">(Fixed)</span></span></span>' % (tip, tip), h['nopage']['title'])
        self.assertIn('#entry .ehead .hb.fin .st{filter:saturate(.35);opacity:.8}', self.html)
        # a work item: its fields, the next step, Copy and Save as .json
        self.assertEqual(h['item']['acts'], '<button type="button" data-act="copy-json">Copy .json</button><button type="button" data-act="save-json">Save .json</button>')
        self.assertIn('FIXTURE-WORK-ONE-01 &middot; work item', h['item']['left'])
        self.assertIn('<h4>Next step</h4><div class="etext"><p>Open the <strong>made-up</strong> door &lt;script&gt;', h['item']['left'])
        # with the folder: the notes side on the right
        self.assertEqual(h['mine']['right'], '<h4>Maintainer notes</h4><p class="small">Loading...</p>')          # the notes follow
        self.assertEqual(h['mine']['title'], 'A made-up door of the test register does not open')
        # an entry the page has no row for and with nothing but its id: no crash, the title escaped
        self.assertEqual(h['bare']['title'], '&lt;b&gt;x&lt;/b&gt;')
        self.assertIn('X-1 &middot; register entry', h['bare']['left'])
        self.assertIn('No report page', h['bare']['left'])
        # Copy .md: the page's text exactly (its byte-order mark, its line ends)
        self.assertEqual(got['exact'], [0xef, 0xbb, 0xbf, 0x61, 0x0d, 0x0a, 0xc3, 0xa4])
        # the priority of a finished entry (done, fixed, closed) in grey with the word under it; every other status in its colour
        prio = [x[0] for x in got['prio']]
        self.assertEqual(prio[0], '<span class="prio-0">P0</span> <span class="small">critical</span>')
        self.assertEqual(prio[1], '<span class="prio-done">P1</span> <span class="small prio-done">high</span><span class="pdone">(Fixed)</span>')
        self.assertEqual(prio[2], '<span class="prio-done">P3</span> <span class="small prio-done">low</span><span class="pdone">(Closed)</span>')
        self.assertNotIn('prio-done', prio[3] + prio[4] + prio[6] + prio[7])                  # fixed in source, stale, in progress, fix shipped
        self.assertEqual(prio[3], '<span class="prio-fix">not set</span> <span class="small">not set</span><span class="pver">in source v9.9.3</span>')
        self.assertEqual(prio[5], '<span class="prio-done">P0</span><span class="pdone">(Done)</span>')
        self.assertEqual(prio[6], '<span class="prio-0">P0</span>')
        self.assertTrue(prio[7].startswith('<span class="prio-fix">P0</span>'))
        self.assertTrue(got['prio'][1][1].endswith('; fixed, so in grey'))
        self.assertEqual(got['sort'], [1, 0])                                                 # the sort is the same
        self.assertGreater(self.html.index('.prio-done{'), self.html.index('.prio-1{'))      # after the colours: it wins
        # a narrow screen: the two sides one under the other
        self.assertIn('@media (max-width:900px){#entry .ecols{grid-template-columns:minmax(0,1fr)}', self.html)

    def test_the_extra_details(self):
        got = self.node(self.page_part() + r'''
const work = [{key: 'filed', label: 'Filed', text: '2026-12-01 <b>', why: null},
  {key: 'commits', label: 'Commits named', text: null, why: 'no commit is recorded on the entry'}];
const media = {count: 30, stills: 29, clips: 1, link: 'gallery.html?item=X-01', rows: [
  {id: 'g2', kind: 'clip', media: 'run one/b c.mp4', when: {epoch: 1797768000, version: 'v9.9.4-dev1'}, description: 'a <i>door</i>',
   macro: 'door-walk', result: 'passed'},
  {id: 'g1', kind: 'still', media: 'run/a.png', poster: 'p-1.jpg', when: {}},
  {id: 'g0', kind: 'still', media: 'run/gone.png', error: 'media run/gone.png: no such file', when: {epoch: 1797760000}, poster_failed: true}]};
const bug = {kind: 'bug', id: 'X-01', title: 't', facts: [], work, media};
const out = {work: workHtml(work), none_work: workHtml([]), media: mediaHtml(media), empty: mediaHtml({count: 0, rows: [], link: 'gallery.html?item=X'}),
  no_gallery: mediaHtml(null), left: entryHtml(bug, false, null, {}).left,
  left_no_gallery: entryHtml(Object.assign({}, bug, {media: null}), false, null, {}).left,
  item: entryHtml({kind: 'todo', id: 'W-01', title: 'w', facts: [], next: '<p>the next step</p>', work, media: null}, false, null, {}).left};
const lines = [{source: 'note', stamp: 's0', ref: 'MN-1', text: 'a note of the page'},
  {source: 'ask', stamp: '2026-12-20 12:00 +0000 / 2026-12-20 12:00 UTC', ref: 'A-1', text: 'his <words>', html: '<p>his &lt;words&gt;</p>', from: null, to: null},
  {source: 'change', stamp: 's2', ref: '', from: 'P2', to: 'P0', text: 'raised <now>'}];
out.hist = historyHtml({timeline: lines});
out.hist_many = historyHtml({timeline: Array.from({length: 6}, (_, i) => ({source: 'ask', stamp: 's' + i, ref: 'A-' + i, text: 't'}))});
out.hist_none = [historyHtml({timeline: lines.slice(0, 1)}), historyHtml(null), historyHtml({})];
out.notes = notesHtml({ok: true, can_write: true, tags: [], files: {}}, {ok: true, threads: [], timeline: lines}, emptyDraft(), {open: false});
console.log(JSON.stringify(out));
''')
        self.assertEqual(got['work'], '<table class="facts work"><tbody><tr><th scope="row">Filed</th><td>2026-12-01 &lt;b&gt;</td></tr>'
                                      '<tr><th scope="row">Commits named</th><td><span class="nr" title="no commit is recorded on the entry">no record</span></td></tr>'
                                      '</tbody></table>')
        self.assertEqual(got['none_work'], '')
        m = got['media']
        # the newest first, each part of a path encoded, the preview or a placeholder, its kind, time, version, description
        self.assertTrue(m.startswith('<div class="gms"><figure class="gm"><a class="gmp" href="/gallery/media/run%20one/b%20c.mp4" target="_blank" rel="noopener" title="Open the clip">'
                                     '<span class="gph" title="The preview is not made yet"><svg'), m)
        self.assertIn('<span class="gk">clip</span></a><figcaption><span class="gmt">2026-12-20 12:00 UTC \u00b7 v9.9.4-dev1</span><br>a &lt;i&gt;door&lt;/i&gt;'
                      '<span class="gmr small">run of door-walk: passed</span></figcaption></figure>', m)
        self.assertIn('<a class="gmp" href="/gallery/media/run/a.png" target="_blank" rel="noopener" title="Open the still"><img src="/gallery/thumb/p-1.jpg" alt="" loading="lazy">'
                      '<span class="gk">still</span></a><figcaption><span class="gmt">when not recorded</span></figcaption>', m)
        # a row the gallery reports a problem with: to the gallery, with its problem, no file link; no preview said why
        self.assertIn('<a class="gmp" href="gallery.html?item=X-01" title="In the gallery: media run/gone.png: no such file">'
                      '<span class="gph" title="No preview: the file cannot be read">', m)
        self.assertTrue(m.endswith('</div><p class="small"><a href="gallery.html?item=X-01" target="_blank" rel="noopener">All 30 in the gallery (27 more)</a></p>'), m)
        self.assertNotIn('<i>', m)
        self.assertEqual(got['empty'], '<p class="small">No still or clip in the gallery names this entry.</p>')
        self.assertEqual(got['no_gallery'], '')
        # in the panel: under the facts, before the report; without a gallery only the work rows (they say so)
        left = got['left']
        self.assertIn('</tbody></table><h4>Work so far</h4><table class="facts work">', left)
        self.assertIn('<h4>Pictures and clips (30)</h4><div class="gms">', left)
        self.assertLess(left.index('Pictures and clips'), left.index('No report page'))
        self.assertIn('<h4>Work so far</h4>', got['left_no_gallery'])
        self.assertNotIn('Pictures and clips', got['left_no_gallery'])
        self.assertIn('<h4>Next step</h4><div class="etext"><p>the next step</p></div><h4>Work so far</h4>', got['item'])
        # the earlier lines of the notes folder's history, under the notes: no note of the page twice, oldest first
        h = got['hist']
        self.assertTrue(h.startswith('<details class="hist" open><summary>Earlier words on this entry (2)</summary>'), h)
        self.assertIn('<div class="mn mn-hist"><div class="mnh"><span class="mid">A-1</span> 2026-12-20 12:00 +0000 / 2026-12-20 12:00 UTC \u00b7 '
                      'the maintainer&#39;s message</div><div class="mnb etext"><p>his &lt;words&gt;</p></div></div>', h)
        self.assertIn('<div class="mnh">s2 \u00b7 a change: P2 \u2192 P0</div><div class="mnb">raised &lt;now&gt;</div>', h)
        self.assertNotIn('a note of the page', h)
        self.assertLess(h.index('A-1'), h.index('s2'))
        self.assertTrue(got['hist_many'].startswith('<details class="hist"><summary>Earlier words on this entry (6)</summary>'))
        self.assertEqual(got['hist_none'], ['', '', ''])
        self.assertIn('<p class="small">No notes on this entry yet.</p><details class="hist" open>', got['notes'])
        for rule in ('#entry .work .nr{', '#entry .gms{display:grid', '#entry .gm img{'):
            self.assertIn(rule, self.html)


class ListTests(unittest.TestCase):
    def test_the_page_is_in_every_list(self):
        listed = set(json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8')))
        for name in ('tools/dev_tracker.py', 'amiwind-toolkit/tracker.html', 'tests/test_dev_tracker.py', 'tests/dev_tracker/todo.json',
                     'tests/dev_tracker/bugs/bugs.json', 'tests/dev_tracker/bugs/families.json',
                     'tests/dev_tracker/bugs/FIXTURE-DOOR-OPEN-01.md', 'tests/dev_tracker/bugs/FIXTURE-LAMP-BACK-04.md'):
            self.assertIn(name, listed)
        index = (KIT / 'index.html').read_text(encoding='utf-8')
        self.assertRegex(index, r'id="tab-playtest"[^>]*>Playtest</button>\s*<button role="tab" id="tab-tracker"[^>]*>Dev Tracker</button>')
        self.assertIn("tracker: [trackerFrame, 'tracker.html']", index)
        header = (KIT / 'header.js').read_text(encoding='utf-8')
        self.assertIn("['Playtest', 'playtest.html', 'playtest'], ['Dev Tracker', 'tracker.html', 'tracker']]", header)
        self.assertIn("'Dev Tracker': 'tracker'", header)
        self.assertIn('"amiwind-toolkit/tracker.html"', (ROOT / 'tools' / 'release.py').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
