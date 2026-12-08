# SPDX-License-Identifier: GPL-3.0-only
"""EFFECT-ACTIVATORS-DRAWN-72 (v0.0.72): the original's effect activators, one effect per kind (waterfall mist, water
spray, steam, smoke, bubbles; engine aw_efx.h, tools/effect_kinds.py). Here: the two files (world/efx.dat, the designs;
world/efx.spr, their frames) against the engine's reader and the image's palette overlay, the designs made from
made-up particle systems (the plume baked, the puffs the smoke's very frames, the bubbles), the image step writing them,
DemoWind's effects 10 to 14 running the game's own code, and the smoke keeping its puffs. The rules and the drawing are
native-tested in tests/aga_efx_test.c (run here); the real models are measured by `tools/effect_kinds.py measure` on the
game data (private) and the designs written by the image step itself."""
import json
import math
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
for _p in (ROOT / 'tools', ROOT / 'src', ROOT / 'tests'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import effect_kinds as E  # noqa: E402

UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
GREY = bytes(v for i in range(256) for v in (i, i, i))


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


def body(name, head):
    text = code(name)
    start = text.index(head)
    depth, i = 0, text.index('{', start)
    while True:
        if text[i] == '{':
            depth += 1
        elif text[i] == '}':
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1


def made_up(kind, look, frame0, count, frames):
    return {'kind': kind, 'look': look, 'frame0': frame0, 'frame_count': frames, 'fps': 5 if look == 'plume' else 0,
            'count': count, 'rgb': [200, 210, 220], 'additive': False, 'width': 342.4, 'height': 223.0 if look == 'plume'
            else 0.0, 'centre': [-12.2, -8.0, 25.4], 'rise': 234.0, 'life': 1.1333, 'grow': 0.0 if look != 'rising'
            else 6.667, 'direction': (0.07, 0.10, 0.99), 'rate': 2.3}


def five():
    """The five kinds' designs and frames as the builder lays them out (frames in design order)."""
    designs, frames = [], []
    for kind, look, sizes in (('mist', 'plume', [(45, 29)] * 4), ('spray', 'plume', [(29, 53)] * 4),
                              ('steam', 'puffs', [(32, 32)] * 4), ('smoke', 'puffs', [(32, 32)] * 4),
                              ('bubbles', 'rising', [(8, 8)])):
        designs.append(made_up(kind, look, len(frames), {'plume': 1, 'puffs': 3, 'rising': 10}[look], len(sizes)))
        for k, (w, h) in enumerate(sizes):
            frames.append((w, h, bytes((len(frames) * 7 + k + i) % 255 for i in range(w * h))))
    return designs, frames


def pulsing(at_z, **more):
    """A made-up system as ghostfence_effects.particle_systems gives it: at rest at model z AT_Z, the sparkle's numbers
    (75 births a second, life 3.333 s, size 15, grow 0.333 s, fade 0.667 s)."""
    import numpy as np
    emitter = np.eye(4)
    emitter[3, 2] = at_z
    system = {'speed': 0.0, 'speed_random': 0.0, 'vertical': (0.0, 0.0), 'horizontal': (0.0, 0.0), 'size': 15.0,
              'rate': 75.0, 'lifetime': 3.333, 'lifetime_random': 0.0, 'box': (0.0, 0.0, 0.0), 'emitter': emitter,
              'particles': emitter.copy(), 'winds': [], 'point_forces': 1, 'grow': 0.333, 'fade': 0.667,
              'colours': None, 'texture': 'tx_flare', 'additive': True}
    system.update(more)
    return system


class CycleTests(unittest.TestCase):
    """The sparkle's cycle bake (FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72): births only in the emit window, the point
    gravities' pull, the frames as moments of one cycle. The steady snapshot (bake_plume) leaves all of it out: a
    system at rest stays at its emitter there."""

    def test_births_only_in_the_emit_window(self):
        import random
        extra = {'cycle': (0.0, 3.333), 'emit': (0.0, 1.667), 'points': []}
        paths = E.cycle_paths(pulsing(-64.0), extra, random.Random(1))
        self.assertEqual(len(paths), 125)                                  # 75 a second for 1.667 s: the 125 particles
        self.assertTrue(all(0.0 <= birth < 1.667 for birth, _, _ in paths))

    def test_a_point_gravity_pulls_at_one_rate_whatever_the_distance(self):
        import random
        from ghostfence_effects import snapshot
        # at rest at z -64; the point 64 below in the particles node's frame (model z -128); 450 x 1.6 = 720 a second
        extra = {'cycle': (0.0, 3.333), 'emit': (0.0, 1.0 / 75), 'points': [(450.0, (0.0, 0.0, -64.0))]}
        (_, _, path), = E.cycle_paths(pulsing(-64.0), extra, random.Random(1))
        n = 15                                                             # a quarter second at 60 a second
        self.assertAlmostEqual(float(path[n][2]), -64.0 - 720.0 * E.CYCLE_STEP ** 2 * n * (n + 1) / 2, places=3)
        # through the point and as far past it, then back: the stream between the emitter and the point
        zs = [float(p[2]) for p in path]
        self.assertLess(min(zs), -180.0)
        self.assertGreater(min(zs), -200.0)
        self.assertLess(max(zs), -62.0)                                    # never above its emitter (the step's error)
        # the steady snapshot has no such pull: every particle at its emitter
        self.assertTrue(all(abs(float(p[2]) + 64.0) < 1e-6 for p, _, _ in snapshot(pulsing(-64.0), random.Random(2))))

    def test_the_frames_are_moments_of_one_cycle(self):
        # 6 births a second, not the sparkle's 75: a column with no spread across it saturates every texel of every
        # frame at 75 (the frames all alike), so the moments could not be told apart
        upper = pulsing(-64.0, rate=6.0)
        lower = pulsing(-128.0, rate=6.0)
        extras = [{'cycle': (0.0, 3.333), 'emit': (0.0, 1.667), 'points': [(450.0, (0.0, 0.0, -64.0))]},
                  {'cycle': (0.0, 3.333), 'emit': (0.0, 1.667), 'points': [(450.0, (0.0, 0.0, 64.0))]}]
        b = E.bake_cycle([upper, lower], extras, [None, None], GREY, 6, 10, 3.333)
        self.assertEqual(len(b['frames']), 10)
        self.assertEqual(len({(w, h) for w, h, _ in b['frames']}), 1)
        w, h, _ = b['frames'][0]
        self.assertGreater(h, w)                                           # a column between the two emitters
        self.assertTrue(all(v > 0 for v in b['visible']))
        self.assertNotEqual(b['frames'][0][2], b['frames'][5][2])          # the cycle moves
        self.assertLess(b['centre'][2], -40.0)
        self.assertGreater(b['centre'][2], -160.0)
        self.assertEqual(b['period'], 3.333)


class Layout(unittest.TestCase):
    def test_the_files_are_the_engines(self):
        header = code('aw_efx.h')
        for name, value in (('AW_EFX_HEAD', E.AWX_HEAD.size), ('AW_EFX_DESIGN', E.AWX_DESIGN.size),
                            ('AW_EFX_IDSP_HEAD', E.IDSP_HEAD.size), ('AW_EFX_IDSP_FRAME', E.IDSP_FRAME.size),
                            ('AW_EFX_VERSION', E.AWX_VERSION), ('AW_EFX_DESIGNS_MAX', E.AWX_DESIGNS_MAX),
                            ('AW_EFX_FRAMES_MAX', E.AWX_FRAMES_MAX), ('AW_EFX_SIDE_MAX', E.AWX_SIDE_MAX),
                            ('AW_EFX_BYTES_MAX', E.AWX_BYTES_MAX), ('AW_EFX_KINDS', len(E.KINDS))):
            self.assertRegex(header, r'#define %s %d\b' % (name, value))
        self.assertEqual((E.AWX_HEAD.size, E.AWX_DESIGN.size, E.IDSP_HEAD.size, E.IDSP_FRAME.size), (16, 32, 36, 20))
        self.assertIn('#define AW_EFX_MAGIC "%s"' % E.AWX_MAGIC.decode('ascii'), header)
        self.assertIn('#define AW_EFX_PATH "%s"' % E.EFX_TABLE, header)
        self.assertIn('#define AW_EFX_FRAMES_PATH "%s"' % E.EFX_SPRITE, header)
        for kind, value in E.KINDS.items():
            self.assertRegex(header, r'#define AW_EFX_%s %d\b' % ({'spray': 'SPRAY'}.get(kind, kind.upper()), value))
        for look, value in E.LOOKS.items():
            self.assertRegex(header, r'#define AW_EFX_%s %d\b' % (look.upper(), value))
        self.assertIn('#define AW_EFX_PUFF_GROW 1.5f', header)                  # the smoke's growth
        # the reader's field offsets: centre 14, rise 20, life 22, grow 24, direction 26, rate 30
        for fmt, at in (('<10B2H', 14), ('<10B2H3h', 20), ('<10B2H3hH', 22), ('<10B2H3h2H', 24), ('<10B2H3h3H', 26),
                        ('<10B2H3h3H3bB', 30)):
            self.assertEqual(struct.calcsize(fmt), at)
        rules = code('aw_efx_rules.c')
        for line in ('d->centre[0]=(float)les16(r+14);', 'd->rise=(float)le16(r+20);', 'd->life=le16(r+22)/1000.0f;',
                     'd->grow=le16(r+24)/1000.0f;', 'd->dir[0]=(signed char)r[26]/127.0f;', 'd->rate=le16(r+30)/10.0f;',
                     'if(le32(raw+12)!=spr_size)', 'memcmp(spr,"IDSP",4)'):
            self.assertIn(line, rules)
        # AWX1, never AWE1: that is the active-effect icons' (gfx/effects.awe) and the inventory's own section
        self.assertNotEqual(E.AWX_MAGIC, b'AWE1')

    def test_the_designs_and_frames_round_trip(self):
        designs, frames = five()
        self.assertEqual(E.check_table(designs, frames), [])
        table, sprite = E.efx_bytes(designs, frames)
        self.assertEqual(len(table), E.AWX_HEAD.size + 5 * E.AWX_DESIGN.size)
        self.assertEqual(struct.unpack_from('<I', table, 12)[0], len(sprite))
        back, got = E.read_efx_table(table, sprite)
        self.assertEqual(got, frames)
        self.assertEqual([d['kind'] for d in back], [1, 2, 3, 4, 5])
        self.assertEqual([d['look'] for d in back], [1, 1, 2, 2, 3])
        self.assertEqual([d['frame0'] for d in back], [0, 4, 8, 12, 16])
        self.assertEqual([d['count'] for d in back], [1, 1, 3, 3, 10])
        self.assertEqual((back[0]['width'], back[0]['height'], back[0]['cx'], back[0]['cz']), (342, 223, -12, 25))
        self.assertEqual((back[2]['rise'], back[2]['life_ms'], back[4]['grow_ms'], back[2]['rate10']), (234, 1133, 6667, 23))
        self.assertEqual((back[2]['dx'], back[2]['dy'], back[2]['dz']), (9, 13, 126))
        self.assertLess(len(table) + len(sprite), E.AWX_BYTES_MAX)
        with self.assertRaises(ValueError):
            E.read_efx_table(table, sprite + b'\0')

    def test_past_the_engines_limits_is_refused(self):
        designs, frames = five()
        self.assertEqual(len(frames), 17)
        self.assertIn('129 frames', '; '.join(E.check_table(designs, frames + [(1, 1, b'\0')] * 112)))
        self.assertIn('a frame of 129 x 4', '; '.join(E.check_table(designs, frames + [(129, 4, bytes(516))])))
        self.assertIn('a frame of 4 x 4 (15 bytes)', '; '.join(E.check_table(designs, [(4, 4, bytes(15))])))
        big = [(128, 128, bytes(128 * 128))] * 4
        self.assertIn('past the budget of 65536', '; '.join(E.check_table(designs, big)))
        self.assertIn('0 designs', '; '.join(E.check_table([], frames)))

    def test_the_palette_overlay_knows_both_files_without_a_new_format(self):
        # a new format in the overlay re-keys the CHIM world (BUILD-CHIM-KEY-SKY-OVERLAY-TABLE-59): the designs are a
        # known opaque extension, the frames a sprite whose pixels it keeps off the sky bank
        from sky_palette_overlay import spans, unknown_formats
        self.assertEqual(unknown_formats([E.EFX_TABLE, E.EFX_SPRITE]), [])
        designs, frames = five()
        table, sprite = E.efx_bytes(designs, frames)
        parts, reason = spans(sprite, E.EFX_SPRITE)
        self.assertEqual(reason, 'indexed pixels')
        self.assertEqual(sum(size for _, size in parts), sum(w * h for w, h, _ in frames))
        self.assertEqual(spans(table, E.EFX_TABLE)[0], [])
        overlay = (ROOT / 'tools' / 'sky_palette_overlay.py').read_text(encoding='utf-8')
        self.assertNotIn('efx', overlay)


class Designs(unittest.TestCase):
    def test_a_plume_bakes_from_every_system_of_its_model(self):
        from test_ghostfence_effects import disc, system
        from ghostfence_effects import GLOW_FRAMES, GLOW_SPRITE_SIZE
        b = E.bake_plume([system(additive=False), system()], [disc(), disc()], GREY, 1)
        again = E.bake_plume([system(additive=False), system()], [disc(), disc()], GREY, 1)
        self.assertEqual(b['frames'], again['frames'])                     # the same build, the same frames
        self.assertEqual(len(b['frames']), GLOW_FRAMES)
        for w, h, pixels in b['frames']:
            self.assertLessEqual(max(w, h), GLOW_SPRITE_SIZE)
            self.assertEqual(len(pixels), w * h)
        self.assertTrue(all(v > 0 for v in b['visible']))
        self.assertEqual(b['particles'], 60)                               # both systems' particles in one picture
        self.assertTrue(b['width'] > 0 and b['height'] > 0)
        self.assertTrue(all(math.isfinite(v) for v in b['centre']))
        self.assertGreater(b['centre'][0], 0)                              # thrown along +X

    def test_the_puffs_are_the_smokes_own_frames(self):
        # the steam and the smoke use the smoke's method: the very frames tools/particle_emitters.py smoke_sprite makes,
        # from the kind's own particle texture
        from test_ghostfence_effects import system
        frames = [(4, 4, bytes(range(16 * k, 16 * k + 16))) for k in range(4)]
        raw = struct.pack('<4siifiiifi', b'IDSP', 1, 2, 2.0, 4, 4, 4, 0.0, 0)
        for w, h, px in frames:
            raw += struct.pack('<5i', 0, -2, 2, w, h) + px
        s = dict(system(), texture='tx_made_up_steam', speed=200.0, lifetime=1.25)
        with mock.patch('ghostfence_effects.particle_systems', return_value=[s]), \
                mock.patch('particle_emitters.texture_colour', return_value=(90, 91, 92)), \
                mock.patch('particle_emitters.smoke_sprite', return_value=raw) as smoke:
            d, got = E.design('steam', 'x/made_up_steam.nif', 'puffs', b'nif', None, {}, Path('data'), GREY)
        self.assertEqual(smoke.call_args.kwargs['texture'], 'tx_made_up_steam')
        self.assertEqual(got, frames)
        self.assertEqual((d['count'], d['width'], d['rise'], d['life']), (E.PUFFS, 20.0, 250.0, 1.25))
        self.assertEqual(d['rgb'], [90, 91, 92])
        self.assertEqual(E.PUFFS, 3)                                       # aw_atmos.c SMOKE_PUFFS
        self.assertIn('#define SMOKE_PUFFS %d' % E.PUFFS, (SRC / 'aw_atmos.c').read_text(encoding='utf-8'))

    def test_the_bubbles_live_and_grow_as_the_originals(self):
        from test_ghostfence_effects import system
        s = dict(system(), rate=2.3, lifetime=4.333, lifetime_random=0.0, grow=6.667, size=5.0, speed=30.0)
        frame = (E.RISING_SIDE, E.RISING_SIDE, bytes(64))
        with mock.patch('ghostfence_effects.particle_systems', return_value=[s]), \
                mock.patch('particle_emitters.texture_colour', return_value=(10, 20, 30)), \
                mock.patch.object(E, 'rising_frame', return_value=frame):
            d, got = E.design('bubbles', 'f/made_up_bubbles.nif', 'rising', b'nif', None, {}, Path('data'), GREY)
        self.assertEqual(got, [frame])
        self.assertEqual(d['count'], 10)                                   # birth rate x life
        self.assertEqual((d['grow'], d['width']), (6.667, 5.0))
        self.assertEqual(E.live_count({'rate': 30.0, 'lifetime': 1.0, 'lifetime_random': 0.0}), 30)

    def test_no_particle_system_no_design(self):
        with mock.patch('ghostfence_effects.particle_systems', return_value=[]):
            self.assertIsNone(E.design('mist', 'x/none.nif', 'plume', b'nif', None, {}, Path('data'), GREY))

    def test_the_kinds_and_their_models(self):
        self.assertEqual(E.kind_of('ex_waterfall_mist_01', []), 'mist')
        self.assertEqual(E.kind_of('active_bubbles00', []), 'bubbles')
        self.assertEqual(E.kind_of('ex_mh_pav_water_spray', []), 'spray')
        self.assertEqual(E.kind_of('ex_volcano_steam', []), 'steam')
        self.assertEqual(E.kind_of('chimney_smoke02', []), 'smoke')
        self.assertEqual([k for k, _, _ in E.DESIGNS], list(E.KINDS))      # one design a kind, in the kinds' order
        self.assertEqual({look for _, _, look in E.DESIGNS}, set(E.LOOKS))
        self.assertTrue(E.MEASURED.search('ex_mh_pav_water_spray') and E.MEASURED.search('chimney_smoke02'))
        import numpy as np
        up = {'vertical': (0.0, 0.0), 'horizontal': (0.0, 0.0), 'emitter': np.eye(4)}
        self.assertEqual(E.emitter_direction(up), (0.0, 0.0, 1.0))

    def test_the_sparkle_is_a_plume_chosen_by_its_model(self):
        # FIRST-KILL-DEATH-SPARKLES-NOT-PLAYED-72: 'dagoth ur death sparkles' names no effect; its model does
        self.assertIsNone(E.kind_of('dagoth ur death sparkles', [{'texture': 'tx_alpha_heart00'}]))
        self.assertEqual(E.kind_of('dagoth ur death sparkles', [], 'i\\active_dag_port10.NIF'), 'sparkle')
        self.assertEqual(E.KINDS['sparkle'], 6)
        frames, fps, side = E.CYCLES['sparkle']
        self.assertAlmostEqual(frames / fps, 3.333, places=2)       # the systems' controller cycle, 0 to 3.333 s
        self.assertLessEqual(frames * side * side, 16000)           # at most 16 KB of the table's resident 64 KB

    def test_without_game_data_only_the_receipt_is_written(self):
        tmp = Path(tempfile.mkdtemp(prefix='aw-effect-kinds-'))
        try:
            (tmp / 'id1').mkdir()
            receipt = E.write(SimpleNamespace(data_files=None), tmp / 'id1', tmp)
            self.assertEqual(receipt, {'format': 'AmiWind effect kinds 1'})
            self.assertFalse((tmp / 'id1' / 'world').exists())
            self.assertEqual(json.loads((tmp / E.RECEIPT).read_text(encoding='utf-8')), receipt)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


def made_with_variants(extra):
    """five() as made pairs (design, frames), then EXTRA [(kind, variant, look, frames)] as variants."""
    designs, frames = five()
    made = [(dict(d), frames[d['frame0']:d['frame0'] + d['frame_count']]) for d in designs]
    for kind, variant, look, fr in extra:
        made.append((dict(made_up(kind, look, 0, 3 if look == 'puffs' else 1, len(fr)), variant=variant, width=45.0,
                          rise=75.0), fr))
    return made


class Variants(unittest.TestCase):
    """PARTICLE-STATICS-LIGHTS-NOT-DRAWN-72 (v0.0.72): the particles of models the rooms keep as models (statics, lights,
    scenery activators) are VARIANTS of a kind, designs of their own after the kinds' own ones. A table with them leaves
    every byte of the kinds' own designs and frames as before, so the rows without a variant, the outdoor places and
    DemoWind draw exactly what they drew. Fails on the old builder: no variants, no lay_out, the byte unread."""

    def test_the_kinds_own_designs_and_frames_keep_their_bytes(self):
        designs, frames = five()
        before_table, before_sprite = E.efx_bytes(designs, frames)     # the layout before v0.0.72's variants
        plume = [(40, 20, bytes((3 * i) % 255 for i in range(800)))]
        steam = frames[8:12]                                              # the steam's own frames: shared, not copied
        made = made_with_variants([('mist', 1, 'plume', plume), ('steam', 1, 'puffs', steam),
                                   ('steam', 2, 'puffs', steam)])
        own, _ = E.lay_out(made[:5])
        self.assertEqual(E.efx_bytes(own, frames), (before_table, before_sprite))
        laid, all_frames = E.lay_out(made)
        self.assertEqual(E.check_table(laid, all_frames), [])
        table, sprite = E.efx_bytes(laid, all_frames)
        rows = E.AWX_HEAD.size + 5 * E.AWX_DESIGN.size
        self.assertEqual(table[E.AWX_HEAD.size:rows], before_table[E.AWX_HEAD.size:])
        self.assertEqual(sprite[E.IDSP_HEAD.size:len(before_sprite)], before_sprite[E.IDSP_HEAD.size:])
        self.assertEqual(len(all_frames), len(frames) + 1)                # the steam variants added no frame
        back, got = E.read_efx_table(table, sprite)
        self.assertEqual(got[:len(frames)], frames)
        self.assertEqual([d['variant'] for d in back], [0, 0, 0, 0, 0, 1, 1, 2])
        self.assertEqual([d['frame0'] for d in back], [0, 4, 8, 12, 16, 17, 8, 8])
        self.assertEqual(back[6]['frames'], 4)
        # two kinds' own designs whose frames are alike keep a copy each, as before (only a variant shares)
        alike = [(d, steam if d['kind'] in ('steam', 'smoke') else fr) for d, fr in made[:5]]
        laid, fr = E.lay_out(alike)
        self.assertEqual([d['frame0'] for d in laid], [0, 4, 8, 12, 16])
        self.assertEqual(len(fr), 17)

    def test_the_variants_are_the_rooms_and_one_a_kind_and_number(self):
        from chim import room_effects as R
        self.assertEqual(E.all_designs()[:len(E.DESIGNS)], [(k, 0, m, look) for k, m, look in E.DESIGNS])
        self.assertEqual(E.all_designs()[len(E.DESIGNS):], list(E.VARIANTS))
        keys = [(kind, variant) for kind, variant, _, _ in E.VARIANTS]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(1 <= v <= 255 and kind in E.KINDS for kind, v in keys))
        for kind, variant, model, look in E.VARIANTS:
            self.assertEqual(E.MODEL_VARIANTS[model], (kind, variant))     # its own model draws it
            self.assertEqual(E.MODEL_KINDS[model], kind)
            # a plume is one row at its placement in a room, the puffs one an emitter: the look follows the kind
            self.assertEqual(look == 'plume', kind in R.PLUMES, model)
            self.assertIn(look, E.LOOKS)
        self.assertTrue(set(E.MODEL_VARIANTS.values()) <= set(keys))
        self.assertEqual(len(E.all_designs()), 15)
        self.assertLessEqual(len(E.all_designs()), E.AWX_DESIGNS_MAX)
        for model, (kind, _) in E.MODEL_VARIANTS.items():
            self.assertEqual(E.kind_of('no effect named', [], model), kind)

    def test_a_variant_twice_or_past_a_byte_is_refused(self):
        made = made_with_variants([('mist', 1, 'plume', [(4, 4, bytes(16))]), ('mist', 1, 'plume', [(4, 4, bytes(16))])])
        laid, frames = E.lay_out(made)
        self.assertIn('two mist designs of variant 1', '; '.join(E.design_problems(laid)))
        self.assertEqual(E.check_table(laid, frames), [])                  # the engine takes it: the builder refuses
        laid[6]['variant'] = 256
        self.assertIn('a mist design of variant 256', '; '.join(E.design_problems(laid)))
        designs, frames = five()
        self.assertEqual(E.design_problems(designs), [])
        designs[1] = dict(designs[1], kind='mist')                         # two kinds' own designs of one kind
        self.assertIn('two mist designs of variant 0', '; '.join(E.design_problems(designs)))
        self.assertEqual(E.check_table(designs, frames), [])

    def test_the_engine_draws_a_row_with_its_variants_design(self):
        self.assertIn('d->variant=r[29];', body('aw_efx_rules.c', 'int AW_EfxParse('))
        self.assertIn('t->design[i].kind==kind && t->design[i].variant==variant',
                      body('aw_efx_rules.c', 'int AW_EfxDesignOf('))
        self.assertIn('return AW_EfxDesignOf(t,kind,0);', body('aw_efx_rules.c', 'int AW_EfxDesignOfKind('))
        frame = body('aw_efx_world.c', 'static void efx_frame(void)')
        self.assertIn('AW_EfxDesignOf(efx_table,r->kind,r->variant)', frame)
        self.assertNotIn('AW_EfxDesignOfKind', frame)
        rows = body('aw_efx_world.c', 'static void efx_room_rows(model_t *world)')
        self.assertIn('"%f %f %f %f %f"', rows)                            # a fifth number: the variant, when written
        self.assertIn('r.variant=efx_variant(n,v);', rows)
        self.assertIn('return n>=5 && v>=1 && v<256?(int)v:0;', body('aw_efx_world.c', 'static int efx_variant('))
        self.assertIn('r.variant=row[19];', code('aw_efx_world.c'))
        # DemoWind draws the kinds' own designs: variant 0, as before
        demo = code('aw_demowind.c')
        self.assertIn('AW_EfxDesignOfKind', demo)
        self.assertNotIn('AW_EfxDesignOf(', demo)


def acti(model):
    return {'type': 'ACTI', 'model': model}


def placed(number, ident, x, y, z=0.0, rz=0.0, scale=1.0, **more):
    return dict({'number': number, 'id': ident, 'position': [x, y, z], 'rotation_radians': [0.0, 0.0, rz],
                 'scale': scale}, **more)


class Places(unittest.TestCase):
    """The placements outdoors (step 3): world/efxplace.dat, the waterfalls' mist and the Mournhold pavilion's spray."""

    def test_the_place_table_is_the_engines(self):
        world = code('aw_efx_world.c')
        self.assertIn('#define EFX_PLACES "%s"' % E.EFX_PLACES, world)
        self.assertIn('#define EFX_PLACE_MAGIC "%s"' % E.PLACE_MAGIC.decode('ascii'), world)
        self.assertRegex(world, r'#define EFX_PLACE_ROW %d\b' % E.PLACE_ROW.size)
        self.assertRegex(world, r'#define EFX_PLACE_ROWS_MAX %d\b' % E.PLACE_ROWS_MAX)
        self.assertIn('#define EFX_CELL %.1f' % E.CELL, world)
        self.assertEqual(E.PLACE_ROW.size, 26)
        # the reader's offsets: the cell 0 and 2, the position 4, kind 16, cos and sin 17 and 18, scale 20, reference 22
        for fmt, at in (('<hh', 4), ('<hh3f', 16), ('<hh3fB', 17), ('<hh3fBbb', 19), ('<hh3fBbbB', 20),
                        ('<hh3fBbbBH', 22)):
            self.assertEqual(struct.calcsize(fmt), at)
        for line in ('rx=efx_le16s(row);ry=efx_le16s(row+2);', 'r.origin[k]=efx_lef(row+4+4*k);',
                     'r.kind=row[16];r.c=(signed char)row[17]/127.0f;r.s=(signed char)row[18]/127.0f;',
                     'r.scale=(float)(row[20]|(row[21]<<8))/1000.0f;r.reference=efx_le32(row+22);'):
            self.assertIn(line, world)
        # the rooms' bound and the census's reader of the same file
        from chim import room_effects
        import world_parity
        self.assertRegex(world, r'#define EFX_ROWS %d\b' % room_effects.ROOM_ROWS_MAX)
        self.assertEqual((world_parity.EFX_PLACES, world_parity.PLACE_ROW.format), (E.EFX_PLACES, E.PLACE_ROW.format))
        rows = [(0, -1, 10.0, -20.5, 30.0, 1, 127, 0, 0, 1000, 5), (3, 2, 1.0, 2.0, 3.0, 2, 0, -127, 0, 2500, 1 << 22 | 7)]
        raw = E.place_table(rows)
        self.assertEqual(len(raw), 8 + 2 * 26)
        back = E.read_place_table(raw)
        self.assertEqual([(r['cx'], r['cy'], r['x'], r['y'], r['kind'], r['cos'], r['sin'], r['scale'], r['reference'])
                          for r in back], [(0, -1, 10.0, -20.5, 1, 127, 0, 1000, 5),
                                           (3, 2, 1.0, 2.0, 2, 0, -127, 2500, 1 << 22 | 7)])
        with self.assertRaises(ValueError):
            E.read_place_table(raw + b'\0')
        with self.assertRaises(ValueError):
            E.read_place_table(b'AWXQ' + raw[4:])
        # a .dat: the image's palette overlay passes it by (no new format, no re-key of the CHIM world)
        from sky_palette_overlay import unknown_formats
        self.assertEqual(unknown_formats([E.EFX_PLACES]), [])

    def test_the_placements_outdoors(self):
        # a plume kind's particle-only activator outdoors (its turn and scale), and one of a district the build presents
        # as exterior cells at its moved place; a drawn model (the sheet), another kind (steam keeps the smoke table),
        # a static, a deleted one, a room's and a placement read twice are no rows
        objects = {'ex_waterfall_mist_01': acti('x\\ex_waterfall_mist_01.nif'),
                   'ex_mh_pav_water_spray': acti('x\\ex_mh_pav_water_spray.nif'),
                   'ex_vivec_waterfall_01': acti('x\\ex_vivec_waterfall_01.nif'),
                   'volcano_steam': acti('x\\ex_volcano_steam.nif'),
                   'ex_rock': {'type': 'STAT', 'model': 'x\\rock.nif'}}
        cells = [
            ('Morrowind.esm', {'flags': 0, 'name': '', 'refs': [
                placed(1, 'ex_waterfall_mist_01', 100.0, -50.0, 10.0, rz=math.pi / 2, scale=1.5),
                placed(2, 'ex_vivec_waterfall_01', 0.0, 0.0), placed(3, 'volcano_steam', 0.0, 0.0),
                placed(4, 'ex_rock', 0.0, 0.0), placed(5, 'ex_waterfall_mist_01', 0.0, 0.0, deleted=True),
                placed(6, 'ex_waterfall_mist_01', 9000.0, 20000.0)]}),
            ('Morrowind.esm', {'flags': 0, 'name': '', 'refs': [placed(1, 'ex_waterfall_mist_01', 5.0, 5.0)]}),
            ('Tribunal.esm', {'flags': 1, 'name': 'Mournhold, Plaza Brindisi Dorom', 'refs': [
                placed(7, 'ex_mh_pav_water_spray', 10.0, 20.0, 5.0)]}),
            ('Tribunal.esm', {'flags': 1, 'name': 'Mournhold, Royal Palace', 'refs': [
                placed(8, 'ex_waterfall_mist_01', 0.0, 0.0)]})]
        markers = mock.Mock()
        markers.raw.side_effect = lambda model: model.encode('ascii')
        with mock.patch.object(E, 'EditorMarkers', return_value=markers), \
                mock.patch.object(E, 'read_masters', return_value=(None, objects, None, None, cells)), \
                mock.patch.object(E, 'drawn_triangles', side_effect=lambda raw, N: (200 if b'vivec' in raw else 0, [])), \
                mock.patch('ghostfence_effects.particle_systems', return_value=[{'texture': 'tx_mist.dds'}]), \
                mock.patch('prepare_scenery.nif_reader', return_value=None), \
                mock.patch('world_barriers.master_lists', return_value={}):
            rows, report = E.place_rows(Path('data'), {'mournhold, plaza brindisi dorom': {'offset': (16384.0, -8192.0)}})
        self.assertEqual(rows, [(0, -1, 100.0, -50.0, 10.0, 1, 0, -127, 0, 1500, 1),
                                (1, 2, 9000.0, 20000.0, 0.0, 1, 127, 0, 0, 1000, 6),
                                (2, -1, 16394.0, -8172.0, 5.0, 2, 127, 0, 0, 1000, 1 << 22 | 7)])
        self.assertEqual((report['rows'], report['by_kind'], report['presented'], report['cells']),
                         (3, {'mist': 2, 'spray': 1}, 1, 3))
        self.assertEqual(report['skipped'], [{'id': 'ex_waterfall_mist_01', 'master': 'Morrowind.esm', 'number': 1,
                                              'why': 'its reference twice'}])

    def test_the_image_step_states_the_settings(self):
        # default-game.cfg gets the settings' lines (the effects on by default), the engine's own defaults the same
        tmp = Path(tempfile.mkdtemp(prefix='aw-effect-places-'))
        try:
            (tmp / 'id1').mkdir()
            (tmp / 'id1' / 'default-game.cfg').write_bytes(b'aw_atmos 2')
            receipt = E.write(SimpleNamespace(data_files=None), tmp / 'id1', tmp)
            self.assertEqual(receipt['config'], list(E.EFX_CONFIG))
            self.assertEqual((tmp / 'id1' / 'default-game.cfg').read_bytes(),
                             b'aw_atmos 2\n' + ''.join(line + '\n' for line in E.EFX_CONFIG).encode('ascii'))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        world = code('aw_efx_world.c')
        for line in E.EFX_CONFIG:
            name, value = line.split()
            self.assertIn('static cvar_t %s={"%s","%s"};' % (name, name, value), world)
        self.assertIn('aw_efx 1', E.EFX_CONFIG)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class Native(unittest.TestCase):
    def test_the_rules_and_the_drawing(self):
        import test_aga_native_source as native
        native.NativeSourceTests().compile_run('aga_efx_test.c', [SRC / 'aw_efx_rules.c', SRC / 'aw_efx_draw.c'],
                                               cflags=UBSAN)


class Wiring(unittest.TestCase):
    def test_the_image_step_writes_them_after_the_ghostfence(self):
        aga = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        self.assertLess(aga.index("    write_ghostfence(args,boot/'id1',out)"),
                        aga.index("    write_effects(args,boot/'id1',out)"))
        self.assertIn('    import effect_kinds\n    return effect_kinds.write(args, id1, out)', aga)

    def test_the_smoke_keeps_its_puffs(self):
        # the same puffs as before (tests/aga_efx_test.c compares them with the formula this loop had, bit for bit):
        # the same age, frame, growth, rise and size; since v0.0.72 (SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72) drawn as the
        # effect kinds' sprites, see-through in the row's colour, instead of opaque temporary sprite entities
        draw = body('aw_atmos.c', 'static void smoke_draw(void)')
        self.assertIn('t=AW_EfxPuffAge(realtime,s->life,p,SMOKE_PUFFS,best[j]);', draw)
        self.assertIn('frame=AW_EfxPuffFrame(t,SMOKE_FRAMES);', draw)
        self.assertIn('scale=1.0f+t*AW_EFX_PUFF_GROW;', draw)
        self.assertIn('e->org[0]=local[0];e->org[1]=local[1];e->org[2]=local[2]+t*s->rise*0.25f;', draw)
        self.assertIn('e->width=s->size*0.25f*scale;e->frame=frame;e->kind=s->faint?AW_EFX_STEAM:AW_EFX_SMOKE;', draw)
        self.assertIn('e->blend=AW_EfxSeeThrough(s->rgb,AW_EfxPuffLevel(frame,SMOKE_FRAMES,s->faint));', draw)
        self.assertIn('if(!e->blend){smoke_waits++;continue;}', draw)
        self.assertIn('AW_EfxDraw(smoke_table,smoke_sprites,n,&v,AW_EfxWorldPixels(),&smoke_counts);', draw)
        self.assertNotIn('AW_FxSprite', draw)                               # no opaque sprite entity any more
        self.assertNotIn('smoke_update', code('aw_atmos.c'))
        self.assertNotIn('(double)(best[j]%7)*0.137', draw)                # one rule, in aw_efx_rules.c
        self.assertIn('u=clock/life+(double)puff/puffs+(double)(seed%7)*0.137;',
                      body('aw_efx_rules.c', 'float AW_EfxPuffAge(double clock,float life,int puff,int puffs,int seed)'))

    def test_the_smoke_rows_colour_and_kind_are_read(self):
        # SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: the row's colour and kind (tools/particle_emitters.py SMOKE_ROW: <BBB> at 22,
        # <B> at 25) were never read; a steam row is the faint one
        from particle_emitters import SMOKE_KINDS, SMOKE_ROW
        self.assertEqual(SMOKE_ROW.format, '<hh3fHHBB3BB')
        read = body('aw_atmos.c', 'static void smoke_read_cell(FILE *f,long base,unsigned count,int cx,int cy)')
        self.assertIn('s->rgb[0]=row[22];s->rgb[1]=row[23];s->rgb[2]=row[24];s->faint=row[25]==SMOKE_STEAM;', read)
        self.assertIn('#define SMOKE_STEAM %d ' % SMOKE_KINDS['steam'], (SRC / 'aw_atmos.c').read_text(encoding='utf-8'))
        load = body('aw_atmos.c', 'static int smoke_frames_load(void)')
        self.assertIn('size=COM_FOpenFile(SMOKE_SPRITE,&f);', load)
        self.assertIn('smoke_spr=AW_TryMalloc((unsigned long)size);smoke_table=AW_TryMalloc(sizeof(aw_efx_table_t));', load)
        self.assertIn('if(smoke_state)return smoke_state>0;', load)          # read once a session
        status = body('aw_atmos.c', 'static void smoke_status(void)\n{')       # not its declaration above atmos_status
        self.assertIn('%lu waiting for their colour; %lu pixels visited and %lu written a frame', status)
        self.assertIn('smoke_status();', body('aw_atmos.c', 'static void atmos_status(void)'))
        world = body('aw_efx_world.c', 'static void efx_frame(void)')
        self.assertIn('if(ds->look==AW_EFX_PUFFS)m=efx_see_through(ds,efx_sprites+n,m);', world)
        see = body('aw_efx_world.c', 'const unsigned char *AW_EfxSeeThrough(const unsigned char rgb[3],int level)')
        self.assertIn('for(k=0;k<3;k++){base=host_basepal[i*3+k];c[k]=base+(rgb[k]-base)*mix/256;}', see)
        self.assertIn('s->table[lv][i]=(unsigned char)AW_UIColor(c[0],c[1],c[2]);', see)
        self.assertIn('while(s->built<512 && see_spent<AW_EFX_SEE_STEPS){', see)
        self.assertIn('if(sees[i].last<realtime && (oldest<0 || sees[i].last<sees[oldest].last))oldest=i;', see)
        # the storm sprites' see-through levels and their palette search (aw_stormfx.c AW_StormFxColoursStep), the same
        # numbers: that builder takes only the storms' own colours, so the puffs' colours have this cache of their own
        storm = (SRC / 'aw_stormfx.h').read_text(encoding='utf-8')
        efx = (SRC / 'aw_efx.h').read_text(encoding='utf-8')
        for level in ('66', '33'):
            value = re.search(r'#define AW_STORMFX_LEVEL_%s (\d+)' % level, storm).group(1)
            self.assertRegex(efx, r'#define AW_EFX_SEE_%s %s\b' % (level, value))
        self.assertIn('rgb[k]=base+(target[shade][k]-base)*mix/256;',
                      body('aw_stormfx.c', 'int AW_StormFxColoursStep(aw_stormfx_colours_t *c,int kind,int steps)'))

    def test_demowind_effects_ten_to_fourteen_run_the_games_code(self):
        demo = code('aw_demowind.c')
        self.assertIn('#define DW_EFFECTS 14', demo)
        self.assertIn('#define DW_EFX 9', demo)
        for name in ('EFFECT: WATERFALL MIST', 'EFFECT: WATER SPRAY', 'EFFECT: STEAM', 'EFFECT: SMOKE', 'EFFECT: BUBBLES'):
            self.assertIn('"%s"' % name, demo)
        frame = body('aw_demowind.c', 'static void dw_efx_frame(void)')
        self.assertIn('n+=AW_EfxEmit(dw.efx,design,at,NULL,1.0f,now-dw.start,i*3+1,dw.efx_sprites+n,AW_EFX_SPRITES_MAX-n);',
                      frame)
        # the game's budget rule: each kind its own budget (aw_efx_rule 1, the default), or the first rule (0)
        self.assertIn('if(AW_EfxWorldRule())AW_EfxDrawKinds(dw.efx,dw.efx_sprites,n,&v,NULL,AW_EfxWorldPixels(),&c);\n'
                      '    else AW_EfxDraw(dw.efx,dw.efx_sprites,n,&v,AW_EFX_PIXELS,&c);', frame)
        self.assertIn('v.zbuffer=NULL;', frame)
        self.assertIn('design=AW_EfxDesignOfKind(dw.efx,kind);', frame)
        # the backdrop before the clock: only the emitters and the drawing are timed, each on its own
        self.assertLess(frame.index('dw_storm_backdrop(0);'), frame.index('t0=Sys_FloatTime();'))
        self.assertLess(frame.index('t1=Sys_FloatTime();'), frame.index('AW_EfxDraw('))
        self.assertIn('"DEMOWIND COST effect %d %s step %d (%d units): %.2f ms/frame (the emitters %.3f ms, the drawing "',
                      frame)
        # DemoWind shows the five world kinds (effects 10 to 14); the sparkle (kind 6) is a room's alone
        self.assertIn('#define DW_EFX_KINDS 5', demo)
        self.assertIn('static const int dw_efx_emitters[DW_EFX_KINDS]={6,6,4,4,4};', demo)
        self.assertIn('if(kind>DW_EFX_KINDS)kind=DW_EFX_KINDS;', demo)
        load = body('aw_demowind.c', 'static void dw_efx_load(void)')
        self.assertIn('size=COM_FOpenFile(AW_EFX_PATH,&f);', load)
        self.assertIn('spr=COM_FOpenFile(AW_EFX_FRAMES_PATH,&g);', load)
        self.assertIn('if(!AW_EfxParse(dw.efx_raw,(unsigned long)size,dw.efx_raw+size,(unsigned long)spr,dw.efx,&dw.efx_why)){',
                      load)
        self.assertIn('dw_efx_load();', body('aw_demowind.c', 'static int dw_start(void)'))
        self.assertIn('dw_efx_drop();', body('aw_demowind.c', 'static void dw_free(void)'))
        self.assertIn('+dw_efx_bytes();', body('aw_demowind.c', 'static unsigned long dw_bytes(void)'))
        self.assertIn('if(dw.effect>=DW_EFX){', body('aw_demowind.c', 'static void dw_bake(void)'))
        command = body('aw_demowind.c', 'static void dw_command(void)')
        self.assertIn('!Q_strcasecmp((char *)a,"efx")', command)
        self.assertIn('dw_select(DW_EFX+kind-1,dw.step);', command)
        self.assertIn('DemoWind effect kinds at step %d (%d units): mist %.2f ms %lu px', command)

    def test_the_command_list_and_the_docs(self):
        lines = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        demo = [l for l in lines if l.startswith('PLAYTESTING|demowind|aw_demowind|')]
        self.assertEqual(len(demo), 1)
        self.assertIn('effect 1-14', demo[0])
        self.assertIn('efx 1-5', demo[0])
        self.assertLess(len(demo[0]), 384)                                  # aw_console.c DEBUG_LINE
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('efx 1-5', page)
        demowind = (ROOT / 'docs' / 'DEMOWIND.md').read_text(encoding='utf-8')
        self.assertIn('Effect kinds', demowind)
        self.assertIn('`dbg demowind efx', demowind)
        for name in ('waterfall mist', 'water spray', 'steam', 'smoke', 'bubbles'):
            self.assertIn(name, demowind.lower())

    def test_listed_built_and_no_function_the_68040_fpu_lacks(self):
        files = json.loads((ROOT / 'tools' / 'release-files.json').read_text(encoding='utf-8'))
        for name in ('tools/effect_kinds.py', 'tests/test_effect_kinds.py', 'tests/aga_efx_test.c',
                     'engine/aga/src/aw_efx.h', 'engine/aga/src/aw_efx_rules.c', 'engine/aga/src/aw_efx_draw.c',
                     'engine/aga/src/aw_efx_world.c', 'tools/chim/room_effects.py', 'tests/test_room_effects.py',
                     'config/room-effects.json'):
            self.assertIn(name, files)
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_efx_rules.c aw_efx_draw.c aw_efx_world.c', make)
        for name in ('aw_efx_rules.c', 'aw_efx_draw.c', 'aw_demowind.c', 'aw_efx_world.c'):
            text = code(name)
            # the game's placements find their cell once a frame (floor twice, as aw_atmos.c's smoke and glow do)
            for fn in ('pow', 'powf', 'exp', 'expf', 'log', 'logf', 'sin', 'sinf', 'cos', 'cosf', 'atan2', 'fmod', 'fabs',
                       'sqrt', 'sqrtf', 'rand', 'ceil') + (() if name == 'aw_efx_world.c' else ('floor',)):
                self.assertIsNone(re.search(r'(?<![\w.])%s\s*\(' % fn, text), (name, fn))
        self.assertEqual(len(re.findall(r'(?<![\w.])floor\s*\(', code('aw_efx_world.c'))), 2)

    def test_the_game_draws_them_after_the_particles(self):
        # r_part.c R_DrawParticles: the placed effects, then the storm sprites, with the particles' view; the hook is set
        # by the atmosphere's start-up, the status lines are dbg atmos status's
        part = code('r_part.c')
        self.assertIn('void (*aw_efx_draw)(void);', part)
        draw = body('r_part.c', 'void R_DrawParticles (void)')
        self.assertLess(draw.index('r_part_frames++;'), draw.index('aw_efx_draw ();'))
        self.assertLess(draw.index('aw_efx_draw ();'), draw.index('aw_stormfx_draw ();'))
        # SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: the smoke table's puffs first, with the same view (before, the client frame
        # put them in as temporary sprite entities)
        self.assertIn('void (*aw_smoke_draw)(void);', part)
        self.assertLess(draw.index('r_part_frames++;'), draw.index('aw_smoke_draw ();'))
        self.assertLess(draw.index('aw_smoke_draw ();'), draw.index('aw_efx_draw ();'))
        self.assertIn('aw_smoke_draw=smoke_draw;', body('aw_atmos.c', 'void AW_AtmosInit(void)'))
        self.assertNotIn('smoke', body('aw_atmos.c', 'void AW_AtmosUpdate(void)'))
        atmos = code('aw_atmos.c')
        self.assertIn('AW_EfxWorldInit();', body('aw_atmos.c', 'void AW_AtmosInit(void)'))
        self.assertIn('AW_EfxWorldStatus();', atmos)
        world = code('aw_efx_world.c')
        self.assertIn('aw_efx_draw=efx_frame;', body('aw_efx_world.c', 'void AW_EfxWorldInit(void)'))
        frame = body('aw_efx_world.c', 'static void efx_frame(void)')
        # a room's rows come with its map; outdoors the cells around the view; a disabled activator takes its effect
        self.assertIn('efx_world=cl.worldmodel;efx_room_rows(efx_world);efx_room=efx_count>0;efx_cell_valid=0;', frame)
        self.assertIn('if(!R_SkyExterior() || !AW_WorldToSource(sv.name,view,src))return;', frame)
        self.assertIn('if(r->reference && AW_ObjectDisabled(r->reference))continue;', frame)
        self.assertIn('if(AW_EfxWorldRule())AW_EfxDrawKinds(efx_table,efx_sprites,n,&v,NULL,AW_EfxWorldPixels(),'
                      '&efx_counts);', frame)
        rows = body('aw_efx_world.c', 'static void efx_room_rows(model_t *world)')
        from chim import room_effects
        self.assertIn('row=!strcmp(com_token,"%s");' % room_effects.CLASSNAME, rows)
        self.assertIn('!strcmp(key,"%s")' % room_effects.ROW_KEY, rows)
        self.assertIn('void() %s = { remove(self); };' % room_effects.CLASSNAME,
                      (ROOT / 'engine' / 'aga' / 'qc' / 'world.qc').read_text(encoding='utf-8'))
        self.assertNotIn('COM_FOpenFile', rows)                 # nothing is opened on room entry


if __name__ == '__main__':
    unittest.main()
