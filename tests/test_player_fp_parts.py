# SPDX-License-Identifier: GPL-3.0-only
"""The first-person arms assembled from parts (PLAYER-GEAR-VISUAL-59, docs/THIRD_PERSON.md "First-person arms"): the
builder's first-person table, item rows and recipe (tools/prepare_player_fp_parts.py), the engine's reader of the
recipe (engine/aga/src/aw_player_parts.c, natively, the body's reader), and the engine wiring (aw_view.c, the baked
arms kept selectable; aw_hand_models.c; r_main.c; r_alias.c)."""
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
SRC = ROOT / 'engine/aga/src'


def z(s):
    return s.encode('ascii') + b'\0'


def item(kind, typ, slots):
    """A CLOT/ARMO record's fields: its type data, then per slot INDX, BNAM (male) and CNAM (female) when given."""
    fields = [('NAME', b'x\0'), ('CTDT' if kind == 'CLOT' else 'AODT', struct.pack('<i', typ) + b'\0' * 8)]
    for slot, male, female in slots:
        fields.append(('INDX', bytes([slot])))
        if male:
            fields.append(('BNAM', z(male)))
        if female:
            fields.append(('CNAM', z(female)))
    return fields


class FakeSkeleton:
    """A small skeleton in npc_geometry.Skeleton's shape (parents, keys, pose(t) -> name -> 4 x 4 row-vector world):
    a root, a neck carrying the camera, and two arms whose joints turn with the time; the camera moves with the time
    too, so each stance's first frame gives another view."""

    def __init__(self):
        import numpy as np
        self.np = np
        self.parents = {'fileroot': None, 'bip01': 'fileroot', 'bip01 neck': 'bip01', 'camera': 'bip01 neck',
                        'left hand': 'bip01 l hand'}
        for side, item_bone in (('l', 'shield bone'), ('r', 'weapon bone')):
            chain = ['bip01 neck', 'bip01 %s clavicle' % side, 'bip01 %s upperarm' % side,
                     'bip01 %s forearm' % side, 'bip01 %s hand' % side]
            for parent, child in zip(chain, chain[1:]):
                self.parents[child] = parent
            self.parents['bip01 %s finger0' % side] = 'bip01 %s hand' % side
            self.parents[item_bone] = 'bip01 %s hand' % side
        self.keys = {}
        self.events = {'torch: start': 50.0, 'torch: stop': 52.0}

    def local(self, name, t):
        np = self.np
        m = np.eye(4)
        a = 0.3 * t + len(name) * 0.1
        c, s = np.cos(a), np.sin(a)
        if name.startswith('bip01 ') and name != 'bip01 neck':
            m[:3, :3] = [[c, s, 0], [-s, c, 0], [0, 0, 1]]
            m[3, :3] = [3.0, 1.0 if ' l ' in name else -1.0, 0.5]
        elif name == 'camera':
            m[3, :3] = [2.0 + 4.0 * t, 0.0, 10.0]
        elif name == 'bip01':
            m[3, :3] = [0.0, 0.0, 100.0]
        elif name == 'bip01 neck':
            m[3, :3] = [0.0, 0.0, 20.0]
        return m

    def pose(self, t):
        def world(name):
            m = self.local(name, t)
            parent = self.parents[name]
            return m if parent is None else m @ world(parent)
        return lambda name: world(name.casefold())


class Table(unittest.TestCase):
    def test_bones_are_both_arms_whole(self):
        import prepare_player_fp_parts as fp
        bones = fp.fp_bones(FakeSkeleton())
        self.assertEqual(bones[:2], ('bip01', 'bip01 neck'))
        for b in ('bip01 l clavicle', 'bip01 r hand', 'bip01 l finger0', 'shield bone', 'weapon bone'):
            self.assertIn(b, bones)
        self.assertNotIn('camera', bones)          # the view is carried by the root
        self.assertNotIn('left hand', bones)       # an attachment node rides its bone

    def test_view_matrix_is_the_baked_hands_axes(self):
        import numpy as np
        import prepare_player_fp_parts as fp
        camera = np.array([1.0, -2.0, 120.0])
        p = np.array([[5.0, 7.0, 110.0], [0.0, 0.0, 0.0]])
        hom = np.column_stack((p, np.ones(len(p))))
        got = (hom @ fp.view_matrix(camera))[:, :3]
        want = (p - camera)[:, [1, 0, 2]] * np.array([1, -1, 1])      # prepare_hands.bake_appearance
        self.assertTrue(np.allclose(got, want))

    def test_table_frames_are_the_stances_in_the_view(self):
        import numpy as np
        import prepare_player_fp_parts as fp
        import skeletal_actor as sa
        sk = FakeSkeleton()
        stances = [(s, [i * 4.0 + k * 0.1 for k in range(fp.FRAMES)]) for i, s in enumerate(fp.STANCES)]
        spells = [(s, [30.0 + i * 4.0 + k * 0.1 for k in range(fp.FRAMES)]) for i, s in enumerate(fp.SPELL_STANCES)]
        tools = [(s, [44.0 + i * 4.0 + k * 0.1 for k in range(fp.FRAMES)]) for i, s in enumerate(fp.TOOL_STANCES)]
        saved, saved_spell, saved_tool = fp.stance_times, fp.spell_times, fp.tool_times
        fp.stance_times = lambda skeleton: stances
        fp.spell_times = lambda skeleton: spells
        fp.tool_times = lambda skeleton, fallbacks=None: tools
        try:
            data, bones, view0, times = fp.fp_table(sk)
        finally:
            fp.stance_times, fp.spell_times, fp.tool_times = saved, saved_spell, saved_tool
        table = sa.read_table(data)
        # the weapon stances, then the held light's (HELD-LIGHT-OWN-MODEL-61, the engine's stance 7), then the spell
        # stance by range (PLAYER-CASTING-59: the engine's 8 self, 9 touch, 10 target), then a lockpick's or probe's
        # (PICKPROBE-HELD-MODEL-70: the engine's 11, aw_hand_models.h AW_HAND_PICKPROBE_STANCE)
        order = fp.STANCES + (fp.LIGHT_STANCE,) + fp.SPELL_STANCES + fp.TOOL_STANCES
        self.assertEqual(table['frames'], fp.FRAMES * len(order))
        self.assertEqual([table['groups'][s] for s in order],
                         [(i * fp.FRAMES, i * fp.FRAMES + fp.FRAMES - 1) for i in range(len(order))])
        self.assertEqual(len(fp.STANCES), 7)
        self.assertEqual(fp.SPELL_STANCES, ('sps', 'spt', 'sp'))
        self.assertEqual(fp.TOOL_STANCES, ('pp',))
        self.assertEqual(order.index('pp'), 11)
        hand_models = (SRC / 'aw_hand_models.h').read_text(encoding='utf-8')
        self.assertIn('#define AW_HAND_PICKPROBE_STANCE 11', hand_models)
        for first, posed in ((8, spells), (11, tools)):
            for i, (_, ts) in enumerate(posed):
                view = fp.view_matrix(sk.pose(ts[0])('camera')[3, :3])
                for k in (0, 18, fp.FRAMES - 1):
                    world = sa.table_world(table, (first + i) * fp.FRAMES + k)
                    for name in ('bip01 r hand', 'weapon bone'):
                        want = np.asarray(sk.pose(ts[k])(name)) @ view
                        self.assertTrue(np.allclose(world[bones.index(name)], want, atol=2e-2), (first, i, k, name))
        self.assertTrue(np.allclose(view0, fp.view_matrix(sk.pose(stances[0][1][0])('camera')[3, :3])))
        for i, (_, ts) in enumerate(stances):
            view = fp.view_matrix(sk.pose(ts[0])('camera')[3, :3])
            for k in (0, 13, fp.FRAMES - 1):
                world = sa.table_world(table, i * fp.FRAMES + k)
                for name in ('bip01 r hand', 'weapon bone', 'bip01 l forearm'):
                    want = np.asarray(sk.pose(ts[k])(name)) @ view
                    got = world[bones.index(name)]
                    self.assertTrue(np.allclose(got, want, atol=2e-2), (name, i, k, got, want))
        # the light stance: the bare hands' frames, the left arm (clavicle down, the shield bone with it) on the
        # torch group's eight phases in turn, in the bare hands' view
        hands = stances[0][1]
        view = fp.view_matrix(sk.pose(hands[0])('camera')[3, :3])
        torch = fp.light_times(sk)
        self.assertEqual(torch[0], 50.0)
        self.assertEqual(torch[8], 50.0)
        self.assertAlmostEqual(torch[3], 50.75)
        base = len(fp.STANCES) * fp.FRAMES
        for k in (0, 5, fp.FRAMES - 1):
            world = sa.table_world(table, base + k)
            for name in ('bip01 r hand', 'weapon bone'):
                want = np.asarray(sk.pose(hands[k])(name)) @ view
                self.assertTrue(np.allclose(world[bones.index(name)], want, atol=2e-2), (name, k))
            # the left arm's local joints at the torch time, under the neck at the hands' time
            for name in ('bip01 l forearm', 'shield bone'):
                local = {n: sk.local(n, torch[k] if fp.left_arm(sk.parents, [n]) else hands[k]) for n in sk.parents}
                m, n = np.eye(4), name
                while n is not None:
                    m = m @ local[n]
                    n = sk.parents[n]
                want = m @ view
                self.assertTrue(np.allclose(world[bones.index(name)], want, atol=2e-2), (name, k))

    def test_light_stance_needs_the_torch_group(self):
        import prepare_player_fp_parts as fp
        sk = FakeSkeleton()
        sk.events = {}
        with self.assertRaises(ValueError):
            fp.light_times(sk)

    PICKPROBE_KEYS = {'idle1h: start': 60.0, 'idle1h: stop': 61.0, 'pickprobe: equip start': 62.0,
                      'pickprobe: equip stop': 62.5, 'pickprobe: unequip start': 63.0, 'pickprobe: unequip stop': 63.4,
                      'pickprobe: start': 64.0, 'pickprobe: stop': 65.0,
                      'weapononehand: equip start': 70.0, 'weapononehand: equip stop': 70.6,
                      'weapononehand: unequip start': 71.0, 'weapononehand: unequip stop': 71.2,
                      'weapononehand: chop start': 72.0, 'weapononehand: chop large follow stop': 73.0}

    def test_tool_stance_is_the_originals_pickprobe_group(self):
        """PICKPROBE-HELD-MODEL-70: the lockpick's and probe's stance samples the original's pickprobe group (its draw,
        its put-away and its use 'start'..'stop') over the one-handed idle, in the hands' frame contract."""
        import numpy as np
        import prepare_player_fp_parts as fp
        sk = FakeSkeleton()
        sk.events = dict(self.PICKPROBE_KEYS)
        fallbacks = []
        (stance, times), = fp.tool_times(sk, fallbacks)
        self.assertEqual(stance, 'pp')
        self.assertEqual(len(times), fp.FRAMES)
        want = np.concatenate((np.linspace(60.0, 61.0, 8, endpoint=False), np.linspace(62.0, 62.5, 6),
                               np.linspace(63.0, 63.4, 4), np.linspace(64.0, 65.0, 10)))
        self.assertTrue(np.allclose(times, want))
        self.assertEqual(fallbacks, [])

    def test_tool_clip_the_skeleton_lacks_is_the_one_handed_one(self):
        """A pickprobe clip whose keys the skeleton lacks takes the one-handed stance's clip in its place (the
        original's getWeaponAnimation falls back to the one-handed long blade's group), named in FALLBACKS."""
        import numpy as np
        import prepare_player_fp_parts as fp
        sk = FakeSkeleton()
        sk.events = {k: v for k, v in self.PICKPROBE_KEYS.items() if not k.startswith('pickprobe: equip')}
        fallbacks = []
        (_, times), = fp.tool_times(sk, fallbacks)
        self.assertEqual(fallbacks, ['draw'])
        self.assertTrue(np.allclose(times[8:14], np.linspace(70.0, 70.6, 6)))
        self.assertTrue(np.allclose(times[18:], np.linspace(64.0, 65.0, 10)))
        sk.events = {k: v for k, v in sk.events.items() if not k.startswith('weapononehand: equip')}
        with self.assertRaises(ValueError):
            fp.tool_times(sk)

    def test_unit_key_counts_the_tool_stance(self):
        """Every part's skin block names the table's frame count: the key holds the pickprobe stance's 28 frames."""
        import prepare_player_fp_parts as fp
        text = (ROOT / 'tools/prepare_player_fp_parts.py').read_text(encoding='utf-8')
        self.assertIn("'table_frames': FRAMES * (len(STANCES) + 1 + len(SPELL_STANCES) + len(TOOL_STANCES))", text)
        self.assertIn('fp_table(rig, tools=tool_times(rig, fallbacks))', text)
        werewolf = (ROOT / 'tools/werewolf_parts.py').read_text(encoding='utf-8')
        self.assertIn('tools=[(s, hh) for s in fp.TOOL_STANCES]', werewolf)
        self.assertEqual(fp.FRAMES * (len(fp.STANCES) + 1 + len(fp.SPELL_STANCES) + len(fp.TOOL_STANCES)), 336)

    # ATTACK-TYPE-ANIMS-62: the one-handed group's chop, slash and thrust (the thrust's hit missing: even), the bare
    # hands' chop without a hit key and its slash (even), nothing of the two-handed groups (missing)
    SWING_KEYS = {'weapononehand: chop start': 72.0, 'weapononehand: chop hit': 72.6,
                  'weapononehand: chop large follow stop': 73.0,
                  'weapononehand: slash start': 80.0, 'weapononehand: slash hit': 80.3,
                  'weapononehand: slash large follow stop': 81.5,
                  'weapononehand: thrust start': 82.0, 'weapononehand: thrust large follow stop': 82.9,
                  'handtohand: chop start': 86.0, 'handtohand: chop large follow stop': 86.8,
                  'handtohand: slash start': 90.0, 'handtohand: slash hit': 90.5,
                  'handtohand: slash large follow stop': 91.0}

    def test_swings_are_sampled_on_the_chops_clock(self):
        """ATTACK-TYPE-ANIMS-62: each melee stance's slash and thrust over SWING_FRAMES frames, the attack's start, hit
        and large follow stop where the chop's are among the swing's frames (the strike lands between the same two
        frames in all three attacks); a chop or attack without a hit key evenly; an attack the skeleton lacks not made,
        named 'missing'."""
        import numpy as np
        import prepare_player_fp_parts as fp
        sk = FakeSkeleton()
        sk.events = dict(self.SWING_KEYS)
        report = {}
        swings = fp.swing_times(sk, report)
        self.assertEqual(fp.SWING_STANCES, ('hh', '1h', '2c', '2w'))
        self.assertEqual(fp.SWING_FRAMES, 10)
        self.assertEqual(report, {'hh-slash': 'even', 'hh-thrust': 'missing', '1h-slash': 'chop clock',
                                  '1h-thrust': 'even', '2c-slash': 'missing', '2c-thrust': 'missing',
                                  '2w-slash': 'missing', '2w-thrust': 'missing'})
        self.assertEqual([(name, stance) for name, stance, _ in swings],
                         [('hh-slash', 'hh'), ('1h-slash', '1h'), ('1h-thrust', '1h')])
        times = dict((name, np.array(t)) for name, _, t in swings)
        self.assertTrue(np.allclose(times['hh-slash'], np.linspace(90.0, 91.0, 10)))
        self.assertTrue(np.allclose(times['1h-thrust'], np.linspace(82.0, 82.9, 10)))
        slash, chop = times['1h-slash'], np.linspace(72.0, 73.0, 10)
        self.assertAlmostEqual(slash[0], 80.0)
        self.assertAlmostEqual(slash[-1], 81.5)
        self.assertTrue((np.diff(slash) > 0).all())
        self.assertEqual(list(slash <= 80.3), list(chop <= 72.6))      # the hit between frames 5 and 6 in both
        self.assertEqual(int((chop <= 72.6).sum()), 6)
        # the shares: before the hit the chop's share of its start to hit, after it of its hit to its stop
        k = 3
        self.assertAlmostEqual((slash[k] - 80.0) / 0.3, (chop[k] - 72.0) / 0.6)
        k = 8
        self.assertAlmostEqual((slash[k] - 80.3) / 1.2, (chop[k] - 72.6) / 0.4)

    def test_swings_follow_the_tool_stance_in_their_stances_view(self):
        """ATTACK-TYPE-ANIMS-62: the swing groups come after the lockpick's stance, '<stance>-<attack>', each frame the
        skeleton's pose at its time in the view of its stance's first frame (as the stance's own swing); a caller that
        gives its own stances (the werewolf's) gets none."""
        import numpy as np
        import prepare_player_fp_parts as fp
        import skeletal_actor as sa
        sk = FakeSkeleton()
        sk.events = dict(sk.events, **self.SWING_KEYS)
        stances = [(s, [i * 4.0 + k * 0.1 for k in range(fp.FRAMES)]) for i, s in enumerate(fp.STANCES)]
        spells = [(s, [30.0 + i * 4.0 + k * 0.1 for k in range(fp.FRAMES)]) for i, s in enumerate(fp.SPELL_STANCES)]
        tools = [(s, [44.0 + i * 4.0 + k * 0.1 for k in range(fp.FRAMES)]) for i, s in enumerate(fp.TOOL_STANCES)]
        saved = fp.stance_times, fp.spell_times, fp.tool_times
        fp.stance_times = lambda skeleton: stances
        fp.spell_times = lambda skeleton: spells
        fp.tool_times = lambda skeleton, fallbacks=None: tools
        try:
            data, bones, _, times = fp.fp_table(sk)
            werewolf = sa.read_table(fp.fp_table(sk, stances=stances)[0])
        finally:
            fp.stance_times, fp.spell_times, fp.tool_times = saved
        table = sa.read_table(data)
        base = fp.FRAMES * (len(fp.STANCES) + 1 + len(fp.SPELL_STANCES) + len(fp.TOOL_STANCES))
        self.assertEqual(table['frames'], base + 3 * fp.SWING_FRAMES)
        self.assertEqual([table['groups'][g] for g in ('hh-slash', '1h-slash', '1h-thrust')],
                         [(base + i * 10, base + i * 10 + 9) for i in range(3)])
        self.assertEqual(table['groups']['pp'], (base - fp.FRAMES, base - 1))
        swings = dict((name, (stance, t)) for name, stance, t in fp.swing_times(sk))
        for name in ('hh-slash', '1h-thrust'):
            stance, ts = swings[name]
            first = dict(stances)[stance][0]
            view = fp.view_matrix(sk.pose(first)('camera')[3, :3])
            for k in (0, 6, fp.SWING_FRAMES - 1):
                world = sa.table_world(table, table['groups'][name][0] + k)
                for bone in ('bip01 r hand', 'weapon bone'):
                    want = np.asarray(sk.pose(ts[k])(bone)) @ view
                    self.assertTrue(np.allclose(world[bones.index(bone)], want, atol=2e-2), (name, k, bone))
        self.assertEqual(werewolf['frames'], base)
        self.assertFalse([g for g in werewolf['groups'] if '-' in g])

    def test_swing_contract_is_the_engines(self):
        """ATTACK-TYPE-ANIMS-62: the engine's swing contract (aw_hand_models.h, aw_hand_models.c AW_HandSwingGroup) is
        the builder's: the swing's first frame of the hands (idle 8, draw 6, lower 4), its 10 frames, the four melee
        stances in the engine's order and the groups' names; the humanoid parts' key counts the 80 frames, the
        werewolf's does not."""
        import prepare_player_fp_parts as fp
        header = (SRC / 'aw_hand_models.h').read_text(encoding='utf-8')
        for line in ('#define AW_HAND_SWING_FIRST 18', '#define AW_HAND_SWING_FRAMES %d' % fp.SWING_FRAMES,
                     '#define AW_HAND_SWING_STANCES %d' % len(fp.SWING_STANCES), '#define AW_HAND_SWING_ATTACKS 3'):
            self.assertIn(line, header)
        self.assertEqual(fp.SWING_TABLE_FRAMES, 80)
        code = (SRC / 'aw_hand_models.c').read_text(encoding='utf-8')
        names = code[code.index('const char *AW_HandSwingGroup(int stance,int attack) {'):]
        names = names[:names.index('\n}\n')]
        for stance in fp.SWING_STANCES:
            self.assertIn('{NULL,"%s","%s"}' % (fp.swing_name(stance, 'slash'), fp.swing_name(stance, 'thrust')), names)
        self.assertEqual(fp.STANCES[:4], fp.SWING_STANCES)      # the engine's stances 0 to 3
        human = fp.unit_inputs(('/d', b'pal', {'slot': 3, 'id': 'b_n_nord_m_forearm'}, 64))
        were = fp.unit_inputs(('/d', b'pal', {'slot': 3, 'id': 'were', 'skeleton': 'were.nif'}, 64))
        self.assertEqual(human['table_frames'], 336 + 80)
        self.assertEqual(were['table_frames'], 336)


class Items(unittest.TestCase):
    def kinds(self):
        return {'CLOT': {'common_shirt_01': item('CLOT', 8, [(3, 'c_shirt', None), (13, 'c_shirt_ua', 'c_shirt_ua_f')]),
                         'common_robe_01': item('CLOT', 4, [(3, 'c_robe', None)]),
                         'plain_robe': item('CLOT', 4, [(3, 'c_robe_plain', None)]),
                         'common_glove_left_01': item('CLOT', 6, [(7, 'c_glove', None)])},
                # the gauntlet's own record: the hand's part, and the wrist named without one (its cuff is in the hand's)
                'ARMO': {'iron_gauntlet_left': item('ARMO', 6, [(7, 'a_gauntlet', None), (9, None, None)]),
                         'iron_cuirass': item('ARMO', 1, [(3, 'a_cuirass', None)]),
                         'iron_helmet': item('ARMO', 0, [(0, 'a_helm', None)])},
                'BODY': {n: [] for n in ('c_shirt', 'c_shirt_ua', 'c_shirt_ua_f', 'c_robe', 'c_robe.1st', 'c_robe_plain',
                                         'c_glove', 'c_glove.1st', 'a_gauntlet', 'a_gauntlet.1st', 'a_cuirass',
                                         'a_helm')}}

    def test_first_person_records_and_robe_sleeves(self):
        import prepare_player_fp_parts as fp
        rows = {r['id']: r for r in fp.fp_item_rows(self.kinds())}
        # the '.1st' record where the game has one (gloves and gauntlets), the arm slots only
        # the wrist a gauntlet names without a part is covered (None), never left to the bare wrist
        self.assertEqual(rows['iron_gauntlet_left']['slots'], {7: ['a_gauntlet.1st', None], 9: None})
        # a glove that names the hand alone leaves the wrist as it is
        self.assertEqual(rows['common_glove_left_01']['slots'], {7: ['c_glove.1st', None]})
        self.assertEqual(rows['common_shirt_01']['slots'], {13: ['c_shirt_ua', 'c_shirt_ua_f']})
        self.assertEqual(rows['iron_gauntlet_left']['rank'], 3)
        # a robe: its first-person sleeves in the chest slot, the arms under them covered
        robe = rows['common_robe_01']['slots']
        self.assertEqual(robe[3], ['c_robe.1st', None])
        self.assertTrue(all(robe[s] is None for s in fp.SLEEVES))
        # nothing on the arms: left out (a robe without its own first-person sleeves, a cuirass, a helmet)
        for gone in ('plain_robe', 'iron_cuirass', 'iron_helmet'):
            self.assertNotIn(gone, rows)

    def test_recipe_is_the_bodys_format(self):
        import prepare_player_fp_parts as fp
        races = [{'race': 'dark elf', 'female': False, 'skin': {6: 'b_hand.1st', 7: 'b_hand.1st', 11: 'b_fore'}}]
        items = fp.fp_item_rows(self.kinds())
        models = {(6, 'b_hand.1st'): 'progs/parts/aa/aaaaaaaaa6.mdl', (7, 'b_hand.1st'): 'progs/parts/aa/aaaaaaaaa7.mdl',
                  (11, 'b_fore'): 'progs/parts/bb/bbbbbbbbbb.mdl', (7, 'a_gauntlet.1st'): 'progs/parts/cc/cccccccccc.mdl',
                  (3, 'c_robe.1st'): 'progs/parts/dd/dddddddddd.mdl'}
        text = fp.recipe_text(races, items, models, (41, 21))
        lines = text.splitlines()
        self.assertEqual(lines[:4], ['AWPP1', 'T h progs/humanoid_1st.awsk 41 21', 'A h 0 -', 'A h 1 -'])
        self.assertIn('R dark|elf 0 h 1.0000 1.0000', lines)
        self.assertIn('S dark|elf 0 7 aaaaaaaaaaa7', lines)
        # a covered wrist is '-,-' (nothing shows), which is not a part without a model: '-/-' leaves the one under it
        self.assertIn('I iron_gauntlet_left 3 7=cccccccccccc/-,cccccccccccc/- 9=-,-', lines)
        # a robe covers the arms the same way
        self.assertIn('I common_glove_left_01 2 7=-/-,-/-', lines)
        self.assertIn('I common_robe_01 24 3=dddddddddddd/-,dddddddddddd/- 11=-,- 12=-,- 13=-,- 14=-,-', lines)
        self.assertTrue(text.isascii() and text.endswith('\n') and '\r' not in text)

    def test_first_person_covers_what_third_person_covers(self):
        """FP-GAUNTLET-BARE-WRIST-79: every arm slot a worn piece covers with nothing on the whole body is covered with
        nothing in first person too, of both sides, whatever the piece; a robe's own cover keeps its rule (with its
        first-person sleeves only)."""
        import prepare_player_fp_parts as fp
        import prepare_player_parts as ppp
        kinds = self.kinds()
        kinds['ARMO'].update({'steel_gauntlet_right': item('ARMO', 7, [(6, 'a_gauntlet', None), (8, None, None)]),
                              'plain_bracer_left': item('ARMO', 9, [(9, 'a_gauntlet', None)]),
                              'empty_cover': item('ARMO', 9, [(9, None, None)])})
        body = {r['id']: r for r in ppp.item_rows(kinds)}
        arms = {r['id']: r for r in fp.fp_item_rows(kinds)}
        covered = {(i, s) for i, r in body.items() if r['rank'] != fp.ROBE_RANK
                   for s, pair in r['slots'].items() if s in fp.FP_SLOTS and not (pair[0] or pair[1])}
        self.assertEqual(covered, {('iron_gauntlet_left', 9), ('steel_gauntlet_right', 8), ('empty_cover', 9)})
        for name, slot in covered:
            self.assertIn(name, arms)
            self.assertIn(slot, arms[name]['slots'])
            self.assertIsNone(arms[name]['slots'][slot], (name, slot))
        self.assertEqual(arms['plain_bracer_left']['slots'], {9: ['a_gauntlet.1st', None]})

    def test_caps_cover_every_slot_drawn(self):
        import prepare_player_fp_parts as fp
        self.assertEqual(set(fp.FP_CAP), set(fp.FP_SLOTS) | {fp.CHEST})
        # about the baked bare arms' own triangles (1,092 for a Nord man, authored topology)
        self.assertLessEqual(sum(fp.FP_CAP[s] for s in fp.FP_SLOTS), 1200)


class Engine(unittest.TestCase):
    def test_native_recipe_reader_reads_the_first_person_recipe(self):
        import test_aga_native_source as native
        native.NativeSourceTests.compile_run(self, 'aga_player_parts_test.c', [SRC / 'aw_player_parts.c'],
                                             cflags=['-fsanitize=address,undefined', '-fno-sanitize-recover=all'])
        test = (ROOT / 'tests/aga_player_parts_test.c').read_text(encoding='utf-8')
        self.assertIn('progs/humanoid_1st.awsk', test)

    def test_arms_from_parts_are_the_default_and_the_baked_arms_stay(self):
        view = (SRC / 'aw_view.c').read_text(encoding='utf-8')
        self.assertIn('{"aw_hand_parts","1",true}', view)
        self.assertIn('Cvar_RegisterVariable(&hand_parts_cvar)', view)
        self.assertIn('view/parts_1st.txt', view)
        self.assertIn('hands on/off', view)
        self.assertIn('aw_hand_parts_apply=hand_parts_apply;aw_view_hand_part=hand_part;', view)
        # read only on a change: the worn ids from the state, never a catalogue (disk) read per frame
        ready = view[view.index('static int hand_parts_ready('):view.index('static int hand_parts_apply(')]
        self.assertIn('aw_state.inventory.equipped[s]', ready)
        # the same outfit keeps the held set while each part is still in its own model slot, by name
        # (VIEW-FIRST-PERSON-OWN-BODY-SHOWN-72, tests/test_fp_arms_map_change.py)
        self.assertIn('if(hparts_current(sig))return 1;', ready)
        current = view[view.index('static int hparts_current(const char *sig) {'):]
        self.assertIn('!strcmp(sig,hparts_sig) && hparts_hold();', current[:current.index('\n}\n')])
        self.assertNotIn('AW_InventoryEquippedItem', ready)
        hands = (SRC / 'aw_hand_models.c').read_text(encoding='utf-8')
        apply = hands[hands.index('int AW_HandModelsApply(void)'):]
        # the parts first, the baked stance arms and bare hands after them (the previous method)
        self.assertLess(apply.index('parts_stance_apply(race,female,&stance,frame)'), apply.index('hand_weapon(index,1)'))
        self.assertIn('path=equipped?appearances[index].torch:appearances[index].hand;', apply)
        self.assertIn('cl.viewent.model!=weapon_base', hands)
        main = (SRC / 'r_main.c').read_text(encoding='utf-8')
        self.assertIn('struct model_s *(*aw_view_hand_part)(int i);', main)
        self.assertLess(main.index('aw_view_hand_part(part)'), main.index('AW_HandWeaponItemApply()'))
        alias = (SRC / 'r_alias.c').read_text(encoding='utf-8')
        self.assertRegex(alias, r'\(paliashdr && paliashdr->aw_skel\)\)\)')
        build = (ROOT / 'tools/build_aga.py').read_text(encoding='utf-8')
        self.assertIn("from prepare_player_fp_parts import image_step;image_step(args.data_files,boot/'id1',out,jobs)",
                      build)

    def test_builder_reads_no_emulated_numbers(self):
        code = re.sub(r'/\*.*?\*/', '', (SRC / 'aw_player_parts.c').read_text(encoding='utf-8'), flags=re.S)
        self.assertNotRegex(code, r'\b(?:sscanf|atof|strtod|strtof|scanf)\s*\(')


if __name__ == '__main__':
    unittest.main()
