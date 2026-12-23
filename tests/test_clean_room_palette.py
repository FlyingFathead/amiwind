# SPDX-License-Identifier: GPL-3.0-only
"""The clean-room scene palette (tools/clean_room_palette.py, PALETTE-CLEAN-ROOM-OPTION-76): a formula of whole
numbers that gives the same 768 bytes everywhere, reads only the project's two ramp files, and keeps the layout the
builder and the engine read (the ramps, the fog grey, the cream, black)."""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import clean_room_palette as crp  # noqa: E402

# The SHA-256 of the 768 bytes. A change of the formula or of a ramp file changes it: change this line in the same
# commit, with the reason (every clean-room build's scene stage and the stages after it rebuild).
PINNED = '25974c038ab417d1de5824f1f32263899e8c3efe520b45e36806b06f68eef3de'
STANDARD = {'argparse', 'hashlib', 'json', 'pathlib', 'sys', 'tempfile', 'time'}


def rgb_rows(raw):
    return [tuple(raw[i * 3:i * 3 + 3]) for i in range(256)]


class Formula(unittest.TestCase):
    def test_the_bytes_are_pinned(self):
        raw = crp.palette()
        self.assertEqual(len(raw), 768)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), PINNED)

    def test_the_same_bytes_in_a_fresh_interpreter(self):
        code = ('import sys,hashlib; sys.path.insert(0, %r); import clean_room_palette as c; '
                'print(hashlib.sha256(c.palette()).hexdigest())' % str(ROOT / 'tools'))
        for seed in ('0', '12345'):
            out = subprocess.run([sys.executable, '-B', '-c', code], capture_output=True, text=True, check=True,
                                 env=dict(os.environ, PYTHONHASHSEED=seed)).stdout.strip()
            self.assertEqual(out, PINNED, seed)

    def test_whole_numbers_and_the_standard_library_only(self):
        tree = ast.parse((ROOT / 'tools' / 'clean_room_palette.py').read_text(encoding='utf-8'))
        top = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                top |= {a.name.split('.')[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                top.add(node.module.split('.')[0])
        self.assertEqual(top - STANDARD, set())
        formula = ('rdiv', 'hsv_rgb', 'ramp_steps', 'ramp_colours', 'ramp_entries', 'layout', 'entries', 'to_bytes',
                   'palette')
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in formula:
                for inner in ast.walk(node):
                    self.assertNotIsInstance(inner, (ast.Import, ast.ImportFrom), node.name)
                    if isinstance(inner, ast.Constant):
                        self.assertNotIsInstance(inner.value, float, node.name)
                    self.assertNotIsInstance(inner, ast.Div, '%s: a true division' % node.name)

    def test_hsv_rgb(self):
        self.assertEqual(crp.hsv_rgb(0, 1000, 255), (255, 0, 0))
        self.assertEqual(crp.hsv_rgb(60, 1000, 255), (255, 255, 0))
        self.assertEqual(crp.hsv_rgb(120, 1000, 255), (0, 255, 0))
        self.assertEqual(crp.hsv_rgb(240, 1000, 255), (0, 0, 255))
        self.assertEqual(crp.hsv_rgb(360, 1000, 255), (255, 0, 0))
        self.assertEqual(crp.hsv_rgb(30, 1000, 255), (255, 128, 0))
        self.assertEqual(crp.hsv_rgb(200, 0, 77), (77, 77, 77))
        with self.assertRaises(ValueError):
            crp.hsv_rgb(0, 1001, 10)

    def test_ramp_steps_run_from_the_dark_end_to_the_light_end(self):
        self.assertEqual(crp.ramp_steps(3, (0, 0, 10), (20, 100, 30)), [(0, 0, 10), (10, 50, 20), (20, 100, 30)])
        for name, steps, dark, light in crp.RAMPS:
            self.assertGreaterEqual(steps, 2, name)
            for end in (dark, light):
                self.assertTrue(0 <= end[0] and 0 <= end[1] <= 1000 and 0 <= end[2] <= 255, name)
            self.assertLess(dark[2], light[2], name)
        self.assertEqual(sum(steps for _, steps, _, _ in crp.RAMPS), 192)


class Layout(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = crp.palette()
        cls.rows = rgb_rows(cls.raw)

    def test_fog_grey_cream_and_black_as_the_scene_stage_writes_them(self):
        import numpy as np
        import prepare_quake
        samples = np.array([[6 * i, 5 * i, 3 * i] for i in range(40)], np.uint8)
        sampled = prepare_quake.scene_palette(samples, None, ramp=[])
        self.assertEqual(bytes(self.raw[672:]), bytes(sampled[-96:]))      # what follows the sampled colours
        self.assertEqual(self.rows[224:254], [(102, 119, 136)] * 30)
        self.assertEqual(self.rows[254], (238, 221, 170))
        self.assertEqual(self.rows[255], (0, 0, 0))

    def test_every_ramp_entry_kept_at_its_index(self):
        import palette_sets
        import prepare_quake
        for ramp in prepare_quake.palette_ramps():
            for row in ramp['entries']:
                self.assertEqual(self.rows[row['index']], tuple(row['rgb']), row['index'])
        for entry in palette_sets.load():
            for rel in entry['ramps']:
                self.assertEqual(palette_sets.missing_ramp_entries(self.raw, palette_sets.ramp_entries(rel)), [], rel)

    def test_the_interface_bank_can_be_written(self):
        import ui_palette
        source = getattr(ui_palette, 'RESERVED', range(225, 254))
        self.assertEqual({self.rows[i] for i in source}, {self.rows[224]})

    def test_no_black_among_the_scene_colours(self):
        self.assertNotIn((0, 0, 0), self.rows[:224])

    def test_made_entries_are_apart(self):
        kept = crp.ramp_entries()
        others = list(range(225)) + [254]
        for index in range(224):
            if index in kept:
                continue
            nearest = min(sum((a - b) ** 2 for a, b in zip(self.rows[index], self.rows[j])) ** .5
                          for j in others if j != index)
            self.assertGreaterEqual(nearest, 5, (index, self.rows[index]))

    def test_the_sky_takes_the_palette_matched_route(self):
        # not the measured palette: the image step converts the sky by colour (no sky bank), and CHIM, which banks
        # only a bank-safe palette, leaves its textures as they are
        import sky_palette_overlay
        self.assertFalse(sky_palette_overlay.approved(self.raw))
        self.assertFalse(sky_palette_overlay.bank_safe(list(self.raw)))


class ReadsNothingOfTheGame(unittest.TestCase):
    def test_only_the_ramp_files_are_read(self):
        read = []
        original = Path.read_text

        def recording(path, *args, **kwargs):
            read.append(Path(path).resolve())
            return original(path, *args, **kwargs)
        with mock.patch.object(Path, 'read_text', recording), mock.patch('builtins.open', side_effect=AssertionError):
            crp.palette()
        self.assertEqual(sorted(read), sorted(p.resolve() for p in crp.RAMP_FILES))

    def test_the_ramp_files_are_the_projects_own(self):
        for path in crp.RAMP_FILES:
            self.assertEqual(path.resolve().parent, (ROOT / 'config').resolve())

    def test_ramp_files_checked(self):
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / 'ramp.json'
            bad.write_text(json.dumps({'schema': 1, 'entries': [{'index': 224, 'rgb': [1, 2, 3]}]}))
            with self.assertRaises(ValueError):
                crp.ramp_entries((bad,))
            twice = Path(folder) / 'twice.json'
            twice.write_text(json.dumps({'schema': 1, 'entries': [{'index': 7, 'rgb': [1, 2, 3]}]}))
            with self.assertRaises(ValueError):
                crp.ramp_entries((twice, twice))


class Commands(unittest.TestCase):
    def test_write(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / 'scene.lmp'
            with mock.patch('sys.stdout'):
                self.assertEqual(crp.main(['write', str(out)]), 0)
            self.assertEqual(out.read_bytes(), crp.palette())

    def test_scene_takes_the_arguments_of_the_scene_stage(self):
        # the builder hands tools/clean_room_palette.py scene the scene stage's own arguments, --palette left out
        text = (ROOT / 'tools' / 'prepare_quake.py').read_text(encoding='utf-8')
        main = text[text.index("if __name__=='__main__':"):]
        stage = set(__import__('re').findall(r"add_argument\('(--[a-z-]+)'", main)) - {'--palette'}
        given = []

        def prepare(workspace, scene, out, jobs, font, palette_path):
            given.append((workspace, scene, out, jobs, font, Path(palette_path).read_bytes()))
            out.mkdir()
            return {'palette_source': {'kind': 'explicit RGB palette', 'bytes': 768, 'sha256': 'x'}}
        with tempfile.TemporaryDirectory() as folder, mock.patch('prepare_quake.prepare', prepare), \
                mock.patch('sys.stdout'):
            out = Path(folder) / 'alias-scene'
            argv = ['--workspace', '/w', '--scene', '/s', '--out', str(out), '--jobs', '3', '--fallback-font', '/f.ttf']
            self.assertEqual({a for a in argv if a.startswith('--')} - {'--jobs'}, stage - {'--jobs'})
            crp.main(['scene', *argv])
            report = json.loads((out / 'scene-report.json').read_text())
        self.assertEqual(given, [(Path('/w'), Path('/s'), out, 3, Path('/f.ttf'), crp.palette())])
        self.assertIn('clean-room', report['palette_source']['formula'])


if __name__ == '__main__':
    unittest.main()
