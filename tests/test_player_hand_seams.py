# SPDX-License-Identifier: GPL-3.0-only
"""The third-person hands stay on the wrists (PLAYER-3P-HAND-SEAMS-DETACHED-70, docs/THIRD_PERSON.md "The assembled
body"): every playable race's hand part is three shapes of its skin mesh (fingers, thumb, palm: 180, 38 and 72 source
triangles); shared by source triangles the palm, the shape that meets the wrist part, kept 7 of the hand's 32 and its
wrist end folded to a point, a gap of light between wrist and hand on every race and sex. The builder now gives the
shape nearest the hand bone's joint its share first (tools/prepare_player_parts.py hand_quotas, HAND_QUOTAS 'wrist')
and the player-view stage measures every race's wrists against its hands (wrist_seams, HAND_SEAM_LIMIT).

The reduction case below is a hand of the game's proportions (model units: a palm 6 long and 72 triangles, fingers 7
long, the wrist part reaching 1.5 into the palm): at the v0.0.70 split ('faces') the palm keeps 7 of the 32 and the
wrist's end stands 1.7 off the hand, with the fix the palm keeps 20 and it stays on. Every race's and sex's own hands
are measured by the stage itself (wrist_seams; the game's data is not in the repository)."""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))


def tube(radius, t0, t1, rings, sides, centre=(0., 0.), flat=1.):
    """A closed tube along +z (the arm's axis) from T0 to T1: RINGS segments, SIDES around, both ends capped, its
    section RADIUS wide and FLAT x RADIUS deep. Returns (points, faces)."""
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    points = []
    for k in range(rings + 1):
        z = t0 + (t1 - t0) * k / rings
        points.extend((centre[0] + radius * np.cos(x), centre[1] + flat * radius * np.sin(x), z) for x in a)
    points.append((centre[0], centre[1], t0))
    points.append((centre[0], centre[1], t1))
    faces = []
    for k in range(rings):
        for i in range(sides):
            p, q = k * sides + i, k * sides + (i + 1) % sides
            faces.extend(((p, q, q + sides), (p, q + sides, p + sides)))
    low, high = len(points) - 2, len(points) - 1
    top = rings * sides
    for i in range(sides):
        faces.append((low, (i + 1) % sides, i))
        faces.append((high, top + i, top + (i + 1) % sides))
    return np.array(points, float), np.array(faces, int)


def shape(parts, slot=6, name='Tri Right Hand'):
    """One shape of a part as npc_geometry.assemble gives it (frame 0 only) from [(points, faces)]."""
    points, faces = [], []
    for p, f in parts:
        faces.append(f + sum(len(x) for x in points))
        points.append(p)
    return {'name': name, 'part': slot, 'positions': np.concatenate(points)[None], 'faces': np.concatenate(faces)}


def hand():
    """[fingers, thumb, palm] of a hand along +z from its joint at the origin (the palm's wrist end at z 0), with the
    game's proportions of triangles (fingers 192, thumb 40, palm 72; the game's 180, 38, 72)."""
    fingers = shape([tube(.55, 6., 13., 5, 4, (x, 0.)) for x in (-1.5, -.5, .5, 1.5)])
    thumb = shape([tube(.6, 1.5, 6., 4, 4, (2.6, 0.))])
    palm = shape([tube(2.5, 0., 6., 2, 12)])
    return [fingers, thumb, palm]


def reduce(shapes, quotas):
    """Each shape reduced as npc_geometry._bake reduces a hand's shape (welded, simplify_shape, no shell kept): one
    point and face list of the whole part."""
    from npc_geometry import simplify_shape
    points, faces = [], []
    for s, q in zip(shapes, quotas):
        p, ix = np.unique(np.round(s['positions'][0], 5), axis=0, return_inverse=True)
        f = np.asarray(ix).reshape(-1)[np.asarray(s['faces'])]
        if len(f) > q:
            p, f = simplify_shape(p, f.astype(np.int32), int(q), False)
        faces.append(np.asarray(f) + sum(len(x) for x in points))
        points.append(np.asarray(p, float))
    return np.concatenate(points), np.concatenate(faces)


class HandQuotas(unittest.TestCase):
    def test_the_shape_at_the_wrist_takes_its_share_first(self):
        import prepare_player_parts as ppp
        shapes = hand()
        self.assertEqual([len(s['faces']) for s in shapes], [192, 40, 72])
        # the v0.0.70 split: by source triangles, the palm 7 of 32
        self.assertEqual(list(ppp.quotas_for(shapes, 32)), [20, 4, 7])
        q = ppp.hand_quotas(shapes, 32, (0., 0., 0.))
        self.assertEqual(int(q[2]), 20)                              # the palm: 0.625 of 32
        self.assertLessEqual(int(q.sum()), 32)                       # the hand's cap holds
        self.assertTrue(all(1 <= int(x) <= len(s['faces']) for x, s in zip(q, shapes)))
        # the game's split (fingers 180, thumb 38, palm 72; the beast races 212, 46, 72): 9, 2 and the palm 20
        game = [{'faces': np.zeros((n, 3)), 'positions': np.full((1, 3, 3), d)} for n, d in ((180, 9.), (38, 4.), (72, 1.))]
        self.assertEqual(list(ppp.hand_quotas(game, 32, (0., 0., 0.))), [9, 2, 20])
        beast = [dict(game[0], faces=np.zeros((212, 3))), dict(game[1], faces=np.zeros((46, 3))), game[2]]
        self.assertEqual(list(ppp.hand_quotas(beast, 32, (0., 0., 0.))), [9, 2, 20])

    def test_other_parts_keep_their_split(self):
        import prepare_player_parts as ppp
        shapes = hand()
        for slot in (3, 4, 8, 11, 13, 21):           # a robe's or a shirt's slots, the wrists, the forearms ...
            self.assertEqual(list(ppp.part_quotas(slot, shapes, 32, (0., 0., 0.))), list(ppp.quotas_for(shapes, 32)))
        # one shape, a part within its cap or no joint (a skeleton without the bone): the split by triangles
        self.assertEqual(list(ppp.hand_quotas(shapes[2:], 32, (0., 0., 0.))), list(ppp.quotas_for(shapes[2:], 32)))
        self.assertEqual(list(ppp.hand_quotas(shapes, 400, (0., 0., 0.))), [192, 40, 72])
        self.assertEqual(list(ppp.part_quotas(6, shapes, 32, None)), list(ppp.quotas_for(shapes, 32)))
        old = ppp.HAND_QUOTAS
        try:
            ppp.HAND_QUOTAS = 'faces'
            self.assertEqual(list(ppp.part_quotas(6, shapes, 32, (0., 0., 0.))), list(ppp.quotas_for(shapes, 32)))
            ppp.HAND_QUOTAS = 'palm'
            with self.assertRaises(ValueError):
                ppp.part_quotas(6, shapes, 32, (0., 0., 0.))
        finally:
            ppp.HAND_QUOTAS = old
        self.assertEqual(ppp.HAND_QUOTAS, 'wrist')
        self.assertEqual(set(ppp.HAND_BONES), {6, 7})

    def test_only_a_races_own_hands(self):
        # BYDT: part, vampire, flags, kind (0 skin, 1 clothing, 2 armour); the hand part is 5
        import prepare_player_parts as ppp
        kinds = {'BODY': {'b_n_nord_m_hands': [('BYDT', bytes([5, 0, 0, 0]))],
                          'b_v_nord_m_hands': [('BYDT', bytes([5, 1, 0, 0]))],
                          'c_glove_common1': [('BYDT', bytes([5, 0, 0, 1]))],
                          'a_iron_gauntlet': [('BYDT', bytes([5, 0, 0, 2]))]}}
        self.assertTrue(ppp.skin_hand(kinds, ppp.part_dict(6, 'b_n_nord_m_hands', 'b\\B_N_Nord_M_Skins.nif')))
        self.assertTrue(ppp.skin_hand(kinds, ppp.part_dict(7, 'b_n_nord_m_hands', 'b\\B_N_Nord_M_Skins.nif')))
        for slot, body in ((6, 'b_v_nord_m_hands'), (6, 'c_glove_common1'), (7, 'a_iron_gauntlet'),
                           (6, 'no_such_part'), (8, 'b_n_nord_m_hands')):
            self.assertFalse(ppp.skin_hand(kinds, ppp.part_dict(slot, body, 'x.nif')), (slot, body))
        self.assertFalse(ppp.skin_hand(None, ppp.part_dict(6, 'b_n_nord_m_hands', 'x.nif')))


class WristGap(unittest.TestCase):
    def wrist(self):
        # the wrist part: from the forearm to 1.5 into the palm, a little narrower than the palm (12 triangles as the
        # game's wrist parts are baked)
        return tube(2.4, -11., 1.5, 1, 3)

    def test_the_old_split_leaves_the_wrist_off_the_hand_and_the_fix_keeps_it(self):
        # measured when written: the unreduced hand 0.00, the v0.0.70 split (palm 7 of 32) 1.72, the fix (palm 20)
        # 0.19; the game's hands: 0.25 to 1.15 unreduced, 0.14 to 3.99 at the v0.0.70 split (26 of 40 over the
        # stage's limit), 0.55 to 1.56 with the fix (the stage's wrist_seams over every race and sex)
        import prepare_player_parts as ppp
        shapes = hand()
        wrist, wrist_faces = self.wrist()
        whole = ppp.wrist_gap(*reduce(shapes, [len(s['faces']) for s in shapes]), wrist, wrist_faces)
        self.assertLess(whole, .25)                           # the unreduced hand holds the wrist's end
        old = ppp.HAND_QUOTAS
        try:
            ppp.HAND_QUOTAS = 'faces'
            before = ppp.wrist_gap(*reduce(shapes, ppp.part_quotas(6, shapes, ppp.SLOT_CAP[6], (0., 0., 0.))),
                                   wrist, wrist_faces)
        finally:
            ppp.HAND_QUOTAS = old
        after = ppp.wrist_gap(*reduce(shapes, ppp.part_quotas(6, shapes, ppp.SLOT_CAP[6], (0., 0., 0.))),
                              wrist, wrist_faces)
        self.assertGreater(before, 1.)                        # the v0.0.70 split: the palm's wrist end folded
        self.assertLess(after, .5)                            # the fix: the palm keeps it at the same cap
        self.assertLessEqual(after, ppp.HAND_SEAM_LIMIT)

    def test_gap_measure(self):
        import prepare_player_parts as ppp
        palm, palm_faces = tube(2.5, 0., 6., 5, 6)
        wrist, wrist_faces = self.wrist()
        # the wrist's end inside the palm: 0 (inside counts as held)
        self.assertEqual(ppp.wrist_gap(palm, palm_faces, wrist, wrist_faces), 0.)
        # a hand 3 units down the arm from the wrist's end: the gap between the surfaces
        apart = palm + (0., 0., 4.5)
        self.assertAlmostEqual(ppp.wrist_gap(apart, palm_faces, wrist, wrist_faces), 3., places=1)
        # a hand whose wrist end folded to a point (its first three rings on the axis): the wrist's end stands off it
        point = palm.copy()
        point[:18, :2] = 0.
        self.assertGreater(ppp.wrist_gap(point, palm_faces, wrist, wrist_faces), 1.)
        # inside and outside a closed surface
        self.assertGreater(float(ppp.winding([(0., 0., 3.)], palm[palm_faces])[0]), .9)
        self.assertLess(float(ppp.winding([(0., 0., 9.)], palm[palm_faces])[0]), .1)


class Wiring(unittest.TestCase):
    def test_bake_and_stage_use_it(self):
        source = (ROOT / 'tools/prepare_player_parts.py').read_text(encoding='utf-8')
        bake = source[source.index('def bake_part('):source.index('def player_profile(')]
        self.assertIn("joint = hand_joint(rig, times, part['slot']) if skin_hand(kinds, part) else None", bake)
        self.assertNotIn('quotas_for(', bake)            # every split of the bake through part_quotas
        self.assertEqual(bake.count('quotas=quotas(use)'), 2)
        stage = source[source.index('def prepare('):source.index('def _safe_bake(')]
        self.assertIn('seams = wrist_seams(races, models, results', stage)
        self.assertIn("if over and HAND_QUOTAS == 'wrist':", stage)
        self.assertIn("'wrist_seams': {", stage)


if __name__ == '__main__':
    unittest.main()
