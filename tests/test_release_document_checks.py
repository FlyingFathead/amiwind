# SPDX-License-Identifier: GPL-3.0-only
"""The checks of a version's release documents, which a development snapshot's build gate defers to its kit.

What is proven here (config/release-document-checks.json, tools/release_document_checks.py, tools/run_tests.py):
  * the deferral, on a development snapshot's VERSION, leaves out exactly the listed tests and names each one;
  * the deferral fails unless every deferred test passes, beside the suite, on the same tree or on it with its version
    text set back to the previous version, so it defers only the version text the new version's documents bring;
  * the deferral is refused for a release candidate, a final or an unreadable VERSION, whatever the caller asks,
    without a previous version, and on a suite shard;
  * --only-release-documents runs exactly the listed tests and fails when one of them fails, skips or is missing;
  * the list cannot rot: its schema is checked, a listed test the suite no longer has fails the list check, and a
    listed test that passes on a no-documents fixture fails it too (it would not be a documents check).
The runner is run as a separate process on small fixture trees that carry their own VERSION, list and tests.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / 'tools') not in sys.path:
    sys.path.append(str(ROOT / 'tools'))  # appended: never ahead of src (TEST-WORKER-SYSPATH-32)
import release_document_checks as checks  # noqa: E402
import run_tests  # noqa: E402

RUNNER_FILES = ('run_tests.py', 'release_document_checks.py', 'blas_kernel.py', 'build_jobs.py', 'build_scratch.py')

# A tiny suite: two tests read the version's documents, two never do.
SUITE = {
    'test_fx_notes.py': '''
        import unittest
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        VERSION = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        class NotesTests(unittest.TestCase):
            def test_notes_exist(self):
                self.assertTrue((ROOT / 'docs' / ('RELEASE-v%s.md' % VERSION)).is_file(), 'no release notes')
            def test_arithmetic(self):
                self.assertEqual(2 + 2, 4)
    ''',
    'test_fx_changelog.py': '''
        import unittest
        from pathlib import Path
        ROOT = Path(__file__).resolve().parents[1]
        VERSION = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
        class ChangelogTests(unittest.TestCase):
            def test_mentions_version(self):
                self.assertIn('v' + VERSION, (ROOT / 'docs' / 'CHANGELOG.md').read_text(encoding='utf-8'))
    ''',
    'test_fx_code.py': '''
        import unittest
        class CodeTests(unittest.TestCase):
            def test_code(self):
                self.assertTrue(True)
    ''',
}
NOTES = 'test_fx_notes.NotesTests.test_notes_exist'
CHANGELOG = 'test_fx_changelog.ChangelogTests.test_mentions_version'
UNRELATED = ['test_fx_code.CodeTests.test_code', 'test_fx_notes.NotesTests.test_arithmetic']


def check_list(rows, **extra):
    data = dict(schema=1, title='fixture list', about='fixture',
                measured=dict(without_documents='a version commit', with_documents='its documents',
                              how='the fixture', date='15 December 2026'),
                checks=[dict(test=test, documents=documents, reads='the fixture documents')
                        for test, documents in sorted(rows)])
    data.update(extra)
    return data


FIXTURE_LIST = check_list([(NOTES, ['docs/RELEASE-v{version}.md']), (CHANGELOG, ['docs/CHANGELOG.md'])])


class FixtureCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='amiwind-release-docs-test-')
        self.tmp = Path(self._tmp.name)
        self.addCleanup(self._tmp.cleanup)

    def tree(self, version, data=FIXTURE_LIST, documents=False, suite=SUITE, name='repo', previous='9.9.8',
             previous_notes=True):
        """A repository fixture as a version commit makes it: the runner's own files, VERSION, the list, the suite,
        the emulator presets of PREVIOUS and of VERSION, PREVIOUS's documents (None: no previous version at all;
        PREVIOUS_NOTES false: its release notes missing) and (DOCUMENTS) the documents of VERSION."""
        root = self.tmp / name
        (root / 'tools').mkdir(parents=True)
        for filename in RUNNER_FILES:
            shutil.copyfile(ROOT / 'tools' / filename, root / 'tools' / filename)
        (root / 'VERSION').write_text(version + '\n', encoding='utf-8')
        (root / 'config').mkdir()
        (root / 'config' / 'release-document-checks.json').write_text(json.dumps(data, indent=1), encoding='utf-8')
        (root / 'tests').mkdir()
        for filename, text in suite.items():
            (root / 'tests' / filename).write_text(textwrap.dedent(text), encoding='utf-8')
        (root / 'docs').mkdir()
        (root / 'docs' / 'CHANGELOG.md').write_text('# Changelog\n', encoding='utf-8')
        presets = root / 'resources' / 'emulators'
        presets.mkdir(parents=True)
        for each in (previous, version):
            if each and checks.version_key(each) is not None:
                (presets / ('AmiWind-v%s-FS-UAE.fs-uae' % each)).write_text('# AmiWind v%s\n' % each, encoding='utf-8')
        if previous:
            self.write_documents(root, previous, notes=previous_notes)
        if documents:
            self.write_documents(root, version)
        return root

    @staticmethod
    def write_documents(root, version, notes=True, changelog=True):
        if notes:
            (root / 'docs' / ('RELEASE-v%s.md' % version)).write_text('# notes\n', encoding='utf-8')
        if changelog:
            path = root / 'docs' / 'CHANGELOG.md'
            path.write_text(path.read_text(encoding='utf-8').replace('# Changelog\n', '# Changelog\n\n## v%s\n'
                                                                    % version, 1), encoding='utf-8')

    def runner(self, root, *options):
        report = self.tmp / ('report-%d.json' % len(list(self.tmp.glob('report-*.json'))))
        command = [sys.executable, '-B', str(root / 'tools' / 'run_tests.py'), '-s', str(root / 'tests'),
                   '--jobs', '2', '--json', str(report), *options]
        result = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=300,
                                env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
        data = json.loads(report.read_text(encoding='utf-8')) if report.is_file() else None
        return result, data

    @staticmethod
    def ran(report):
        return sorted({row['test'] for row in report['results']})


class DeferTests(FixtureCase):
    def test_a_development_snapshot_defers_exactly_the_listed_tests_and_names_each(self):
        root = self.tree('9.9.9-dev1')
        plain, report = self.runner(root)
        self.assertEqual(plain.returncode, 1, 'without the documents the listed tests fail in a full run')
        self.assertEqual(sorted(row['test'] for row in report['failed']), sorted([NOTES, CHANGELOG]))
        result, report = self.runner(root, '--defer-release-documents')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.ran(report), sorted(UNRELATED), 'every other test runs, the listed ones do not')
        record = report['release_documents']
        self.assertEqual((record['mode'], record['version']), ('defer', '9.9.9-dev1'))
        self.assertEqual([row['test'] for row in record['deferred']], sorted([NOTES, CHANGELOG]))
        for test, document in ((NOTES, 'docs/RELEASE-v{version}.md'), (CHANGELOG, 'docs/CHANGELOG.md')):
            self.assertIn('DEFERRED-TO-KIT %s | %s\n' % (test, document), result.stdout)
        self.assertIn('deferred to the kit=2', result.stdout)
        self.assertEqual(record['deferred_check'],
                         dict(version='9.9.9-dev1', passed=[], previous_version='9.9.8',
                              passed_at_previous=sorted([NOTES, CHANGELOG]), not_passed=[]))
        self.assertIn('0 pass on this commit, 2 pass at the previous version 9.9.8', result.stdout)

    def test_a_deferred_check_that_passes_neither_here_nor_at_the_previous_version_fails_the_gate(self):
        # A page stale for its data, not for the new version: it fails with the old version text too.
        root = self.tree('9.9.9-dev1', previous_notes=False)
        result, report = self.runner(root, '--defer-release-documents')
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(report['failed'], [], 'the suite itself passed')
        self.assertFalse(report['successful'])
        check = report['release_documents']['deferred_check']
        self.assertEqual(check['passed_at_previous'], [CHANGELOG])
        self.assertEqual(check['not_passed'], [dict(test=NOTES, status='failed', previous_status='failed')])
        self.assertIn('DEFERRED-CHECK-NOT-PASSED %s | on this commit: failed; at the previous version: failed'
                      % NOTES, result.stdout)
        self.assertIn('deferred checks passing neither here nor at the previous version=1', result.stdout)
        self.assertEqual((root / 'VERSION').read_text(encoding='utf-8'), '9.9.9-dev1\n', 'the tree is untouched')

    def test_a_deferral_on_a_commit_that_has_its_documents_passes_without_the_previous_version(self):
        root = self.tree('9.9.9-dev1', documents=True, previous_notes=False)
        result, report = self.runner(root, '--defer-release-documents')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(report['release_documents']['deferred_check'],
                         dict(version='9.9.9-dev1', passed=sorted([NOTES, CHANGELOG]), previous_version=None,
                              passed_at_previous=[], not_passed=[]))

    def test_a_deferral_without_a_previous_version_is_refused(self):
        root = self.tree('9.9.9-dev1', previous=None)
        result, report = self.runner(root, '--defer-release-documents')
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('no version before 9.9.9-dev1', result.stderr)
        self.assertIsNone(report)

    def test_no_release_document_mode_runs_on_a_suite_shard(self):
        root = self.tree('9.9.9-dev1')
        for option in ('--defer-release-documents', '--only-release-documents'):
            with self.subTest(option=option):
                result, report = self.runner(root, option, '--shard', '1/2')
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn('never on one suite shard', result.stderr)
                self.assertIsNone(report)
                with self.assertRaises(ValueError):
                    run_tests.run(str(root / 'tests'), shard=(1, 2), release_documents=option.split('-')[2])

    def test_the_deferral_does_not_hide_a_failure_of_any_other_test(self):
        suite = dict(SUITE)
        suite['test_fx_code.py'] = SUITE['test_fx_code.py'].replace('assertTrue(True)', 'assertTrue(False)')
        result, report = self.runner(self.tree('9.9.9-dev1', suite=suite), '--defer-release-documents')
        self.assertEqual(result.returncode, 1)
        self.assertEqual([row['test'] for row in report['failed']], ['test_fx_code.CodeTests.test_code'])

    def test_a_release_candidate_a_final_or_a_bad_version_is_refused(self):
        for version in ('9.9.9-rc1', '9.9.9', '9.9.9-dev', '9.9.9-dev1x', 'dev1', ''):
            with self.subTest(version=version):
                root = self.tree(version, name='repo-%s' % (version or 'empty'))
                result, report = self.runner(root, '--defer-release-documents')
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn('refused', result.stderr)
                self.assertIn('not a development snapshot', result.stderr)
                self.assertIsNone(report, 'nothing ran, no report')
                listed = subprocess.run([sys.executable, '-B', str(root / 'tools' / 'run_tests.py'), '-s',
                                         str(root / 'tests'), '--list', '--defer-release-documents'],
                                        cwd=root, capture_output=True, text=True, timeout=120)
                self.assertEqual(listed.returncode, 2, listed.stdout)

    def test_the_python_interface_refuses_the_same_way(self):
        root = self.tree('9.9.9-rc2', documents=True)
        modules = {'test_fx_notes': ['test_fx_notes.NotesTests.test_arithmetic', NOTES], 'test_fx_changelog': [CHANGELOG]}
        with self.assertRaises(checks.Refused):
            run_tests.release_document_plan('defer', modules, root=root)
        run_only, record = run_tests.release_document_plan('only', modules, root=root)
        self.assertEqual(run_only, {'test_fx_notes': [NOTES], 'test_fx_changelog': [CHANGELOG]})
        (root / 'VERSION').write_text('9.9.9-dev3\n', encoding='utf-8')
        run_only, record = run_tests.release_document_plan('defer', modules, root=root)
        self.assertEqual(run_only, {'test_fx_notes': ['test_fx_notes.NotesTests.test_arithmetic'],
                                    'test_fx_changelog': []})
        self.assertEqual([row['test'] for row in record['deferred']], sorted([NOTES, CHANGELOG]))

    def test_the_list_mode_lists_what_each_mode_runs(self):
        root = self.tree('9.9.9-dev1')
        for option, expected in (('--defer-release-documents', sorted(UNRELATED)),
                                 ('--only-release-documents', sorted([NOTES, CHANGELOG]))):
            with self.subTest(option=option):
                listed = subprocess.run([sys.executable, '-B', str(root / 'tools' / 'run_tests.py'), '-s',
                                         str(root / 'tests'), '--list', option],
                                        cwd=root, capture_output=True, text=True, timeout=120)
                self.assertEqual(listed.returncode, 0, listed.stderr)
                self.assertEqual(sorted(listed.stdout.split()), expected)


class OnlyTests(FixtureCase):
    def test_only_runs_exactly_the_listed_tests_and_fails_without_the_documents(self):
        root = self.tree('9.9.9-dev1')
        result, report = self.runner(root, '--only-release-documents')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(self.ran(report), sorted([NOTES, CHANGELOG]))
        self.assertEqual(sorted(row['test'] for row in report['release_documents']['not_passed']),
                         sorted([NOTES, CHANGELOG]))
        self.assertIn('RELEASE-DOCUMENT-CHECK-NOT-PASSED %s | failed' % NOTES, result.stdout)

    def test_only_fails_when_one_check_fails_and_passes_when_all_pass(self):
        root = self.tree('9.9.9-dev1')
        self.write_documents(root, '9.9.9-dev1', changelog=False)
        result, report = self.runner(root, '--only-release-documents')
        self.assertEqual(result.returncode, 1)
        self.assertEqual([row['test'] for row in report['failed']], [CHANGELOG])
        self.write_documents(root, '9.9.9-dev1')
        result, report = self.runner(root, '--only-release-documents')
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.ran(report), sorted([NOTES, CHANGELOG]))
        self.assertIn('every listed release document check passed', result.stdout)

    def test_only_runs_for_any_version(self):
        for version in ('9.9.9-rc1', '9.9.9'):
            with self.subTest(version=version):
                root = self.tree(version, documents=True, name='repo-' + version)
                result, _ = self.runner(root, '--only-release-documents')
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_a_skipped_check_fails_the_kit_check(self):
        suite = dict(SUITE)
        suite['test_fx_changelog.py'] = SUITE['test_fx_changelog.py'].replace(
            "            def test_mentions_version(self):\n",
            "            def test_mentions_version(self):\n                self.skipTest('no changelog tool')\n")
        root = self.tree('9.9.9-dev1', documents=True, suite=suite)
        result, report = self.runner(root, '--only-release-documents')
        self.assertEqual(result.returncode, 1)
        self.assertEqual(report['release_documents']['not_passed'], [dict(test=CHANGELOG, status='skipped')])

    def test_a_listed_test_the_suite_does_not_have_is_refused_in_both_modes(self):
        gone = 'test_fx_notes.NotesTests.test_gone'
        data = check_list([(NOTES, ['docs/RELEASE-v{version}.md']), (gone, ['docs/CHANGELOG.md'])])
        root = self.tree('9.9.9-dev1', data=data, documents=True)
        for option in ('--defer-release-documents', '--only-release-documents'):
            with self.subTest(option=option):
                result, report = self.runner(root, option)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn(gone, result.stderr)
                self.assertIsNone(report)
        self.assertEqual(checks.missing_tests(root), [gone])


class ListTests(FixtureCase):
    def test_the_repository_list_is_valid_and_sorted(self):
        data = json.loads((ROOT / checks.LIST_PATH).read_text(encoding='utf-8'))
        self.assertEqual(checks.validate(data), [])
        self.assertEqual(checks.load(ROOT), data)

    def test_every_listed_test_is_in_the_suite(self):
        self.assertEqual(checks.missing_tests(ROOT), [], 'a listed test was renamed or removed: the list is stale')

    def test_the_repository_has_a_previous_version_to_check_at(self):
        previous = checks.previous_version(ROOT)
        self.assertLess(checks.version_key(previous), checks.version_key(checks.read_version(ROOT)))

    def test_every_listed_test_fails_on_a_no_documents_fixture(self):
        # One worker: the proof takes this module's own slot of the suite and no more.
        version, status, passing = checks.prove(ROOT, jobs=1)
        self.assertEqual(version, checks.next_development_version(checks.read_version(ROOT)))
        self.assertEqual(passing, [], 'these listed tests do not fail without the documents, so they are not '
                                      'documents checks: %s' % {t: status.get(t) for t in passing})

    def test_the_proof_finds_a_listed_test_that_does_not_need_the_documents(self):
        data = check_list([(NOTES, ['docs/RELEASE-v{version}.md']), (UNRELATED[0], ['docs/CHANGELOG.md'])])
        root = self.tree('9.9.9-dev1', data=data, documents=True)
        version, status, passing = checks.prove(root)
        self.assertEqual(version, '9.9.9-dev2')
        self.assertEqual(passing, [UNRELATED[0]])
        self.assertIn(status[NOTES], ('failed', 'error'))

    def test_schema_problems_are_named(self):
        good = check_list([(NOTES, ['docs/x.md'])])
        self.assertEqual(checks.validate(good), [])
        row = dict(test=NOTES, documents=['a'], reads='x')
        cases = [
            ('schema must be 1', dict(good, schema=2)),
            ('unknown keys: extra', dict(good, extra=1)),
            ('checks must be a non-empty list', dict(good, checks=[])),
            ('measured.how must be a non-empty text', dict(good, measured=dict(good['measured'], how=''))),
            ('test must be a test id', dict(good, checks=[dict(row, test='test_fx_notes')])),
            ('is not a repository path', dict(good, checks=[dict(row, documents=['../x.md'])])),
            ('is not a repository path', dict(good, checks=[dict(row, documents=['/etc/x'])])),
            ('documents must be a non-empty list', dict(good, checks=[dict(row, documents=[])])),
            ('reads must say', dict(good, checks=[dict(row, reads=' ')])),
            ('listed twice', dict(good, checks=[row, row])),
            ('sorted by test id', dict(good, checks=[row, dict(row, test=CHANGELOG)])),
            ('unknown keys why', dict(good, checks=[dict(row, why='y')])),
            ('the list is not a JSON object', []),
        ]
        for expected, data in cases:
            with self.subTest(expected=expected):
                problems = checks.validate(data)
                self.assertTrue(any(expected in problem for problem in problems), problems)
        root = self.tree('9.9.9-dev1', data=dict(good, schema=0))
        with self.assertRaises(checks.Refused):
            checks.load(root)


class VersionTests(unittest.TestCase):
    def test_only_x_y_z_dev_n_is_a_development_snapshot(self):
        for version, expected in (('0.0.74-dev4', True), ('1.2.3-dev10', True), ('0.0.74-rc1', False),
                                  ('0.0.74', False), ('0.0.74-dev', False), ('0.0.74-dev4x', False),
                                  ('v0.0.74-dev4', False), (' 0.0.74-dev4', False), ('', False)):
            with self.subTest(version=version):
                self.assertIs(checks.is_development_snapshot(version), expected)
                self.assertIs(checks.deferral_refusal(version) is None, expected)

    def test_the_next_version_commit(self):
        self.assertEqual(checks.next_development_version('0.0.74-dev4'), '0.0.74-dev5')
        self.assertEqual(checks.next_development_version('0.0.74-rc2'), '0.0.75-dev1')
        self.assertEqual(checks.next_development_version('0.0.74'), '0.0.75-dev1')
        with self.assertRaises(checks.Refused):
            checks.next_development_version('later')


class FixtureTreeTests(FixtureCase):
    def test_the_fixture_is_a_version_commit_without_documents_and_never_touches_the_source(self):
        root = self.tmp / 'src-tree'
        (root / 'resources' / 'emulators').mkdir(parents=True)
        (root / 'amiwind-toolkit').mkdir()
        (root / 'tools').mkdir()
        (root / 'docs').mkdir()
        (root / '.git').mkdir()
        (root / '.git' / 'HEAD').write_text('ref\n', encoding='utf-8')
        (root / 'VERSION').write_text('0.0.9-dev2\n', encoding='utf-8')
        (root / 'docs' / 'RELEASE-v0.0.9-dev2.md').write_text('notes\n', encoding='utf-8')
        (root / 'amiwind-toolkit' / 'aw-version.js').write_text("  root.AMIWIND_VERSION = '0.0.9-dev2';\n",
                                                                encoding='utf-8')
        for name, text in (('FS-UAE.fs-uae', '# AmiWind v0.0.9-dev2 preset\nhard_drive_0 = AmiWind-v0.0.9-dev2.hdf\n'),
                           ('WinUAE.uae', '; AmiWind v0.0.9-dev2 preset\n')):
            (root / 'resources' / 'emulators' / ('AmiWind-v0.0.9-dev1-' + name)).write_text('old\n', encoding='utf-8')
            (root / 'resources' / 'emulators' / ('AmiWind-v0.0.9-dev2-' + name)).write_text(text, encoding='utf-8')
        release_files = ('[\n "VERSION",\n "resources/emulators/AmiWind-v0.0.9-dev2-FS-UAE.fs-uae",\n'
                         ' "resources/emulators/AmiWind-v0.0.9-dev2-WinUAE.uae",\n "tools/x.py"\n]\n')
        (root / 'tools' / 'release-files.json').write_text(release_files, encoding='utf-8')
        before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
        dest = self.tmp / 'fixture'
        self.assertEqual(checks.make_fixture(root, dest), '0.0.9-dev3')
        self.assertEqual({p: p.read_bytes() for p in root.rglob('*') if p.is_file()}, before, 'the source changed')
        self.assertEqual((dest / 'VERSION').read_text(encoding='utf-8'), '0.0.9-dev3\n')
        self.assertFalse((dest / '.git').exists())
        self.assertTrue((dest / 'docs' / 'RELEASE-v0.0.9-dev2.md').is_file(), 'the old documents stay')
        self.assertFalse((dest / 'docs' / 'RELEASE-v0.0.9-dev3.md').exists(), 'no documents of the new version')
        self.assertIn("'0.0.9-dev3'", (dest / 'amiwind-toolkit' / 'aw-version.js').read_text(encoding='utf-8'))
        self.assertEqual((dest / 'resources' / 'emulators' / 'AmiWind-v0.0.9-dev3-FS-UAE.fs-uae').read_text(
            encoding='utf-8'), '# AmiWind v0.0.9-dev3 preset\nhard_drive_0 = AmiWind-v0.0.9-dev3.hdf\n')
        self.assertEqual(json.loads((dest / 'tools' / 'release-files.json').read_text(encoding='utf-8')), [
            'VERSION', 'resources/emulators/AmiWind-v0.0.9-dev2-FS-UAE.fs-uae',
            'resources/emulators/AmiWind-v0.0.9-dev3-FS-UAE.fs-uae',
            'resources/emulators/AmiWind-v0.0.9-dev2-WinUAE.uae',
            'resources/emulators/AmiWind-v0.0.9-dev3-WinUAE.uae', 'tools/x.py'])
        for path in dest.rglob('*'):
            if path.is_file() and (root / path.relative_to(dest)).is_file():
                self.assertFalse(os.path.samefile(path, root / path.relative_to(dest)), 'a link, not a copy: %s' % path)
        previous = self.tmp / 'previous'
        self.assertEqual(checks.make_fixture(root, previous, '0.0.9-dev1', presets=False), '0.0.9-dev1')
        self.assertEqual((previous / 'VERSION').read_text(encoding='utf-8'), '0.0.9-dev1\n')
        self.assertIn("'0.0.9-dev1'", (previous / 'amiwind-toolkit' / 'aw-version.js').read_text(encoding='utf-8'))
        self.assertEqual(sorted(p.name for p in (previous / 'resources' / 'emulators').iterdir()),
                         sorted(p.name for p in (root / 'resources' / 'emulators').iterdir()), 'no preset added')
        self.assertEqual((previous / 'tools' / 'release-files.json').read_text(encoding='utf-8'), release_files)
        self.assertEqual({p: p.read_bytes() for p in root.rglob('*') if p.is_file()}, before, 'the source changed')

    def test_the_previous_version_is_the_newest_earlier_preset(self):
        root = self.tmp / 'versions'
        (root / 'resources' / 'emulators').mkdir(parents=True)
        for version in ('0.0.8-dev2', '0.0.8-rc1', '0.0.8', '0.0.9-dev1', '0.0.9-dev2', '0.0.9-dev10', '0.0.10-dev1'):
            (root / 'resources' / 'emulators' / ('AmiWind-v%s-FS-UAE.fs-uae' % version)).write_text('x\n')
        (root / 'resources' / 'emulators' / 'AmiWind-68060-FS-UAE.fs-uae').write_text('x\n')
        for version, previous in (('0.0.9-dev3', '0.0.9-dev2'), ('0.0.9-dev11', '0.0.9-dev10'),
                                  ('0.0.9-dev1', '0.0.8'), ('0.0.8', '0.0.8-rc1'), ('0.0.8-rc1', '0.0.8-dev2'),
                                  ('0.0.10-dev2', '0.0.10-dev1'), ('0.0.11-dev1', '0.0.10-dev1')):
            (root / 'VERSION').write_text(version + '\n', encoding='utf-8')
            self.assertEqual(checks.previous_version(root), previous, version)
        (root / 'VERSION').write_text('0.0.8-dev2\n', encoding='utf-8')
        with self.assertRaises(checks.Refused):
            checks.previous_version(root)


class PlanTasksTests(unittest.TestCase):
    def test_run_only_leaves_out_modules_and_tests_and_keeps_the_rest_whole(self):
        modules = {'a': ['a.T.x', 'a.T.y'], 'b': ['b.T.z'], 'c': ['c.T.w']}
        tasks = run_tests.plan_tasks(modules, set(), {}, 2, 0, run_only={'a': ['a.T.y'], 'b': []})
        self.assertEqual(sorted((t[0], t[3]) for t in tasks), [('a', ['a.T.y']), ('c', None)])
        self.assertEqual(run_tests.plan_tasks(modules, set(), {}, 2, 0),
                         run_tests.plan_tasks(modules, set(), {}, 2, 0, run_only=None))


if __name__ == '__main__':
    unittest.main()
