# SPDX-License-Identifier: GPL-2.0-or-later
"""SURFACE-CACHE-CHAIN-BROKEN-79: nothing of a model is drawn past the picture, whatever its box says.

tests/aga_model_in_picture_test.c draws random people and things in random views, pictures and settings through the real
model drawer (the cull, the kept poses, both point paths, the clipper, both ways of drawing a triangle) into a picture that
lies inside guard bands: every point handed to the triangle drawer has to lie inside the picture, and every byte outside
it has to stay as it was. The people's motions, heads moved off their necks and grids that hold only a part of their
poses are random; their tables and models are written by the builder's own code. No game data.

The engine before the repair fails both tests of the drawing (AMIWIND_RUNTIME_SOURCE names another engine folder)."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga'))) / 'src'
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import creature_tables as T  # noqa: E402
import skeletal_actor as S  # noqa: E402
import test_pose_grid as grid  # noqa: E402

DRAWER = ('r_alias.c', 'aw_skel.c', 'r_aclip.c', 'd_polyse.c', 'mathlib.c')
PEOPLE = 16
COUNTS = (r'seed \d+: (?P<views>\d+) views, \d+ not drawn, \d+ drawn \((?P<unclipped>\d+) unclipped, \d+ clipped\), box said inside '
          r'(?P<inside>\d+), undone by the points (?P<undone>\d+) \((?P<after_box>\d+) after the box\), forced \d+, first person '
          r'(?P<hands>\d+), switches (?P<switches>\d+), speaking (?P<speaking>\d+), kept poses (?P<hits>\d+) hit (?P<made>\d+) made .*'
          r'OUTSIDE: (?P<points>\d+) points in (?P<draws>\d+) draws .*, (?P<written>\d+) places written')


def moves(rng, wild):
    """frame -> the turns and moves of test_pose_grid.write_table, random within WILD (0 a standing body, 1 anything)"""
    def at(frame):
        out = {name: (rng.normal(size=3), float(rng.uniform(-90, 90) * wild)) for name in grid.BONES if rng.random() < .25}
        if rng.random() < wild:
            out['bip01'] = (rng.normal(size=3), float(rng.uniform(-180, 180) * wild))
        out['root'] = tuple(float(v) for v in rng.uniform(-45, 45, 3) * wild)
        if rng.random() < .6 * wild:
            out['at'] = {'bip01 head': tuple(float(v) for v in rng.uniform(-40, 40, 3) * wild)}
        return out
    return at


def people(folder):
    """FOLDER/<n>.own, .base and .block: a model of test_pose_grid.Posed with motions of its own; every third one on a grid
    that holds only a part of its own frames"""
    kept = grid.own_moves, grid.base_moves, S.ground_grid
    try:
        for i in range(PEOPLE):
            rng = np.random.default_rng([79, i])
            grid.own_moves = moves(rng, float(rng.choice([0, .1, .3, .6])))
            grid.base_moves = moves(rng, float(rng.choice([.3, .7, 1.0])))

            def short(lo, hi, *rest):
                lo, hi = np.array(lo, float), np.array(hi, float)
                if i % 3 == 0:
                    span = hi - lo
                    lo, hi = lo + span * rng.uniform(0, .3, 3), hi - span * rng.uniform(0, .3, 3)
                return kept[2](lo, hi, *rest)
            S.ground_grid = short
            one = grid.Posed()
            (folder / ('%d.own' % i)).write_bytes(T.to_appended(one.own_bytes, T.HUMANOID_TABLE))
            (folder / ('%d.base' % i)).write_bytes(one.base_bytes)
            (folder / ('%d.block' % i)).write_bytes(one.block)
    finally:
        grid.own_moves, grid.base_moves, S.ground_grid = kept


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class ModelInPicture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        cls.dir = Path(cls.scratch.name)
        people(cls.dir)

    def draw(self, name, seed, views, *flags):
        exe = self.dir / name
        built = subprocess.run(
            ['cc', '-std=gnu89', '-O1', *flags, '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
             '-Wl,--wrap=D_PolysetDraw', '-Wl,--wrap=D_PolysetDrawFinalVerts', '-I' + str(SRC),
             str(ROOT / 'tests/aga_model_in_picture_test.c'), *(str(SRC / n) for n in DRAWER), '-lm', '-o', str(exe)],
            capture_output=True, text=True)
        self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
        run = subprocess.run([str(exe), str(seed), str(views), str(self.dir), str(PEOPLE)], capture_output=True, text=True,
                             env=dict(os.environ, ASAN_OPTIONS='detect_leaks=0'))
        self.assertEqual(run.returncode, 0, run.stdout[-4000:] + run.stderr[-3000:])
        return {k: int(v) for k, v in re.search(COUNTS, run.stdout).groupdict().items()}

    def test_no_point_and_no_byte_past_the_picture(self):
        got = self.draw('bands', 1, 40000)
        self.assertEqual((got['points'], got['written']), (0, 0))
        # the views are the ones the rule is for: boxes that were wrong, kept poses, switches, mouths, the held models
        for key, least in (('unclipped', 4000), ('after_box', 50), ('undone', 1000), ('hits', 5000), ('made', 5000),
                           ('switches', 500), ('speaking', 2000), ('hands', 2000)):
            self.assertGreater(got[key], least, (key, got))

    def test_the_picture_alone_in_memory_under_the_address_checks(self):
        """no band: the first byte past the picture and the depths stops the run, a read as well as a write"""
        self.draw('alone', 2, 8000, '-DEXACT', '-fsanitize=address')


if __name__ == '__main__':
    unittest.main()
