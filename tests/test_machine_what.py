# SPDX-License-Identifier: GPL-3.0-only
"""What each container of the Toolkit Monitor's machine view does and whether it is still doing anything
(tools/machine_what.py, tools/toolkit_serve.py /monitor/machine.json): the job record first, then the container's
labels, a services list, the gate's own records, the project's own container names, else nothing; and the activity
from the readings the view already takes. Sample records, labels, lists and readings only; docker is never run."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(1, str(ROOT / 'tools'))
import machine_what  # noqa: E402
import toolkit_serve  # noqa: E402

STARTED = '2026-12-26 00:49 +0200 / 2026-12-25 22:49 UTC'
STARTED_EPOCH = 1798238940.0          # 2026-12-25 22:49 UTC
CREATED = '2026-12-25 22:40:30 +0000 UTC'
CREATED_EPOCH = 1798238430.0
BASE = '9d28cf69538a8a4e7ff02c8c0c543b3a97f3304f'


def ps_line(name, created=CREATED, image='amiwind-gate-node:002', started='', tickets='', no_ticket='', started_by='',
            branch='', base='', job='', purpose='', what=''):
    """One line of machine_what.PS_FORMAT as docker prints it: name, creation time, image, the labels, the description
    last."""
    return '\t'.join([name, created, image, started, tickets, no_ticket, started_by, branch, base, job, purpose, what])


def docker_ps(lines, calls=None, code=0):
    def run(argv, **kw):
        if calls is not None:
            calls.append(argv)
        return subprocess.CompletedProcess(argv, code, stdout='\n'.join(lines) + '\n', stderr='')
    return run


def write_record(folder, job, **fields):
    rec = {'job': job, 'container': 'aw-wk-%s' % job, 'state': 'running'}
    rec.update(fields)
    path = Path(folder) / ('%s.json' % job)
    path.write_text(json.dumps(rec), encoding='utf-8')
    return path


def gate_folder(root, number, worktree, head='96d01a1738', branch='v0.0.77-posterskip', dot_git='file'):
    """A gate's two records under ROOT/gate and the worktree they name (its .git a "gitdir:" file or a folder)."""
    gates, tree = Path(root) / 'gate', Path(root) / worktree
    (gates / ('claim-%s' % number)).mkdir(parents=True)
    (gates / ('claim-%s' % number) / 'owner').write_text(
        'gate %s claimed 2026-12-26 01:29:17 +0200 pid 23660 repo %s (next %s-18999)\n' % (number, tree, number))
    (gates / ('par-%s-repo.out' % number)).write_text('gate %s repo %s head %s dirty 0\ngate-pre: 0.6 s ...\n'
                                                     % (number, tree, head))
    tree.mkdir(parents=True)
    ref = 'ref: refs/heads/%s\n' % branch if branch else '%s\n' % BASE
    if dot_git == 'file':
        admin = Path(root) / 'main.git' / 'worktrees' / worktree
        admin.mkdir(parents=True)
        (admin / 'HEAD').write_text(ref)
        (tree / '.git').write_text('gitdir: %s\n' % admin)
    else:
        (tree / '.git').mkdir()
        (tree / '.git' / 'HEAD').write_text(ref)
    return gates


class DescribeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.records = machine_what.Records('aw-wk-', self.dir)

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_record_wins_over_the_label(self):
        write_record(self.dir, 'job1', what='Shows the new line from the record, changed while it ran', started=STARTED,
                     tickets=['NEW-TICKET-77'], brief='briefs/job1.md', started_by='the coordinator',
                     branch='v0.0.77-job1', base=BASE)
        labels = machine_what.container_labels('docker', docker_ps([ps_line(
            'aw-wk-job1', started='2026-12-20 10:00 +0200 / 2026-12-20 08:00 UTC', tickets='OLD-TICKET-76',
            started_by='someone else', branch='old-branch', base='abcdef12', job='job1', purpose='worker-sandbox',
            what='The old line on the label from the start')]))
        d = machine_what.describe('aw-wk-job1', labels, self.records)
        self.assertEqual((d['what'], d['source']), ('Shows the new line from the record, changed while it ran', 'record'))
        self.assertEqual((d['started'], d['started_from'], d['started_epoch']), (STARTED, 'record', STARTED_EPOCH))
        self.assertEqual((d['tickets'], d['tickets_from'], d['no_ticket']), (['NEW-TICKET-77'], 'record', None))
        self.assertEqual((d['started_by'], d['started_by_from']), ('the coordinator', 'record'))
        self.assertEqual((d['branch'], d['base']), ('v0.0.77-job1', BASE))
        self.assertEqual((d['brief'], d['job'], d['purpose'], d['image']),
                         ('briefs/job1.md', 'job1', 'worker-sandbox', 'amiwind-gate-node:002'))
        # a record that names no tickets of its own still wins, and says why there is none when its start said so
        write_record(self.dir, 'job1', what='x' * 30, tickets=[], no_ticket='a probe of the build volume only')
        d = machine_what.describe('aw-wk-job1', labels, self.records)
        self.assertEqual((d['tickets'], d['no_ticket']), ([], 'no ticket: a probe of the build volume only'))

    def test_the_label_is_used_without_a_record(self):
        labels = machine_what.container_labels('docker', docker_ps([ps_line(
            'aw-wk-job2', started=STARTED, tickets='A-TICKET-77 B-TICKET-76 A-TICKET-77 bad/id',
            started_by='the coordinator', branch='v0.0.77-job2', base=BASE.upper(),
            job='job2', purpose='worker-sandbox', what='Makes the second thing\twith a tab inside')]))
        d = machine_what.describe('aw-wk-job2', labels, self.records)
        self.assertEqual((d['what'], d['source']), ('Makes the second thing with a tab inside', 'label'))
        self.assertEqual((d['started'], d['started_from'], d['started_epoch']), (STARTED, 'label', STARTED_EPOCH))
        self.assertEqual((d['tickets'], d['tickets_from']), (['A-TICKET-77', 'B-TICKET-76'], 'label'))  # no repeats, no bad ids
        self.assertEqual((d['started_by'], d['started_by_from']), ('the coordinator', 'label'))
        self.assertEqual((d['branch'], d['base']), ('v0.0.77-job2', BASE))
        self.assertIsNone(d['brief'])
        # a record of another container (its own "container" field differs) is never used
        write_record(self.dir, 'job2', what='y' * 30, container='aw-wk-other')
        self.assertEqual(machine_what.describe('aw-wk-job2', labels, self.records)['source'], 'label')
        # an unreadable record falls back to the labels
        (self.dir / 'job2.json').write_text('{not json', encoding='utf-8')
        self.assertEqual(machine_what.describe('aw-wk-job2', labels, self.records)['source'], 'label')
        # a sandbox started with --no-ticket says why on its label; one started before tickets were written says that
        labels = machine_what.container_labels('docker', docker_ps([
            ps_line('aw-wk-job3', no_ticket='a scratch probe the coordinator asked for', what='A probe of the volume'),
            ps_line('aw-wk-old1', job='old1', purpose='worker-sandbox')]))
        self.assertEqual(machine_what.describe('aw-wk-job3', labels, self.records)['no_ticket'],
                         'no ticket: a scratch probe the coordinator asked for')
        old = machine_what.describe('aw-wk-old1', labels, self.records)
        self.assertEqual((old['no_ticket'], old['started_by'], old['started_from']),
                         ('no ticket: none was recorded when it started', None, 'container'))

    def test_a_record_without_a_description_keeps_the_label_line_and_its_own_fields(self):
        write_record(self.dir, 'job3', started=STARTED, tickets=['REC-TICKET-77'], brief='b.md')
        labels = {'aw-wk-job3': {'what': 'The line on the label of the third job', 'tickets': ['LAB-TICKET-77'],
                                 'started': None, 'created_epoch': CREATED_EPOCH}}
        d = machine_what.describe('aw-wk-job3', labels, self.records)
        self.assertEqual((d['source'], d['tickets'], d['brief'], d['started_from']),
                         ('label', ['REC-TICKET-77'], 'b.md', 'record'))

    def test_a_gate_pregate_or_build_gets_its_line_from_its_name_and_labels(self):
        labels = machine_what.container_labels('docker', docker_ps([
            ps_line('amiwind-gate-suite-18287'), ps_line('amiwind-gate-smoke-18287-run'),
            ps_line('amiwind-gate-stage-18287-parts'),
            ps_line('aw-pregate-cc-33648', job='pregate', purpose='engine-c-syntax-before-a-gate'),
            ps_line('aw-build-2026_12_25_v0.0.77-dev1_full_abc1234', job='coordinator', purpose='dev build')]))
        lines = {n: machine_what.describe(n, labels) for n in labels}
        self.assertEqual(lines['amiwind-gate-suite-18287']['what'], 'Gate 18287: its suite part.')
        self.assertEqual(lines['amiwind-gate-smoke-18287-run']['what'], 'Gate 18287: its smoke part (run).')
        self.assertEqual(lines['amiwind-gate-stage-18287-parts']['what'], 'Gate 18287: its stage part (parts).')
        self.assertEqual(lines['aw-pregate-cc-33648']['what'],
                         'A pregate check (cc), job pregate, purpose engine-c-syntax-before-a-gate.')
        build = lines['aw-build-2026_12_25_v0.0.77-dev1_full_abc1234']
        self.assertEqual(build['what'], 'Build run 2026_12_25_v0.0.77-dev1_full_abc1234 (version v0.0.77-dev1, purpose '
                                        'full), job coordinator, purpose dev build.')
        for d in lines.values():
            self.assertEqual(d['source'], 'name')
            # nothing recorded when it started: the container's own creation time, said so
            self.assertEqual((d['started'], d['started_epoch'], d['started_from']), (None, CREATED_EPOCH, 'container'))
        # who started it, from what the name says for certain, and why it has no ticket
        gate = lines['amiwind-gate-suite-18287']
        self.assertEqual((gate['started_by'], gate['started_by_from']), ('gate run 18287', 'gate'))
        self.assertEqual(gate['gate'], {'number': 18287, 'part': 'suite', 'commit': None, 'branch': None,
                                        'worktree': None, 'claimed': None, 'dirty': None})
        self.assertEqual(gate['no_ticket'], 'no ticket: a gate (its records are not read here)')
        self.assertEqual((build['started_by'], build['no_ticket']),
                         ('the build launcher, run 2026_12_25_v0.0.77-dev1_full_abc1234', 'no ticket: a build run'))
        pre = lines['aw-pregate-cc-33648']
        self.assertEqual((pre['started_by'], pre['no_ticket']), ('a pregate run', 'no ticket: a pregate check'))
        # a name of another kind is never guessed at
        self.assertIsNone(machine_what.name_line('aw-int-par1', {}))
        self.assertIsNone(machine_what.name_line('aw-pregate-x', {}))

    def test_a_gate_gets_its_branch_commit_and_tickets_from_its_own_records(self):
        gates = machine_what.Gates(gate_folder(self.dir, '18288', 'posterskip'))
        items = {'POSTER-SKIP-77': {'branch': 'v0.0.77-posterskip', 'state': 'in_progress'},
                 'OLD-POSTER-76': {'branch': 'v0.0.77-posterskip', 'state': 'done'},
                 'OTHER-77': {'branch': 'v0.0.77-other', 'state': 'open'}, 'NO-BRANCH-77': {'state': 'open'}}
        tickets = machine_what.todo_branch_tickets(items)
        d = machine_what.describe('amiwind-gate-engine-18288', {}, None, None, gates, tickets)
        self.assertEqual(d['gate'], {'number': 18288, 'part': 'engine', 'commit': '96d01a1738',
                                     'branch': 'v0.0.77-posterskip', 'worktree': 'posterskip',
                                     'claimed': '2026-12-26 01:29:17 +0200', 'dirty': 0})
        self.assertEqual((d['started_by'], d['started_by_from']), ('gate run 18288 of branch v0.0.77-posterskip', 'gate'))
        self.assertEqual((d['tickets'], d['tickets_from'], d['no_ticket']),
                         (['POSTER-SKIP-77', 'OLD-POSTER-76'], 'branch', None))       # the open item first
        self.assertEqual(tickets('v0.0.77-none'), [])
        # no work item names the branch: said so, with the branch
        d = machine_what.describe('amiwind-gate-engine-18288', {}, None, None, gates, machine_what.todo_branch_tickets({}))
        self.assertEqual(d['no_ticket'], 'no ticket: no work item names its branch v0.0.77-posterskip')
        d = machine_what.describe('amiwind-gate-engine-18288', {}, None, None, gates, None)
        self.assertEqual(d['no_ticket'], 'no ticket: the work items are not read here (branch v0.0.77-posterskip)')
        # a worktree whose .git is a folder; a detached head names no branch, and that is said
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        gates2 = machine_what.Gates(gate_folder(other.name, '18300', 'detached', branch=None, dot_git='dir'))
        d = machine_what.describe('amiwind-gate-suite-18300', {}, None, None, gates2, tickets)
        self.assertEqual((d['gate']['branch'], d['gate']['commit'], d['started_by']), (None, '96d01a1738', 'gate run 18300'))
        self.assertEqual(d['no_ticket'], 'no ticket: the branch this gate gates is not known')
        third = tempfile.TemporaryDirectory()
        self.addCleanup(third.cleanup)
        gates3 = machine_what.Gates(gate_folder(third.name, '18301', 'plain', dot_git='dir'))
        self.assertEqual(gates3.get('18301')['branch'], 'v0.0.77-posterskip')
        # a number with no records, or not a number: nothing
        self.assertIsNone(gates.get('18999'))
        self.assertIsNone(gates.get('../18288'))
        # the repository record rewritten for a later run of the same number is read again
        out = Path(gates.folder) / 'par-18288-repo.out'
        out.write_text('gate 18288 repo %s head 0123abcd dirty 2\n' % (self.dir / 'posterskip'))
        os.utime(out, (time.time() + 5, time.time() + 5))
        self.assertEqual((gates.get('18288')['commit'], gates.get('18288')['dirty']), ('0123abcd', 2))

    def test_a_services_entry_reaches_its_container(self):
        services = self.dir / 'services.json'
        services.write_text(json.dumps({'note': 'x', 'services': [
            {'name': 'gallery_posters', 'why': 'Makes the missing preview pictures of the gallery',
             'container': 'aw-gallery-posters', 'ticket': 'TOOLKIT-PROGRESS-GALLERY-73', 'idle_minutes': 1440},
            {'name': 'recall_watch', 'why': 'long why', 'what': 'Keeps the search index current',
             'container': ['aw-recall-watch'], 'idle_minutes': 'soon'},
            {'name': 'no_container', 'why': 'not a container'}, 'not an entry']}), encoding='utf-8')
        svc = machine_what.Services(services)
        labels = {'aw-gallery-posters': {'job': 'gallery73', 'purpose': 'gallery-posters', 'created_epoch': CREATED_EPOCH}}
        d = machine_what.describe('aw-gallery-posters', labels, self.records, svc)
        self.assertEqual((d['what'], d['source'], d['service']),
                         ('Makes the missing preview pictures of the gallery', 'service', 'gallery_posters'))
        self.assertEqual((d['job'], d['purpose'], d['started_from']), ('gallery73', 'gallery-posters', 'container'))
        self.assertEqual((d['tickets'], d['tickets_from'], d['idle_limit_minutes']),
                         (['TOOLKIT-PROGRESS-GALLERY-73'], 'service', 1440))
        self.assertEqual((d['started_by'], d['started_by_from']), ('the service gallery_posters of the services list', 'service'))
        recall = machine_what.describe('aw-recall-watch', {}, None, svc)
        self.assertEqual((recall['what'], recall['idle_limit_minutes'], recall['no_ticket']),
                         ('Keeps the search index current', None, 'no ticket: a service (recall_watch)'))   # a bad limit is no limit
        # a label line wins over the services list; the entry still gives its tickets and limit
        labels['aw-gallery-posters']['what'] = 'The label line of the poster maker'
        d = machine_what.describe('aw-gallery-posters', labels, None, svc)
        self.assertEqual((d['source'], d['tickets'], d['idle_limit_minutes']), ('label', ['TOOLKIT-PROGRESS-GALLERY-73'], 1440))
        # read again when the file changes
        services.write_text(json.dumps({'services': [{'name': 'g', 'why': 'A new line for the posters container',
                                                      'container': 'aw-gallery-posters'}]}), encoding='utf-8')
        os.utime(services, (time.time() + 5, time.time() + 5))
        self.assertEqual(machine_what.describe('aw-gallery-posters', {}, None, svc)['what'], 'A new line for the posters container')
        self.assertIsNone(machine_what.Services(self.dir / 'missing.json').get('aw-gallery-posters'))

    def test_no_source_gives_null(self):
        labels = machine_what.container_labels('docker', docker_ps([ps_line('aw-vol-cp-src-1795459722', created='', image='')]))
        d = machine_what.describe('aw-vol-cp-src-1795459722', labels, self.records,
                                  machine_what.Services(self.dir / 'missing.json'))
        self.assertEqual(d, {'what': None, 'source': 'none', 'started': None, 'started_epoch': None, 'started_from': None,
                             'started_by': None, 'started_by_from': None, 'tickets': [], 'tickets_from': None,
                             'no_ticket': 'no ticket: nothing names one', 'brief': None, 'job': None, 'purpose': None,
                             'branch': None, 'base': None, 'gate': None, 'image': None, 'service': None,
                             'idle_limit_minutes': None})
        # docker not answering: the descriptions come from the files only, never made up
        self.assertIsNone(machine_what.container_labels('docker', docker_ps([], code=1)))
        self.assertIsNone(machine_what.container_labels('docker-never-run'))
        self.assertEqual(machine_what.describe('aw-x', None)['source'], 'none')

    def test_records_are_read_by_a_strict_name_inside_their_folder_and_again_when_they_change(self):
        path = write_record(self.dir, 'job4', what='The first line of the fourth job record')
        self.assertEqual(self.records.get('aw-wk-job4')['what'], 'The first line of the fourth job record')
        path.write_text(json.dumps({'container': 'aw-wk-job4', 'what': 'The changed line of the fourth job'}), encoding='utf-8')
        os.utime(path, (time.time() + 5, time.time() + 5))
        self.assertEqual(self.records.get('aw-wk-job4')['what'], 'The changed line of the fourth job')
        (self.dir.parent / 'outside.json').write_text('{"what": "never read"}', encoding='utf-8')
        for bad in ('aw-wk-../outside', 'aw-wk-', 'aw-wk-a/b', 'aw-wk-.hidden', 'other-job4', 'aw-wk-a\\b'):
            self.assertIsNone(self.records.get(bad), bad)
        big = self.dir / 'big.json'
        big.write_text(json.dumps({'what': 'z' * (machine_what.RECORD_MAX + 10)}), encoding='utf-8')
        self.assertIsNone(self.records.get('aw-wk-big'))                   # too big: not read
        self.records.keep_only(['aw-wk-job4'])
        self.assertEqual(sorted(self.records.kept), ['job4'])
        with self.assertRaises(ValueError):
            machine_what.Records('bad prefix', self.dir)
        with self.assertRaises(ValueError):
            machine_what.records_option(str(self.dir))                       # no PREFIX=
        with self.assertRaises(ValueError):
            machine_what.records_option('aw-wk-=%s' % (self.dir / 'missing'))
        self.assertEqual(machine_what.records_option('aw-wk-=%s' % self.dir).prefix, 'aw-wk-')

    def test_the_docker_call_is_fixed_and_lines_are_plain(self):
        calls = []
        machine_what.container_labels('docker', docker_ps([], calls))
        self.assertEqual(calls, [['docker', 'ps', '--no-trunc', '--format', machine_what.PS_FORMAT]])
        self.assertTrue(machine_what.PS_FORMAT.startswith('{{.Names}}\t{{.CreatedAt}}\t{{.Image}}\t'))
        self.assertTrue(machine_what.PS_FORMAT.endswith('{{.Label "amiwind.what"}}'))
        for key in ('amiwind.started-by', 'amiwind.branch', 'amiwind.base', 'amiwind.no-ticket', 'amiwind.tickets'):
            self.assertIn('{{.Label "%s"}}' % key, machine_what.PS_FORMAT)
        self.assertEqual(machine_what.line('  two\nlines\x00 here  '), 'two lines here')
        cut = machine_what.line('w' * 2000)
        self.assertEqual((len(cut), cut[-1]), (machine_what.WHAT_MAX, '\u2026'))   # a cut line says so
        self.assertIsNone(machine_what.line(''))
        self.assertIsNone(machine_what.line(5))
        self.assertEqual(machine_what.stamp_epoch(CREATED), CREATED_EPOCH)
        self.assertEqual(machine_what.stamp_epoch('2026-12-26 00:40:30 +0200 EET'), CREATED_EPOCH)   # docker's local form
        self.assertEqual(machine_what.stamp_epoch('2026-12-25T22:49:00Z'), STARTED_EPOCH)
        self.assertEqual(machine_what.stamp_epoch('2026-12-25T22:49:00+00:00'), STARTED_EPOCH)
        self.assertIsNone(machine_what.stamp_epoch('yesterday'))
        self.assertIsNone(machine_what.commit_of('not-a-sha'))
        self.assertIsNone(machine_what.branch_of('a..b'))

    def test_the_describer_fills_every_job_of_a_machine_document(self):
        write_record(self.dir, 'job5', what='The fifth job, described in its record', tickets=['T-ONE-77'])
        calls = []
        describer = machine_what.Describer('docker', self.records, None, docker_ps([ps_line('aw-wk-job5')], calls))
        doc = describer.add({'ok': True, 'jobs': [{'name': 'aw-wk-job5', 'kind': 'job', 'cores': 0.1},
                                                  {'name': 'amiwind-gate-suite-9', 'kind': 'gate', 'cores': 1.0}]})
        self.assertEqual(len(calls), 1)                                     # one docker ps per refresh
        self.assertEqual([(j['name'], j['source']) for j in doc['jobs']], [('aw-wk-job5', 'record'), ('amiwind-gate-suite-9', 'name')])
        self.assertEqual(doc['jobs'][1]['started_from'], None)              # not listed by docker ps: no creation time
        self.assertEqual(doc['described'], {'labels': True, 'records': True, 'services': False, 'gates': False,
                                            'work_items': False})
        self.assertEqual(describer.add({'ok': False}), {'ok': False})       # a failed reading is passed on as it is


class ActivityTests(unittest.TestCase):
    """How long since a container last did something, from the readings [epoch, cores, memory, disk read, disk write,
    file read, file write]; idle past its limit."""
    T = 1798240000.0
    IDLE = [0.0, 0, 100, 0, 0, 0, 0]

    def row(self, at, cores=0.0, dr=0, dw=0, fr=0, fw=0):
        return [self.T + at, cores, 100, dr, dw, fr, fw]

    def test_the_floor_one_byte_counts_and_a_quiet_reading_does_not(self):
        self.assertIsNone(machine_what.active_in(self.row(0)))
        self.assertIsNone(machine_what.active_in(self.row(0, cores=machine_what.ACTIVE_CORES)))   # at the floor: quiet
        self.assertIsNone(machine_what.active_in([0, None, None, None, None, None, None]))        # the first reading
        self.assertEqual(machine_what.active_in(self.row(0, cores=0.06)), {'cores': 0.06})
        self.assertEqual(machine_what.active_in(self.row(0, fr=1)), {'file_read_bps': 1})
        self.assertEqual(machine_what.active_in(self.row(0, cores=0.5, dw=4096)), {'cores': 0.5, 'disk_write_bps': 4096})

    def test_an_idle_finished_sandbox_turns_idle_after_the_limit(self):
        # the case of the sandboxes that finished and sit at 0 cores and 0 B/s: watched 31 minutes, nothing seen
        a = machine_what.Activity()
        for minute in range(0, 32):
            a.observe('aw-wk-done77', self.row(minute * 60 - 31 * 60))
        v = machine_what.activity_view(a.get('aw-wk-done77'), self.T, 30 * 60, 'default')
        self.assertEqual((v['state'], v['last'], v['what'], v['quiet_s'], v['watching_s'], v['limit_s']),
                         ('idle', None, None, 1860, 1860, 1800))
        # the same, watched only 20 minutes: no verdict yet
        v = machine_what.activity_view(a.get('aw-wk-done77'), self.T - 11 * 60, 30 * 60, 'default')
        self.assertEqual((v['state'], v['watching_s']), ('watching', 1200))
        # just at the limit: idle (the limit is reached), one second under: watching
        self.assertEqual(machine_what.activity_view(a.get('aw-wk-done77'), self.T - 60, 30 * 60, 'default')['state'], 'idle')
        self.assertEqual(machine_what.activity_view(a.get('aw-wk-done77'), self.T - 61, 30 * 60, 'default')['state'], 'watching')

    def test_activity_keeps_a_job_active_until_its_limit_passes(self):
        a = machine_what.Activity()
        a.observe('aw-wk-busy', self.row(-3600))
        a.observe('aw-wk-busy', self.row(-600, fr=2048))
        a.observe('aw-wk-busy', self.row(-15))
        v = machine_what.activity_view(a.get('aw-wk-busy'), self.T, 30 * 60, 'settings')
        self.assertEqual((v['state'], v['last'], v['what'], v['quiet_s'], v['limit_from']),
                         ('active', self.T - 600, {'file_read_bps': 2048}, 600, 'settings'))
        v = machine_what.activity_view(a.get('aw-wk-busy'), self.T + 1300, 30 * 60, 'settings')
        self.assertEqual((v['state'], v['quiet_s']), ('idle', 1900))
        a.forget('aw-wk-busy')
        self.assertIsNone(a.get('aw-wk-busy'))
        self.assertIsNone(machine_what.activity_view(None, self.T, 60, 'default'))
        a.observe('aw-wk-bad', 'not a row')
        self.assertIsNone(a.get('aw-wk-bad'))

    def test_a_services_entry_limit_wins_for_its_container(self):
        a = machine_what.Activity()
        for name in ('aw-gallery-posters', 'aw-wk-done77'):
            a.observe(name, self.row(-2 * 3600))
            a.observe(name, self.row(-15))
        doc = {'jobs': [{'name': 'aw-gallery-posters', 'idle_limit_minutes': 1440}, {'name': 'aw-wk-done77'},
                        {'name': 'aw-new'}]}
        machine_what.add_activity(doc, a, self.T, 30, 'default')
        posters, done, new = (j['activity'] for j in doc['jobs'])
        self.assertEqual((posters['state'], posters['limit_s'], posters['limit_from']), ('watching', 86400, 'services'))
        self.assertEqual((done['state'], done['limit_s'], done['limit_from']), ('idle', 1800, 'default'))
        self.assertIsNone(new)                                               # not read yet
        self.assertEqual(doc['idle_limit'], {'minutes': 30, 'from': 'default'})


class ServerTests(unittest.TestCase):
    """/monitor/machine.json with the descriptions and the activity, the idle limit, and the options."""

    def test_the_machine_json_carries_the_facts_the_tickets_entries_and_the_activity(self):
        H = toolkit_serve.Handler
        saved = (H.machine_docker, H.machine_io, H.machine_cache, H.machine_cpu, H.machine_what, H.tracker_bugs,
                 H.tracker_todo, H.machine_idle_minutes, H.machine_settings)
        stats = 'aw-wk-job6|12%|10MiB / 31GiB\namiwind-gate-engine-77|300%|1GiB / 31GiB\naw-odd|1%|1MiB / 1GiB'
        runner = lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout=stats if argv[1] == 'stats' else '24\n', stderr='')
        orig = toolkit_serve.machine_jobs
        now = [1798240000.0]

        class Ids:
            def __init__(self, ids):
                self.ids_ = set(ids)

            def ids(self):
                return set(self.ids_)
        with tempfile.TemporaryDirectory() as tmp:
            write_record(tmp, 'job6', what='The sixth job, seen through the server', started=STARTED,
                         tickets=['A-BUG-77', 'A-TODO-77', 'NOT-KNOWN-77'], brief='briefs/job6.md',
                         started_by='the coordinator', branch='v0.0.77-job6', base=BASE)
            calls = []
            H.machine_docker, H.machine_cache, H.machine_cpu = 'docker', (0.0, None), None
            H.machine_io = toolkit_serve.MachineIo(
                'docker', run=lambda argv, **kw: subprocess.CompletedProcess(argv, 1, stdout='', stderr=''), clock=lambda: now[0])
            H.machine_io.tried = {n: now[0] for n in ('aw-wk-job6', 'amiwind-gate-engine-77', 'aw-odd')}   # no round now
            for minute in range(0, 32):                                       # job6: done, idle for 31 minutes
                H.machine_io.activity.observe('aw-wk-job6', [now[0] - 1860 + minute * 60, 0.0, 1, 0, 0, 0, 0])
            H.machine_io.activity.observe('amiwind-gate-engine-77', [now[0] - 60, 2.5, 1, 0, 4096, 0, 0])
            H.machine_what = machine_what.Describer('docker', machine_what.Records('aw-wk-', tmp), None,
                                                    docker_ps([ps_line('aw-wk-job6', image='amiwind-gate-node:002-upd'),
                                                               ps_line('amiwind-gate-engine-77')], calls))
            H.tracker_bugs, H.tracker_todo = Ids(['A-BUG-77']), Ids(['A-TODO-77'])
            H.machine_idle_minutes, H.machine_settings = None, Path(tmp) / 'no-settings.json'
            toolkit_serve.machine_jobs = lambda docker='docker', run=subprocess.run: orig(docker, runner)
            server = toolkit_serve.ThreadingHTTPServer(('127.0.0.1', 0), H)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                def get():
                    with urllib.request.urlopen('http://127.0.0.1:%d/monitor/machine.json' % server.server_address[1], timeout=10) as r:
                        return json.loads(r.read())
                doc = get()
                jobs = {j['name']: j for j in doc['jobs']}
                job = jobs['aw-wk-job6']
                self.assertEqual((job['what'], job['source'], job['started'], job['brief'], job['started_by']),
                                 ('The sixth job, seen through the server', 'record', STARTED, 'briefs/job6.md',
                                  'the coordinator'))
                self.assertEqual((job['branch'], job['base'], job['image']), ('v0.0.77-job6', BASE, 'amiwind-gate-node:002-upd'))
                self.assertEqual(job['ticket_kinds'], {'A-BUG-77': 'bug', 'A-TODO-77': 'todo', 'NOT-KNOWN-77': None})
                self.assertEqual((job['activity']['state'], job['activity']['quiet_s'], job['activity']['limit_from']),
                                 ('idle', 1860, 'default'))
                gate = jobs['amiwind-gate-engine-77']
                self.assertEqual((gate['what'], gate['source'], gate['started_by']), ('Gate 77: its engine part.', 'name', 'gate run 77'))
                self.assertEqual((gate['activity']['state'], gate['activity']['what']), ('active', {'cores': 2.5, 'disk_write_bps': 4096}))
                self.assertEqual((jobs['aw-odd']['what'], jobs['aw-odd']['source'], jobs['aw-odd']['activity']), (None, 'none', None))
                self.assertNotIn('ticket_kinds', jobs['aw-odd'])
                self.assertEqual(doc['idle_limit'], {'minutes': 30, 'from': 'default'})
                get()                                                        # within the cache's period
                self.assertEqual(len(calls), 1)                              # one docker ps per refresh, cached with it
                # the Toolkit setting moves the limit; the option wins over it
                H.machine_settings.write_text(json.dumps({'machine_idle_minutes': 45}), encoding='utf-8')
                self.assertEqual(toolkit_serve.machine_idle_limit(), (45, 'settings'))
                again = {j['name']: j for j in get()['jobs']}
                self.assertEqual(again['aw-wk-job6']['activity']['state'], 'watching')    # 31 min watched < 45
                H.machine_idle_minutes = 20
                self.assertEqual(toolkit_serve.machine_idle_limit(), (20, 'option'))
                H.machine_settings.write_text(json.dumps({'machine_idle_minutes': 0}), encoding='utf-8')
                H.machine_idle_minutes = None
                os.utime(H.machine_settings, (time.time() + 5, time.time() + 5))
                self.assertEqual(toolkit_serve.machine_idle_limit(), (30, 'default'))   # a bad setting is no setting
            finally:
                server.shutdown()
                server.server_close()
                toolkit_serve.machine_jobs = orig
                (H.machine_docker, H.machine_io, H.machine_cache, H.machine_cpu, H.machine_what, H.tracker_bugs,
                 H.tracker_todo, H.machine_idle_minutes, H.machine_settings) = saved

    def test_the_options_need_the_machine_view_and_a_good_value(self):
        with tempfile.TemporaryDirectory() as tmp:
            for argv in (['--machine-records', 'aw-wk-=%s' % tmp], ['--machine-services', __file__],
                         ['--machine-gates', tmp],
                         ['--machine-jobs', '--machine-records', tmp], ['--machine-jobs', '--machine-records', 'aw-wk-=%s/no' % tmp],
                         ['--machine-jobs', '--machine-services', str(Path(tmp) / 'missing.json')],
                         ['--machine-jobs', '--machine-gates', str(Path(tmp) / 'missing')],
                         ['--machine-jobs', '--machine-idle-minutes', '30'],
                         ['--machine-jobs', '--machine-io', '--machine-idle-minutes', '0']):
                with self.assertRaises(SystemExit, msg=argv):
                    toolkit_serve.main(argv)
        self.assertIsNone(toolkit_serve.Handler.machine_what)              # off unless --machine-jobs

    def test_the_options_are_documented(self):
        doc = toolkit_serve.__doc__
        for option in ('--machine-records PREFIX=DIR', '--machine-services FILE', '--machine-gates DIR',
                       '--machine-idle-minutes M'):
            self.assertIn(option, doc)
        page = (ROOT / 'docs' / 'AMIWIND_TOOLKIT.md').read_text(encoding='utf-8')
        for said in ('--machine-records', '--machine-services', '--machine-gates', '--machine-idle-minutes',
                     'machine_idle_minutes', 'idle_minutes', 'no description', 'no ticket'):
            self.assertIn(said, page)


if __name__ == '__main__':
    unittest.main()
