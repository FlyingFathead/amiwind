# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared animation tables, the engine side (engine/aga/src/aw_skel.c): the C code reads the table the builder
writes (tools/skeletal_actor.py write_table) and poses bone-space points as the builder poses them, on a synthetic
three-bone chain, between frames too (normalised lerp of the quaternions). No game data."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga'))) / 'src'
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
import skeletal_actor as S  # noqa: E402
from test_skeletal_actor import Chain  # noqa: E402


def column(m):
    """The builder's 4 x 4 row-vector matrix as the engine's 3 x 4 column form."""
    out = np.zeros((3, 4))
    out[:, :3] = m[:3, :3].T
    out[:, 3] = m[3, :3]
    return out


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class SkelNativeTests(unittest.TestCase):
    def test_the_engine_poses_the_builders_table(self):
        chain = Chain()
        bones = S.bone_order(Chain.parents, ['fore'])
        parents = [-1 if Chain.parents[b] is None else bones.index(Chain.parents[b]) for b in bones]
        times = S.table_frames(0.0, 2.0, rate=10.0)
        rot, pos = S.sample_table(chain, bones, times)
        q, p, scale = S.quantise_table(rot, pos)
        self.assertEqual(len(times), 21)
        keys = [('start', 0, 0), ('stop', 0, 10), ('soundgen: left', S.NO_GROUP, 14), ('start', 1, 11),
                ('stop', 1, 20)]
        table = S.write_table(parents, {'idle': (0, 10), 'walkforward': (11, 20)}, q, p, scale, keys=keys)
        self.assertEqual(S.read_table(table)['keys'], keys)
        rot_q, pos_q = S.dequantise_table(q, p, scale)
        rng = np.random.default_rng(7)
        rows, expect = [], []
        for frame in (0.0, 4.0, 4.5, 12.25, 30.0, 45.0):
            f0 = min(int(frame), len(times) - 1)
            f1 = min(f0 + 1, len(times) - 1)
            u = min(frame, len(times) - 1) - f0
            locals_ = []
            for b in range(len(bones)):
                qq = S.nlerp(rot_q[f0, b], rot_q[f1, b], u)
                locals_.append(S.local_matrix(qq, pos_q[f0, b] * (1 - u) + pos_q[f1, b] * u))
            world = S.pose_matrices(parents, locals_)
            for b in range(len(bones)):
                point = rng.uniform(-5, 5, 3)
                rows.append('%.9g %d %.9g %.9g %.9g' % (frame, b, *point))
                expect.append((np.append(point, 1.0) @ world[b])[:3])
                np.testing.assert_allclose(column(world[b])[:, :3] @ point + column(world[b])[:, 3], expect[-1])
        with tempfile.TemporaryDirectory() as scratch:
            scratch = Path(scratch)
            (scratch / 'table.bin').write_bytes(table)
            (scratch / 'points.txt').write_text('\n'.join(rows) + '\n')
            exe = scratch / 'skel-check'
            compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                       '-I' + str(SOURCE), str(ROOT / 'tests/aga_skel_test.c'),
                                       str(SOURCE / 'aw_skel.c'), '-lm', '-o', str(exe)],
                                      capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            result = subprocess.run([str(exe), str(scratch / 'table.bin'), str(scratch / 'points.txt')],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0], 'table bones 3 frames 21 groups 2')
        self.assertEqual(lines[1], 'group walkforward 11 20')
        self.assertEqual(lines[2], 'key walkforward stop 20 idle stop 10 none -1 keys 5')
        lines = lines[:2] + lines[3:]
        self.assertEqual(lines[-1], 'skel ok')
        got = np.array([[float(v) for v in line.split()] for line in lines[2:-1]])
        np.testing.assert_allclose(got, np.array(expect), atol=1e-3)


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class SkelScaledNativeTests(unittest.TestCase):
    def test_the_engine_scales_a_bone_and_its_children_from_a_version_4_table(self):
        """HEART-OF-LORKHAN-LOOK-62 (CREATURE-SCALE-KEYS-54): a scale track on the middle bone of the chain shrinks it
        and the bone below it, between frames too, as the builder's local matrices times the scale; the index of the
        scaled table sizes and pages as a version 2 table's (the scale section is in the index)."""
        import creature_tables as CT
        chain = Chain()
        bones = S.bone_order(Chain.parents, ['fore'])
        parents = [-1 if Chain.parents[b] is None else bones.index(Chain.parents[b]) for b in bones]
        times = S.table_frames(0.0, 2.0, rate=10.0)
        rot, pos = S.sample_table(chain, bones, times)
        q, p, scale = S.quantise_table(rot, pos)
        keys = [('start', 0, 0), ('stop', 0, 10), ('soundgen: left', S.NO_GROUP, 14), ('start', 1, 11),
                ('stop', 1, 20)]
        plain = S.write_table(parents, {'idle': (0, 10), 'walkforward': (11, 20)}, q, p, scale, keys=keys)
        shrink = np.linspace(1.0, 0.0682, len(times))
        table = CT.to_scaled(plain, {1: shrink})
        self.assertEqual(table[4:6], b'\x00\x04')
        back, tracks = CT.from_scaled(table)
        self.assertEqual(back, plain)
        np.testing.assert_allclose(tracks[1], shrink, atol=1 / CT.SCALE_ONE)
        self.assertEqual(CT.to_scaled(plain, {}), plain)
        stored = np.round(shrink * CT.SCALE_ONE) / CT.SCALE_ONE
        rot_q, pos_q = S.dequantise_table(q, p, scale)
        rng = np.random.default_rng(11)
        rows, expect = [], []
        for frame in (0.0, 4.0, 4.5, 12.25, 20.0, 30.0):
            f0 = min(int(frame), len(times) - 1)
            f1 = min(f0 + 1, len(times) - 1)
            u = min(frame, len(times) - 1) - f0
            locals_ = []
            for b in range(len(bones)):
                qq = S.nlerp(rot_q[f0, b], rot_q[f1, b], u)
                m = np.array(S.local_matrix(qq, pos_q[f0, b] * (1 - u) + pos_q[f1, b] * u), float)
                if b == 1:
                    m[:3, :3] *= stored[f0] * (1 - u) + stored[f1] * u
                locals_.append(m)
            world = S.pose_matrices(parents, locals_)
            for b in range(len(bones)):
                point = rng.uniform(-5, 5, 3)
                rows.append('%.9g %d %.9g %.9g %.9g' % (frame, b, *point))
                expect.append((np.append(point, 1.0) @ world[b])[:3])
        with tempfile.TemporaryDirectory() as scratch:
            scratch = Path(scratch)
            (scratch / 'table.bin').write_bytes(table)
            (scratch / 'points.txt').write_text('\n'.join(rows) + '\n')
            exe = scratch / 'skel-check'
            compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                       '-I' + str(SOURCE), str(ROOT / 'tests/aga_skel_test.c'),
                                       str(SOURCE / 'aw_skel.c'), '-lm', '-o', str(exe)],
                                      capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            result = subprocess.run([str(exe), str(scratch / 'table.bin'), str(scratch / 'points.txt')],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            # a damaged scale section is refused: a bone past the table, a section size that does not fit
            for at, value in ((24 + CT.SCALED_EXT + 1, 9), (24 + 7, 0)):
                bad = bytearray(table)
                bad[at] = value
                (scratch / 'bad.bin').write_bytes(bytes(bad))
                refused = subprocess.run([str(exe), str(scratch / 'bad.bin'), str(scratch / 'points.txt')],
                                         capture_output=True, text=True)
                self.assertNotEqual(refused.returncode, 0)
        lines = result.stdout.splitlines()
        self.assertEqual(lines[0], 'table bones 3 frames 21 groups 2')
        self.assertEqual(lines[-1], 'skel ok')
        got = np.array([[float(v) for v in line.split()] for line in lines[3:-1]])
        np.testing.assert_allclose(got, np.array(expect), atol=1e-3)


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class SkelVertsNativeTests(unittest.TestCase):
    def test_the_engine_poses_a_skinned_shape_into_alias_bytes(self):
        """A shape with one-bone and joint vertices: the engine's byte frame (AW_SkelPoseVerts) equals the builder's
        skinning of the same table frame, quantised the same way, within one byte step."""
        chain = Chain()
        bones = S.bone_order(Chain.parents, ['fore'])
        parents = [-1 if Chain.parents[b] is None else bones.index(Chain.parents[b]) for b in bones]
        times = S.table_frames(0.0, 2.0, rate=10.0)
        rot, pos = S.sample_table(chain, bones, times)
        q, p, scale = S.quantise_table(rot, pos)
        table = S.write_table(parents, {'idle': (0, 20)}, q, p, scale)
        rot_q, pos_q = S.dequantise_table(q, p, scale)
        # bind pose = frame 0 of the table
        bind = S.pose_matrices(parents, [S.local_matrix(rot_q[0, b], pos_q[0, b]) for b in range(len(bones))])
        inverse = {i: np.linalg.inv(bind[i]) for i in range(len(bones))}
        vertices = np.array([[1.0, 2.0, 25.0], [1.5, 2.0, 28.0], [1.0, 2.5, 15.0], [1.0, 2.0, 20.0], [0.5, 1.0, 3.0]])
        weights = {0: ([4], [1.0]), 1: ([2, 3], [1.0, 0.4]), 2: ([0, 1, 3], [1.0, 1.0, 0.6])}
        bone, second, weight, rest, rest2 = S.bind_skinned(vertices, weights, inverse)
        blob, rest_scale = S.write_verts(bone, second, weight, rest, rest2)
        self.assertEqual(len(blob), len(vertices) * S.VERT_BYTES)
        origin, step = np.array([-40.0, -40.0, -10.0]), np.array([0.35, 0.35, 0.3])
        with tempfile.TemporaryDirectory() as scratch:
            scratch = Path(scratch)
            (scratch / 'table.bin').write_bytes(table)
            (scratch / 'verts.bin').write_bytes(blob)
            exe = scratch / 'skel-check'
            compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                       '-I' + str(SOURCE), str(ROOT / 'tests/aga_skel_test.c'),
                                       str(SOURCE / 'aw_skel.c'), '-lm', '-o', str(exe)],
                                      capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            for frame in (0, 9, 20):
                result = subprocess.run([str(exe), 'verts', str(scratch / 'table.bin'), str(scratch / 'verts.bin'),
                                         str(len(vertices)), str(frame), '%.9g' % rest_scale,
                                         *('%.9g' % v for v in origin), *('%.9g' % v for v in step)],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                got = np.array([[int(v) for v in line.split()] for line in result.stdout.splitlines()])
                world = S.pose_matrices(parents, [S.local_matrix(rot_q[frame, b], pos_q[frame, b])
                                                  for b in range(len(bones))])
                posed = S.skin(rest, bone, second, weight, world, rest2)
                want = np.clip(np.round((posed - origin) / step), 0, 255)
                self.assertLessEqual(int(np.max(np.abs(got - want))), 1, (frame, got, want))
            # at the bind frame the shape comes back where it was bound
            np.testing.assert_allclose(S.skin(rest, bone, second, weight, bind, rest2), vertices, atol=1e-9)
            # the block the builder appends to the model, as the engine parses it (bones 0-2: fits 3 bones, not 2)
            block = S.write_block('progs/humanoid.awsk', blob, rest_scale, len(vertices), 31,
                                  (-1.5, 2.25, -8.0), (0.5, 0.25, 0.125))
            self.assertEqual(len(block), S.BLOCK_HEAD + len(blob))
            (scratch / 'block.bin').write_bytes(block)
            result = subprocess.run([str(exe), 'block', str(scratch / 'block.bin'), str(len(vertices))],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(result.stdout.split()[:5], ['block', 'progs/humanoid.awsk', '%.6g' % np.float32(rest_scale),
                                                         str(len(vertices)), '31'])
            self.assertEqual(result.stdout.split()[5:], ['-1.5', '2.25', '-8', '0.5', '0.25', '0.125'])


# ACTOR-POSED-VERTS-16BIT-72: the 16-bit grid's steps in one byte step (engine aw_skel16.h AW_POSE16_STEPS)
POSE16_STEPS = 257


def claw_mesh(centre, radius, length, stations, sides):
    """A closed tube along z, a claw narrower than one byte step: STATIONS rings of SIDES vertices from CENTRE up LENGTH,
    a point capping each end. Returns (vertices, faces, rings: each ring's vertex ids)."""
    angles = 2 * np.pi * np.arange(sides) / sides
    vertices, rings = [], []
    for s in range(stations):
        z = centre[2] + length * s / (stations - 1)
        rings.append(list(range(len(vertices), len(vertices) + sides)))
        vertices += [(centre[0] + radius * np.cos(a), centre[1] + radius * np.sin(a), z) for a in angles]
    low, high = len(vertices), len(vertices) + 1
    vertices += [(centre[0], centre[1], centre[2] - radius), (centre[0], centre[1], centre[2] + length + radius)]
    faces = []
    for s in range(stations - 1):
        for k in range(sides):
            a, b = rings[s][k], rings[s][(k + 1) % sides]
            c, d = rings[s + 1][k], rings[s + 1][(k + 1) % sides]
            faces += [(a, b, d), (a, d, c)]
    for k in range(sides):
        faces += [(low, rings[0][(k + 1) % sides], rings[0][k]), (high, rings[-1][k], rings[-1][(k + 1) % sides])]
    return np.array(vertices), np.array(faces), rings


def section(points, faces, at, normal, u, w):
    """The plane through AT (NORMAL) cut through the closed mesh POINTS / FACES: (width along U, depth along W, the
    enclosed area of its loops), all from the cut's own contour; None when the plane misses the mesh. Every crossing
    is keyed by its edge, so the loops chain by the mesh's topology even where decoded vertices coincide."""
    d = (points - at) @ normal
    side = d >= 0
    cross, links = {}, {}
    for tri in faces:
        keys = []
        for a, b in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            if side[a] == side[b]:
                continue
            key = (min(a, b), max(a, b))
            if key not in cross:
                p = points[a] + d[a] / (d[a] - d[b]) * (points[b] - points[a])
                cross[key] = np.array([p @ u, p @ w])
            keys.append(key)
        if keys:
            assert len(keys) == 2, keys
            links.setdefault(keys[0], []).append(keys[1])
            links.setdefault(keys[1], []).append(keys[0])
    if not cross:
        return None
    area, seen = 0.0, set()
    for start in links:
        if start in seen:
            continue
        assert len(links[start]) == 2, 'an open section: the mesh is not closed'
        loop, prev, cur = [start], None, start
        seen.add(start)
        while True:
            first, second = links[cur]
            nxt = first if first != prev else second
            if nxt == start or nxt in seen:
                break
            loop.append(nxt)
            seen.add(nxt)
            prev, cur = cur, nxt
        xy = np.array([cross[k] for k in loop])
        area += abs(float(np.sum(xy[:, 0] * np.roll(xy[:, 1], -1) - np.roll(xy[:, 0], -1) * xy[:, 1]))) / 2
    xy = np.array(list(cross.values()))
    return float(np.ptp(xy[:, 0])), float(np.ptp(xy[:, 1])), area


def girth_line():
    """The verdict's line (tools/npc_geometry.py GIRTH_KEEP): a part keeps this share of its source's width and depth.
    Read from the source, never set here: the test only shows where each grid lands against it."""
    import re
    text = (ROOT / 'tools/npc_geometry.py').read_text(encoding='utf-8')
    return float(re.search(r'^GIRTH_KEEP\s*=\s*([0-9.]+)', text, re.M).group(1))


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class SkelPose16NativeTests(unittest.TestCase):
    """ACTOR-POSED-VERTS-16BIT-72 (ACTOR-BYTE-GRID-SMALL-PART-FLOOR-72, SKEL-POSE-GRID-THINS-LIMBS-68): the method aw_pose16
    1 poses the same stored vertices (the model is not changed) onto a grid 257 times finer in the same box
    (AW_SkelPoseVerts16). Synthetic shapes on the three-bone chain, no game data."""

    def compile(self, scratch):
        exe = scratch / 'skel-check'
        compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                   '-I' + str(SOURCE), str(ROOT / 'tests/aga_skel_test.c'),
                                   str(SOURCE / 'aw_skel.c'), '-lm', '-o', str(exe)],
                                  capture_output=True, text=True)
        self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
        return exe

    def pose(self, exe, mode, scratch, n, frame, rest_scale, origin, step):
        result = subprocess.run([str(exe), mode, str(scratch / 'table.bin'), str(scratch / 'verts.bin'), str(n),
                                 str(frame), '%.9g' % rest_scale, *('%.9g' % v for v in origin),
                                 *('%.9g' % v for v in step)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return np.array([[int(v) for v in line.split()] for line in result.stdout.splitlines()])

    def test_the_16_bit_frame_is_the_posing_on_a_finer_grid(self):
        """The engine's 16-bit frame equals a mirror of the posing within one of its steps: the STORED vertices (the
        i16 rest positions and the weight byte the model holds) skinned with the table frame the engine reads,
        (pos - origin) / step x 257, rounded and clamped to 0..65535; and its nearest byte step is the byte frame's
        (AW_SkelPoseVerts) from the same bytes, clamped boxes included."""
        chain = Chain()
        bones = S.bone_order(Chain.parents, ['fore'])
        parents = [-1 if Chain.parents[b] is None else bones.index(Chain.parents[b]) for b in bones]
        times = S.table_frames(0.0, 2.0, rate=10.0)
        rot, pos = S.sample_table(chain, bones, times)
        q, p, scale = S.quantise_table(rot, pos)
        table = S.write_table(parents, {'idle': (0, 20)}, q, p, scale)
        rot_q, pos_q = S.dequantise_table(q, p, scale)
        bind = S.pose_matrices(parents, [S.local_matrix(rot_q[0, b], pos_q[0, b]) for b in range(len(bones))])
        inverse = {i: np.linalg.inv(bind[i]) for i in range(len(bones))}
        vertices = np.array([[1.0, 2.0, 25.0], [1.5, 2.0, 28.0], [1.0, 2.5, 15.0], [1.0, 2.0, 20.0], [0.5, 1.0, 3.0],
                             [1.2, 2.1, 21.3], [0.9, 1.8, 11.4]])
        weights = {0: ([4], [1.0]), 1: ([2, 3, 6], [1.0, 0.4, 0.7]), 2: ([0, 1, 3, 5, 6], [1.0, 1.0, 0.6, 1.0, 0.3])}
        bone, second, weight, rest, rest2 = S.bind_skinned(vertices, weights, inverse)
        blob, rest_scale = S.write_verts(bone, second, weight, rest, rest2)
        # the mirror reads what the model stores: rest positions on the i16 scale, the second bone's weight as a byte
        stored = np.clip(np.round(rest / rest_scale), -32767, 32767) * rest_scale
        stored2 = np.clip(np.round(rest2 / rest_scale), -32767, 32767) * rest_scale
        weight_byte = np.where(second >= 0, np.round(weight * 255) / 255, 0.0)
        with tempfile.TemporaryDirectory() as scratch:
            scratch = Path(scratch)
            (scratch / 'table.bin').write_bytes(table)
            (scratch / 'verts.bin').write_bytes(blob)
            exe = self.compile(scratch)
            # the box of SkelVertsNativeTests, then one that cuts the shape off on x (below) and on z (above)
            clamped = set()
            for origin, step in ((np.array([-40.0, -40.0, -10.0]), np.array([0.35, 0.35, 0.3])),
                                 (np.array([1.0, -40.0, -10.0]), np.array([0.35, 0.35, 0.05]))):
                for frame in (0, 7, 13, 20):
                    words = self.pose(exe, 'verts16', scratch, len(vertices), frame, rest_scale, origin, step)
                    byte = self.pose(exe, 'verts', scratch, len(vertices), frame, rest_scale, origin, step)
                    world = S.pose_matrices(parents, [S.local_matrix(rot_q[frame, b], pos_q[frame, b])
                                                      for b in range(len(bones))])
                    posed = S.skin(stored, bone, second, weight_byte, world, stored2)
                    want = np.clip(np.floor((posed - origin) / step * POSE16_STEPS + 0.5), 0, 65535)
                    self.assertLessEqual(int(np.max(np.abs(words - want))), 1, (frame, origin, words, want))
                    # the nearest byte step of each word is the byte (to the byte grid's own rounding)
                    self.assertLessEqual(int(np.max(np.abs(words - POSE16_STEPS * byte))), POSE16_STEPS // 2 + 1,
                                         (frame, origin, words, byte))
                    clamped |= {'low'} if np.any(posed - origin < 0) else set()
                    clamped |= {'high'} if np.any(want == 65535) else set()
            self.assertEqual(clamped, {'low', 'high'})       # both clamps were exercised

    def test_a_claw_narrower_than_a_byte_step_keeps_its_section_on_the_16_bit_grid(self):
        """A claw 0.24 units across (0.69 of the byte step 0.35) on the chain's last bone, posed by the engine at five
        table frames as the bend turns it. Measured: each cut's width and depth (along the claw's own two cross axes)
        and the enclosed area of the cut's contour. POSED, AFTER THE ENCODING: the engine's frame decoded as the
        renderer draws it (byte x step + origin; word x step / 257 + origin), against the source claw posed with the
        source skeleton in floats (before any encoding: neither the table's nor the rest positions' nor the posed
        frame's), at the same planes. The byte grid flattens the claw below the verdict's line; the 16-bit grid keeps
        each cut's width, depth and area within 5 % of the source's."""
        chain = Chain()
        bones = S.bone_order(Chain.parents, ['fore'])
        parents = [-1 if Chain.parents[b] is None else bones.index(Chain.parents[b]) for b in bones]
        times = S.table_frames(0.0, 2.0, rate=10.0)
        rot, pos = S.sample_table(chain, bones, times)
        q, p, scale = S.quantise_table(rot, pos)
        table = S.write_table(parents, {'idle': (0, 20)}, q, p, scale)
        source = [S.pose_matrices(parents, [S.local_matrix(rot[f, b], pos[f, b]) for b in range(len(bones))])
                  for f in range(len(times))]
        inverse = {i: np.linalg.inv(source[0][i]) for i in range(len(bones))}
        radius, stations = 0.12, 7
        claw, faces, rings = claw_mesh((1.0, 2.0, 20.5), radius, 3.0, stations, 8)
        # one vertex 45 units out on the root (not part of the claw): the rest positions' i16 scale of a whole body
        vertices = np.vstack((claw, [[1.0, 2.0, 45.0]]))
        weights = {2: (list(range(len(claw))), [1.0] * len(claw)), 0: ([len(claw)], [1.0])}
        bone, second, weight, rest, rest2 = S.bind_skinned(vertices, weights, inverse)
        blob, rest_scale = S.write_verts(bone, second, weight, rest, rest2)
        origin, step = np.array([-40.0, -40.0, -10.0]), np.array([0.35, 0.35, 0.3])
        line = girth_line()
        rows = []
        with tempfile.TemporaryDirectory() as scratch:
            scratch = Path(scratch)
            (scratch / 'table.bin').write_bytes(table)
            (scratch / 'verts.bin').write_bytes(blob)
            exe = self.compile(scratch)
            for frame in (0, 5, 10, 15, 20):
                ref = S.skin(rest, bone, second, weight, source[frame], rest2)
                decoded = {'byte': self.pose(exe, 'verts', scratch, len(vertices), frame, rest_scale, origin, step)
                           * step + origin,
                           '16-bit': self.pose(exe, 'verts16', scratch, len(vertices), frame, rest_scale, origin, step)
                           * (step / POSE16_STEPS) + origin}
                centres = [ref[r].mean(axis=0) for r in rings]
                normal = (centres[-1] - centres[0]) / np.linalg.norm(centres[-1] - centres[0])
                u = ref[rings[0][0]] - centres[0]
                u -= (u @ normal) * normal
                u /= np.linalg.norm(u)
                w = np.cross(normal, u)
                for cut in range(stations - 1):
                    at = (centres[cut] + centres[cut + 1]) / 2
                    want = section(ref, faces, at, normal, u, w)
                    self.assertIsNotNone(want)
                    self.assertAlmostEqual(want[0], 2 * radius, places=6)
                    for grid, points in decoded.items():
                        got = section(points, faces, at, normal, u, w) or (0.0, 0.0, 0.0)
                        rows.append((grid, frame, cut, got[0] / want[0], got[1] / want[1], got[2] / want[2]))
        print('ACTOR-POSED-VERTS-16BIT-72 claw (radius %.2f, byte step %.2f %.2f %.2f; posed, after the encoding, '
              'against the source posed before any encoding; share of the source cut kept, min-max over %d cuts):'
              % (radius, *step, stations - 1))
        for grid in ('byte', '16-bit'):
            for frame in (0, 5, 10, 15, 20):
                r = np.array([row[3:] for row in rows if row[0] == grid and row[1] == frame])
                print('  %-6s frame %2d: width %.3f-%.3f depth %.3f-%.3f area %.3f-%.3f'
                      % (grid, frame, r[:, 0].min(), r[:, 0].max(), r[:, 1].min(), r[:, 1].max(),
                         r[:, 2].min(), r[:, 2].max()))
        byte = np.array([row[3:] for row in rows if row[0] == 'byte'])
        fine = np.array([row[3:] for row in rows if row[0] == '16-bit'])
        # the byte grid: the claw's width or depth falls below the verdict's line (to nothing where all of a cut's
        # corners round to one step)
        self.assertLess(float(np.min(byte[:, :2])), line, byte)
        # the 16-bit grid: width, depth and area of every cut in every pose within 5 % of the source's
        self.assertLess(float(np.max(np.abs(fine - 1.0))), 0.05, rows)


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class SkelBoneTagNativeTests(unittest.TestCase):
    def test_the_engine_tags_an_item_as_the_tag_writer_does(self):
        """A carried item's tag row from a posed bone (SKEL-ITEM-TAGS-52): AW_SkelBoneTag equals tools/npc_items.py
        bone_tags (position x the actor scale, quake_angles of the bone's rotation) for turned bones."""
        sys.path.insert(0, str(ROOT / 'src'))
        import npc_items
        from test_skeletal_actor import axis_quat
        scale = np.array([1.1, 1.1, 0.95]) * .25
        with tempfile.TemporaryDirectory() as scratch:
            exe = Path(scratch) / 'skel-check'
            compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                       '-I' + str(SOURCE), str(ROOT / 'tests/aga_skel_test.c'),
                                       str(SOURCE / 'aw_skel.c'), '-lm', '-o', str(exe)],
                                      capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            for axis, deg, pos in (((0, 0, 1), 30, (3, 4, 50)), ((1, 2, 0.5), 75, (-8, 2, 61)),
                                   ((0, 1, 0), -40, (0, 0, 0)), ((1, -1, 1), 170, (12, -3, 40))):
                m = S.local_matrix(axis_quat(axis, deg), pos)        # row-vector form, as the tag writer's pose
                col = np.zeros((3, 4))
                col[:, :3] = m[:3, :3].T
                col[:, 3] = m[3, :3]
                result = subprocess.run([str(exe), 'tag', *('%.9g' % v for v in col.ravel()),
                                         *('%.9g' % v for v in scale)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                got = np.array([float(v) for v in result.stdout.split()])
                want = np.array([*(m[3, :3] * scale), *npc_items.quake_angles(m[:3, :3])])
                np.testing.assert_allclose(got, want, atol=2e-3)


class SkelSourceTests(unittest.TestCase):
    def test_the_table_layout_matches_the_builder(self):
        header = (SOURCE / 'aw_skel.h').read_text()
        self.assertIn('#define AW_SKEL_NAME\t\t%d' % S.TABLE_NAME, header)
        self.assertIn('#define AW_SKEL_VERSION\t\t%d' % S.TABLE_VERSION, header)
        self.assertIn('#define AW_SKEL_BLOCK_VERSION\t%d' % S.BLOCK_VERSION, header)
        self.assertIn('#define AW_SKEL_KEY_TEXT\t%d' % S.KEY_TEXT, header)
        for name, value in (('STILL', S.STILL), ('TURNS', S.TURNS), ('MOVES', S.MOVES)):
            self.assertIn('#define AW_SKEL_%s\t\t%d' % (name, value), header)
        self.assertIn('#define AW_SKEL_MAGIC\t\t"%s"' % S.TABLE_MAGIC.decode(), header)

    def test_the_posing_is_cut_to_what_changes(self):
        # SKEL-RUNTIME-COST-52: a whole frame takes its one key without blend, square root or division; the bones
        # that never move are made once per table (keyed by the keys themselves, not the address); the vertex loop
        # has its transforms written out on direct i16 reads (the native tests above check the result)
        skel = (SOURCE / 'aw_skel.c').read_text()
        self.assertIn('if (u == 0)\n\t{', skel)
        self.assertIn('if (!still_same (t))', skel)
        self.assertIn('!memcmp (still_keys, t->base, (size_t)t->bones * AW_SKEL_BASE_BYTES)', skel)
        self.assertIn('memcpy (local, still_local[i], sizeof(local));', skel)
        self.assertNotIn('AW_SkelTransform (folded', skel)
        self.assertIn('#define SKEL_I16(p)\t(*(const short *)(const void *)(p))', skel)
        # 32 posed frames where memory allows (an idle loop of 8 table frames for a few actors in view), else 8
        alias = (SOURCE / 'r_alias.c').read_text()
        self.assertIn('#define AW_POSE_CACHE_LARGE\t32', alias)
        self.assertIn('aw_posed_t *more = (aw_posed_t *)AW_TryMalloc (AW_POSE_CACHE_LARGE * sizeof(aw_posed_t));', alias)
        self.assertIn('for (i=0 ; i<aw_pose_slots ; i++)', alias)
        # culled by the box of the pose it stands in once posed, not by the every-pose rest box (an extra model drawn)
        # (its key: the frame, or the torch pose's, SKEL-ITEM-TAGS-52; the storm pose's, ACTOR-STORM-POSE-51; and the
        # torso layer's frame beside it, ACTOR-DRAW-STOPS-LEGS-69)
        self.assertIn('int torso = 0, key = pahdr->aw_skel ? AW_SkelEntityKey (currententity, pmodel, pahdr, '
                      'currententity->frame,', alias)
        self.assertIn('if (!pahdr->aw_skel || !AW_PoseBox (pmodel, pahdr, key, torso, box))', alias)
        self.assertIn('box[k] = (float)aw_posed[i].box[k];', alias)
        # ... and by the head's own box, which the grid's does not hold (SURFACE-CACHE-CHAIN-BROKEN-79)
        posed = alias[alias.rindex('static int AW_PoseBox ('):]
        self.assertEqual(2, posed[:posed.index('\n}\n')].count('R_AliasBoxHead (i, box);'))

    def test_the_16_bit_grid_is_a_switch_whose_pool_is_asked_again_at_each_map_change(self):
        # ACTOR-POSED-VERTS-16BIT-72: aw_pose16 (0 by default, not saved) poses every skeletal frame onto the 16-bit grid
        # (SkelPose16NativeTests above). Its pool is asked at the first skeletal draw after the last release, 32 then
        # 16 slots, else the byte grid's, with one console line each time; it is given back at every map change and
        # every release (and when the method changes), so a refusal holds until then only, never for good.
        alias = (SOURCE / 'r_alias.c').read_text()
        self.assertIn('cvar_t\taw_pose16 = {"aw_pose16","0",false,false,0};', alias)
        self.assertRegex(alias, r'#define AW_POSE16_CACHE\s+32\b')
        self.assertRegex(alias, r'#define AW_POSE16_CACHE_LESS\s+16\b')
        grant = alias[alias.index('static void R_AliasPoseGrant (void)'):]
        grant = grant[:grant.index('\n}\n')]
        self.assertIn('if (aw_pose_grown && want == aw_pose_method)', grant)
        self.assertIn('R_AliasPoseCacheRelease ();', grant)
        self.assertLess(grant.index('AW_TryMalloc (AW_POSE16_CACHE * sizeof(aw_posed16_t))'),
                        grant.index('AW_TryMalloc (AW_POSE16_CACHE_LESS * sizeof(aw_posed16_t))'))
        self.assertLess(grant.index('AW_TryMalloc (AW_POSE16_CACHE_LESS * sizeof(aw_posed16_t))'),
                        grant.index('AW_TryMalloc (AW_POSE_CACHE_LARGE * sizeof(aw_posed_t))'))
        self.assertIn('Con_SafePrintf ("Posed frames: %d slots on the 16-bit grid (aw_pose16 1)', grant)
        self.assertIn('"16-bit grid refused (0 slots) until the next map change or release: "', grant)
        self.assertNotIn('Con_Printf', grant)        # inside a draw: no screen update
        frame = alias[alias.index('static int R_AliasSkelFrame (void)'):]
        self.assertLess(frame.index('R_AliasPoseGrant ();'), frame.index('if (aw_posed16)'))
        release = alias[alias.index('unsigned long R_AliasPoseCacheRelease (void)'):]
        release = release[:release.index('return given;')]
        self.assertIn('aw_posed16 = NULL;', release)
        self.assertIn('aw_pose_grown = 0;', release)
        main = (SOURCE / 'r_main.c').read_text()
        self.assertIn('Cvar_RegisterVariable (&aw_pose16);', main)
        newmap = main[main.index('void R_NewMap (void)'):]
        self.assertIn('R_AliasPoseCacheRelease ();', newmap[:newmap.index('\n}\n')])
        self.assertIn('r_alias_fast_largest = AW_FastLargest;', (SOURCE / 'aw_skel_release.c').read_text())
        # a 16-bit frame is drawn through the transform's x y z columns scaled by 1/257 (set only for it), and culled by
        # its box rounded outward to the byte grid's steps
        self.assertIn('r_apverts16 = NULL;\t\t\t/* set by R_AliasSkelFrame16 only */', alias)
        self.assertIn('aliastransform[row][column] *= 1.0f / AW_POSE16_STEPS;', alias)
        self.assertIn('box[k] = (float)(aw_posed16[i].box[k] / AW_POSE16_STEPS);', alias)
        self.assertIn('box[3+k] = (float)((aw_posed16[i].box[3+k] + AW_POSE16_STEPS - 1) / AW_POSE16_STEPS);', alias)
        self.assertRegex((SOURCE / 'aw_skel16.h').read_text(), r'#define AW_POSE16_STEPS\s+%d\b' % POSE16_STEPS)
        # declared in a header of its own: aw_skel.h is counted whole in the creature-model unit key (a raise message
        # in the creature tables names it), so an edit there re-bakes every creature (UNIT-KEY-HEADER-NAMED-IN-MESSAGE-72)
        for name in ('AW_POSE16', 'aw_trivertx16_t', 'AW_SkelPoseVerts16'):
            self.assertNotIn(name, (SOURCE / 'aw_skel.h').read_text())
        # a speaking actor's mouth and a drawn-from-parts face on the same grid (tests/aga_talkpack_test.c,
        # tests/aga_npc_face_test.c)
        self.assertIn('R_AliasTalkApply16 (currententity, paliashdr, &block, (const float (*)[3][4])world, slot->verts);',
                      alias)
        self.assertIn('R_AliasTalkApply16=AW_TalkApplyOf16;', (SOURCE / 'aw_debug.c').read_text())
        # dbg pose16 switches it from the console (config/debug-commands.txt, tests/aga_console_test.c)
        self.assertIn('\nDIAGNOSTICS|pose16|aw_pose16|', (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8'))

    def test_a_room_short_of_memory_gets_the_tables_and_posed_frames_back_first(self):
        # SKEL-ROOM-AFTER-TOWN-52: at 32 MB Akulakhan's Chamber failed after Balmora (2 MiB free for its models, 4 MiB
        # when loaded first): before Chim_RoomGrow measures the free Fast RAM the engine flushes its skeletal models
        # and gives back the tables and the large pose cache, all made again on demand
        world = (SOURCE / 'chim' / 'chim_world.c').read_text()
        grow = world[world.index('int Chim_RoomGrow (const char *name)'):]
        self.assertLess(grow.index('unsigned long given = AW_FastReleaseAll ("a room\'s models");'),
                        grow.index('ChimZone_RoomStep (chim_fast_avail (1))'))
        release = (SOURCE / 'aw_skel_release.c').read_text()
        self.assertLess(release.index('Cache_Free (&m->cache);'), release.index('AW_SkelTablesRelease ()'))
        self.assertIn('AW_FastReleaseRegister ("animation tables and posed frames", AW_SkelReleaseAll);', release)
        load = (SOURCE / 'aw_skel_load.c').read_text()
        self.assertIn('memset (tables, 0, sizeof(tables));', load)
        alias = (SOURCE / 'r_alias.c').read_text()
        self.assertIn('memset (aw_posed_kept, 0, sizeof(aw_posed_kept));', alias)
        self.assertIn('AW_SkelReleaseInit();', (SOURCE / 'aw_animkit.c').read_text())

    def test_a_table_is_refused_when_memory_cannot_hold_it(self):
        # SKEL-16MB-TRAP-52: the toolchain's malloc (libc malloc.o MemMap::alloc) stores through the NULL AllocMem
        # gives it and stops on TRAP #7 (Software Failure #80000027) instead of returning NULL; at 16 MB of Fast RAM
        # the female table's malloc did. The loader asks only when the largest free block holds the table.
        load = (SOURCE / 'aw_skel_load.c').read_text()
        self.assertIn('long largest = (long)AvailMem (MEMF_LARGEST);', load)
        self.assertIn('if (largest < size + 4 + AW_SKEL_ALLOC_SPARE)', load)
        self.assertIn('tables[i].data = table_alloc (size);', load)
        self.assertNotIn('= malloc (size);\n\tif (!tables[i].data', load)

    def test_a_table_holds_its_index_and_reads_only_the_frames_posed(self):
        # WALK-CYCLES-57: the common table is 602 KB, of which 39 KB is its index; a town's people play idles, turns,
        # walk and run (about 118 KB of frames). Paged by default, read in chunks when first posed and kept with the
        # table; the previous method (the whole file in one block) stays selectable (dbg animkit tables whole).
        load = (SOURCE / 'aw_skel_load.c').read_text()
        self.assertIn('int aw_skel_paged = 1;', load)
        self.assertIn('if (aw_skel_paged)', load)
        self.assertIn('tables[i].table.row_of = paged_row;', load)
        self.assertIn('pages_free ((aw_skel_pages_t *)tables[i].table.pages);', load)
        skel = (SOURCE / 'aw_skel.c').read_text()
        self.assertIn('*a = t->row_of (t, f0);', skel)
        kit = (SOURCE / 'aw_animkit.c').read_text()
        self.assertIn('aw_skel_paged=strcmp(argv[2],"whole")!=0;', kit)

    def test_a_layout_of_a_model_not_loaded_yet_is_checked_when_it_loads(self):
        # ANIMKIT-COVERAGE-35 / WALK-CYCLES-57: six actor models of the v0.0.57-dev2 sweep were known by name only at
        # spawn (numframes 0), so every group failed the frame check and the actor kept its idle; the layout is now
        # parsed against the table's frame limit and checked against the frames when the model loads (AW_AnimOf)
        anim = (SOURCE / 'aw_anim.c').read_text()
        self.assertIn('prep_layout(m,m->name,m->numframes>0?m->numframes:AW_ANIM_UNLOADED_FRAMES);', anim)
        self.assertIn('if(table[g].model==m && m->numframes>0 && table[g].needed>m->numframes)', anim)
        # CENSUS-NPC-NO-ATTACK-ANIM-65 (v0.0.65-rc3): a mover's layout was parsed against a fixed 256 frames at spawn;
        # the opening's people wear a skeletal full kit (attack at frame 2340 of 2587), so all eight were refused and
        # fought in their idle. A mover is parsed against the table limit and checked against its frames when it loads;
        # never its numframes at spawn: it is registered by name only and a reused model slot keeps the frame count of
        # the model it held before (Sellus Gravius' kit was refused against "2 model frames" on the rc4 test engine).
        self.assertIn('prep_layout(mover,a->mover,AW_ANIM_UNLOADED_FRAMES);', anim)
        self.assertNotIn('prep_layout(mover,a->mover,256)', anim)
        self.assertNotIn('prep_layout(mover,a->mover,mover->numframes', anim)
        # the generic alias loader keeps a skeletal model's block and links its table as the stream does (Seyda's
        # dreamers were read by it, stood in their rest frame and had their layouts refused against 1 frame)
        model = (SOURCE / 'model.c').read_text()
        self.assertIn('if(frames==1 && left==(size_t)AW_SKEL_BLOCK_HEAD+(size_t)verts*AW_SKEL_VERT_BYTES', model)
        self.assertIn('if (aw_alias_skel_link (pheader, b, rest, pmodel->numverts, &frames))', model)
        self.assertIn('h->aw_skel_table = table;', (SOURCE / 'aw_skel_load.c').read_text())
        self.assertIn('aw_alias_skel_link = AW_SkelLinkAlias;', (SOURCE / 'aw_skel_release.c').read_text())

    def test_the_save_buffers_ask_only_for_memory_there_is(self):
        # SDK-MALLOC-TRAPS-52: with the table refused, the 16 MB stage stopped again in AW_SaveWrite's 256 KB buffer
        # (the arrival autosave): the save buffers go through AW_TryMalloc, which asks exec's largest block first
        header = (SOURCE / 'aw_tryalloc.h').read_text()
        body = (SOURCE / 'aw_tryalloc.c').read_text()      # the rule: tests/test_engine_allocations.py
        # (ROOM-LOAD-KEEPS-EXTERIOR-CACHE-64: the block is noted with its asking address before it is returned)
        self.assertIn('void *p = fits (size) ? malloc (size) : NULL;', body)
        self.assertIn('#define AW_TryMalloc(size)\tmalloc (size)', header)
        save = (SOURCE / 'aw_save.c').read_text()
        self.assertIn('#include "aw_tryalloc.h"', save)
        self.assertNotIn('malloc(AW_SAVE_BYTES)', save.replace('AW_TryMalloc(AW_SAVE_BYTES)', ''))
        # CELL-CHANGES-59: a save with the world change list is larger than AW_SAVE_BYTES; the write buffer is the
        # save's own size and a read buffer the file's, both through AW_TryMalloc, no plain malloc anywhere
        self.assertEqual(save.count('AW_TryMalloc((unsigned long)capacity)'), 1)
        self.assertEqual(save.count('AW_TryMalloc(n)'), 1)
        self.assertNotIn('fseek(', save)       # the save reads never seek (as before the list)
        self.assertNotRegex(save, r'(?<!Try)malloc\s*\(')


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class SkelTorchLayerNativeTests(unittest.TestCase):
    """SKEL-ITEM-TAGS-52: a guard holding his torch has his left arm (Bip01 L Clavicle down) on the table's torch
    group, as the baked guards (prepare_guard_torches.TorchLayer) and the original; the rest of him on his own frame."""
    # root, neck, left clavicle, upper arm, forearm, hand, shield bone, the right arm likewise, head
    PARENTS = [-1, 0, 1, 2, 3, 4, 5, 1, 7, 8, 9, 10, 1]

    def run_layer(self, table, *args):
        with tempfile.TemporaryDirectory() as scratch:
            scratch = Path(scratch)
            (scratch / 'table.bin').write_bytes(table)
            exe = scratch / 'skel-layer'
            compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                       '-I' + str(SOURCE), str(ROOT / 'tests/aga_skel_test.c'),
                                       str(SOURCE / 'aw_skel.c'), '-lm', '-o', str(exe)],
                                      capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            result = subprocess.run([str(exe), 'layers' if len(args) == 7 else 'layer', str(scratch / 'table.bin'),
                                     *map(str, args)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        lines = result.stdout.splitlines()
        return int(lines[0].split()[1]), np.array([[float(v) for v in l.split()] for l in lines[1:]])

    def test_the_left_arm_takes_the_layer_frame(self):
        rng = np.random.default_rng(52)
        frames, bones = 12, len(self.PARENTS)
        rot = rng.normal(size=(frames, bones, 4))
        rot /= np.linalg.norm(rot, axis=2, keepdims=True)
        rot[rot[:, :, 0] < 0] *= -1
        pos = rng.uniform(-20, 20, size=(frames, bones, 3))
        q, p, scale = S.quantise_table(rot, pos)
        table = S.write_table(self.PARENTS, {'idle': (0, 5), 'torch': (6, 11)}, q, p, scale)
        rq, pq = S.dequantise_table(q, p, scale)

        def world(frame, layer=None, root=None):
            under = set()
            for b, parent in enumerate(self.PARENTS):
                if b == root or parent in under:
                    under.add(b)
            locals_ = [S.local_matrix(rq[layer if b in under else frame, b], pq[layer if b in under else frame, b])
                       for b in range(bones)]
            return np.array([m[3, :3] for m in S.pose_matrices(self.PARENTS, locals_)])

        root, got = self.run_layer(table, 2, 8, 2, 6, 11)
        self.assertEqual(root, 2)                       # the shield bone's fourth ancestor, beside the other clavicle
        np.testing.assert_allclose(got, world(2, 8, 2), atol=2e-3)
        self.assertGreater(np.abs(got[6] - world(2)[6]).max(), 0.5)       # the shield bone moved with the arm
        np.testing.assert_allclose(got[[0, 1, 7, 8, 9, 10, 11, 12]], world(2)[[0, 1, 7, 8, 9, 10, 11, 12]], atol=2e-3)
        root, got = self.run_layer(table, 2, 8, -1, 6, 11)
        np.testing.assert_allclose(got, world(2), atol=2e-3)              # no layer: AW_SkelPose as before
        # not shaped like two arms of one spine: no root, so no layer
        self.assertEqual(self.run_layer(table, 0, 0, -1, 5, 11)[0], -1)
        self.assertEqual(self.run_layer(table, 0, 0, -1, 6, 6)[0], -1)
        self.assertEqual(self.run_layer(table, 0, 0, -1, 6, 12)[0], -1)
        # ACTOR-STORM-POSE-51: two layers at once, the torch on the left arm and the storm on the right; the right arm's
        # root is the weapon bone's fourth ancestor (7), the rest of the body keeps the base frame
        root, got = self.run_layer(table, 2, 8, 2, 4, 7, 6, 11)
        self.assertEqual(root, 7)

        def layered(frame, roots):
            """world origins with each root's subtree on its frame (the nearest root above a bone wins)"""
            under = {}
            for b, parent in enumerate(self.PARENTS):
                if b in roots:
                    under[b] = roots[b]
                elif parent in under:
                    under[b] = under[parent]
            locals_ = [S.local_matrix(rq[under.get(b, frame), b], pq[under.get(b, frame), b]) for b in range(bones)]
            return np.array([m[3, :3] for m in S.pose_matrices(self.PARENTS, locals_)])

        np.testing.assert_allclose(got, layered(2, {2: 8, 7: 4}), atol=2e-3)
        np.testing.assert_allclose(got[[0, 1, 12]], world(2)[[0, 1, 12]], atol=2e-3)
        self.assertGreater(np.abs(got[11] - world(2, 8, 2)[11]).max(), 0.5)     # the weapon hand moved with the arm
        # the single-layer wrapper poses as before
        np.testing.assert_allclose(self.run_layer(table, 2, 8, 2, 6, 11)[1], world(2, 8, 2), atol=2e-3)
        # nested roots: the nearer root wins below it (a layer on the spine, the left arm back on the base frame)
        root, got = self.run_layer(table, 2, 4, 1, 2, 2, 6, 11)
        np.testing.assert_allclose(got, layered(2, {1: 4, 2: 2}), atol=2e-3)

    def test_a_torso_layer_over_the_walk_with_an_arm_nested_under_it(self):
        # ACTOR-DRAW-STOPS-LEGS-69: three layers at once: the torso (Spine2 down) on a draw's frame, the legs on the
        # walk's (the base frame), the left arm on its own torch layer below the torso's root (the nearer root wins)
        # root, pelvis, spine2, neck, head, L clavicle, L upper arm, L hand, R clavicle, R upper arm, R hand, thighs
        parents = [-1, 0, 1, 2, 3, 3, 5, 6, 3, 8, 9, 1, 1]
        rng = np.random.default_rng(69)
        frames, bones = 12, len(parents)
        rot = rng.normal(size=(frames, bones, 4))
        rot /= np.linalg.norm(rot, axis=2, keepdims=True)
        rot[rot[:, :, 0] < 0] *= -1
        pos = rng.uniform(-20, 20, size=(frames, bones, 3))
        q, p, scale = S.quantise_table(rot, pos)
        table = S.write_table(parents, {'walk': (0, 5), 'draw': (6, 11)}, q, p, scale)
        rq, pq = S.dequantise_table(q, p, scale)

        def layered(frame, roots):
            under = {}
            for b, parent in enumerate(parents):
                if b in roots:
                    under[b] = roots[b]
                elif parent in under:
                    under[b] = under[parent]
            locals_ = [S.local_matrix(rq[under.get(b, frame), b], pq[under.get(b, frame), b]) for b in range(bones)]
            return np.array([m[3, :3] for m in S.pose_matrices(parents, locals_)])

        with tempfile.TemporaryDirectory() as scratch:
            scratch = Path(scratch)
            (scratch / 'table.bin').write_bytes(table)
            exe = scratch / 'skel-layers3'
            compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined', '-fno-sanitize-recover=all',
                                       '-I' + str(SOURCE), str(ROOT / 'tests/aga_skel_test.c'),
                                       str(SOURCE / 'aw_skel.c'), '-lm', '-o', str(exe)],
                                      capture_output=True, text=True)
            self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
            # walk frame 2; the torch on the left arm (frame 4, root 5), no storm, the draw on the torso (frame 9, root 2)
            result = subprocess.run([str(exe), 'layers3', str(scratch / 'table.bin'), '2', '4', '5', '0', '-1', '9', '2'],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        got = np.array([[float(v) for v in l.split()] for l in result.stdout.splitlines()])
        want = layered(2, {5: 4, 2: 9})
        np.testing.assert_allclose(got, want, atol=2e-3)
        walk = layered(2, {})
        np.testing.assert_allclose(got[[0, 1, 11, 12]], walk[[0, 1, 11, 12]], atol=2e-3)   # the legs walk on
        self.assertGreater(np.abs(got[10] - walk[10]).max(), 0.5)                        # the drawing hand moved
        self.assertGreater(np.abs(got[7] - layered(2, {2: 9})[7]).max(), 0.5)            # the torch arm its own

    def test_the_renderer_the_cull_box_and_the_items_pose_alike(self):
        alias = (SOURCE / 'r_alias.c').read_text()
        self.assertIn('AW_SkelPoseLayers (table, (float)frame, AW_SKEL_LAYERS, layers, roots, world);', alias)
        # ACTOR-DRAW-STOPS-LEGS-69 (v0.0.69): the torso layer is a second part of the pose cache's key
        self.assertIn('p->frame == key && p->torso == torso)', alias)
        self.assertIn('AW_SkelEntityKey (currententity, pmodel, pahdr, currententity->frame,', alias)
        # ACTOR-STORM-POSE-51: the storm layer is part of the pose key and of the cull box's pose
        self.assertIn('key += AW_STORM_KEY;', alias)
        self.assertIn('currententity->angles[YAW], NULL, NULL, &torso) : 0;', alias)
        self.assertIn('AW_PoseBox (pmodel, pahdr, key, torso, box)', alias)
        self.assertIn('R_AliasStormLayer=AW_ItemsStormLayer;', (SOURCE / 'aw_items.c').read_text())
        # v0.0.70: the storm pose's clock per person finds the group (aw_animkit.c storm_step; tests/test_storm_pose.py)
        self.assertIn('AW_SkelGroup(t,"idlestorm")', (SOURCE / 'aw_animkit.c').read_text())
        items = (SOURCE / 'aw_items.c').read_text()
        # the torch layer and, while a draw plays over the walk, the torso layer (ACTOR-DRAW-STOPS-LEGS-69); the storm
        # pose's torso and right arm (ACTOR-STORM-POSE-51)
        self.assertIn('AW_SkelPoseLayers(tab,(float)f,AW_SKEL_LAYERS,layers,roots,world);', items)
        self.assertIn('layers[0]=layer;roots[0]=layered?root:-1;', items)
        self.assertIn('R_AliasTorchLayer=AW_ItemsTorchLayer;', items)
        self.assertIn('AW_SkelGroup(tab,"torch")', items)
        # the flame point at the item's own scale (0.25), not the bone's units
        self.assertIn('out[k]=table[t].emitter[k]*AW_ITEMS_ITEM_SCALE;', items)
        self.assertIn('#define AW_ITEMS_ITEM_SCALE 0.25f', items)


if __name__ == '__main__':
    unittest.main()
