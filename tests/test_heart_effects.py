# SPDX-License-Identifier: GPL-3.0-only
"""A skeletal actor's effect parts drawn beside its opaque skin (tools/actor_effects.py, engine aw_actorfx.c;
HEART-OF-LORKHAN-LOOK-62, HEART-EFFECT-SHELLS-OPAQUE-64, HEART-DEATH-LIGHT-BURST-MISSING-72).

Synthetic data only (no game files): a model built here with the Heart of Lorkhan's three kinds of effect part, each
timed by its own controller as the Heart's are: a see-through additive shell (material alpha 0.6) shown by its node's
visibility keys with a scrolling texture; a card that always faces the view (a billboard node) at material alpha 0
brought in by its alpha keys; and a particle system that throws its count between two times. Checked: the parts
found with their kinds, textures and places; on every table frame the shell's frame follows its texture scroll and is
not drawn where its visibility keys hide it, the card's fade frame follows its alpha keys and is not drawn at 0, the
burst's share out grows over its emission window only; the record and sprite read back as the engine reads them (here
and in the engine's own rules, aw_actorfx_rules.c, compiled natively); the resident worker writes them beside the model
and names the record in the layout; the image step knows the record's format; and the engine wiring (default on, the
frame's call after the shared effect path's, the layout reader's hook, the burst on the magic effects' particle rule,
only sqrt from the maths library)."""
import io
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
# src before tools: tools/mwad.py must not shadow the src/mwad package (TEST-WORKER-SYSPATH-32)
for p in (ROOT / 'tests', ROOT / 'tools', ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def _chain(owner, items, attr):
    for a, b in zip(items, items[1:]):
        setattr(a, 'next_' + attr, b)
    setattr(owner, attr, items[0] if items else None)


def _node(N, name, children, kind=None, at=(0.0, 0.0, 0.0)):
    n = (kind or N.NiNode)()
    n.name = name
    n.translation.x, n.translation.y, n.translation.z = at
    n.num_children = len(children)
    n.children.update_size()
    for i, c in enumerate(children):
        n.children[i] = c
    return n


def _properties(N, owner, texture, alpha, controllers=()):
    material = N.NiMaterialProperty()
    material.alpha = alpha
    _chain(material, list(controllers), 'controller')
    tex = N.NiTexturingProperty()
    tex.has_base_texture = True
    source = N.NiSourceTexture()
    source.use_external = 1
    source.file_name = texture
    tex.base_texture.source = source
    blend = N.NiAlphaProperty()
    blend.flags = 13                    # blending on, destination ONE: additive, as the Heart's effects
    owner.num_properties = 3
    owner.properties.update_size()
    for i, prop in enumerate((material, tex, blend)):
        owner.properties[i] = prop


def _shape(N, name, corners, triangles):
    shape = N.NiTriShape()
    shape.name = name
    data = N.NiTriShapeData()
    data.num_vertices = len(corners)
    data.has_vertices = True
    data.vertices.update_size()
    for v, c in zip(data.vertices, corners):
        v.x, v.y, v.z = c
    data.num_uv_sets = 1
    data.has_uv = True
    data.uv_sets.update_size()
    for uv, c in zip(data.uv_sets[0], corners):
        uv.u, uv.v = (c[0] + c[1]) / 40.0 + 0.5, c[2] / 40.0 + 0.5
    data.num_triangles = len(triangles)
    data.num_triangle_points = 3 * len(triangles)
    data.has_triangles = True
    data.triangles.update_size()
    for t, c in zip(data.triangles, triangles):
        t.v_1, t.v_2, t.v_3 = c
    shape.data = data
    return shape


def _float_keys(N, keys):
    d = N.NiFloatData()
    d.data.num_keys = len(keys)
    d.data.interpolation = 1
    d.data.keys.update_size()
    for key, (t, v) in zip(d.data.keys, keys):
        key.time, key.value = t, v
    return d


def model():
    """Root -> Shell (visibility keys: shown 1.0 to 2.0) -> Tri Shell (an octahedron of radius 20 at z 80, material
    alpha 0.6, its texture scrolled one turn each way from 1.0 to 2.0); Board (a billboard at z 80) -> Tri Glow (a
    quad, material alpha 0, its alpha keys 0 at 2.0, 1 at 2.5, 0 at 3.0); burst1 -> Particles (50 particles thrown
    every way from 1.0 to 1.5, speed 100, life 1)."""
    from prepare_scenery import nif_reader
    N = nif_reader()
    d = N.Data(version=0x04000002)
    oct_ = [(20, 0, 80), (-20, 0, 80), (0, 20, 80), (0, -20, 80), (0, 0, 100), (0, 0, 60)]
    faces = [(4, 0, 2), (4, 2, 1), (4, 1, 3), (4, 3, 0), (5, 2, 0), (5, 1, 2), (5, 3, 1), (5, 0, 3)]
    shell = _shape(N, b'Tri Shell', oct_, faces)
    _properties(N, shell, b'fx_shell.tga', 0.6)
    uv = N.NiUVController()
    uv.flags, uv.frequency, uv.start_time, uv.stop_time = 12, 1.0, 1.0, 2.0
    uvd = N.NiUVData()
    for g in range(4):
        group = uvd.uv_groups[g]
        group.num_keys = 2 if g < 2 else 0
        group.interpolation = 1
        group.keys.update_size()
        for key, (t, v) in zip(group.keys, [(1.0, 0.0), (2.0, 1.0)]):
            key.time, key.value = t, v
    uv.data = uvd
    _chain(shell, [uv], 'controller')
    shell_node = _node(N, b'Shell', [shell])
    vis = N.NiVisController()
    vis.flags, vis.frequency, vis.start_time, vis.stop_time = 12, 1.0, 0.0, 2.0
    vd = N.NiVisData()
    vd.num_keys = 3
    vd.keys.update_size()
    for key, (t, v) in zip(vd.keys, [(0.0, 0), (1.0, 1), (2.0, 0)]):
        key.time, key.value = t, v
    vis.data = vd
    _chain(shell_node, [vis], 'controller')
    quad = _shape(N, b'Tri Glow', [(-10, -10, 0), (10, -10, 0), (10, 10, 0), (-10, 10, 0)], [(0, 1, 2), (0, 2, 3)])
    fade = N.NiAlphaController()
    fade.flags, fade.frequency, fade.start_time, fade.stop_time = 12, 1.0, 2.0, 3.0
    fade.data = _float_keys(N, [(2.0, 0.0), (2.5, 1.0), (3.0, 0.0)])
    _properties(N, quad, b'fx_glow.tga', 0.0, [fade])
    board = _node(N, b'Board', [quad], N.NiBillboardNode, at=(0.0, 0.0, 80.0))
    board.flags = 10
    particles = N.NiAutoNormalParticles()
    particles.name = b'Particles'
    pc = N.NiParticleSystemController()
    pc.flags, pc.frequency, pc.start_time, pc.stop_time = 12, 1.0, 0.0, 3.0
    pc.speed, pc.speed_random, pc.size = 100.0, 0.0, 10.0
    pc.vertical_direction, pc.vertical_angle, pc.horizontal_direction, pc.horizontal_angle = 1.571, 1.571, 0.0, 3.142
    pc.emit_start_time, pc.emit_stop_time, pc.emit_rate = 1.0, 1.5, 100.0
    pc.lifetime, pc.lifetime_random, pc.num_particles = 1.0, 0.0, 50
    pc.particles.update_size()
    _chain(particles, [pc], 'controller')
    _properties(N, particles, b'fx_spark.tga', 1.0)
    burst = _node(N, b'burst1', [particles], at=(0.0, 0.0, 80.0))
    pc.emitter = burst
    root = _node(N, b'Root', [shell_node, board, burst])
    d.roots = [root]
    s = io.BytesIO()
    d.write(s)
    return N, s.getvalue()


def textures():
    """Each texture an 8x8 RGBA picture: the shell's a bright orange checker, the glow's white fading out from the
    middle, the spark's yellow."""
    y, x = np.mgrid[0:8, 0:8]
    shell = np.zeros((8, 8, 4))
    shell[..., :3] = [255, 140, 40]
    shell[..., 3] = np.where((x + y) % 2, 255, 60)
    glow = np.zeros((8, 8, 4))
    glow[..., :3] = 255
    glow[..., 3] = np.clip(255 - 60 * np.hypot(x - 3.5, y - 3.5), 0, 255)
    spark = np.zeros((8, 8, 4))
    spark[..., :3] = [255, 230, 90]
    spark[..., 3] = 255
    return {'fx_shell.tga': shell, 'fx_glow.tga': glow, 'fx_spark.tga': spark}


def palette():
    """A palette of 256 greys and colours: every 8th level of red, green and blue."""
    pal = [(r, g, b) for r in range(0, 256, 51) for g in range(0, 256, 51) for b in range(0, 256, 51)]
    pal += [(v, v, v) for v in range(0, 256, 6)][:256 - len(pal)]
    return bytes(c for rgb in pal[:256] for c in rgb)


class Assets:
    def texture(self, name):
        return textures()[name]


TIMES = [i / 8.0 for i in range(0, 25)]        # 0 .. 3 s, 8 table frames a second
MODEL = 'progs/c_0123456789ab_k.mdl'


def baked():
    import actor_effects as A
    N, raw = model()
    return A, A.bake(N, Assets(), palette(), raw, TIMES, MODEL)


class PartTests(unittest.TestCase):
    def test_the_three_kinds_are_found_with_their_places(self):
        import actor_effects as A
        N, raw = model()
        parts, lost = A.model_parts(N, raw)
        self.assertEqual(lost, [])
        self.assertEqual([(p['name'], p['kind'], p['texture']) for p in parts],
                         [('Tri Shell', 'shell', 'fx_shell.tga'), ('Tri Glow', 'glow', 'fx_glow.tga'),
                          ('burst1', 'burst', 'fx_spark.tga')])
        shell, glow, burst = parts
        self.assertAlmostEqual(shell['material_alpha'], 0.6, places=5)
        np.testing.assert_allclose(shell['centre'], [0, 0, 80])
        self.assertAlmostEqual(shell['radius'], 20.0, places=4)
        self.assertTrue(glow['billboard'])
        np.testing.assert_allclose(glow['centre'], [0, 0, 80])
        np.testing.assert_allclose(burst['centre'], [0, 0, 80])
        self.assertEqual((burst['emitter']['count'], burst['emitter']['start'], burst['emitter']['stop']), (50, 1.0, 1.5))

    def test_each_controller_times_its_part(self):
        import actor_effects as A
        N, raw = model()
        shell, glow, burst = A.model_parts(N, raw)[0]
        self.assertEqual([A._shown(shell, t) for t in (0.5, 1.0, 1.5, 1.99, 2.0, 2.5)],
                         [False, True, True, True, False, False])
        self.assertEqual(A.phase_of(*A.shell_offset(shell, 1.0)), (0, 0))
        self.assertEqual(A.phase_of(*A.shell_offset(shell, 1.5)), (3, 3))     # half a turn: step 3 of 6
        self.assertAlmostEqual(A.glow_alpha(glow, 2.25), 0.5, places=5)
        self.assertEqual([A.fade_of(A.glow_alpha(glow, t)) for t in (2.0, 2.05, 2.25, 2.5, 3.0)],
                         [None, None, 2, 0, None])
        self.assertEqual([A.burst_share(burst, t) for t in (0.5, 1.0, 1.25, 1.5, 2.5)], [0.0, 0.0, 0.5, 1.0, 1.0])


class RecordTests(unittest.TestCase):
    def test_rows_follow_the_controllers_on_every_table_frame(self):
        A, out = baked()
        rec = A.read_record(out['record'][1])
        self.assertEqual((rec['frames'], len(rec['parts']), rec['sprite']), (len(TIMES), 3, A.sprite_path(MODEL)))
        shell, glow, burst = rec['parts']
        hidden = [i for i, t in enumerate(TIMES) if not 1.0 <= t < 2.0]
        self.assertTrue(all(shell['row'][i] == A.HIDDEN for i in hidden))
        shown = [shell['row'][i] for i, t in enumerate(TIMES) if 1.0 <= t < 2.0]
        self.assertNotIn(A.HIDDEN, shown)
        self.assertGreater(len(set(shown)), 3)              # the scroll's steps are frames of their own
        self.assertEqual(shell['count'], len(set(shown)))
        # the card: drawn only while its alpha keys hold it up, its brightest frame at the peak
        drawn = [TIMES[i] for i, b in enumerate(glow['row']) if b != A.HIDDEN]
        self.assertEqual((min(drawn), max(drawn)), (2.125, 2.875))
        peak = glow['row'][TIMES.index(2.5)]
        self.assertEqual(glow['row'][TIMES.index(2.25)] != peak, True)
        # the burst: 0 before its window, 255 from its end, rising inside it
        self.assertEqual([burst['row'][TIMES.index(t)] for t in (0.875, 1.0, 1.25, 1.5, 3.0)], [0, 0, 128, 255, 255])
        self.assertEqual((burst['kind'], burst['count'], burst['flags']), (A.BURST, 50, 0))
        self.assertAlmostEqual(burst['speed'], 100 * A.SCALE, places=3)
        self.assertAlmostEqual(burst['life'], 1.0, places=3)
        np.testing.assert_allclose(shell['offset'], [0, 0, 80 * A.SCALE], atol=1 / 16.0)
        self.assertAlmostEqual(shell['push'], 20 * A.PUSH * A.SCALE, delta=1 / 16.0)
        self.assertGreater(shell['width'], 40 * A.SCALE)    # the whole orb in its sprite

    def test_the_sprite_reads_as_the_engine_reads_it(self):
        A, out = baked()
        frames, side = A.read_sprite(out['sprite'][1])
        rec = A.read_record(out['record'][1])
        self.assertEqual((frames, side), (rec['sprite_frames'], A.SIDE))
        used = {b for p in rec['parts'] if p['kind'] == A.SPRITE for b in p['row'] if b != A.HIDDEN}
        self.assertEqual(used, set(range(frames)))          # every frame drawn, no frame wasted
        raw = out['sprite'][1]

        def share(k):
            at = A.IDSP_HEAD + k * (A.IDSP_FRAME + side * side) + A.IDSP_FRAME
            return float((np.frombuffer(raw, np.uint8, side * side, at) != A.HIDDEN).mean())
        shell, glow, _burst = rec['parts']
        for k in {b for b in shell['row'] if b != A.HIDDEN}:
            # see-through at its material alpha 0.6: at most 0.6 of the texels drawn (the ordered dither), never none
            self.assertTrue(0.002 < share(k) <= 0.63, (k, share(k)))
        # the card thins out as its alpha keys fade it: full at 2.5 s, 0.5 at 2.25 s, 0.25 at 2.125 s
        full, half, faint = (share(glow['row'][TIMES.index(t)]) for t in (2.5, 2.25, 2.125))
        self.assertTrue(full > half > faint > 0.002, (full, half, faint))
        self.assertEqual(out['layout_word'], '*progs/c_0123456789ab_k.afx')

    def test_a_model_without_effect_parts_has_no_record(self):
        import actor_effects as A
        from prepare_scenery import nif_reader
        N = nif_reader()
        d = N.Data(version=0x04000002)
        root = N.NiNode()
        root.name = b'Root'
        d.roots = [root]
        s = io.BytesIO()
        d.write(s)
        self.assertIsNone(A.bake(N, Assets(), palette(), s.getvalue(), TIMES, MODEL))

    def test_a_damaged_record_is_refused(self):
        A, out = baked()
        raw = out['record'][1]
        for bad in (raw[:-1], b'XXXX' + raw[4:], raw[:4] + b'\x02' + raw[5:]):
            with self.assertRaises(ValueError):
                A.read_record(bad)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
class EngineRuleTests(unittest.TestCase):
    def test_the_engine_reads_the_record_and_its_sprite(self):
        import test_aga_native_source as native
        A, out = baked()
        with tempfile.TemporaryDirectory() as tmp:
            rec, spr = Path(tmp) / 'heart.afx', Path(tmp) / 'heart_fx.spr'
            rec.write_bytes(out['record'][1])
            spr.write_bytes(out['sprite'][1])
            native.NativeSourceTests().compile_run('aga_actorfx_rules_test.c', [SRC / 'aw_actorfx_rules.c'],
                                                   cflags=UBSAN, arguments=(str(rec), str(spr)))


class ResidentTests(unittest.TestCase):
    def test_the_resident_worker_writes_the_record_beside_the_model(self):
        import creature_residents as cr
        import creature_tables
        layout = 'idle:0:20:0.0418 death:30:40:0.0418'
        fx = {'record': ('progs/c_abc_k.afx', b'AWAF record'), 'sprite': ('progs/c_abc_k_fx.spr', b'IDSP sprite'),
              'layout_word': '*progs/c_abc_k.afx', 'parts': [{'name': 'Tri fire', 'kind': 'shell'}], 'lost': [],
              'bytes': {'record': 11, 'sprite': 11, 'sprite_frames': 21, 'side': 64}}
        out = {'table': b'AWSK', 'model': b'model', 'layout': layout, 'effects': fx,
               'report': {'faces': 480, 'frames': 70, 'table': 'progs/k_abc.awsk', 'table_bytes': 4,
                          'groups': ['idle', 'death1'], 'model': 'progs/c_abc_k.mdl', 'scaled_bones': {},
                          'model_sha256': 'm', 'table_sha256': 't',
                          'effects_left_out': [{'shape': 'Tri fire', 'triangles': 180}]}}
        app = {'id': 'heart_akulakhan', 'name': 'Heart', 'kind': 'CREA', 'mesh': 'r/heart_akulakhan.nif',
               'method': 'skeletal', 'biped': False}
        with mock.patch.object(creature_tables, 'unit', return_value=(app['mesh'], out, None)):
            _ident, _raw, record = cr.safe_bake(('data', b'pal', app))
        files = dict(record['_files'])
        self.assertEqual(files['progs/c_abc_k.anm'], (layout + ' *progs/c_abc_k.afx\n').encode('ascii'))
        self.assertEqual((files['progs/c_abc_k.afx'], files['progs/c_abc_k_fx.spr']), (b'AWAF record', b'IDSP sprite'))
        self.assertEqual((record['effects']['record'], record['effects']['sprite_frames']), ('progs/c_abc_k.afx', 21))
        # the idle layout still reads its idle: the word is skipped by every layout reader
        self.assertEqual(cr.idle_layout(files['progs/c_abc_k.anm'].decode()), (0, 20, 0.0418))
        import actor_frames
        groups, mover = actor_frames.parse(files['progs/c_abc_k.anm'].decode())
        self.assertEqual((set(groups), mover), ({'idle', 'death'}, None))

    def test_the_table_worker_bakes_the_parts_it_left_out(self):
        import inspect
        import creature_tables as T
        for worker in (T.unit, T.library_unit):
            source = inspect.getsource(worker)
            self.assertIn("out['effects'] = effects(N, assets, palette, rig, report, hum, model_path(mesh))", source)
        with self.assertRaisesRegex(ValueError, 'humanoid table'):
            T.effects(None, None, None, mock.Mock(model='m.nif'), {}, ('table',), MODEL)

    def test_a_model_on_the_shared_table_keeps_its_skeletal_bake(self):
        """DREMORA-SKELETAL-LOST-76: the v0.0.76-dev4 build refused the Dremora's skeletal bake (effect parts on the shared
        humanoid table) and fell back to the 16-frame bake with more open seams, which the outer-hull check stopped. On the
        shared table the parts stay left out, as before: the worker calls effects() only for a model on a table of its
        own (the old worker called it for every model and fails this)."""
        import inspect
        import creature_tables as T
        for worker in (T.unit, T.library_unit):
            source = inspect.getsource(worker)
            i = source.index("out['effects'] = effects(")
            self.assertIn('if hum is None:', source[max(0, i - 160):i], worker.__name__)

    def test_the_image_step_knows_the_record(self):
        import image_size_report
        import sky_palette_overlay
        self.assertIn('.afx', sky_palette_overlay.OPAQUE)
        self.assertEqual(sky_palette_overlay.unknown_formats(['progs/c_abc_k.afx', 'progs/c_abc_k_fx.spr']), [])
        self.assertIn('.afx', image_size_report.KINDS['models'])


class EngineWiringTests(unittest.TestCase):
    def code(self, name):
        return (SRC / name).read_text(encoding='utf-8')

    def test_default_on_and_free_where_no_model_has_effects(self):
        fx = self.code('aw_actorfx.c')
        self.assertIn('cvar_t aw_actorfx={"aw_actorfx","1",true};', fx)
        self.assertIn('if(!listening)return;', fx)                  # no record named this level: nothing at all
        self.assertIn('aw_anim_layout_hook=layout;', fx)
        self.assertIn('aw_anim_level_hook=level;', fx)
        anim = self.code('aw_anim.c')
        self.assertIn('if(aw_anim_layout_hook)aw_anim_layout_hook(m,(const char *)text);', anim)
        self.assertIn('if(aw_anim_level_hook)aw_anim_level_hook();', anim)
        main = self.code('cl_main.c')
        self.assertLess(main.index('AW_AtmosUpdate ();'), main.index('AW_ActorFxUpdate ();'))
        self.assertIn('AW_ActorFxInit();', self.code('aw_debug.c'))
        make = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn(' aw_actorfx_rules.c aw_actorfx.c ', make)

    def test_bursts_on_the_magic_particle_rule_and_sprites_on_the_shared_path(self):
        fx = self.code('aw_actorfx.c')
        # a shell's card at the angle its silhouette covers from the view (aw_actorfx_rules.c AW_AfxCardWidth)
        self.assertIn('w=AW_AfxCardWidth(p->width*s[0],p->push*s[0],len,&step);', fx)
        self.assertIn('frame_sprites+=AW_FxSprite(m->sprite,at,w,b);', fx)
        self.assertIn('frame_particles+=AW_FxEmit(&m->em[k],at,n);', fx)
        self.assertIn('Mod_LoadSpriteInto(m->sprite,bump,&b)', fx)  # its own block, never the Hunk
        magic = self.code('aw_magic.c')
        self.assertIn('for(;started<n && free_particles;started++)particle(e,centre,&world);', magic)

    def test_only_sqrt_from_the_maths_library_and_no_float_scanner(self):
        import re
        for name in ('aw_actorfx.c', 'aw_actorfx_rules.c'):
            code = self.code(name)
            calls = set(re.findall(r'\b(sqrtf?|sinf?|cosf?|tanf?|atan2f?|powf?|expf?|logf?|floorf?|ceilf?|fabsf?|'
                                   r'fmodf?|atof|strtod|strtof|sscanf|scanf)\s*\(', code))
            self.assertLessEqual(calls, {'sqrt'}, name)


if __name__ == '__main__':
    unittest.main()
