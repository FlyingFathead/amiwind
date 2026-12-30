# SPDX-License-Identifier: GPL-3.0-only
"""The master builder's broadcast (tools/aw_broadcast.py): the message form, calls for fixes reaching every lease
holder, build holds (builds refused, gates allowed), replies and the merge queue line, publish only after a passed
gate (checked by the SHA-256 of its result file), the new-builder message, the stale-base refusal that a
deferral with a reason lifts, and the working-version record a publish writes (one schema; line and worktree derived
from the published checkout's own git pointers; nothing written when a check fails; a copy that does not take fails
the publish). git and docker are replaced by fakes (one test also reads pointers made by a real git, when there is
one): nothing here runs a container. The fixtures are named folders under the system temporary folder that the
tests keep: nothing here removes a file."""
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
import aw  # noqa: E402
import aw_broadcast  # noqa: E402
import aw_service  # noqa: E402
from test_aw_service import FakeRunner  # noqa: E402

A, B, C, D, E = ('a' * 40, 'b' * 40, 'c' * 40, 'd' * 40, 'e' * 40)
F, G, H, K = ('f' * 40, '1' * 40, '2' * 40, '3' * 40)
VERSION = '0.0.36-dev3'
NEW = '0.0.78-dev1'


def kept_folder(name):
    """A new folder named after NAME under <system temporary folder>/aw-broadcast-tests, kept after the test."""
    root = Path(tempfile.gettempdir()) / 'aw-broadcast-tests'
    root.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix=f'{name[:60]}-', dir=root)).resolve()


def snapshot(root):
    """{relative path: SHA-256} of every file under ROOT (a refused publish must leave it exactly as it was)."""
    return {path.relative_to(root).as_posix(): aw.file_sha256(path)
            for path in sorted(Path(root).rglob('*')) if path.is_file()}

FAKE_GATE = '''
import os, sys
from pathlib import Path
n, out = sys.argv[1], Path(sys.argv[2])
files = {
    'repo': 'gate %s repo %s head %s dirty 0' % (n, os.environ['REPO'], os.environ['FAKE_HEAD']),
    'preflight': 'preflight-exit=0\\nok',
    'suite': 'suite-exit=0\\n{"started": "a", "tests_run": 5, "failures": 0, "errors": 0, "successful": true}',
    'hostparity': 'host-parity-linux-exit=0\\nhost-parity-windows-exit=0',
    'engine': 'engine-exit=0\\n0',
    'smoke': 'smoke-exit=0\\nPASS',
}
for name, text in files.items():
    (out / ('par-%s-%s.out' % (n, name))).write_text(text + '\\n')
'''


def norm(path):
    return os.path.normcase(os.path.abspath(str(path))).replace('\\', '/')


class FakeRepo:
    """A small commit graph shared by every worktree: A <- B (the builder fix) <- D; A <- C; A <- E (unrelated)."""

    def __init__(self):
        self.ancestors = {A: {A}, B: {A, B}, C: {A, C}, D: {A, B, D}, E: {A, E}}
        self.refs = {'integration/latest': A}
        self.heads = {}
        self.versions = {}      # commit: its VERSION file (default VERSION)
        self.others = set()     # objects that are no commit (blobs, trees): they make short ids ambiguous
        self.git_dirs = []      # every --git-dir a call named
        self.calls = []         # (the checkout, the --git-dir it named or None, the git arguments) of every git call
        self.ancestor_calls = []

    def merge_base(self, one, two):
        if one in self.ancestors.get(two, ()):
            return one
        common = self.ancestors.get(one, set()) & self.ancestors.get(two, set())
        return max(common, key=lambda commit: len(self.ancestors[commit])) if common else None

    def resolve(self, repo, rev):
        rev = rev[:-len('^{commit}')] if rev.endswith('^{commit}') else rev
        if rev == 'HEAD':
            return self.heads.get(norm(repo))
        rev = rev[len('refs/heads/'):] if rev.startswith('refs/heads/') else rev
        if rev in self.refs:
            return self.refs[rev]
        matches = [full for full in self.ancestors if len(rev) >= 4 and full.startswith(rev.lower())]
        return matches[0] if len(matches) == 1 else None

    def git(self, repo, *args):
        git_dir = None
        while args and args[0].startswith('--git-dir='):
            git_dir = args[0][len('--git-dir='):]
            self.git_dirs.append(git_dir)
            args = args[1:]
        self.calls.append((norm(repo), git_dir, args))
        if args[:1] == ('status',):
            return ''
        if args[:1] == ('rev-parse',) and args[-1].startswith('--disambiguate='):
            prefix = args[-1].split('=', 1)[1]
            if len(prefix) < 4:
                return None
            return '\n'.join(sorted(name for name in set(self.ancestors) | self.others if name.startswith(prefix)))
        if args[:1] == ('rev-parse',):
            return self.resolve(repo, args[-1])
        if args[:1] == ('for-each-ref',):
            name = args[-1][len('refs/heads/'):]
            return f'refs/heads/{name} {self.refs[name]}' if name in self.refs else ''
        if args[:1] == ('merge-base',):
            one, two = self.resolve(repo, args[1]), self.resolve(repo, args[2])
            return self.merge_base(one, two) if one and two else None
        if args[:1] == ('show',):
            commit = args[1].split(':')[0]
            return self.versions.get(commit, VERSION) + '\n' if commit in self.ancestors else None
        if args[:1] == ('update-ref',):
            ref, new, old = args[3][len('refs/heads/'):], args[4], args[5]
            if self.refs.get(ref, '0' * 40) != old:
                return None
            self.refs[ref] = new
            return ''
        return None

    def short(self, repo, rev='HEAD'):
        full = self.resolve(repo, rev)
        return full[:7] if full else None

    def is_ancestor(self, repo, commit, rev='HEAD'):
        self.ancestor_calls.append((str(repo), commit, rev))
        one, two = self.resolve(repo, commit), self.resolve(repo, rev)
        if not one or not two:
            return None
        return one in self.ancestors[two]

    def patch(self):
        stack = contextlib.ExitStack()
        stack.enter_context(mock.patch.object(aw, 'git', self.git))
        stack.enter_context(mock.patch.object(aw, 'git_short', self.short))
        stack.enter_context(mock.patch.object(aw, 'is_ancestor', self.is_ancestor))
        return stack


CHECK = getattr(aw_broadcast, 'POOL_CHECK_SCRIPT', None)


class PoolRunner:
    """Stands in for the containers of the build volume: the read-only check (answered OK for every copy, or
    OUTSIDE for the copies in OUTSIDE, as a symlinked folder would be) is kept in CHECKS, every write in CALLS and
    answered with the bytes' SHA-256 (WRONG: other bytes)."""

    def __init__(self, wrong=False, outside=()):
        self.calls, self.checks, self.wrong, self.outside = [], [], wrong, set(outside)

    def __call__(self, command, data):
        if CHECK and CHECK in command:
            self.checks.append(command)
            targets = command[command.index(CHECK) + 3:]
            lines = [f'OUTSIDE {target}: its folder is /elsewhere' if target in self.outside else f'OK {target}'
                     for target in targets]
            return (3 if self.outside & set(targets) else 0), '\n'.join(lines) + '\n'
        self.calls.append((command, data))
        digest = '0' * 64 if self.wrong else hashlib.sha256(data).hexdigest()
        return 0, f'{digest}  {command[-1]}\n'


class InterruptedRunner(PoolRunner):
    """Writes the copies like PoolRunner until copy number FAIL_AT (0 = the first), where the channel to its
    container breaks in the middle of the write."""

    def __init__(self, fail_at):
        super().__init__()
        self.fail_at = fail_at

    def __call__(self, command, data):
        if CHECK and CHECK in command:
            return super().__call__(command, data)
        if len(self.calls) == self.fail_at:
            self.calls.append((command, data))
            raise BrokenPipeError('the copy container went away in the middle of the write')
        return super().__call__(command, data)


def quiet(function, *args, **kwargs):
    with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
        value = function(*args, **kwargs)
    return value, out.getvalue() + err.getvalue()


class BroadcastBase(unittest.TestCase):
    BRANCHES = {'coordinator': 'v0.0.36-dev3line', 'worker-a': 'worker-a-line', 'worker-b': 'worker-b-line'}

    def setUp(self):
        self.base = kept_folder(self.id().rsplit('.', 1)[-1])
        self.main_git = self.base / 'main' / '.git'
        self.repo = FakeRepo()
        stack = self.repo.patch()
        stack.__enter__()
        self.addCleanup(stack.close)
        self.worktrees = {}
        for job, head in (('coordinator', B), ('worker-a', C), ('worker-b', D)):
            path = self.base / job
            self.checkout(path, self.BRANCHES[job], head, version=VERSION)
            self.worktrees[job] = path
        (self.base / 'gate').mkdir()
        (self.base / 'fake_gate.py').write_text(FAKE_GATE, encoding='utf-8')
        (self.base / 'WORKING_VERSION.json').write_text(json.dumps({'working_version': VERSION, 'head': 'aaaaaaa',
                                                                     'line': 'v0.0.36-dev'}) + '\n', encoding='utf-8')
        (self.base / 'integration-head.txt').write_text(
            'PUBLISHED (aw gate 1 PASSED): aaaaaaa  branch integration/latest (VERSION 0.0.36-dev3)\n'
            'CONTAINS: the start.\n', encoding='utf-8')
        config = {'schema': 'aw-config-1', 'state_dir': 'state', 'working_version_file': 'WORKING_VERSION.json',
                  'integration_ref': 'integration/latest', 'integration_head_file': 'integration-head.txt',
                  'gate': {'out_dir': 'gate', 'ranges': {'t': [10, 40]}, 'default_range': 't',
                           'command': [sys.executable, str(self.base / 'fake_gate.py'), '{number}',
                                       str(self.base / 'gate')]},
                  'build': {'image': 'builder:test', 'volume': 'pool-vol', 'inputs_volume': 'game-vol',
                            'workspace': '/vol/ws8', 'cpus': 24, 'memory': '44g', 'jobs': 24},
                  'broadcast': {'merge_queue_file': 'merge-queue.md', 'reply_within_min': 30,
                                'pool_working_version_files': ['/vol/WORKING_VERSION.json',
                                                               '/vol/ws8/cache/WORKING_VERSION.json']}}
        self.config_path = self.base / 'aw-config.json'
        self.config_path.write_text(json.dumps(config), encoding='utf-8')
        self.config = aw.load_config(self.config_path)
        for job, path in self.worktrees.items():
            aw.lease_worktree(self.config, str(path), job, purpose='job')

    def checkout(self, path, branch, head, admin_name=None, version=None):
        """Makes PATH a linked checkout of the fake repository, as git lays one out: its .git file names the admin
        folder main/.git/worktrees/ADMIN_NAME (default: the folder's own name), whose gitdir file points back at it
        and whose HEAD names BRANCH; BRANCH's tip is HEAD."""
        admin = self.main_git / 'worktrees' / (admin_name or path.name)
        admin.mkdir(parents=True, exist_ok=True)
        (admin / 'HEAD').write_text(f'ref: refs/heads/{branch}\n', encoding='utf-8')
        (admin / 'gitdir').write_text(f'{(path / ".git").as_posix()}\n', encoding='utf-8')
        (admin / 'commondir').write_text('../..\n', encoding='utf-8')
        path.mkdir(parents=True, exist_ok=True)
        (path / '.git').write_text(f'gitdir: {admin.as_posix()}\n', encoding='utf-8')
        if version:
            (path / 'VERSION').write_text(version + '\n', encoding='utf-8')
        self.repo.refs[branch] = head
        self.repo.heads[norm(path)] = head
        return admin

    def passed_gate(self, commit, version=VERSION, number=9):
        """(result file, its SHA-256) of a clean passed gate of COMMIT, as aw writes one."""
        results = Path(self.config['state_dir']) / 'results'
        results.mkdir(parents=True, exist_ok=True)
        short = commit[:7]
        path = results / f'gate-{number}-{short}.json'
        aw.write_json(path, {'schema': 'aw-result-1', 'request_id': f'r{number}', 'kind': 'gate', 'status': 'passed',
                             'version': 'v' + version, 'commit': short, 'head': short, 'gate': number,
                             'run_name': f'2026_12_30_v{version}_gate-{number}_{short}', 'time': aw.stamp(),
                             'started': aw.stamp(), 'finished': aw.stamp(), 'seconds': 1,
                             'numbers': {'tests_run': 5, 'failures': 0, 'errors': 0, 'engine_warnings': 0},
                             'steps': {}, 'failed_steps': [], 'failures': [], 'artifacts': [], 'logs': [],
                             'timings': {}, 'reuse': {'applicable': False}, 'leases': []})
        return str(path), aw.file_sha256(path)

    def gate(self, job, *extra):
        os.environ['FAKE_HEAD'] = self.repo.heads[norm(self.worktrees[job])][:7]
        self.addCleanup(os.environ.pop, 'FAKE_HEAD', None)
        code, text = quiet(aw.main, ['--config', str(self.config_path), 'gate', '--repo', str(self.worktrees[job]),
                                     '--reason', 'unit test', '--requester', job, '--quiet', *extra])
        results = sorted((Path(self.config['state_dir']) / 'results').glob('*.json'), key=os.path.getmtime)
        return code, json.loads(results[-1].read_text(encoding='utf-8')), text

    def cli(self, *argv, requester='coordinator'):
        who = [] if argv[0] == 'status' else ['--requester', requester]
        return quiet(aw.main, ['--config', str(self.config_path), *argv, *who])

    def publish(self, **kwargs):
        runner = kwargs.pop('runner', PoolRunner())
        document = aw_broadcast.publish(self.config, kwargs.pop('commit', 'bbbbbbb'),
                                        kwargs.pop('contains', 'fixes BUG-ONE-36 (the late heap check)'),
                                        'coordinator', repo=self.worktrees['coordinator'], runner=runner, **kwargs)
        return document, runner

    def build_request(self, job, **change):
        request = {'schema': 'aw-request-1', 'id': f'req-{job}', 'kind': 'build', 'repo': str(self.worktrees[job]),
                   'commit': self.repo.heads[norm(self.worktrees[job])][:7], 'purpose': 'full',
                   'version': 'v' + VERSION, 'reason': 'unit test', 'requester': job,
                   'time': '2026-10-10 22:00:00 +0300', 'options': {'flags': ['--no-npc-gallery']}}
        request.update(change)
        (code, path), _ = quiet(aw_service.submit, self.config, request, dry_run=True, runner=FakeRunner())
        result = json.loads(Path(path).read_text(encoding='utf-8')) if path else None
        return code, result


class MessageSchemaTests(unittest.TestCase):
    def message(self, **change):
        doc = {'schema': 'aw-message-1', 'id': 'msg-1', 'kind': 'builder-bug', 'time': '2026-10-10 22:00:00 +0300',
               'version': 'v0.0.36-dev3', 'integration_head': '7255e43', 'ids': ['BUILD-CHIM-HEAP-GATE-LATE-36'],
               'summary': 'the heap gate runs after the image step', 'hold': True,
               'reply_by': '2026-10-10 22:30:00 +0300', 'from': 'coordinator'}
        doc.update(change)
        return doc

    def test_schema_file_and_examples(self):
        data = aw.schema('aw-message-1')
        self.assertEqual((data['$id'], data['properties']['schema']['const']), ('aw-message-1', 'aw-message-1'))
        self.assertEqual(aw.validate(self.message(), data), [])
        self.assertEqual(aw.validate(self.message(kind='new-builder', reply_by=None, commit='bbbbbbb',
                                                  closes=['msg-1'], to='worker-a'), data), [])

    def test_bad_messages_are_refused(self):
        data = aw.schema('aw-message-1')
        self.assertTrue(aw.validate(self.message(kind='chat'), data))
        self.assertTrue(aw.validate(self.message(id='call-1'), data))
        self.assertTrue(aw.validate(self.message(ids=['lower-case-id']), data))
        self.assertTrue(aw.validate(self.message(time='2026-10-10T22:00'), data))
        self.assertTrue(aw.validate(self.message(extra=1), data))
        missing = self.message()
        del missing['hold']
        self.assertTrue(aw.validate(missing, data))

    def test_request_override_knows_build_hold(self):
        allow = aw.schema('aw-request-1')['properties']['override']['properties']['allow']['items']['enum']
        self.assertIn('build-hold', allow)
        self.assertIn('build-hold', aw_service.OVERRIDES)


class AnnounceTests(BroadcastBase):
    def test_announce_reaches_every_holder_but_the_sender(self):
        entry = aw_broadcast.announce(self.config, 'builder-bug', 'BUG-ONE-36,BUG-TWO-36', 'the heap gate runs late',
                                      True, 'coordinator')
        message = entry['message']
        self.assertEqual(sorted(entry['recipients']), ['worker-a', 'worker-b'])
        self.assertEqual((message['ids'], message['hold'], message['version'], message['integration_head']),
                         (['BUG-ONE-36', 'BUG-TWO-36'], True, 'v' + VERSION, 'aaaaaaa'))
        self.assertRegex(message['reply_by'], r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} [+-]\d{4}$')
        for job in ('worker-a', 'worker-b'):
            path = Path(self.config['state_dir']) / 'inbox' / job / f'{message["id"]}.json'
            doc = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(aw.validate(doc, aw.schema('aw-message-1')), [])
            self.assertEqual(doc['to'], job)
        self.assertFalse((Path(self.config['state_dir']) / 'inbox' / 'coordinator').exists())
        events = [json.loads(line)['event'] for line in aw.trial_log_path(self.config).read_text().splitlines()]
        self.assertIn('announce', events)

    def test_inbox_shows_unread_once(self):
        aw_broadcast.announce(self.config, 'builder-update', 'BUG-ONE-36', 'new reuse keys', False, 'coordinator')
        found, holds = aw_broadcast.inbox(self.config, 'worker-a')
        self.assertEqual(([item['message']['id'] for item in found], holds), (['msg-1'], []))
        self.assertEqual(aw_broadcast.inbox(self.config, 'worker-a')[0], [], 'read messages are not shown again')
        self.assertEqual(len(aw_broadcast.inbox(self.config, 'worker-a', show_all=True)[0]), 1)
        self.assertEqual(aw_broadcast.inbox(self.config, 'nobody')[0], [])

    def test_bad_ids_and_empty_summary_are_refused(self):
        with self.assertRaises(aw.AwError):
            aw_broadcast.announce(self.config, 'builder-bug', 'not-an-id', 'x', False, 'coordinator')
        with self.assertRaises(aw.AwError):
            aw_broadcast.announce(self.config, 'builder-bug', 'BUG-ONE-36', '  ', False, 'coordinator')

    def test_cli_announce_inbox_reply(self):
        code, text = self.cli('announce', '--kind', 'builder-bug', '--ids', 'BUG-ONE-36', '--summary', 'late check',
                              '--hold')
        self.assertEqual(code, 0, text)
        self.assertIn('worker-a, worker-b', text)
        code, text = self.cli('inbox', requester='worker-a')
        self.assertEqual(code, 0, text)
        self.assertIn('msg-1', text)
        self.assertIn('BUILD HOLD', text)
        code, text = self.cli('reply', 'msg-1', '--none', requester='worker-a')
        self.assertEqual(code, 0, text)
        code, text = self.cli('reply', 'msg-9', '--none', requester='worker-a')
        self.assertEqual(code, 2, text)
        code, text = self.cli('status')
        self.assertEqual(code, 0, text)
        self.assertIn('BUILD HOLD by msg-1', text)
        self.assertIn('not answered: worker-b', text)


class HoldTests(BroadcastBase):
    def test_hold_refuses_build_but_not_gate(self):
        aw_broadcast.announce(self.config, 'builder-bug', 'BUG-ONE-36', 'late heap check', True, 'coordinator')
        code, result = self.build_request('worker-b')
        self.assertEqual(code, 2)
        self.assertTrue(any(text.startswith('BUILD HOLD: call msg-1') for text in result['refusals']), result)
        code, result, text = self.gate('worker-b')
        self.assertEqual((code, result['status']), (0, 'passed'), text)

    def test_hold_override_with_reason(self):
        aw_broadcast.announce(self.config, 'builder-bug', 'BUG-ONE-36', 'late heap check', True, 'coordinator')
        code, result = self.build_request('worker-b', override={'reason': 'release build, owner exception',
                                                                'allow': ['build-hold']})
        self.assertFalse(any('BUILD HOLD' in text for text in result.get('refusals') or []), result)
        self.assertTrue(any(note.startswith('override (build-hold)') for note in result['notes']), result)

    def test_no_hold_no_refusal(self):
        aw_broadcast.announce(self.config, 'builder-update', 'BUG-ONE-36', 'new keys', False, 'coordinator')
        self.assertEqual(aw_broadcast.hold_refusals(self.config), [])


class ReplyTests(BroadcastBase):
    def test_replies_are_recorded_and_queued(self):
        aw_broadcast.announce(self.config, 'builder-bug', 'BUG-ONE-36', 'late heap check', True, 'coordinator')
        aw_broadcast.reply(self.config, 'msg-1', 'worker-a', 'none')
        aw_broadcast.reply(self.config, 'msg-1', 'worker-b', 'proposal', 'run the heap gate before the image step')
        info = aw_broadcast.summary(self.config)
        call = info['open_calls'][0]
        self.assertEqual((call['answered'], call['unanswered']),
                         ({'worker-a': 'none', 'worker-b': 'proposal'}, []))
        data = (self.base / 'merge-queue.md').read_bytes()
        self.assertNotIn(b'\r', data)
        lines = data.decode('utf-8').splitlines()
        self.assertEqual(len(lines), 2)
        self.assertRegex(lines[0], r'^\| \d{4}-\d{2}-\d{2} \d{2}:\d{2} [+-]\d{4} \[v0\.0\.36-dev3\] \| AW REPLY '
                                   r'\(worker-a\) \| msg-1 builder-bug BUG-ONE-36: no fix or proposal')
        self.assertIn('PROPOSAL: run the heap gate before the image step', lines[1])

    def test_commit_reply_must_resolve(self):
        aw_broadcast.announce(self.config, 'builder-bug', 'BUG-ONE-36', 'late heap check', False, 'coordinator')
        repo = str(self.worktrees['worker-b'])
        _, answer, _ = aw_broadcast.reply(self.config, 'msg-1', 'worker-b', 'commit', '', f'{repo}:ddddddd')
        self.assertEqual(answer['commit'], f'{repo}:{D[:12]}')
        with self.assertRaises(aw.AwError):
            aw_broadcast.reply(self.config, 'msg-1', 'worker-b', 'commit', '', f'{repo}:0123456')
        with self.assertRaises(aw.AwError):
            aw_broadcast.reply(self.config, 'msg-1', 'worker-b', 'commit', '', 'no-colon')
        with self.assertRaises(aw.AwError):
            aw_broadcast.reply(self.config, 'msg-1', 'worker-b', 'proposal', '')

    def test_late_reply_from_a_worker_without_lease(self):
        aw_broadcast.announce(self.config, 'builder-bug', 'BUG-ONE-36', 'late heap check', False, 'coordinator')
        aw_broadcast.reply(self.config, 'msg-1', 'worker-z', 'none')
        record = aw_broadcast.load_register(self.config)['messages'][0]['recipients']['worker-z']
        self.assertTrue(record['late'])


class PublishTests(BroadcastBase):
    def test_publish_refuses_an_ungated_commit(self):
        with self.assertRaisesRegex(aw.AwError, 'no passed gate of bbbbbbb'):
            self.publish()
        self.assertEqual(self.repo.refs['integration/latest'], A, 'nothing moved')

    def test_publish_refuses_a_changed_result_file(self):
        code, result, text = self.gate('coordinator')
        self.assertEqual(code, 0, text)
        path = Path(result['artifacts'][-1])
        path.write_text(path.read_text(encoding='utf-8').replace('"tests_run": 5', '"tests_run": 6'),
                        encoding='utf-8')
        with self.assertRaisesRegex(aw.AwError, 'the result file changed'):
            self.publish()
        self.assertEqual(self.repo.refs['integration/latest'], A)

    def test_publish_refuses_a_dirty_gate_and_a_given_hash_that_does_not_match(self):
        code, result, text = self.gate('coordinator')
        self.assertEqual(code, 0, text)
        path = result['artifacts'][-1]
        with self.assertRaisesRegex(aw.AwError, 'not the recorded'):
            self.publish(gate_result=path, gate_sha='f' * 64)
        document = json.loads(Path(path).read_text(encoding='utf-8'))
        document['notes'] = ['1 uncommitted/untracked paths (allowed: the result is NOT a clean abc gate)']
        aw.write_json(path, document)
        with self.assertRaisesRegex(aw.AwError, 'uncommitted'):
            self.publish(gate_result=path, gate_sha=aw.file_sha256(path))

    def test_publish_moves_the_head_and_posts_the_new_builder(self):
        aw_broadcast.announce(self.config, 'builder-bug', 'BUG-ONE-36', 'late heap check', True, 'coordinator')
        code, result, text = self.gate('coordinator')
        self.assertEqual(code, 0, text)
        document, runner = self.publish()
        self.assertEqual((document['status'], document['head'], document['closed'], document['holds_left']),
                         ('passed', 'bbbbbbb', ['msg-1'], []))
        self.assertEqual(document['gate']['sha256'], aw.file_sha256(result['artifacts'][-1]))
        self.assertEqual(self.repo.refs['integration/latest'], B)
        published = aw_service.published_integration(self.config)
        self.assertEqual(published['head'], 'bbbbbbb')
        self.assertIn('CONTAINS: fixes BUG-ONE-36', published['contains'][0])
        self.assertIn('aaaaaaa', (self.base / 'integration-head.txt').read_text(), 'older entries are kept')
        record_bytes = (self.base / 'WORKING_VERSION.json').read_bytes()
        record = json.loads(record_bytes)
        # line and worktree come from the checkout the commit was published from, never from the old record
        self.assertEqual((record['head'], record['working_version'], record['line'], record['worktree']),
                         ('bbbbbbb', VERSION, 'v0.0.36-dev3line', self.worktrees['coordinator'].as_posix()))
        self.assertEqual(aw_broadcast.record_problems(record), [])
        self.assertEqual([command[-1] for command, _ in runner.calls],
                         ['/vol/WORKING_VERSION.json', '/vol/ws8/cache/WORKING_VERSION.json'])
        for command, data in runner.calls:
            self.assertEqual(data, record_bytes)
            for flag in (['--pull', 'never'], ['--network', 'none'], ['--user', '1000:1000']):
                self.assertIn(command[command.index(flag[0]) + 1], flag[1:])
            self.assertIn('--name', command)
        self.assertEqual(aw_broadcast.hold_refusals(self.config), [], 'the hold is lifted')
        for job in ('worker-a', 'worker-b'):
            found, _ = aw_broadcast.inbox(self.config, job)
            new = [item['message'] for item in found if item['message']['kind'] == 'new-builder']
            self.assertEqual(len(new), 1, job)
            self.assertEqual((new[0]['commit'], new[0]['closes'], new[0]['hold_level']), ('bbbbbbb', ['msg-1'], True))
            self.assertIn("well, here is the new version", new[0]['text'])
            self.assertIn('aw reply msg-2 --defer', new[0]['text'])

    def test_publish_lists_proposals_and_keeps_unfixed_calls_open(self):
        aw_broadcast.announce(self.config, 'builder-bug', 'BUG-ONE-36', 'late heap check', True, 'coordinator')
        aw_broadcast.announce(self.config, 'builder-bug', 'BUG-TWO-36', 'stair walk uncached', True, 'coordinator')
        aw_broadcast.reply(self.config, 'msg-1', 'worker-b', 'proposal', 'move the check first')
        self.gate('coordinator')
        document, _ = self.publish(fixes='BUG-ONE-36', contains='the heap check runs first')
        self.assertEqual((document['closed'], document['holds_left']), (['msg-1'], ['msg-2']))
        self.assertEqual(document['proposals'], ['worker-b: move the check first'])
        message = aw_broadcast.load_register(self.config)['messages'][-1]['message']
        self.assertIn('Proposals received: worker-b: move the check first', message['text'])
        self.assertIn('BUILD HOLD still in force for: msg-2', message['text'])
        self.assertTrue(message['hold'])
        self.assertTrue(aw_broadcast.hold_refusals(self.config))

    def test_publish_refuses_a_commit_that_does_not_contain_the_head(self):
        self.repo.heads[norm(self.worktrees['coordinator'])] = E
        self.repo.refs[self.BRANCHES['coordinator']] = E
        self.repo.refs['integration/latest'] = B
        (self.base / 'integration-head.txt').write_text('PUBLISHED (aw gate 2 PASSED): bbbbbbb  x\nCONTAINS: y\n')
        self.repo.ancestors[E] = {A, E}
        os.environ['FAKE_HEAD'] = 'eeeeeee'
        self.addCleanup(os.environ.pop, 'FAKE_HEAD', None)
        # E lacks B, so its gate is refused as stale; give publish a passed gate record directly
        results = Path(self.config['state_dir']) / 'results'
        results.mkdir(parents=True, exist_ok=True)
        path = results / 'gate.json'
        aw.write_json(path, {'schema': 'aw-result-1', 'request_id': 'r', 'kind': 'gate', 'status': 'passed',
                             'version': 'v' + VERSION, 'commit': 'eeeeeee', 'head': 'eeeeeee',
                             'run_name': '2026_10_10_v0.0.36-dev3_gate-9_eeeeeee', 'time': aw.stamp(),
                             'started': aw.stamp(), 'finished': aw.stamp(), 'seconds': 1,
                             'numbers': {'tests_run': 5, 'failures': 0, 'errors': 0, 'engine_warnings': 0},
                             'steps': {}, 'failed_steps': [], 'failures': [], 'artifacts': [], 'logs': [],
                             'timings': {}, 'reuse': {'applicable': False}, 'leases': []})
        with self.assertRaisesRegex(aw.AwError, 'only moves forward'):
            self.publish(commit='eeeeeee', gate_result=str(path), gate_sha=aw.file_sha256(path))

    def test_publishers_list(self):
        self.config['broadcast']['publishers'] = ['coordinator']
        with self.assertRaisesRegex(aw.AwError, 'may not publish'):
            aw_broadcast.publish(self.config, 'bbbbbbb', 'x', 'worker-a', repo=self.worktrees['coordinator'])

    def test_pool_copy_mismatch_reports_failed(self):
        self.gate('coordinator')
        document, _ = self.publish(runner=PoolRunner(wrong=True))
        self.assertEqual((document['status'], document['message']), ('failed', None))
        self.assertIn('aw publish --resume', ' '.join(document['notes']))
        with self.assertRaisesRegex(aw.AwError, 'is not finished'):
            aw_broadcast.sync_version(self.config, runner=PoolRunner())
        document = aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
        self.assertEqual(document['status'], 'passed', document['failures'])
        digest, results = aw_broadcast.sync_version(self.config, runner=PoolRunner())
        self.assertEqual(digest, aw.file_sha256(self.base / 'WORKING_VERSION.json'))
        self.assertTrue(all(item['ok'] for item in results))


class StaleBaseTests(BroadcastBase):
    def published(self, hold_level=False):
        self.gate('coordinator')
        document, _ = self.publish(contains='a builder update', hold_level=hold_level)
        return document['message']

    def test_stale_base_is_refused_until_the_worker_defers(self):
        msg = self.published()
        code, result, text = self.gate('worker-a')
        self.assertEqual(code, 2, text)
        self.assertTrue(any(note.startswith('STALE BUILDER') and f'aw reply {msg} --defer' in note
                            for note in result['notes']), result['notes'])
        aw_broadcast.reply(self.config, msg, 'worker-a', 'defer', 'mid soak test; merging after it, about 23:30')
        code, result, text = self.gate('worker-a')
        self.assertEqual((code, result['status']), (0, 'passed'), text)
        self.assertTrue(any('deferred by worker-a' in note and 'about 23:30' in note for note in result['notes']))
        code, result = self.build_request('worker-a')
        self.assertNotIn('STALE', ' '.join(result.get('refusals') or []), result)
        code, result, text = self.gate('worker-b')
        self.assertEqual(code, 0, text)

    def test_hold_level_fix_refuses_builds_even_when_deferred(self):
        msg = self.published(hold_level=True)
        aw_broadcast.reply(self.config, msg, 'worker-a', 'defer', 'mid soak test; after it')
        code, result, text = self.gate('worker-a')
        self.assertEqual(code, 0, text)
        code, result = self.build_request('worker-a')
        self.assertEqual(code, 2)
        self.assertIn('hold-level builder fix', ' '.join(result['refusals']))

    def test_status_shows_each_holder(self):
        msg = self.published()
        aw_broadcast.reply(self.config, msg, 'worker-a', 'defer', 'after the soak')
        holders = aw_broadcast.summary(self.config)['new_builder']['holders']
        self.assertEqual(holders, {'worker-a': 'deferred: after the soak', 'worker-b': 'merged'})

    def test_merged_reply_must_contain_the_new_builder(self):
        msg = self.published()
        with self.assertRaisesRegex(aw.AwError, 'does not contain the new builder'):
            aw_broadcast.reply(self.config, msg, 'worker-a', 'commit', '', f'{self.worktrees["worker-a"]}:ccccccc')
        aw_broadcast.reply(self.config, msg, 'worker-b', 'commit', '', f'{self.worktrees["worker-b"]}:ddddddd')

    def test_gates_join_the_address_list(self):
        aw.release(self.config, next(lease['id'] for lease in aw.list_leases(self.config)
                                     if lease['requester'] == 'worker-b'), 'worker-b')
        self.assertNotIn('worker-b', aw_broadcast.holders(self.config))
        self.gate('worker-b')
        self.assertIn('worker-b', aw_broadcast.holders(self.config))


class RecordSchemaTests(unittest.TestCase):
    """config/schemas/aw-working-version-1.json: the fields of the working-version record and nothing else."""

    def record(self, **change):
        doc = {'working_version': NEW, 'line': 'v0.0.78-dev1line', 'worktree': '/work/worktrees/v0.0.78/dev1line',
               'line_worktree_note': 'derived by aw publish', 'head': 'e65df2c', 'updated': '2026-12-30 04:13 +0200',
               'note': 'aw publish e65df2c (aw gate 18568): v0.0.78-dev1'}
        doc.update(change)
        return {key: value for key, value in doc.items() if value is not None}

    def test_the_schema_file_is_shipped_and_valid_records_pass(self):
        self.assertEqual(aw.schema(aw_broadcast.RECORD_SCHEMA)['$id'], 'aw-working-version-1')
        listed = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        self.assertIn('config/schemas/aw-working-version-1.json', json.dumps(listed))
        for version in ('0.0.78', '0.0.78-dev1', '0.0.78-rc2', '1.12.300-dev40'):
            self.assertEqual(aw_broadcast.record_problems(self.record(working_version=version)), [], version)
        self.assertEqual(aw_broadcast.record_problems(self.record(note=None, line_worktree_note=None)), [])

    def test_bad_records_are_refused(self):
        bad = {'a v in the version': dict(working_version='v0.0.78-dev1'),
               'another suffix': dict(working_version='0.0.78-beta1'),
               'no line': dict(line=None), 'no worktree': dict(worktree=None), 'no head': dict(head=None),
               'no time': dict(updated=None), 'no version': dict(working_version=None),
               'an empty worktree': dict(worktree=''), 'a backslash path': dict(worktree='C:\\work\\dev1line'),
               'a line with a space': dict(line='v0.0.78 dev1line'), 'a head that is no hash': dict(head='HEAD'),
               'a time without its offset': dict(updated='2026-12-30 04:13'),
               'a field outside the schema': dict(integration_head='e65df2c'),
               'a version with a line break': dict(working_version=NEW + '\n'),
               'a note on two lines': dict(note='one\ntwo'), 'padding': dict(line=' v0.0.78-dev1line'),
               'a number for text': dict(head=7)}
        for why, change in bad.items():
            with self.subTest(why):
                self.assertTrue(aw_broadcast.record_problems(self.record(**change)), why)
        self.assertTrue(aw_broadcast.record_problems(['not', 'an', 'object']))


class WorkingRecordBase(BroadcastBase):
    """The working-version record a publish writes (WORKING-RECORD-LINE-STALE-78). The starting point is the fault as
    it was found: the record still names the v0.0.75 line and checkout, with the last release's 0.0.77 as its
    version, while the v0.0.78-dev1 commit is published. The v0.0.75 checkout's git admin folder is named after its
    folder (dev1line); the v0.0.78 checkout with the same folder name got dev1line11."""

    def setUp(self):
        super().setUp()
        # A <- B (the last release) <- F (v0.0.78-dev1) <- G <- H; K: a branch tip that moved on past F
        self.repo.ancestors.update({F: {A, B, F}, G: {A, B, F, G}, H: {A, B, F, G, H}, K: {A, B, F, K}})
        self.repo.versions.update({F: NEW, G: NEW, H: NEW, K: NEW})
        self.old = self.base / 'worktrees' / 'v0.0.75' / 'dev1line'
        self.checkout(self.old, 'v0.0.75-dev1line', B, admin_name='dev1line', version='0.0.75-dev1')
        self.new = self.base / 'worktrees' / 'v0.0.78' / 'dev1line'
        self.new_admin = self.checkout(self.new, 'v0.0.78-dev1line', F, admin_name='dev1line11', version=NEW)
        self.stale = {'working_version': '0.0.77', 'line': 'v0.0.75-dev1line', 'worktree': self.old.as_posix(),
                      'line_worktree_note': 'set by hand when the line opened', 'head': 'bbbbbbb',
                      'updated': '2026-12-25 18:00 +0200', 'note': 'aw publish bbbbbbb (aw gate 1): v0.0.77'}
        self.record_file = self.base / 'WORKING_VERSION.json'
        self.record_file.write_text(json.dumps(self.stale) + '\n', encoding='utf-8')
        self.repo.refs['integration/latest'] = B
        (self.base / 'integration-head.txt').write_text(
            'PUBLISHED (aw gate 1 PASSED): bbbbbbb  branch integration/latest (VERSION 0.0.77)\n'
            'CONTAINS: the last release.\n', encoding='utf-8')

    def publish_from(self, checkout, commit, gate, runner=None, contains='the v0.0.78 line opens'):
        runner = PoolRunner() if runner is None else runner
        document = aw_broadcast.publish(self.config, commit[:7], contains, 'coordinator', repo=checkout,
                                        gate_result=gate[0], gate_sha=gate[1], runner=runner)
        return document, runner

    def record(self):
        data = self.record_file.read_bytes()
        return data, json.loads(data)

    def assert_nothing_written(self, before, runner, why):
        self.assertEqual(snapshot(self.base), before, f'{why}: a refused publish wrote a file')
        self.assertEqual(self.repo.refs['integration/latest'], B, f'{why}: the integration ref moved')
        self.assertEqual(runner.calls, [], f'{why}: a build volume copy was written')

    def cli_with(self, runner, *argv):
        with mock.patch.object(aw_broadcast, 'run_with_input', runner):
            return self.cli(*argv)


class WorkingRecordTests(WorkingRecordBase):
    def test_a_v075_checkout_and_a_stale_v077_record_publishing_v078_dev1(self):
        gate = self.passed_gate(F, NEW, 18568)
        # from the v0.0.75 checkout the record would name: refused, nothing written
        before, runner = snapshot(self.base), PoolRunner()
        with self.assertRaisesRegex(aw.AwError, r'holds VERSION 0\.0\.75-dev1, the gated commit fffffff publishes '
                                                r'0\.0\.78-dev1') as caught:
            self.publish_from(self.old, F, gate, runner)
        self.assertIn('is on v0.0.75-dev1line at bbbbbbbbbbbb, not at the gated commit ffffffffffff',
                      str(caught.exception))
        self.assert_nothing_written(before, runner, 'the v0.0.75 checkout')
        # from the v0.0.78 checkout: every field derived afresh, nothing of the old record left
        document, runner = self.publish_from(self.new, F, gate)
        self.assertEqual(document['status'], 'passed', document['notes'])
        data, record = self.record()
        self.assertEqual(aw_broadcast.record_problems(record), [])
        self.assertEqual(sorted(record), ['head', 'line', 'line_worktree_note', 'note', 'updated', 'working_version',
                                          'worktree'])
        self.assertEqual((record['working_version'], record['line'], record['worktree'], record['head']),
                         (NEW, 'v0.0.78-dev1line', self.new.as_posix(), 'fffffff'))
        self.assertRegex(record['updated'], r'^\d{4}-\d{2}-\d{2} \d{2}:\d{2} [+-]\d{4}$')
        self.assertNotIn(b'v0.0.75', data)
        self.assertNotIn(b'set by hand', data)
        self.assertIn(self.new_admin.as_posix(), self.repo.git_dirs, 'the tip was read through the pointed admin')
        self.assertEqual([command[-1] for command, _ in runner.calls],
                         ['/vol/WORKING_VERSION.json', '/vol/ws8/cache/WORKING_VERSION.json'])
        self.assertEqual([sent for _, sent in runner.calls], [data, data], 'the same first-write bytes everywhere')
        self.assertEqual((document['record']['ok'], document['record']['sha256'], document['record']['line']),
                         (True, hashlib.sha256(data).hexdigest(), 'v0.0.78-dev1line'))
        self.assertEqual(aw_broadcast.current_version(self.config), 'v' + NEW)

    def test_a_same_version_branch_switch_names_the_new_line(self):
        self.publish_from(self.new, F, self.passed_gate(F, NEW, 21))
        self.assertEqual(self.record()[1]['line'], 'v0.0.78-dev1line')
        # the same checkout switched to another branch of the same version (VERSION unchanged)
        (self.new_admin / 'HEAD').write_text('ref: refs/heads/v0.0.78-dev1fix\n', encoding='utf-8')
        self.repo.refs['v0.0.78-dev1fix'] = G
        document, _ = self.publish_from(self.new, G, self.passed_gate(G, NEW, 22), contains='a fix on the dev1 line')
        self.assertEqual(document['status'], 'passed', document['notes'])
        record = self.record()[1]
        self.assertEqual((record['working_version'], record['line'], record['worktree'], record['head']),
                         (NEW, 'v0.0.78-dev1fix', self.new.as_posix(), '1111111'))
        # and another checkout of the same version on its own branch
        other = self.base / 'worktrees' / 'v0.0.78' / 'dev1fix'
        self.checkout(other, 'v0.0.78-dev1fix2', H, version=NEW)
        document, _ = self.publish_from(other, H, self.passed_gate(H, NEW, 23), contains='a second fix')
        self.assertEqual(document['status'], 'passed', document['notes'])
        record = self.record()[1]
        self.assertEqual((record['line'], record['worktree'], record['head']),
                         ('v0.0.78-dev1fix2', other.as_posix(), '2222222'))

    def test_a_wrong_tip_or_checkout_writes_nothing(self):
        gate = self.passed_gate(F, NEW, 31)
        dotgit = self.new / '.git'

        def write(path, text):
            Path(path).write_text(text, encoding='utf-8')

        def ref(name, value):
            self.repo.refs[name] = value

        cases = [
            ('the branch moved on after the gate', r'is on v0\.0\.78-dev1line at 333333333333, not at the gated commit '
             r'ffffffffffff \(an older commit of a branch that moved on\)',
             lambda: ref('v0.0.78-dev1line', K), lambda: ref('v0.0.78-dev1line', F)),
            ('the branch is at an unrelated commit', r'is on v0\.0\.78-dev1line at eeeeeeeeeeee, not at the gated '
             r'commit ffffffffffff: publish the tip', lambda: ref('v0.0.78-dev1line', E),
             lambda: ref('v0.0.78-dev1line', F)),
            ('a detached HEAD', r'is not on a branch \(HEAD f{40}\)',
             lambda: write(self.new_admin / 'HEAD', F + '\n'),
             lambda: write(self.new_admin / 'HEAD', 'ref: refs/heads/v0.0.78-dev1line\n')),
            ('the admin folder guessed from the folder name', r'names the git admin folder .*/worktrees/dev1line, but '
             r'that folder points back at .*/v0\.0\.75/dev1line/\.git, not at this checkout',
             lambda: write(dotgit, f'gitdir: {(self.main_git / "worktrees" / "dev1line").as_posix()}\n'),
             lambda: write(dotgit, f'gitdir: {self.new_admin.as_posix()}\n')),
            ('an admin folder that is not there', r'names the git admin folder .*/worktrees/gone, which is not there',
             lambda: write(dotgit, f'gitdir: {(self.main_git / "worktrees" / "gone").as_posix()}\n'),
             lambda: write(dotgit, f'gitdir: {self.new_admin.as_posix()}\n')),
            ('a .git file that is no pointer', r'is not a git pointer',
             lambda: write(dotgit, 'not a pointer\n'), lambda: write(dotgit, f'gitdir: {self.new_admin.as_posix()}\n')),
            ('a VERSION file of another version', r'holds VERSION 0\.0\.78-dev2, the gated commit fffffff publishes '
             r'0\.0\.78-dev1', lambda: write(self.new / 'VERSION', '0.0.78-dev2\n'),
             lambda: write(self.new / 'VERSION', NEW + '\n')),
            ('a version the schema refuses', r'to be written does not validate against aw-working-version-1: '
             r'\$\.working_version',
             lambda: (self.repo.versions.update({F: '0.0.78-beta1'}), write(self.new / 'VERSION', '0.0.78-beta1\n')),
             lambda: (self.repo.versions.update({F: NEW}), write(self.new / 'VERSION', NEW + '\n'))),
            ('a build volume copy outside the build volume', r'pool_working_version_files refused \(nothing was '
             r'written\): /tmp/x: not below the build volume mount /vol',
             lambda: self.config['broadcast'].update(pool_working_version_files=['/vol/WORKING_VERSION.json',
                                                                                 '/tmp/x']),
             lambda: self.config['broadcast'].update(pool_working_version_files=[
                 '/vol/WORKING_VERSION.json', '/vol/ws8/cache/WORKING_VERSION.json'])),
        ]
        register_file = aw_broadcast.register_path(self.config)

        def register_bytes():   # the file itself: a register made up for an absent file carries the clock
            return register_file.read_bytes() if register_file.is_file() else None

        register = register_bytes()
        for why, refusal, spoil, mend in cases:
            with self.subTest(why):
                spoil()
                try:
                    gate = self.passed_gate(F, self.repo.versions[F], 31)   # a gate of the version the commit holds
                    before, runner = snapshot(self.base), PoolRunner()
                    with self.assertRaisesRegex(aw.AwError, refusal):
                        self.publish_from(self.new, F, gate, runner)
                    self.assert_nothing_written(before, runner, why)
                    self.assertEqual(register_bytes(), register, f'{why}: a message was posted')
                finally:
                    mend()
        self.assertEqual(self.record()[1], self.stale)
        document, _ = self.publish_from(self.new, F, gate)
        self.assertEqual(document['status'], 'passed', 'the mended checkout publishes')

    def test_an_interrupted_copy_fails_the_publish_by_name(self):
        gate = self.passed_gate(F, NEW, 41)
        runner = InterruptedRunner(fail_at=1)
        document, _ = self.publish_from(self.new, F, gate, runner)
        self.assertEqual(document['status'], 'failed')
        data, record = self.record()
        self.assertEqual((record['line'], record['worktree']), ('v0.0.78-dev1line', self.new.as_posix()))
        self.assertEqual(runner.calls[0][1], data, 'the copy that took holds the bytes on disk')
        self.assertEqual([item['ok'] for item in document['pool']], [True, False])
        self.assertIn('interrupted: BrokenPipeError', document['pool'][1]['detail'])
        self.assertEqual(len(document['failures']), 1, document['failures'])
        self.assertRegex(document['failures'][0], r'^PARTIAL UPDATE: build volume working-version copies NOT updated '
                                                  r'\(1 of 2 written, .*\): /vol/ws8/cache/WORKING_VERSION\.json: '
                                                  r'interrupted: BrokenPipeError')
        logged = [json.loads(line) for line in aw.trial_log_path(self.config).read_text().splitlines()]
        self.assertEqual([row['publish']['status'] for row in logged if row['event'] == 'publish'], ['failed'])
        document = aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
        self.assertEqual(document['status'], 'passed', document['failures'])
        digest, results = aw_broadcast.sync_version(self.config, runner=PoolRunner())
        self.assertEqual((digest, [item['ok'] for item in results]), (hashlib.sha256(data).hexdigest(), [True, True]))

    def test_the_command_line_fails_a_partial_update_with_a_named_message(self):
        gate = self.passed_gate(F, NEW, 42)
        code, text = self.cli_with(InterruptedRunner(fail_at=0), 'publish', '--commit', 'fffffff', '--contains',
                                   'the v0.0.78 line opens', '--repo', str(self.new), '--gate-result', gate[0],
                                   '--gate-sha256', gate[1])
        self.assertEqual(code, 1, text)
        self.assertIn(': FAILED', text.splitlines()[0])
        self.assertIn('build volume copy /vol/WORKING_VERSION.json: NOT UPDATED', text)
        self.assertIn('aw publish: FAILED: PARTIAL UPDATE: build volume working-version copies NOT updated (1 of 2 '
                      'written', text)
        self.assertIn('new-builder message NOT POSTED', text)
        self.assertIn('NOT FINISHED', text)
        self.assertIn('aw publish --resume', text)
        self.assertIn('working-version record', text)
        self.assertIn('line v0.0.78-dev1line', text)
        code, text = self.cli_with(PoolRunner(), 'publish', '--resume', '--contains', 'something else')
        self.assertEqual(code, 2, text)
        code, text = self.cli_with(PoolRunner(), 'publish', '--resume')
        self.assertEqual(code, 0, text)
        self.assertIn('fffffff (v0.0.78-dev1) after gate 42', text)
        self.assertIn(': PASSED', text.splitlines()[0])
        code, text = self.cli_with(PoolRunner(), 'publish', '--resume', '--commit', 'fffffff')
        self.assertEqual(code, 0, text)
        self.assertIn('is already published (msg-1): nothing was changed', text)

    def test_a_copy_that_reads_back_other_bytes_is_named(self):
        document, _ = self.publish_from(self.new, F, self.passed_gate(F, NEW, 43), PoolRunner(wrong=True))
        self.assertEqual(document['status'], 'failed')
        self.assertTrue(all('read back SHA-256 ' + '0' * 64 in item['detail'] for item in document['pool']))
        self.assertIn('0 of 2 written', document['failures'][0])

    def test_a_checkout_seen_under_another_mount_point(self):
        gate = self.passed_gate(F, NEW, 51)
        written = 'X:/Project'
        (self.new / '.git').write_text(f'gitdir: {written}/main/.git/worktrees/dev1line11\n', encoding='utf-8')
        (self.new_admin / 'gitdir').write_text(f'{written}/worktrees/v0.0.78/dev1line/.git\n', encoding='utf-8')
        before, runner = snapshot(self.base), PoolRunner()
        with self.assertRaisesRegex(aw.AwError, 'which is not there .* needs broadcast.path_aliases'):
            self.publish_from(self.new, F, gate, runner)
        self.assert_nothing_written(before, runner, 'no alias')
        self.config['broadcast']['path_aliases'] = [[written, self.base.as_posix()]]
        document, _ = self.publish_from(self.new, F, gate)
        self.assertEqual(document['status'], 'passed', document['notes'])
        record = self.record()[1]
        self.assertEqual((record['line'], record['worktree']),
                         ('v0.0.78-dev1line', 'X:/Project/worktrees/v0.0.78/dev1line'))

    def test_a_dry_run_shows_the_record_and_writes_nothing(self):
        gate = self.passed_gate(F, NEW, 61)
        before, runner = snapshot(self.base), PoolRunner()
        with self.assertRaisesRegex(aw.AwError, 'holds VERSION 0.0.75-dev1'):
            aw_broadcast.publish(self.config, 'fffffff', 'the v0.0.78 line opens', 'coordinator', repo=self.old,
                                 gate_result=gate[0], gate_sha=gate[1], runner=runner, dry_run=True)
        document = aw_broadcast.publish(self.config, 'fffffff', 'the v0.0.78 line opens', 'coordinator',
                                        repo=self.new, gate_result=gate[0], gate_sha=gate[1], runner=runner,
                                        dry_run=True)
        self.assertEqual((document['status'], document['message'], document['failures']), ('dry-run', None, []))
        record = json.loads(document['record_text'])
        self.assertEqual(aw_broadcast.record_problems(record), [])
        self.assertEqual((record['working_version'], record['line'], record['worktree'], record['head']),
                         (NEW, 'v0.0.78-dev1line', self.new.as_posix(), 'fffffff'))
        self.assertEqual(document['record']['sha256'], hashlib.sha256(document['record_text'].encode()).hexdigest())
        self.assertEqual([item['file'] for item in document['pool']],
                         ['/vol/WORKING_VERSION.json', '/vol/ws8/cache/WORKING_VERSION.json'])
        self.assert_nothing_written(before, runner, 'the dry run')
        self.assertEqual(len(runner.checks), 1, 'the dry run asked the build volume, read-only')
        self.assertIn('pool-vol:/vol:ro', runner.checks[0])
        code, text = self.cli_with(runner, 'publish', '--commit', 'fffffff', '--contains', 'the v0.0.78 line opens',
                                   '--repo', str(self.new), '--gate-result', gate[0], '--gate-sha256', gate[1],
                                   '--dry-run')
        self.assertEqual(code, 0, text)
        self.assertIn('DRY RUN of fffffff (v0.0.78-dev1)', text)
        self.assertIn('"line": "v0.0.78-dev1line"', text)
        self.assertIn('PUBLISHED (aw gate 61 PASSED): fffffff', text)
        self.assertIn('build volume copy /vol/ws8/cache/WORKING_VERSION.json: would be written', text)
        self.assert_nothing_written(before, runner, 'the dry run on the command line')

    def test_sync_version_refuses_a_record_outside_the_schema(self):
        self.record_file.write_text(json.dumps(dict(self.stale, integration_head='bbbbbbb')) + '\n', encoding='utf-8')
        runner = PoolRunner()
        with self.assertRaisesRegex(aw.AwError, "unexpected 'integration_head'"):
            aw_broadcast.sync_version(self.config, runner=runner)
        self.assertEqual(runner.calls, [])


class FailedPublicationTests(WorkingRecordBase):
    """A publish that fails after the integration ref moved: nothing is
    announced, the calls and holds stay open, the stale record is never spread, and `aw publish --resume` finishes
    that same checked publication once; a second resume changes nothing."""

    CONTAINS = 'the v0.0.78 line opens; fixes BUG-ONE-36'

    def setUp(self):
        super().setUp()
        aw_broadcast.announce(self.config, 'builder-bug', 'BUG-ONE-36', 'the record goes stale', True, 'coordinator')
        self.gate_file = self.passed_gate(F, NEW, 71)

    @contextlib.contextmanager
    def replacing(self, target, how):
        """os.replace into TARGET raises (how='raise') or does nothing (how='skip'); every other rename works."""
        real = os.replace

        def replace(src, dst, *args, **kwargs):
            if Path(dst).resolve() == Path(target).resolve():
                if how == 'raise':
                    raise OSError(28, 'No space left on device', str(dst))
                return None
            return real(src, dst, *args, **kwargs)

        with mock.patch.object(os, 'replace', replace):
            yield

    def messages(self, kind='new-builder'):
        return [entry for entry in aw_broadcast.load_register(self.config)['messages']
                if entry['message']['kind'] == kind]

    def assert_failed_and_unannounced(self, document, record_is):
        self.assertEqual((document['status'], document['message'], document['to']), ('failed', None, []))
        self.assertTrue(document['failures'] and all(text.startswith('PARTIAL UPDATE') for text in document['failures']),
                        document['failures'])
        self.assertEqual(self.repo.refs['integration/latest'], F, 'the ref moved before the failure')
        self.assertEqual(aw_service.published_integration(self.config)['head'], 'bbbbbbb',
                         'no PUBLISHED entry for a publication that did not finish')
        self.assertEqual(self.record()[1] == self.stale, record_is == 'stale')
        self.assertEqual(self.messages(), [], 'no new-builder message after a failed publish')
        self.assertEqual([entry['status'] for entry in self.messages('builder-bug')], ['open'], 'the call stays open')
        self.assertTrue(aw_broadcast.hold_refusals(self.config), 'the hold stays')
        found, _ = aw_broadcast.inbox(self.config, 'worker-a')
        self.assertEqual([item['message']['kind'] for item in found], ['builder-bug'])
        logged = [json.loads(line) for line in aw.trial_log_path(self.config).read_text().splitlines()]
        last = [row['publish'] for row in logged if row['event'] == 'publish'][-1]
        self.assertEqual((last['status'], last['failures'], last['resume']),
                         ('failed', document['failures'], 'aw publish --resume'))
        self.assertEqual(aw_broadcast.publication(self.config)['status'], 'failed')
        # nothing else is published meanwhile, and the stale record is never spread
        with self.assertRaisesRegex(aw.AwError, 'not finished: run aw publish --resume'):
            self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        runner = PoolRunner()
        with self.assertRaisesRegex(aw.AwError, 'is not the published one: the publication of fffffff is not finished'):
            aw_broadcast.sync_version(self.config, runner=runner)
        self.assertEqual((runner.calls, runner.checks), ([], []))

    def assert_resumed_once(self):
        runner = PoolRunner()
        document = aw_broadcast.resume(self.config, 'coordinator', runner=runner)
        self.assertEqual(document['status'], 'passed', document['failures'])
        data, record = self.record()
        self.assertEqual((record['working_version'], record['line'], record['worktree'], record['head']),
                         (NEW, 'v0.0.78-dev1line', self.new.as_posix(), 'fffffff'))
        self.assertEqual(hashlib.sha256(data).hexdigest(), aw_broadcast.publication(self.config)['record_sha256'])
        self.assertEqual([sent for _, sent in runner.calls], [data, data], 'every copy written from the record')
        self.assertEqual(aw_service.published_integration(self.config)['head'], 'fffffff')
        posted = self.messages()
        self.assertEqual(len(posted), 1)
        self.assertEqual((posted[0]['message']['commit'], posted[0]['message']['closes']), ('fffffff', ['msg-1']))
        self.assertEqual(aw_broadcast.hold_refusals(self.config), [], 'the hold is lifted once it is finished')
        self.assertEqual(aw_broadcast.publication(self.config)['status'], 'published')
        self.assertFalse(Path(str(self.record_file) + '.aw-staged').exists(), 'the staged record went into place')
        # a second resume changes nothing more
        before, register, again = snapshot(self.base), aw_broadcast.load_register(self.config), PoolRunner()
        document = aw_broadcast.resume(self.config, 'coordinator', runner=again)
        self.assertEqual((document['status'], document['message']), ('already-published', posted[0]['message']['id']))
        self.assertEqual(snapshot(self.base), before)
        self.assertEqual(aw_broadcast.load_register(self.config), register)
        self.assertEqual((again.calls, again.checks), ([], []))
        digest, results = aw_broadcast.sync_version(self.config, runner=PoolRunner())
        self.assertEqual((digest, [item['ok'] for item in results]), (hashlib.sha256(data).hexdigest(), [True, True]))

    def test_a_record_write_that_raises_after_the_ref_moved(self):
        with self.replacing(self.record_file, 'raise'):
            document, runner = self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        self.assertRegex(document['failures'][0], r'^PARTIAL UPDATE: the working-version record .* was not written '
                                                  r'\(OSError: .*No space left on device.*\); its build volume copies '
                                                  r'were not written')
        self.assertEqual(runner.calls, [], 'no copy of a record that is not in place')
        self.assert_failed_and_unannounced(document, 'stale')
        self.assert_resumed_once()

    def test_a_record_write_that_does_not_take(self):
        with self.replacing(self.record_file, 'skip'):
            document, runner = self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        self.assertRegex(document['failures'][0], r'^PARTIAL UPDATE: the working-version record .* did not read back '
                                                  r'as written \(read back SHA-256 ')
        self.assertEqual(runner.calls, [])
        self.assert_failed_and_unannounced(document, 'stale')
        self.assert_resumed_once()

    def test_an_interrupted_second_copy(self):
        document, runner = self.publish_from(self.new, F, self.gate_file, InterruptedRunner(fail_at=1),
                                             contains=self.CONTAINS)
        self.assertEqual([item['ok'] for item in document['pool']], [True, False])
        self.assert_failed_and_unannounced(document, 'new')
        self.assert_resumed_once()

    def test_a_head_note_write_that_fails(self):
        with self.replacing(self.base / 'integration-head.txt', 'raise'):
            document, runner = self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        self.assertRegex(document['failures'][0], r'^PARTIAL UPDATE: the integration head note .* was not written')
        self.assertEqual(len(runner.calls), 2, 'the record and its copies were in place first')
        self.assert_failed_and_unannounced(document, 'new')
        self.assert_resumed_once()

    def test_a_publication_that_cannot_be_staged_moves_nothing(self):
        real = aw_broadcast.write_record

        def write_record(path, data):
            if str(path).endswith('.aw-staged'):
                raise OSError(13, 'Permission denied', str(path))
            return real(path, data)

        before, register, runner = snapshot(self.base), aw_broadcast.load_register(self.config), PoolRunner()
        with mock.patch.object(aw_broadcast, 'write_record', write_record):
            with self.assertRaisesRegex(aw.AwError, 'could not stage the publication of fffffff .*Permission denied.*'
                                                    'nothing was put in service and the integration ref did not move'):
                self.publish_from(self.new, F, self.gate_file, runner, contains=self.CONTAINS)
        self.assert_nothing_written(before, runner, 'a stage that failed')
        self.assertEqual(aw_broadcast.load_register(self.config), register)

    def test_sync_version_refuses_a_record_that_is_not_the_published_one(self):
        # the stale record and a head note that has moved on (no publication record at all)
        (self.base / 'integration-head.txt').write_text(
            'PUBLISHED (aw gate 71 PASSED): fffffff  branch integration/latest (VERSION 0.0.78-dev1; x)\nCONTAINS: y\n',
            encoding='utf-8')
        runner = PoolRunner()
        with self.assertRaisesRegex(aw.AwError, r'is not the published one: its head bbbbbbb is not the published '
                                                r'integration head fffffff; its version 0\.0\.77 is not the published '
                                                r'0\.0\.78-dev1; .*nothing was copied'):
            aw_broadcast.sync_version(self.config, runner=runner)
        self.assertEqual((runner.calls, runner.checks), ([], []))
        # a finished publication, then the record changed by hand (still schema-valid): its bytes are not the published
        (self.base / 'integration-head.txt').write_text(
            'PUBLISHED (aw gate 1 PASSED): bbbbbbb  branch integration/latest (VERSION 0.0.77)\nCONTAINS: z\n',
            encoding='utf-8')
        document, _ = self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        self.assertEqual(document['status'], 'passed', document['failures'])
        record = self.record()[1]
        self.record_file.write_text(json.dumps(dict(record, line='v0.0.75-dev1line')) + '\n', encoding='utf-8')
        with self.assertRaisesRegex(aw.AwError, r'is not the published one: its SHA-256 .* is not the .* the '
                                                r'publication of fffffff wrote'):
            aw_broadcast.sync_version(self.config, runner=runner)
        self.assertEqual((runner.calls, runner.checks), ([], []))


    def test_a_resume_refuses_a_checkout_or_config_that_changed(self):
        document, _ = self.publish_from(self.new, F, self.gate_file, InterruptedRunner(fail_at=1),
                                        contains=self.CONTAINS)
        self.assertEqual(document['status'], 'failed')
        build, broadcast = self.config['build'], self.config['broadcast']
        head_text = (self.new_admin / 'HEAD').read_text(encoding='utf-8')
        targets = list(broadcast['pool_working_version_files'])
        record_file, head_file = self.config['working_version_file'], self.config['integration_head_file']

        def setting(table, key, value):
            return lambda: table.__setitem__(key, value)

        def both(*steps):
            return lambda: [step() for step in steps]

        self.repo.refs['side'] = F
        drifts = [
            ('the line moved on to K', setting(self.repo.refs, 'v0.0.78-dev1line', K),
             setting(self.repo.refs, 'v0.0.78-dev1line', F), r'no longer holds the staged publication: .*is on '
                                                              r'v0\.0\.78-dev1line at 333333333333, not at the gated'),
            ('the checkout is on another branch', lambda: (self.new_admin / 'HEAD').write_text(
                'ref: refs/heads/side\n', encoding='utf-8'),
             lambda: (self.new_admin / 'HEAD').write_text(head_text, encoding='utf-8'),
             r'the checkout is now side at .*, the publication was staged from v0\.0\.78-dev1line'),
            ('the checkout holds VERSION 0.0.75-dev1', lambda: (self.new / 'VERSION').write_text(
                '0.0.75-dev1\n', encoding='utf-8'),
             lambda: (self.new / 'VERSION').write_text(NEW + '\n', encoding='utf-8'), r'holds VERSION 0\.0\.75-dev1'),
            ('another build volume', setting(build, 'volume', 'replacement-vol'), setting(build, 'volume', 'pool-vol'),
             r"build\.volume was 'pool-vol' when it was staged, is 'replacement-vol' now"),
            ('another mount', both(setting(build, 'mount', '/vol2'), setting(
                broadcast, 'pool_working_version_files', [target.replace('/vol/', '/vol2/') for target in targets])),
             both(setting(build, 'mount', '/vol'), setting(broadcast, 'pool_working_version_files', targets)),
             r"build\.mount was '/vol' when it was staged, is '/vol2' now"),
            ('another record file', setting(self.config, 'working_version_file', str(self.base / 'OTHER.json')),
             setting(self.config, 'working_version_file', record_file), r'working_version_file was'),
            ('another head note', setting(self.config, 'integration_head_file', str(self.base / 'other-head.txt')),
             setting(self.config, 'integration_head_file', head_file), r'integration_head_file was'),
            ('another integration ref', setting(self.config, 'integration_ref', 'integration/other'),
             setting(self.config, 'integration_ref', 'integration/latest'), r'integration_ref was'),
        ]
        for why, spoil, mend, pattern in drifts:
            with self.subTest(why):
                spoil()
                before, register, runner = snapshot(self.base), aw_broadcast.load_register(self.config), PoolRunner()
                try:
                    with self.assertRaisesRegex(aw.AwError, pattern):
                        aw_broadcast.resume(self.config, 'coordinator', runner=runner)
                    self.assertEqual(snapshot(self.base), before, f'{why}: a file changed')
                    self.assertEqual(aw_broadcast.load_register(self.config), register)
                    self.assertEqual((runner.calls, runner.checks), ([], []), f'{why}: the volume was used')
                    self.assertEqual(self.messages(), [])
                    self.assertTrue(aw_broadcast.hold_refusals(self.config))
                    self.assertEqual(self.repo.refs['integration/latest'], F)
                finally:
                    mend()
        self.assert_resumed_once()

    def test_a_delivery_that_fails_for_one_recipient(self):
        real = aw.write_json
        inbox_a, inbox_b = (Path(self.config['state_dir']) / 'inbox' / job / 'msg-2.json'
                            for job in ('worker-a', 'worker-b'))

        def write_json(path, document, *args, **kwargs):
            if Path(path) == inbox_b:
                raise OSError(5, 'Input/output error', str(path))
            return real(path, document, *args, **kwargs)

        with mock.patch.object(aw, 'write_json', write_json):
            document, _ = self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
            self.assertEqual((document['status'], document['message'], document['pending_message'],
                              document['delivered']), ('failed', None, 'msg-2', ['worker-a']))
            self.assertRegex(document['failures'][0], r'^INCOMPLETE ANNOUNCEMENT: msg-2 was not delivered to worker-b '
                                                      r'\(OSError: .*Input/output error')
            self.assertTrue(inbox_a.is_file())
            self.assertFalse(inbox_b.exists())
            self.assertEqual([(entry['message']['id'], entry['status']) for entry in self.messages()],
                             [('msg-2', 'pending')])
            self.assertEqual([entry['status'] for entry in self.messages('builder-bug')], ['open'], 'the call stays')
            self.assertTrue(aw_broadcast.hold_refusals(self.config), 'the hold stays')
            found, _ = aw_broadcast.inbox(self.config, 'worker-b')
            self.assertEqual([item['message']['kind'] for item in found], ['builder-bug'],
                             'an undelivered message is not in the inbox')
            logged = [json.loads(line) for line in aw.trial_log_path(self.config).read_text().splitlines()]
            self.assertEqual([row.get('incomplete') for row in logged if row['event'] == 'publish'],
                             [document['failures']])
            with self.assertRaisesRegex(aw.AwError, 'is not finished'):
                aw_broadcast.sync_version(self.config, runner=PoolRunner())
            first = aw_broadcast.load_register(self.config)
            delivered_a = self.messages()[0]['recipients']['worker-a']['delivered']
            file_a = inbox_a.read_bytes()
            # a resume while the inbox still fails: the same message, only the missing delivery tried again
            document = aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
            self.assertEqual((document['status'], document['pending_message']), ('failed', 'msg-2'))
            self.assertEqual(aw_broadcast.load_register(self.config)['next_seq'], first['next_seq'])
            self.assertEqual(len(self.messages()), 1)
            self.assertEqual(self.messages()[0]['recipients']['worker-a']['delivered'], delivered_a)
            self.assertEqual(inbox_a.read_bytes(), file_a)
            self.assertTrue(aw_broadcast.hold_refusals(self.config))
        self.assert_resumed_once()
        self.assertTrue(inbox_b.is_file())
        self.assertEqual(self.messages()[0]['recipients']['worker-a']['delivered'], delivered_a)


class PublicationJournalTests(WorkingRecordBase):
    """The last finished publication is kept apart from the attempts and decides what sync-version copies; one
    publish, resume or sync at a time (the publication lock); an attempt's state is never overwritten by another;
    an update-ref without an answer is read again, never taken for 'not moved'."""

    CONTAINS = FailedPublicationTests.CONTAINS
    messages = FailedPublicationTests.messages

    def setUp(self):
        WorkingRecordBase.setUp(self)
        aw_broadcast.announce(self.config, 'builder-bug', 'BUG-ONE-36', 'the record goes stale', True, 'coordinator')
        self.gate_file = self.passed_gate(F, NEW, 71)

    assert_resumed_once = FailedPublicationTests.assert_resumed_once

    def git_at_with(self, change):
        real = aw_broadcast.git_at
        return mock.patch.object(aw_broadcast, 'git_at', lambda admin, repo, *args: change(real, admin, repo, args))

    def test_sync_keeps_the_last_finished_identity_after_an_abandoned_publish(self):
        document, _ = self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        self.assertEqual(document['status'], 'passed', document['failures'])
        self.repo.refs['v0.0.78-dev1line'] = G
        self.repo.heads[norm(self.new)] = G
        gate = self.passed_gate(G, NEW, 72)
        lost = self.git_at_with(lambda real, admin, repo, args: None if args[:1] == ('update-ref',)
                                else real(admin, repo, *args))
        with lost:
            with self.assertRaisesRegex(aw.AwError, 'could not move integration/latest to 1111111: it is at fffffff'):
                self.publish_from(self.new, G, gate, contains='the next one')
        self.assertEqual(aw_broadcast.publication(self.config)['status'], 'abandoned')
        data, record = self.record()
        self.record_file.write_text(json.dumps(dict(record, line='v0.0.75-dev1line', worktree=self.old.as_posix()))
                                    + '\n', encoding='utf-8')
        runner = PoolRunner()
        with self.assertRaisesRegex(aw.AwError, r'is not the published one: its SHA-256 .* is not the .* the '
                                                r'publication of fffffff wrote'):
            aw_broadcast.sync_version(self.config, runner=runner)
        self.assertEqual((runner.calls, runner.checks), ([], []))
        self.record_file.write_bytes(data)
        digest, results = aw_broadcast.sync_version(self.config, runner=PoolRunner())
        self.assertEqual((digest, [item['ok'] for item in results]), (hashlib.sha256(data).hexdigest(), [True, True]))

    def test_sync_without_a_finished_publication_asks_the_records_own_checkout(self):
        runner = PoolRunner()
        with self.assertRaisesRegex(aw.AwError, r'no finished publication is recorded .*does not confirm it: .*holds '
                                                r'VERSION'):
            aw_broadcast.sync_version(self.config, runner=runner)
        self.assertEqual((runner.calls, runner.checks), ([], []))
        self.repo.refs['integration/latest'] = F
        good = dict(self.stale, working_version=NEW, line='v0.0.78-dev1line', worktree=self.new.as_posix(),
                    head='fffffff')
        self.record_file.write_text(json.dumps(good) + '\n', encoding='utf-8')
        (self.base / 'integration-head.txt').write_text(
            'PUBLISHED (aw gate 71 PASSED): fffffff  branch integration/latest (VERSION 0.0.78-dev1; x)\nCONTAINS: y\n',
            encoding='utf-8')
        with self.assertRaisesRegex(aw.AwError, r'it is v0\.0\.78-dev1line at .*, the record says v0\.0\.75-dev1line'):
            self.record_file.write_text(json.dumps(dict(good, line='v0.0.75-dev1line')) + '\n', encoding='utf-8')
            aw_broadcast.sync_version(self.config, runner=runner)
        self.record_file.write_text(json.dumps(good) + '\n', encoding='utf-8')
        digest, results = aw_broadcast.sync_version(self.config, runner=PoolRunner())
        self.assertEqual([item['ok'] for item in results], [True, True])

    def test_a_refused_resume_leaves_the_attempt_as_it_is(self):
        self.config['broadcast']['publishers'] = ['coordinator']
        silent = self.git_at_with(lambda real, admin, repo, args: None if args[:1] in (('update-ref',),
                                                                                         ('for-each-ref',))
                                  else real(admin, repo, *args))
        with silent:
            with self.assertRaisesRegex(aw.AwError, 'held as ref-unknown'):
                self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        path = aw_broadcast.publication_path(self.config)
        before = path.read_bytes()
        self.assertEqual(json.loads(before)['status'], 'ref-unknown')
        # the ref reads again (at B: it never moved); a drifted config, an unauthorized sender, or both
        cases = [('another build volume, an unauthorized sender', 'intruder', 'replacement-vol', 'intruder may not'),
                 ('an unauthorized sender', 'intruder', 'pool-vol', 'intruder may not publish'),
                 ('another build volume', 'coordinator', 'replacement-vol', r"build\.volume was 'pool-vol'")]
        for why, sender, volume, pattern in cases:
            with self.subTest(why):
                self.config['build']['volume'] = volume
                snap, runner = snapshot(self.base), PoolRunner()
                try:
                    with self.assertRaisesRegex(aw.AwError, pattern):
                        aw_broadcast.resume(self.config, sender, runner=runner)
                finally:
                    self.config['build']['volume'] = 'pool-vol'
                self.assertEqual(path.read_bytes(), before, f'{why}: the attempt changed')
                self.assertEqual(snapshot(self.base), snap)
                self.assertEqual((runner.calls, runner.checks), ([], []))
        # the authorized caller with the staged config reconciles it: the ref never moved, so it is abandoned
        with self.assertRaisesRegex(aw.AwError, r'\(abandoned\) never moved the integration ref'):
            aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
        self.assertEqual(aw_broadcast.publication(self.config)['status'], 'abandoned')

    def test_a_journal_only_failure_reports_what_was_done(self):
        real = aw.write_json
        journal = aw_broadcast.committed_path(self.config)

        def write_json(path, document, *args, **kwargs):
            if Path(path) == journal:
                raise OSError(28, 'No space left on device', str(path))
            return real(path, document, *args, **kwargs)

        with mock.patch.object(aw, 'write_json', write_json):
            document, runner = self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        self.assertEqual(len(runner.calls), 2)
        self.assertEqual((document['status'], document['message'], document['to'], document['closed'],
                          document['holds_left'], document['delivered']),
                         ('failed', 'msg-2', ['worker-a', 'worker-b'], ['msg-1'], [], ['worker-a', 'worker-b']))
        self.assertRegex(document['failures'][0], r'the record of the finished publication .*aw-published\.json could '
                                                  r'not be written \(OSError: .*No space left on device')
        said = ' '.join(document['notes'])
        self.assertIn('msg-2 was delivered to worker-a, worker-b, the calls msg-1 were closed and the holds left are '
                      'none', said)
        self.assertNotIn('no call was closed', said)
        self.assertEqual([(entry['message']['id'], entry['status']) for entry in self.messages()], [('msg-2', 'posted')])
        self.assertEqual([entry['status'] for entry in self.messages('builder-bug')], ['closed'])
        self.assertEqual(aw_broadcast.hold_refusals(self.config), [])
        with self.assertRaisesRegex(aw.AwError, 'is not finished'):
            aw_broadcast.sync_version(self.config, runner=PoolRunner())
        inboxes = {path: path.read_bytes() for path in (Path(self.config['state_dir']) / 'inbox').rglob('*.json')}
        register = aw_broadcast.load_register(self.config)
        data = self.record_file.read_bytes()
        head_note = (self.base / 'integration-head.txt').read_bytes()
        # the recovery writes the journal and nothing else
        again = PoolRunner()
        document = aw_broadcast.resume(self.config, 'coordinator', runner=again)
        self.assertEqual((document['status'], document['message']), ('passed', 'msg-2'), document['failures'])
        self.assertEqual(again.calls, [], 'no build volume copy was rewritten')
        self.assertEqual({path: path.read_bytes() for path in inboxes}, inboxes, 'the delivered files were left alone')
        self.assertEqual(sorted((Path(self.config['state_dir']) / 'inbox').rglob('*.json')), sorted(inboxes))
        self.assertEqual(aw_broadcast.load_register(self.config), register)
        self.assertEqual((self.record_file.read_bytes(), (self.base / 'integration-head.txt').read_bytes()),
                         (data, head_note))
        self.assertTrue(journal.is_file())
        self.assertEqual(aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())['status'],
                         'already-published')
        digest, results = aw_broadcast.sync_version(self.config, runner=PoolRunner())
        self.assertEqual([item['ok'] for item in results], [True, True])

    def announced_but_unjournaled(self):
        """A publish announced in full (msg-2 to both workers, msg-1 closed) whose journal write failed."""
        real, journal = aw.write_json, aw_broadcast.committed_path(self.config)

        def write_json(path, document, *args, **kwargs):
            if Path(path) == journal:
                raise OSError(28, 'No space left on device', str(path))
            return real(path, document, *args, **kwargs)

        with mock.patch.object(aw, 'write_json', write_json):
            document, _ = self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        self.assertEqual((document['status'], document['message'], document['closed']), ('failed', 'msg-2', ['msg-1']))
        return journal

    def inbox_files(self):
        return {path: path.read_bytes() for path in (Path(self.config['state_dir']) / 'inbox').rglob('*.json')}

    def assert_kept_outcome(self, document, why):
        self.assertEqual((document['status'], document['message'], document['to'], document['closed'],
                          document['holds_left']), ('failed', 'msg-2', ['worker-a', 'worker-b'], ['msg-1'], []), why)
        self.assertNotIn('no call was closed', ' '.join(document['notes']), why)

    def assert_recovers(self, journal):
        document = aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
        self.assertEqual((document['status'], document['message'], document['closed']), ('passed', 'msg-2', ['msg-1']),
                         document['failures'])
        self.assertTrue(journal.is_file())
        self.assertEqual([entry['message']['id'] for entry in self.messages()], ['msg-2'])
        digest, results = aw_broadcast.sync_version(self.config, runner=PoolRunner())
        self.assertEqual([item['ok'] for item in results], [True, True])

    def test_an_announced_recovery_checks_the_head_note_entry(self):
        journal = self.announced_but_unjournaled()
        note = self.base / 'integration-head.txt'
        text = note.read_text(encoding='utf-8')
        self.assertIn('(VERSION 0.0.78-dev1;', text)
        note.write_text(text.replace('(VERSION 0.0.78-dev1;', '(VERSION 0.0.75-dev1;', 1), encoding='utf-8')
        inboxes, register = self.inbox_files(), aw_broadcast.load_register(self.config)
        document = aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
        self.assertTrue(document['failures'], 'a head note with another version passed')
        self.assertRegex(document['failures'][0], r'the newest PUBLISHED entry of .* is not the one this publication '
                                                  r'wrote .*VERSION 0\.0\.75-dev1')
        self.assert_kept_outcome(document, 'the version in the head note changed')
        self.assertFalse(journal.exists(), 'the journal was written for a head note that does not match')
        self.assertEqual((self.inbox_files(), aw_broadcast.load_register(self.config)), (inboxes, register))
        note.write_text(text, encoding='utf-8')
        self.assert_recovers(journal)

    def test_an_announced_recovery_never_posts_again(self):
        journal = self.announced_but_unjournaled()
        path = aw_broadcast.register_path(self.config)
        register = json.loads(path.read_text(encoding='utf-8'))
        seq = register['next_seq']
        register['messages'] = [entry for entry in register['messages'] if entry['message']['id'] != 'msg-2']
        path.write_text(json.dumps(register), encoding='utf-8')
        before, inboxes = path.read_bytes(), self.inbox_files()
        document = aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
        self.assertTrue(document['failures'], 'a register without msg-2 passed')
        self.assertRegex(document['failures'][0], r'the announced message msg-2 is not in the register; it is not '
                                                  r'posted again')
        self.assert_kept_outcome(document, 'the register lost msg-2')
        self.assertEqual(path.read_bytes(), before, 'the register changed')
        self.assertEqual(json.loads(before)['next_seq'], seq)
        self.assertEqual(self.inbox_files(), inboxes, 'an inbox file was written')
        self.assertEqual(self.messages(), [], 'a new-builder message was created again')
        self.assertFalse(journal.exists())

    def test_an_announced_recovery_keeps_the_outcome_when_a_read_back_fails(self):
        journal = self.announced_but_unjournaled()
        data, note = self.record_file.read_bytes(), self.base / 'integration-head.txt'
        record, text = json.loads(data), note.read_bytes()
        self.assertIn(b'PUBLISHED', text)
        newest = text.decode('utf-8').split('PUBLISHED', 1)[1]
        cases = [('one space appended to the record', self.record_file, data + b' ',
                  r'no longer reads back as it was announced'),
                 ('the record head changed to B', self.record_file,
                  (json.dumps(dict(record, head='bbbbbbb')) + '\n').encode('utf-8'),
                  r'no longer reads back as it was announced'),
                 ('the head note entry changed to B', note,
                  text.replace(newest.encode('utf-8'), newest.replace('fffffff', 'bbbbbbb', 1).encode('utf-8'), 1),
                  r'the newest PUBLISHED entry of .* is not the one this publication wrote')]
        for why, path, spoiled, failure in cases:
            with self.subTest(why):
                self.assertNotEqual(spoiled, path.read_bytes())
                path.write_bytes(spoiled)
                inboxes, register = self.inbox_files(), aw_broadcast.load_register(self.config)
                document = aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
                self.assertRegex(' '.join(document['failures']), failure)
                self.assert_kept_outcome(document, why)
                self.assertEqual((self.inbox_files(), aw_broadcast.load_register(self.config)), (inboxes, register))
                self.assertEqual(path.read_bytes(), spoiled, f'{why}: the file was written again')
                self.assertFalse(journal.exists())
                path.write_bytes(data if path == self.record_file else text)
        self.assert_recovers(journal)

    def register_with(self, change):
        register = json.loads(aw_broadcast.register_path(self.config).read_text(encoding='utf-8'))
        change(register)
        return (json.dumps(register, indent=2) + '\n').encode('utf-8')

    def assert_refused_then_recovers(self, journal, cases):
        """Each case (why, file, spoiled bytes, failure): the resume is refused with the announced outcome kept and
        writes no journal, inbox file or register change; the file is put back after each case, whatever happened;
        then the resume recovers once."""
        register_file = aw_broadcast.register_path(self.config)
        for why, path, spoiled, failure in cases:
            with self.subTest(why):
                original = path.read_bytes()
                self.assertNotEqual(spoiled, original, why)
                path.write_bytes(spoiled)
                try:
                    inboxes, register = self.inbox_files(), register_file.read_bytes()
                    document = aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
                    self.assertRegex(' '.join(document['failures']), failure, why)
                    self.assert_kept_outcome(document, why)
                    self.assertEqual(self.inbox_files(), inboxes, f'{why}: an inbox file was written')
                    self.assertEqual(register_file.read_bytes(), register, f'{why}: the register changed')
                    self.assertFalse(journal.exists(), f'{why}: the journal was written')
                finally:
                    path.write_bytes(original)
        self.assert_recovers(journal)

    def test_an_announced_recovery_reads_the_head_note_as_the_service_does(self):
        journal = self.announced_but_unjournaled()
        note = self.base / 'integration-head.txt'
        text = note.read_text(encoding='utf-8')
        first = next(line for line in text.splitlines() if line.startswith('PUBLISHED'))
        self.assertIn(': fffffff ', first)
        shadowed = '  ' + first.replace('fffffff', 'bbbbbbb', 1) + '\n' + text
        note.write_text(shadowed, encoding='utf-8')
        try:
            self.assertEqual(aw_service.published_integration(self.config)['head'], 'bbbbbbb',
                             'the service reads the indented entry as the newest')
        finally:
            note.write_text(text, encoding='utf-8')
        self.assert_refused_then_recovers(journal, [
            ('an indented entry of B above the entry of F', note, shadowed.encode('utf-8'),
             r'the newest PUBLISHED entry of .* is not the one this publication wrote .*names the commit bbbbbbb'),
            ('no PUBLISHED entry at all', note, text.replace('PUBLISHED', 'published').encode('utf-8'),
             r'the note holds no PUBLISHED entry')])

    def test_an_announced_recovery_compares_each_inbox_file_whole(self):
        journal = self.announced_but_unjournaled()
        inbox = Path(self.config['state_dir']) / 'inbox'
        mine, theirs = inbox / 'worker-b' / 'msg-2.json', inbox / 'worker-a' / 'msg-2.json'
        held = json.loads(mine.read_text(encoding='utf-8'))
        self.assertEqual((held['id'], held['to'], held['commit']), ('msg-2', 'worker-b', 'fffffff'))
        refused = r'the inbox file .*worker-b/msg-2\.json is not the message as it was delivered to worker-b'
        self.assert_refused_then_recovers(journal, [
            ("worker-b's inbox file replaced by worker-a's", mine, theirs.read_bytes(), refused),
            ('only the inbox commit changed to bbbbbbb', mine,
             (json.dumps(dict(held, commit='bbbbbbb'), indent=2) + '\n').encode('utf-8'), refused)])

    def test_an_announced_recovery_needs_exactly_one_announcement(self):
        journal = self.announced_but_unjournaled()

        def copied(register, **fields):
            entry = json.loads(json.dumps(next(item for item in register['messages']
                                               if item['message']['id'] == 'msg-2')))
            entry.update(fields)
            return entry

        def duplicate(register):   # the same id again, of another attempt and still pending
            register['messages'].append(copied(register, publication='another-attempt', status='pending'))

        def second(register):      # the same commit and gate announced again under another id
            entry = copied(register)
            entry['message']['id'] = f'msg-{register["next_seq"]}'
            register['messages'].append(entry)

        path = aw_broadcast.register_path(self.config)
        self.assert_refused_then_recovers(journal, [
            ('a second msg-2 of another attempt, pending', path, self.register_with(duplicate),
             r'the register holds 2 messages under the id msg-2'),
            ('the same commit and gate under a second id', path, self.register_with(second),
             r'the register holds 2 new-builder messages of this commit and gate')])

    def test_an_announced_recovery_checks_the_calls_it_closed(self):
        journal = self.announced_but_unjournaled()

        def changed(clear, reopen):
            def change(register):
                for entry in register['messages']:
                    if clear and entry['message']['id'] == 'msg-2':
                        entry['message']['closes'] = []
                    if reopen and entry['message']['id'] == 'msg-1':
                        entry.update(status='open', closed=None, closed_by=None)
            return self.register_with(change)

        path = aw_broadcast.register_path(self.config)
        self.assert_refused_then_recovers(journal, [
            ('its closes cleared and msg-1 reopened, held again', path, changed(True, True),
             r'its message differs from the one announced \(closes\).*the call msg-1 is not closed by it'),
            ('its closes cleared, msg-1 left closed', path, changed(True, False),
             r'its message differs from the one announced \(closes\).*it closes -, the attempt recorded msg-1'),
            ('msg-1 reopened, held again', path, changed(False, True), r'the call msg-1 is not closed by it')])

    def test_an_announced_recovery_keeps_a_late_reply(self):
        journal = self.announced_but_unjournaled()
        aw_broadcast.reply(self.config, 'msg-2', 'worker-z', 'defer', 'fixture only')
        path = aw_broadcast.register_path(self.config)
        register, inboxes, runner = path.read_bytes(), self.inbox_files(), PoolRunner()
        late = json.loads(register)['messages'][-1]['recipients']['worker-z']
        self.assertEqual((late['late'], late['worktree'], late['delivered'], late['reply']['answer']),
                         (True, None, None, 'defer'))
        document = aw_broadcast.resume(self.config, 'coordinator', runner=runner)
        self.assertEqual((document['status'], document['message'], document['to'], document['closed']),
                         ('passed', 'msg-2', ['worker-a', 'worker-b'], ['msg-1']), document['failures'])
        self.assertTrue(journal.is_file())
        self.assertEqual((path.read_bytes(), self.inbox_files(), runner.calls), (register, inboxes, []),
                         'the late reply was dropped, or something was written or copied again')
        again = aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
        self.assertEqual(again['status'], 'already-published')
        digest, results = aw_broadcast.sync_version(self.config, runner=PoolRunner())
        self.assertEqual([item['ok'] for item in results], [True, True])

    def test_an_announced_recovery_takes_only_a_real_late_reply_for_one(self):
        journal = self.announced_but_unjournaled()
        aw_broadcast.reply(self.config, 'msg-2', 'worker-z', 'defer', 'fixture only')

        def changed(change):
            def edit(register):
                change(next(item for item in register['messages'] if item['message']['id'] == 'msg-2')['recipients'])
            return self.register_with(edit)

        def late(**fields):
            return changed(lambda recipients: recipients['worker-z'].update(fields))

        def drop(job):
            return changed(lambda recipients: recipients.pop(job))

        def moved(recipients):
            recipients['worker-a']['worktree'] = '/elsewhere'

        extra = r'its recipients worker-a, worker-b, worker-z are not the ones it was delivered to'
        path = aw_broadcast.register_path(self.config)
        self.assert_refused_then_recovers(journal, [
            ('the extra job has a delivery', path, late(delivered='2026-12-30 05:00:00 +0000'), extra),
            ('the extra job has a worktree', path, late(worktree='/elsewhere'), extra),
            ('the late flag is false', path, late(late=False), extra),
            ('the reply history is empty', path, late(replies=[]), extra),
            ('the last reply is not the current one', path, late(reply={'answer': 'proposal', 'requester': 'worker-z'}),
             extra),
            ('the reply names another job', path, changed(lambda recipients: (
                recipients['worker-z']['reply'].update(requester='worker-a'),
                recipients['worker-z']['replies'][-1].update(requester='worker-a'))), extra),
            ('an original holder is missing', path, drop('worker-b'),
             r'its recipients worker-a are not the ones it was delivered to \(worker-a, worker-b\)'),
            ('an original holder looks like a late reply', path, changed(lambda recipients: recipients['worker-b'].update(
                worktree=None, delivered=None, late=True, reply=recipients['worker-z']['reply'],
                replies=[recipients['worker-z']['reply']])),
             r'the delivery to worker-b is not the one recorded'),
            ('an original holder moved', path, changed(moved), r'the delivery to worker-a is not the one recorded')])

    def test_an_announced_recovery_keeps_an_interleaved_late_history(self):
        journal = self.announced_but_unjournaled()
        answers = [('worker-z', 'first; later'), ('worker-y', 'another late worker'), ('worker-z', 'second; later'),
                   ('worker-a', 'an original holder'), ('worker-z', 'third; later')]
        for job, text in answers:
            aw_broadcast.reply(self.config, 'msg-2', job, 'defer', text)

        def history(register):
            entry = next(item for item in register['messages'] if item['message']['id'] == 'msg-2')
            return {job: [answer['text'] for answer in record.get('replies') or []]
                    for job, record in sorted(entry['recipients'].items())}

        register_file = aw_broadcast.register_path(self.config)
        files = [register_file, self.record_file, self.base / 'integration-head.txt']
        kept = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in files}
        inboxes, runner = self.inbox_files(), PoolRunner()
        told = history(json.loads(kept[register_file][0]))
        self.assertEqual(told, {'worker-a': ['an original holder'], 'worker-b': [],
                                'worker-y': ['another late worker'],
                                'worker-z': ['first; later', 'second; later', 'third; later']})
        document = aw_broadcast.resume(self.config, 'coordinator', runner=runner)
        self.assertEqual((document['status'], document['message'], document['to'], document['closed']),
                         ('passed', 'msg-2', ['worker-a', 'worker-b'], ['msg-1']), document['failures'])
        self.assertTrue(journal.is_file())
        self.assertEqual({path: (path.read_bytes(), path.stat().st_mtime_ns) for path in files}, kept,
                         'the register, the working record or the head note was written again')
        self.assertEqual((self.inbox_files(), runner.calls), (inboxes, []), 'an inbox file or a copy was written')
        register = aw_broadcast.load_register(self.config)
        self.assertEqual(history(register), told)
        self.assertEqual(aw_broadcast.entry_by_id(register, 'msg-1')['status'], 'closed')
        again = aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
        self.assertEqual(again['status'], 'already-published')
        digest, results = aw_broadcast.sync_version(self.config, runner=PoolRunner())
        self.assertEqual([item['ok'] for item in results], [True, True])

    def test_an_announced_recovery_never_takes_an_original_holder_for_a_late_reply(self):
        journal = self.announced_but_unjournaled()
        stamp = '2026-12-30 05:40:00 +0000'
        answer = {'time': stamp, 'answer': 'defer', 'text': 'reshaped', 'commit': None, 'requester': 'worker-b',
                  'version': NEW}

        def reshape(register):   # worker-b, delivered to, made to look like a job that was never sent it
            entry = next(item for item in register['messages'] if item['message']['id'] == 'msg-2')
            entry['recipients']['worker-b'].update(worktree=None, delivered=None, late=True, read=stamp, reply=answer,
                                                   replies=[answer])

        spoiled = self.register_with(reshape)
        record = next(item for item in json.loads(spoiled)['messages']
                      if item['message']['id'] == 'msg-2')['recipients']['worker-b']
        self.assertTrue(aw_broadcast.late_reply('worker-b', record), 'the reshaped holder passes late_reply')
        self.assert_refused_then_recovers(journal, [
            ('worker-b reshaped as a late reply under its own name', aw_broadcast.register_path(self.config), spoiled,
             r'the delivery to worker-b is not the one recorded')])

    def test_an_announced_recovery_reports_an_unreadable_register(self):
        journal = self.announced_but_unjournaled()
        path = aw_broadcast.register_path(self.config)
        data = path.read_bytes()
        self.assert_refused_then_recovers(journal, [
            ('the register cut off halfway', path, data[:len(data) // 2],
             r'the register .* cannot be read \(JSONDecodeError')])

    def adopt(self, commit_version, disk_version, ref=B, record_version='0.0.77'):
        """The starting fixture with B's committed VERSION, the old checkout's VERSION file, the integration ref and
        the record's version set; head note, record and branch tip all name B."""
        self.repo.versions[B] = commit_version
        (self.old / 'VERSION').write_text(disk_version + '\n', encoding='utf-8')
        self.repo.refs['integration/latest'] = ref
        self.record_file.write_text(json.dumps(dict(self.stale, working_version=record_version)) + '\n',
                                    encoding='utf-8')

    def test_initial_sync_takes_the_version_from_the_commit(self):
        cases = [('the commit holds 0.0.75-dev1, record and file say 0.0.77', '0.0.75-dev1', '0.0.77',
                  r'the commit bbbbbbb holds VERSION 0\.0\.75-dev1, the record says 0\.0\.77'),
                 ('the file says 0.0.75-dev1, commit and record 0.0.77', '0.0.77', '0.0.75-dev1',
                  r'holds VERSION 0\.0\.75-dev1, the gated commit bbbbbbb publishes 0\.0\.77')]
        for why, commit_version, disk_version, pattern in cases:
            with self.subTest(why):
                self.adopt(commit_version, disk_version)
                runner = PoolRunner()
                with self.assertRaisesRegex(aw.AwError, pattern):
                    aw_broadcast.sync_version(self.config, runner=runner)
                self.assertEqual((runner.calls, runner.checks), ([], []), f'{why}: the volume was used')
        with self.subTest('the commit data cannot be read'):
            self.adopt('0.0.77', '0.0.77')
            runner = PoolRunner()
            unreadable = self.git_at_with(lambda real, admin, repo, args: None if args[:1] == ('show',)
                                          else real(admin, repo, *args))
            with unreadable, self.assertRaisesRegex(aw.AwError, r'the VERSION of the commit bbbbbbb cannot be read'):
                aw_broadcast.sync_version(self.config, runner=runner)
            self.assertEqual((runner.calls, runner.checks), ([], []))
        # the matching control: commit, file and record all 0.0.77
        self.adopt('0.0.77', '0.0.77')
        runner = PoolRunner()
        digest, results = aw_broadcast.sync_version(self.config, runner=runner)
        self.assertEqual(([item['ok'] for item in results], len(runner.checks)), ([True, True], 1))

    def test_initial_sync_checks_the_integration_ref(self):
        self.adopt('0.0.77', '0.0.77', ref=F)
        runner = PoolRunner()
        with self.assertRaisesRegex(aw.AwError, r'the integration ref integration/latest is at fffffff, not at the '
                                                r'record\'s bbbbbbb'):
            aw_broadcast.sync_version(self.config, runner=runner)
        self.assertEqual((runner.calls, runner.checks), ([], []))
        self.adopt('0.0.77', '0.0.77', ref=B)
        digest, results = aw_broadcast.sync_version(self.config, runner=PoolRunner())
        self.assertEqual([item['ok'] for item in results], [True, True])

    def test_a_publish_started_inside_another_waits_on_the_publication_lock(self):
        self.config['broadcast']['publication_lock_wait_s'] = 0.2
        inner = []

        def change(real, admin, repo, args):
            if args[:1] == ('update-ref',) and not inner:
                try:
                    inner.append(self.publish_from(self.new, F, self.gate_file, InterruptedRunner(fail_at=1),
                                                   contains=self.CONTAINS))
                except aw.AwError as exc:
                    inner.append(exc)
            return real(admin, repo, *args)

        with self.git_at_with(change):
            document, _ = self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        self.assertIsInstance(inner[0], aw.AwError)
        self.assertIn('holds the publication lock', str(inner[0]))
        self.assertEqual(document['status'], 'passed', document['failures'])
        self.assertEqual(len(self.messages()), 1)
        self.assertEqual(aw_broadcast.publication(self.config)['status'], 'published')

    def test_the_state_of_another_attempt_is_never_overwritten(self):
        document, _ = self.publish_from(self.new, F, self.gate_file, InterruptedRunner(fail_at=1),
                                        contains=self.CONTAINS)
        self.assertEqual(document['status'], 'failed')
        path = aw_broadcast.publication_path(self.config)
        winner, before = aw_broadcast.publication(self.config), path.read_bytes()
        for claim in (False, True):
            with self.assertRaisesRegex(aw.AwError, 'belongs to another attempt'):
                aw_broadcast.save_publication(self.config, dict(winner, attempt='another', status='abandoned'),
                                              claim=claim)
        self.assertEqual(path.read_bytes(), before)
        self.assert_resumed_once()

    def test_an_update_ref_without_an_answer_that_moved_the_ref(self):
        silent = self.git_at_with(lambda real, admin, repo, args: (real(admin, repo, *args), None)[1]
                                  if args[:1] == ('update-ref',) else real(admin, repo, *args))
        with silent:
            document, _ = self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        self.assertEqual(document['status'], 'passed', document['failures'])
        self.assertEqual(self.repo.refs['integration/latest'], F)

    def test_an_update_ref_and_a_ref_read_without_an_answer(self):
        silent = self.git_at_with(lambda real, admin, repo, args: None if args[:1] in (('update-ref',),
                                                                                         ('for-each-ref',))
                                  else real(admin, repo, *args))
        with silent:
            with self.assertRaisesRegex(aw.AwError, 'held as ref-unknown'):
                self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
            self.assertEqual(aw_broadcast.publication(self.config)['status'], 'ref-unknown')
            with self.assertRaisesRegex(aw.AwError, 'not finished: run aw publish --resume'):
                self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
            with self.assertRaisesRegex(aw.AwError, 'is not the published one'):
                aw_broadcast.sync_version(self.config, runner=PoolRunner())
            with self.assertRaisesRegex(aw.AwError, 'still cannot be read'):
                aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
        with self.assertRaisesRegex(aw.AwError, r'\(abandoned\) never moved the integration ref'):
            aw_broadcast.resume(self.config, 'coordinator', runner=PoolRunner())
        document, _ = self.publish_from(self.new, F, self.gate_file, contains=self.CONTAINS)
        self.assertEqual(document['status'], 'passed', document['failures'])
        self.assertEqual(self.messages()[0]['message']['closes'], ['msg-1'])


class PoolTargetTests(WorkingRecordBase):
    """The build volume copies are checked before the ref moves: canonical absolute POSIX file paths
    strictly below the mount, each file once after normalisation, a source to copy from, and their folders really
    inside the volume (asked of the volume, read-only). Every refusal leaves everything as it was."""

    def refused(self, why, pattern, runner=None):
        gate = self.passed_gate(F, NEW, 81)
        before, runner = snapshot(self.base), runner or PoolRunner()
        with self.assertRaisesRegex(aw.AwError, pattern):
            self.publish_from(self.new, F, gate, runner)
        self.assert_nothing_written(before, runner, why)
        return runner

    def test_copy_paths_that_are_not_canonical_or_unique_are_refused(self):
        cases = {
            'a .. part': ['/vol/../tmp/version.json'],
            'the mount itself as a . part': ['/vol/.'],
            'one file under two names': ['/vol/cache/a', '/vol/cache/./a'],
            'a doubled slash': ['/vol//WORKING_VERSION.json'],
            'a folder': ['/vol/cache/'],
            'the mount itself': ['/vol'],
            'a neighbour of the mount': ['/volume/WORKING_VERSION.json'],
            'a relative path': ['vol/WORKING_VERSION.json'],
            'a backslash': ['/vol\\WORKING_VERSION.json'],
            'the same file twice': ['/vol/WORKING_VERSION.json', '/vol/WORKING_VERSION.json'],
        }
        for why, targets in cases.items():
            with self.subTest(why):
                self.config['broadcast']['pool_working_version_files'] = targets
                runner = self.refused(why, r'pool_working_version_files refused \(nothing was written\): ')
                self.assertEqual(runner.checks, [], f'{why}: refused before the volume is asked')
        self.config['broadcast']['pool_working_version_files'] = ['/vol/cache/a', '/vol/cache/./a']
        with self.assertRaisesRegex(aw.AwError, r'/vol/cache/\./a: not canonical .*; /vol/cache/\./a: the same file '
                                                r'as /vol/cache/a'):
            aw_broadcast.pool_targets(self.config)

    def test_copies_without_a_source_are_refused(self):
        del self.config['working_version_file']
        self.refused('no working_version_file', r'2 copies are configured but the config has no working_version_file')

    def test_a_copy_whose_folder_leads_out_of_the_volume_is_refused(self):
        runner = self.refused('a symlinked folder', r'cannot be written safely \(asked of the volume, read-only; '
                                                    r'nothing was written\): OUTSIDE /vol/ws8/cache/WORKING_VERSION\.json',
                              PoolRunner(outside={'/vol/ws8/cache/WORKING_VERSION.json'}))
        self.assertEqual(len(runner.checks), 1)
        command = runner.checks[0]
        for flag, value in (('--pull', 'never'), ('--network', 'none'), ('-v', 'pool-vol:/vol:ro')):
            self.assertEqual(command[command.index(flag) + 1], value)
        self.assertEqual(command[-2:], ['/vol/WORKING_VERSION.json', '/vol/ws8/cache/WORKING_VERSION.json'])

    def test_the_volume_scripts_follow_symlinked_folders(self):
        shell = shutil.which('sh')
        if not shell or not hasattr(os, 'symlink'):
            return   # the scripts run in the build image's sh; the fake runner above covers the publish side
        base = kept_folder('volume-scripts')
        mount, outside = base / 'vol', base / 'outside'
        (mount / 'ws8' / 'cache').mkdir(parents=True)
        outside.mkdir()
        try:
            os.symlink(outside, mount / 'escape')
            os.symlink(mount / 'ws8', mount / 'inside')
        except OSError:
            return
        m = mount.as_posix()
        targets = [f'{m}/WORKING_VERSION.json', f'{m}/ws8/cache/WORKING_VERSION.json', f'{m}/inside/cache/W.json',
                   f'{m}/escape/WORKING_VERSION.json', f'{m}/missing/WORKING_VERSION.json', f'{m}/ws8']
        done = subprocess.run([shell, '-c', aw_broadcast.POOL_CHECK_SCRIPT, 'sh', m, *targets], capture_output=True,
                              text=True, timeout=60)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        lines = done.stdout.splitlines()
        self.assertEqual(lines[:3], [f'OK {target}' for target in targets[:3]])
        self.assertRegex(lines[3], rf'^OUTSIDE {targets[3]}: its folder is .*/outside$')
        self.assertEqual(lines[4:], [f'NO-FOLDER {targets[4]}', f'A-FOLDER {targets[5]}'])
        data = b'{"working_version": "0.0.78-dev1"}\n'
        done = subprocess.run([shell, '-c', aw_broadcast.POOL_SCRIPT, 'sh', m, targets[3]], input=data,
                              capture_output=True, timeout=60)
        self.assertEqual(done.returncode, 3, done.stdout + done.stderr)
        self.assertIn(b'OUTSIDE', done.stderr)
        self.assertEqual(list(outside.iterdir()), [], 'nothing was written outside the volume')
        done = subprocess.run([shell, '-c', aw_broadcast.POOL_SCRIPT, 'sh', m, targets[1]], input=data,
                              capture_output=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn(hashlib.sha256(data).hexdigest().encode(), done.stdout)
        self.assertEqual((mount / 'ws8' / 'cache' / 'WORKING_VERSION.json').read_bytes(), data)


class GateIdentityTests(WorkingRecordBase):
    """Which gate a publish accepts: every id in the result names exactly the published commit in the
    checkout's repository (a unique short receipt still counts), and the gate ran on the commit's version."""

    def gate_doc(self, number, **change):
        path, _ = self.passed_gate(F, NEW, number)
        document = json.loads(Path(path).read_text(encoding='utf-8'))
        document.update(change)
        aw.write_json(path, document)
        return path, aw.file_sha256(path)

    def test_an_ambiguous_other_or_wrong_version_gate_is_refused(self):
        self.repo.others.add('ffff' + '0' * 36)          # another object whose name starts with ffff
        cases = [
            ('an ambiguous four-digit commit and head', dict(commit='ffff', head='ffff'),
             r'the gated commit ffff is ambiguous \(2 objects start with it\)'),
            ('an ambiguous head', dict(commit='fffffff', head='ffff'), r'the gated head ffff is ambiguous'),
            ('another commit', dict(commit='1111111', head='1111111'), r'the gated commit 1111111 is 111111111111, '
                                                                       r'not ffffffffffff'),
            ('an id that names nothing', dict(commit='abcd123', head='abcd123'), r'the gated commit abcd123 names no '
                                                                                 r'object'),
            ('the gate of another version', dict(version='v0.0.75-dev1'), r'the gate ran on VERSION v0.0.75-dev1, the '
                                                                          r'commit fffffff publishes v0\.0\.78-dev1'),
        ]
        for number, (why, change, pattern) in enumerate(cases, 90):
            with self.subTest(why):
                gate = self.gate_doc(number, **change)
                before, runner = snapshot(self.base), PoolRunner()
                with self.assertRaisesRegex(aw.AwError, pattern):
                    self.publish_from(self.new, F, gate, runner)
                self.assert_nothing_written(before, runner, why)

    def test_a_unique_short_receipt_still_counts(self):
        self.repo.others.add('ffff' + '0' * 36)
        document, _ = self.publish_from(self.new, F, self.gate_doc(18568, commit='fffffff', head='fffffff'))
        self.assertEqual((document['status'], document['gate']['number']), ('passed', 18568), document['failures'])

    def test_a_version_with_two_leading_vs_is_refused(self):
        self.repo.versions[F] = 'vv' + NEW
        (self.new / 'VERSION').write_text('vv' + NEW + '\n', encoding='utf-8')
        gate = self.gate_doc(95)
        before, runner = snapshot(self.base), PoolRunner()
        with self.assertRaisesRegex(aw.AwError, r'the gate ran on VERSION v0\.0\.78-dev1, the commit fffffff publishes '
                                                r'vv0\.0\.78-dev1'):
            self.publish_from(self.new, F, gate, runner)
        self.assert_nothing_written(before, runner, 'vv')
        self.assertEqual(aw_broadcast.bare_version('vv0.0.78-dev1'), 'v0.0.78-dev1')
        self.assertEqual(aw_broadcast.bare_version('v0.0.78-dev1'), '0.0.78-dev1')


class CheckoutGitTests(WorkingRecordBase):
    """The checkout's own admin folder is resolved from both pointers before the first git command, and every git
    command of a publish names it: the commit lookup, the gate ids, the branch tip, the ancestry and
    the move of the integration ref. A container route reads pointers written in a drive form (X:/Project/...)
    under a local folder of its own, through broadcast.path_aliases."""

    def test_every_git_command_names_the_checkouts_own_admin_folder(self):
        gate = self.passed_gate(F, NEW, 101)
        self.repo.calls.clear()
        document, _ = self.publish_from(self.new, F, gate)
        self.assertEqual(document['status'], 'passed', document['failures'])
        mine = [(git_dir, args) for repo, git_dir, args in self.repo.calls if repo == norm(self.new)]
        self.assertTrue(mine)
        self.assertEqual({git_dir for git_dir, _ in mine}, {self.new_admin.as_posix()})
        self.assertEqual([args[0] for _, args in mine][:2], ['rev-parse', 'rev-parse'], 'the commit, by its admin')
        self.assertIn('update-ref', [args[0] for _, args in mine])
        self.assertEqual([call for call in self.repo.ancestor_calls if call[0] == str(self.new)], [],
                         'no ancestry check through the default git folder')
        others = {repo for repo, _, _ in self.repo.calls} - {norm(self.new)}
        self.assertLessEqual(others, {norm(path) for path in self.worktrees.values()},
                             'any other git command is the address list looking at the lease holders\' worktrees')

    def test_a_pointer_that_disagrees_is_refused_before_any_git_command(self):
        gate = self.passed_gate(F, NEW, 102)
        (self.new / '.git').write_text(f'gitdir: {(self.main_git / "worktrees" / "dev1line").as_posix()}\n',
                                       encoding='utf-8')
        self.repo.calls.clear()
        before, runner = snapshot(self.base), PoolRunner()
        with self.assertRaisesRegex(aw.AwError, 'another checkout owns it'):
            self.publish_from(self.new, F, gate, runner)
        self.assertEqual(self.repo.calls, [], 'no git command ran before the pointers were checked')
        self.assert_nothing_written(before, runner, 'the guessed admin folder')

    def test_the_container_route_pointers_with_the_alias(self):
        gate = self.passed_gate(F, NEW, 103)
        local = self.base / 'x' / 'Project'
        admin = local / 'main' / '.git' / 'worktrees' / 'dev1line11'
        checkout = local / 'worktrees' / 'v0.0.78' / 'dev1line'
        admin.mkdir(parents=True)
        checkout.mkdir(parents=True)
        (admin / 'HEAD').write_text('ref: refs/heads/v0.0.78-dev1line\n', encoding='utf-8')
        (admin / 'gitdir').write_text('X:/Project/worktrees/v0.0.78/dev1line/.git\n', encoding='utf-8')
        (admin / 'commondir').write_text('../..\n', encoding='utf-8')
        (checkout / '.git').write_text('gitdir: X:/Project/main/.git/worktrees/dev1line11\n', encoding='utf-8')
        (checkout / 'VERSION').write_text(NEW + '\n', encoding='utf-8')
        self.repo.calls.clear()
        before, runner = snapshot(self.base), PoolRunner()
        with self.assertRaisesRegex(aw.AwError, 'names the git admin folder X:/Project/main/.git/worktrees/'
                                                'dev1line11, which is not there .* needs broadcast.path_aliases'):
            self.publish_from(checkout, F, gate, runner)
        self.assertEqual(self.repo.calls, [])
        self.assert_nothing_written(before, runner, 'no alias')
        self.config['broadcast']['path_aliases'] = [['X:/Project', local.as_posix()]]
        document, _ = self.publish_from(checkout, F, gate)
        self.assertEqual(document['status'], 'passed', document['failures'])
        self.assertEqual({git_dir for repo, git_dir, _ in self.repo.calls if repo == norm(checkout)}, {admin.as_posix()})
        record = self.record()[1]
        self.assertEqual((record['line'], record['worktree']),
                         ('v0.0.78-dev1line', 'X:/Project/worktrees/v0.0.78/dev1line'))
        self.assertEqual(aw_broadcast.publication(self.config)['admin'], admin.as_posix())

    def test_a_dry_run_is_a_mode_of_its_own(self):
        gate = self.passed_gate(F, NEW, 104)
        dry = {'status': 'dry-run', 'failures': [], 'head': 'fffffff', 'version': 'v' + NEW, 'gate': {'number': 104},
               'ref': None, 'previous_ref': None, 'record': None, 'record_text': None, 'pool': [], 'holds_left': []}
        with mock.patch.object(aw_broadcast, 'publish', return_value=dry):
            code, text = self.cli('publish', '--commit', 'fffffff', '--contains', 'x', '--repo', str(self.new),
                                  '--gate-result', gate[0], '--gate-sha256', gate[1])
        self.assertEqual(code, 1, 'a dry-run answer without --dry-run is no publish')
        code, text = self.cli('publish', '--resume', '--dry-run')
        self.assertEqual(code, 2, text)


class RealCheckoutTests(unittest.TestCase):
    """The pointers as git itself writes them (when this machine has git): two checkouts with the same folder name, the
    older one owning the admin folder named after it, and a GIT_DIR left in the environment that names that older
    admin folder. The line is read from the checkout's own pointer, the tip through its own admin folder."""

    def git(self, env, *args):
        done = subprocess.run(['git', *args], capture_output=True, text=True, env=env, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout.strip()

    def test_real_pointers(self):
        if not shutil.which('git'):
            return   # the gate images may have no git; the fake checkouts above cover the same rules
        base = kept_folder('real-checkout')
        env = {key: value for key, value in os.environ.items() if not key.startswith('GIT_')}
        env.update(HOME=str(base), GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_AUTHOR_NAME='aw test', GIT_AUTHOR_EMAIL='aw-test@example.invalid',
                   GIT_COMMITTER_NAME='aw test', GIT_COMMITTER_EMAIL='aw-test@example.invalid')
        main = base / 'main'
        self.git(env, 'init', '-q', str(main))
        (main / 'VERSION').write_text('0.0.67-dev1\n', encoding='utf-8')
        self.git(env, '-C', str(main), 'add', 'VERSION')
        self.git(env, '-C', str(main), 'commit', '-q', '-m', 'old line')
        older = base / 'worktrees' / 'v0.0.67' / 'dev1line'
        self.git(env, '-C', str(main), 'worktree', 'add', '-q', '-b', 'v0.0.67-dev1line', str(older))
        newer = base / 'worktrees' / 'v0.0.78' / 'dev1line'
        self.git(env, '-C', str(main), 'worktree', 'add', '-q', '-b', 'v0.0.78-dev1line', str(newer))
        (newer / 'VERSION').write_text(NEW + '\n', encoding='utf-8')
        self.git(env, '-C', str(newer), 'commit', '-q', '-a', '-m', 'the v0.0.78-dev1 line')
        full = self.git(env, '-C', str(newer), 'rev-parse', 'HEAD')
        named = (newer / '.git').read_text(encoding='utf-8').split(':', 1)[1].strip()
        self.assertNotEqual(Path(named).name, 'dev1line', 'git gave the second dev1line its own admin folder')
        guessed = main / '.git' / 'worktrees' / 'dev1line'
        config = {'broadcast': {}}
        with mock.patch.dict(os.environ, {'GIT_DIR': str(guessed), 'GIT_WORK_TREE': str(newer)}):
            fields = aw_broadcast.checkout_fields(config, newer.resolve(), full, 'v' + NEW)
            self.assertEqual((fields['line'], fields['worktree']), ('v0.0.78-dev1line', newer.resolve().as_posix()))
            self.assertTrue(aw_broadcast.same_place(fields['admin'], named))
            with self.assertRaisesRegex(aw.AwError, 'is on v0.0.67-dev1line at .*, not at the gated commit'):
                aw_broadcast.checkout_fields(config, older.resolve(), full, 'v' + NEW)
            # the lookups a publish makes, through that admin folder, as git itself answers them
            admin, here = fields['admin'], newer.resolve()
            first = self.git(env, '-C', str(older), 'rev-parse', 'HEAD')
            self.assertEqual(aw_broadcast.object_names(admin, here, full[:7]), [full])
            self.assertEqual(aw_broadcast.resolve_commit(admin, here, full[:7]), full)
            self.assertEqual(aw_broadcast.object_names(admin, here, '0000000'), [])
            self.assertTrue(aw_broadcast.ancestor_at(admin, here, first, full))
            self.assertFalse(aw_broadcast.ancestor_at(admin, here, full, first))


if __name__ == '__main__':
    unittest.main()
