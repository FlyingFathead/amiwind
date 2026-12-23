"""Every dependency of an image build is checked at its start (tools/build_dependencies.py, tools/build.py
dependencies_first; BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75): a missing package or program stops the build with one
block before the preflight and the early checks; --autoinstall sets up first; an interactive build asks once; the
recorded list covers every package the builder imports. Synthetic files only; nothing is installed or run."""
import ast
import contextlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import build  # noqa: E402
import build_dependencies  # noqa: E402
import build_preflight  # noqa: E402
import install_dependencies  # noqa: E402
import setup_build  # noqa: E402
import toolchain_parity  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ (env_guard, test_workflow) when run as a file
import env_guard  # noqa: E402
from test_workflow import synthetic_install  # noqa: E402

PYFFI = next(package for package in build_dependencies.PACKAGES if package.module == 'pyffi')
# the toolchain check right after the dependency check (tools/toolchain_parity.py): these tests are about the
# dependency step, so it is taken as the reference
REFERENCE_TOOLCHAIN = {'status': 'reference', 'manifest': toolchain_parity.MANIFEST_NAME, 'checked': {},
                       'seconds': 0.0, 'allowed_by': None, 'differences': []}


class Restarted(Exception):
    """Stands for the restart in the builder's own environment (setup_build.use_environment with force)."""


def build_argv(root, *extra):
    data = root / 'game' / 'Data Files'
    data.parent.mkdir(parents=True)
    synthetic_install(data)
    return ['--check', '--data-files', str(data), '--workspace', str(root / 'workspace'),
            '--tools-dir', str(root / 'tools'), '--name', 'dependency-fixture', '--any-run-name', '-j', '1', *extra]


@contextlib.contextmanager
def machine_with_room():
    """The free space and memory preflights passed: they come before the dependency step and measure this machine."""
    with patch('disk_need.entry'), patch('memory_need.entry', return_value=None):
        yield


@env_guard.isolated  # build.main exports AMIWIND_* switches (TEST-ENV-LEAK-HULL-33)
class StartOfBuildTests(unittest.TestCase):
    def test_a_missing_package_stops_with_the_block_before_the_preflight_and_its_early_checks(self):
        # the fault: the early checks imported PyFFI before any setup and reported "the check itself failed"
        with tempfile.TemporaryDirectory() as temp:
            argv = build_argv(Path(temp), '--chim-regions', 'none')     # the tester's build reached the early checks
            out, err = io.StringIO(), io.StringIO()
            with machine_with_room(), patch.dict(sys.modules, {'pyffi': None}), patch('sys.stdin', io.StringIO()), \
                    patch.object(build_dependencies, 'program_problems', return_value=[]), \
                    patch.object(build_preflight, 'run', return_value=[]) as preflight, \
                    patch.object(build_preflight, 'early_problems', return_value=[]) as early, \
                    patch.object(build, 'prerequisites') as prerequisites, \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                    self.assertRaises(SystemExit) as stop:
                build.main(argv)
        self.assertEqual(stop.exception.code, 1)
        text = err.getvalue()
        self.assertIn('BUILD DEPENDENCIES MISSING', text)
        self.assertIn('PyFFI==2.2.3 (import pyffi): not installed; needed for ' + PYFFI.needed_for, text)
        self.assertIn('./build.sh --autoinstall ' + ' '.join(argv[:2]), text)
        self.assertIn("-m pip install PyFFI==2.2.3", text)
        self.assertIn('Help: docs/BUILD_DEPENDENCIES.md', text)
        for wrong in ('the check itself failed', 'ModuleNotFoundError', 'Build preflight failed'):
            self.assertNotIn(wrong, out.getvalue() + text)
        preflight.assert_not_called()
        early.assert_not_called()
        prerequisites.assert_not_called()

    def test_autoinstall_sets_up_before_the_preflight_and_every_early_check(self):
        calls = []

        def record(name, value=None):
            def call(*args, **kwargs):
                calls.append(name)
                return value
            return call
        with tempfile.TemporaryDirectory() as temp:
            argv = build_argv(Path(temp), '--autoinstall', '--chim-regions', 'none')
            with machine_with_room(), patch('sys.stdin', io.StringIO()), \
                    patch.object(setup_build, 'use_environment', side_effect=record('use_environment')), \
                    patch.object(setup_build, 'setup', side_effect=record('setup', True)), \
                    patch.object(build_dependencies, 'check', side_effect=record('check', ([], []))), \
                    patch.object(toolchain_parity, 'check', side_effect=record('toolchain', REFERENCE_TOOLCHAIN)), \
                    patch.object(build_preflight, 'run', side_effect=record('preflight', [])), \
                    patch.object(build_preflight, 'grounding_problems', return_value=[]), \
                    patch.object(build_preflight, 'room_grounding_problems', return_value=[]), \
                    patch.object(build_preflight, 'harvest_town_problems', return_value=[]), \
                    patch.object(build_preflight, 'early_problems', side_effect=record('early', ['fixture: stop'])), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err, \
                    self.assertRaises(SystemExit):
                build.main(argv)
        self.assertIn('fixture: stop', err.getvalue())
        self.assertEqual(calls, ['use_environment', 'setup', 'check', 'toolchain', 'preflight', 'early'])

    def test_autoinstall_plan_is_the_setup_preview_and_ends_before_the_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            argv = build_argv(Path(temp), '--autoinstall')
            argv[0] = '--plan'
            with machine_with_room(), patch('sys.stdin', io.StringIO()), \
                    patch.object(setup_build, 'use_environment'), \
                    patch.object(setup_build, 'setup', return_value=False) as setup, \
                    patch.object(build_preflight, 'run', return_value=[]) as preflight, \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(build.main(argv), 0)
        self.assertTrue(setup.call_args.kwargs['preview'])
        preflight.assert_not_called()


@env_guard.isolated
class QuestionTests(unittest.TestCase):
    """The simple build: no --autoinstall, an interactive terminal on Linux. One question; no stops with the block,
    yes runs the same setup as --autoinstall."""
    MISSING = [build_dependencies.Missing('package', PYFFI.requirement, PYFFI.needed_for, 'not installed', None)]

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.args = build.parser().parse_args(['--check', '--tools-dir', str(self.root / 'tools'),
                                               '--data-files', str(self.root / 'game')])
        self.argv = ['--check', '--data-files', str(self.root / 'game')]

    def run_first(self, answers, checks, python_missing=('pyffi',), interactive=True):
        commands = [['/usr/bin/python3', '-m', 'venv', str(self.root / 'tools/venv')]] if python_missing else \
            [['fetch', 'ericw']]

        def environment(args, argv, force=False, restarted=False):
            if force:
                raise Restarted(argv)
        with patch.object(sys, 'platform', 'linux'), \
                patch.object(setup_build, 'use_environment', side_effect=environment) as use, \
                patch.object(setup_build, 'proposal', return_value=(commands, list(python_missing), [])), \
                patch.object(build_dependencies, 'check', side_effect=checks) as check, \
                patch.object(toolchain_parity, 'check', return_value=REFERENCE_TOOLCHAIN), \
                patch.object(setup_build, 'run_step') as run, \
                patch('builtins.input', side_effect=answers) as asked, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            try:
                result = build.dependencies_first(self.args, self.argv, interactive)
            except (build_dependencies.Stop, Restarted) as error:
                result = error
        return result, asked, run, check, use, out.getvalue()

    def test_no_stops_with_the_block_and_installs_nothing(self):
        result, asked, run, _, _, out = self.run_first(['no'], [(self.MISSING, [])])
        self.assertIsInstance(result, build_dependencies.Stop)
        self.assertIn('BUILD DEPENDENCIES MISSING', result.block)
        self.assertIn('PyFFI==2.2.3', result.block)
        self.assertIn('The setup was declined, so nothing was installed.', result.block)
        self.assertIn('Missing build dependencies: PyFFI==2.2.3.', out)
        self.assertEqual(asked.call_count, 1)
        run.assert_not_called()

    def test_yes_runs_the_setup_and_starts_again_in_the_builders_own_environment(self):
        result, asked, run, _, use, _ = self.run_first(['yes'], [(self.MISSING, [])])
        self.assertIsInstance(result, Restarted)                    # the same restart as after --autoinstall
        self.assertEqual(asked.call_count, 1)
        run.assert_called_once()
        self.assertTrue(use.call_args.kwargs.get('force'))
        self.assertEqual(use.call_args.args[1][:len(self.argv)], self.argv)

    def test_yes_then_checks_again_and_goes_on(self):
        result, asked, run, check, _, _ = self.run_first(['yes'], [(self.MISSING, []), ([], [])], python_missing=())
        self.assertIs(result, True)
        self.assertEqual(check.call_count, 2)
        self.assertEqual(asked.call_count, 1)
        run.assert_called_once()
        self.assertIsNotNone(self.args.dependency_record)

    def test_without_a_terminal_it_stops_with_the_block_and_asks_nothing(self):
        result, asked, run, _, _, _ = self.run_first([], [(self.MISSING, [])], interactive=False)
        self.assertIsInstance(result, build_dependencies.Stop)
        self.assertIn('./build.sh --autoinstall --check', result.block)
        asked.assert_not_called()
        run.assert_not_called()

    def test_nothing_missing_asks_nothing(self):
        result, asked, _, _, _, out = self.run_first([], [([], [])])
        self.assertIs(result, True)
        asked.assert_not_called()
        self.assertIn('Dependencies: all %d Python packages' % len(build_dependencies.PACKAGES), out)


class ReferenceListTests(unittest.TestCase):
    """PACKAGES is the one list: every outside package the builder imports is on it (or named as no build's), and the
    installer, the setup and the recorded reference read it."""

    def imported(self):
        local = {'__future__'}
        for base in ('tools', 'src', 'tests'):
            for path in (ROOT / base).rglob('*'):
                local.add(path.stem if path.suffix == '.py' else path.name)
        found = {}
        for base in ('tools', 'src'):
            for path in sorted((ROOT / base).rglob('*.py')):
                for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'), filename=str(path))):
                    if isinstance(node, ast.Import):
                        names = [alias.name for alias in node.names]
                    elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                        names = [node.module]
                    else:
                        continue
                    for name in names:
                        top = name.split('.')[0]
                        if top not in sys.stdlib_module_names and top not in local:
                            found.setdefault(top, str(path.relative_to(ROOT)))
        return found

    @unittest.skipUnless(hasattr(sys, 'stdlib_module_names'), 'Python 3.10 or newer')
    def test_every_package_the_builder_imports_is_on_the_list(self):
        found = self.imported()
        listed = {package.module for package in build_dependencies.PACKAGES}
        unlisted = {name: where for name, where in found.items()
                    if name not in listed and name not in build_dependencies.OUTSIDE_BUILD}
        self.assertEqual(unlisted, {}, 'add these to tools/build_dependencies.py PACKAGES (or OUTSIDE_BUILD with '
                                       'the reason no build needs them)')
        # no stale rows: each listed package is imported (setuptools: by PyFFI), each outside one still exists
        self.assertEqual(listed - set(found), {'setuptools'})
        self.assertEqual(set(build_dependencies.OUTSIDE_BUILD) - set(found), set())

    def test_the_installer_the_setup_and_the_reference_read_the_list(self):
        self.assertEqual(install_dependencies.PYTHON_PACKAGES, build_dependencies.REQUIREMENTS)
        self.assertIs(setup_build.PACKAGES, build_dependencies.PACKAGES)
        reference = json.loads((ROOT / 'tools/build-reference.json').read_text(encoding='utf-8'))
        self.assertEqual(sorted(reference['packages']),
                         sorted(package.distribution for package in build_dependencies.PACKAGES))
        for package in build_dependencies.PACKAGES:
            operator, wanted = build_dependencies._requirement(package.requirement)
            recorded = build_dependencies._numbers(reference['packages'][package.distribution])
            self.assertTrue(recorded >= build_dependencies._numbers(wanted) if operator == '>='
                            else recorded == build_dependencies._numbers(wanted), package)

    def test_every_recorded_tool_has_a_check(self):
        with tempfile.TemporaryDirectory() as temp:
            empty = Path(temp) / 'empty'
            empty.mkdir()
            args = build.parser().parse_args(['--tools-dir', str(Path(temp) / 'tools')])
            with patch.dict(os.environ, {'PATH': str(empty)}), \
                    patch.object(build_dependencies, 'fallback_font', side_effect=ValueError('no font')):
                names = ' '.join(row.name for row in build_dependencies.program_problems(args, environ={},
                                                                                         run=lambda command: ''))
        reference = json.loads((ROOT / 'tools/build-reference.json').read_text(encoding='utf-8'))
        for tool in reference['tools']:
            # ffprobe comes with ffmpeg (named with it when ffmpeg is missing); the SDK's linker with the SDK
            self.assertIn({'qcc': 'QuakeC compiler', 'm68k-amigaos-gcc': 'Amiga cross SDK',
                           'vasmm68k_mot': 'Amiga cross SDK', 'm68k-amigaos-ld': 'Amiga cross SDK',
                           'ffprobe': 'ffmpeg'}.get(tool, tool), names)


@unittest.skipUnless(os.name == 'posix', 'executable files by mode')
class ProgramTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bin = self.root / 'bin'
        self.tools = self.root / 'tools'

    def program(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('#!/bin/sh\nexit 0\n')
        path.chmod(path.stat().st_mode | stat.S_IXUSR)

    def complete(self):
        for name in ('make', 'cc', 'c++', 'ffmpeg', 'ffprobe', 'xdftool', 'rdbtool', 'qbsp', 'vis', 'light', 'fteqcc'):
            self.program(self.bin / name)
        for name in ('m68k-amigaos-gcc', 'vasmm68k_mot'):
            self.program(self.tools / 'sdk/bin' / name)
        includes = self.tools / 'sdk/m68k-amigaos/ndk-include/exec/exec_lib.i'
        includes.parent.mkdir(parents=True)
        includes.write_text('; synthetic\n')
        (self.tools / 'fonts').mkdir()
        (self.tools / 'fonts/DejaVuSansMono.ttf').write_bytes(b'synthetic')

    def problems(self, *extra, run=lambda command: ''):
        args = build.parser().parse_args(['--tools-dir', str(self.tools), *extra])
        with patch.dict(os.environ, {'PATH': str(self.bin)}):
            return build_dependencies.program_problems(args, environ={}, run=run)

    def test_a_complete_machine_has_no_problem(self):
        self.complete()
        self.assertEqual(self.problems(), [])

    def test_a_cross_compiler_that_does_not_run_names_its_libraries(self):
        self.complete()
        rows = self.problems(run=lambda command: 'exit 127: libmpc.so.3: cannot open shared object file')
        self.assertEqual([row.name for row in rows], ['m68k-amigaos-gcc'])
        self.assertIn('does not run', rows[0].detail)
        self.assertEqual(build_dependencies.apt_packages(rows), ['libgmp10', 'libmpfr6', 'libmpc3'])

    def test_each_missing_program_is_named_with_what_needs_it(self):
        self.bin.mkdir()
        rows = self.problems('--autorun-fs-uae')
        names = [row.name for row in rows]
        for expected in ('make', 'C compiler (cc)', 'C++ compiler (c++)', 'ffmpeg', 'xdftool', 'rdbtool',
                         'Amiga cross SDK (m68k-amigaos-gcc, vasmm68k_mot, system includes)',
                         'ericw-tools (qbsp, vis, light)', 'QuakeC compiler (qcc-host, qcc or fteqcc)', 'fs-uae'):
            self.assertIn(expected, names)
        self.assertTrue(all(row.needed_for and row.install for row in rows), rows)
        self.assertEqual(build_dependencies.apt_packages(rows)[:2], ['build-essential', 'ffmpeg'])


class BlockTests(unittest.TestCase):
    def args(self):
        return build.parser().parse_args(['--tools-dir', '/opt/aw-tools'])

    def test_the_block_names_each_item_and_the_commands(self):
        rows = [build_dependencies.Missing('package', PYFFI.requirement, PYFFI.needed_for, 'not installed', None),
                build_dependencies.Missing('program', 'make', 'building the game engine', 'not found (make)',
                                           'the system package build-essential')]
        with patch.object(build_dependencies, '_debian', return_value=True):
            text = build_dependencies.block(rows, self.args(), ['--data-files', '/games/Morrowind'], system='Linux')
        self.assertIn('  - PyFFI==2.2.3 (import pyffi): not installed; needed for ' + PYFFI.needed_for, text)
        self.assertIn('  - make: not found (make); needed for building the game engine', text)
        self.assertIn('    ./build.sh --autoinstall --data-files /games/Morrowind', text)
        self.assertIn('    sudo apt-get install build-essential', text)
        self.assertIn('    python3 -m venv /opt/aw-tools/venv', text)
        self.assertIn('    /opt/aw-tools/venv/bin/python -m pip install PyFFI==2.2.3', text)
        self.assertTrue(text.startswith(build_dependencies.RULE) and text.endswith(build_dependencies.RULE))
        reported = build_dependencies.with_report(text, '/w/logs/BUILD-REPORT-x.txt')
        self.assertIn('Build report (the one file to send when you ask for help): /w/logs/BUILD-REPORT-x.txt\n'
                      + build_dependencies.RULE, reported)

    def test_after_autoinstall_it_does_not_offer_autoinstall_again(self):
        rows = [build_dependencies.Missing('program', 'fs-uae', 'starting the finished image', 'not found on PATH',
                                           'FS-UAE from ' + build_dependencies.FS_UAE_URL)]
        text = build_dependencies.block(rows, self.args(), ['--autoinstall'], setup_note='The setup ran.',
                                        system='Linux')
        self.assertNotIn('run the same command with --autoinstall', text)
        self.assertIn('The setup ran.', text)
        self.assertIn('fs-uae: FS-UAE from https://fs-uae.net/', text)


class PackageTests(unittest.TestCase):
    def test_missing_broken_old_and_other_pinned_versions(self):
        def importer(name):
            if name == 'pyffi':
                raise ModuleNotFoundError("No module named 'pyffi'", name='pyffi')
            if name == 'scipy':
                raise ImportError('libopenblas.so.0: cannot open shared object file')

        versions = {'setuptools': '60.0.0', 'numpy': '2.5.3', 'Pillow': '12.3.0', 'fast-simplification': '0.2.1',
                    'amitools': '0.8.1'}
        missing, notes = build_dependencies.package_problems(importer, versions.__getitem__)
        rows = {row.name: row.detail for row in missing}
        self.assertEqual(rows['PyFFI==2.2.3'], 'not installed')
        self.assertTrue(rows['scipy==1.18.1'].startswith('installed but does not import (ImportError: libopenblas'))
        self.assertEqual(len(rows), 2)
        # every package is pinned to the reference (tools/build-reference.json): another version is a note here, and
        # the toolchain check right after it stops the build (tools/toolchain_parity.py)
        self.assertEqual(notes, ['setuptools 60.0.0 is installed; the build is tested with 84.0.0',
                                 'fast-simplification 0.2.1 is installed; the build is tested with 0.2.0'])
        # a minimum (no package of the list has one now) still stops an older version
        lower = (build_dependencies.Package('setuptools', 'setuptools', 'setuptools>=68', 'PyFFI'),)
        with patch.object(build_dependencies, 'PACKAGES', lower):
            missing, _ = build_dependencies.package_problems(lambda name: None, {'setuptools': '60.0.0'}.__getitem__)
        self.assertEqual([(row.name, row.detail) for row in missing],
                         [('setuptools>=68', 'version 60.0.0 is installed, too old')])


class EarlyCheckTests(unittest.TestCase):
    def test_a_check_that_needs_a_missing_package_names_the_package_not_a_broken_check(self):
        module = 'aw_test_dependency_check_module'
        import types
        fixture = types.ModuleType(module)

        def needs_pyffi(context):
            raise ModuleNotFoundError("No module named 'pyffi'", name='pyffi')
        fixture.needs_pyffi = needs_pyffi
        with patch.dict(sys.modules, {module: fixture}):
            problems = build_preflight.early_problems(build_preflight.EarlyContext('inputs', log=lambda line: None),
                                                      [('nif-check', 'inputs', module + ':needs_pyffi')])
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith('nif-check: needs the Python package PyFFI==2.2.3'), problems)
        self.assertIn('./build.sh --autoinstall', problems[0])
        self.assertNotIn('the check itself failed', problems[0])


class EnvironmentLineTests(unittest.TestCase):
    """A build on the system Python while the tools' environment is elsewhere says so (a tester's PyFFI stop:
    /usr/bin/python3 ran the build, the packages were in a builder environment it never looked at)."""

    def test_no_environment_at_the_tools_folder_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            line = build_dependencies.environment_line(Path(tmp) / 'venv')
        self.assertIn('Builder environment: none at', line)
        self.assertIn('--tools-dir', line)

    def test_the_environment_in_use_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            venv = Path(tmp) / 'venv'
            venv.mkdir()
            (venv / 'pyvenv.cfg').write_text('home = /usr/bin\n', encoding='utf-8')
            self.assertIn('(in use)', build_dependencies.environment_line(venv, prefix=venv))
            self.assertIn('exists but is not in use', build_dependencies.environment_line(venv, prefix=Path(tmp)))

    def test_the_stop_block_names_the_environment_it_looked_for(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = type('Args', (), {'tools_dir': Path(tmp) / 'amiwind-tools'})()
            row = build_dependencies.Missing('package', 'PyFFI==2.2.3', 'reading the models', 'not installed', None)
            text = build_dependencies.block([row], args, ['--autoinstall'], python='/usr/bin/python3', system='Linux')
        self.assertIn('Builder environment: none at', text)


if __name__ == '__main__':
    unittest.main()
