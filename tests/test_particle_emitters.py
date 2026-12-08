# SPDX-License-Identifier: GPL-3.0-only
"""MESH-PARTICLE-EMITTERS and WEATHER-RAIN: the emitter sweep's kinds, the smoke table (world/smoke.aws) the engine
reads, the smoke puff sprite, and the engine's falling weather and smoke wiring (aw_atmos.c)."""
import re
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
SRC = ROOT / 'engine' / 'aga' / 'src'


def code(name):
    return re.sub(r'/\*.*?\*/', '', (SRC / name).read_text(encoding='utf-8'), flags=re.S)


class EmitterKindTests(unittest.TestCase):
    def test_the_particle_texture_decides_first(self):
        from particle_emitters import kind_of
        # a fire's spray emitter draws the fire texture, its ash emitter the fire's ash
        self.assertEqual(kind_of('SuperSpray01 Emitter', 'tx_firealpha10.tga', 'meshes/l/light_fire.nif'), 'fire')
        self.assertEqual(kind_of('ash Emitter', 'tx_fireash00.tga', 'meshes/l/light_fire.nif'), 'fire ash')
        self.assertEqual(kind_of('chimney_smoke02 Emitter', 'tx_smokealpha00a.tga', 'meshes/chimney_smoke02.nif'), 'smoke')
        self.assertEqual(kind_of('Ex_volcano_steam Emitter', 'tx_alpha_steam00.tga', 'x'), 'steam')
        self.assertEqual(kind_of('x Emitter', 'tx_waterfall_mist_01.tga', 'x'), 'spray')
        # no texture: the node, then the mesh
        self.assertEqual(kind_of('Smoke Emitter', '', 'meshes/l/light_torch_01.nif'), 'smoke')
        self.assertEqual(kind_of('Emitter', '', 'meshes/l/light_com_candle_06.nif'), 'fire')
        self.assertEqual(kind_of('Emitter', '', 'meshes/x/thing.nif'), 'other')


class SmokeTableTests(unittest.TestCase):
    def test_row_layout_matches_the_engine(self):
        from particle_emitters import SMOKE_ROW, SMOKE_MAGIC, read_smoke_table
        self.assertEqual(SMOKE_ROW.size, 26)
        self.assertIn('#define SMOKE_ROW %d' % SMOKE_ROW.size, (SRC / 'aw_atmos.c').read_text(encoding='utf-8'))
        rows = [(-3, -2, -20000.0, -14000.0, 900.0, 32, 134, 120, 40, 173, 172, 173, 1),
                (-3, -1, -20100.0, -9000.0, 800.0, 45, 209, 96, 40, 173, 172, 173, 1)]
        raw = SMOKE_MAGIC + struct.pack('<I', 2) + b''.join(SMOKE_ROW.pack(*r) for r in rows)
        got = read_smoke_table(raw)
        self.assertEqual(got[0]['cx'], -3); self.assertEqual(got[1]['cy'], -1); self.assertEqual(got[0]['rise'], 134)
        with self.assertRaisesRegex(ValueError, 'wrong shape'):
            read_smoke_table(raw[:-1])

    def test_no_game_data_gives_an_empty_table_and_no_sprite(self):
        from particle_emitters import smoke_table, smoke_sprite, read_smoke_table
        with tempfile.TemporaryDirectory() as scratch:
            raw, report = smoke_table(scratch)
            self.assertEqual(read_smoke_table(raw), []); self.assertEqual(report['rows'], 0)
            self.assertIsNone(smoke_sprite(scratch, bytes(768)))

    def test_the_puff_sprite_is_a_quake_sprite_with_thinning_frames(self):
        from PIL import Image
        import io
        import particle_emitters as P
        image = Image.new('RGBA', (64, 64), (200, 200, 200, 0))
        for x in range(64):
            for y in range(64):
                d = ((x - 32) ** 2 + (y - 32) ** 2) ** .5
                image.putpixel((x, y), (180, 180, 180, max(0, 255 - int(d * 8))))
        buf = io.BytesIO(); image.save(buf, 'TGA')
        palette = bytes(v for i in range(256) for v in (i, i, i))
        with tempfile.TemporaryDirectory() as scratch:
            (Path(scratch) / 'Textures').mkdir()
            (Path(scratch) / 'Textures' / (P.SMOKE_SPRITE_TEXTURE + '.tga')).write_bytes(buf.getvalue())
            raw = P.smoke_sprite(scratch, palette)
        self.assertEqual(raw[:8], b'IDSP\x01\x00\x00\x00')
        size, frames = P.SMOKE_SPRITE_SIZE, P.SMOKE_SPRITE_FRAMES
        self.assertEqual(struct.unpack_from('<i', raw, 24)[0], frames)
        self.assertEqual(len(raw), 36 + frames * (20 + size * size))
        shown = [sum(1 for b in raw[36 + k * (20 + size * size) + 20:36 + (k + 1) * (20 + size * size)] if b != 255)
                 for k in range(frames)]
        self.assertGreater(shown[0], 0)
        self.assertEqual(shown, sorted(shown, reverse=True))      # each frame keeps fewer texels: the puff thins


def _puff_frames(top, texture='tx_test_puff'):
    """The frames smoke_sprite makes of a round puff whose alpha is TOP over its core and falls to 0 at its rim, and the
    resized texture's (indices, alpha) beside them (the core keeps TOP after the resize)."""
    from PIL import Image
    import io
    import particle_emitters as P
    image = Image.new('RGBA', (64, 64), (200, 200, 200, 0))
    for x in range(64):
        for y in range(64):
            d = ((x - 32) ** 2 + (y - 32) ** 2) ** .5
            image.putpixel((x, y), (180, 180, 180, top if d < 6 else max(0, int(top * (1 - (d - 6) / 26)))))
    buf = io.BytesIO(); image.save(buf, 'TGA')
    palette = bytes(v for i in range(256) for v in (i, i, i))
    with tempfile.TemporaryDirectory() as scratch:
        (Path(scratch) / 'Textures').mkdir()
        (Path(scratch) / 'Textures' / (texture + '.tga')).write_bytes(buf.getvalue())
        raw = P.smoke_sprite(scratch, palette, texture=texture)
    size = P.SMOKE_SPRITE_SIZE
    small = image.resize((size, size), Image.Resampling.BOX)
    pal = Image.new('P', (1, 1)); pal.putpalette(palette)
    indices = small.convert('RGB').quantize(palette=pal, dither=Image.Dither.NONE).tobytes()
    frames = [raw[36 + k * (20 + size * size) + 20:36 + (k + 1) * (20 + size * size)]
              for k in range(P.SMOKE_SPRITE_FRAMES)]
    return frames, indices, small.tobytes()[3::4]


class PuffFramesTests(unittest.TestCase):
    """PUFF-FRAMES-PAST-TEXTURE-ALPHA-72: the puff's frames thin by shares of the texture's own most opaque texel. The
    game's steam texture tops out at alpha 68 and its smoke texture at 119; with the fixed cuts (40, 90, 140, 190) the
    steam kept texels in its first frame only and the smoke in its first two, so a puff vanished part way up."""

    def test_a_faint_texture_keeps_texels_in_every_frame_and_thins(self):
        for top in (68, 119):
            frames, _, alpha = _puff_frames(top)
            self.assertEqual(max(alpha), top)
            shown = [sum(1 for b in f if b != 255) for f in frames]
            self.assertTrue(all(n > 0 for n in shown), 'a frame without a texel at a texture top of %d: %s' % (top, shown))
            self.assertEqual(shown, sorted(shown, reverse=True))
            self.assertGreater(shown[0], shown[-1])

    def test_a_texture_reaching_255_keeps_the_frames_of_before(self):
        import particle_emitters as P
        frames, indices, alpha = _puff_frames(255)
        self.assertEqual(max(alpha), 255)
        for cut, got in zip(P.SMOKE_SPRITE_CUTS, frames):     # the fixed cuts of before, as alphas
            self.assertEqual(got, bytes(i if a > cut and i != 255 else 255 for i, a in zip(indices, alpha)))

    def test_the_cuts_follow_the_texture_top(self):
        import particle_emitters as P
        frames, indices, alpha = _puff_frames(68)
        top = max(alpha)
        for share, got in zip(P.SMOKE_SPRITE_CUTS, frames):
            cut = share * top / 255.0
            self.assertEqual(got, bytes(i if a > cut and i != 255 else 255 for i, a in zip(indices, alpha)))


# the colour keys of the game's emitters (read on the game data, 7 December 2026): the chimneys', the lava vents' and the
# volcanoes' steam start black and opaque and end white and clear; the torches' and the fire pits' stay at 0.3 grey
CHIMNEY_KEYS = [(0.0, (0.0, 0.0, 0.0, 1.0)), (0.05, (0.5, 0.5, 0.5, 0.5)), (1.0, (1.0, 1.0, 1.0, 0.0))]
TORCH_KEYS = [(0.0, (0.3, 0.3, 0.3, 1.0)), (0.5, (0.3, 0.3, 0.3, 0.5)), (1.0, (0.3, 0.3, 0.3, 0.0))]


class EmitterColourTests(unittest.TestCase):
    """SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: a smoke table row carries the colour its emitter's particles show in the
    original, its texture's alpha-weighted mean times its colour keys' over the life (each moment weighted by the keys'
    alpha); before, the texture's mean alone, every row of a texture alike, and the engine read none of it."""

    def test_the_keys_colour_weighted_by_their_alpha(self):
        from particle_emitters import key_colour
        self.assertEqual(key_colour([]), (1.0, 1.0, 1.0))                  # no keys: the texture's own colour
        self.assertEqual(key_colour(None), (1.0, 1.0, 1.0))
        for v in key_colour(TORCH_KEYS):
            self.assertAlmostEqual(v, 0.3)
        # the chimneys': the exact integral is (1/120 + 19/120) / (3/80 + 19/80) = 0.6061 (the opaque black start
        # weighs more than the clear white end)
        for v in key_colour(CHIMNEY_KEYS):
            self.assertAlmostEqual(v, 20 / 33, places=2)
        # keys whose alpha is 0 throughout: their plain mean
        for v, want in zip(key_colour([(0.0, (0.2, 0.4, 0.6, 0.0)), (1.0, (0.2, 0.4, 0.6, 0.0))]), (0.2, 0.4, 0.6)):
            self.assertAlmostEqual(v, want)
        # one key: that colour all the life
        for v, want in zip(key_colour([(0.0, (0.1, 0.5, 0.9, 1.0))]), (0.1, 0.5, 0.9)):
            self.assertAlmostEqual(v, want)

    def test_the_emitters_colour(self):
        from particle_emitters import emitter_colour
        # the game's: the chimneys' smoke texture (mean 173, 172, 173), the torches' (163, 163, 164), the steam's
        self.assertEqual(emitter_colour((173, 172, 173), CHIMNEY_KEYS), (105, 104, 105))
        self.assertEqual(emitter_colour((163, 163, 164), TORCH_KEYS), (49, 49, 49))
        self.assertEqual(emitter_colour((247, 246, 247), CHIMNEY_KEYS), (150, 149, 150))
        self.assertEqual(emitter_colour((218, 102, 0), []), (218, 102, 0))   # no keys: the texture's mean

    def test_the_table_rows_carry_the_emitters_colour(self):
        import numpy as np
        from unittest import mock
        import particle_emitters as P
        smoke = {'node': 'x Emitter', 'kind': 'smoke', 'texture': 'tx_smokealpha00a', 'size': 30.0, 'rise': 200.0,
                 'rate': 25.0, 'lifetime': 2.0, 'colours': CHIMNEY_KEYS}
        torch = dict(smoke, texture='tx_smokealpha00', colours=TORCH_KEYS)
        steam = dict(smoke, kind='steam', texture='tx_alpha_steam00')
        plain = dict(smoke, colours=[])                                     # the chimneys' texture, no keys
        points = {'meshes/a.nif': [('smoke', (0.0, 0.0, 10.0), smoke), ('smoke', (0.0, 0.0, 20.0), plain)],
                  'meshes/b.nif': [('smoke', (0.0, 0.0, 5.0), torch), ('steam', (0.0, 0.0, 0.0), steam)]}
        refs = [('meshes/a.nif', 0, 0, {'position': (100.0, 200.0, 300.0)}),
                ('meshes/b.nif', 1, 0, {'position': (9000.0, 10.0, 0.0)})]
        means = {'tx_smokealpha00a': (173, 172, 173), 'tx_smokealpha00': (163, 163, 164),
                 'tx_alpha_steam00': (247, 246, 247)}
        with mock.patch.object(P, '_sources', return_value=([], {m: Path(m) for m in points})), \
                mock.patch.object(P, 'placements', return_value=({}, None)), \
                mock.patch.object(P, '_placed_refs', return_value=refs), \
                mock.patch.object(P, '_read', return_value=b'.' + P._PARTICLE_MARK), \
                mock.patch.object(P, 'emitter_points', side_effect=lambda raw, N, kinds, model: points[model]), \
                mock.patch.object(P, 'texture_colour', side_effect=lambda files, name: means[name]), \
                mock.patch('prepare_scenery.nif_reader', return_value=None), \
                mock.patch('prepare_scenery.reference_rotation', return_value=np.eye(3)):
            raw, report = P.smoke_table('data')
        got = [(r['z'], r['kind'], (r['r'], r['g'], r['b'])) for r in P.read_smoke_table(raw)]
        self.assertEqual(got, [(310.0, 1, (105, 104, 105)), (320.0, 1, (173, 172, 173)),   # a: by cell, then place
                               (0.0, 2, (150, 149, 150)), (5.0, 1, (49, 49, 49))])
        self.assertEqual(report['textures'], {k: list(v) for k, v in sorted(means.items())})
        self.assertEqual(report['colours'], [('tx_alpha_steam00', 150, 149, 150), ('tx_smokealpha00', 49, 49, 49),
                                             ('tx_smokealpha00a', 105, 104, 105), ('tx_smokealpha00a', 173, 172, 173)])

    def test_the_emitters_keys_are_read_from_the_model(self):
        import particle_emitters as P

        class Key:
            def __init__(self, time, rgba):
                self.time = time
                self.value = type('C', (), dict(zip('rgba', rgba)))()

        class NiParticleColorModifier:
            def __init__(self, keys, after=None):
                self.color_data = type('D', (), {'data': type('K', (), {'keys': keys})()})()
                self.next_modifier = after

        class NiGravity:
            def __init__(self, after=None):
                self.next_modifier = after
        block = type('B', (), {'particle_extra': NiGravity(NiParticleColorModifier([Key(0.0, (0.0, 0.0, 0.0, 1.0)),
                                                                                    Key(1.0, (1.0, 1.0, 1.0, 0.0))]))})()
        self.assertEqual(P.colour_keys(block), [(0.0, (0.0, 0.0, 0.0, 1.0)), (1.0, (1.0, 1.0, 1.0, 0.0))])
        self.assertEqual(P.colour_keys(type('B', (), {'particle_extra': NiGravity()})()), [])
        self.assertEqual(P.colour_keys(object()), [])


class AtmosWiringTests(unittest.TestCase):
    def test_engine_wiring(self):
        atmos = code('aw_atmos.c')
        self.assertIn('static cvar_t aw_atmos={"aw_atmos","2",true};', atmos)    # smoke on, falling weather off
        self.assertIn('kind=AW_WeatherFalling(&strength);', atmos)
        self.assertIn('AW_FxParticles(at,n,half,vel,rand_v,life,r,g,b,0);', atmos)
        # SOL-WEATHER-SKY-SNOW-68: snow and blizzards fall in the Snow box (Morrowind.ini [Weather Snow] Snow Diameter
        # 800, Height 400 to 700, a quarter here), and a blizzard's flakes blow along its wind, not a fixed drift
        # (v0.0.70, WEATHER-RAIN-67: the ash's form 3, the original's fast specks, falls in the rain's box)
        self.assertIn('if(kind==AW_PRECIP_SNOW || kind==AW_PRECIP_BLIZZARD || (ashfall && ashfall<3)){\n'
                      '        low=SNOW_LOW;high=SNOW_HIGH;half=SNOW_HALF_WIDTH;', atmos)
        self.assertIn('#define SNOW_HALF_WIDTH 100.0f', atmos)
        self.assertIn('vel[0]=dir[0]*BLIZZARD_WIND;vel[1]=dir[1]*BLIZZARD_WIND;', atmos)
        self.assertNotIn('vel[0]=18;vel[1]=8;', atmos)
        # BLIGHT-WIND-SPRITES-68: the storms' ash as the blizzard's falling snow, a comparison switch that is off by
        # default (the ash of before), grey in an ash storm and brown in a blight storm, listed under dbg
        self.assertIn('static cvar_t aw_ashfall={"aw_ashfall","0"};', atmos)
        self.assertIn('ashfall=kind==AW_PRECIP_ASH && aw_ashfall.value>=1?(aw_ashfall.value>=3?3:aw_ashfall.value>=2?2:1):0;',
                      atmos)
        self.assertIn('const int *c=AW_WeatherCurrent()==AW_WEATHER_BLIGHT?blight_brown:ash_grey;', atmos)
        self.assertIn('vel[0]=dir[0]*60;vel[1]=dir[1]*60;vel[2]=-6;rand_v=10;r=120;g=92;b=74;', atmos)   # 0: as before
        self.assertIn('Cvar_RegisterVariable(&aw_ashfall);', atmos)
        commands = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('VIDEO|ashfall|aw_ashfall|0..3 (not saved, default 0', commands)
        # SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72: the puffs are the effect kinds' sprites, see-through in the row's colour
        # (tests/test_effect_kinds.py holds the drawing), no longer opaque temporary sprite entities
        self.assertIn('AW_EfxDraw(smoke_table,smoke_sprites,n,&v,AW_EfxWorldPixels(),&smoke_counts);', atmos)
        self.assertNotIn('AW_FxSprite(smoke_model', atmos)
        self.assertIn('!R_SkyExterior()', atmos)
        self.assertIn('AW_AtmosUpdate ();', (SRC / 'cl_main.c').read_text(encoding='utf-8'))
        self.assertIn('AW_AtmosInit();', (SRC / 'r_sky.c').read_text(encoding='utf-8'))
        self.assertIn('aw_atmos.c', (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8'))
        weather = code('aw_weather.c')
        self.assertIn('falling=AW_WeatherPrecip(state.current,state.next,state.progress,&falling_strength);', weather)
        from prepare_world_ui import WORLD_UI_FILES, OPTIONAL_WORLD_UI_FILES
        self.assertIn('smoke.aws', WORLD_UI_FILES); self.assertIn('smoke.spr', OPTIONAL_WORLD_UI_FILES)
        self.assertIn('"world/smoke.aws"', (SRC / 'aw_atmos.c').read_text(encoding='utf-8'))
        self.assertIn('"world/smoke.spr"', (SRC / 'aw_atmos.c').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
