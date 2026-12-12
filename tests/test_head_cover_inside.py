# SPDX-License-Identifier: GPL-3.0-only
"""NPC-FACE-TEXTURE-BROKEN-BALMORA-73: with a whole hair the bake pulls a reduced head's vertex in to just inside the
hair (npc_geometry.keep_head_inside_cover). Only hair at or outside the original head counts as that cover: a hair
triangle that runs inside the skull is hidden by the head in the original, and taking it for the shell pulled whole
faces in behind it (hair 13 has one; the face sank and the hair's texture showed from the front, on 554 of 960 head and
hair pairings). Synthetic geometry: a unit sphere head, a hair cap over its top, and one hair triangle through the
middle of the head."""
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

import npc_geometry as G  # noqa: E402


def sphere(radius, rings=16, segments=24, z_min=-1.0):
    """A latitude-longitude sphere (points, faces), only the part with z/radius >= z_min (a cap when z_min > -1)."""
    points = [(0.0, 0.0, radius)]
    lats = [np.pi * i / rings for i in range(1, rings)]
    lats = [t for t in lats if np.cos(t) >= z_min]
    for t in lats:
        for k in range(segments):
            p = 2 * np.pi * k / segments
            points.append((radius * np.sin(t) * np.cos(p), radius * np.sin(t) * np.sin(p), radius * np.cos(t)))
    faces = [(0, 1 + k, 1 + (k + 1) % segments) for k in range(segments)]
    for r in range(len(lats) - 1):
        for k in range(segments):
            a, b = 1 + r * segments + k, 1 + r * segments + (k + 1) % segments
            c, d = a + segments, b + segments
            faces += [(a, c, b), (b, c, d)]
    if z_min <= -1.0:
        bottom = len(points)
        points.append((0.0, 0.0, -radius))
        last = 1 + (len(lats) - 1) * segments
        faces += [(last + k, bottom, last + (k + 1) % segments) for k in range(segments)]
    return np.array(points), np.array(faces)


class HeadCoverInsideTests(unittest.TestCase):
    def setUp(self):
        self.head_points, self.head_faces = sphere(1.0)
        cap_points, cap_faces = sphere(1.1, z_min=0.3)          # the hair over the crown only: the face is bare
        # through the skull, as hair 13's: every corner under the scalp (radii 0.81, 0.90, 0.64), across the face's ray
        inner = np.array([(-0.78, -0.08, -0.2), (0.1, 0.7, 0.56), (0.1, -0.2, -0.6)])
        self.cover = G.surface_of(np.vstack((cap_points, inner)),
                                  np.vstack((cap_faces, [[len(cap_points), len(cap_points) + 1, len(cap_points) + 2]])))
        self.head = G.surface_of(self.head_points, self.head_faces)
        self.centre = np.zeros(3)

    def test_the_inner_triangle_meets_the_face_ray_first(self):
        # the fixture holds the fault: the ray from the centre to the bare face meets the inner triangle near the centre
        t = G._ray_hits(self.centre[None], np.array([[0.0, 1.0, 0.0]]), *self.cover, facing_only=False)
        self.assertLess(float(t[0]), 0.5)

    def test_the_old_rule_pulls_the_bare_face_in(self):
        face = np.array([[0.0, 1.0, 0.0]])
        moved, n = G.keep_head_inside_cover(face, self.cover, self.centre)
        self.assertEqual(n, 1)
        self.assertLess(float(np.linalg.norm(moved[0])), 0.5)

    def test_a_hair_inside_the_original_head_covers_nothing(self):
        # the face (the bare side, under no hair) and every original head vertex stay where they are
        moved, n = G.keep_head_inside_cover(self.head_points, self.cover, self.centre, head=self.head)
        self.assertEqual(n, 0)
        np.testing.assert_array_equal(moved, self.head_points)

    def test_a_vertex_out_through_the_cap_is_still_pulled_inside_it(self):
        # what the rule is for: a reduced crown vertex pushed out past the hair goes back to just inside it
        crown = np.array([[0.0, 0.0, 1.3], [0.3, 0.2, 1.25]])
        moved, n = G.keep_head_inside_cover(crown, self.cover, self.centre, head=self.head)
        self.assertEqual(n, 2)
        for p in moved:
            self.assertGreater(float(np.linalg.norm(p)), 1.0)
            self.assertLess(float(np.linalg.norm(p)), 1.1)

    def test_a_bare_face_vertex_pushed_out_stays_out(self):
        # no hair outside the face: a reduced face vertex a little outside the original is not moved by this rule
        face = np.array([[0.0, 1.05, 0.0], [0.5, 0.9, -0.2]])
        moved, n = G.keep_head_inside_cover(face, self.cover, self.centre, head=self.head)
        self.assertEqual(n, 0)
        np.testing.assert_array_equal(moved, face)


if __name__ == '__main__':
    unittest.main()
