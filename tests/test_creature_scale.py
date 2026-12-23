# SPDX-License-Identifier: GPL-3.0-only
"""Every creature and person drawn and colliding at the size its records give (CREATURE-SCALE-NOT-HELD-66, v0.0.76).

The original's rule (OpenMW 0.53): a creature record may carry a scale of its own (XSCL, components/esm3/loadcrea.cpp
154-155, 1 when absent), which multiplies the reference's for the drawn node and for the collision box
(apps/openmw/mwclass/creature.cpp adjustScale 850-854; apps/openmw/mwrender/objects.cpp 66-69; apps/openmw/mwphysics/
actor.cpp updateScaleUnsafe 250-262). A person is drawn at his race's weight across and height upward (npc.cpp
adjustScale 1104-1115, the race's RADT), and collides at his reference's scale only (npc.cpp 1084-1086: the race is
never collided). 42 creature records of the three masters carry a scale (0.8 to 2.0, all of the expansions, 116 placed
references); here one creature model serves every record of its mesh and an entity carried only its reference's scale,
so every one of them was drawn, aimed at and collided at its mesh's size.

The builder writes every creature record's own scale (tools/creature_boxes.py write_scales, id1/progs/
creature_scales.dat) beside the creature box table in the actor library; the engine finds an actor's row after its spawn
box (aw_actor_clip.c AW_ActorClipSet) and multiplies it into what the client draws (sv_main.c SV_AliasScale), the
collision top, the own box and contact height, the held items and the body's rest (tests/aga_creature_scale_test.c runs
it natively with goblin_grunt's 1.2, bm_bear_black's 1.5 and durzog_wild's 0.8; it fails on the tree before v0.0.76).
A person's race height and weight were already baked into his model (tools/npc_geometry.py, npc_library.py,
npc_items.py) and the parts method (aw_npc_parts.c): checked here from the record to the bake's scale."""
import math
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / 'tools', ROOT / 'src'):          # src first: tools/mwad.py is a command, src/mwad the package
    while str(_p) in sys.path:
        sys.path.remove(str(_p))
    sys.path.insert(0, str(_p))

import creature_boxes as B  # noqa: E402
import test_aga_native_source as native  # noqa: E402

SRC = ROOT / 'engine' / 'aga' / 'src'
UBSAN = ['-fsanitize=undefined', '-fno-sanitize-recover=all']


def code(name, folder=SRC):
    return re.sub(r'/\*.*?\*/', '', (folder / name).read_text(encoding='utf-8', errors='replace'), flags=re.S)


def body(name, head):
    text = code(name)
    text = text[text.index(head):]
    return text[:text.index('\n}\n')]


def sub(tag, data):
    if isinstance(data, str):
        data = data.encode('cp1252') + b'\0'
    return struct.pack('<4sI', tag.encode('ascii'), len(data)) + data


def rec(tag, *subs, flags=0):
    payload = b''.join(subs)
    return struct.pack('<4sIII', tag.encode('ascii'), len(payload), 0, flags) + payload


def crea(ident, scale=None, deleted=False):
    parts = [sub('NAME', ident), sub('MODL', 'r\\goblin.nif')]
    if scale is not None:
        parts.append(sub('XSCL', struct.pack('<f', scale)))
    if deleted:
        parts.append(sub('DELE', b'\0\0\0\0'))
    return rec('CREA', *parts)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class CreatureScaleNativeTests(unittest.TestCase):
    def test_a_scaled_creature_is_drawn_and_collides_at_its_records_size(self):
        native.NativeSourceTests().compile_run('aga_creature_scale_test.c', [SRC / 'aw_actor_clip.c'], cflags=UBSAN)


class CreatureScaleBuilderTests(unittest.TestCase):
    def test_every_records_own_scale_the_last_record_winning(self):
        master = b''.join([
            rec('TES3', sub('HEDR', b'\0' * 300)),
            crea('Goblin_Grunt', 1.2),          # Tribunal's: drawn 1.2 times its mesh
            crea('rat'),                        # no scale of its own
            crea('scamp', 1.0),                 # a scale of 1 is none
            crea('bm_bear_black', 1.4),
            crea('BM_Bear_Black', 1.5),         # a later master's record of the same id wins
            crea('durzog_wild', 0.8),
            crea('durzog_wild', deleted=True),  # and a deleted one removes it
            crea('bad_scale', float('nan')),
            crea('huge', 100.0),
            rec('NPC_', sub('NAME', 'high pockets'), sub('XSCL', struct.pack('<f', 0.9))),   # not a creature
        ])
        scales, left = B.record_scales(master)
        self.assertEqual(set(scales), {'goblin_grunt', 'bm_bear_black'})
        self.assertAlmostEqual(scales['goblin_grunt'], 1.2, places=6)
        self.assertEqual(scales['bm_bear_black'], 1.5)
        self.assertEqual(set(left), {'bad_scale', 'huge'})

    def test_the_table_is_the_one_the_engine_reads(self):
        raw = B.scale_table({'goblin_grunt': 1.2, 'bm_bear_black': 1.5, 'durzog_wild': 0.8})
        self.assertEqual(raw[:4], b'AWCS')
        self.assertEqual(struct.unpack_from('<II', raw, 4), (1, 3))
        keys = [struct.unpack_from('<I', raw, 12 + 8 * i)[0] for i in range(3)]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(B.key('goblin_grunt'), 0x1f2d66b7)          # aw_actor_clip.c AW_CreatureBoxKey, the fixture's
        back = B.read_scale_table(raw)
        self.assertAlmostEqual(back[B.key('Goblin_Grunt')], 1.2, places=6)
        self.assertEqual(back[B.key('bm_bear_black')], 1.5)
        # the native fixture's bytes are these (tests/aga_creature_scale_test.c `scales`)
        fixture = (ROOT / 'tests' / 'aga_creature_scale_test.c').read_text(encoding='utf-8')
        block = fixture[fixture.index('static const byte scales['):]
        block = block[block.index('{') + 1:block.index('};')]
        want = []
        for tok in re.findall(r"'(.)'|0x([0-9a-f]{2})\b", re.sub(r'/\*.*?\*/', '', block)):
            want.append(ord(tok[0]) if tok[0] else int(tok[1], 16))
        self.assertEqual(bytes(want), raw)
        # Morrowind.esm alone: no scaled creature, a valid empty table
        self.assertEqual(B.scale_table({}), b'AWCS' + struct.pack('<II', 1, 0))
        self.assertEqual(B.read_scale_table(B.scale_table({})), {})

    def test_a_key_twice_or_too_many_rows_are_refused(self):
        with mock.patch.object(B, 'key', lambda ident: 7):
            with self.assertRaisesRegex(ValueError, 'share the scale key'):
                B.scale_table({'a': 1.2, 'b': 1.5})
        with self.assertRaisesRegex(ValueError, 'the engine keeps'):
            B.scale_table({'c%d' % i: 1.5 for i in range(B.SCALE_ROWS + 1)})
        with self.assertRaises(ValueError):
            B.read_scale_table(b'AWCB' + bytes(8))

    def test_the_actor_library_writes_the_scales_beside_the_boxes(self):
        lib = (ROOT / 'tools' / 'actor_library.py').read_text(encoding='utf-8')
        at_boxes = lib.index('creature_boxes.write(a.data_files, planned, id1, a.jobs)')
        at_scales = lib.index('creature_boxes.write_scales(master, id1)')
        self.assertLess(at_boxes, at_scales)
        self.assertIn("'creature_scales':", lib)
        with tempfile.TemporaryDirectory() as td:
            scales, left = B.write_scales(crea('goblin_grunt', 1.2), Path(td))
            raw = (Path(td) / 'progs' / 'creature_scales.dat').read_bytes()
        self.assertEqual(B.SCALE_FILE, 'progs/creature_scales.dat')
        self.assertEqual(list(B.read_scale_table(raw)), [B.key('goblin_grunt')])
        self.assertEqual(left, {})
        # the image step installs every file of the actor library's id1 (actor_library.install), the table with them
        install = lib[lib.index('def install('):]
        self.assertIn("(library / 'id1').rglob('*')", install[:install.index('return texts, copied')])


class CreatureScaleSourceTests(unittest.TestCase):
    """Where the engine applies the record's scale: every reader of the drawn scale multiplies it in."""

    def test_the_client_draws_the_records_scale(self):
        alias = body('sv_main.c', 'static float SV_AliasScale')
        self.assertIn('AW_ActorRecordScale (ent)', alias)

    def test_the_row_is_found_at_every_new_box_and_dropped_with_the_entity(self):
        clip = body('aw_actor_clip.c', 'void AW_ActorClipSet')
        self.assertIn('scale_row[n] = 0;', clip)
        self.assertLess(clip.index('scale_set (e, n);'), clip.index('creature_box_set (e, n, m, scale);'))
        self.assertIn('scale = AW_ActorDrawnScale (e);', clip)
        self.assertIn('AW_CreatureScaleLoad ();', body('aw_actor_clip.c', 'void AW_ActorClipInit'))
        self.assertIn('AW_ActorClipClear (e);', body('pr_edict.c', 'void ED_ClearEdict'))
        self.assertIn('AW_ActorClipClear (ent);', body('pr_edict.c', 'char *ED_ParseEdict'))
        # a script's SetScale asks the rule again (the record's share stays)
        mw = code('aw_mwhost.c')
        set_scale = mw[mw.index('case AWF_SETSCALE:'):]
        set_scale = set_scale[:set_scale.index('case AWF_GETPCTRAVELING')]
        self.assertIn('AW_ActorClipSet(e);', set_scale)
        # the arena's fighters name their record before their box, as a placed actor's spawn does
        arena = code('aw_arena.c')
        self.assertLess(arena.index('GetEdictFieldValue(e,"aw_source_id")'), arena.index('SetMinMaxSize(e,low,high,false);'))

    def test_held_items_bodies_and_the_eye_follow_the_drawn_scale(self):
        items = code('aw_items.c')
        self.assertIn('AW_ActorDrawnScale(actor)', body('aw_items.c', 'static float actor_scale'))
        self.assertIn('*actor_scale(actor)', body('aw_items.c', 'static void held_scale'))
        self.assertIn('scaled_tag(&row[k*6],scale,tag)', body('aw_items.c', 'void AW_ItemsUpdate'))
        self.assertIn('scaled_tag(&rows[6],actor_scale(a),tag)', body('aw_items.c', 'static void carried_pose'))
        self.assertEqual(items.count('held_scale(e,t,actor);'), 2)
        self.assertIn('AW_ActorRecordScale(e)', body('aw_corpse_rest.c', 'static float instance_scale'))
        self.assertIn('AW_CreatureOwnBox(e,lo,hi)', body('aw_ambient.c', 'static void eye_level'))
        self.assertIn('AW_ActorDrawnScale(e)', code('aw_aimat.c'))

    def test_no_header_a_world_stage_keys_names_it(self):
        # aw_combat.c includes aw_actor_clip.h and the CHIM world stages key its include closure
        # (tools/build_cache.py C_HEADER_READERS): the new functions are declared where they are called
        header = (SRC / 'aw_actor_clip.h').read_text(encoding='utf-8')
        for name in ('AW_ActorRecordScale', 'AW_ActorDrawnScale', 'AW_ActorClipClear', 'AW_CreatureScale'):
            self.assertNotIn(name, header)


class RaceProportionTests(unittest.TestCase):
    """A person is drawn at his race's height and weight (OpenMW npc.cpp adjustScale 1104-1115): already held before
    v0.0.76, checked from the record to the bake."""

    def kinds(self):
        def radt(hm, hf, wm, wf):
            # RADT ends with the heights (male, female), the weights (male, female) and the flags (loadrace.cpp)
            return [('RADT', bytes(120) + struct.pack('<4fI', hm, hf, wm, wf, 0))]   # 140 bytes, as the masters'

        def npc(race, female=0):
            return [('FLAG', struct.pack('<I', female)), ('RNAM', race.encode() + b'\0'),
                    ('NPDT', struct.pack('<h', 1))]
        # the masters' values: High Elf 1.1 / 1.1 tall, 1.0 / 1.0 wide; Wood Elf 0.9 / 1.0 tall, 0.95 / 0.9 wide
        return {'NPC_': {'arrille': npc('high elf'), 'fargoth': npc('wood elf'), 'woman': npc('wood elf', 1)},
                'RACE': {'high elf': radt(1.1, 1.1, 1.0, 1.0), 'wood elf': radt(0.9, 1.0, 0.95, 0.9)},
                'BODY': {}, 'LEVI': {}, 'ARMO': {}, 'CLOT': {}}

    def test_a_tall_race_stands_taller_than_a_short_one(self):
        from mwad.npc import outfit
        k = self.kinds()
        tall, short, woman = outfit(k, 'arrille'), outfit(k, 'fargoth'), outfit(k, 'woman')
        self.assertAlmostEqual(tall['height'], 1.1, places=6)
        self.assertAlmostEqual(short['height'], 0.9, places=6)
        self.assertAlmostEqual(short['weight'], 0.95, places=6)
        self.assertAlmostEqual(woman['height'], 1.0, places=6)      # a woman: the race's female values
        self.assertAlmostEqual(woman['weight'], 0.9, places=6)
        # the same body drawn 33.25 units tall at 1: 36.58 for the High Elf, 29.93 for the Wood Elf
        self.assertGreater(33.25 * tall['height'], 33.25 * short['height'])
        self.assertTrue(math.isclose(33.25 * tall['height'] / (33.25 * short['height']), 1.1 / 0.9, rel_tol=1e-6))

    def test_the_bake_and_the_parts_method_draw_it(self):
        self.assertIn("np.array([appearance['weight'],appearance['weight'],appearance['height']])*.25",
                      (ROOT / 'tools' / 'npc_geometry.py').read_text(encoding='utf-8'))
        self.assertIn("appearance['height'] * .25", (ROOT / 'tools' / 'npc_library.py').read_text(encoding='utf-8'))
        parts = code('aw_npc_parts.c')
        self.assertIn('p->aw_sprite_scale=s*e->weight;p->aw_alias_zscale=s*e->height;', parts)


if __name__ == '__main__':
    unittest.main()
