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
        self.assertEqual((E.AWX_HEAD.size, E.AWX_DESIGN.size, E.IDSP_HEAD.size, E.IDSP_FRAME.size), (16, 40, 36, 20))
        # OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72: version 2, a version 1 row the first 32 bytes, the motion's offsets
        self.assertEqual((E.AWX_VERSION, E.AWX_DESIGN_V1.size), (2, 32))
        self.assertRegex(header, r'#define AW_EFX_DESIGN_V1 %d\b' % E.AWX_DESIGN_V1.size)
        self.assertIn('#define AW_EFX_BOX_STEP %.1ff' % E.AWX_BOX_STEP, header)
        self.assertRegex(header, r'#define AW_EFX_RING %d\b' % E.AWX_RING)                   # byte 39's ring bit
        self.assertRegex(header, r'#define AW_EFX_WIDE %d\b' % E.AWX_WIDE)                   # and its wide bit
        self.assertEqual(E.AWX_RING & E.AWX_WIDE, 0)
        # a wide design's byte 36: a quarter turn in 255 steps, as angle_byte writes it
        step = float(re.search(r'#define AW_EFX_WIDE_STEP ([0-9.]+)f', header).group(1))
        self.assertAlmostEqual(step, math.pi / 2 / 255, places=9)
        self.assertAlmostEqual(E.angle_byte(204 * step), 204)
        self.assertTrue(E.AWX_DESIGN.format.endswith('h4B'))
        self.assertEqual(E.AWX_DESIGN.format[:len(E.AWX_DESIGN_V1.format)], E.AWX_DESIGN_V1.format)
        for fmt, at in (('<10B2H3h3H3bBH', 32), ('<10B2H3h3H3bBH2B', 34), ('<10B2H3h3H3bBH2Bh', 36),
                        ('<10B2H3h3H3bBH2BhB', 37), ('<10B2H3h3H3bBH2Bh2B', 38), ('<10B2H3h3H3bBH2Bh3B', 39)):
            self.assertEqual(struct.calcsize(fmt), at)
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
                     'if(le32(raw+12)!=spr_size)', 'memcmp(spr,"IDSP",4)',
                     'd->box[0]=r[32]*AW_EFX_BOX_STEP;d->box[1]=r[33]*AW_EFX_BOX_STEP;d->pull=(float)les16(r+34);',
                     'd->cone=r[36]/255.0f;d->spread=r[37]/255.0f;d->fade=r[38]/255.0f;',
                     'd->moves=1;d->ring=(r[39]&AW_EFX_RING)!=0;', 'if(r[39]&AW_EFX_WIDE){',
                     'd->cone=efx_sine(a);d->along=efx_sine(AW_EFX_QUARTER-a);'):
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
            # its own model draws it: a room's (MODEL_VARIANTS, chosen by its model), one outdoors (OUTDOOR_VARIANTS),
            # or both with the same kind and variant (the lava sparks' 03, outdoors and in one room); or it is one
            # system's of a model of EMITTER_VARIANTS (the lava river steam's sparks, outdoors and in rooms)
            self.assertTrue(model in E.MODEL_VARIANTS or model in E.OUTDOOR_VARIANTS or model in E.EMITTER_VARIANTS,
                            model)
            for found in (E.MODEL_VARIANTS.get(model), E.OUTDOOR_VARIANTS.get(model)):
                self.assertIn(found, (None, (kind, variant)), model)
            if model in E.MODEL_VARIANTS:
                self.assertEqual(E.MODEL_KINDS[model], kind)
            if model in E.EMITTER_VARIANTS:
                self.assertIn((kind, variant), E.EMITTER_VARIANTS[model].values())
                self.assertNotIn(model, E.MODEL_VARIANTS)
                self.assertNotIn(model, E.OUTDOOR_VARIANTS)
            # a plume is one row at its placement in a room, the puffs one an emitter: the look follows the kind; a
            # variant that moves (the Sotha Sil sparks and the lava sparks, room_effects MOVING, every outdoor one and
            # the lava river steam's sparks) is rising, one row at each emitter
            if model in R.MOVING or model in E.OUTDOOR_VARIANTS or model in E.EMITTER_VARIANTS:
                self.assertEqual(look, 'rising', model)
            else:
                self.assertEqual(look == 'plume', kind in R.PLUMES, model)
            self.assertIn(look, E.LOOKS)
        self.assertTrue(set(E.MODEL_VARIANTS.values()) <= set(keys))
        self.assertTrue(set(E.OUTDOOR_VARIANTS.values()) <= set(keys))
        self.assertTrue(set(E.VARIANT_SYSTEMS) <= set(keys))
        self.assertEqual(len(E.all_designs()), 28)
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


def flipped(at):
    """An emitter or particles node's matrix turned half a turn about X (the mires' and the ritual parts' emitters:
    their throw straight down in its own frame is straight up in the model's) at the model point AT."""
    import numpy as np
    m = np.diag([1.0, -1.0, -1.0, 1.0])
    m[3, :3] = at
    return m


def rising_system(**more):
    """A made-up rising system as ghostfence_effects.particle_systems gives it: the ash mire's numbers (read from the
    masters 8 December 2026: rate 48, life 2 s, thrown at 75 +- 9.375 straight down in its emitter's frame, a 371.6 x
    222 start box, one wind of 90 along its particles node's +Z, grow 1.167 s, no fade, size 15)."""
    system = {'texture': 'tx_ashmire_bubble_01', 'additive': False, 'rate': 48.0, 'lifetime': 2.0,
              'lifetime_random': 0.333, 'speed': 75.0, 'speed_random': 18.75, 'vertical': (math.pi, 0.0),
              'horizontal': (0.0, 0.0), 'size': 15.0, 'box': (371.6, 222.0, 0.0), 'emitter': flipped((-1.4, 3.3, 0.0)),
              'particles': flipped((0.0, 0.0, 0.0)), 'winds': [(90.0, (0.0, 0.0, 1.0))], 'point_forces': 0,
              'grow': 1.167, 'fade': 0.0, 'colours': None}
    system.update(more)
    return system


class Motion(unittest.TestCase):
    """OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72 (v0.0.72): efx.dat version 2, the design row 32 -> 40 bytes, the rising look's
    motion appended (its start box, pull, cone, speed spread and fade; the engine moves the particles as the original:
    tests/aga_efx_test.c version_two_rules). Every design that does not move keeps its first 32 bytes, byte for byte,
    and its 8 new bytes are 0 (the rule of before); a version 1 table still reads the same. The designs that move are
    the rising variants of OUTDOOR_VARIANTS, placed outdoors at their emitters. Fails on the old builder: version 1, 32
    bytes, no motion, no rows for these models."""

    def test_a_design_that_does_not_move_keeps_its_32_bytes(self):
        designs, frames = five()
        table, sprite = E.efx_bytes(designs, frames)
        self.assertEqual(struct.unpack_from('<H', table, 4)[0], 2)
        v1 = bytearray(table[:E.AWX_HEAD.size])
        struct.pack_into('<H', v1, 4, 1)
        for i, d in enumerate(designs):
            row = table[E.AWX_HEAD.size + i * 40:E.AWX_HEAD.size + (i + 1) * 40]
            r, g, b = d['rgb']
            first = E.AWX_DESIGN_V1.pack(
                E.KINDS[d['kind']], E.LOOKS[d['look']], d['frame0'], d['frame_count'], d['fps'], d['count'], r, g, b, 0,
                342, 223 if d['look'] == 'plume' else 0, -12, -8, 25, 234, 1133, 0 if d['look'] != 'rising' else 6667,
                9, 13, 126, 0, 23)
            self.assertEqual(row[:32], first)                               # the old row, byte for byte
            self.assertEqual(row[32:], bytes(8))
            v1 += row[:32]
        # the same table written as version 1 reads the same (the engine: aga_efx_test.c, emitted the same too)
        back, got = E.read_efx_table(table, sprite)
        old, old_frames = E.read_efx_table(bytes(v1), sprite)
        self.assertEqual((old, old_frames), (back, got))
        self.assertTrue(all(d[k] == 0 for d in back for k in ('box_x', 'box_y', 'pull', 'cone', 'spread', 'fade')))
        with self.assertRaises(ValueError):
            E.read_efx_table(bytes(v1) + bytes(8), sprite)                  # a version 1 table of the wrong shape
        v3 = bytearray(table)
        struct.pack_into('<H', v3, 4, 3)
        with self.assertRaises(ValueError):
            E.read_efx_table(bytes(v3), sprite)

    def test_the_mires_and_the_ritual_parts_motion(self):
        # the mire: thrown up (its emitter turned over), pulled down at 90 x 1.6, 75 +- 9.375, its box along x and y
        mire = rising_system()
        self.assertEqual([round(v, 9) for v in E.emitter_direction(mire)], [0.0, 0.0, 1.0])
        m = E.motion(mire)
        self.assertEqual(m, {'box': [371.6, 222.0], 'pull': -144.0, 'cone': 0.0, 'spread': 0.125, 'fade': 0.0,
                             'ring': False})
        self.assertEqual(E.motion_bytes(m), (93, 56, -144, 0, 32, 0, 0))
        # the ritual parts: 120 +- 60, no wind, shrinking over their whole life
        parts = rising_system(texture='tx_alpha_bubble00', rate=60.0, lifetime=6.667, lifetime_random=0.0, speed=120.0,
                              speed_random=120.0, size=25.0, box=(260.0, 120.0, 0.0), emitter=flipped((0.3, 0.0, 0.0)),
                              winds=[], grow=0.0, fade=6.667)
        m = E.motion(parts)
        self.assertEqual(m, {'box': [260.0, 120.0], 'pull': 0.0, 'cone': 0.0, 'spread': 0.5, 'fade': 1.0,
                             'ring': False})
        self.assertEqual(E.motion_bytes(m), (65, 30, 0, 0, 128, 255, 0))
        self.assertEqual(E.motion_bytes(None), (0, 0, 0, 0, 0, 0, 0))
        # a box on its side: its sides through the emitter's matrix; a cone of 30 degrees (the engine throws across at
        # the cone times the speed along: the tangent); 45 degrees at most (the byte's 1)
        import numpy as np
        side = rising_system(emitter=np.array([[0.0, 1, 0, 0], [1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]),
                             vertical=(0.0, math.pi / 6))
        self.assertEqual(E.motion(side)['box'], [222.0, 371.6])
        self.assertEqual(E.motion(side)['cone'], round(math.tan(math.pi / 6), 4))
        self.assertEqual(E.motion(rising_system(vertical=(0.0, 3.0)))['cone'], 1.0)
        # the design: its motion only when it moves; the row's first 32 bytes as without it
        frame = (E.RISING_SIDE, E.RISING_SIDE, bytes(64))
        with mock.patch('ghostfence_effects.particle_systems', return_value=[mire]), \
                mock.patch('particle_emitters.texture_colour', return_value=(10, 20, 30)), \
                mock.patch.object(E, 'rising_frame', return_value=frame):
            moving, _ = E.design('bubbles', 'x/terrain_ashmire_01.nif', 'rising', b'nif', None, {}, Path('data'), GREY,
                                 moves=True)
            still, _ = E.design('bubbles', 'x/terrain_ashmire_01.nif', 'rising', b'nif', None, {}, Path('data'), GREY)
        self.assertEqual(moving['motion'], E.motion(mire))
        self.assertNotIn('motion', still)
        self.assertEqual((moving['rise'], moving['life']), (150.0, 2.0))
        self.assertEqual([round(v, 9) for v in moving['direction']], [0.0, 0.0, 1.0])
        for d in (moving, still):
            d.update(frame0=0, frame_count=1, variant=1)
        moved, sprite = E.efx_bytes([moving], [frame])
        kept, _ = E.efx_bytes([still], [frame])
        self.assertEqual(moved[:E.AWX_HEAD.size + 32], kept[:E.AWX_HEAD.size + 32])
        self.assertEqual(moved[E.AWX_HEAD.size + 32:], bytes((93, 56)) + struct.pack('<h', -144) + bytes((0, 32, 0, 0)))
        back, _ = E.read_efx_table(moved, sprite)
        self.assertEqual({k: back[0][k] for k in ('box_x', 'box_y', 'pull', 'cone', 'spread', 'fade')},
                         {'box_x': 93, 'box_y': 56, 'pull': -144, 'cone': 0, 'spread': 32, 'fade': 0})

    def test_the_sotha_sil_sparks_are_thrown_all_round(self):
        # the Sotha Sil lights' sparks (numbers read from the masters 8 December 2026): thrown 0.52 +- 0.02 rad off
        # their emitter's axis, all round it (a horizontal spread of a half turn either way), the emitter turned over
        # (its axis straight down in the model), pulled down by two winds of 90, shrinking over their last 1 s of 2.333
        sotha = rising_system(texture='vfx_firelight', additive=True, rate=90.0, lifetime=2.333, speed=60.0,
                              speed_random=36.0, vertical=(0.52, 0.02), horizontal=(1.57, 3.14), size=10.0,
                              box=(0.0, 0.0, 0.0), emitter=flipped((0.1, -0.1, -7.3)),
                              winds=[(90.0, (0.0, 0.0, 1.0)), (90.0, (0.0, 0.0, 1.0))], grow=0.0, fade=1.0)
        direction, along, cone, ring = E.throw(sotha)
        self.assertEqual([round(v, 9) for v in direction], [0.0, 0.0, -1.0])     # the axis, not one side of the ring
        self.assertAlmostEqual(along, math.cos(0.52), places=9)
        self.assertAlmostEqual(cone, math.tan(0.52), places=9)
        self.assertTrue(ring)
        m = E.motion(sotha)
        self.assertEqual(m, {'box': [0.0, 0.0], 'pull': -288.0, 'cone': 0.5726, 'spread': 0.3, 'fade': 0.4286,
                             'ring': True})
        self.assertEqual(E.motion_bytes(m), (0, 0, -288, 146, 76, 109, E.AWX_RING))
        # a spread wider than the lean fills the cone; the mires' and the ritual parts' throws are as in C1 (no turn)
        self.assertEqual(E.throw(rising_system(vertical=(0.1, 0.3), horizontal=(0.0, math.pi)))[1:],
                         (1.0, math.tan(0.4), False))
        self.assertEqual(E.throw(rising_system())[1:], (1.0, 0.0, False))
        # the design: its direction the axis and its rise the speed along it only when it moves
        frame = (E.RISING_SIDE, E.RISING_SIDE, bytes(64))
        with mock.patch('ghostfence_effects.particle_systems', return_value=[sotha]), \
                mock.patch('particle_emitters.texture_colour', return_value=(200, 150, 90)), \
                mock.patch.object(E, 'rising_frame', return_value=frame):
            moving, _ = E.design('spray', 'l/light_sotha_sparks.nif', 'rising', b'nif', None, {}, Path('data'), GREY,
                                 moves=True)
            still, _ = E.design('spray', 'l/light_sotha_sparks.nif', 'rising', b'nif', None, {}, Path('data'), GREY)
        self.assertEqual([round(v, 9) for v in moving['direction']], [0.0, 0.0, -1.0])
        self.assertAlmostEqual(moving['rise'], 60.0 * math.cos(0.52) * 2.333, places=6)
        self.assertEqual((still['rise'], 'motion' in still), (60.0 * 2.333, False))
        self.assertNotEqual([round(v, 3) for v in still['direction']], [0.0, 0.0, -1.0])
        for d in (moving, still):
            d.update(frame0=0, frame_count=1, variant=3)
        table, sprite = E.efx_bytes([moving], [frame])
        tail = bytes((0, 0)) + struct.pack('<h', -288) + bytes((146, 76, 109, 1))
        self.assertEqual(table[E.AWX_HEAD.size + 32:], tail)
        back, _ = E.read_efx_table(table, sprite)
        self.assertEqual((back[0]['throw'], back[0]['dz'], back[0]['rise'], back[0]['variant']), (1, -127, 121, 3))
        # the table: the two Sotha Sil variants are rising spray variants, moved; the census reads them by variant
        self.assertIn(('spray', 3, 'l/light_sotha_sparks.nif', 'rising'), E.VARIANTS)
        self.assertIn(('spray', 4, 'l/light_sotha_sparks_hi.nif', 'rising'), E.VARIANTS)
        self.assertEqual([E.MODEL_VARIANTS[m] for m in ('l/light_sotha_sparks.nif', 'l/light_sotha_sparks_hi.nif')],
                         [('spray', 3), ('spray', 4)])

    def test_the_lava_sparks_are_thrown_wide(self):
        # the lava sparks (numbers read from the masters 8 December 2026): x/ex_lavaspark03.nif thrown all round 72
        # degrees off straight down (the vertical angle 1.885 rad, no spread, the horizontal all round), at 33.5 a
        # second, pulled UP by a wind of 33.75, additive tx_lavaspark of size 2, life 0.533 s, shrinking over its last
        # 0.333 s; x/ex_lavaspark01.nif 88 degrees off straight up (1.536 rad) at 42.5, wind 38.25, size 3.5, life 0.6 s.
        # Past 45 degrees the cone byte's tangent cannot hold the angle: the row is WIDE (byte 39's AWX_WIDE), byte 36
        # the angle in 255 steps of a quarter turn and the rise the whole speed x life (the engine splits it: along at
        # the cosine, across at the sine; tests/aga_efx_test.c). Fails before: no wide, no angle, the cone held at 1 (45
        # degrees) and the rise the speed along only.
        import numpy as np
        quarter = np.array([[0.0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 1, 0], [47.077, 1.125, -84.692, 1]])
        lava = rising_system(texture='tx_lavaspark', additive=True, rate=75.0, lifetime=0.5333, lifetime_random=0.0,
                             speed=33.5165, speed_random=0.0, vertical=(1.8849555, 0.0), horizontal=(0.0, math.pi),
                             size=2.0, box=(0.0, 0.0, 0.0), emitter=quarter, particles=quarter,
                             winds=[(33.75, (0.0, 0.0, 1.0))], grow=0.0, fade=0.3333)
        direction, along, cone, ring = E.throw(lava)
        self.assertEqual([round(v, 9) for v in direction], [0.0, 0.0, -1.0])
        self.assertAlmostEqual(along, math.cos(math.radians(72)), places=6)
        self.assertAlmostEqual(cone, 1.0, places=9)                     # the throw's own value, before motion rounds it
        self.assertTrue(ring)
        m = E.motion(lava)
        self.assertEqual(m, {'box': [0.0, 0.0], 'pull': 54.0, 'cone': 1.0, 'spread': 0.0, 'fade': 0.625, 'ring': True,
                             'wide': True, 'angle': 1.2566})
        self.assertEqual(E.motion_bytes(m), (0, 0, 54, 204, 0, 159, E.AWX_RING | E.AWX_WIDE))
        up = rising_system(texture='tx_lavaspark', additive=True, rate=75.0, lifetime=0.6, lifetime_random=0.0,
                           speed=42.4575, speed_random=0.0, vertical=(1.5358897, 0.0), horizontal=(0.0, math.pi),
                           size=3.5, box=(0.0, 0.0, 0.0), emitter=quarter, particles=quarter,
                           winds=[(38.25, (0.0, 0.0, 1.0))], grow=0.0, fade=0.3333)
        self.assertEqual([round(v, 9) for v in E.throw(up)[0]], [0.0, 0.0, 1.0])
        self.assertEqual(E.motion_bytes(E.motion(up)), (0, 0, 61, 249, 0, 142, 3))
        # the angle's byte: 72.28 degrees 205, the lava sparks' 72 degrees 204 and 88 degrees 249, a quarter turn 255
        self.assertEqual([E.angle_byte(math.radians(a)) for a in (72.28, 72.0, 88.0, 90.0, 0.0)], [205, 204, 249, 255, 0])
        # a throw within 45 degrees stays a tangent, not wide (the Sotha Sil sparks' 30): their bytes as before
        self.assertNotIn('wide', E.motion(rising_system(vertical=(0.52, 0.02), horizontal=(1.57, 3.14))))
        self.assertNotIn('wide', E.motion(rising_system(vertical=(1.3, 0.0))))           # not a ring: the mean throw
        # the design: the rise the whole speed x life; the glint frame for the lava sparks' additive dots only
        frame = (E.LIT_SIDE, E.LIT_SIDE, bytes(E.LIT_SIDE * E.LIT_SIDE))
        with mock.patch('ghostfence_effects.particle_systems', return_value=[lava]), \
                mock.patch('particle_emitters.texture_colour', return_value=(190, 85, 40)), \
                mock.patch.object(E, 'rising_frame', return_value=frame) as cut:
            moving, frames = E.design('sparkle', 'x/ex_lavaspark03.nif', 'rising', b'nif', None, {}, Path('data'), GREY,
                                      moves=True)
            self.assertTrue(cut.call_args.kwargs['lit'])
            E.design('spray', 'l/light_sotha_sparks.nif', 'rising', b'nif', None, {}, Path('data'), GREY, moves=True)
            self.assertFalse(cut.call_args.kwargs['lit'])
        self.assertEqual(frames, [frame])
        self.assertAlmostEqual(moving['rise'], 33.5165 * 0.5333, places=6)
        self.assertEqual([round(v, 9) for v in moving['direction']], [0.0, 0.0, -1.0])
        moving.update(frame0=0, frame_count=1, variant=1)
        table, sprite = E.efx_bytes([moving], [frame])
        self.assertEqual(table[E.AWX_HEAD.size + 32:], bytes((0, 0)) + struct.pack('<h', 54) + bytes((204, 0, 159, 3)))
        back, _ = E.read_efx_table(table, sprite)
        self.assertEqual((back[0]['throw'], back[0]['dz'], back[0]['rise'], back[0]['life_ms'], back[0]['width'],
                          back[0]['count'], back[0]['variant']), (3, -127, 18, 533, 2, 40, 1))
        self.assertEqual(sorted(E.LIT_MODELS), ['steam_lavariver.nif', 'x/ex_lavaspark01.nif', 'x/ex_lavaspark03.nif'])
        self.assertIn(('sparkle', 1, 'x/ex_lavaspark03.nif', 'rising'), E.VARIANTS)
        self.assertIn(('sparkle', 2, 'x/ex_lavaspark01.nif', 'rising'), E.VARIANTS)

    def test_the_glints_keep_each_dot(self):
        # tx_lavaspark is a clear square with a few small dots (4,061 of its 4,096 texels under alpha 16), added onto
        # the scene: boxed to the bubbles' 8 x 8 and cut on alpha, nothing is left (fails before: the lava sparks drew
        # an empty frame). The glint frame keeps each dot whose light (its brightest channel x its alpha) passes the
        # cut, as a texel of a 32 x 32 frame in its own colour; a faint dot and the clear texels are holes.
        from PIL import Image
        image = Image.new('RGBA', (64, 64), (190, 85, 40, 8))
        px = image.load()
        px[10, 10] = px[11, 10] = (190, 85, 40, 200)                 # a dot: 190 x 200 / 255 = 149, shown
        px[40, 50] = (190, 85, 40, 30)                               # a faint one: 22, a hole
        px[63, 63] = (250, 200, 100, 255)                            # the brightest texel, shown
        boxed = image.resize((E.RISING_SIDE, E.RISING_SIDE), Image.Resampling.BOX)
        self.assertEqual([a for a in boxed.tobytes()[3::4] if a > E.RISING_CUT], [])
        w, h, pixels = E.glint_frame(image, GREY)
        self.assertEqual((w, h, len(pixels)), (E.LIT_SIDE, E.LIT_SIDE, E.LIT_SIDE * E.LIT_SIDE))
        shown = {(k % w, k // w): p for k, p in enumerate(pixels) if p != 255}
        self.assertEqual(sorted(shown), [(5, 5), (31, 31)])
        # in their own colours, not dimmed by their alpha: on the grey palette about the mean of each
        self.assertLess(abs(shown[(5, 5)] - (190 + 85 + 40) // 3), 12)
        self.assertLess(abs(shown[(31, 31)] - (250 + 200 + 100) // 3), 12)

    def test_the_lava_river_steam_sparks_are_its_own_systems(self):
        # LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: steam_lavariver.nif (an activator whose steam the smoke table and its
        # rooms' steam rows draw) holds three tx_lavaspark systems, read from the masters 8 December 2026: the first two
        # have the lava sparks' numbers but NO wind (pull 0), the third is thrown 84 degrees off straight down (1.676
        # rad) at 39.16. Each is a sparkle variant made from its own system (EMITTER_VARIANTS, VARIANT_SYSTEMS), glints
        # (LIT_MODELS). Fails before: no such map, no SYSTEM for a design (every design its model's first system).
        import numpy as np
        self.assertEqual(E.EMITTER_VARIANTS,
                         {'steam_lavariver.nif': {0: ('sparkle', 3), 1: ('sparkle', 4), 2: ('sparkle', 5)}})
        self.assertEqual(E.VARIANT_SYSTEMS, {('sparkle', 3): 0, ('sparkle', 4): 1, ('sparkle', 5): 2})
        self.assertEqual([v for v in E.VARIANTS if v[2] == 'steam_lavariver.nif'],
                         [('sparkle', k, 'steam_lavariver.nif', 'rising') for k in (3, 4, 5)])
        self.assertIn('steam_lavariver.nif', E.LIT_MODELS)

        def at(x, y, z):
            m = np.array([[0.0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]])
            m[3, :3] = (x, y, z)
            return m

        def spark(vertical, speed, life, size, place):
            return rising_system(texture='tx_lavaspark', additive=True, rate=75.0, lifetime=life, lifetime_random=0.0,
                                 speed=speed, speed_random=0.0, vertical=(vertical, 0.0), horizontal=(0.0, math.pi),
                                 size=size, box=(0.0, 0.0, 0.0), emitter=at(*place), particles=at(*place), winds=[],
                                 grow=0.0, fade=0.3333)
        sparks = [spark(1.8849555, 33.51645, 0.5333, 2.0, (47.077, 1.125, -84.692)),
                  spark(1.5358897, 42.4575, 0.6, 3.5, (-140.749, -3.699, -86.475)),
                  spark(1.6755161, 39.16397, 0.5333, 2.0, (72.138, 116.504, -84.692))]
        steam = rising_system(texture='tx_particlesmoke', size=75.0)
        # no wind: pull 0, the angle 72, 88 and 84 degrees (204, 249, 238), each a ring thrown wide
        self.assertEqual([E.motion_bytes(E.motion(s)) for s in sparks],
                         [(0, 0, 0, 204, 0, 159, 3), (0, 0, 0, 249, 0, 142, 3), (0, 0, 0, 238, 0, 159, 3)])
        frame = (E.LIT_SIDE, E.LIT_SIDE, bytes(E.LIT_SIDE * E.LIT_SIDE))
        made = []
        with mock.patch('ghostfence_effects.particle_systems', return_value=sparks + [steam]), \
                mock.patch('particle_emitters.texture_colour', return_value=(190, 85, 40)), \
                mock.patch.object(E, 'rising_frame', return_value=frame) as cut:
            for system in (0, 1, 2):
                made.append(E.design('sparkle', 'steam_lavariver.nif', 'rising', b'nif', None, {}, Path('data'), GREY,
                                     moves=True, system=system))
                self.assertTrue(cut.call_args.kwargs['lit'])
            self.assertIsNone(E.design('sparkle', 'steam_lavariver.nif', 'rising', b'nif', None, {}, Path('data'),
                                       GREY, moves=True, system=6))          # past its four systems: none
            first = E.design('sparkle', 'steam_lavariver.nif', 'rising', b'nif', None, {}, Path('data'), GREY,
                             moves=True)
        self.assertEqual(first[0]['life'], made[0][0]['life'])                    # SYSTEM 0 by default, as before
        self.assertEqual([(d['life'], d['width'], d['count']) for d, _ in made],
                         [(0.5333, 2.0, 40), (0.6, 3.5, 45), (0.5333, 2.0, 40)])
        for (d, frames), s in zip(made, sparks):
            self.assertEqual(frames, [frame])
            self.assertAlmostEqual(d['rise'], s['speed'] * s['lifetime'], places=6)    # wide: the whole speed x life
            self.assertEqual(d['motion']['pull'], 0.0)
        self.assertEqual([round(v, 9) for v in made[1][0]['direction']], [0.0, 0.0, 1.0])
        self.assertEqual([round(v, 9) for v in made[2][0]['direction']], [0.0, 0.0, -1.0])
        # the table asks each design of its own system: the lava river steam's variants theirs, every other the first
        asked = []

        def design(kind, model, look, raw, N, files, data_files, palette, moves=False, system=0):
            asked.append((kind, model, system))
        markers = mock.Mock()
        markers.raw.side_effect = lambda model: b'nif'
        with mock.patch.object(E, 'EditorMarkers', return_value=markers), \
                mock.patch.object(E, 'design', side_effect=design), \
                mock.patch('particle_emitters._sources', return_value=(None, {})), \
                mock.patch('prepare_scenery.nif_reader', return_value=None):
            with self.assertRaises(ValueError):                              # no design made: an empty table
                E.efx_table(Path('data'), GREY)
        self.assertEqual(len(asked), len(E.all_designs()))
        self.assertEqual([a for a in asked if a[1] == 'steam_lavariver.nif'],
                         [('sparkle', 'steam_lavariver.nif', k) for k in (0, 1, 2)])
        self.assertEqual([a for a in asked if a[2]], [('sparkle', 'steam_lavariver.nif', 1),
                                                      ('sparkle', 'steam_lavariver.nif', 2)])

    def test_the_outdoor_variants_leave_the_rooms_maps_alone(self):
        from chim import room_effects as R
        self.assertEqual(sorted(E.OUTDOOR_VARIANTS), sorted(['x/terrain_ashmire_01.nif', 'f/act_bm_water_parts.nif',
                                                             'f/act_bm_wind_parts.nif', 'f/act_bm_tree_parts.nif',
                                                             'f/act_bm_earth_parts.nif', 'f/act_bm_beast_parts.nif',
                                                             'x/ex_lavaspark03.nif', 'x/ex_lavaspark01.nif']))
        self.assertEqual(sorted(E.OUTDOOR_VARIANTS.values()),
                         [('bubbles', v) for v in range(1, 7)] + [('sparkle', 1), ('sparkle', 2)])
        # the one placed in a room too (x/ex_lavaspark03.nif, Tel Uvirith, Tower Dungeon) is in the rooms' maps with
        # the same kind and variant, its rows there at its emitters (MOVING); the others are outdoors only
        both = {'x/ex_lavaspark03.nif'}
        for model in E.OUTDOOR_VARIANTS:
            if model in both:
                self.assertEqual(E.MODEL_VARIANTS[model], E.OUTDOOR_VARIANTS[model])
                self.assertEqual(R.MODEL_VARIANTS[model], E.OUTDOOR_VARIANTS[model])
                self.assertIn(model, R.MOVING)
            else:
                self.assertNotIn(model, E.MODEL_VARIANTS)
                self.assertNotIn(model, E.MODEL_KINDS)
                self.assertNotIn(model, R.MODEL_KINDS)
            self.assertIn((*E.OUTDOOR_VARIANTS[model], model, 'rising'), E.VARIANTS)
        # every variant of a room's model is the rooms', as before, and every other variant is outdoors
        self.assertEqual({(k, v) for k, v, model, _ in E.VARIANTS if model in E.MODEL_VARIANTS},
                         set(E.MODEL_VARIANTS.values()))
        self.assertTrue(all(model in E.MODEL_VARIANTS or model in E.OUTDOOR_VARIANTS or model in E.EMITTER_VARIANTS
                            for _, _, model, _ in E.VARIANTS))

    def test_the_engine_reads_both_versions_and_turns_the_box(self):
        rules = code('aw_efx_rules.c')
        self.assertIn('if(le16(raw+4)==AW_EFX_VERSION)row=AW_EFX_DESIGN;', rules)
        self.assertIn('else if(le16(raw+4)==1)row=AW_EFX_DESIGN_V1;', rules)
        self.assertIn('if(size!=AW_EFX_HEAD+designs*row)', rules)
        self.assertIn('return AW_EfxEmitTurned(t,design,at,dir,NULL,scale,clock,seed,out,max);',
                      body('aw_efx_rules.c', 'int AW_EfxEmit('))
        # a row emits through efx_emit (LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: the nearest rows and the thrown rows apart)
        emit = body('aw_efx_world.c', 'static int efx_emit(efx_row_t *r,aw_efx_sprite_t *out,int max)')
        self.assertIn('turn[0]=r->c;turn[1]=r->s;', emit)
        self.assertIn('m=AW_EfxEmitTurned(efx_table,design,at,dir,turn,r->scale,realtime,r->seed,out,max);', emit)
        frame = body('aw_efx_world.c', 'static void efx_frame(void)')
        self.assertIn('m=efx_emit(&efx_rows[cand_row[near_rows[j]]],efx_sprites+n,AW_EFX_SPRITES_MAX-n);', frame)
        # DemoWind emits the kinds' own designs as before (none moves)
        self.assertNotIn('AW_EfxEmitTurned', code('aw_demowind.c'))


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

    def test_the_outdoor_variants_are_placed_at_their_emitters(self):
        # OUTDOOR-BUBBLES-SPARKS-NO-ROUTE-72: a mire (its id names no effect, its mud is drawn: still a row), turned a
        # quarter and doubled, its row at its emitter (-1.4, 3.3, 0) turned and scaled; a ritual part at its emitter
        # (0.3, 0, 0); a mire model without a particle system is skipped and said so; a room's mire is no row. The record
        # type does not matter for these models (the lava sparks are statics: a row at the emitter, 47.1, 1.1, -84.7, of
        # its sparkle variant); a static of any other model is no row (fails before: only activators were read)
        import numpy as np
        objects = {'terrain_ashmire_02': acti('x\\Terrain_ashmire_01.nif'),
                   'act_bm_water_parts': acti('f\\act_BM_water_parts.NIF'),
                   'act_bm_wind_parts': acti('f\\act_BM_wind_parts.NIF'),
                   'ex_lavaspark03': {'type': 'STAT', 'model': 'x\\Ex_LavaSpark03.nif'},
                   'ex_rock': {'type': 'STAT', 'model': 'x\\rock.nif'}}
        cells = [
            ('Morrowind.esm', {'flags': 0, 'name': '', 'refs': [
                placed(11, 'terrain_ashmire_02', 59835.8, 127467.6, 1007.7, rz=math.pi / 2, scale=2.0),
                placed(12, 'act_bm_water_parts', -208046.4, 192521.0, 1715.6),
                placed(13, 'act_bm_wind_parts', 0.0, 0.0), placed(14, 'ex_lavaspark03', 72467.4, 3388.8, -21.5),
                placed(16, 'ex_rock', 0.0, 0.0)]}),
            ('Morrowind.esm', {'flags': 1, 'name': 'Some Cave', 'refs': [placed(15, 'terrain_ashmire_02', 0.0, 0.0)]})]
        emitters = {b'x/terrain_ashmire_01.nif': (-1.4, 3.3, 0.0), b'f/act_bm_water_parts.nif': (0.3, 0.0, 0.0),
                    b'x/ex_lavaspark03.nif': (47.077, 1.125, -84.692), b'x/rock.nif': (0.0, 0.0, 0.0)}

        def systems(raw, N):
            if raw not in emitters:
                return []
            m = np.eye(4)
            m[3, :3] = emitters[raw]
            return [{'texture': 'tx_ashmire_bubble_01', 'emitter': m}]
        markers = mock.Mock()
        markers.raw.side_effect = lambda model: model.encode('ascii')
        with mock.patch.object(E, 'EditorMarkers', return_value=markers), \
                mock.patch.object(E, 'read_masters', return_value=(None, objects, None, None, cells)), \
                mock.patch.object(E, 'drawn_triangles', side_effect=lambda raw, N: (330 if b'ashmire' in raw else 12, [])), \
                mock.patch('ghostfence_effects.particle_systems', side_effect=systems), \
                mock.patch('prepare_scenery.nif_reader', return_value=None), \
                mock.patch('world_barriers.master_lists', return_value={}):
            rows, report = E.place_rows(Path('data'))
        self.assertEqual(len(rows), 3)
        mire, water, lava = sorted(rows, key=lambda r: r[10])
        # a quarter turn (+X to -Y) of (-2.8, 6.6, 0): (6.6, 2.8, 0)
        self.assertEqual(mire[:2], (7, 15))
        self.assertAlmostEqual(mire[2], 59835.8 + 6.6, places=6)
        self.assertAlmostEqual(mire[3], 127467.6 + 2.8, places=6)
        self.assertAlmostEqual(mire[4], 1007.7, places=6)
        self.assertEqual(mire[5:], (E.KINDS['bubbles'], 0, -127, 1, 2000, 11))
        self.assertEqual(water[:2], (-26, 23))
        self.assertAlmostEqual(water[2], -208046.4 + 0.3, places=6)
        self.assertEqual((water[3], water[4]), (192521.0, 1715.6))
        self.assertEqual(water[5:], (E.KINDS['bubbles'], 127, 0, 2, 1000, 12))
        self.assertEqual(lava[:2], (8, 0))
        self.assertAlmostEqual(lava[2], 72467.4 + 47.077, places=6)
        self.assertAlmostEqual(lava[4], -21.5 - 84.692, places=6)
        self.assertEqual(lava[5:], (E.KINDS['sparkle'], 127, 0, 1, 1000, 14))
        self.assertEqual(report['by_kind'], {'bubbles': 2, 'sparkle': 1})
        self.assertEqual(report['by_model'], {'f/act_bm_water_parts.nif': 1, 'x/terrain_ashmire_01.nif': 1,
                                              'x/ex_lavaspark03.nif': 1})
        self.assertEqual(report['skipped'], [{'id': 'act_bm_wind_parts', 'master': 'Morrowind.esm', 'number': 13,
                                              'why': 'its model has no particle system'}])
        # the variant byte is the row's ninth field, read back as the engine reads byte 19
        back = E.read_place_table(E.place_table(rows))
        self.assertEqual(sorted((r['kind'], r['variant']) for r in back), [(5, 1), (5, 2), (6, 1)])

    def test_the_lava_river_steam_has_a_row_at_each_spark(self):
        # LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: a lava river steam outdoors (an activator; its steam the smoke table's,
        # no row here before) gets one row at each of its three spark systems' emitters, sparkle variants 3, 4 and 5,
        # turned and scaled by the placement, all with its reference; a model of the map holding fewer systems than
        # listed gets the rows it can and is named in the report; the volcano's steam is still no row. Fails before:
        # no row for the lava river steam.
        import numpy as np
        objects = {'steam_lavariver': acti('Steam_LavaRiver.NIF'), 'volcano_steam': acti('x\\ex_volcano_steam.nif'),
                   'short_sparks': acti('x\\short.nif')}
        cells = [('Morrowind.esm', {'flags': 0, 'name': '', 'refs': [
            placed(21, 'steam_lavariver', 83137.6, 20402.7, 423.0, rz=math.pi / 2, scale=2.0),
            placed(22, 'volcano_steam', 0.0, 0.0), placed(23, 'short_sparks', 100.0, 100.0)]})]
        places = [(47.077, 1.125, -84.692), (-140.749, -3.699, -86.475), (72.138, 116.504, -84.692), (60.751, 1.892, 0.0)]

        def systems(raw, N):
            out = []
            for p in (places if raw == b'steam_lavariver.nif' else places[:1]):
                m = np.eye(4)
                m[3, :3] = p
                out.append({'texture': 'tx_lavaspark', 'emitter': m})
            return out
        markers = mock.Mock()
        markers.raw.side_effect = lambda model: model.encode('ascii')
        with mock.patch.object(E, 'EditorMarkers', return_value=markers), \
                mock.patch.object(E, 'read_masters', return_value=(None, objects, None, None, cells)), \
                mock.patch.object(E, 'drawn_triangles', return_value=(0, [])), \
                mock.patch.dict(E.EMITTER_VARIANTS, {'x/short.nif': {0: ('sparkle', 3), 5: ('sparkle', 4)}}), \
                mock.patch('ghostfence_effects.particle_systems', side_effect=systems), \
                mock.patch('prepare_scenery.nif_reader', return_value=None), \
                mock.patch('world_barriers.master_lists', return_value={}):
            rows, report = E.place_rows(Path('data'))
        mine = [r for r in rows if r[10] == 21]
        self.assertEqual(sorted(r[8] for r in mine), [3, 4, 5])
        # a quarter turn (+X to -Y) of the doubled emitter (x, y, z): (2y, -2x, 2z) from the placement
        for row in mine:
            p = places[row[8] - 3]
            self.assertAlmostEqual(row[2], 83137.6 + 2 * p[1], places=4)
            self.assertAlmostEqual(row[3], 20402.7 - 2 * p[0], places=4)
            self.assertAlmostEqual(row[4], 423.0 + 2 * p[2], places=4)
            self.assertEqual(row[:2], (int(math.floor(row[2] / E.CELL)), int(math.floor(row[3] / E.CELL))))
            self.assertEqual(row[5:8] + row[9:], (E.KINDS['sparkle'], 0, -127, 2000, 21))
        self.assertEqual([(r[8], r[10]) for r in rows if r[10] == 23], [(3, 23)])
        self.assertEqual(report['by_kind'], {'sparkle': 4})
        self.assertEqual(report['by_model'], {'steam_lavariver.nif': 3, 'x/short.nif': 1})
        self.assertEqual(report['skipped'], [{'id': 'short_sparks', 'master': 'Morrowind.esm', 'number': 23,
                                              'why': 'its model has 1 particle systems, not the 2 listed'}])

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

    def test_the_bar_fails_on_the_rule_of_before(self):
        # LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72: the same fixture with the bar held on the one choice of before
        # (AW_EFX_TEST_RULE 0: efx_frame's loop up to fa1317b49, one 64 sprites) fails at the bar, so the bar decides
        import test_aga_native_source as native
        with self.assertRaises(AssertionError) as caught:
            native.NativeSourceTests().compile_run('aga_efx_test.c', [SRC / 'aw_efx_rules.c', SRC / 'aw_efx_draw.c'],
                                                   defines=('AW_EFX_TEST_RULE=0',), cflags=UBSAN)
        self.assertIn("thrown_apart: Assertion `th_bar(AW_EFX_TEST_RULE)==0' failed", str(caught.exception))


class ThrownApart(unittest.TestCase):
    """LAVA-RIVER-STEAM-SPARKS-NOT-DRAWN-72 (v0.0.72): the rows of the thrown designs (the lava sparks, the Sotha Sil
    lights' sparks) are chosen, emitted and budgeted apart from the nearest 16 rows, so the steam, smoke and mist rows
    keep their places and their sprites (the rules: tests/aga_efx_test.c thrown_apart; the game data: the replay of the
    choice over every room map and outdoor cell). Fails before: one choice of 16 for every row, one 64 sprites."""

    def test_the_game_chooses_the_thrown_rows_apart(self):
        frame = body('aw_efx_world.c', 'static void efx_frame(void)')
        self.assertIn('apart=aw_efx_apart.value!=0;', frame)
        self.assertIn('if(r->design==EFX_DESIGN_UNKNOWN)r->design=AW_EfxDesignOf(efx_table,r->kind,r->variant);', frame)
        self.assertIn('cand_thrown[cands]=(unsigned char)(apart && ds && ds->apart);', frame)
        self.assertIn('found=AW_EfxChoose(cand_d,cand_thrown,cands,apart,near_rows,thrown_rows,&thrown);', frame)
        # the thrown rows into their own sprites after the others', drawn by the two-part rule only when there are some
        self.assertIn('m=efx_emit(&efx_rows[cand_row[thrown_rows[j]]],efx_sprites+k,n+AW_EFX_SPRITES_MAX-k);', frame)
        self.assertIn('if(k>n)AW_EfxDrawApart(efx_table,efx_sprites,k,n,&v,AW_EfxWorldRule(),NULL,AW_EfxWorldPixels(),'
                      '&efx_counts);', frame)
        # a glint's row past the depth where its particles show nothing is not emitted (apart only)
        self.assertIn('(deep=AW_EfxDotDepth(ds,r->scale,xscaleshrink,yscaleshrink))>0 && z>=deep', frame)
        self.assertIn('efx_sprites=AW_TryMalloc(EFX_SPRITES*sizeof(aw_efx_sprite_t));',
                      body('aw_efx_world.c', 'static int efx_designs(void)'))
        world = code('aw_efx_world.c')
        self.assertIn('#define EFX_SPRITES (2*AW_EFX_SPRITES_MAX)', world)
        self.assertIn('r->design=EFX_DESIGN_UNKNOWN;', body('aw_efx_world.c', 'static void efx_keep(efx_row_t *r)'))
        self.assertIn('Cvar_RegisterVariable(&aw_efx_apart);', body('aw_efx_world.c', 'void AW_EfxWorldInit(void)'))
        self.assertIn('rows a frame emitting apart', body('aw_efx_world.c', 'void AW_EfxWorldStatus(void)'))
        self.assertIn('aw_efx_apart 1', E.EFX_CONFIG)
        # the thrown designs are the moving ones thrown all round: the rules set it from byte 39's ring
        rules = body('aw_efx_rules.c', 'static void efx_thrown(aw_efx_design_t *d,const aw_efx_table_t *t)')
        self.assertIn('d->apart=d->ring;', rules)
        self.assertIn('efx_thrown(d,t);', body('aw_efx_rules.c', 'int AW_EfxParse('))
        header = (SRC / 'aw_efx.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_EFX_DRAW_MAX 16', header)
        self.assertIn('#define AW_EFX_APART_MAX 4', header)
        # the setting and the rule on the page that lists the others
        demowind = (ROOT / 'docs' / 'DEMOWIND.md').read_text(encoding='utf-8')
        self.assertIn('| `aw_efx_apart` | 1 |', demowind)
        self.assertIn('`aw_efx_apart 0`', demowind)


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
        world = body('aw_efx_world.c', 'static int efx_emit(efx_row_t *r,aw_efx_sprite_t *out,int max)')
        self.assertIn('if(ds->look==AW_EFX_PUFFS)m=efx_see_through(ds,out,m);', world)
        see = body('aw_efx_world.c', 'const unsigned char *AW_EfxSeeThrough(const unsigned char rgb[3],int level)')
        self.assertIn('for(k=0;k<3;k++){base=host_basepal[i*3+k];c[k]=base+(rgb[k]-base)*mix/256;}', see)
        self.assertIn('s->table[lv][i]=(unsigned char)AW_UIColor(c[0],c[1],c[2]);', see)
        # two levels built (512 entries) for every colour; the third, the wide puffs' own (AW_EFX_SEE_44), only when asked
        self.assertIn('need=level==AW_EFX_SEE_44?768:512;', see)
        self.assertIn('while(s->built<need && see_spent<AW_EFX_SEE_STEPS){', see)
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
