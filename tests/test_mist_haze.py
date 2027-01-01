# SPDX-License-Identifier: GPL-3.0-only
"""The mist statics of tombs and caves drawn as haze (MIST-STATIC-WHITE-SCREEN-79).

Before, a mist static was an upright screen of white squares: its plume's frame, a cover dithered with a 4 x 4 ordered
matrix, drawn in the particles' full-bright colour, as bright in a dark tomb as in a lit room and far away as near.
tests/aga_mist_haze_test.c draws mist statics through the engine's own aw_efx_world.c, aw_efx_rules.c, aw_efx_draw.c and
r_light.c, in a CHIM room as the game ships it (no light grid, no lightmaps, a light level a placement), and prints what a
frame shows; the numbers are judged here. The cost is held against the same scenes measured on the engine before the
change (BEFORE), and every other design pixel for pixel against it (CONTROLS)."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga'))) / 'src'
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]

# the scenes on the engine of v0.0.79-dev2: (pixels visited, pixels written) a frame
BEFORE = {'near256': (4537, 2087), 'mid256': (1749, 819), 'far256': (198, 87), 'near512': (3725, 1769),
          'far512': (363, 201), 'lit256': (4537, 2089), 'lit512': (3725, 1777), 'huge256': (3040, 1724)}
# and the designs that are no haze: 360 frames of 320 x 152 pixels each as a checksum, and the pixels they changed
CONTROLS = {('mist', 0): ('96b34a71', 319762), ('water spray', 0): ('0932da9f', 128663),
            ('water spray', 1): ('0e0b6cc1', 36155), ('steam', 0): ('8ec91545', 135555),
            ('smoke', 0): ('90ced5c7', 191572), ('bubbles', 0): ('9dc48e2f', 7074), ('sparkle', 0): ('0a6d9d71', 33457)}


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class MistHazeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as scratch:
            executable = Path(scratch) / 'mist-haze'
            command = ['cc', '-std=gnu89', '-ffp-contract=off', '-fsanitize=address,undefined,float-cast-overflow',
                       '-fno-sanitize=alignment', '-fno-sanitize-recover=all', '-ffunction-sections', '-fdata-sections',
                       '-Wl,--gc-sections', '-I' + str(SOURCE), str(ROOT / 'tests/aga_mist_haze_test.c'),
                       *[str(SOURCE / name) for name in ('aw_efx_world.c', 'aw_efx_rules.c', 'aw_efx_draw.c', 'r_light.c',
                                                         'mathlib.c', 'aw_format.c')], '-lm', '-o', str(executable)]
            built = subprocess.run(command, capture_output=True, text=True)
            if built.returncode:
                raise AssertionError(built.stdout + built.stderr)
            ran = subprocess.run([str(executable)], capture_output=True, text=True)
        if ran.returncode or 'mist haze: measured' not in ran.stdout:
            raise AssertionError(ran.stdout + ran.stderr)
        cls.scenes, cls.controls = {}, {}
        for line in ran.stdout.splitlines():
            numbers = {k: float(v) for k, v in re.findall(r'(\w+)=(-?[\d.]+)', line)}
            control = re.fullmatch(r'control (.+) (\d+) ([0-9a-f]{8}) (\d+)', line)
            if control:
                cls.controls[(control[1], int(control[2]))] = (control[3], int(control[4]))
            elif numbers:
                cls.scenes[line.split(' ', 1)[0]] = numbers

    def test_every_mist_static_is_still_drawn(self):
        # PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72: they drew nothing before v0.0.72
        for name in BEFORE:
            with self.subTest(name):
                self.assertGreater(self.scenes[name]['written'], 0)
                self.assertGreater(self.scenes[name]['mean'], self.scenes[name]['back'] + 10)    # seen over its floor
                self.assertLess(self.scenes[name]['first'], 40)        # once its colour is built, 16 searches a frame

    def test_dim_in_a_dark_room_and_lighter_in_a_lit_one(self):
        for name in ('near256', 'mid256', 'far256', 'near512', 'far512', 'huge256'):
            with self.subTest(name):
                self.assertLess(self.scenes[name]['high'], 50)         # of the texture's 198
        for name, dark in (('lit256', 'near256'), ('lit512', 'near512')):
            with self.subTest(name):
                self.assertGreater(self.scenes[name]['mean'], 3 * self.scenes[dark]['mean'])
                self.assertLess(self.scenes[name]['high'], 198)        # the floor shows through

    def test_the_light_is_the_places_own(self):
        # two in one room, one in its dark end and one in its lit end: by their placements' levels in a CHIM room, by
        # the light grid at their places in a compiled one
        for room in ('places', 'grid'):
            with self.subTest(room):
                self.assertGreater(self.scenes[room]['dark'], 12)
                self.assertLess(self.scenes[room]['dark'], 50)
                self.assertGreater(self.scenes[room]['lit'], 2.5 * self.scenes[room]['dark'])
        # a level is looked up once, not every frame (the room's placements are searched for it)
        self.assertEqual(self.scenes['places']['lookups'], 0)

    def test_a_few_dots_without_a_checker(self):
        for name in BEFORE:
            with self.subTest(name):
                self.assertLess(self.scenes[name]['share'], 0.2)
                self.assertLess(self.scenes[name]['diagonal'], 0.3)    # a checker's pixel has its diagonal neighbour
                self.assertLess(self.scenes[name]['blocks'], 0.05)     # no squares of a texel's size
                self.assertGreater(self.scenes[name]['stays'], 0.9)    # they stand still from frame to frame

    def test_thinner_with_distance(self):
        # the mid distance draws every pixel of the budget, the far one too: the same plume, its dots fewer
        self.assertLess(self.scenes['far256']['share'], 0.65 * self.scenes['mid256']['share'])
        self.assertLess(self.scenes['far512']['share'], 0.8 * self.scenes['near512']['share'])

    def test_it_fades_out_at_its_edges(self):
        for name in ('near256', 'mid256', 'near512', 'lit256', 'lit512'):
            with self.subTest(name):
                self.assertLess(self.scenes[name]['outer'], 0.15 * self.scenes[name]['inner'])

    def test_it_costs_half_the_pixels_at_most(self):
        for name, (visited, written) in BEFORE.items():
            with self.subTest(name):
                # a run of two pixels a line may be cut at the plume's side: a little past the half
                self.assertLessEqual(self.scenes[name]['visited'], visited * 0.52 + 1)
                self.assertLess(self.scenes[name]['written'], written / 2)

    def test_a_nearer_wall_hides_it(self):
        self.assertEqual(self.scenes['wall256']['written'], 0)

    def test_every_other_design_pixel_for_pixel(self):
        self.assertEqual(self.controls, CONTROLS)


class MistHazeWiringTests(unittest.TestCase):
    def test_the_mist_variants_are_the_two_statics(self):
        # the engine draws every variant of the mist as haze (aw_efx_rules.c AW_EfxHazes): a new one is decided here
        from effect_kinds import VARIANTS
        self.assertEqual([v[:3] for v in VARIANTS if v[0] == 'mist'],
                         [('mist', 1, 'f/furn_mist256.nif'), ('mist', 2, 'f/furn_mist512.nif')])

    def test_demowind_draws_no_haze(self):
        demo = (ROOT / 'engine/aga/src/aw_demowind.c').read_text(encoding='latin-1')
        self.assertIn('AW_EfxDesignOfKind(', demo)                     # the kinds' own designs, variant 0
        self.assertNotIn('AW_EfxHaze', demo)


if __name__ == '__main__':
    unittest.main()
