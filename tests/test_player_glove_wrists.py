# SPDX-License-Identifier: GPL-3.0-only
"""Gloves and gauntlets stay joined to the wrist in third person (PLAYER-3P-HAND-SEAMS-DETACHED-70, docs/THIRD_PERSON.md
"The assembled body"). A glove's or gauntlet's hand part is several shapes of its mesh (fingers, thumb, palm, a cuff, a
plate along the forearm), and which shape meets the arm differs per item: shared by source triangles (the split up to
v0.0.71-dev2) a cuff kept a few of the hand's 32 triangles and folded, so the arm's end stood off the gauntlet. The
builder now measures a ladder of splits per part against every arm part that meets it worn on every race and sex
(tools/prepare_player_parts.py hand_ladder, item_hand_split, ITEM_HAND_QUOTAS 'ladder') and the player-view stage
measures every glove and gauntlet worn on every race against the arm that meets it (item_wrist_seams, arm_end_gap,
HAND_SEAM_LIMIT, config/player-hand-seams-known.json).

The cases below are a gauntlet of the game's proportions (model units: fingers 7 long, a palm 6 long, a cuff from 6
behind the palm round the end of a forearm 2.4 thick); every glove and gauntlet of the game's data is measured by the
stage itself (the game's data is not in the repository)."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))


def tube(radius, t0, t1, rings, sides, centre=(0., 0.), caps=True, arc=None):
    """A tube along +z from T0 to T1: RINGS segments, SIDES around (over ARC radians when given: an open plate), its
    ends capped when CAPS. Returns (points, faces) in model units."""
    full = arc is None
    a = np.linspace(0, 2 * np.pi if full else arc, sides, endpoint=not full)
    points = []
    for k in range(rings + 1):
        z = t0 + (t1 - t0) * k / rings
        points.extend((centre[0] + radius * np.cos(x), centre[1] + radius * np.sin(x), z) for x in a)
    faces = []
    for k in range(rings):
        for i in range(sides if full else sides - 1):
            p, q = k * sides + i, k * sides + (i + 1) % sides
            faces.extend(((p, q, q + sides), (p, q + sides, p + sides)))
    if caps and full:
        low, high = len(points), len(points) + 1
        points.append((centre[0], centre[1], t0))
        points.append((centre[0], centre[1], t1))
        top = rings * sides
        for i in range(sides):
            faces.append((low, (i + 1) % sides, i))
            faces.append((high, top + i, top + (i + 1) % sides))
    return np.array(points, float), np.array(faces, int)


def shape(parts, slot=6, name='Tri Right Hand'):
    """One shape as npc_geometry.assemble gives it (frame 0; assemble's units: the model's times .25)."""
    points, faces = [], []
    for p, f in parts:
        faces.append(f + sum(len(x) for x in points))
        points.append(p)
    return {'name': name, 'part': slot, 'positions': (np.concatenate(points) * .25)[None], 'faces': np.concatenate(faces)}


def gauntlet():
    """[fingers, thumb, palm, cuff] of a gauntlet along +z, its hand joint at the origin (432, 40, 72 and 96 source
    triangles: the split by source triangles gives the cuff 4 of 32)."""
    fingers = shape([tube(.55, 6., 13., 8, 6, (x, 0.)) for x in (-1.5, -.5, .5, 1.5)])
    thumb = shape([tube(.6, 1.5, 6., 4, 4, (2.6, 0.))])
    palm = shape([tube(2.5, 0., 6., 2, 12)])
    cuff = shape([tube(3.0, -6., 1., 4, 12, caps=False)])
    return [fingers, thumb, palm, cuff]


def forearm(end=-2.):
    """A forearm 2.6 thick ending at END inside the cuff, as its 20-triangle part is baked."""
    return tube(2.6, -20., end, 1, 5)


class ArmEndGap(unittest.TestCase):
    def test_a_plate_along_the_forearm_is_no_gap(self):
        # a gauntlet whose plate reaches back along one side of the forearm (60 degrees, 4.5 off the axis) makes the
        # hand's span long; wrist_gap counts the forearm's own surface beside the plate, the arm's end is held
        import prepare_player_parts as ppp
        palm = tube(2.8, -1., 6., 4, 12)
        plate = tube(4.5, -16., -1., 3, 4, caps=False, arc=np.pi / 3)
        hand = np.concatenate((palm[0], plate[0]))
        faces = np.concatenate((palm[1], plate[1] + len(palm[0])))
        arm, arm_faces = tube(2.4, -20., 1., 3, 6)          # its end 1 into the palm
        self.assertGreater(ppp.wrist_gap(hand, faces, arm, arm_faces), ppp.HAND_SEAM_LIMIT)
        self.assertLess(ppp.arm_end_gap(hand, faces, arm, arm_faces), .25)
        # an arm whose end stands 3 short of the palm: a gap both ways
        short, short_faces = tube(2.4, -20., -4., 3, 6)
        self.assertGreater(ppp.arm_end_gap(palm[0], palm[1], short, short_faces), 2.5)

    def test_the_band_keeps_the_race_hands_measure(self):
        # a wrist part reaching 1.5 into the palm (the races' hands): every vertex in the hand's span is within the
        # band, so arm_end_gap and wrist_gap agree (the race hands' stage check keeps wrist_gap)
        import prepare_player_parts as ppp
        palm, palm_faces = tube(2.5, 0., 6., 5, 6)
        wrist, wrist_faces = tube(2.4, -11., 1.5, 1, 3)
        for shift in (0., 2., 4.5):
            moved = palm + (0., 0., shift)
            self.assertAlmostEqual(ppp.wrist_gap(moved, palm_faces, wrist, wrist_faces),
                                   ppp.arm_end_gap(moved, palm_faces, wrist, wrist_faces), places=6)
        self.assertGreaterEqual(ppp.ARM_END_BAND, 1.6)


class ArmPart(unittest.TestCase):
    SKIN = {8: 'b_n_nord_m_wrist', 9: 'b_n_nord_m_wrist', 11: 'b_n_nord_m_forearm', 12: 'b_n_nord_m_forearm'}

    def test_what_meets_a_hand(self):
        import prepare_player_parts as ppp
        glove = {'slots': {6: ['c_glove_common1', None]}}                          # names no wrist: the race's
        self.assertEqual(ppp.arm_part(glove, 6, False, self.SKIN), (8, 'b_n_nord_m_wrist'))
        gauntlet = {'slots': {6: ['a_iron_gauntlet', None], 8: [None, None]}}      # covers the wrist: the forearm
        self.assertEqual(ppp.arm_part(gauntlet, 6, False, self.SKIN), (11, 'b_n_nord_m_forearm'))
        own = {'slots': {7: ['a_x_hand', None], 9: ['a_x_wrist', 'a_x_wrist_f']}}  # its own wrist part, by sex
        self.assertEqual(ppp.arm_part(own, 7, False, self.SKIN), (9, 'a_x_wrist'))
        self.assertEqual(ppp.arm_part(own, 7, True, self.SKIN), (9, 'a_x_wrist_f'))
        fore = {'slots': {7: ['a_x_hand', None], 9: [None, None], 12: ['a_x_bracer', None]}}
        self.assertEqual(ppp.arm_part(fore, 7, True, self.SKIN), (12, 'a_x_bracer'))
        nothing = {'slots': {6: ['a_x_hand', None], 8: [None, None], 11: [None, None]}}
        self.assertIsNone(ppp.arm_part(nothing, 6, False, self.SKIN))
        self.assertEqual(ppp.arm_part(glove, 6, False, {11: 'b_n_x_forearm'}), (11, 'b_n_x_forearm'))

    def test_every_race_and_sex_wears_it(self):
        import prepare_player_parts as ppp
        races = [{'race': 'nord', 'female': False, 'skeleton': 'meshes/base_anim.nif', 'skin': self.SKIN},
                 {'race': 'nord', 'female': True, 'skeleton': 'meshes/base_anim.nif', 'skin': self.SKIN},
                 {'race': 'khajiit', 'female': False, 'skeleton': 'meshes/base_animkna.nif', 'skin': self.SKIN}]
        items = [{'id': 'iron_gauntlet_right', 'slots': {6: ['a_iron_gauntlet', 'a_iron_gauntlet_f'], 8: [None, None]}},
                 {'id': 'boots', 'slots': {6: ['a_x', None]}, 'beast': False},
                 {'id': 'robe', 'slots': {3: ['c_robe', None]}},
                 {'id': 'werewolf robe', 'slots': {6: ['w_x', None]}, 'worn_on': ('werewolf', 'w')}]
        uses = ppp.item_hand_uses(races, items)
        self.assertEqual([(u[0], u[2], u[4], u[5], u[6]) for u in uses if u[0] == 'iron_gauntlet_right'],
                         [('iron_gauntlet_right', False, 'a_iron_gauntlet', 'nord', 11),
                          ('iron_gauntlet_right', True, 'a_iron_gauntlet_f', 'nord', 11),
                          ('iron_gauntlet_right', False, 'a_iron_gauntlet', 'khajiit', 11)])
        self.assertEqual({u[3] for u in uses if u[0] == 'boots'}, {'meshes/base_anim.nif'})
        self.assertFalse([u for u in uses if u[0] in ('robe', 'werewolf robe')])


class HandLadder(unittest.TestCase):
    def arms(self):
        a, f = forearm()
        return [(a, f)]

    def test_the_cuff_folds_at_the_split_by_source_triangles_and_the_ladder_keeps_it(self):
        import prepare_player_parts as ppp
        shapes = gauntlet()
        self.assertEqual([len(s['faces']) for s in shapes], [432, 40, 72, 96])
        joint, parent = (0., 0., 0.), (0., 0., -5.)
        self.assertEqual(ppp.wrist_side_shapes(shapes, joint, parent), [2, 3])     # the palm and the cuff
        self.assertEqual(list(ppp.quotas_for(shapes, 32)), [21, 2, 3, 4])
        arm, arm_faces = forearm()
        # unreduced, the forearm's end inside the cuff is held
        whole = ppp.reduced_part(shapes, [len(s['faces']) for s in shapes])
        self.assertLess(ppp.arm_end_gap(whole[0], whole[1], arm, arm_faces), .5)
        # the v0.0.70 split: the cuff's 4 triangles fold and the forearm's end stands off it (measured when written:
        # 2.52; the ladder's split 1.36)
        before = ppp.reduced_part(shapes, ppp.quotas_for(shapes, 32))
        self.assertGreater(ppp.arm_end_gap(before[0], before[1], arm, arm_faces), ppp.HAND_SEAM_LIMIT)
        q, facts = ppp.hand_ladder(shapes, 32, joint, parent, self.arms())
        after = ppp.reduced_part(shapes, q)
        self.assertLessEqual(len(after[1]), 32)                                     # the hand's cap holds
        self.assertLessEqual(int(np.sum(q)), 32)
        self.assertTrue(all(1 <= int(x) <= len(s['faces']) for x, s in zip(q, shapes)))
        self.assertGreater(int(q[3]), 4)                                            # the cuff got its triangles
        self.assertTrue(facts['held'])
        self.assertLessEqual(facts['gap'], ppp.HAND_LADDER_TARGET)
        self.assertAlmostEqual(facts['gap'], ppp.arm_end_gap(after[0], after[1], arm, arm_faces), places=3)

    def test_the_bake_and_pose_decide(self):
        # POSED: each rung as the stage measures it (here: the reduction moved off the forearm by a rung's count, so
        # only the rungs the callback holds are kept); at most HAND_LADDER_BAKES of them, the first within target kept
        import prepare_player_parts as ppp
        shapes = gauntlet()
        calls = []

        def posed(q):
            calls.append([int(x) for x in q])
            points, faces = ppp.reduced_part(shapes, q)
            return (points, faces) if len(calls) > 1 else (points + (0., 0., 40.), faces)
        q, facts = ppp.hand_ladder(shapes, 32, (0., 0., 0.), (0., 0., -5.), self.arms(), posed)
        self.assertEqual(facts['baked'], 2)                                         # the first rung failed when posed
        self.assertEqual([int(x) for x in q], calls[1])
        self.assertTrue(facts['held'])
        self.assertLessEqual(len(calls), ppp.HAND_LADDER_BAKES)

    def test_parts_the_ladder_leaves_alone(self):
        import prepare_player_parts as ppp
        shapes = gauntlet()
        joint, parent = (0., 0., 0.), (0., 0., -5.)
        for args in ((shapes, 32, joint, parent, []), (shapes[:1], 32, joint, parent, self.arms()),
                     (shapes, 4000, joint, parent, self.arms())):
            q, facts = ppp.hand_ladder(*args)
            self.assertEqual(list(q), list(ppp.quotas_for(args[0], args[1])))
            self.assertEqual(facts['rung'], 'faces')
        # a race's own hand, a part without arms, another slot or the 'faces' method: no ladder at all
        part = ppp.part_dict(6, 'b_n_nord_m_hands', 'b\\B_N_Nord_M_Skins.nif')
        self.assertIsNone(ppp.item_hand_split('', b'', None, None, '', part, shapes, 32, None, None))
        part = dict(ppp.part_dict(8, 'a_x_wrist', 'a\\x.nif'), meets=[[11, 'b\\x.nif']])
        self.assertIsNone(ppp.item_hand_split('', b'', None, None, '', part, shapes, 32, None, None))
        old = ppp.ITEM_HAND_QUOTAS
        try:
            ppp.ITEM_HAND_QUOTAS = 'faces'
            part = dict(ppp.part_dict(6, 'a_x', 'a\\x.nif'), meets=[[11, 'b\\x.nif']])
            self.assertIsNone(ppp.item_hand_split('', b'', None, None, '', part, shapes, 32, None, None))
            ppp.ITEM_HAND_QUOTAS = 'bones'
            with self.assertRaises(ValueError):
                ppp.item_hand_split('', b'', None, None, '', part, shapes, 32, None, None)
        finally:
            ppp.ITEM_HAND_QUOTAS = old
        self.assertEqual(ppp.ITEM_HAND_QUOTAS, 'ladder')

    def test_quotas_fitted_to_the_drawn_triangles(self):
        import prepare_player_parts as ppp
        shapes = gauntlet()
        q, points, faces = ppp.fitted_quotas(shapes, [15, 3, 5, 7], [3], 400)
        self.assertEqual(q, [15, 3, 5, 7])                                          # within the limit: as given
        q, points, faces = ppp.fitted_quotas(shapes, [15, 3, 5, 7], [3], 20)
        self.assertLessEqual(len(faces), 20)
        self.assertEqual(q[3], 7)                                                   # the kept shape is never a donor
        self.assertEqual(len(ppp.reduced_part(shapes, q)[1]), len(faces))
        self.assertTrue(all(x >= 1 for x in q))


class KnownSeams(unittest.TestCase):
    def test_every_listed_part_carries_its_register_entry_and_gap(self):
        import prepare_player_parts as ppp
        rows = json.loads((ROOT / ppp.KNOWN_ITEM_SEAMS).read_text(encoding='utf-8'))['parts']
        self.assertTrue(rows)
        for row in rows:
            self.assertTrue(row['register'] and row['reason'])
            self.assertIn(row['skeleton'], ('h', 'k'))
            self.assertIn(row['slot'], (6, 7))
            self.assertGreater(row['gap'], ppp.HAND_SEAM_LIMIT)       # listed only past the limit
            # and under the worst gap of the split by triangles on the game's data with every master (4.44, the
            # Bear gauntlets on an Orc man): the parts no split at the cap holds, one-shape meshes and a shared model
            self.assertLess(row['gap'], 4.0)
        known = ppp.known_item_seams()
        self.assertEqual(len(known), len(rows))                       # one row per part
        self.assertEqual(known[('h', 6, 'a/a_art_fists_gauntlets.nif')], 2.21)
        self.assertEqual(known[('k', 7, 'a/a_darkbrotherhood_skin.nif')], 3.09)
        self.assertEqual(ppp.seam_key({'skeleton': 'h', 'slot': '7', 'mesh': 'a\\A_Daedric_Skins.nif'}),
                         ('h', 7, 'a/a_daedric_skins.nif'))


class Wiring(unittest.TestCase):
    def test_bake_and_stage_use_it(self):
        source = (ROOT / 'tools/prepare_player_parts.py').read_text(encoding='utf-8')
        bake = source[source.index('def bake_part('):source.index('def player_profile(')]
        self.assertIn('ladder = item_hand_split(data, palette, rig, times, skeleton, part, shapes, cap, table_read, '
                      'posed_at_cap)', bake)
        self.assertIn('if ladder is not None and use == cap:', bake)
        self.assertIn("made['hand_split']", bake)
        stage = source[source.index('def prepare('):source.index('def _safe_bake(')]
        self.assertIn('uses = item_hand_uses(races, items)', stage)
        self.assertIn('meets = item_hand_meets(kinds, assets, uses)', stage)
        self.assertIn("part['meets'] = arms", stage)
        self.assertIn('if arms and not skin_hand(kinds, part):', stage)
        self.assertIn("del t[3]['meets']", stage)          # a model shared with a race's hand keeps the races' split
        self.assertIn('item_seams = item_wrist_seams(uses, models, results, seam_tables)', stage)
        self.assertIn("if item_stop and ITEM_HAND_QUOTAS == 'ladder':", stage)
        self.assertIn("'item_wrist_seams': {", stage)


if __name__ == '__main__':
    unittest.main()
