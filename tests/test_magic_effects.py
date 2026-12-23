# SPDX-License-Identifier: GPL-3.0-only
"""Magic effects as Quake sprites and particles (docs/MAGIC_EFFECTS.md): the image step's import
(tools/prepare_magic.py) on synthetic data, the engine's table rules (aw_magic_rules.c) on the same table, and the
engine wiring (aw_magic.c: default off, dbg cast, after the beams)."""
import math
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'engine' / 'aga' / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
import prepare_magic as M  # noqa: E402

UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']
RAMP = [[255 - 10 * i, 120, 40] for i in range(8)]


def emitter(**changes):
    e = {'count': 20, 'size': 4.5, 'life': 0.5, 'life_rand': 0.1, 'speed': 3.75, 'speed_rand': 1, 'axis': [0, 0, 1],
         'spread': 0.5, 'gravity': 0, 'start': 0, 'stop': 0.5, 'jitter': [1, 1, 2], 'ramp': RAMP}
    e.update(changes)
    return e


def sample_effects():
    phase = {'length': 1.0, 'sprite': 'progs/awmx_00.spr', 'size': 9.4, 'radius': 0, 'sound': 'aw/magic/destruction_cast.wav',
             'emitters': [emitter(), emitter(count=8, gravity=1)]}
    return [{'name': 'fire', 'mgef': 14, 'school': 'destruction', 'rgb': [253, 136, 66],
             'phases': {'hand': dict(phase, sprite=None, sound=None, emitters=[emitter()]), 'cast': phase,
                        'bolt': dict(phase, sprite='progs/awmx_01.spr', sound=None, emitters=[emitter(count=30)]),
                        'area': dict(phase, radius=10.5, emitters=[]),
                        'fail': {'length': 1.0, 'sprite': None, 'size': 0, 'radius': 0,
                                 'sound': 'aw/magic/spell_failure_destruc.wav', 'emitters': []}}},
            {'name': 'heal', 'mgef': 75, 'school': 'restoration', 'rgb': [213, 234, 249],
             'phases': {'cast': dict(phase, sprite=None, emitters=[])}}]


class TableTests(unittest.TestCase):
    def test_table_round_trip_and_refusals(self):
        text = M.table_text(250, sample_effects())
        self.assertTrue(text.startswith('AWMG1 250\n'))
        effects = M.read_table(text)
        self.assertEqual(effects['fire']['phases']['cast']['emitters'], 2)
        self.assertEqual(effects['fire']['phases']['hand']['sprite'], '-')
        self.assertIn('ph fire fail 1 - 0 0 aw/magic/spell_failure_destruc.wav', text)
        self.assertEqual(M.PHASE_ORDER[-2:], ('fail', 'bubble'))
        self.assertIn('fx fire 14 destruction 253 136 66 0\n', text)        # FLAGS (the record's ContinuousVfx etc.)
        self.assertEqual(len(M.read_table(text.replace('66 0\n', '66\n', 1))), 2)   # a 7-field fx line still reads
        self.assertIn('em fire bolt 30 4.5 0.5 0.1 3.75 1 0 0 1 0.5 0 0 0.5 1 1 2 255 120 40', text)
        bad = sample_effects()
        del bad[1]['phases']['cast']
        with self.assertRaises(ValueError):
            M.read_table(M.table_text(250, bad))
        with self.assertRaises(ValueError):
            M.read_table(text.replace('AWMG1', 'AWMG2'))
        with self.assertRaises(ValueError):
            M.emitter_line('fire', 'cast', emitter(ramp=RAMP[:3]))

    def test_numbers_are_plain_decimals(self):
        self.assertEqual([M.number(x) for x in (1.0, 0.5, -0.0, 12.34567, 1e-6)], ['1', '0.5', '0', '12.3457', '0'])


SOULTRAP_ROW = {58: {'index': 58, 'school': 4, 'rgb': (127, 127, 255), 'flags': 0}}   # synthetic, the Soultrap effect


def soul_trap(models, look='drawn'):
    """M.soul_trap_entry on synthetic statics; LOOK what the static's mesh gives ('drawn', 'blank' or a reason)."""
    asked = []

    def hit_look():
        asked.append(1)
        if look == 'drawn':
            return ({'length': 1.5, 'sprite': 'progs/awmx_05.spr', 'size': 20, 'radius': 0, 'sound': None,
                     'emitters': [emitter(count=30)]},
                    {'visual': 'VFX_Soul_Trap', 'mesh': models['vfx_soul_trap'], 'emitters': 1, 'kept': 1,
                     'particles': 30, 'sprite': 'progs/awmx_05.spr', 'sprite_texture': 'tx_test.dds', 'sound': None})
        if look == 'blank':
            return ({'length': 1, 'sprite': None, 'size': 16, 'radius': 0, 'sound': None, 'emitters': []},
                    {'visual': 'VFX_Soul_Trap', 'mesh': models['vfx_soul_trap']})
        return None, look
    entry, report = M.soul_trap_entry(SOULTRAP_ROW, models, hit_look)
    return entry, report, len(asked)


class SoulTrapLookTests(unittest.TestCase):
    """ENCHANTING-61: the soul trap's look. OpenMW 0.53 apps/openmw/mwmechanics/actors.cpp soulTrap 219-226: the model
    of the static VFX_Soul_Trap at the creature beside the "conjuration hit" sound, nothing when no master has that
    static (its if (fx)). The builder reads that static into the looks table beside the effects' HVFX statics."""

    def test_the_table_holds_the_look_when_the_static_is_there(self):
        entry, report, asked = soul_trap({'vfx_soul_trap': 'e\\test_soultrap.nif'})
        self.assertEqual(asked, 1)
        self.assertEqual((entry['name'], entry['mgef'], entry['school'], entry['rgb']),
                         ('soultrap', M.SOUL_TRAP_MGEF, 'mysticism', [127, 127, 255]))
        self.assertEqual(list(entry['phases']), ['hit'])                 # the hit alone: cast by no one
        self.assertIsNone(entry['phases']['hit']['sound'])               # the trap plays the conjuration hit itself
        self.assertEqual((report['look'], report['mesh']), ('soultrap', 'e\\test_soultrap.nif'))
        self.assertTrue(report['line'].startswith('Soul trap look: the static VFX_Soul_Trap (e\\test_soultrap.nif) '
                                                  'is in the selected masters'), report['line'])
        text = M.table_text(250, sample_effects() + [entry])
        self.assertIn('fx soultrap 1000 mysticism 127 127 255 0\nph soultrap hit 1.5 progs/awmx_05.spr 20 0 -\n', text)
        self.assertNotIn('ph soultrap cast', text)
        table = M.read_table(text)
        self.assertEqual((table['soultrap']['mgef'], list(table['soultrap']['phases'])), (1000, ['hit']))
        # the engine's number for it (aw_magic.h) and room for it beside every effect the builder converts
        header = (SRC / 'aw_magic.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_MAGIC_SOUL_TRAP_LOOK %d\n' % M.SOUL_TRAP_MGEF, header)
        self.assertIn('#define AW_MAGIC_EFFECTS 16\n', header)
        self.assertLessEqual(len(M.EFFECTS) + 1, 16)
        self.assertNotIn(M.SOUL_TRAP_MGEF, [index for _, index in M.EFFECTS])
        full = [dict(sample_effects()[1], name='e%s' % chr(97 + i)) for i in range(15)] + [entry]
        self.assertEqual(len(M.read_table(M.table_text(250, full))), 16)

    def test_no_look_when_the_masters_have_no_such_static(self):
        entry, report, asked = soul_trap({'vfx_defaulthit': 'e\\test_hit.nif'})
        self.assertIsNone(entry)
        self.assertEqual(asked, 0)
        self.assertEqual((report['look'], report['why']), (None, 'no static VFX_Soul_Trap in the selected masters'))
        self.assertIn('a trapped soul plays the conjuration hit sound alone', report['line'])
        self.assertNotIn('soultrap', M.table_text(250, sample_effects()))
        # a static whose mesh the data lacks, or whose mesh has nothing the table draws: no look either
        entry, report, _ = soul_trap({'vfx_soul_trap': 'e\\test_soultrap.nif'}, look='no mesh for VFX_Soul_Trap: gone')
        self.assertIsNone(entry)
        self.assertEqual(report['why'], 'no mesh for VFX_Soul_Trap: gone')
        entry, report, _ = soul_trap({'vfx_soul_trap': 'e\\test_soultrap.nif'}, look='blank')
        self.assertIsNone(entry)
        self.assertIn('nothing this table draws', report['why'])

    def test_the_table_rules_for_the_look(self):
        entry, _, _ = soul_trap({'vfx_soul_trap': 'e\\test_soultrap.nif'})
        no_hit = dict(entry, phases={})
        with self.assertRaises(ValueError):                              # the look without its hit
            M.read_table(M.table_text(250, sample_effects() + [no_hit]))
        bad = sample_effects()
        del bad[1]['phases']['cast']
        with self.assertRaises(ValueError):                              # every effect still needs its cast
            M.read_table(M.table_text(250, bad + [entry]))

    def test_the_image_step_adds_it_and_logs_which_case(self):
        import inspect
        prepare = inspect.getsource(M.prepare)
        self.assertIn("trap, report['soul_trap'] = soul_trap_entry(mgef, models,", prepare)
        self.assertIn("phase_look(SOUL_TRAP_NAME, 'hit', SOUL_TRAP_STATIC, None)", prepare)
        self.assertIn("print(report['soul_trap']['line'], file=sys.stderr, flush=True)", prepare)
        self.assertLess(prepare.index("raise ValueError('No magic effect could be converted')"),
                        prepare.index('effects.append(trap)'))
        self.assertLess(prepare.index('effects.append(trap)'), prepare.index('text = table_text(speed, effects)'))
        self.assertIn("if kind in ('STAT', 'WEAP'):", inspect.getsource(M.read_records))   # the statics are read


class MeshRuleTests(unittest.TestCase):
    def test_particle_texture_replaces_only_the_root_texture(self):
        # OpenMW's rule (nifloader.cpp, util.cpp): the effect's texture only where the root names it first
        self.assertEqual(M.effective_texture('vfx_firelight.tga', True, 'vfx_icestar.tga'), 'vfx_icestar.tga')
        self.assertEqual(M.effective_texture('vfx_firelight.tga', False, 'vfx_icestar.tga'), 'vfx_firelight.tga')
        self.assertEqual(M.effective_texture('vfx_firelight.tga', True, None), 'vfx_firelight.tga')

    def test_alpha_modes(self):
        self.assertTrue(M.additive(13))       # blend, source alpha, destination one
        self.assertFalse(M.additive(237))     # ordinary see-through
        self.assertFalse(M.additive(None))

    def test_axis_and_cone(self):
        axis, spread = M.axis_spread(0, 0.5, 0, 0)
        self.assertEqual([round(a, 4) for a in axis], [0, 0, 1])
        self.assertAlmostEqual(spread, math.tan(0.5), places=3)
        axis, spread = M.axis_spread(math.pi / 2, 0.1, 0, 0)
        self.assertAlmostEqual(axis[0], 1, places=4)
        self.assertEqual(M.axis_spread(math.pi / 2, 0.1, 0, math.pi)[1], 50.0)   # a full turn: every direction
        self.assertEqual(M.axis_spread(0, 1.6, 0, 0)[1], 50.0)

    def test_caps_share_the_phase_budget(self):
        self.assertEqual(M.caps([135, 135], 20), [10, 10])
        self.assertEqual(M.caps([100, 1], 40), [40, 1])
        self.assertEqual(M.caps([5, 3], 40), [5, 3])
        self.assertEqual(M.caps([0, 0], 40), [0, 0])

    def test_sprite_stands_for_the_particle_cloud(self):
        # one sprite for the many particles: the cloud's width (size + start box + travel), within the phase's range
        e = {'size': 10, 'jitter': [4, 4, 8], 'speed': 20, 'life': 1.0}
        self.assertEqual(M.cloud_size([e]), 10 + 16 + 20)
        self.assertEqual(M.sprite_size('cast', [e], []), round(46 * M.SCALE, 2))
        self.assertEqual(M.sprite_size('cast', [dict(e, size=1, jitter=[0, 0, 0], speed=0)], []), 8)   # the minimum
        self.assertEqual(M.sprite_size('hit', [dict(e, speed=2000)], []), 48)                           # the maximum

    def test_continuous_vfx_effects(self):
        # built into the original engine, not in the records (MEDT flags read 0x600 for shields): shields, levitate,
        # damage over time keep their hit visual for the duration
        self.assertTrue({3, 4, 5, 6, 10, 14, 15, 16}.issubset(M.CONTINUOUS_VFX))
        self.assertNotIn(75, M.CONTINUOUS_VFX)        # restore health: the hit plays once
        self.assertEqual(M.CONTINUOUS_FLAG, 0x20)

    def test_sounds_have_short_names(self):
        self.assertEqual(M.sound_file('destruction cast'), 'sound/aw/magic/destruction_cast.wav')
        self.assertLessEqual(len(Path(M.sound_file('a' * 80)).name), 30)
        self.assertEqual(M.sound_file('destruction bolt', loop=True), 'sound/aw/magic/loop_destruction_bolt.wav')
        for loop in (False, True):   # the engine's path field (sound/ dropped) holds under 40 characters
            self.assertLess(len(M.sound_file('a' * 80, loop)) - len('sound/'), 40)


class SoundRuleTests(unittest.TestCase):
    """The magic sounds per phase (rules from OpenMW mwworld/store.cpp, mwmechanics/spellcasting.cpp,
    mwworld/projectilemanager.cpp): the effect's own, else the school's; the failure always the school's."""

    def test_own_school_and_failure(self):
        row = {'school': 2, 'CSND': 'shock cast', 'BSND': '', 'HSND': 'shock hit'}
        self.assertEqual(M.phase_sound(row, 'cast', 'destruction'), ('shock cast', True))
        self.assertEqual(M.phase_sound(row, 'bolt', 'destruction'), ('destruction bolt', False))
        self.assertEqual(M.phase_sound(row, 'area', 'destruction'), ('destruction area', False))
        self.assertEqual(M.phase_sound(row, 'fail', 'destruction'), ('Spell Failure Destruction', False))
        self.assertEqual(M.phase_sound(row, 'hand', 'destruction'), (None, False))

    def test_sound_map_every_effect(self):
        mgef = {15: {'school': 2, 'CSND': 'shock cast'}, 75: {'school': 5}}
        table = M.sound_map(mgef, {'shock cast': 'Fx\\magic\\shokC.wav', 'restoration hit': 'Fx\\magic\\restH.wav'})
        self.assertEqual(table['15']['phases']['cast'], {'record': 'shock cast', 'own': True, 'file': 'Fx\\magic\\shokC.wav'})
        self.assertEqual(table['75']['phases']['hit']['file'], 'Fx\\magic\\restH.wav')
        self.assertEqual(table['75']['phases']['fail']['record'], 'Spell Failure Restoration')
        self.assertIsNone(table['15']['phases']['bolt']['file'])

    def test_bolt_loop_point_for_quakes_loader(self):
        import io
        import wave
        for frames in (b'\x80\x90\xa0', b'\x80\x90'):   # odd and even data lengths (RIFF padding)
            buffer = io.BytesIO()
            with wave.open(buffer, 'wb') as w:
                w.setnchannels(1); w.setsampwidth(1); w.setframerate(11025); w.writeframes(frames)
            raw = buffer.getvalue()
            self.assertEqual(M.loop_start(raw), -1)
            looped = M.with_loop_point(raw)
            self.assertEqual(M.loop_start(looped), 0)
            self.assertEqual(struct.unpack_from('<I', looped, 4)[0], len(looped) - 8)
            with wave.open(io.BytesIO(looped)) as w:
                self.assertEqual(w.readframes(10), frames)
        with self.assertRaises(ValueError):
            M.with_loop_point(b'not a wav file')


class TextureTests(unittest.TestCase):
    def glow(self):
        y, x = np.mgrid[0:64, 0:64]
        r = np.sqrt((x - 32) ** 2 + (y - 32) ** 2)
        strength = np.clip(1 - r / 30, 0, 1)
        rgba = np.zeros((64, 64, 4), np.uint8)
        rgba[..., 0] = 220 * strength
        rgba[..., 1] = 100 * strength
        rgba[..., 3] = 255 * strength
        return rgba

    def palette(self):
        return bytes(min(255, i) for i in range(256) for _ in range(3))  # a grey ramp

    def test_bubble_is_a_see_through_sphere_strongest_at_its_rim(self):
        raw = M.bubble_bytes(self.glow(), [128, 0, 128], self.palette())
        self.assertEqual(M.read_sprite(raw), (4, 32, 32))
        full = raw[36 + 20:36 + 20 + 1024]
        shown = lambda cells: sum(1 for i in cells if full[i] != 255)   # noqa: E731
        middle = [y * 32 + x for y in range(12, 20) for x in range(12, 20)]
        rim = [y * 32 + x for y in range(32) for x in range(32) if 13.5 < ((x - 15.5) ** 2 + (y - 15.5) ** 2) ** .5 < 15.5]
        self.assertGreater(shown(rim) / len(rim), 2 * shown(middle) / len(middle))
        self.assertEqual(full[0], 255)                                 # outside the sphere: see-through

    def test_hit_model_baked_from_the_front(self):
        # a square shell 64 units wide standing on z 0..64, white texture: the bake covers the middle, centre z 32
        geo = [{'texture': 't', 'root_first': False, 'alpha': 13,
                'verts': np.array([[-32, 0, 0], [32, 0, 0], [32, 0, 64], [-32, 0, 64]], dtype=float),
                'uv': np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=float), 'tris': np.array([[0, 1, 2], [0, 2, 3]])}]
        tex = np.full((8, 8, 4), 255, np.uint8)
        colour, strength, side, zc = M.shell_image(geo, {'t': tex})
        self.assertAlmostEqual(zc, 32)
        self.assertAlmostEqual(side, 64 * 1.08, places=3)
        self.assertGreater(strength[32, 32], 0.9)
        self.assertEqual(strength[0, 0], 0)
        self.assertIsNone(M.shell_image([], {}))
        # the finer copy for shells seen close (the player's own, the first-person veil)
        fine = M.bubble_bytes(self.glow(), [128, 0, 128], self.palette(), side=M.FINE_SIDE)
        self.assertEqual(M.read_sprite(fine, M.FINE_SIDE), (4, 64, 64))
        self.assertEqual(M.fine_path('progs/awmx_07.spr'), 'progs/awmf_07.spr')
        self.assertEqual(M.fine_path('progs/awmx_07.spr', 'g'), 'progs/awmg_07.spr')   # the sphere's finer copy
        # the egg: the hit model's own outline, taller than wide (the shield: 101 x 147 NIF units)
        self.assertEqual(M.shell_ellipse(geo, side), (round(64 / side, 4), round(64 / side, 4)))
        tall = [dict(geo[0], verts=np.array([[-35, 0, 0], [35, 0, 0], [35, 0, 101], [-35, 0, 101]], dtype=float))]
        ax, az = M.shell_ellipse(tall, 110.0)
        self.assertGreater(az / ax, 1.4)
        egg = M.bubble_bytes(self.glow(), [128, 0, 128], self.palette(), side=M.FINE_SIDE, ellipse=(ax, az))
        frame = egg[56:56 + 64 * 64]
        shown = [(i % 64, i // 64) for i, b in enumerate(frame) if b != 255]
        xs, ys = [p[0] for p in shown], [p[1] for p in shown]
        self.assertGreater(max(ys) - min(ys), 1.3 * (max(xs) - min(xs)))   # taller than wide, baked in the sprite
        raw = M.bubble_bytes(self.glow(), [128, 0, 128], self.palette(), shell=(colour, strength, side, zc))
        self.assertEqual(M.read_sprite(raw), (4, 32, 32))

    def rings(self):
        # the Levitate hit model's three ring bands (e\magic_hit_Levitate.nif, measured from the original data: inner
        # and outer radius, lowest and highest point), each a 16-sided band from its outer edge below to its inner one
        parts = []
        for name, (inner, outer, low, high) in (('vfx_levitate02', (22.0, 27.5, -19.3, -11.8)),
                                                ('vfx_levitate01', (17.2, 22.5, -10.4, -3.9)),
                                                ('vfx_levitate', (14.4, 17.8, -2.8, 2.6))):
            verts, uv, tris = [], [], []
            for j, (z, r) in enumerate(((low, outer), (high, inner))):
                for i in range(16):
                    a = i * 2 * math.pi / 16
                    verts.append([r * math.cos(a), r * math.sin(a), z])
                    uv.append([i / 16, j])
            for i in range(16):
                p, q = i, (i + 1) % 16
                tris += [[p, q, q + 16], [p, q + 16, p + 16]]
            parts.append({'texture': name, 'root_first': False, 'alpha': 13, 'verts': np.array(verts, dtype=float),
                          'uv': np.array(uv, dtype=float), 'tris': np.array(tris)})
        return parts

    def test_levitate_rings_kept_whole_under_the_feet(self):
        # LEVITATE-IN-PLAY-MINISTRY-TELVANNI-75: baked into the egg's frame (the Shield's hit model: 158.6 units square
        # around z 70.8, from 8.5 below the feet) the lowest ring is cut off and the middle one kept in part (the
        # original data: 0 % and 62 %), a sliver at the egg's foot; Levitate's own look keeps every band whole
        rings = self.rings()
        kept = [M.kept_share(g['verts'], (158.6, 70.8)) for g in rings]
        self.assertEqual(kept[0], 0.0)
        self.assertTrue(0.0 < kept[1] < 1.0)
        self.assertEqual(kept[2], 1.0)
        self.assertIn(10, M.RING_LOOKS)
        self.assertEqual(M.RING_LOOKS, frozenset({10}))          # every other effect keeps its egg
        self.assertTrue(M.RING_LOOKS <= M.CONTINUOUS_VFX)        # looping for the duration, as OpenMW's
        tex = {g['texture']: np.full((8, 8, 4), (155, 80, 150, 200), np.uint8) for g in rings}
        raw, table, note = M.rings_look(rings, tex, self.palette(), 'progs/awmr_10.spr')
        frames = len(M.FADES)
        self.assertEqual(M.read_sprite(raw, M.RING_PIXELS, kind=M.SPR_ORIENTED), (3 * frames, 64, 64))
        self.assertEqual(struct.unpack_from('<i', raw, 8)[0], 3)   # SPR_ORIENTED: the engine lays it flat
        with self.assertRaises(ValueError):
            M.read_sprite(raw, M.RING_PIXELS)                      # not a sprite facing the view
        self.assertEqual([b['texture'] for b in note['bands']], ['vfx_levitate02', 'vfx_levitate01', 'vfx_levitate'])
        side = M.RING_PIXELS
        y, x = np.mgrid[0:side, 0:side]
        for k, ((size, z), band) in enumerate(zip(table['bands'], note['bands'])):
            self.assertGreaterEqual(size / M.SCALE, 2 * band['outer'])                 # the whole band in its square
            self.assertAlmostEqual(z, (band['low'] + band['high']) / 2 * M.SCALE, places=2)   # at its own height
            at = 36 + k * frames * (20 + side * side) + 20
            full = np.frombuffer(raw[at:at + side * side], np.uint8).reshape(side, side)
            r = np.hypot(x + 0.5 - side / 2, y + 0.5 - side / 2) * (size / M.SCALE) / side   # NIF units
            shown = full != 255
            self.assertGreater(shown.sum(), 0)
            pixel = size / M.SCALE / side
            self.assertGreaterEqual(r[shown].min(), band['inner'] - 2 * pixel)          # a ring: nothing in the middle
            self.assertLessEqual(r[shown].max(), band['outer'] + 2 * pixel)
            sectors = set((np.degrees(np.arctan2(y[shown] + 0.5 - side / 2, x[shown] + 0.5 - side / 2)) // 45).astype(int))
            self.assertEqual(len(sectors), 8)                                          # all the way round
        self.assertLess(table['bands'][0][1], table['bands'][1][1])                     # lowest first
        self.assertLess(table['bands'][1][1], table['bands'][2][1])
        # the table's rg line, read as the engine reads it (aw_magic_rules.c)
        fx = {'name': 'levitate', 'mgef': 10, 'school': 'alteration', 'rgb': [198, 11, 244], 'flags': 32,
              'phases': {'cast': {'length': 1, 'sprite': None, 'size': 6, 'radius': 0, 'sound': None, 'emitters': []}},
              'rings': table}
        text = M.table_text(250, [fx])
        self.assertIn('\nrg levitate progs/awmr_10.spr 3 ', text)
        self.assertEqual(M.read_table(text)['levitate']['rings']['bands'],
                         [(float(M.number(s)), float(M.number(h))) for s, h in table['bands']])
        plain = M.table_text(250, [dict(fx, rings=None)])
        self.assertNotIn('\nrg ', plain)
        self.assertEqual(M.read_table(plain + 'rg levitate progs/awmr_10.spr 1 13 -3\n')['levitate']['rings']['bands'],
                         [(13.0, -3.0)])
        for bad in ('rg levitate progs/awmr_10.spr 4 1 0 1 0 1 0 1 0', 'rg levitate - 1 13 -3',
                    'rg nosuch progs/awmr_10.spr 1 13 -3', 'rg levitate progs/awmr_10.spr 2 13 -3',
                    'rg levitate progs/awmr_10.spr 1 0 -3'):
            with self.assertRaises(ValueError):
                M.read_table(plain + bad + '\n')
        with self.assertRaises(ValueError):
            M.read_table(text + text.splitlines()[-1] + '\n')         # once per effect

    def egg(self):
        # an upright egg like the Shield's hit model (e\magic_hit_S.nif: 101 x 147, from z -2.7 to 144.2): a
        # 16-sided ring of quads from the feet to above the head, widest at the middle
        verts, uv, tris = [], [], []
        heights = [-2.7, 30, 70.75, 110, 144.2]
        widths = [10, 42, 50.6, 42, 10]
        for j, (z, r) in enumerate(zip(heights, widths)):
            for i in range(16):
                a = i * 2 * math.pi / 16
                verts.append([r * math.cos(a), r * math.sin(a), z])
                uv.append([i / 16, j / 4])
        for j in range(4):
            for i in range(16):
                p, q = j * 16 + i, j * 16 + (i + 1) % 16
                tris += [[p, q, q + 16], [p, q + 16, p + 16]]
        return [{'texture': 'egg', 'root_first': False, 'alpha': 13, 'verts': np.array(verts, dtype=float),
                 'uv': np.array(uv, dtype=float), 'tris': np.array(tris)}]

    def test_the_original_egg_for_every_effect(self):
        # MAGIC-SHELL-EGG-STYLE-67: the egg's frame and outline; another model baked into the egg's frame keeps its
        # place on the body (a ring at the feet stays at the bottom); the two baked shells joined texel by texel
        egg = self.egg()
        side, zc = M.shell_frame(egg)
        self.assertAlmostEqual(zc, (144.2 - 2.7) / 2, places=3)
        self.assertAlmostEqual(side, 2 * (144.2 + 2.7) / 2 * 1.08, places=3)
        ax, az = M.shell_ellipse(egg, side)
        self.assertGreater(az / ax, 1.4)                                    # upright, taller than wide
        self.assertIsNone(M.shell_frame([]))
        white = np.full((8, 8, 4), 255, np.uint8)
        worn = M.shell_image(egg, {'egg': white}, frame=(side, zc))
        self.assertEqual((worn[2], worn[3]), (side, zc))
        ring = [{'texture': 'r', 'root_first': False, 'alpha': 13,
                 'verts': np.array([[-40, 0, 0], [40, 0, 0], [40, 0, 10], [-40, 0, 10]], dtype=float),
                 'uv': np.array([[0, 0], [1, 0], [1, 1], [0, 1]], dtype=float), 'tris': np.array([[0, 1, 2], [0, 2, 3]])}]
        own = M.shell_image(ring, {'r': white})
        placed = M.shell_image(ring, {'r': white}, frame=(side, zc))
        rows = lambda s: [y for y in range(64) if s[1][y].max() > 0]        # noqa: E731
        self.assertLess(min(rows(own)), 32)                                 # its own frame: centred on itself
        self.assertGreater(min(rows(placed)), 50)                           # the egg's frame: at the feet
        both = M.shell_union(worn, placed)
        self.assertTrue((both[1] >= worn[1]).all() and (both[1] >= placed[1]).all())
        self.assertIs(M.shell_union(None, worn), worn)
        self.assertIs(M.shell_union(worn, None), worn)
        # the egg is read from the Shield effect's hit visual (EGG_EFFECT 3, its HVFX), not from a fixed path
        self.assertEqual(M.EGG_EFFECT, 3)
        saved = M.mesh_parts
        try:
            def fake(raw, N, geometry=None):
                self.assertEqual(raw, b'meshes/e/magic_hit_s.nif')
                geometry.extend(egg)
                return 1.0, [], []
            M.mesh_parts = fake
            found = M.egg_of({3: {'HVFX': 'VFX_ShieldHit'}}, {'vfx_shieldhit': 'e\\magic_hit_S.nif'},
                             lambda path: path.encode(), None)
        finally:
            M.mesh_parts = saved
        self.assertEqual(found['model'], 'e\\magic_hit_S.nif')
        self.assertEqual(found['frame'], (side, zc))
        self.assertEqual(found['outline'], (ax, az))
        self.assertIsNone(M.egg_of({}, {}, lambda path: b'', None))
        # the table carries the egg's middle above the feet as the bubble's radius (the engine's place on the body)
        effects = sample_effects()
        effects[0]['phases']['bubble'] = {'length': 1.5, 'sprite': 'progs/awmx_02.spr', 'size': 39.66, 'radius': 17.7,
                                          'sound': None, 'emitters': []}
        self.assertIn('ph fire bubble 1.5 progs/awmx_02.spr 39.66 17.7 -', M.table_text(250, effects))

    def test_ramp_brightest_first(self):
        colours = M.ramp(self.glow(), glow=True)
        self.assertEqual(len(colours), 8)
        self.assertGreaterEqual(colours[0][0], colours[-1][0])
        self.assertGreater(colours[0][0], colours[0][2])              # the texture's own hue, not grey

    def test_sprite_frames_fade_and_keep_255_see_through(self):
        raw = M.sprite_bytes(self.glow(), self.palette(), glow=True)
        self.assertEqual(M.read_sprite(raw), (4, 32, 32))
        frames = [raw[36 + 20 + i * (20 + 1024):36 + 20 + i * (20 + 1024) + 1024] for i in range(4)]
        shown = [sum(1 for b in f if b != 255) for f in frames]
        self.assertTrue(shown[0] > shown[1] > shown[2] > shown[3] > 0, shown)
        self.assertEqual(frames[0][0], 255)                           # the corner is see-through
        with self.assertRaises(ValueError):
            M.read_sprite(raw[:-1])


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class EngineRuleTests(unittest.TestCase):
    def test_rules_and_the_builders_table(self):
        import test_aga_native_source as native
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'magic.awm'
            effects = sample_effects()
            effects[0]['phases']['cast']['emitters'] = [emitter(), emitter(count=8)]
            effects.append(soul_trap({'vfx_soul_trap': 'e\\test_soultrap.nif'})[0])   # ENCHANTING-61: the hit alone
            path.write_text(M.table_text(250, effects), encoding='ascii', newline='\n')
            native.NativeSourceTests().compile_run('aga_magic_rules_test.c', [SRC / 'aw_magic_rules.c'], cflags=UBSAN,
                                                   arguments=(str(path),))


class EngineWiringTests(unittest.TestCase):
    def code(self, name):
        return (SRC / name).read_text(encoding='utf-8')

    def test_default_off_dbg_cast_and_quake_machinery(self):
        magic = self.code('aw_magic.c')
        self.assertIn('{"aw_magic_fx","0",true}', magic)                   # default off (A/B: off is no work)
        self.assertIn('if(!aw_magic_fx.value){', magic)
        self.assertIn('Cmd_AddCommand("aw_magicfx",command);', magic)
        self.assertIn('CL_NewTempEntity()', magic)                          # sprites as temporary entities
        self.assertIn('free_particles', magic)                              # Quake's particle pool
        self.assertIn('if((int)aw_magic_fx.value<2)return;', magic)         # lights only with 2
        self.assertIn('S_MoveSound(SOUND_ENT,slot+1,c->bolt);', magic)      # the bolt's loop follows the bolt
        self.assertGreaterEqual(magic.count('bolt_sound_stop('), 4)         # ...and stops where it lands
        self.assertIn('sound_at(c->fx,AW_MAGIC_FAIL,c->eye);', magic)       # the failed cast: its sound only
        self.assertIn('void S_MoveSound(int entnum, int entchannel, vec3_t origin)', self.code('snd_dma.c'))
        # the caster's spellcast group: the spell leaves on its release key (aw_animkit.c AW_AnimKitCast)
        self.assertIn('float r=e?AW_AnimKitCast(e,variant[c->mode]):-1;', magic)
        self.assertIn('t1>=c->release', magic)
        kit = self.code('aw_animkit.c')
        self.assertIn('sprintf(key,"%s release",variant);rel=AW_SkelKeyFrame(t,g,key);', kit)
        self.assertEqual(kit.count('float AW_AnimKitCast(edict_t *e,const char *variant)'), 2)  # and its compiled-out stub
        # the orb types to compare (0 the first prototype kept), around the caster and the target; the shared fx API
        self.assertIn('#define orb_type orb_kind()', magic)
        self.assertIn('orb_at(c,at,wide,body,t1,orb,0,c->caster==0);', magic)
        # the hit shell follows its target for the spell's duration (ContinuousVfx, dbg cast ... dur S); the
        # player's own shell takes the finer copy; the first-person veil (kept: dbg cast view veil) its faintest frame
        self.assertIn('orb_at(c,now,wide,body,la1,len,c->duration>0,own);', magic)
        self.assertIn('AW_FxSprite(fine,eye,VIEW_VEIL*2.2f,AW_MAGIC_FADE_FRAMES-1)', magic)
        # the shell shapes of the effect set: egg (default) and sphere, saved with the orb type in aw_magic_orb
        self.assertIn('static cvar_t aw_magic_orb={"aw_magic_orb","2",true};', magic)
        self.assertIn('static model_t *shell_model(int fx,int shape,int fine)', magic)
        self.assertIn('enum {AW_MAGIC_SHAPE_EGG,AW_MAGIC_SHAPE_SPHERE,AW_MAGIC_SHAPES};', self.code('aw_magic.h'))
        self.assertIn('(table->fx[fx].flags&AW_MAGIC_CONTINUOUS_VFX)?HOLD_DEFAULT:0', magic)
        self.assertIn('int AW_FxParticles(const float at[3],int count', magic)
        self.assertIn('int AW_FxSprite(struct model_s *model,const float at[3],float world_size,int frame) {', magic)
        self.assertIn('AW_MagicInit();', self.code('aw_debug.c'))
        main = self.code('cl_main.c')
        self.assertLess(main.index('CL_UpdateTEnts ();'), main.index('AW_MagicUpdate ();'))
        makefile = (ROOT / 'engine' / 'aga' / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_magic_rules.c aw_magic.c', makefile)
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('PLAYTESTING|cast|aw_magicfx|', catalogue)
        self.assertIn('VIDEO|magicfx|aw_magic_fx|', catalogue)

    def test_every_landing_shows_its_effects_hit(self):
        # POISON-HIT-VISUAL-69 (OpenMW 0.53 spelleffects.cpp 1351-1358, spellcasting.cpp playEffects 505-538): every
        # effect that lands, whatever brought it, shows its own hit on the one it landed on: the one landing every route
        # takes (aw_mwhost.c AW_MwscriptLand, the body of its AW_MwscriptLandFrom since MAGIC-ABSORB-CASTER-GAINS-NOTHING-72)
        # starts the look for each effect that landed
        host = self.code('aw_mwhost.c')
        land = host[host.index('int AW_MwscriptLandFrom('):]
        land = land[:land.index('\n}\n')]
        self.assertIn('k++;AW_MagicHitLook(on_player?NULL:target,e[i].effect,AW_CastDuration(&e[i],&m[i]));', land)
        self.assertIn('{k++;AW_MagicHitLook(on_player?NULL:target,e[i].effect,0);}', land)   # the cures land too
        # the routes through it: a sprung trap (its spell by AW_CastOn), a script's Cast, a potion, an enchanted strike
        trap = host[host.index('static int trap_cast(const char *spell){'):]
        self.assertIn('AW_CastOn(NULL,NULL,row)', trap[:trap.index('\n}\n')])
        cast = self.code('aw_cast.c')
        on = cast[cast.index('int AW_CastOn('):]
        self.assertIn('AW_MwscriptLandFrom(caster,on,pick,pm,k,range,row,-1)', on[:on.index('\n}\n')])
        # (the strike's own item source since MAGIC-STAT-EFFECTS-IN-RULES-72: its recast renews)
        self.assertIn('AW_MwscriptLandFrom(attacker,victim,mg.e,mg.m,mg.n,AW_RANGE_TOUCH,k,cost);', cast)
        self.assertIn('AW_MwscriptLand(NULL,e,m,n,AW_RANGE_SELF,AW_EFFECT_SOURCE_ITEM)', self.code('aw_alchemy.c'))
        # the look: the hit phase alone (no hand glow, no cast), landed at once on that body with its sound and shell,
        # the shell held for a ContinuousVfx effect's seconds; left out where a look already shows that hit (the cast's
        # own look of a spell); nothing with the looks off, which the game's default settings turn on
        magic = self.code('aw_magic.c')
        look = magic[magic.index('int AW_MagicHitLook(edict_t *on,int mgef,float seconds) {'):]
        look = look[:look.index('\n}\n')]
        self.assertIn('if(!aw_magic_fx.value ||', look)
        self.assertIn('AW_MagicHitCovered(', look)
        self.assertIn('c->used=1;c->fx=fx;c->mode=MODE_HIT;c->start=c->land=cl.time;c->shape=-1;c->begun=1;c->landed=1;',
                      look)
        self.assertIn('AW_MagicHitHold((table->fx[fx].flags&AW_MAGIC_CONTINUOUS_VFX)!=0,seconds,HOLD_DEFAULT)', look)
        self.assertIn('if(t==sv_player)view_hit(c);', look)
        self.assertEqual(magic.count('if(ph->present && c->mode!=MODE_HIT){'), 2)
        self.assertIn('if(c->hit_actor)sound_at(c->fx,AW_MAGIC_HIT,c->hit);', magic)
        self.assertIn('\naw_magic_fx 1\n', (ROOT / 'config' / 'game.cfg').read_text(encoding='utf-8'))
        self.assertIn('int AW_MagicHitLook(struct edict_s *on,int mgef,float seconds);', self.code('aw_cast.h'))

    def test_the_soul_trap_look_plays_where_a_soul_is_trapped(self):
        # ENCHANTING-61 (OpenMW 0.53 actors.cpp soulTrap 219-226): the trap plays the table's soul trap look at the
        # creature beside its sound; no look in the table (masters without VFX_Soul_Trap), the sound alone
        gem = self.code('aw_soulgem.c')
        trap = gem[gem.index('int AW_SoulGemTrap('):]
        trap = trap[:trap.index('\n}\n')]
        self.assertLess(trap.index('sound_at(S_SOUL_TRAP,origin);'), trap.index('if(origin && AW_MagicSoulTrapLook(origin))looks++;'))
        self.assertIn('int AW_MagicSoulTrapLook(const float origin[3]);', self.code('aw_cast.h'))
        magic = self.code('aw_magic.c')
        look = magic[magic.index('int AW_MagicSoulTrapLook(const float origin[3]) {'):]
        look = look[:look.index('\n}\n')]
        self.assertIn('if(!aw_magic_fx.value ||', look)
        self.assertIn('if((fx=AW_MagicSoulTrap(table))<0){soul_trap_none++;return 0;}', look)
        self.assertIn('c->used=1;c->fx=fx;c->mode=MODE_HIT;', look)
        self.assertNotIn('hit_height', look)                              # no shell: the static's look alone
        # it is never a school's stand-in for a cast or another effect's hit, and dbg cast plays it at an actor
        self.assertEqual(magic.count('if(table->fx[fx].mgef==AW_MAGIC_SOUL_TRAP_LOOK)return 0;'), 2)
        self.assertIn('if(table->fx[fx].mgef==AW_MAGIC_SOUL_TRAP_LOOK){', magic)
        self.assertIn('AW_MagicSoulTrapLook(EDICT_NUM(who)->v.origin)', magic)
        self.assertIn('int AW_MagicSoulTrap(const aw_magic_table_t *t) {', self.code('aw_magic_rules.c'))

    def test_shell_on_the_body_by_openmw_add_effect(self):
        # MAGIC-SHELL-EGG-STYLE-67: the shell stands at the character's feet at its own scale (OpenMW 0.53
        # mwrender/animation.cpp Animation::addEffect), the egg's middle from the table (the bubble's radius), a
        # creature fitted to its drawn pose box; before, every shell was sized from the same human hull
        magic = self.code('aw_magic.c')
        self.assertIn('at[2]=f.feet+(bub->radius+f.lift)*f.k;', magic)
        self.assertIn('return bub->sprite_size*f.k;', magic)
        self.assertIn('R_AliasEntityBox(&cl_entities[n],lo,hi)', magic)
        self.assertIn('AW_MagicCreatureFit(', magic)
        self.assertIn('f->k=AW_ViewRaceHeight();', magic)
        self.assertNotIn('own_middle(', magic)                              # the eye-based guess for the player
        self.assertIn('int R_AliasEntityBox (const entity_t *e, float lo[3], float hi[3])', self.code('r_alias.c'))
        self.assertIn('float AW_ViewRaceHeight(void)', self.code('aw_view.c'))
        # the player's own shell seen from his eyes: decided every frame, a tint of the effect's colour by default
        # through Quake's power-up palette slot, the veil kept as a choice (dbg cast view tint|veil, aw_magic_orb's
        # hundreds)
        self.assertIn('if(own && !chase_active.value){', magic)
        self.assertIn('enum {VIEW_TINTED,VIEW_VEILED,VIEW_LOOKS};', magic)
        self.assertIn('aw_view_tint=view_tint;', magic)
        self.assertIn('if(!Q_strcasecmp(a,"view")){', magic)
        self.assertIn('orb_store(view_look(),shell_default(),Cmd_Argv(2)[0]-\'0\');', magic)   # setters keep the rest
        view = self.code('view.c')
        self.assertIn('if (aw_view_tint && aw_view_tint (cl.cshifts[CSHIFT_POWERUP].destcolor, '
                      '&cl.cshifts[CSHIFT_POWERUP].percent))', view)
        catalogue = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8')
        self.assertIn('view tint/veil', catalogue)

    def test_image_step_writes_the_table(self):
        build = (ROOT / 'tools' / 'build_aga.py').read_text(encoding='utf-8')
        self.assertIn('from prepare_magic import prepare as prepare_magic', build)
        self.assertIn("magic-effects.json", build)


if __name__ == '__main__':
    unittest.main()
