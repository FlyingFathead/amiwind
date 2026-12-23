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


def frozen_as(palette, steps=None):
    """The frozen reference as if PALETTE (and STEPS) were the reference build's."""
    reference = {'palette_sha256': sha(palette), 'steps': dict(steps or {})}
    if spr is None:
        return contextlib.nullcontext()
    return patch.object(spr, 'frozen_reference', return_value=reference)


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
            with patch.object(prepare_quake, 'palette_ramps', return_value=ramps), \
                    frozen_as(good, {'sampled_palette': ramps[0]['sampled_palette_sha256']}):
                self.assertEqual(after_scene(Path(folder) / 'good'), [])
                problems = after_scene(Path(folder) / 'bad')
        self.assertEqual(len(problems), 1, problems)
        self.assertIn('scene-palette-ramps', problems[0])
        self.assertIn('lacks 32 ramp entries', problems[0])
        self.assertIn('could not be measured again from the run folder', problems[0])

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

    def test_another_pillow_resampling_no_longer_reaches_the_palette(self):
        # failed before commit 2: the scenery thumbnails and the ground copies were Pillow's own resampling, and
        # Pillow 13.0.0 resampled differently; they are now the builder's own (tools/resample.py)
        self.assertIsNotNone(spr, 'tools/scene_palette_ramps.py is missing')
        from PIL import Image
        thumbnail, resize = Image.Image.thumbnail, Image.Image.resize

        def other_thumbnail(image, size, resample=None, *rest, **named):
            return thumbnail(image, size, Image.Resampling.BICUBIC, *rest, **named)

        def other_resize(image, size, resample=None, *rest, **named):
            return resize(image, size, Image.Resampling.BICUBIC, *rest, **named)

        args = types.SimpleNamespace()
        ctx, _ = context('inputs', args=args)
        with patch.object(Image.Image, 'thumbnail', other_thumbnail), patch.object(Image.Image, 'resize', other_resize):
            problems = spr.early(ctx)
        self.assertNotIn('thumbnail-lanczos', args.scene_palette_check['differs'])
        self.assertNotIn('resize-box', args.scene_palette_check['differs'])
        if REFERENCE:
            self.assertEqual(problems, [])

    def test_a_fault_in_the_builders_own_resampling_is_caught_before_any_stage(self):
        # a thumbnail that is not Pillow 12.3.0's (here: resampled without the premultiplied alpha) stops the build at
        # its start, named as the builder's own, never sent to another Pillow
        self.assertIsNotNone(spr, 'tools/scene_palette_ramps.py is missing')
        import resample

        def straight_alpha(rgba, size):
            target = resample.thumbnail_size(rgba.shape[1], rgba.shape[0], size)
            return rgba if target is None else resample.resample(rgba, target, 'lanczos')

        args = types.SimpleNamespace()
        ctx, lines = context('inputs', args=args)
        with patch.object(resample, 'thumbnail_rgba', straight_alpha):
            problems = spr.early(ctx)
        self.assertIn('thumbnail-lanczos', args.scene_palette_check['differs'])
        if REFERENCE:                                                     # the other operations as the reference's
            self.assertEqual(args.scene_palette_check['differs'], ['thumbnail-lanczos'])
            self.assertEqual(len(problems), 1, problems)
        problem = problems[-1]
        self.assertIn('The builder\'s own LANCZOS resampling of the scenery textures gives other results', problem)
        self.assertIn('lacks its ice and dark red ramps', problem)
        self.assertIn('Another Pillow does not change this', problem)
        self.assertNotIn('Build with Pillow', problem)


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

    def test_the_palette_byte_for_byte_as_before_with_any_pillow(self):
        # the builder's own median cut: the pinned palettes (taken with the reference Pillow) with any Pillow
        for name, samples in (('ramp256', ramp_samples()), ('normal20000', normal_samples())):
            plain, palette, _ = self.written(samples)
            self.assertEqual((sha(plain), sha(palette)), self.PINNED[name][:2], name)

    @unittest.skipUnless(REFERENCE, 'the light and fog tables are remapped with the reference Pillow %s'
                         % REFERENCE_PILLOW)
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
        self.assertIn('give the reference results', spr.verdict_lines(found)[0])

    def test_every_operation_has_a_reference_and_a_name(self):
        self.assertEqual(set(spr.REFERENCE), set(spr.OPERATIONS))
        found = spr.fingerprint()
        self.assertEqual(set(found['operations']), set(spr.OPERATIONS))
        self.assertEqual(found, spr.fingerprint())                       # the same on every call

    def test_another_result_is_named(self):
        found = {'pillow': '13.0.0', 'operations': dict(spr.REFERENCE, **{'quantize-224': '0' * 64})}
        self.assertEqual(spr.differing(found), ['quantize-224'])
        line = spr.verdict_lines(found)[0]
        self.assertIn('The builder\'s own median cut', line)
        self.assertIn('lack its ice and dark red ramps', line)
        self.assertIn('Another Pillow does not change this', line)
        found = {'pillow': '13.0.0', 'operations': dict(spr.REFERENCE, **{'remap-palette': '0' * 64})}
        line = spr.verdict_lines(found)[0]
        self.assertIn('Pillow 13.0.0', line)
        self.assertIn('remap of colours onto a palette', line)
        self.assertIn('keeps its ramps', line)

    def test_only_the_remap_is_pillows(self):
        # failed before: the decoder and the median cut were Pillow's, so another Pillow changed the palette
        self.assertEqual([n for n in spr.OPERATIONS if n not in spr.OWN_OPERATIONS], ['remap-palette'])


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
        with tempfile.TemporaryDirectory() as folder, frozen_as(with_ramps(palette, ramps)):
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
        self.assertTrue(any('give the reference results' in line for line in lines))
        if REFERENCE:
            self.assertEqual(spr.early(ctx), [])

    def test_another_pillow_stops_the_build_unless_the_palette_is_given(self):
        other = {'pillow': '13.0.0', 'operations': dict(spr.REFERENCE, **{'remap-palette': '0' * 64})}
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

    def test_both_kinds_of_difference_are_named_apart(self):
        other = {'pillow': '13.0.0', 'operations': dict(spr.REFERENCE, **{'remap-palette': '0' * 64,
                                                                           'resize-box': '0' * 64})}
        ctx, _ = context('inputs', args=types.SimpleNamespace())
        with patch.object(spr, 'fingerprint', return_value=other):
            problems = spr.early(ctx)
        self.assertEqual(len(problems), 2, problems)
        self.assertIn('Pillow 13.0.0 gives other results than the reference %s in the remap of colours onto a '
                      'palette' % REFERENCE_PILLOW, problems[0])
        self.assertIn('Build with Pillow ' + REFERENCE_PILLOW, problems[0])
        self.assertNotIn('BOX', problems[0])
        self.assertIn('The builder\'s own BOX resampling of the ground textures gives other results', problems[1])
        self.assertIn('Another Pillow does not change this', problems[1])
        lines = spr.verdict_lines(other)
        self.assertEqual(len(lines), 2, lines)
        self.assertIn('keeps its ramps', lines[0])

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
            with frozen_as(with_ramps(palette, ramps)):
                self.assertEqual(spr.stored(ctx), [])


def ground_dds(colour):
    """A made-up 8 x 8 DXT1 texture of one COLOUR (the game's ground textures are DXT1 DDS files)."""
    r, g, b = colour
    c = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
    block = c.to_bytes(2, 'little') + c.to_bytes(2, 'little') + bytes(4)
    header = bytearray(124)
    header[0:4] = (124).to_bytes(4, 'little')
    header[4:8] = (0x1007).to_bytes(4, 'little')
    header[8:12] = (8).to_bytes(4, 'little')
    header[12:16] = (8).to_bytes(4, 'little')
    header[72:76] = (32).to_bytes(4, 'little')
    header[76:80] = (4).to_bytes(4, 'little')
    header[80:84] = b'DXT1'
    return b'DDS ' + bytes(header) + block * 4


def write_bsa(path, files):
    """A TES3 BSA (version 0x100) of {name: bytes} (tests/test_layered_archives.py's writer)."""
    import struct
    names = list(files)
    blob, offsets, name_table, name_offsets = b'', [], b'', []
    for n in names:
        offsets.append((len(files[n]), len(blob)))
        blob += files[n]
        name_offsets.append(len(name_table))
        name_table += n.encode('ascii') + b'\0'
    directory = (b''.join(struct.pack('<II', *o) for o in offsets) + b''.join(struct.pack('<I', o) for o in name_offsets)
                 + name_table)
    path.write_bytes(struct.pack('<III', 0x100, len(directory), len(names)) + directory + b'\0' * (8 * len(names))
                     + blob)


def made_up_run(folder, colours=None):
    """A run folder as the scenery and scene stages leave it (RUN/scenery, RUN/work), on a made-up game folder
    (RUN/data: Morrowind.esm and Morrowind.bsa). COLOURS: the archive's texture colours by name, in place of the
    defaults."""
    folder = Path(folder)
    data, work, scenery = folder / 'data', folder / 'work', folder / 'scenery'
    for path in (data, work / 'generated/seyda-neen', scenery):
        path.mkdir(parents=True)
    colours = dict({'textures/tx_0.dds': (0, 90, 160), 'textures/tx_1.dds': (40, 90, 160),
                    'textures/tx_2.dds': (80, 90, 160), 'textures/tx_sand.dds': (200, 180, 120),
                    'textures/tx_rock.dds': (90, 90, 80), 'textures/_land_default.dds': (70, 110, 60)},
                   **(colours or {}))
    write_bsa(data / 'Morrowind.bsa', {name: ground_dds(colour) for name, colour in colours.items()})
    (data / 'Morrowind.esm').write_bytes(b'TES3')
    (work / 'workspace.json').write_text(json.dumps({'project': 'amiwind', 'format': 1, 'data_files': str(data)}),
                                         encoding='utf-8')
    (work / 'generated/seyda-neen/materials.json').write_text(json.dumps(
        {'3': {'texture': 'tx_sand.dds'}, '1': {'texture': 'tx_rock.tga'}, '2': {}}), encoding='utf-8')
    index, blob = {'textures': []}, b''
    for i, pixels in enumerate(textures()[:3]):
        raw = b'MWT1' + (64).to_bytes(2, 'big') * 2 + np.ascontiguousarray(pixels[:64, :64]).tobytes()
        index['textures'].append({'source': 'textures/tx_%d.dds' % i, 'offset': len(blob), 'bytes': len(raw),
                                  'sha256': sha(raw)})
        blob += raw + bytes(-len(raw) % 512)                # the archive's records start at 512-byte steps
    (scenery / 'scenery.mwpak').write_bytes(blob)
    (scenery / 'scenery-index.json').write_text(json.dumps(index), encoding='utf-8')
    return folder


def stage_palette(run):
    """The palette the scene stage makes for the made-up RUN (its samples, the colour picker, the configured ramps)."""
    import scene_palette_steps
    captured = {}
    real = prepare_quake.scene_palette

    def keep(samples, *rest, **named):
        captured['samples'] = samples
        return real(samples, *rest, **named)
    with patch.object(prepare_quake, 'scene_palette', keep):
        scene_palette_steps.measure(run, bytes(768))
    with contextlib.redirect_stdout(io.StringIO()):
        return bytes(prepare_quake.scene_palette(captured['samples']))


class SceneStepsTests(NeedsModule):
    """The frozen palette (since v0.0.76): a scene palette that is not the frozen one stops the build and names the
    first step that gave other results, its steps measured again from the run folder. On the code before it the check
    knows no reference and measures no step (scene_palette_steps does not exist)."""

    def test_the_steps_are_measured_from_the_run_folder(self):
        import scene_palette_steps
        with tempfile.TemporaryDirectory() as folder:
            run = made_up_run(folder)
            first = scene_palette_steps.measure(run, bytes(768))
            again = scene_palette_steps.measure(run, bytes(768))
        self.assertEqual(first, again)
        self.assertEqual(first['format'], 'amiwind-scene-palette-steps-1')
        self.assertEqual((first['scenery_textures'], first['ground_textures']), (3, 3))
        self.assertEqual(first['samples'], 3 * 64 * 64 // 4 + 3 * 32 * 32)
        self.assertEqual(set(first['steps']), {name for name, _ in scene_palette_steps.STEPS})
        self.assertTrue(all(len(v) == 64 for v in first['steps'].values()))
        self.assertEqual(first['steps']['palette'], sha(bytes(768)))

    def test_each_step_is_named_where_it_changes(self):
        import scene_palette_steps
        import texture_decode
        from PIL import Image
        first = scene_palette_steps.first_difference
        with tempfile.TemporaryDirectory() as folder:
            run = made_up_run(Path(folder) / 'a')
            base = scene_palette_steps.measure(run, bytes(768))['steps']
            other = made_up_run(Path(folder) / 'b', {'textures/tx_1.dds': (48, 90, 160)})
            self.assertEqual(first(scene_palette_steps.measure(other, bytes(768))['steps'], base), ('selection', []))
            decode = texture_decode.decode_rgba
            with patch.object(texture_decode, 'decode_rgba', lambda raw: decode(raw) ^ 1):
                self.assertEqual(first(scene_palette_steps.measure(run, bytes(768))['steps'], base), ('decoded', []))
            copy = prepare_quake.ground_copy
            with patch.object(prepare_quake, 'ground_copy', lambda raw: Image.fromarray(np.asarray(copy(raw)) ^ 1, 'RGB')):
                self.assertEqual(first(scene_palette_steps.measure(run, bytes(768))['steps'], base),
                                 ('resampled', []))
            picker = prepare_quake.scene_palette
            with patch.object(prepare_quake, 'scene_palette', lambda s, *r, **n: [v ^ 1 for v in picker(s, *r, **n)]):
                self.assertEqual(first(scene_palette_steps.measure(run, bytes(768))['steps'], base),
                                 ('sampled_palette', []))
            self.assertEqual(first(scene_palette_steps.measure(run, bytes([1]) * 768)['steps'], base), ('palette', []))
        self.assertEqual(first(dict(base, samples='0' * 64), base), ('samples', []))
        self.assertEqual(first(base, base), (None, []))
        self.assertEqual(first(dict(base, sampled_palette='0' * 64), dict(base, selection=None)),
                         ('sampled_palette', ['selection']))

    def test_a_palette_that_is_not_the_frozen_one_stops_and_names_the_step(self):
        import scene_palette_steps
        import texture_decode
        names = dict(scene_palette_steps.STEPS)
        with tempfile.TemporaryDirectory() as folder:
            run = made_up_run(Path(folder) / 'run')
            palette = with_ramps(stage_palette(run), prepare_quake.palette_ramps())
            steps = scene_palette_steps.measure(run, palette)['steps']
            del steps['palette']
            scene_output(run, palette)
            with frozen_as(palette, steps):
                self.assertEqual(after_scene(run), [])            # the frozen palette: nothing is measured
            drifted = bytearray(palette)
            drifted[0] ^= 1                                        # a sampled colour, not a ramp entry
            (run / SCENE_OUTPUT / PALETTE_FILE).write_bytes(bytes(drifted))
            decode = texture_decode.decode_rgba
            with frozen_as(palette, steps), \
                    patch.object(texture_decode, 'decode_rgba', lambda raw: decode(raw) ^ 1):
                problems = after_scene(run)
            self.assertEqual(len(problems), 1, problems)
            self.assertIn('is not the frozen reference', problems[0])
            self.assertIn('first step that gives other results is ' + names['decoded'], problems[0])
            self.assertIn('Pillow', problems[0])
            with frozen_as(palette, steps):
                problems = after_scene(run)
            self.assertIn('first step that gives other results is ' + names['palette'], problems[0])
            self.assertIn('ramp files differ', problems[0])
            for step, cause in (('selection', 'other textures'), ('resampled', "the builder's own code"),
                                ('samples', "the builder's own code"), ('sampled_palette', 'median cut')):
                with frozen_as(palette, dict(steps, **{step: 'f' * 64})):
                    problems = after_scene(run)
                self.assertIn('first step that gives other results is ' + names[step], problems[0])
                self.assertIn(cause, problems[0])
            with frozen_as(palette, dict(steps, selection=None)):
                problems = after_scene(run)
            self.assertIn('Not compared before it', problems[0])
            lone = Path(folder) / 'lone'                          # a scene output without its run folder
            scene_output(lone, bytes(drifted))
            with frozen_as(palette, steps):
                problems = after_scene(lone)
            self.assertIn('is not the frozen reference', problems[0])
            self.assertIn('could not be measured again from the run folder (ValueError: ', problems[0])
            given = Path(folder) / 'given'
            scene_output(given, bytes(drifted), {'palette_source': {'kind': 'explicit RGB palette'}})
            with frozen_as(palette, steps):
                self.assertEqual(after_scene(given), [])

    def test_the_testers_case_names_the_decoder_and_the_lost_ramps(self):
        import scene_palette_steps
        import texture_decode
        ramps = prepare_quake.palette_ramps()
        with tempfile.TemporaryDirectory() as folder:
            run = made_up_run(folder)
            palette = with_ramps(stage_palette(run), ramps)
            steps = scene_palette_steps.measure(run, palette)['steps']
            del steps['palette']
            with contextlib.redirect_stdout(io.StringIO()):
                plain = prepare_quake.scene_palette(normal_samples())     # another sampled palette: no ramps
            scene_output(run, plain)
            decode = texture_decode.decode_rgba
            with frozen_as(palette, steps), \
                    patch.object(texture_decode, 'decode_rgba', lambda raw: decode(raw) ^ 1):
                problems = after_scene(run)
        self.assertEqual(len(problems), 1)
        self.assertIn('lacks 32 ramp entries (first: entry', problems[0])
        self.assertIn('is the texture decoder', problems[0])
        self.assertIn('the builder\'s own code', problems[0])

    def test_the_measure_follows_the_scene_stage(self):
        # the few lines scene_palette_steps.measure repeats: the scene stage's selection and sampling, the scenery
        # stage's archives and decoder, and where the build puts the two stages' output and workspace
        quake = (ROOT / 'tools/prepare_quake.py').read_text(encoding='utf-8')
        for line in ("bsa=BSA(child_ci(resolve_data_files(state['data_files']),'Morrowind.bsa'))",
                     "path=normpath('textures/'+m['texture']); candidates=[str(PurePosixPath(path).with_suffix('.dds'))"
                     ",path]",
                     "ground[int(key)]=ground_copy(bsa_read(bsa,source))",
                     "ground[0]=ground_copy(bsa_read(bsa,'textures/_land_default.dds'))",
                     "samples=np.concatenate([t[:,:,:3].reshape(-1,3)[::4] for t in textures.values()]+[np.array(i)"
                     ".reshape(-1,3) for i in ground.values()])",
                     "palette=scene_palette(samples,supplied_palette)"):
            self.assertIn(line, quake)
        scenery = (ROOT / 'tools/prepare_scenery.py').read_text(encoding='utf-8')
        self.assertIn('bsa = layered_bsa(data_files)', scenery)
        self.assertIn('rgba = decode_rgba(source)', scenery)
        build = (ROOT / 'tools/build.py').read_text(encoding='utf-8')
        self.assertIn('work = run / "work"', build)
        # the scene stage's command is drawn by scene_command (PALETTE-CLEAN-ROOM-OPTION-76); its default is still
        # prepare_quake.py on the same workspace, scenery and output the measure reads
        self.assertIn('("scene", scene_command(args, tool, work, run, jobs))', build)
        self.assertIn('arguments = ["--workspace", work, "--scene", run / "scenery", "--out", run / "alias-scene"',
                      build)
        self.assertIn('return tool("prepare_quake.py", *arguments', build)
        self.assertEqual(spr.STAGE_OUTPUT, 'alias-scene')

    def test_the_frozen_reference(self):
        reference = json.loads((ROOT / 'config/scene-palette-reference.json').read_text(encoding='utf-8'))
        self.assertEqual(spr.frozen_reference(), reference)
        self.assertEqual(reference['palette_sha256'],
                         '8b879f56b75abc7189d186710d8f78d1dc6b5a036a434469c20661a5eb00fa0a')
        ramps = prepare_quake.palette_ramps()
        for ramp in ramps:                  # the ramps were chosen on the reference's sampled colours
            self.assertEqual(ramp['sampled_palette_sha256'], reference['steps']['sampled_palette'])
        # a changed ramp file changes the palette: the reference is measured again with it (docs/PALETTE_PER_AREA.md)
        self.assertEqual(spr.ramps_digest(ramps), reference['ramps_sha256'],
                         'a ramp file changed: measure the frozen scene palette again')
        import scene_palette_steps
        self.assertEqual(set(reference['steps']), {name for name, _ in scene_palette_steps.STEPS} - {'palette'})
        for name, value in reference['steps'].items():   # SHA-256 values only, every step measured, no colour
            self.assertIsNotNone(value, '%s: not measured' % name)
            self.assertTrue(len(value) == 64 and int(value, 16) >= 0, value)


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
        self.assertIn('The scene palette is the builder\'s own', text)
        self.assertIn('--install-dependencies', text)

    def test_the_build_report_carries_the_lines(self):
        source = (ROOT / 'tools/build_report.py').read_text(encoding='utf-8')
        self.assertIn("scene_palette_ramps.report_lines(rows, getattr(ctx.args, 'scene_palette_check', None))", source)


if __name__ == '__main__':
    unittest.main()
