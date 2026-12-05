# SPDX-License-Identifier: GPL-3.0-only
"""The outer-hull check of a reduced actor model (tools/outer_hull.py; MESH-SEAM-METHOD-62, MESH-REDUCTION-SEAMS-62,
ACTOR-PACK-GUAR-MESH-BROKEN-64): a reduced model keeps the original's outer measures (extent, girth, hull, no new
open edge, every seam closed). Synthetic shapes, no game files; the last class holds the rows the check measured on
the v0.0.67 release library (numbers only), so the verdict on those models is kept."""
import importlib.util
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import outer_hull as H  # noqa: E402

GEOMETRY = all(importlib.util.find_spec(n) for n in ('scipy',))


def tube(radius, z0, z1, around=16, rings=6, bottom=False, top=False, centre=(0.0, 0.0)):
    """(points, faces) of a tube along z, wound outward, with optional flat caps."""
    pts = []
    for k in range(rings + 1):
        z = z0 + (z1 - z0) * k / rings
        for i in range(around):
            a = 2 * np.pi * i / around
            pts.append((centre[0] + radius * np.cos(a), centre[1] + radius * np.sin(a), z))
    faces = []
    for k in range(rings):
        for i in range(around):
            a, b = k * around + i, k * around + (i + 1) % around
            c, d = a + around, b + around
            faces += [(a, b, d), (a, d, c)]
    if bottom:
        pts.append((centre[0], centre[1], z0))
        m = len(pts) - 1
        faces += [(m, (i + 1) % around, i) for i in range(around)]
    if top:
        pts.append((centre[0], centre[1], z1))
        m = len(pts) - 1
        base = rings * around
        faces += [(m, base + i, base + (i + 1) % around) for i in range(around)]
    return np.array(pts, float), np.array(faces, int)


def shape(name, pts, faces, part=0):
    return {'name': name, 'part': part, 'positions': np.asarray(pts, float)[None], 'faces': np.asarray(faces, int)}


def whole(shapes):
    """The source shapes as one reduced model would carry them (every triangle kept)."""
    return H.source_whole(shapes)


def body():
    """A body tube (closed at the bottom) and a head tube (closed at the top) that meet at the ring z = 8."""
    b = tube(3.0, 0.0, 8.0, bottom=True)
    h = tube(3.0, 8.0, 12.0, top=True)
    return [shape('Tri Body', *b), shape('Tri Head', *h)]


@unittest.skipUnless(GEOMETRY, 'scipy is needed for the surface and seam measures')
class MeasureTests(unittest.TestCase):
    def test_whole_model_keeps_every_measure(self):
        shapes = body()
        pts, faces = whole(shapes)
        row = H.measure(shapes, pts, faces)
        self.assertEqual(row['extent'], [1.0, 1.0, 1.0])
        self.assertEqual(row['open'], 0)
        self.assertEqual(row['seam_gap'], 0.0)
        self.assertGreaterEqual(row['hull'], 0.999)
        self.assertGreaterEqual(row['least_girth'], 0.99)
        self.assertEqual(H.problems(row), [])

    def test_a_part_pulled_off_a_welded_seam_fails(self):
        # the old behaviour on a creature: each shape reduced alone, its rim pulled back from the shape it shares the
        # seam with (the guar's plates apart, ACTOR-PACK-GUAR-MESH-BROKEN-64): new open edges in the welded hull
        shapes = body()
        pts, faces = whole(shapes)
        moved = pts.copy()
        head = np.arange(len(shapes[0]['positions'][0]), len(pts))
        moved[head, 2] += 1.5
        row = H.measure(shapes, moved, faces)
        self.assertGreater(row['open'], 0)
        self.assertIn('new open edge', '; '.join(H.problems(row)))

    def test_a_part_standing_apart_from_the_part_it_rests_on_fails(self):
        # an NPC's neck rests on the chest without sharing its points (a join, not a welded seam): pulled up off it,
        # the head and neck stand apart from the body (NPC-JOINT-GAPS-33); the open edges cannot see it, the join can
        torso = tube(4.0, 0.0, 8.0, bottom=True, top=True)
        neck = tube(1.5, 8.0, 10.0, around=10, rings=3, top=True)
        shapes = [shape('Tri Chest', *torso, part=3), shape('Tri Neck', *neck, part=2)]
        pts, faces = whole(shapes)
        self.assertEqual(H.problems(H.measure(shapes, pts, faces)), [])
        moved = pts.copy()
        moved[len(torso[0]):, 2] += 1.0
        row = H.measure(shapes, moved, faces)
        # the gap is read half a unit in from the rim (npc_seam_audit.INSET), so one intact side bounds it; the share
        # of the joins' length left open sees the whole rim pulled away
        self.assertGreater(row['seam_open'], H.SEAM_OPEN_MAX)
        self.assertEqual(row['seam_gap_at'], 'Tri Neck / Tri Chest')
        self.assertIn('seam open', '; '.join(H.problems(row)))

    def test_a_hole_in_the_hull_fails(self):
        shapes = body()
        pts, faces = whole(shapes)
        row = H.measure(shapes, pts, np.delete(faces, [10, 11, 26, 27], axis=0))
        self.assertGreater(row['open'], 0)
        self.assertTrue(any('new open edge' in p for p in H.problems(row)))

    def test_a_stick_limb_fails_on_its_girth(self):
        limb = [shape('Tri Arm', *tube(2.0, 0.0, 10.0, rings=8))]
        thin = tube(0.6, 0.0, 10.0, rings=8)
        row = H.measure(limb, thin[0], thin[1])
        self.assertLess(row['least_girth'], H.GIRTH_KEEP)
        self.assertTrue(any(p.startswith('girth under') for p in H.problems(row)))

    def test_a_narrowed_body_fails_on_its_extent(self):
        shapes = body()
        pts, faces = whole(shapes)
        narrow = pts * [0.9, 1.0, 1.0]
        row = H.measure(shapes, narrow, faces)
        self.assertAlmostEqual(row['extent'][0], 0.9, places=2)
        self.assertTrue(any(p.startswith('extent x') for p in H.problems(row)))

    def test_lost_surface_lowers_the_hull(self):
        shapes = body()
        pts, faces = whole(shapes)
        keep = faces[: len(faces) // 2]
        row = H.measure(shapes, pts, keep)
        self.assertLess(row['hull'], H.HULL_KEEP)


@unittest.skipUnless(GEOMETRY, 'scipy is needed for the surface measures')
class ClearanceTests(unittest.TestCase):
    """OUTER-HULL-NO-CLEARANCE-72: a worn part still holds the bare body it covers. A sleeve reduced narrower than the
    wrist inside it keeps every other measure (both surfaces stay within the hull's tolerance of their source), so
    only the clearance sees the wrist come through it (the common robe's sleeves at 336 faces)."""

    def wearer(self):
        """A bare forearm (the race's own mesh: a skin shape) in a sleeve about half a unit off it (beyond
        CLEAR_TOUCH), and a wide worn piece beside them that holds the box."""
        arm = tube(1.0, 0.0, 10.0, around=12, rings=10)
        sleeve = tube(1.5, 2.0, 8.0, around=16, rings=6)
        coat = tube(3.0, 0.0, 10.0, around=16, rings=4, centre=(20.0, 0.0))
        return [shape('Tri B_N_Imperial_M_Forearm', *arm, part=6), shape('Tri Robe Sleeve', *sleeve, part=9),
                shape('Tri Robe Body', *coat, part=3)]

    def narrowed(self, shapes, scale):
        """The source whole with the sleeve's points pulled towards its axis by SCALE."""
        pts, faces = whole(shapes)
        out = pts.copy()
        at = len(shapes[0]['positions'][0])
        sleeve = slice(at, at + len(shapes[1]['positions'][0]))
        out[sleeve, :2] *= scale
        return out, faces

    def arm_only(self, shapes):
        return {'forearm': np.arange(len(shapes[0]['faces']))}

    def test_the_source_holds_its_body(self):
        shapes = self.wearer()
        row = H.measure(shapes, *whole(shapes), self.arm_only(shapes))
        self.assertEqual(row['clear_out'], 0.0)
        self.assertGreater(row['clear_held'], H.CLEAR_MIN)
        self.assertEqual(H.problems(row), [])

    def test_a_sleeve_narrower_than_the_arm_fails(self):
        shapes = self.wearer()
        row = H.measure(shapes, *self.narrowed(shapes, 0.55), self.arm_only(shapes))
        # every other measure passes: the sleeve moved 0.68 units, within the hull's tolerance
        self.assertGreaterEqual(row['hull'], H.HULL_KEEP)
        self.assertEqual(row['open'], 0)
        self.assertEqual(row['lost'], [])
        self.assertTrue(all(H.EXTENT_KEEP <= e <= 1 / H.EXTENT_KEEP for e in row['extent']), row['extent'])
        self.assertGreater(row['clear_out'], H.CLEAR_OUT_MAX)
        self.assertEqual(row['clear_at'], 'Tri Robe Sleeve / Tri B_N_Imperial_M_Forearm')
        found = H.problems(row)
        self.assertEqual(len(found), 1, found)
        self.assertIn('lets', found[0])

    def test_a_sleeve_wider_than_its_source_still_holds_the_arm(self):
        shapes = self.wearer()
        row = H.measure(shapes, *self.narrowed(shapes, 1.3), self.arm_only(shapes))
        self.assertEqual(row['clear_out'], 0.0)

    def test_a_part_alone_is_judged_against_its_wearer(self):
        # a player's worn part is baked without the body (prepare_player_parts): the wearer's arm is given beside it
        shapes = self.wearer()
        part = shapes[1:]
        pts, faces = whole(part)
        narrow = pts.copy()
        narrow[:len(part[0]['positions'][0]), :2] *= 0.55
        self.assertEqual(H.measure(part, pts, faces, {})['clear_out'], 0.0)
        row = H.measure(part, narrow, faces, {}, under_shapes=[shapes[0]])
        self.assertGreater(row['clear_out'], H.CLEAR_OUT_MAX)
        self.assertEqual(H.measure(part, pts, faces, {}, under_shapes=[shapes[0]])['clear_out'], 0.0)

    def test_creatures_take_no_part(self):
        # creature shapes (part -1) and the werewolf's skin carry no worn part over a bare body
        shapes = [dict(s, part=-1) for s in self.wearer()]
        row = H.measure(shapes, *self.narrowed(shapes, 0.55), self.arm_only(shapes))
        self.assertEqual((row['clear_out'], row['clear_at']), (0.0, ''))

    def test_a_hand_beside_a_worn_part_is_not_held_by_it(self):
        # a hand hanging beside the trousers lies in front of their surface, not inside it: however the trousers are
        # reduced, the hand is not let through them (a resident's stage model was reported with its right hand
        # through its trousers, 94 % of 17 points, while the hand had never been inside them)
        legs = tube(3.0, 0.0, 10.0, around=16, rings=6)
        hand = tube(0.7, 2.0, 8.0, around=12, rings=6, centre=(4.2, 0.0))
        shapes = [shape('C_F_Pants_UL_common01', *legs, part=21), shape('Tri Right Hand 0', *hand, part=6)]
        pts, faces = whole(shapes)
        narrow = pts.copy()
        narrow[:len(legs[0]), :2] *= 0.6
        row = H.measure(shapes, narrow, faces, {})
        self.assertEqual((row['clear_out'], row['clear_held']), (0.0, 0), row['clear_at'])

    def cuff(self):
        """A bare forearm (rings every quarter unit, from z 0.05) and a short cuff around it (z 2 to 4 in rings of half
        a unit, radius 1.5, its corners over the arm's face centres). Returns (shapes, where the cuff's points start
        in the whole)."""
        arm = tube(1.0, 0.05, 10.05, around=16, rings=40)
        pts, faces = tube(1.5, 2.0, 4.0, around=16, rings=4)
        turn = np.pi / 16
        pts = pts @ np.array([[np.cos(turn), np.sin(turn), 0.0], [-np.sin(turn), np.cos(turn), 0.0], [0.0, 0.0, 1.0]])
        return [shape('Tri B_N_Imperial_M_Forearm', *arm, part=11), shape('Tri Robe Sleeve', pts, faces, part=9)], \
            len(arm[0])

    def test_the_strip_under_an_open_rim_is_left_out(self):
        # the reduction lets an open rim thin along itself, which may uncover the strip under it (the common robe's
        # cuffs: no surface left over the strip, not a garment let through); the body whose foot lies within half a
        # unit of the cuff's rims is not judged, the rest is
        shapes, at = self.cuff()
        pts, faces = whole(shapes)
        out, _, held, _ = H.clearance(shapes, pts, faces)
        self.assertEqual((out, held), (0.0, 4 * 16))     # the rings at z 2.55 to 3.3
        drawn_in = pts.copy()
        drawn_in[at:at + 16, :2] /= 3.0                 # the rim ring into the wrist
        out, at_pair, held, _ = H.clearance(shapes, drawn_in, faces)
        self.assertEqual((out, held), (0.0, 4 * 16))
        self.assertEqual(at_pair, 'Tri Robe Sleeve / Tri B_N_Imperial_M_Forearm')

    def test_a_cuff_drawn_in_away_from_its_rim_fails(self):
        # the middle of the cuff drawn into the wrist (the player's robe as shipped: its sleeves 1.7 to 1.9 units in
        # from their rims, up to 1.3 units inside the wrist)
        shapes, at = self.cuff()
        pts, faces = whole(shapes)
        drawn_in = pts.copy()
        drawn_in[at + 32:at + 48, :2] /= 3.0            # the cuff's middle ring, at z 3
        out, _, held, _ = H.clearance(shapes, drawn_in, faces)
        self.assertEqual(held, 4 * 16)
        self.assertEqual(out, 0.75)                     # the rings at z 2.8, 3.05 and 3.3

    def test_one_point_and_its_copy_let_through_is_a_touch(self):
        # one body point at the worn surface, counted twice by its copy at a texture seam, is where the two surfaces
        # meet, not an opening (Fargoth's neck under his shirt at 1,600 to 2,047 faces: one point of 15 held); two
        # distinct points let through are counted
        from unittest import mock
        shapes, _ = self.cuff()
        arm = shapes[0]
        k = 12 * 16                                     # the arm's ring at z 3.05, under the cuff's middle
        pts = arm['positions'][0]
        copy = len(pts)
        arm['positions'] = np.concatenate((pts, pts[k:k + 1]))[None]
        arm['faces'] = np.concatenate((arm['faces'], [[copy, k + 1, k + 17]]))
        whole_pts, faces = whole(shapes)

        def uncovered(*marked):
            def outermost(points, ways, tris, far):
                top = np.array(far, float)
                for m in marked:
                    top[np.all(np.abs(points - pts[m]) < 1e-6, axis=1)] = -1.0
                return top
            return outermost
        with mock.patch.object(H, 'outermost', uncovered(k)):
            out, pair, held, depth = H.clearance(shapes, whole_pts, faces)
        self.assertEqual((out, held, depth), (0.0, 4 * 16 + 1, 0.0))
        self.assertEqual(pair, 'Tri Robe Sleeve / Tri B_N_Imperial_M_Forearm')
        with mock.patch.object(H, 'outermost', uncovered(k, k + 1)):
            out, _, held, _ = H.clearance(shapes, whole_pts, faces)
        self.assertEqual((out, held), (round(3 / 65, 3), 4 * 16 + 1))

    def test_a_hand_under_a_skirt_is_not_held_by_it(self):
        # a hand hanging inside a skirt or a coat's tail moves apart from it: only a worn face on the point's own bone,
        # its parent or its child holds it (the shapes carry their bones: label_bones with the skeleton)
        skirt = tube(3.0, 0.0, 10.0, around=16, rings=6)
        hand = tube(0.7, 2.0, 8.0, around=12, rings=6, centre=(1.8, 0.0))
        up = {'bip01': None, 'bip01 pelvis': 'bip01', 'bip01 spine1': 'bip01 pelvis',
              'bip01 r upperarm': 'bip01 spine1', 'bip01 r forearm': 'bip01 r upperarm',
              'bip01 r hand': 'bip01 r forearm'}
        shapes = [dict(shape('C_M_Skirt_common01', *skirt, part=8), skin=False),
                  dict(shape('Tri Right Hand 0', *hand, part=6), skin=True)]
        pts, faces = whole(shapes)
        narrow = pts.copy()
        narrow[:len(skirt[0]), :2] *= 0.6
        self.assertGreater(H.clearance(shapes, narrow, faces)[0], H.CLEAR_OUT_MAX)    # no bones: judged
        shapes[0]['bone_name'] = np.array(['bip01 pelvis'] * len(skirt[0]), dtype=object)
        shapes[1]['bone_name'] = np.array(['bip01 r hand'] * len(hand[0]), dtype=object)
        shapes[0]['bone_up'] = shapes[1]['bone_up'] = up
        self.assertEqual(H.clearance(shapes, narrow, faces)[:3], (0.0, '', 0))
        # a sleeve on the upper arm still holds the forearm under it
        sleeve = self.wearer()
        sleeve[0]['bone_name'] = np.array(['bip01 r forearm'] * sleeve[0]['positions'].shape[1], dtype=object)
        sleeve[1]['bone_name'] = np.array(['bip01 r upperarm'] * sleeve[1]['positions'].shape[1], dtype=object)
        sleeve[2]['bone_name'] = np.array(['bip01 spine1'] * sleeve[2]['positions'].shape[1], dtype=object)
        for s in sleeve:
            s['bone_up'] = up
        out, at, _, _ = H.clearance(sleeve, *self.narrowed(sleeve, 0.55))
        self.assertGreater(out, H.CLEAR_OUT_MAX)
        self.assertEqual(at, 'Tri Robe Sleeve / Tri B_N_Imperial_M_Forearm')

    def test_next_bones(self):
        up = {'bip01 pelvis': None, 'bip01 r thigh': 'bip01 pelvis', 'bip01 r calf': 'bip01 r thigh'}
        self.assertTrue(H.next_bones(up, 'bip01 r thigh', 'bip01 r thigh'))
        self.assertTrue(H.next_bones(up, 'bip01 r calf', 'bip01 r thigh'))
        self.assertTrue(H.next_bones(up, 'bip01 pelvis', 'bip01 r thigh'))
        self.assertFalse(H.next_bones(up, 'bip01 pelvis', 'bip01 r calf'))
        self.assertTrue(H.next_bones(up, '', 'bip01 r calf'))

    def test_skin_and_worn_are_told_by_texture(self):
        # skinned clothing names its shapes as the body does: a robe's 'Tri Chest 0' and a glove's 'Tri Right Hand 0'
        # are worn, the beast races' own 'Tri Right Foot' and 'Tri Tail' are skin; the texture tells them apart (the
        # race's own meshes carry its tx_b_n_ textures), a shape named for an armour or clothing mesh stays worn
        cases = [('Tri Chest', 'textures/tx_b_n_dark elf_f_c.bmp', True),
                 ('Tri Chest 0', 'textures/tx_c_robe_comm3_01.bmp', False),
                 ('Tri Chest 0', 'textures/tx_a_chitin_c.bmp', False),
                 ('Tri Right Hand 0', 'textures/tx_c_glove_extravagant_1f.bmp', False),
                 ('Tri Right Hand 0', 'textures/tx_b_n_imperial_m_hfinger.bmp', True),
                 ('Tri Right Foot', 'textures/tx_b_n_khajiit_f_f.bmp', True),
                 ('Tri Tail', 'textures/tx_b_n_argonian_f_t.bmp', True),
                 ('Tri Rectangle02', 'textures/tx_b_n_argonian_f_hair03.tga', True),
                 ('Tri A_NordicIron_Helm 1', 'textures/tx_b_n_argonian_m_hair02.bmp', False),
                 ('B_N_Dark Elf_M_Neck', 'textures/tx_b_n_dark elf_m_n.bmp', True)]
        shapes = [{'name': n, 'material': k} for k, (n, _, _) in enumerate(cases)]
        H.mark_skin(shapes, [{'texture_index': t} for _, t, _ in cases])
        self.assertEqual([s['skin'] for s in shapes], [want for _, _, want in cases])
        untextured = [{'name': 'Tri Chest 0', 'material': 0}]
        H.mark_skin(untextured, [{'texture_index': None}])
        self.assertNotIn('skin', untextured[0])
        self.assertTrue(H._is_skin(untextured[0]))      # the name rule stands where no texture is named

    def test_a_robe_named_as_the_body_is_judged_as_worn(self):
        # the common robe's shapes are 'Tri Chest 0' to 2: by name they were skin, so nothing it covered was judged
        arm = tube(1.0, 0.0, 10.0, around=12, rings=10)
        sleeve = tube(1.5, 2.0, 8.0, around=16, rings=6)
        shapes = [dict(shape('Tri Right Hand 0', *arm, part=6), material=0),
                  dict(shape('Tri Chest 0', *sleeve, part=3), material=1)]
        pts, faces = whole(shapes)
        narrow = pts.copy()
        narrow[len(arm[0]):, :2] *= 0.55
        self.assertEqual(H.measure(shapes, narrow, faces, {})['clear_held'], 0)    # both skin by name
        H.mark_skin(shapes, [{'texture_index': 'textures/tx_b_n_imperial_m_hfinger.bmp'},
                             {'texture_index': 'textures/tx_c_robe_comm3_01.bmp'}])
        row = H.measure(shapes, narrow, faces, {})
        self.assertGreater(row['clear_out'], H.CLEAR_OUT_MAX)
        self.assertEqual(row['clear_at'], 'Tri Chest 0 / Tri Right Hand 0')
        self.assertEqual(H.measure(shapes, pts, faces, {})['clear_out'], 0.0)

    def test_a_part_alone_is_worn_whatever_its_names(self):
        # a player's robe baked alone (its shapes 'Tri Chest 0' to 2) against its wearer: every shape of it is worn
        arm = tube(1.0, 0.0, 10.0, around=12, rings=10)
        sleeve = tube(1.5, 2.0, 8.0, around=16, rings=6)
        wearer = [shape('Tri Right Hand 0', *arm, part=6)]
        part = [shape('Tri Chest 0', *sleeve, part=3)]
        pts, faces = whole(part)
        row = H.measure(part, pts * [0.55, 0.55, 1.0], faces, {}, under_shapes=wearer)
        self.assertGreater(row['clear_out'], H.CLEAR_OUT_MAX)
        self.assertEqual(H.measure(part, pts, faces, {}, under_shapes=wearer)['clear_out'], 0.0)


class LabelTests(unittest.TestCase):
    def test_face_label_takes_the_majority(self):
        labels = np.array(['a', 'b', 'b', 'c'], dtype=object)
        faces = np.array([[0, 1, 2], [0, 0, 3], [3, 1, 1], [0, 1, 3]])
        self.assertEqual(H._face_label(labels, faces).tolist(), ['b', 'a', 'b', 'a'])

    @unittest.skipUnless(GEOMETRY, 'scipy is needed for the cross-sections')
    def test_girth_reads_each_bone_on_its_own(self):
        arm_p, arm_f = tube(2.0, 0.0, 10.0, rings=8)
        leg_p, leg_f = tube(2.0, 0.0, 10.0, rings=8, centre=(20.0, 0.0))
        shapes = [shape('Tri Arm', arm_p, arm_f, 13), shape('Tri Leg', leg_p, leg_f, 21)]
        shapes[0]['bone_name'] = np.array(['bip01 r upperarm'] * len(arm_p), dtype=object)
        shapes[1]['bone_name'] = np.array(['bip01 r thigh'] * len(leg_p), dtype=object)
        groups = H.body_groups(shapes)
        self.assertEqual(sorted(groups), ['bip01 r thigh', 'bip01 r upperarm'])
        sp, sf = H.source_whole(shapes)
        thin_leg = leg_p.copy()
        thin_leg[:, :2] = (thin_leg[:, :2] - [20.0, 0.0]) * 0.25 + [20.0, 0.0]
        g = H.girth(sp, sf, np.concatenate((arm_p, thin_leg)), sf, groups)
        self.assertGreaterEqual(g['bip01 r upperarm'], 0.99)
        self.assertLess(g['bip01 r thigh'], 0.3)

    @unittest.skipUnless(GEOMETRY, 'scipy is needed for the cross-sections')
    def test_girth_does_not_depend_on_which_faces_carry_the_part(self):
        # a whole-model reduction may carry a limb on faces of a neighbouring shape: the cut reads the surface
        arm = [shape('Tri Arm', *tube(2.0, 0.0, 10.0, rings=8))]
        sp, sf = H.source_whole(arm)
        coarse = tube(2.0, 0.0, 10.0, around=8, rings=2)
        self.assertGreaterEqual(H.girth(sp, sf, coarse[0], coarse[1], H.creature_groups(arm))['Tri Arm'], 0.9)


class ReleaseLibraryRows(unittest.TestCase):
    """The rows tools/outer_hull.py measured on the v0.0.67 release build's library (the guar family, the Dagoth ash
    vampires' mesh, the Alit and residents of the NPC gallery the maintainer pictured): every one fails, the cliff
    racer (confirmed whole, CREATURE-RACER-MESH-SPIKE-58) passes. A change to the limits that let one of the broken
    rows pass, or failed the racer, fails here."""
    ROWS = {
        'r/guar.nif': {'extent': [1.0, 1.0, 0.99], 'girth': {'Tri Creature_Guar 1': 0.0, 'Tri Creature_Guar 5': 0.13},
                       'hull': 0.904, 'open': 134, 'seam_gap': 0.37, 'seam_open': 0.37, 'lost': []},
        'r/guar_withpack.nif': {'extent': [0.98, 1.0, 0.99], 'girth': {'Tri Feralalguar 1': 0.0}, 'hull': 0.696,
                                'open': 241, 'seam_gap': 0.0, 'seam_open': 0.0,
                                'lost': ['Tri Guar_tent 1 #2', 'Tri Feralalguar 17 #3']},
        'r/ascendedsleeper.nif': {'extent': [1.0, 0.96, 0.99], 'girth': {'Tri body 6': 0.0, 'Tri body 5': 0.3},
                                  'hull': 0.914, 'open': 133, 'seam_gap': 0.0, 'seam_open': 0.0, 'lost': []},
        'r/duskyalit.nif': {'extent': [1.01, 1.0, 0.96], 'girth': {'Tri DuskyAlit 9 #3': 0.48}, 'hull': 0.951,
                            'open': 161, 'seam_gap': 0.0, 'seam_open': 0.0, 'lost': []},
        'ten-tongues_weerhat': {'extent': [0.91, 0.87, 0.98], 'girth': {'bip01 r upperarm': 0.7, 'bip01 neck': 0.82},
                                'hull': 0.987, 'open': 0, 'seam_gap': 0.0, 'seam_open': 0.0, 'lost': []},
        'ah-meesei': {'extent': [0.95, 0.9, 0.99], 'girth': {'bip01 l forearm': 0.21, 'bip01 r upperarm': 0.24},
                      'hull': 0.994, 'open': 5, 'seam_gap': 0.76, 'seam_open': 0.87, 'lost': []},
        'fargoth': {'extent': [0.97, 1.02, 1.0], 'girth': {'bip01 l forearm': 0.23, 'bip01 r forearm': 0.23},
                    'hull': 0.998, 'open': 8, 'seam_gap': 0.0, 'seam_open': 0.0, 'lost': []},
    }
    RACER = {'extent': [1.0, 0.99, 1.0], 'girth': {'Tri CliffRacer 2': 0.87, 'Tri CliffRacer 1': 0.94}, 'hull': 1.0,
             'open': 0, 'seam_gap': 0.0, 'seam_open': 0.0, 'lost': []}
    # the werewolf form (Bloodmoon's wolf/skin.nif, the body the werewolf model is made from; no model of it is built
    # yet): the welded reduction measured at 662 and 902 triangles fails, the first by lost claws and stick feet, the
    # second only by its head standing off the chest (a join open); it passes from 942
    WEREWOLF = {
        'wolf/skin.nif at 662': {'extent': [1.0, 1.0, 1.0], 'girth': {'bip01 l foot': 0.0}, 'hull': 0.829, 'open': 0,
                                 'seam_gap': 0.0, 'seam_open': 0.0,
                                 'lost': ['Tri Chest 4', 'Tri Chest 4 #2', 'Tri Chest 6 #2', 'Tri Chest 6 #3']},
        'wolf/skin.nif at 902': {'extent': [1.0, 1.0, 1.0], 'girth': {'bip01 head': 0.81}, 'hull': 0.99, 'open': 0,
                                 'seam_gap': 0.38, 'seam_open': 0.17, 'seam_gap_at': 'Tri Chest 2 / Tri B_N_Werewolf_Head 0',
                                 'lost': []},
    }

    def test_the_werewolf_body_with_its_head_off_the_chest_fails(self):
        for key, row in self.WEREWOLF.items():
            with self.subTest(model=key):
                self.assertTrue(H.problems(row), key)
        self.assertIn('seam open', '; '.join(H.problems(self.WEREWOLF['wolf/skin.nif at 902'])))

    def test_every_broken_row_fails(self):
        for key, row in self.ROWS.items():
            with self.subTest(model=key):
                self.assertTrue(H.problems(row), key)

    def test_the_whole_cliff_racer_passes(self):
        self.assertEqual(H.problems(self.RACER), [])


if __name__ == '__main__':
    unittest.main()
