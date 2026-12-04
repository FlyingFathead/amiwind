# SPDX-License-Identifier: GPL-3.0-only
"""OIL-POOL-SURFACE-LOOK-72, OIL-POOL-SURFACE-STATIC-72 (v0.0.72): Sotha Sil's hot oil pools drawn from their own
drifting layers (tools/oil_surface.py, id1/world/oil.awo, engine aw_oil.c): the table against the engine's reader, the
layers the original shows, their axes on the room face and their motion from the controller keys, their light, the
engine's compose against the builder's Python twin natively, the image step's table from the installed room maps,
and the wiring (the setting and its default, the catalogue, the drawing hook, the image step). The pool before this
was one baked texture that never changed: Surface fails on it. The real mesh and rooms are checked by
`tools/oil_surface.py measure` on the game data and a built image."""
import json
import math
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
for _p in (ROOT / 'tools', ROOT / 'src'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import oil_surface as O  # noqa: E402

GREY = bytes(v for i in range(256) for v in (i, i, i))
DOME = 'Sotha Sil, Dome of Udok'
AMBI = {'ambient': [100, 20, 80], 'sunlight': [30, 20, 20], 'fog': [40, 20, 20], 'fog_density': 1.0}
IDENTITY = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
# the pool mesh's corners (x, y, z, u, v) as act_hot_oil_512.nif lays them: the crust and the covered oil layer with
# u = (x + 256) / 256, v = -y / 256; the shown oil layer turned half a turn, u = (256 - x) / 256, v = y / 256
CRUST = [(-256, -256, 0, 0, 1), (256, -256, 0, 2, 1), (256, 256, 0, 2, -1), (-256, 256, 0, 0, -1)]
COVERED = [(x, y, -2, u, v) for x, y, _, u, v in CRUST]
OIL = [(-256, -256, -1, 2, -1), (256, -256, -1, 0, -1), (256, 256, -1, 0, 1), (-256, 256, -1, 2, 1)]


def code(name):
    return (SRC / name).read_text(encoding='utf-8')


def line_keys(end, slope):
    """Quadratic keys from 0 to END over 48 s whose tangents are the slope: a straight line (as the mesh's)."""
    return [(0.0, 0.0, slope, slope), (48.0, end, slope, slope)]


def textures():
    import numpy as np
    rng = np.random.default_rng(72)
    oil = np.zeros((256, 256, 4), np.uint8)
    oil[:, :, :3] = rng.integers(20, 235, (256, 256, 3))
    oil[:, :, 3] = 136                                         # the oil's flat alpha: an opaque layer ignores it
    crust = np.zeros((256, 256, 4), np.uint8)
    crust[:, :, :3] = rng.integers(20, 235, (256, 256, 3))
    y, x = np.mgrid[0:256, 0:256]
    crust[:, :, 3] = np.where((x // 32 + y // 32) % 2, 255, 0)  # plates and holes
    return oil, crust


def layer(shape, points, blend, emissive, u, v, rgba):
    return {'shape': shape, 'texture': shape + '.dds', 'blend': blend, 'emissive': emissive,
            'ambient': (1.0, 1.0, 1.0), 'diffuse': (1.0, 1.0, 1.0), 'u': u, 'v': v, 'tiling': [[], []],
            'start': 0.0, 'stop': 48.0, 'z': float(points[0][2]), 'height': 0.0, 'points': [list(p) for p in points],
            'rgba': rgba}


def pools():
    """The hot oil pool as oil_pools gives it: the covered oil layer, the shown oil layer drifting diagonally two
    widths a loop, the crust one height a loop; one unturned reference in the Dome of Udok."""
    oil, crust = textures()
    layers = [layer('Tri Magma', COVERED, None, (1.0, 1.0, 1.0), [], line_keys(2.0, 2.0), oil),
              layer('Tri Magma01', OIL, None, (1.0, 1.0, 1.0), line_keys(-2.0, -2.0), line_keys(-2.0, -2.0), oil),
              layer('Tri act_hot_oil_512', CRUST, O.BLEND_OVER, (0.0, 0.0, 0.0), [], line_keys(1.0, 1.0), crust)]
    return {'model': 'i/act_hot_oil_512.nif', 'layers': layers,
            'references': [{'cell': DOME, 'number': 1, 'rotation': IDENTITY, 'scale': 1.0}],
            'cells': {DOME: 1}, 'light': {DOME: AMBI}, 'exterior': 0}


def cube():
    """A palette of 6 x 6 x 6 colours and greys (index 255 and the sky bank are ordinary colours in it)."""
    out = [(r * 51, g * 51, b * 51) for r in range(6) for g in range(6) for b in range(6)]
    out += [(i * 6, i * 6, i * 6) for i in range(256 - len(out))]
    return bytes(v for rgb in out for v in rgb)


class TableLayout(unittest.TestCase):
    def test_the_head_is_the_engines(self):
        self.assertEqual(O.HEAD.size, 20)
        header = code('aw_oil.h')
        for name, value in (('HEAD', O.HEAD.size), ('SIZE', O.SIZE), ('LAYERS', O.LAYERS_MAX),
                            ('TEXTURES', O.TEXTURES_MAX), ('STEPS', O.STEPS_MAX), ('CLEAR', O.CLEAR)):
            self.assertIn('#define AW_OIL_%s\t%d' % (name, value), header)
        self.assertIn('#define AW_OIL_MAGIC\t"%s"' % O.MAGIC.decode('ascii'), header)
        self.assertIn('#define OIL_PATH\t"%s"' % O.OIL_TABLE, code('aw_oil.c'))

    def test_the_largest_table_fits_the_engines_buffer(self):
        biggest = O.table_bytes(list(range(O.TEXTURES_MAX)), [(bytes(4096), [(0, 0)] * O.STEPS_MAX)] * O.LAYERS_MAX,
                                O.STEPS_MAX, 48000)
        self.assertEqual(len(biggest), O.HEAD.size + 4 * O.TEXTURES_MAX +
                         O.LAYERS_MAX * (O.SIZE * O.SIZE + 2 * O.STEPS_MAX))
        self.assertIn('#define AW_OIL_BYTES\t(AW_OIL_HEAD + 4 * AW_OIL_TEXTURES + AW_OIL_LAYERS * (AW_OIL_SIZE * '
                      'AW_OIL_SIZE + 2 * AW_OIL_STEPS))', code('aw_oil.h'))
        back = O.read_table(biggest)
        self.assertEqual((back['steps'], len(back['layers']), len(back['hashes'])), (256, 2, 16))


class Layers(unittest.TestCase):
    def test_the_shown_layers_are_the_top_opaque_one_and_the_blended_over_it(self):
        shown, covered = O.visible_layers(pools()['layers'])
        self.assertEqual([l['shape'] for l in shown], ['Tri Magma01', 'Tri act_hot_oil_512'])
        self.assertEqual([l['shape'] for l in covered], ['Tri Magma'])

    def test_what_the_engine_cannot_compose_is_refused(self):
        added = pools()['layers']
        added[2] = dict(added[2], blend=(6, 0))                      # additive: not over
        with self.assertRaisesRegex(ValueError, 'not source alpha over'):
            O.visible_layers(added)
        three = pools()['layers'] + [dict(pools()['layers'][2], shape='more', z=1.0)]
        with self.assertRaisesRegex(ValueError, 'layers shown'):
            O.visible_layers(three)
        tilted = pools()['layers']
        tilted[1] = dict(tilted[1], height=40.0)
        with self.assertRaisesRegex(ValueError, 'not flat'):
            O.visible_layers(tilted)
        with self.assertRaisesRegex(ValueError, 'no opaque layer'):
            O.visible_layers([pools()['layers'][2]])

    def test_the_axes_on_the_room_face(self):
        self.assertEqual(O.texel_axes(CRUST), [[1, 0], [0, 1]])
        self.assertEqual(O.texel_axes(OIL), [[-1, 0], [0, -1]])
        from prepare_scenery import reference_rotation
        turned = O.texel_axes(OIL, reference_rotation({'rotation_radians': [0.0, 0.0, math.pi / 2]}))
        self.assertEqual((turned[0][0], turned[1][1]), (0, 0))       # a quarter turn swaps the axes
        self.assertEqual(sorted(abs(v) for row in turned for v in row), [0, 0, 1, 1])
        stretched = [(x, y, z, (x + 256) / 512, v) for x, y, z, _, v in CRUST]   # one texture over 512 units
        with self.assertRaisesRegex(ValueError, 'one texel a Quake unit'):
            O.texel_axes(stretched)

    def test_the_motion_is_the_keys_in_texels(self):
        shown, _ = O.visible_layers(pools()['layers'])
        self.assertEqual(O.loop_steps(shown, 48.0), 128)                         # the oil: a texel a step
        oil = O.motion(shown[0], [[-1, 0], [0, -1]], 48.0, 128)
        self.assertEqual(oil, [((-k) % 64, k % 64) for k in range(128)])
        crust = O.motion(shown[1], [[1, 0], [0, 1]], 48.0, 128)
        self.assertEqual(crust, [(0, ((k + 1) // 2) % 64) for k in range(128)])  # a texel every second step

    def test_the_light_the_original_gives_each_layer(self):
        from interior_lighting import INTERIOR_SUN_DIRECTION
        shown, _ = O.visible_layers(pools()['layers'])
        light = O.room_light(AMBI)
        self.assertEqual(O.layer_light(shown[0], light), [1.0, 1.0, 1.0])       # self-lit: its own colour
        c = float(INTERIOR_SUN_DIRECTION[2])
        expected = [(a + s * c) / 255 for a, s in zip(AMBI['ambient'], AMBI['sunlight'])]
        for got, want in zip(O.layer_light(shown[1], light), expected):
            self.assertAlmostEqual(got, want)
        self.assertAlmostEqual(c, 0.5254, places=3)                                # OpenMW's interior sun

    def test_an_upper_layer_shows_by_its_alpha_and_never_names_a_reserved_index(self):
        import numpy as np
        from sky_palette_overlay import BANK
        _, crust = textures()
        exclude = (O.CLEAR,) + tuple(sorted(BANK))
        texels, report = O.layer_texels(crust, [[1, 0], [0, 1]], [1, 1, 1], False, cube(), exclude)
        block = np.frombuffer(texels, np.uint8).reshape(64, 64)
        y, x = np.mgrid[0:64, 0:64]
        self.assertTrue(((block == O.CLEAR) == ((x // 8 + y // 8) % 2 == 0)).all())  # holes clear, plates shown
        self.assertFalse(set(block[block != O.CLEAR].tolist()) & set(BANK))
        self.assertAlmostEqual(report['shown_share'], 0.5)
        bottom, _ = O.layer_texels(crust, [[-1, 0], [0, -1]], [1, 1, 1], True, cube(), exclude)
        self.assertNotIn(O.CLEAR, bottom)


NATIVE = r'''
#include <stdio.h>
#include <stdlib.h>
#include "aw_oil.h"
static unsigned char raw[AW_OIL_BYTES + 16], out[AW_OIL_SIZE*AW_OIL_SIZE];
int main(int argc, char **argv) {
    FILE *f = fopen(argv[1], "rb"); size_t n; aw_oil_t o; int i, k;
    if (!f) return 2;
    n = fread(raw, 1, sizeof(raw), f); fclose(f);
    printf("parse %d\n", AW_OilParse(raw, (unsigned long)n, &o));
    for (i = 2; i < argc; i++) {
        unsigned long t = strtoul(argv[i], NULL, 10);
        int s = AW_OilStep(&o, t);
        AW_OilCompose(&o, s, out);
        printf("t %lu step %d ", t, s);
        for (k = 0; k < AW_OIL_SIZE*AW_OIL_SIZE; k++) printf("%02x", out[k]);
        printf(" find %d %d\n", AW_OilFind(&o, o.hash[0]), AW_OilFind(&o, 7UL));
    }
    return 0;
}
'''


@unittest.skipUnless(shutil.which('cc'), 'no C compiler')
class NativeCompose(unittest.TestCase):
    """The engine's AW_OilCompose (aw_oil_rules.c) against the builder's compose on a made-up table."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix='aw-oil-'))
        (cls.tmp / 't.c').write_text(NATIVE, encoding='utf-8')
        built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-Wshadow', '-fsanitize=undefined,address',
                                '-I', str(SRC), str(cls.tmp / 't.c'), str(SRC / 'aw_oil_rules.c'), '-o',
                                str(cls.tmp / 't')], capture_output=True, text=True)
        assert built.returncode == 0, built.stdout + built.stderr
        rng = random.Random(72)
        bottom = bytes(rng.randrange(255) for _ in range(4096))
        upper = bytes(O.CLEAR if rng.random() < 0.4 else rng.randrange(255) for _ in range(4096))
        motion = [[(rng.randrange(64), rng.randrange(64)) for _ in range(128)] for _ in range(2)]
        cls.raw = O.table_bytes([0x9E63E68B, 0x1234], [(bottom, motion[0]), (upper, motion[1])], 128, 48000)
        (cls.tmp / 'o.awo').write_bytes(cls.raw)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_native(self, *args, table='o.awo'):
        return subprocess.run([str(self.tmp / 't'), str(self.tmp / table)] + [str(a) for a in args],
                              capture_output=True, text=True, check=True).stdout.splitlines()

    def test_the_engine_composes_what_the_builder_composes(self):
        table = O.read_table(self.raw)
        times = (0, 1, 374, 375, 376, 12000, 47999, 48000, 123456789, 4000000000)
        lines = self.run_native(*times)
        self.assertEqual(lines[0], 'parse 1')
        for t, line in zip(times, lines[1:]):
            step = O.step_at(table, t)
            self.assertEqual(line, 't %d step %d %s find 1 0' % (t, step, O.compose(table, step).hex()))

    def test_a_short_or_wrong_table_is_refused(self):
        def refused(name, data):
            (self.tmp / name).write_bytes(bytes(data))
            self.assertEqual(self.run_native(table=name)[0], 'parse 0', name)
        refused('short.awo', self.raw[:-1])
        bad = bytearray(self.raw)
        bad[O.HEAD.size + 8 + 4096] = 64                                # an offset past the texture
        refused('motion.awo', bad)
        hole = bytearray(self.raw)
        hole[O.HEAD.size + 8 + 5] = O.CLEAR                             # a clear texel in the bottom layer
        refused('hole.awo', hole)
        magic = bytearray(self.raw)
        magic[0:4] = b'AWC1'
        refused('magic.awo', magic)


def room_map(mip0):
    """A brush image whose texture lump holds one 64 x 64 "*lava" miptex with mip 0 MIP0 (the rest empty)."""
    from chim import format as F
    mt = struct.pack('<16sII4I', b'*lava', 64, 64, 40, 40 + 4096, 40 + 5120, 40 + 5376) + mip0 + bytes(1024 + 256 + 64)
    lump = struct.pack('<ii', 1, 8) + mt
    head = bytearray(struct.pack('<i', F.BSPVERSION))
    for k in range(15):
        head += struct.pack('<ii', F.BSP_HEADER, len(lump) if k == 2 else 0)
    return bytes(head) + lump


class Surface(unittest.TestCase):
    """The pool before was one baked texture drawn by Quake's warp: the same picture whatever the time."""

    def test_the_pool_moves_and_its_layers_drift_at_their_own_speeds(self):
        raw, report = O.make_table(pools(), cube(), [0x9E63E68B])
        table = O.read_table(raw)
        self.assertEqual(table['steps'], 128)
        self.assertEqual(table['period_ms'], 48000)
        oil, crust = table['layers']
        self.assertEqual(oil['motion'][16], (48, 16))                    # a texel a step on both axes: diagonal
        self.assertEqual(crust['motion'][16], (0, 8))                    # one texel every second step: along one axis
        blocks = {O.compose(table, s) for s in range(table['steps'])}
        self.assertGreater(len(blocks), 120)                             # a still picture gives one
        self.assertEqual(O.compose(table, 0), O.compose(table, O.step_at(table, 48000)))   # and it loops
        self.assertEqual(report['covered_layers'], ['Tri Magma'])
        self.assertEqual(report['light']['cell'], DOME)

    def test_the_image_writes_the_table_from_the_installed_room_maps(self):
        from ghostfence_effects import fnv1a
        tmp = Path(tempfile.mkdtemp(prefix='aw-oil-image-'))
        try:
            id1, rooms = tmp / 'id1', tmp / 'rooms'
            (id1 / 'maps').mkdir(parents=True)
            (id1 / 'gfx').mkdir()
            rooms.mkdir()
            (id1 / 'gfx' / 'palette.lmp').write_bytes(cube())
            mip0 = bytes(random.Random(5).randrange(255) for _ in range(4096))
            (id1 / 'maps' / 'rdome.chim').write_bytes(room_map(mip0))
            (rooms / 'chim-rooms-receipt.json').write_text(json.dumps(
                {'rooms': [{'cell': DOME, 'room': 'rdome'}, {'cell': 'Elsewhere', 'room': 'relse'}]}))
            cells = ('i/act_hot_oil_512.nif', [], {DOME: 19, 'Sotha Sil, Central Gearworks': 1}, {}, 0)
            with mock.patch.object(O, 'oil_cells', return_value=cells), \
                    mock.patch.object(O, 'oil_pools', return_value=pools()):
                receipt = O.write(SimpleNamespace(data_files='data', chim_interiors=rooms), id1, tmp)
            table = O.read_table((id1 / O.OIL_TABLE).read_bytes())
            self.assertEqual(table['hashes'], [fnv1a(mip0)])
            self.assertEqual(receipt['rooms'][0]['note'], 'no CHIM room of this image')      # Central Gearworks
            self.assertEqual(receipt['rooms'][1]['fnv'], '%08x' % fnv1a(mip0))
            self.assertTrue((tmp / O.RECEIPT).is_file())
            # without the game data: no table, the receipt says so
            (tmp / 'bare').mkdir()
            receipt = O.write(SimpleNamespace(data_files=None), tmp / 'bare', tmp / 'bare')
            self.assertNotIn('table', receipt)
            self.assertFalse((tmp / 'bare' / 'world').exists())
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class EarlyCheck(unittest.TestCase):
    """The image step's table is tried in a build's first minute on the game data (tools/build_preflight.py)."""

    def test_it_is_registered_for_the_first_minute(self):
        import build_preflight
        self.assertIn(('hot-oil-layers', 'inputs', 'oil_surface:early_layers'), build_preflight.EARLY_CHECKS)

    def test_a_mesh_the_engine_cannot_compose_stops_the_build_early(self):
        context = SimpleNamespace(data_files='data')
        with mock.patch.object(O, 'oil_pools', return_value=pools()):
            self.assertEqual(O.early_layers(context), [])
        added = pools()
        added['layers'][2] = dict(added['layers'][2], blend=(6, 0))
        with mock.patch.object(O, 'oil_pools', return_value=added):
            problems = O.early_layers(context)
        self.assertEqual(len(problems), 1)
        self.assertIn('not source alpha over', problems[0])
        self.assertIn('the image step would stop on it', problems[0])
        with mock.patch.object(O, 'oil_pools', return_value=None):
            self.assertEqual(O.early_layers(context), [])                   # no oil pool in the selected masters
        self.assertEqual(O.early_layers(SimpleNamespace(data_files=None)), [])


class Wiring(unittest.TestCase):
    def test_the_engine_draws_the_oil_from_its_block_through_the_warp(self):
        """The oil's composed block goes through Quake's turbulent warp (r_turb_sintable, as Quake II's flowing warp
        surfaces slide and ripple at once); only the curtain's block takes the still table."""
        edge = code('d_edge.c')
        self.assertIn('unsigned char *(*aw_oil_block) (texture_t *tx);', edge)
        curtain = edge.index('own = aw_curtain_block ? aw_curtain_block (pface->texinfo->texture) : NULL;')
        still = edge.index('still = own != NULL;')                                  # set by the curtain alone
        oil = edge.index('if (!own && aw_oil_block)\n\t\t\t\t\town = aw_oil_block (pface->texinfo->texture);')
        self.assertLess(curtain, still)
        self.assertLess(still, oil)
        self.assertLess(oil, edge.index('cacheblock = (pixel_t *)own;'))
        self.assertLess(edge.index('if (still)\n\t\t\t\t{'), edge.index('r_turb_sintable = stillturbtable;'))
        self.assertNotIn('if (own)\n\t\t\t\t{', edge)               # the oil's block never takes the still table
        engine = code('aw_oil.c')
        self.assertIn('static cvar_t aw_oil = {"aw_oil", "1"};', engine)               # on, not saved
        self.assertIn('aw_oil_block = oil_block;', engine)
        self.assertNotIn('tx->offsets[0]) =', engine)                                  # never writes a texture
        self.assertIn('AW_OilInit();', code('aw_atmos.c'))
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_oil_rules.c aw_oil.c', makefile)

    def test_the_setting_its_stated_default_and_the_catalogue(self):
        stated = dict(l.split() for l in O.CONFIG_LINES.decode('ascii').splitlines() if not l.startswith('//'))
        engine = next(l for l in code('aw_oil.c').splitlines() if 'static cvar_t aw_oil' in l)
        self.assertEqual(stated, {'aw_oil': engine.split('"')[3]})
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('VIDEO|oil|aw_oil|', catalogue)
        tmp = Path(tempfile.mkdtemp(prefix='aw-oil-cfg-'))
        try:
            (tmp / 'default-game.cfg').write_bytes(b'aw_curtain 0')
            self.assertEqual(O.write_setting(tmp), 'aw_oil 1')
            self.assertEqual((tmp / 'default-game.cfg').read_bytes(), b'aw_curtain 0\n' + O.CONFIG_LINES)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_the_image_step_writes_the_setting_and_then_the_table(self):
        aga = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        setting = aga.index("    write_oil_setting(boot/'id1')\n")
        self.assertLess(aga.index("    write_ghostfence(args,boot/'id1',out)\n"), setting)
        self.assertLess(setting, aga.index('def finalize_image(args):'))
        installed = aga.index('interiors=install_chim_interiors(args.chim_interiors,boot/\'id1\',jobs=jobs)')
        self.assertLess(aga.index('    check_boot_cfgs(boot/\'id1\')'), installed)
        self.assertLess(installed, aga.index("    write_oil(args,boot/'id1',out)\n"))
        import finalize_checks
        self.assertEqual(finalize_checks.CHECKS['write_oil']['early'], 'hot-oil-layers')
        files = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('tools/oil_surface.py', 'tests/test_oil_surface.py', 'engine/aga/src/aw_oil.c',
                     'engine/aga/src/aw_oil.h', 'engine/aga/src/aw_oil_rules.c'):
            self.assertIn(name, files)


if __name__ == '__main__':
    unittest.main()
