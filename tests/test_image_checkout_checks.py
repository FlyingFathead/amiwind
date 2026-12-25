# SPDX-License-Identifier: GPL-3.0-only
"""The image step's checks of files that exist before any stage run before any stage (BUILD-IMAGE-NO-RESUME-33).

The v0.0.76-dev3 build ran 7 h 46 min through the world and then stopped in the image step's payload preflight on the
script browser's library files: names over the image's 30 bytes and a format the palette overlay does not declare.
tools/image_checkout_checks.py stages the files the image step takes from the checkout alone with the image step's own
code and runs the payload preflight's own checks on them in the builder's first minute (early check
image-checkout-files, phase inputs), and the payload preflight's soundtrack check on the music stage's output
(image-soundtrack). These tests fail on the order before it: the build reached its stages with such a file."""
import contextlib
import hashlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
for _p in (str(ROOT / 'tools'), str(ROOT / 'src')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import build_aga                # noqa: E402
import build_preflight          # noqa: E402
import build_scratch            # noqa: E402
import finalize_checks          # noqa: E402
import image_checkout_checks as C  # noqa: E402
import macro_library            # noqa: E402
import payload_preflight        # noqa: E402

LONG = 'gym/' + 'k' * 27 + '.txt'          # a leaf of 31 bytes: one over the image's 30
STRANGE = 'gym/cast_test.awdbg'            # the library's own extension, which the palette overlay does not declare


def checks(*names):
    """The registered early checks named NAMES, as tools/build_preflight.py lists them."""
    return [entry for entry in build_preflight.EARLY_CHECKS if entry[0] in names]


def old_image_name(rel):
    """The script browser's file names as the v0.0.76-dev3 image staged them: the library's own names."""
    return rel


def staging_also(rel):
    """A stand-in for the game settings stager that stages one more file at REL under id1/awdbg (the case of a new
    file of the checkout's in the image's payload), as the image step stages its files."""
    real = build_aga.stage_game_config

    def stage(id1, **options):
        result = real(id1, **options)
        path = Path(id1) / 'awdbg' / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b'echo x\n')
        return result
    return stage


def context(phase='inputs', **fields):
    args = type('Args', (), fields.pop('args', {}))()
    return build_preflight.EarlyContext(phase, args, log=lambda line: None, **fields)


def scratch_entries():
    root = build_scratch.scratch_root()
    return sorted(p.name for p in root.iterdir()) if root.is_dir() else []


class CheckoutFilesTests(unittest.TestCase):
    def test_it_is_registered_before_any_stage_and_tries_the_payload_preflight(self):
        self.assertEqual([phase for _, phase, _ in checks('image-checkout-files')], ['inputs'])
        self.assertEqual([phase for _, phase, _ in checks('image-soundtrack')], ['stored'])
        self.assertEqual(finalize_checks.CHECKS['payload_preflight']['early'], 'image-checkout-files')
        self.assertEqual([label for label, _, _ in C.stagers()],
                         ['script-browser', 'game-settings', 'debug-catalogues'])
        for _, function, _ in C.stagers():
            self.assertTrue(callable(getattr(build_aga, function)), function)

    def test_the_checkout_passes_and_nothing_stays_behind(self):
        # A scratch root of this test's own: the modules that run beside it make their own scratch folders in the shared
        # root (gate 18260 saw a door engine check's folder there mid-run), which says nothing about this check.
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ, {build_scratch.ENV: root}):
            before = scratch_entries()
            lines = []
            ctx = build_preflight.EarlyContext('inputs', type('Args', (), {})(), log=lines.append)
            self.assertEqual(C.checkout_files(ctx), [])
            self.assertEqual(scratch_entries(), before)
            self.assertEqual(before, [])
        self.assertTrue(any('[script browser]' in line for line in lines), lines)
        self.assertTrue(any('files the image step stages from the checkout' in line for line in lines), lines)

    def test_a_name_over_30_bytes_is_refused_as_the_payload_preflight_words_it(self):
        with patch.object(build_aga, 'stage_game_config', staging_also(LONG)):
            problems = C.checkout_files(context())
        self.assertEqual(problems, ['payload-names: Invalid legacy Amiga filename (maximum 30 bytes): id1/awdbg/'
                                    + LONG])
        # the same text the image step's own payload preflight gives on that payload
        with tempfile.TemporaryDirectory() as tmp:
            id1 = Path(tmp) / 'boot' / 'id1'
            id1.mkdir(parents=True)
            C.stage_checkout(id1, log=lambda line: None)
            (id1 / 'awdbg' / LONG).parent.mkdir(parents=True, exist_ok=True)
            (id1 / 'awdbg' / LONG).write_bytes(b'echo x\n')
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError) as caught:
                payload_preflight.run(Path(tmp), jobs=1)
        self.assertIn('  ' + problems[0] + '\n', str(caught.exception) + '\n')

    def test_an_unknown_format_in_the_script_folder_is_refused_as_the_payload_preflight_words_it(self):
        with patch.object(build_aga, 'stage_game_config', staging_also(STRANGE)):
            problems = C.checkout_files(context())
        self.assertEqual(problems, ['file-formats: 1 staged files have a format the image step does not know (first: '
                                    'awdbg/%s); declare the format in tools/sky_palette_overlay.py' % STRANGE])

    def test_the_dev3_staging_of_the_library_is_refused(self):
        # the script browser's files under the library's own names, as the v0.0.76-dev3 image staged them
        with patch.object(macro_library, 'image_name', old_image_name):
            problems = C.checkout_files(context())
        self.assertTrue(any(p.startswith('payload-names: Invalid legacy Amiga filename (maximum 30 bytes): id1/awdbg/')
                            for p in problems), problems)
        self.assertTrue(any(p.startswith('file-formats: ') and '.awdbg' in p for p in problems), problems)

    def test_a_stagers_own_refusal_is_kept_as_it_is_worded(self):
        def refuse(id1, **_options):
            raise ValueError('Invalid debug catalogue header: gym-kits.txt')
        with patch.object(build_aga, 'stage_debug_catalogues', refuse):
            problems = C.checkout_files(context())
        self.assertEqual(problems, ['debug-catalogues: Invalid debug catalogue header: gym-kits.txt'])

    def test_build_paths_are_checked_once_the_run_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / 'build' / 'some-run' / 'image'
            self.assertEqual(C.image_folder(type('Args', (), {'name': 'some-run'})(), Path(tmp)), image)
            self.assertIsNone(C.image_folder(type('Args', (), {'name': None})(), Path(tmp)))
            boot = Path(tmp) / 'boot'
            (boot / 'id1').mkdir(parents=True)
            (boot / 'id1' / 'notes.txt').write_text('made in %s\n' % image.resolve())
            self.assertEqual(C.payload_checks(boot), [])
            found = C.payload_checks(boot, image)
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].startswith('host-paths: Payload files contain the build workspace path'), found)


class _Prerequisites(Exception):
    """The builder went on to its prerequisites: past the early checks, on to its stages."""


class TheBuildStopsBeforeAnyStage(unittest.TestCase):
    """The order itself: tools/build.py --check with the tree's script library staged as the v0.0.76-dev3 image staged
    it stops in its preflight, before its prerequisites and any stage; before this check it went on to them."""

    def check_build(self, *patches):
        import build
        import previous_release
        calls = []

        def prerequisites(*_args, **_kwargs):
            calls.append(1)
            raise _Prerequisites()
        printed = io.StringIO()
        with contextlib.ExitStack() as stack:
            tmp = stack.enter_context(tempfile.TemporaryDirectory())
            # the builder exports its settings (AMIWIND_*) into this process: they go when the check ends, as they
            # would with its process (they changed the unit cache of the tests run after this one)
            for item in (patch.dict(os.environ),
                         patch.object(build, 'prerequisites', side_effect=prerequisites),
                         patch.object(build, 'dependencies_first', return_value=True),
                         patch.object(build_preflight, 'run', return_value=[]),
                         patch.object(build_preflight, 'grounding_problems', return_value=[]),
                         patch.object(build_preflight, 'free_space_problems', return_value=[]),
                         patch.object(build_preflight, 'EARLY_CHECKS', checks('image-checkout-files')),
                         patch.object(previous_release, 'require_previous_release', return_value=None),
                         *patches):
                stack.enter_context(item)
            stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
            stack.enter_context(contextlib.redirect_stderr(printed))
            try:
                build.main(['--workspace', tmp, '--check'])
                outcome = 'returned'
            except SystemExit as exc:
                outcome = exc.code
            except _Prerequisites:
                outcome = 'prerequisites'
        return outcome, calls, printed.getvalue()

    def test_a_library_name_over_30_bytes_stops_the_build_before_its_prerequisites(self):
        outcome, calls, printed = self.check_build(patch.object(macro_library, 'image_name', old_image_name))
        self.assertEqual(calls, [], 'the build went on past its early checks: ' + printed)
        self.assertEqual(outcome, 1, printed)
        self.assertIn('Build preflight failed before any stage', printed)
        self.assertIn('image-checkout-files: payload-names: Invalid legacy Amiga filename (maximum 30 bytes): '
                      'id1/awdbg/', printed)
        self.assertIn('image-checkout-files: file-formats: ', printed)

    def test_the_tree_as_it_is_goes_on_to_its_prerequisites(self):
        outcome, calls, printed = self.check_build()
        self.assertEqual((outcome, calls), ('prerequisites', [1]), printed)


def stream(seconds=1):
    import prepare_music
    return prepare_music.pack_stream(bytes(2 * prepare_music.RATE * seconds))


class SoundtrackTests(unittest.TestCase):
    def music(self, folder, raw, recorded=None):
        folder.mkdir(parents=True)
        (folder / 'track00.mws').write_bytes(raw)
        manifest = {'tracks': [{'file': 'track00.mws', 'sha256': recorded or hashlib.sha256(raw).hexdigest()}]}
        (folder / 'soundtrack.json').write_text(json.dumps(manifest))

    def test_a_stored_soundtrack_is_checked_as_the_payload_preflight_checks_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            earlier = Path(tmp) / 'earlier-run'
            self.music(earlier / 'music', stream())
            reused = context('stored', steps=['music', 'image'], reused={'music': earlier})
            self.assertEqual(C.soundtrack_stored(reused), [])
            (earlier / 'music' / 'track00.mws').write_bytes(stream(2))
            self.assertEqual(C.soundtrack_stored(reused), ['music: Music manifest mismatch'])
            self.assertEqual(C.soundtrack_problems(earlier / 'music'), ['music: Music manifest mismatch'])
            with self.assertRaisesRegex(ValueError, 'Music manifest mismatch'):
                payload_preflight.check_music(earlier / 'music')
            # made by this build, or left out of it (--exclude music): nothing to check before the first stage
            self.assertEqual(C.soundtrack_stored(context('stored', steps=['music', 'image'])), [])
            self.assertEqual(C.soundtrack_stored(context('stored', steps=['image'], reused={'music': earlier})), [])
            # a reuse source that keeps no soundtrack is not this check's to refuse
            self.assertEqual(C.soundtrack_stored(context('stored', steps=['music'],
                                                         reused={'music': Path(tmp) / 'gone'})), [])

    def test_a_broken_stream_is_refused_with_the_payload_preflight_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            earlier = Path(tmp) / 'earlier-run'
            self.music(earlier / 'music', stream()[:-1])
            found = build_preflight.early_problems(context('stored', steps=['music'], reused={'music': earlier}),
                                                   checks('image-soundtrack'))
        self.assertEqual(found, ['image-soundtrack: music: Music length mismatch'])


if __name__ == '__main__':
    unittest.main()
