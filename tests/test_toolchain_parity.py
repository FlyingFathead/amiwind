"""The toolchain against its one reference manifest at every image build's start (tools/toolchain_parity.py,
tools/build-reference.json; TOOLCHAIN-PARITY-NOT-CHECKED-AT-START-76): the manifest names every package the builder
imports at its exact pin and every program the build needs, and matches the builder Docker image's recipe; a differing
package or program stops the build in seconds, before the preflight, with every difference and its fix at once; the
one waiver builds on and marks the build, its image and its report, and the release check refuses such an image; a
stage taken from such a run stops a build on the reference toolchain. Made-up programs and data only; nothing is
installed."""
import contextlib
import hashlib
import importlib.metadata
import io
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import build  # noqa: E402
import build_dependencies  # noqa: E402
import build_docker  # noqa: E402
import build_preflight  # noqa: E402
import build_recipe  # noqa: E402
import build_versions  # noqa: E402
import fetch_native  # noqa: E402
import fetch_toolchain  # noqa: E402
import project_version  # noqa: E402
import release_completeness  # noqa: E402
import release_readiness  # noqa: E402
import scene_palette_ramps  # noqa: E402
import setup_build  # noqa: E402
import toolchain_parity  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ (env_guard, test_build_dependencies) as a file
import env_guard  # noqa: E402
from test_build_dependencies import build_argv, machine_with_room  # noqa: E402

MANIFEST = toolchain_parity.load()
LIMIT = 5.0                     # seconds: a differing toolchain stops the build within this
COUNTS = {'python': 1, 'packages': 7, 'programs': 15, 'blas_kernel': 1, 'fingerprints': 18}
PILLOW = toolchain_parity.Difference('package', 'Pillow', '12.3.0', '13.0.0', toolchain_parity.FIX['package'])


def reference_toolchain():
    """True when this Python runs the manifest's own toolchain (the builder image): its fingerprints must match."""
    if '%d.%d' % sys.version_info[:2] != MANIFEST['python_minor']:
        return False
    if os.environ.get('OPENBLAS_CORETYPE') != MANIFEST['blas_kernel']:
        return False
    try:
        return all(importlib.metadata.version(name) == version for name, version in MANIFEST['packages'].items())
    except importlib.metadata.PackageNotFoundError:
        return False


def fake_program(folder, name, banner):
    path = Path(folder) / name
    path.write_text('#!/bin/sh\necho "%s"\n' % banner, encoding='utf-8')
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


class ManifestTests(unittest.TestCase):
    """One manifest: every package at its exact pin, every program the build needs, the builder image's recipe."""

    def test_every_package_the_builder_imports_is_pinned_to_the_manifest(self):
        # the imports of tools/ and src/ against PACKAGES: tests/test_build_dependencies.py ReferenceListTests
        self.assertEqual(sorted(MANIFEST['packages']),
                         sorted(package.distribution for package in build_dependencies.PACKAGES))
        for package in build_dependencies.PACKAGES:
            self.assertEqual(package.requirement, '%s==%s' % (package.distribution,
                                                              MANIFEST['packages'][package.distribution]))
        self.assertEqual(MANIFEST['python_minor'], '.'.join(MANIFEST['python'].split('.')[:2]))

    def test_every_program_the_build_needs_is_in_the_manifest(self):
        self.assertEqual(set(MANIFEST['tools']), {
            'make', 'cc', 'c++', 'ffmpeg', 'ffprobe', 'xdftool', 'rdbtool', 'm68k-amigaos-gcc', 'm68k-amigaos-ld',
            'vasmm68k_mot', 'qbsp', 'vis', 'light', 'qcc', 'DejaVuSansMono.ttf'})
        for name, spec in MANIFEST['tools'].items():
            self.assertTrue(spec.get('version') and spec.get('source'), name)
            self.assertTrue(spec.get('availability_only') or spec.get('sha256') or spec.get('pattern'), name)
            self.assertTrue(str(spec['source']).startswith(('apt ', 'kit ', 'package ')), name)
            self.assertNotIn('UNMEASURED', json.dumps(spec), name)

    def test_the_manifest_matches_the_builder_docker_image(self):
        # the image tools/build_docker.py makes: the pinned Ubuntu base, the system packages of every apt program,
        # and the builder's own --autoinstall --install-dependencies (the pinned packages and the tested kits)
        self.assertEqual(MANIFEST['builder_image_base'], build_docker.BASE_IMAGE)
        self.assertIn('FROM ' + build_docker.BASE_IMAGE, build_docker.DOCKERFILE)
        apt = next(line for line in build_docker.DOCKERFILE.splitlines() if 'apt-get' in line and 'install' in line)
        for name, spec in MANIFEST['tools'].items():
            if spec['source'].startswith('apt '):
                self.assertIn(' %s ' % spec['source'][len('apt '):], apt, name)
        self.assertIn(' python3 ', apt)
        self.assertIn('tools/build.py --autoinstall --install-dependencies', build_docker.DOCKERFILE)
        for name in ('qbsp', 'vis', 'light'):
            self.assertIn('/v%s/' % MANIFEST['tools'][name]['version'], fetch_native.ERICW['url'])
        self.assertIn(fetch_native.QCC_COMMIT[:7], MANIFEST['tools']['qcc']['version'])
        release = fetch_toolchain.SPEC['release'].lstrip('v').split('-')[0]                    # 16.2
        self.assertTrue(MANIFEST['tools']['m68k-amigaos-gcc']['version'].startswith(release + '.'))
        for name in ('m68k-amigaos-gcc', 'm68k-amigaos-ld', 'vasmm68k_mot'):
            self.assertIn(fetch_toolchain.SPEC['release'], MANIFEST['tools'][name]['source'])

    def test_the_scene_palette_check_reads_the_manifest(self):
        self.assertEqual(scene_palette_ramps.REFERENCE_PILLOW, MANIFEST['packages']['Pillow'])
        self.assertEqual(scene_palette_ramps.REFERENCE, MANIFEST['fingerprints']['Pillow'])

    def test_the_fingerprints_cover_the_packages_that_feed_the_game(self):
        self.assertEqual(set(MANIFEST['fingerprints']), {'numpy', 'scipy', 'Pillow', 'fast-simplification'})
        self.assertEqual(set(toolchain_parity.FINGERPRINTS), set(MANIFEST['fingerprints']))
        for name, run in toolchain_parity.FINGERPRINTS.items():
            first = run()
            self.assertEqual(sorted(first), sorted(MANIFEST['fingerprints'][name]), name)
            self.assertEqual(run(), first, name + ': the same results twice in one process')

    @unittest.skipUnless(reference_toolchain(), 'this Python is not the reference toolchain (the builder image)')
    def test_on_the_reference_toolchain_every_fingerprint_matches(self):
        self.assertEqual(toolchain_parity.fingerprint_differences(MANIFEST), [])
        self.assertEqual(toolchain_parity.python_differences(MANIFEST), [])
        self.assertEqual(toolchain_parity.package_differences(MANIFEST), [])


class ComparisonTests(unittest.TestCase):
    """Every kind of difference, with its fix; nothing that matches."""

    def test_python_minor_only(self):
        self.assertEqual(toolchain_parity.python_differences(MANIFEST, (3, 12, 99)), [])
        found = toolchain_parity.python_differences(MANIFEST, (3, 13, 1))
        self.assertEqual([(row.kind, row.found, row.reference) for row in found], [('python', '3.13.1', '3.12')])
        self.assertIn('Python 3.12', found[0].fix)

    def test_packages_by_exact_version(self):
        installed = dict(MANIFEST['packages'], Pillow='13.0.0')
        del installed['PyFFI']

        def version(name):
            if name not in installed:
                raise importlib.metadata.PackageNotFoundError(name)
            return installed[name]
        found = toolchain_parity.package_differences(MANIFEST, version)
        self.assertEqual(sorted((row.name, row.found) for row in found),
                         [('Pillow', '13.0.0'), ('PyFFI', 'not installed')])
        self.assertTrue(all('./build.sh --install-dependencies' in row.fix for row in found))

    def test_programs_by_banner_checksum_and_help(self):
        def probe(name, value, spec):
            if name == 'ffmpeg':
                return {'detected': '7.1.1', 'status': 'newer'}
            if name == 'qcc':
                return {'sha256': '0' * 64, 'detected': 'sha256:' + '0' * 64}
            if spec.get('availability_only'):
                return {'status': 'available' if name == 'xdftool' else 'unknown', 'detected': 'help probe failed'}
            if 'sha256' in spec:
                return {'sha256': spec['sha256']}
            return {'detected': spec['version']}
        args = build.parser().parse_args(['--tools-dir', tempfile.gettempdir()])
        found = toolchain_parity.program_differences(MANIFEST, args, probe, environ={})
        self.assertEqual(sorted(row.name for row in found), ['ffmpeg', 'qcc', 'rdbtool'])
        ffmpeg = next(row for row in found if row.name == 'ffmpeg')
        self.assertEqual((ffmpeg.found, ffmpeg.reference), ('7.1.1', '6.1.1-3ubuntu5'))
        self.assertIn('system package ffmpeg', ffmpeg.fix)
        self.assertIn('builder Docker image', ffmpeg.fix)
        qcc = next(row for row in found if row.name == 'qcc')
        self.assertEqual(qcc.found, 'sha256 ' + '0' * 64)

    def test_the_blas_kernel(self):
        self.assertEqual(toolchain_parity.blas_differences(MANIFEST, {'OPENBLAS_CORETYPE': 'Haswell'}), [])
        found = toolchain_parity.blas_differences(MANIFEST, {'OPENBLAS_CORETYPE': 'SkylakeX'})
        self.assertEqual([(row.kind, row.found) for row in found], [('machine', 'set to SkylakeX')])
        with patch('blas_kernel.cpu_supports_pinned', return_value=False):
            self.assertIn('lacks AVX2 and FMA', toolchain_parity.blas_differences(MANIFEST, {})[0].found)

    def test_fingerprints_that_differ_or_do_not_run(self):
        wanted = MANIFEST['fingerprints']['numpy']
        other = dict(wanted, **{'linear-algebra': '0' * 64})

        def broken():
            raise RuntimeError('a library it loads is missing')
        found = toolchain_parity.fingerprint_differences(
            {'fingerprints': {'numpy': wanted, 'scipy': {'qhull': 'x'}, 'Pillow': {'a': 'b'}}},
            skip={'Pillow'}, runners={'numpy': lambda: other, 'scipy': broken, 'Pillow': broken})
        self.assertEqual([(row.name, row.found) for row in found], [
            ('numpy', 'other results in linear-algebra'),
            ('scipy', 'does not run (RuntimeError: a library it loads is missing)')])

    def test_the_block_names_every_difference_and_each_fix_once(self):
        found = [PILLOW, toolchain_parity.Difference('package', 'numpy', '2.5.3', '2.6.0',
                                                     toolchain_parity.FIX['package']),
                 toolchain_parity.Difference('program', 'ffmpeg', '6.1.1-3ubuntu5', '7.1.1', 'install it')]
        text = toolchain_parity.block(found, 1.25)
        self.assertIn('BUILD TOOLCHAIN DIFFERS FROM THE REFERENCE', text)
        self.assertIn('3 difference(s), checked in 1.2 s', text)
        for line in ('package Pillow: 13.0.0; the reference is 12.3.0', 'package numpy: 2.6.0; the reference is 2.5.3',
                     'program ffmpeg: 7.1.1; the reference is 6.1.1-3ubuntu5', 'ffmpeg: install it'):
            self.assertIn(line, text)
        self.assertEqual(text.count('./build.sh --install-dependencies once'), 1)
        self.assertIn(toolchain_parity.OPTION, text)
        self.assertIn(toolchain_parity.GUIDE, text)

    @unittest.skipUnless(os.name == 'posix', 'executable files by mode')
    def test_program_values_are_the_dependency_checks_choices(self):
        with tempfile.TemporaryDirectory() as temp:
            tools = Path(temp) / 'tools'
            for folder, names in (('ericw/bin', ('qbsp', 'vis', 'light')), ('Quake-Tools', ('qcc-host',))):
                (tools / folder).mkdir(parents=True)
                for name in names:
                    fake_program(tools / folder, name, name)
            (tools / 'fonts').mkdir()
            (tools / 'fonts/DejaVuSansMono.ttf').write_bytes(b'font')
            args = build.parser().parse_args(['--tools-dir', str(tools)])
            values = build_versions.program_values(args, {'CC': 'ccache gcc', 'AMIWIND_CXX': 'clang++ -O2'})
            self.assertEqual((values['cc'], values['c++']), ('ccache', 'clang++'))
            self.assertEqual(values['m68k-amigaos-ld'], tools / 'sdk/bin/m68k-amigaos-ld')
            self.assertEqual(Path(values['qbsp']).name, 'qbsp')
            self.assertEqual(Path(values['qcc']).name, 'qcc-host')
            self.assertEqual(Path(values['DejaVuSansMono.ttf']), (tools / 'fonts/DejaVuSansMono.ttf').resolve())
            self.assertEqual(set(MANIFEST['tools']) - set(values), set())
            # a file the build reads: its checksum, never run
            row = build_versions.probe('DejaVuSansMono.ttf', values['DejaVuSansMono.ttf'],
                                       MANIFEST['tools']['DejaVuSansMono.ttf'])
        self.assertEqual(row['sha256'], hashlib.sha256(b'font').hexdigest())
        self.assertEqual(row['detected'], 'sha256:' + row['sha256'])


@env_guard.isolated  # build.main exports AMIWIND_* switches (TEST-ENV-LEAK-HULL-33)
class StopTests(unittest.TestCase):
    """A differing package and a differing program each stop a real build start in under LIMIT seconds, before the
    preflight, the early checks and the game data; the block lists every difference at once."""

    def stop(self, ffmpeg=False, pillow=None):
        real = importlib.metadata.version

        def version(name):
            return pillow if pillow and name == 'Pillow' else real(name)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            fakes = root / 'fakes'
            fakes.mkdir()
            options = []
            if ffmpeg:
                fake_program(fakes, 'ffprobe', 'ffprobe version 7.1.1 Copyright (c) 2007-2025 the FFmpeg developers')
                options = ['--ffmpeg', str(fake_program(
                    fakes, 'ffmpeg', 'ffmpeg version 7.1.1 Copyright (c) 2000-2025 the FFmpeg developers'))]
            argv = build_argv(root, '--chim-regions', 'none', *options)
            out, err = io.StringIO(), io.StringIO()
            with machine_with_room(), patch('sys.stdin', io.StringIO()), \
                    patch.object(build_dependencies, 'check', return_value=([], [])), \
                    patch.object(importlib.metadata, 'version', side_effect=version), \
                    patch.object(build_preflight, 'run', return_value=[]) as preflight, \
                    patch.object(build_preflight, 'early_problems', return_value=[]) as early, \
                    patch.object(build, 'prerequisites') as prerequisites, \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                    self.assertRaises(SystemExit) as stopped:
                began = time.monotonic()
                try:
                    build.main(argv)
                finally:
                    seconds = time.monotonic() - began
        self.assertEqual(stopped.exception.code, 1)
        self.assertLess(seconds, LIMIT)
        preflight.assert_not_called()
        early.assert_not_called()
        prerequisites.assert_not_called()
        return err.getvalue()

    def test_a_differing_package_stops_the_build_in_seconds(self):
        text = self.stop(pillow='13.0.0')
        self.assertIn('BUILD TOOLCHAIN DIFFERS FROM THE REFERENCE', text)
        self.assertIn('package Pillow: 13.0.0; the reference is 12.3.0', text)
        self.assertIn('./build.sh --install-dependencies', text)
        self.assertNotIn('fingerprint Pillow', text)            # its version is its difference

    @unittest.skipUnless(os.name == 'posix', 'executable files by mode')
    def test_a_differing_program_stops_the_build_in_seconds(self):
        text = self.stop(ffmpeg=True)
        self.assertIn('program ffmpeg: 7.1.1; the reference is 6.1.1-3ubuntu5', text)
        self.assertIn('program ffprobe: 7.1.1; the reference is 6.1.1-3ubuntu5', text)
        self.assertIn('system package ffmpeg', text)

    @unittest.skipUnless(os.name == 'posix', 'executable files by mode')
    def test_every_difference_is_listed_at_once(self):
        text = self.stop(ffmpeg=True, pillow='13.0.0')
        self.assertIn('package Pillow: 13.0.0', text)
        self.assertIn('program ffmpeg: 7.1.1', text)
        self.assertEqual(text.count('BUILD TOOLCHAIN DIFFERS FROM THE REFERENCE'), 1)


class WaiverTests(unittest.TestCase):
    """--allow-toolchain-difference: a private-test waiver that builds on and marks everything; refused for a
    release candidate and a final."""

    def first(self, version, allow=True, found=(PILLOW,)):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            argv = ['--check', '--tools-dir', str(root / 'tools'), '--data-files', str(root / 'game')]
            args = build.parser().parse_args(argv + (['--allow-toolchain-difference'] if allow else []))
            with patch.object(setup_build, 'use_environment'), \
                    patch.object(build_dependencies, 'check', return_value=([], [])), \
                    patch.object(toolchain_parity, 'differences', return_value=(list(found), COUNTS)), \
                    patch.object(build, 'VERSION', version), \
                    patch.object(project_version, 'private_test_options', []), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                try:
                    result = build.dependencies_first(args, argv, False)
                except (ValueError, toolchain_parity.Stop) as error:
                    result = error
                recorded = list(project_version.private_test_options)
        return args, result, recorded, out.getvalue()

    def test_without_the_waiver_the_build_stops_and_its_record_says_why(self):
        args, result, recorded, _ = self.first('0.0.76-dev1', allow=False)
        self.assertIsInstance(result, toolchain_parity.Stop)
        self.assertIsInstance(result, build_dependencies.Stop)         # tools/build.py: the block and the report
        self.assertEqual(args.toolchain_record['status'], 'not reference')
        self.assertIsNone(args.toolchain_record['allowed_by'])
        self.assertEqual(recorded, [])

    def test_the_waiver_builds_on_and_marks_the_build(self):
        args, result, recorded, out = self.first('0.0.76-dev1')
        self.assertIs(result, True)
        self.assertEqual(args.toolchain_record['status'], 'not reference')
        self.assertEqual(args.toolchain_record['allowed_by'], toolchain_parity.OPTION)
        self.assertEqual(args.toolchain_record['differences'],
                         [{'kind': 'package', 'name': 'Pillow', 'reference': '12.3.0', 'found': '13.0.0'}])
        self.assertEqual(recorded, [toolchain_parity.OPTION])
        self.assertIn('Toolchain: NOT REFERENCE (%s): 1 difference(s)' % toolchain_parity.OPTION, out)

    def test_the_waiver_is_refused_for_a_release_candidate_and_a_final(self):
        for version in ('0.0.76-rc1', '0.0.76'):
            _, result, _, _ = self.first(version)
            self.assertIsInstance(result, ValueError)
            self.assertIn('private-test waivers (%s) are refused' % toolchain_parity.OPTION, str(result))

    def test_on_the_reference_toolchain_the_waiver_changes_nothing(self):
        args, result, recorded, out = self.first('0.0.76-rc1', found=())
        self.assertIs(result, True)
        self.assertEqual(args.toolchain_record['status'], 'reference')
        self.assertEqual(recorded, [])
        self.assertIn('Toolchain: the reference', out)

    def test_release_readiness_lists_it_as_a_release_blocker(self):
        record = toolchain_parity.record([PILLOW], COUNTS, 1.0, allowed=True)
        items = release_readiness.collect(SimpleNamespace(toolchain_record=record), [toolchain_parity.OPTION])
        self.assertEqual([(item['key'], item['kind']) for item in items],
                         [('allow-toolchain-difference', 'private-test waiver')])
        self.assertIn('not the reference (1 difference(s): package Pillow)', items[0]['what'])


class RecordTests(unittest.TestCase):
    """build-state.json, the image's build.json, the build report and the release check."""

    def test_the_image_record_reaches_build_json_top_level(self):
        record = toolchain_parity.record([PILLOW], COUNTS, 1.0, allowed=True)
        recipe = build_recipe.image_record(None, 'abc', 'run-1', toolchain=toolchain_parity.image_record(record))
        self.assertNotIn('toolchain', build_recipe.image_record(None, 'abc', 'run-1'))
        # the image step's own line (tools/build_aga.py), run on the record as the environment carries it
        line = next(text.strip() for text in (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8').splitlines()
                    if "pop('toolchain'" in text)
        build_json = {'build_recipe': json.loads(json.dumps(recipe))}
        exec(line, {}, {'build_json': build_json})          # noqa: S102 - the image step's line itself
        self.assertEqual(build_json['toolchain'], 'not reference')
        self.assertEqual(build_json['toolchain_differences'], ['package Pillow: 13.0.0 (reference 12.3.0)'])
        self.assertNotIn('toolchain', build_json['build_recipe'])

    def test_the_release_check_refuses_an_image_not_made_on_the_reference(self):
        cases = {'not reference': {'toolchain': 'not reference',
                                   'toolchain_differences': ['package Pillow: 13.0.0 (reference 12.3.0)']},
                 'no record': {}, 'reference': {'toolchain': 'reference', 'toolchain_differences': []}}
        for name, build_json in cases.items():
            for kind in ('dev', 'final'):
                result = {'mode': 'run', 'masters': {},
                          'toolchain_problems': toolchain_parity.image_problems(build_json)}
                release_completeness.verdict(result, kind)
                problems = [line for line in result['problems'] if line.startswith('toolchain: ')]
                self.assertEqual(bool(problems), name != 'reference', (name, kind))
                self.assertEqual(result['refused'], name != 'reference' and kind == 'final', (name, kind))
        self.assertIn('Pillow', toolchain_parity.image_problems(cases['not reference'])[0])
        self.assertIn('no toolchain record', toolchain_parity.image_problems({})[0])
        source = (ROOT / 'tools/release_completeness.py').read_text(encoding='utf-8')
        self.assertIn("'toolchain_problems': toolchain_parity.image_problems(build)", source)   # run mode reads it

    def test_the_build_report_lines(self):
        self.assertEqual(toolchain_parity.report_lines(None), ['Toolchain: not checked (no image build start)'])
        clean = toolchain_parity.report_lines(toolchain_parity.record([], COUNTS, 1.23))
        self.assertEqual(clean, ['Toolchain: the reference (tools/build-reference.json): Python, 7 packages, '
                                 '15 programs, the BLAS kernel and 18 behaviour fingerprints match (1.2 s)'])
        lines = toolchain_parity.report_lines(toolchain_parity.record([PILLOW], COUNTS, 1.0))
        self.assertIn('NOT REFERENCE (stopped)', lines[0])
        self.assertEqual(lines[1], '  - package Pillow: 13.0.0; the reference is 12.3.0')


class StoredStageTests(unittest.TestCase):
    """Early check toolchain-parity, phase stored: a stage taken from a run made on another toolchain."""

    def context(self, temp, states, own='reference'):
        reused = {}
        for number, state in enumerate(states):
            run = Path(temp) / ('run-%d' % number)
            run.mkdir()
            if state is not None:
                (run / 'build-state.json').write_text(json.dumps(state), encoding='utf-8')
            reused['stage-%d' % number] = run
        lines = []
        args = SimpleNamespace(toolchain_record={'status': own})
        return build_preflight.EarlyContext('stored', args=args, reused=reused, log=lines.append), lines

    def test_registered_before_the_first_stage(self):
        self.assertIn(('toolchain-parity', 'stored', 'toolchain_parity:stored'), build_preflight.EARLY_CHECKS)

    def test_a_stage_from_a_run_on_another_toolchain_stops_a_reference_build(self):
        other = {'toolchain': toolchain_parity.record([PILLOW], COUNTS, 1.0, allowed=True)}
        reference = {'toolchain': toolchain_parity.record([], COUNTS, 1.0)}
        with tempfile.TemporaryDirectory() as temp:
            context, lines = self.context(temp, [other, reference, None])
            problems = toolchain_parity.stored(context)
        self.assertEqual(len(problems), 1)
        self.assertIn('taken from run-0 (stage-0)', problems[0])
        self.assertIn('package Pillow', problems[0])
        self.assertIn('run-2', ' '.join(lines))                  # made before the check: named, not stopped

    def test_a_build_that_is_itself_not_reference_is_not_stopped_by_it(self):
        other = {'toolchain': toolchain_parity.record([PILLOW], COUNTS, 1.0, allowed=True)}
        with tempfile.TemporaryDirectory() as temp:
            context, _ = self.context(temp, [other], own='not reference')
            self.assertEqual(toolchain_parity.stored(context), [])


if __name__ == '__main__':
    unittest.main()
