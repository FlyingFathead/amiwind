# SPDX-License-Identifier: GPL-3.0-only
"""BUILD-PALETTE-RAMP-PILLOW-VERSION-75: a scene palette without its ice and dark red ramps stops the build in its
first minutes, not in its last stage.

A build with another Pillow than the reference resized the scenery textures differently, so its sampled scene palette
was not the measured one; the scene step then left both ramps out with a printed line and the build went on, until the
image step refused the palette in the last of its stages, after 58 hours. The builder now pins the reference Pillow,
checks the Pillow operations the palette passes through before any stage, and checks the scene stage's palette the
moment the stage has passed (or, when the stage is taken from an earlier run, before the first stage).

The tests that reproduce the mismatch need no new module: on a checkout before the checks they run and fail where the
build goes on."""
import contextlib
import hashlib
import importlib.metadata
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import prepare_quake  # noqa: E402
try:
    import scene_palette_ramps as spr  # noqa: E402
except ImportError:
    spr = None

REFERENCE_PILLOW = '12.3.0'               # tools/build-reference.json
SCENE_OUTPUT = 'alias-scene'              # tools/build.py: the scene stage's output folder in the run
PALETTE_FILE = 'id1/gfx/palette.lmp'
REPORT_FILE = 'scene-report.json'


def sha(data):
    return hashlib.sha256(bytes(data)).hexdigest()


def pillow_version():
    try:
        return importlib.metadata.version('Pillow')
    except importlib.metadata.PackageNotFoundError:
        return None


REFERENCE = pillow_version() == REFERENCE_PILLOW


def lacking(palette, ramps):
    """[(index, rgb)] of the ramp entries PALETTE does not hold (independent of the module under test)."""
    return [(row['index'], list(row['rgb'])) for ramp in ramps for row in ramp['entries']
            if list(palette[row['index'] * 3:row['index'] * 3 + 3]) != list(row['rgb'])]


def with_ramps(palette, ramps):
    """PALETTE with every ramp colour written at its entry, as the measured palette gets them."""
    out = list(palette)
    for ramp in ramps:
        for row in ramp['entries']:
            out[row['index'] * 3:row['index'] * 3 + 3] = list(row['rgb'])
    return out


def fog(palette):
    """tools/prepare_quake.py prepare's fog table for PALETTE."""
    colours = np.array(palette, float).reshape(256, 3)
    out = bytearray()
    for level in range(16):
        rgb = colours * (1 - level / 15) + np.array([102, 119, 136]) * level / 15
        out.extend(np.argmin(((rgb[:, None, :] - colours[None, :, :]) ** 2).sum(axis=2), axis=1)
                   .astype(np.uint8).tobytes())
    return bytes(out)


def ramp_samples():
    return np.array([[i, (i * 7) % 256, (i * 13) % 256] for i in range(256)], dtype=np.uint8)


def normal_samples():
    return np.clip(np.random.default_rng(76).normal(128, 50, (20000, 3)), 0, 255).astype(np.uint8)


def measured_for(plain):
    """The configured ramps as if PLAIN's sampled colours were the measured ones (the reference build's case)."""
    return [dict(ramp, sampled_palette_sha256=sha(plain[:672])) for ramp in prepare_quake.palette_ramps()]


def textures():
    """Made-up RGBA textures as the scenery stage reads them: sizes of the game's textures, smooth colour fields with
    noise, most texels opaque."""
    rng = np.random.default_rng(75)
    out = []
    for size in (256, 128, 128, 64, 96, 200):
        y, x = np.mgrid[0:size, 0:size] / size
        base = np.stack([120 + 90 * np.sin(6 * x + size), 100 + 80 * np.cos(5 * y), 90 + 60 * np.sin(4 * (x + y))], -1)
        rgb = np.clip(base + rng.normal(0, 18, base.shape), 0, 255)
        alpha = np.where(rng.random((size, size)) < .9, 255, rng.integers(0, 256, (size, size)))
        out.append(np.dstack([rgb, alpha]).astype(np.uint8))
    return out


def scenery_samples(resample):
    """The scene's sampled colours from TEXTURES(), each made into a 64-pixel thumbnail with RESAMPLE as the scenery
    stage does (tools/prepare_scenery.py export_refs) and every 4th texel taken as the scene step takes them
    (tools/prepare_quake.py prepare)."""
    from PIL import Image
    taken = []
    for pixels in textures():
        image = Image.fromarray(pixels, 'RGBA')
        image.thumbnail((64, 64), resample)
        taken.append(np.frombuffer(image.tobytes(), np.uint8).reshape(-1, 4)[::4, :3])
    return np.concatenate(taken)


def scene_output(run, palette, report=None):
    out = Path(run) / SCENE_OUTPUT
    (out / 'id1/gfx').mkdir(parents=True)
    (out / PALETTE_FILE).write_bytes(bytes(palette))
    (out / REPORT_FILE).write_text(json.dumps(report or {}), encoding='utf-8')
    return out


def after_scene(run):
    import build_preflight
    return build_preflight.after_stage_problems('scene', run, log=lambda line: None)


def context(phase, **fields):
    import build_preflight
    lines = []
    return build_preflight.EarlyContext(phase, log=lines.append, **fields), lines


class NeedsModule(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(spr, 'tools/scene_palette_ramps.py is missing')


class FingerprintMismatchTests(unittest.TestCase):
    """The tester's failure on made-up textures: the same textures resized another way give another sampled palette,
    the scene step leaves both ramps out, and the build must stop right after the scene stage."""

    def test_another_resampling_loses_both_ramps_and_stops_the_build_after_the_scene(self):
        # failed before: the scene stage's palette without its ramps passed, the build went on to its image step
        from PIL import Image
        reference = scenery_samples(Image.Resampling.LANCZOS)
        drifted = scenery_samples(Image.Resampling.BICUBIC)               # another resampling of the same textures
        self.assertNotEqual(sha(reference), sha(drifted))
        plain = prepare_quake.scene_palette(reference, ramp=[])
        ramps = measured_for(plain)                                       # measured on the reference's palette
        with contextlib.redirect_stdout(io.StringIO()) as out:
            good = prepare_quake.scene_palette(reference, ramp=ramps)
            bad = prepare_quake.scene_palette(drifted, ramp=ramps)
        self.assertEqual(lacking(good, ramps), [])
        self.assertNotEqual(sha(prepare_quake.scene_palette(drifted, ramp=[])[:672]), ramps[0]['sampled_palette_sha256'])
        self.assertEqual(len(lacking(bad, ramps)), 32)                    # both ramps left out, as in the tester's build
        self.assertIn('ramp NOT written', out.getvalue())
        with tempfile.TemporaryDirectory() as folder:
            scene_output(Path(folder) / 'good', good)
            scene_output(Path(folder) / 'bad', bad)
            with patch.object(prepare_quake, 'palette_ramps', return_value=ramps):
                self.assertEqual(after_scene(Path(folder) / 'good'), [])
                problems = after_scene(Path(folder) / 'bad')
        self.assertEqual(len(problems), 1, problems)
        self.assertIn('scene-palette-ramps', problems[0])
        self.assertIn('lacks 32 ramp entries', problems[0])
        self.assertIn('Pillow ' + REFERENCE_PILLOW, problems[0])

    def test_the_configured_ramps_on_another_sampled_palette_stop_with_the_testers_first_entry(self):
        # failed before: the build stopped only in the image step, with "lacks 16 entries ... (first: entry 104
        # [228, 230, 235])" for the ice ramp
        with contextlib.redirect_stdout(io.StringIO()):
            palette = prepare_quake.scene_palette(normal_samples())
        self.assertEqual(lacking(palette, prepare_quake.palette_ramps())[0], (104, [228, 230, 235]))
        with tempfile.TemporaryDirectory() as folder:
            scene_output(folder, palette)
            problems = after_scene(folder)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn('first: entry 104 [228, 230, 235] of the ice ramp', problems[0])

    def test_another_resampling_is_caught_before_any_stage(self):
        # failed before: nothing compared the Pillow in use with the reference before the stages ran
        self.assertIsNotNone(spr, 'tools/scene_palette_ramps.py is missing')
        from PIL import Image
        original = Image.Image.thumbnail

        def other_resampling(image, size, resample=Image.Resampling.BICUBIC, *rest, **named):
            return original(image, size, Image.Resampling.BICUBIC, *rest, **named)

        args = types.SimpleNamespace()
        ctx, lines = context('inputs', args=args)
        with patch.object(Image.Image, 'thumbnail', other_resampling):
            problems = spr.early(ctx)
        self.assertIn('thumbnail-lanczos', args.scene_palette_check['differs'])
        if REFERENCE:                                                     # the other operations as the reference's
            self.assertEqual(args.scene_palette_check['differs'], ['thumbnail-lanczos'])
        self.assertEqual(len(problems), 1, problems)
        self.assertIn('the LANCZOS resampling of the scenery textures', problems[0])
        self.assertIn('lacks its ice and dark red ramps', problems[0])
        self.assertIn('Build with Pillow ' + REFERENCE_PILLOW, problems[0])
        self.assertIn('--install-dependencies', problems[0])


class MeasuredPathTests(unittest.TestCase):
    """The measured sampled palette: written as before, byte for byte (palette, light table, fog table, the lines the
    step prints); the hashes were taken on the base commit 9c36e5b64 with the reference Pillow."""

    PINNED = {
        'ramp256': ('f41d55d3ceb178be54e65bb0d256afbe4e9ab2bbd918ee08330d3b6fd1d7cac4',
                    '8bef791d042fdbdd19cd3506b8157180e48e9d908a41345e81a5a2d3ef03dcd7',
                    'f2822ba21cf20da1cf0444c252cb1fd05ff4ffe73c3587025954c2917371aa4c',
                    '68243d93a06a011c96cabce479d465e1f045f9387d5b2f5b54b83045fe7afd84'),
        'normal20000': ('d844b19d6137238e68746c1b6c3c179219a2e1d152cbc2c9d0912583cdc2854d',
                        '61a27d0301350129f0930ab51cb5d3216815259cac3e214f7175c171051bae30',
                        'f7acd552432f7488bb4b312a3fc4d0303bb70147fb75ea2a2ae715bce7960f1b',
                        '801cc73b55884eaaee0dc6e70d925a28ebc251ba827d049ace2c3a44c04a781f'),
    }
    LINES = 'Scene palette: ice ramp written over 16 entries\nScene palette: dark red ramp written over 16 entries\n'

    def written(self, samples):
        plain = prepare_quake.scene_palette(samples, ramp=[])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            palette = prepare_quake.scene_palette(samples, ramp=measured_for(plain))
        return plain, palette, out.getvalue()

    def test_the_measured_palette_is_written_as_measured(self):
        for samples in (ramp_samples(), normal_samples()):
            plain, palette, lines = self.written(samples)
            self.assertEqual(palette, with_ramps(plain, prepare_quake.palette_ramps()))
            self.assertEqual(lines, self.LINES)

    @unittest.skipUnless(REFERENCE, 'the pinned hashes are the reference Pillow %s\'s' % REFERENCE_PILLOW)
    def test_palette_light_and_fog_tables_byte_for_byte_as_before(self):
        for name, samples in (('ramp256', ramp_samples()), ('normal20000', normal_samples())):
            plain, palette, _ = self.written(samples)
            self.assertEqual((sha(plain), sha(palette), sha(prepare_quake.colormap_bytes(palette)), sha(fog(palette))),
                             self.PINNED[name], name)

    def test_an_explicit_palette_owns_every_entry(self):
        raw = bytes(range(256)) * 3
        self.assertEqual(bytes(prepare_quake.scene_palette(ramp_samples(), raw)), raw)


class PinnedPillowTests(unittest.TestCase):
    def test_the_builder_installs_the_reference_pillow(self):
        # failed before: the builder installed any Pillow from 9.1 on
        reference = json.loads((ROOT / 'tools/build-reference.json').read_text(encoding='utf-8'))
        self.assertEqual(reference['packages']['Pillow'], REFERENCE_PILLOW)
        import build_dependencies
        pillow = next(p for p in build_dependencies.PACKAGES if p.distribution == 'Pillow')
        self.assertEqual(pillow.requirement, 'Pillow==' + REFERENCE_PILLOW)
        self.assertIn('Pillow==' + REFERENCE_PILLOW, build_dependencies.REQUIREMENTS)
        if spr is not None:
            self.assertEqual(spr.REFERENCE_PILLOW, REFERENCE_PILLOW)


class FingerprintTests(NeedsModule):
    @unittest.skipUnless(REFERENCE, 'the reference results are the reference Pillow %s\'s' % REFERENCE_PILLOW)
    def test_the_reference_pillow_gives_the_reference_results(self):
        found = spr.fingerprint()
        self.assertEqual(found['operations'], spr.REFERENCE)
        self.assertEqual(spr.differing(found), [])
        self.assertIn('gives the reference results', spr.verdict_lines(found)[0])

    def test_every_operation_has_a_reference_and_a_name(self):
        self.assertEqual(set(spr.REFERENCE), set(spr.OPERATIONS))
        found = spr.fingerprint()
        self.assertEqual(set(found['operations']), set(spr.OPERATIONS))
        self.assertEqual(found, spr.fingerprint())                       # the same on every call

    def test_another_result_is_named(self):
        found = {'pillow': '13.0.0', 'operations': dict(spr.REFERENCE, **{'quantize-224': '0' * 64})}
        self.assertEqual(spr.differing(found), ['quantize-224'])
        line = spr.verdict_lines(found)[0]
        self.assertIn('Pillow 13.0.0', line)
        self.assertIn('median cut quantizer', line)
        self.assertIn('lack its ice and dark red ramps', line)


class EarlyCheckTests(unittest.TestCase):
    def test_registered_for_the_start_the_stored_stage_and_right_after_the_scene(self):
        # failed before: no early check read the scene palette's ramps
        import build_preflight
        rows = [(phase, target) for name, phase, target in build_preflight.EARLY_CHECKS if name == 'scene-palette-ramps']
        self.assertEqual(rows, [('inputs', 'scene_palette_ramps:early'), ('stored', 'scene_palette_ramps:stored'),
                                (build_preflight.AFTER + 'scene', 'scene_palette_ramps:after')])

    def test_the_scene_stage_output_with_every_ramp_entry_or_a_given_palette_passes(self):
        ramps = prepare_quake.palette_ramps()
        with contextlib.redirect_stdout(io.StringIO()):
            palette = prepare_quake.scene_palette(normal_samples())
        with tempfile.TemporaryDirectory() as folder:
            scene_output(Path(folder) / 'good', with_ramps(palette, ramps))
            self.assertEqual(after_scene(Path(folder) / 'good'), [])
            scene_output(Path(folder) / 'given', palette, {'palette_source': {'kind': 'explicit RGB palette'}})
            self.assertEqual(after_scene(Path(folder) / 'given'), [])
            self.assertEqual(after_scene(Path(folder) / 'no-scene-output'), [])


class EarlyCheckDetailTests(NeedsModule):
    def test_the_start_check_passes_the_reference_and_records_the_pillow(self):
        args = types.SimpleNamespace()
        ctx, lines = context('inputs', args=args)
        with patch.object(spr, 'fingerprint', return_value={'pillow': REFERENCE_PILLOW, 'operations': spr.REFERENCE}):
            self.assertEqual(spr.early(ctx), [])
        self.assertEqual(args.scene_palette_check, {'pillow': REFERENCE_PILLOW, 'reference': REFERENCE_PILLOW,
                                                    'differs': [], 'palette_given': False})
        self.assertTrue(any('gives the reference results' in line for line in lines))
        if REFERENCE:
            self.assertEqual(spr.early(ctx), [])

    def test_another_pillow_stops_the_build_unless_the_palette_is_given(self):
        other = {'pillow': '13.0.0', 'operations': dict(spr.REFERENCE, **{'thumbnail-lanczos': '0' * 64})}
        args = types.SimpleNamespace()
        ctx, _ = context('inputs', args=args)
        with patch.object(spr, 'fingerprint', return_value=other):
            problems = spr.early(ctx)
        self.assertEqual(len(problems), 1)
        self.assertIn('Pillow 13.0.0', problems[0])
        self.assertIn('Build with Pillow ' + REFERENCE_PILLOW, problems[0])
        args = types.SimpleNamespace(palette='/somewhere/palette.lmp')
        ctx, lines = context('inputs', args=args)
        with patch.object(spr, 'fingerprint', return_value=other):
            self.assertEqual(spr.early(ctx), [])
        self.assertTrue(args.scene_palette_check['palette_given'])
        self.assertTrue(any('--palette' in line for line in lines))

    def test_an_operation_that_does_not_run_is_a_problem(self):
        ctx, _ = context('inputs', args=types.SimpleNamespace())
        with patch.object(spr, 'fingerprint', side_effect=OSError('decoder')):
            problems = spr.early(ctx)
        self.assertEqual(len(problems), 1)
        self.assertIn('do not run', problems[0])

    def test_a_stored_scene_stage_is_checked_before_the_first_stage(self):
        ramps = prepare_quake.palette_ramps()
        with contextlib.redirect_stdout(io.StringIO()):
            palette = prepare_quake.scene_palette(normal_samples())
        with tempfile.TemporaryDirectory() as folder:
            old = Path(folder) / 'old-run'
            scene_output(old, palette)
            ctx, _ = context('stored', steps=['scene', 'image'], reused={'scene': old})
            problems = spr.stored(ctx)
            self.assertEqual(len(problems), 1)
            self.assertIn('old-run', problems[0])
            ctx, _ = context('stored', steps=['scene', 'image'], reused={})
            self.assertEqual(spr.stored(ctx), [])
            ctx, _ = context('stored', steps=['image'], reused={'scene': old})
            self.assertEqual(spr.stored(ctx), [])
            good = Path(folder) / 'good-run'
            scene_output(good, with_ramps(palette, ramps))
            ctx, _ = context('stored', steps=['scene'], reused={'scene': good})
            self.assertEqual(spr.stored(ctx), [])


class ReportTests(NeedsModule):
    def test_the_build_report_says_what_another_pillow_does(self):
        rows = [{'name': 'Pillow', 'detected': REFERENCE_PILLOW}]
        lines = spr.report_lines(rows, {'differs': []})
        self.assertEqual(len(lines), 1)
        self.assertIn('is the reference', lines[0])
        rows = [{'name': 'Pillow', 'detected': '13.0.0'}]
        text = '\n'.join(spr.report_lines(rows, {'differs': ['thumbnail-lanczos']}))
        self.assertIn('Pillow 13.0.0 is in use, not the reference ' + REFERENCE_PILLOW, text)
        self.assertIn('LANCZOS resampling', text)
        self.assertIn('lacks its ice and dark red ramps and the build stops', text)
        self.assertIn('--install-dependencies', text)

    def test_the_build_report_carries_the_lines(self):
        source = (ROOT / 'tools/build_report.py').read_text(encoding='utf-8')
        self.assertIn("scene_palette_ramps.report_lines(rows, getattr(ctx.args, 'scene_palette_check', None))", source)


if __name__ == '__main__':
    unittest.main()
