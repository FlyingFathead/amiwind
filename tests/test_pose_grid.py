# SPDX-License-Identifier: GPL-2.0-or-later
"""DEAD-CREATURES-PRESSED-FLAT-79: a pose the model's grid does not hold is posed on a grid of its own
(engine/aga/src/aw_posegrid.h, aw_skel.c, r_alias.c), through the real alias renderer: the cull, the pose cache,
R_AliasDrawModel and both of its point paths (tests/aga_pose_grid_test.c). A creature on the humanoid stick's 29 bones
stands, strikes and is hit in its own three groups; the base table its appended table extends makes it fall, fall with its root far
out, and swing its arms: as the builder does (tools/creature_tables.py), the model's box is measured over its own frames
alone. MEASURED after the encoding: the drawn points against the stored model posed in floats with the tables as the
engine reads them. No game data.

The engine before the grids fails these tests (AMIWIND_RUNTIME_SOURCE names another engine folder)."""
import copy
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(os.environ.get('AMIWIND_RUNTIME_SOURCE', str(ROOT / 'engine/aga'))) / 'src'
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import creature_tables as T  # noqa: E402
import skeletal_actor as S  # noqa: E402
from test_rigidhead_native import PARENTS  # noqa: E402
from test_skeletal_actor import axis_quat  # noqa: E402

BONES = S.STICK_BONES
N = len(BONES)
HEAD, SPINE = BONES.index('bip01 head'), BONES.index('bip01 spine2')
OWN = {'idle': (0, 7), 'attack1': (8, 15), 'hit1': (16, 23)}
BASE = {'idle2': (0, 7), 'death1': (8, 15), 'death3': (16, 23), 'swimattack': (24, 31)}
OWN_FRAMES, BASE_FRAMES = 24, 32
MODELORG = np.array([-120.0, 0.0, 30.0])     # tests/aga_pose_grid_test.c's view
VIEW = np.array([[0.0, -1.0, 0.0], [0.0, 0.0, -1.0], [1.0, 0.0, 0.0]])
POSE16_STEPS = 257


def view_of(points):
    return (np.asarray(points) - MODELORG) @ VIEW.T


def places():
    """each bone's place on its parent: a person about 66 units high, the arms hanging"""
    out = np.zeros((N, 3))
    for b, name in enumerate(BONES):
        side = 1.0 if ' l ' in name or name == 'shield bone' else -1.0 if ' r ' in name or name == 'weapon bone' else 0
        out[b] = {'bip01 pelvis': (0, 0, 32), 'bip01 spine2': (0, 0, 10), 'bip01 neck': (0, 0, 12),
                  'bip01 head': (0, 0, 5)}.get(name, (0, 0, 0))
        if 'thigh' in name:
            out[b] = (0, 3.0 * side, -2)
        elif 'calf' in name or 'foot' in name:
            out[b] = (0, 0, -14)
        elif 'clavicle' in name:
            out[b] = (0, 2.0 * side, -1)
        elif 'arm' in name or 'hand' in name:
            out[b] = (0, 2.0 * side if 'upperarm' in name else 0, 0 if 'upperarm' in name else -9)
        elif side:
            out[b] = (0.5, 0.5 * side, -1)
    return out


def write_table(groups, frames, moves):
    """A table of FRAMES: every bone swings by a few degrees; MOVES(frame) gives {bone name: (axis, degrees)} turns,
    'root', where the root stands, and 'at', {bone name: how far it is moved on its parent}."""
    rng = np.random.default_rng(11)
    axes, phase, base = rng.normal(size=(N, 3)), rng.uniform(0, 6, N), places()
    rot, pos = np.zeros((frames, N, 4)), np.zeros((frames, N, 3))
    for f in range(frames):
        turn = moves(f)
        for b, name in enumerate(BONES):
            rot[f, b] = axis_quat(axes[b], 3.0 * np.sin(f / 2.0 + phase[b]))
            if name in turn:
                rot[f, b] = axis_quat(np.array(turn[name][0], float), turn[name][1])
            pos[f, b] = base[b] + np.array(turn.get('at', {}).get(name, (0, 0, 0)))
        pos[f, 0] = turn.get('root', (0, 0, 0))
    q, p, scale = S.quantise_table(rot, pos)
    return S.write_table(PARENTS, groups, q, p, scale)


def own_moves(f):
    u = math.sin((f % 8) / 7 * math.pi)
    if f < 8:
        return {}
    if f < 16:                                      # a blow, the torso leaning into it
        return {'bip01 r upperarm': ((0, 1, 0), -40.0 * u), 'bip01 spine2': ((0, 1, 0), 30.0 * u)}
    return {'bip01': ((0, 1, 0), 30.0 * u), 'bip01 spine2': ((0, 1, 0), -30.0 * u)}     # the legs give, the torso upright


def base_moves(f):
    u = (f % 8) / 7.0
    if f < 8:                                       # stands; at its end the head alone is carried out to the side
        return {'at': {'bip01 head': (0, 12.0, 0)}} if f > 5 else {}
    if f < 16:                                      # falls on its back where it stood
        return {'bip01': ((0, 1, 0), -88.0 * u), 'root': (0, 0, 3.0 * u)}
    if f < 24:                                      # falls forward with its root carried far out
        return {'bip01': ((0, 1, 0), 88.0 * u), 'root': (22.0 * u, 6.0 * u, 3.0 * u)}
    return {'bip01 spine2': ((0, 1, 0), 75.0 * u), 'bip01 l upperarm': ((1, 0, 0), 85.0 * u),
            'bip01 r upperarm': ((1, 0, 0), -85.0 * u)}


def body(world):
    """(points, bones): thin tubes of rings along the limbs, ribs across the chest and a round head on the head bone"""
    at = {n: world[i][3, :3] for i, n in enumerate(BONES)}
    points, bones = [], []

    def tube(bone, a, b, r, rings=3, sides=5):
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, (1, 0, 0) if abs(d[0]) < .9 else (0, 1, 0))
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        for i in range(rings):
            for s in range(sides):
                t = 2 * math.pi * s / sides
                points.append(a + (b - a) * i / (rings - 1) + r * (math.cos(t) * u + math.sin(t) * v))
                bones.append(BONES.index(bone))
    for side in 'lr':
        for a, b, r in (('upperarm', 'forearm', .9), ('forearm', 'hand', .7), ('finger1', 'finger11', .2),
                        ('thigh', 'calf', 1.4), ('calf', 'foot', 1.0)):
            tube('bip01 %s %s' % (side, a), at['bip01 %s %s' % (side, a)], at['bip01 %s %s' % (side, b)], r)
    tube('bip01 pelvis', at['bip01 pelvis'], at['bip01 spine2'], 2.0)
    for z in (2, 4, 6, 8):
        for y in (1.0, -1.0):
            tube('bip01 spine2', at['bip01 spine2'] + (0, 0, z), at['bip01 spine2'] + (2.5, 4 * y, z), .3)
    k = np.arange(40) + .5
    polar, azimuth = np.arccos(1 - 2 * k / 40), math.pi * (1 + 5 ** .5) * k
    for p in 3.0 * np.stack([np.cos(azimuth) * np.sin(polar), np.sin(azimuth) * np.sin(polar), np.cos(polar)], axis=1):
        points.append(at['bip01 head'] + (1.0, 0, 3.0) + p)
        bones.append(HEAD)
    return np.array(points), np.array(bones)


class Posed:
    """The two tables and the stored model, posed in floats as the engine reads them."""

    def __init__(self):
        self.own_bytes = write_table(OWN, OWN_FRAMES, own_moves)
        self.base_bytes = write_table(BASE, BASE_FRAMES, base_moves)
        self.own, self.base = S.read_table(self.own_bytes), S.read_table(self.base_bytes)
        bind = S.table_world(self.own, 0)
        points, bones = body(bind)
        weights = {}
        for i, b in enumerate(bones):
            ids, w = weights.setdefault(int(b), ([], []))
            ids.append(i)
            w.append(1.0)
        for side in 'lr':           # the elbows' ring hangs on both bones, half and half
            upper, fore = BONES.index('bip01 %s upperarm' % side), BONES.index('bip01 %s forearm' % side)
            ids = [i for i in np.nonzero(bones == upper)[0]][-5:]
            weights[fore][0].extend(ids)
            weights[fore][1].extend([.5] * 5)
        inverse = {b: np.linalg.inv(bind[b]) for b in range(N)}
        bone, second, weight, rest, rest2 = S.bind_skinned(points, weights, inverse)
        blob, self.rest_scale = S.write_verts(bone, second, weight, rest, rest2)
        self.bone, self.second, self.n = np.asarray(bone), np.asarray(second), len(points)
        self.rest = np.clip(np.round(rest / self.rest_scale), -32767, 32767) * self.rest_scale
        self.rest2 = np.clip(np.round(rest2 / self.rest_scale), -32767, 32767) * self.rest_scale
        self.weight = np.where(self.second >= 0, np.round(np.asarray(weight) * 255) / 255, 0.0)
        # the builder's box: the own frames alone (creature_tables' own table, skeletal_actor.ground_grid)
        own = np.array([self.pose(f) for f in range(OWN_FRAMES)]).reshape(-1, 3)
        self.lo, self.step = S.ground_grid(own.min(axis=0), own.max(axis=0), self.pose(0)[:, 2].min())
        self.hi = self.lo + 255 * self.step
        self.block = S.write_block('progs/k_posegrid.awsk', blob, self.rest_scale, self.n, OWN_FRAMES + BASE_FRAMES,
                                   self.lo, self.step)
        self.radius = float(np.linalg.norm(np.maximum(np.abs(self.lo), np.abs(self.hi)))) + .125

    def locals_(self, frame):
        table, f = (self.own, frame) if frame < OWN_FRAMES else (self.base, frame - OWN_FRAMES)
        rot, pos = S.dequantise_table(table['q'][f], table['p'][f], table['scale'])
        return [S.local_matrix(r, p) for r, p in zip(rot, pos)]

    def pose(self, frame, layer=-1, root=SPINE):
        """the stored model at FRAME of the pair of tables, ROOT and the bones under it at LAYER"""
        local = self.locals_(frame)
        if layer >= 0 and (layer < OWN_FRAMES) == (frame < OWN_FRAMES):     # the engine plays a layer within one table
            other = self.locals_(layer)
            for b in range(N):
                a = b
                while a >= 0 and a != root:
                    a = PARENTS[a]
                if a == root:
                    local[b] = other[b]
        return S.skin_many(self.rest, self.bone, self.second, self.weight, self.rest2, S.pose_matrices(PARENTS, local))

    def gridded(self, rigid):
        """the vertices drawn from the grid: every one, or all but the RIGID head's (aw_rigidhead 1)"""
        return ~((self.bone == HEAD) & (self.second < 0)) if rigid else np.ones(self.n, bool)

    def pressed(self, frame, layer=-1, rigid=0):
        """how far the points drawn from the grid reach past the model's, in units (the largest axis)"""
        p = self.pose(frame, layer)[self.gridded(rigid)]
        return float(max((self.lo - p.min(axis=0)).max(), (p.max(axis=0) - self.hi).max()))

    def allowed(self, frame, layer=-1, rigid=0):
        """the coarsest step each axis may have: the model's, or when the pose is longer than the grid the next quarter
        of a model step that lays it in 254 steps"""
        span = np.ptp(self.pose(frame, layer)[self.gridded(rigid)], axis=0) / self.step
        return np.where(span > 254, np.ceil(span * 4 / 254) / 4, 1.0) * self.step


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class PoseGridNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.scratch.cleanup)
        cls.dir = Path(cls.scratch.name)
        cls.exe = cls.dir / 'posegrid'
        compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined,float-cast-overflow',
                                   '-fno-sanitize=alignment', '-fno-sanitize-recover=all', '-ffunction-sections',
                                   '-fdata-sections', '-Wl,--gc-sections', '-I' + str(SOURCE),
                                   str(ROOT / 'tests/aga_pose_grid_test.c'),
                                   *(str(SOURCE / n) for n in ('r_alias.c', 'aw_skel.c', 'r_aclip.c', 'mathlib.c')),
                                   '-lm', '-o', str(cls.exe)], capture_output=True, text=True)
        assert compiled.returncode == 0, compiled.stdout + compiled.stderr
        cls.m = Posed()
        (cls.dir / 'own.awsk').write_bytes(T.to_appended(cls.m.own_bytes, T.HUMANOID_TABLE))
        (cls.dir / 'base.awsk').write_bytes(cls.m.base_bytes)
        (cls.dir / 'block').write_bytes(cls.m.block)
        cls.frames = range(OWN_FRAMES + BASE_FRAMES)
        cls.held = [f for f in cls.frames if cls.m.pressed(f) <= 0]
        cls.past = [f for f in cls.frames if cls.m.pressed(f) > cls.m.step.max()]

    def draw(self, plan, root=SPINE, picture=None, plane=None, far=None):
        """{(pose16, rigid, mode, frame, layer, talk): {'grid', 'same', 'asked', 'accept', 'outside', 'found', 'edge',
        'box', 'view', 'uv'}} of the fixture's draws"""
        (self.dir / 'plan.txt').write_text(''.join('%d %d %d %d %d %d\n' % line for line in plan))
        env = dict(os.environ, AW_TEST_ROOT=str(root))
        if picture:
            env['AW_TEST_PICTURE'] = '%d %d %d %d' % tuple(picture)
        if far:
            env['AW_TEST_FAR'] = '%d' % far
        if plane:
            env['AW_TEST_PLANE'] = '%.6f %.6f %.6f %.6f' % tuple(plane)
        run = subprocess.run([str(self.exe), str(self.dir / 'block'), str(self.dir / 'own.awsk'),
                              str(self.dir / 'base.awsk'), str(self.m.n), str(self.dir / 'plan.txt')],
                             capture_output=True, text=True, env=env)
        self.assertEqual(run.returncode, 0, run.stdout[-2000:] + run.stderr)
        out, lines, at = {}, run.stdout.splitlines(), 1
        self.assertAlmostEqual(float(lines[0].split()[1]), self.m.radius, places=3)
        while at < len(lines):
            head, tail = lines[at].split(':')
            key = tuple(int(v) for v in head.split()[1:])
            row = dict(zip(('grid', 'same', 'asked', 'accept', 'outside', 'found', 'edge'),
                           (int(v) for v in tail.split())))
            row['box'] = np.array([float(v) for v in lines[at + 1].split()[1:]]).reshape(2, 3)
            at += 2
            if key[2] != 8:
                rows = np.array([[float(v) for v in line.split()] for line in lines[at:at + self.m.n]])
                row['view'], row['uv'] = rows[:, :3], rows[:, 3:].astype(int)
                at += self.m.n
            out[key] = row
        self.assertEqual(len(out), len(plan))
        return out

    def check_points(self, got, frame, layer=-1):
        """every drawn point of a pose within half a step (of the coarsest grid it may have) of its place, the head's
        exactly in place when it is drawn rigid, on both paths; the box holds them all"""
        m = self.m
        want = m.pose(frame, layer)
        head = m.bone == HEAD
        for p16 in (0, 1):
            for rigid in (0, 1):
                step = m.allowed(frame, layer, rigid)
                row = got[(p16, rigid, 0, frame, layer, 0)]
                where = 'frame %d layer %d pose16 %d rigid %d' % (frame, layer, p16, rigid)
                drawn = row['view'] @ VIEW + MODELORG
                off = np.abs(drawn - want)
                half = step * (.5 / (POSE16_STEPS if p16 else 1)) + 2e-3
                self.assertTrue(np.all(off[m.gridded(rigid)] <= half),
                                '%s: %.3f units off, %s allowed' % (where, off.max(), half))
                if rigid:
                    self.assertLess(off[head].max(), 2e-3, where)
                lo, hi = row['box']
                self.assertTrue(np.all(lo <= drawn.min(axis=0) + 2e-3) and np.all(hi >= drawn.max(axis=0) - 2e-3),
                                '%s: the box %s %s does not hold %s %s' % (where, lo, hi, drawn.min(0), drawn.max(0)))
                self.assertTrue(np.all(lo >= want.min(axis=0) - 1.5 * step) and np.all(hi <= want.max(axis=0) + 1.5 * step),
                                '%s: the box is wider than its pose' % where)
                straight = got[(p16, rigid, 3, frame, layer, 0)]
                self.assertEqual(straight['accept'], 3, where)
                self.assertLessEqual(int(np.abs(straight['uv'] - row['uv']).max()), 1, where)

    def test_the_fixture_has_poses_far_outside_the_models_grid(self):
        m = self.m
        self.assertEqual([f for f in range(OWN_FRAMES) if f not in self.held], [])
        self.assertGreaterEqual(len(self.past), 16)
        self.assertGreater(max(m.pressed(f) for f in self.past), 20)
        # an axis longer than the grid and one only moved off it
        longer = [f for f in self.past if np.any(m.allowed(f) > m.step * 1.01)]
        self.assertTrue(longer and len(longer) < len(self.past), (longer, self.past))

    def test_every_pose_is_drawn_where_the_bones_hold_it(self):
        plan = [(p16, rigid, mode, f, -1, 0) for p16 in (0, 1) for rigid in (0, 1) for mode in (0, 3)
                for f in self.frames]
        got = self.draw(plan)
        for f in self.frames:
            self.check_points(got, f)

    def test_a_pose_the_models_grid_holds_keeps_its_bytes(self):
        """Standing, striking and every base pose inside the grid: byte for byte what the posing gives on the model's own
        grid, in either pool, before and after poses that got a grid of their own used the same slots. A rigid head is drawn
        from no grid, so a pose whose head alone leaves the model's grid keeps its bytes as well."""
        alone = [f for f in self.past if self.m.pressed(f, rigid=1) <= 0]
        self.assertTrue(alone, 'a pose with only the head past the grid')
        order = [f for pair in zip(self.past * 4, self.held * 4) for f in pair] + self.held
        for p16 in (0, 1):
            for rigid in (0, 1):
                got = self.draw([(p16, rigid, mode, f, -1, 0) for f in dict.fromkeys(order) for mode in (0, 3)])
                for f in self.held + (alone if rigid else []):
                    for mode in (0, 3):
                        row = got[(p16, rigid, mode, f, -1, 0)]
                        self.assertEqual(row['same'], 1, (p16, rigid, mode, f))
                        self.assertLessEqual(row['grid'], 0, (p16, rigid, mode, f))

    def test_a_grid_of_its_own_is_made_once_and_kept_with_the_pose(self):
        for p16 in (0, 1):
            for rigid in (0, 1):
                past = [f for f in self.past if self.m.pressed(f, rigid=rigid) > self.m.step.max()]
                got = self.draw([(p16, rigid, 0, f, -1, 0) for f in past])
                for f in past:
                    self.assertEqual(got[(p16, rigid, 0, f, -1, 0)]['grid'], 1, f)     # two draws, the second from the cache

    def test_two_animations_drawn_again_from_the_cache_keep_their_grid(self):
        """Drawn again after other poses, the slot's own grid is used and no new one is counted: a count of 0 with a pose
        that is not on the model's grid (the three skeleton draws of the library's check)."""
        pair = (OWN_FRAMES + BASE['idle2'][0] + 2, OWN_FRAMES + BASE['swimattack'][0] + 7)
        self.assertGreater(self.m.pressed(*pair), 5)
        for p16 in (0, 1):
            plan = [(p16, 1, 0, *pair, 0)] + [(p16, 1, 0, f, -1, 0) for f in (0, 9, self.past[-1], 3)] + [(p16, 1, 3, *pair, 0)]
            got = self.draw(plan)
            self.assertEqual((got[plan[0]]['grid'], got[plan[0]]['same']), (1, 0))
            self.assertEqual((got[plan[-1]]['grid'], got[plan[-1]]['same']), (0, 0))
            self.assertLessEqual(int(np.abs(got[plan[0]]['uv'] - got[plan[-1]]['uv']).max()), 1)

    def test_an_own_frame_within_the_builders_half_step_is_never_measured(self):
        """The allowance (aw_posegrid.h): a frame of the model's own groups up to half a byte step past the model's grid
        keeps the model's bytes on both grids, and no point of it is farther off than the byte grid's own rounding."""
        import pose_reach
        m = copy.copy(self.m)
        m.step = self.m.step * 255 / 255.3
        m.hi = m.lo + 255 * m.step
        m.block = S.write_block('progs/k_posegrid.awsk', self.m.block[S.BLOCK_HEAD:S.BLOCK_HEAD + S.VERT_BYTES * m.n],
                                m.rest_scale, m.n, OWN_FRAMES + BASE_FRAMES, m.lo, m.step)
        m.radius = float(np.linalg.norm(np.maximum(np.abs(m.lo), np.abs(m.hi)))) + .125
        over = {f: float(((m.pose(f) - m.hi) / m.step).max()) for f in range(OWN_FRAMES)}
        some = [f for f in over if over[f] > .1]
        self.assertTrue(some and max(over.values()) <= .5, over)
        self.assertEqual(pose_reach.HALF, .5)
        with tempfile.TemporaryDirectory() as folder:
            for name in ('own.awsk', 'base.awsk'):
                shutil.copy(self.dir / name, folder)
            (Path(folder) / 'block').write_bytes(m.block)
            self.m, self.dir = m, Path(folder)          # this test's own: draw() reads them
            got = self.draw([(p16, 0, 0, f, -1, 0) for f in some for p16 in (0, 1)])
        for key, row in got.items():
            self.assertEqual(row['same'], 1, key)
            self.assertLessEqual(row['grid'], 0, key)
            off = np.abs(row['view'] @ VIEW + MODELORG - m.pose(key[3]))
            self.assertTrue(np.all(off <= .5 * m.step + 2e-3), (key, off.max(axis=0), m.step))

    def test_two_animations_on_one_body(self):
        """The torso on one frame and the legs on another, two own frames or two base frames (a layer of the other table
        is not played: aw_skel.c AW_SkelPoseLayers): one posed frame on one grid, measured with both animations in it."""
        m = self.m
        base = lambda g, k: OWN_FRAMES + BASE[g][0] + k     # noqa: E731
        pairs = [(base('idle2', 2), base('swimattack', 7)), (base('swimattack', 7), base('idle2', 4)),
                 (base('death3', 6), base('swimattack', 7)), (base('death3', 7), 12), (0, base('swimattack', 7)),
                 (20, 11), (19, 12), (2, 11), (9, 5)]
        self.assertLessEqual(m.pressed(pairs[0][0]), 0)
        self.assertGreater(m.pressed(*pairs[0]), 5, 'the legs hold the grid, the layer on the torso leaves it')
        self.assertGreater(m.pressed(*pairs[2]), 5)
        self.assertGreater(m.pressed(20, 11), 5, 'two own frames, each on the grid, leave it together')
        got = self.draw([(p16, rigid, mode, f, layer, 0) for f, layer in pairs for p16 in (0, 1) for rigid in (0, 1)
                         for mode in (0, 3)])
        for f, layer in pairs:
            self.check_points(got, f, layer)
            if m.pressed(f, layer) <= 0:
                for p16 in (0, 1):
                    self.assertEqual(got[(p16, 1, 0, f, layer, 0)]['same'], 1, (f, layer))

    def test_a_speaking_pose_stays_on_the_models_grid(self):
        """The moves of a mouth or a lent face are counted in the model's steps (aw_talkpack.c), so a pose with a talk
        level is posed as before, pressed or not."""
        frames = [0, 9, self.past[0], self.past[-1]]
        got = self.draw([(p16, 0, 0, f, -1, 2) for f in frames for p16 in (0, 1)])
        for key, row in got.items():
            self.assertEqual(row['same'], 1, key)

    def test_no_point_passes_the_pictures_edge_unclipped(self):
        """The picture's edge runs between the model's grid and the body that lies past it, on each side the fixture has
        bodies on: no point outside the picture reaches the rasteriser, and the pose's own box says so itself, so the point
        check finds nothing to correct (SURFACE-CACHE-CHAIN-BROKEN-79)."""
        m = self.m
        tried = 0
        for f in self.past:
            uv = view_of(m.pose(f))
            uv = uv[:, :2] / uv[:, 2:] * 4000 + 50000
            lo, hi = np.floor(uv.min(axis=0)), np.ceil(uv.max(axis=0))
            for picture in ((0, 0, int(hi[0]) - 40, 100000), (int(lo[0]) + 40, 0, 100000, 100000),
                            (0, int(lo[1]) + 40, 100000, 100000), (0, 0, 100000, int(hi[1]) - 40)):
                got = self.draw([(p16, rigid, 8, f, -1, 0) for p16 in (0, 1) for rigid in (0, 1)], picture=picture)
                for key, row in got.items():
                    self.assertEqual((row['outside'], row['found'], row['asked'], row['accept']), (0, 0, 0, 0),
                                     (key, picture, row))
                    tried += 1
            # a picture that holds the pose's box, its near corners too: nothing is clipped once its own box is known
            p, more = m.pose(f), 1.5 * m.allowed(f)
            sides = list(zip(p.min(axis=0) - more, p.max(axis=0) + more))
            uv = view_of([(x, y, z) for x in sides[0] for y in sides[1] for z in sides[2]])
            uv = uv[:, :2] / uv[:, 2:] * 4000 + 50000
            wide = (*(int(v) - 20 for v in uv.min(axis=0)), *(int(v) + 20 for v in uv.max(axis=0)))
            for key, row in self.draw([(p16, 1, 8, f, -1, 0) for p16 in (0, 1)], picture=wide).items():
                self.assertEqual((row['outside'], row['found'], row['accept']), (0, 0, 1), (key, row))
        self.assertGreater(tried, 200)

    def test_the_first_cull_holds_a_body_that_lies_past_the_models_radius(self):
        """A view plane the whole model's sphere is behind, with the fallen body reaching through it: drawn. The same plane
        for a pose of its own, and a plane past the reach: not drawn."""
        m = self.m
        far = max(self.past, key=lambda f: np.linalg.norm(m.pose(f), axis=1).max())
        p = m.pose(far)
        tip = p[np.linalg.norm(p, axis=1).argmax()]
        reach = float(np.linalg.norm(tip))
        self.assertGreater(reach, m.radius * 1.02)
        self.assertLess(reach, m.radius * 1.5)
        normal = tip / reach
        beyond = (*normal, (m.radius + reach) / 2)
        for p16 in (0, 1):
            got = self.draw([(p16, 1, 8, far, -1, 0), (p16, 1, 8, 0, -1, 0)], plane=beyond)
            self.assertGreaterEqual(got[(p16, 1, 8, far, -1, 0)]['asked'], 0)
            self.assertEqual(got[(p16, 1, 8, 0, -1, 0)]['asked'], -1)
            got = self.draw([(p16, 1, 8, far, -1, 0)], plane=(*normal, m.radius * 1.51))
            self.assertEqual(got[(p16, 1, 8, far, -1, 0)]['asked'], -1)

    SETTINGS = [(p16, rigid) for p16 in (0, 1) for rigid in (0, 1)]

    def test_the_cull_never_takes_a_pose_kept_under_another_setting(self):
        """Posed under one setting, asked again under another, with the picture's edge just inside the outermost point as
        it is then drawn: the answer is the one of a renderer that never knew the first pose, never "inside"."""
        far, frames = 200, self.held[::5] + self.past[::5]
        drawn = self.draw([(p16, rigid, 3, f, -1, 0) for p16, rigid in self.SETTINGS for f in frames], far=far)
        asked = 0
        for after in self.SETTINGS:
            for f in frames:
                uv = drawn[after + (3, f, -1, 0)]['uv']
                lo, hi = uv.min(axis=0), uv.max(axis=0)
                for side in range(4):
                    picture = [0, 0, 100000, 100000]
                    picture[side] = int((lo[0] + 1, lo[1] + 1, hi[0] - 1, hi[1] - 1)[side])
                    line = after + (8, f, -1, 0)
                    fresh = self.draw([line], picture=picture, far=far)[line]
                    for before in self.SETTINGS:
                        if before == after:
                            continue
                        row = self.draw([before + (8, f, -1, 0), line], picture=picture, far=far)[line]
                        where = (before, after, f, side)
                        self.assertEqual((row['asked'], row['found'], row['outside']), (fresh['asked'], 0, 0), where)
                        self.assertNotIn(row['asked'], (1, 3), where)
                        asked += 1
        self.assertEqual(asked, len(frames) * 4 * 4 * 3)

    def test_the_speaking_poses_left_on_the_models_grid_are_counted(self):
        """Every speaking pose that is pressed counts, once, when it is posed (not when it is drawn again); a silent one never,
        and none that lies inside the grid."""
        inside = [f for f in self.held if self.m.pressed(f) < -self.m.step.max()]
        self.assertTrue(inside)
        for p16, rigid in self.SETTINGS:
            got = self.draw([(p16, rigid, 0, f, -1, talk) for f in self.past + inside for talk in (0, 2)])
            for f in self.past + inside:
                self.assertEqual(got[(p16, rigid, 0, f, -1, 0)]['edge'], 0, (p16, rigid, f))
                row = got[(p16, rigid, 0, f, -1, 2)]
                self.assertEqual(row['edge'], int(f in self.past), (p16, rigid, f))
                self.assertEqual((row['grid'], row['same']), (0, 1), (p16, rigid, f))      # not covered, and said so


class PoseReachTests(unittest.TestCase):
    """The builder's check (tools/pose_reach.py) refuses what the engine could not draw whole."""

    @classmethod
    def setUpClass(cls):
        cls.m = Posed()

    CREATURE, TABLE = 'progs/c_posegrid_k.mdl', 'progs/k_posegrid.awsk'
    OWN, SCALED, STANDING, MOVER = ('progs/c_own_k.mdl', 'progs/c_scaled_k.mdl', 'progs/c_baked_s.mdl',
                                    'progs/c_baked_m.mdl')

    def library(self, folder, step=1.0, lo=0.0, base=None, table=None, damage=None, record_damage=True, frames=None):
        """An id1 with one model of each kind and the library's records of them: the fixture's creature on the people's
        table (its grid's steps STEP times as wide, LO units further along x, made for FRAMES frames), one on a table of its
        own, one on a table with scale keys, and a baked one with its moving model. DAMAGE {path: bytes -> bytes, or
        None: the file is not there}; RECORD_DAMAGE: the records name the damaged files' checksums (the damage came
        before the record), else the whole files'."""
        from hashlib import sha256
        from PIL import Image
        from npc_geometry import animated_mdl
        m, id1 = self.m, Path(folder)
        (id1 / 'progs').mkdir()
        at, size = m.lo + np.array([lo, 0, 0]), m.step * step
        points, faces = m.pose(0), np.array([(0, 1, 2), (1, 2, 3)])
        uv, skin = np.zeros((m.n, 2)), Image.new('P', (8, 8))
        files = {self.TABLE: T.to_appended(m.own_bytes, T.HUMANOID_TABLE) if table is None else table,
                 'progs/k_own.awsk': m.own_bytes,
                 'progs/k_scaled.awsk': T.to_scaled(m.own_bytes, {1: [1.0] * OWN_FRAMES}),
                 self.STANDING: animated_mdl(np.stack((points, points + 1)), faces, uv, skin),
                 self.MOVER: animated_mdl(np.stack((points, points + 2, points)), faces, uv, skin)}
        if base is not False:
            files[T.HUMANOID_TABLE] = base or m.base_bytes
        records = {'baked': {'model': self.STANDING, 'mover': self.MOVER, 'method': 'kf'}}
        for key, name, skel, total in (('a', self.CREATURE, self.TABLE, frames or OWN_FRAMES + BASE_FRAMES),
                                       ('own', self.OWN, 'progs/k_own.awsk', OWN_FRAMES),
                                       ('scaled', self.SCALED, 'progs/k_scaled.awsk', OWN_FRAMES)):
            old = S.BLOCK_HEAD
            block = S.write_block(skel, m.block[old:old + S.VERT_BYTES * m.n], m.rest_scale, m.n, total, at, size)
            files[name] = S.skeletal_mdl(points, faces, uv, skin, at, size, block)
            records[key] = {'model': name, 'method': 'skeletal', 'table': skel}
        whole = dict(files)
        for path, change in (damage or {}).items():
            files[path] = change(files[path]) if change else None
        for path, data in files.items():
            if data is not None:
                (id1 / path).write_bytes(data)
        for record in records.values():
            for role, sha in (('model', 'sha256'), ('mover', 'mover_sha256'), ('table', 'table_sha256')):
                if role in record:
                    data = files[record[role]] if record_damage else None
                    record[sha] = sha256(whole[record[role]] if data is None else data).hexdigest()
        return records

    def run_check(self, records=None, **change):
        """(check_library's answer, its log lines) over library(CHANGE); RECORDS (records -> None) alters them first"""
        import pose_reach
        lines = []
        with tempfile.TemporaryDirectory() as folder:
            models = self.library(folder, **change)
            if records:
                records(models)
            return pose_reach.check_library(folder, models, 1, lambda *a, **k: lines.append(a[0])), lines

    def refused(self, name, why=None, **change):
        """the library of CHANGE is refused for the model NAME alone, with WHY in its line; the build's own call stops"""
        import pose_reach
        out, _ = self.run_check(**change)
        self.assertEqual([s.split(':')[0] for s in out['stops']], [name], (change, out['stops']))
        self.assertEqual(sum(out['kinds'].values()), out['expected'] - 1)
        if why:
            self.assertIn(why, out['stops'][0])
        with tempfile.TemporaryDirectory() as folder:
            models = self.library(folder, **{k: v for k, v in change.items() if k != 'records'})
            if change.get('records'):
                change['records'](models)
            with self.assertRaisesRegex(ValueError, re.escape(name)):
                pose_reach.require(folder, models, 1, lambda *a, **k: None)
        return out

    def test_many_frames_at_once_are_the_tables_own_poses(self):
        import pose_reach
        for table in (self.m.own, self.m.base):
            every = pose_reach.worlds(table)
            for f in (0, 5, table['frames'] - 1):
                np.testing.assert_allclose(every[f], S.table_world(table, f), atol=1e-9)

    def test_a_creature_the_engine_draws_whole_passes_with_its_numbers(self):
        import pose_reach
        out, lines = self.run_check()
        self.assertEqual(out['stops'], [])
        self.assertEqual(out['kinds'], {'people': 1, 'own': 1, 'scaled': 1, 'baked': 2})     # the baked one's mover, too
        self.assertEqual(out['expected'], 5)
        self.assertEqual(list(out['rows']), [self.CREATURE])      # the others' grids were made over every frame they have
        row = out['rows'][self.CREATURE]
        m, every = self.m, range(OWN_FRAMES, OWN_FRAMES + BASE_FRAMES)
        self.assertAlmostEqual(row['base_out'], max(m.pressed(f) for f in every), places=2)
        far = max(float(np.linalg.norm(m.pose(f), axis=1).max()) for f in range(OWN_FRAMES + BASE_FRAMES))
        self.assertAlmostEqual(row['reach'], far / m.radius, places=3)
        self.assertEqual(row['own_grid'], sum(m.pressed(f) > 0 for f in every))
        self.assertLess(row['reach'], pose_reach.REACH)
        self.assertEqual(len(lines), 1)

    def test_a_pose_past_the_reach_is_refused(self):
        import pose_reach

        def farther(f):
            moves = dict(base_moves(f))
            if f == 23:
                moves['root'] = (90.0, 6.0, 3.0)
            return moves
        out, _ = self.run_check(base=write_table(BASE, BASE_FRAMES, farther))
        self.assertEqual(len(out['stops']), 1)
        self.assertIn('radii from the model', out['stops'][0])
        with tempfile.TemporaryDirectory() as folder:
            models = self.library(folder, base=write_table(BASE, BASE_FRAMES, farther))
            with self.assertRaisesRegex(ValueError, 'c_posegrid_k.mdl'):
                pose_reach.require(folder, models, 1, lambda *a, **k: None)

    def test_own_frames_past_the_grid_are_refused(self):
        for change in ({'step': 0.9}, {'lo': 1.0}):
            out, _ = self.run_check(**change)
            self.assertEqual(len(out['stops']), 1, change)
            self.assertIn('its own groups', out['stops'][0])

    def test_what_cannot_be_read_is_refused(self):
        """A damaged file of an expected model is a stop, never a model without a skeleton or without the people's table:
        with the record of the whole file (its checksum) and with one made of the damaged file (its own bytes)."""
        def put(at, byte):
            return lambda raw: raw[:at] + bytes([byte]) + raw[at + 1:]

        def cut(n):
            return lambda raw: raw[:-n]
        m = self.m
        block = S.BLOCK_HEAD + S.VERT_BYTES * m.n           # a model cut here ends after its frames, as a baked one does
        cases = [(self.CREATURE, self.TABLE, put(24, 0xff)),            # the base's name: no ASCII
                 (self.CREATURE, self.TABLE, put(0, 0)),                # the table's magic
                 (self.CREATURE, self.TABLE, put(5, 9)),                # a version nobody reads
                 (self.CREATURE, self.TABLE, cut(10)),
                 (self.CREATURE, self.TABLE, lambda raw: raw[:20]),
                 (self.CREATURE, self.TABLE, lambda raw: b''),
                 (self.CREATURE, self.TABLE, lambda raw: m.own_bytes),      # a whole table, and not the people's
                 (self.CREATURE, self.CREATURE, put(0, 0)),             # the model's magic
                 (self.CREATURE, self.CREATURE, cut(block)),
                 (self.CREATURE, self.CREATURE, cut(block - 4)),        # the skeleton's magic alone is left
                 (self.CREATURE, self.CREATURE, cut(5)),
                 (self.CREATURE, self.CREATURE, lambda raw: raw[:40]),
                 (self.CREATURE, self.CREATURE, lambda raw: raw + b'1'),
                 (self.OWN, 'progs/k_own.awsk', put(0, 0)), (self.OWN, 'progs/k_own.awsk', cut(3)),
                 (self.OWN, self.OWN, cut(block)),
                 (self.SCALED, 'progs/k_scaled.awsk', put(0, 0)), (self.SCALED, 'progs/k_scaled.awsk', cut(3)),
                 (self.STANDING, self.STANDING, cut(7)), (self.STANDING, self.STANDING, put(0, 0)),
                 (self.MOVER, self.MOVER, cut(7))]
        for number, (name, path, change) in enumerate(cases):
            for before in (True, False):
                with self.subTest(case=number, file=path, recorded_after_the_damage=before):
                    self.refused(name, 'not read', damage={path: change}, record_damage=before)
        for path in (self.CREATURE, self.TABLE, self.OWN, self.MOVER):
            name = self.CREATURE if path == self.TABLE else path
            with self.subTest(gone=path):
                self.refused(name, 'not read', damage={path: None})

    def test_a_damaged_peoples_table_is_refused(self):
        raw = self.m.base_bytes
        for number, change in enumerate((False, raw[:-3], b'AWSX' + raw[4:], raw[:30])):
            with self.subTest(case=number):
                self.refused(self.CREATURE, 'not read', base=change)

    def test_a_model_that_is_not_what_its_record_says_is_refused(self):
        def alter(key, **change):
            return lambda records: records[key].update(change)
        self.refused(self.CREATURE, 'its record says kf and it has a skeleton', records=alter('a', method='kf'))
        self.refused(self.CREATURE, 'its record says progs/k_own.awsk', records=alter('a', table='progs/k_own.awsk'))
        self.refused(self.CREATURE, 'no SHA-256', records=alter('a', sha256=None))
        self.refused(self.CREATURE, 'no SHA-256', records=alter('a', table_sha256=None))
        self.refused(self.STANDING, 'its record says skeletal and it has no skeleton',
                     records=lambda r: (r['baked'].update(method='skeletal'), r['baked'].pop('mover'),
                                        r['baked'].pop('mover_sha256')))
        # made for the own frames alone: the engine refuses it at loading (aw_skel_load.c)
        self.refused(self.CREATURE, 'it was made for %d frames' % OWN_FRAMES, frames=OWN_FRAMES)

    def test_a_record_that_speaks_of_a_moving_model_must_name_it(self):
        """The path lost or empty while the role, the size, the frames or the checksum is still there: a stop, and a zero or an
        empty field is still there. A corpse has no moving model and says nothing of one (tools/creature_library.py), nor has
        a standing one alone: no stop."""
        import pose_reach
        facts = {'roles': ['standing', 'mover'], 'mover_bytes': 900, 'mover_frames': 3, 'mover_sha256': '0' * 64}
        empty = ({'mover_bytes': 0}, {'mover_frames': 0}, {'mover_sha256': ''}, {'mover_sha256': None})

        def without(path, **keep):
            def change(records):
                records['baked'].pop('mover_sha256')
                records['baked'].update(keep)
                if path is None:
                    records['baked'].pop('mover')
                else:
                    records['baked']['mover'] = path
            return change
        for path in (None, ''):
            for keep in (facts, *({k: v} for k, v in facts.items()), *empty):
                with self.subTest(path=path, left=keep):
                    out, _ = self.run_check(records=without(path, **keep))
                    self.assertEqual(out['stops'], ['baked: its record speaks of a moving model and does not name it'])
                    with tempfile.TemporaryDirectory() as folder:
                        models = self.library(folder)
                        without(path, **keep)(models)
                        with self.assertRaisesRegex(ValueError, 'does not name it'):
                            pose_reach.require(folder, models, 1, lambda *a, **k: None)
        for alone in ({'roles': ['corpse'], 'corpse': True}, {'roles': ['standing']}, {}):
            with self.subTest(control=alone):
                out, _ = self.run_check(records=without(None, **alone))
                self.assertEqual((out['stops'], out['expected']), ([], 4))

    def test_every_expected_model_must_come_back(self):
        from unittest import mock
        for records, name in ((lambda r: r['own'].pop('model'), 'own'), (lambda r: r['own'].pop('method'), 'own'),
                              (lambda r: r.update(again=dict(r['own'], sha256='0' * 64)), self.OWN)):
            out, _ = self.run_check(records=records)
            self.assertTrue(any(s.startswith(name + ':') for s in out['stops']), out['stops'])

        def loses_the_first(function, items, jobs=None, cost=None):
            for item in items[1:]:
                yield function(item)
        with mock.patch('build_parallel.ordered_map', loses_the_first):
            out, _ = self.run_check()
        self.assertEqual(len(out['stops']), 1)
        self.assertIn('no answer came back', out['stops'][0])

    def test_a_base_written_again_under_its_name_is_read_again(self):
        import pose_reach

        def farther(f):
            moves = dict(base_moves(f))
            if f == 23:
                moves['root'] = (90.0, 6.0, 3.0)
            return moves
        with tempfile.TemporaryDirectory() as folder:
            models = self.library(folder)
            first = pose_reach.check_library(folder, models, 1, lambda *a, **k: None)
            (Path(folder) / T.HUMANOID_TABLE).write_bytes(write_table(BASE, BASE_FRAMES, farther))
            second = pose_reach.check_library(folder, models, 1, lambda *a, **k: None)
            (Path(folder) / T.HUMANOID_TABLE).write_bytes(self.m.base_bytes)
            third = pose_reach.check_library(folder, models, 1, lambda *a, **k: None)
        self.assertEqual(first['stops'], [])
        self.assertEqual(len(second['stops']), 1)
        self.assertIn('radii from the model', second['stops'][0])
        self.assertNotEqual(first['rows'], second['rows'])
        self.assertEqual(first, third)

    def test_the_actor_library_stage_runs_it_before_it_writes_its_lists(self):
        text = (ROOT / 'tools/actor_library.py').read_text(encoding='utf-8')
        check = text.index('pose_reach.require(id1, models, a.jobs)')
        self.assertLess(text.index("L.bake(a.data_files, palette, rooms_only"), check)
        self.assertLess(text.index('npc_manifest = NL.build('), check)
        self.assertLess(check, text.index("(a.out / 'creature-library.json').write_text("))


class PoseGridSourceTests(unittest.TestCase):
    def test_the_gate_stages_these_files(self):
        """The gate stages only the files of tools/release-files.json: a header missing there fails its engine build."""
        listed = set(json.loads((ROOT / 'tools/release-files.json').read_text(encoding='utf-8')))
        self.assertLessEqual({'engine/aga/src/aw_posegrid.h', 'tests/aga_pose_grid_test.c', 'tests/test_pose_grid.py',
                              'tools/pose_reach.py'}, listed)

    def test_the_headers_that_key_the_built_models_keep_their_fields(self):
        for name in ('aw_skel.h', 'model.h'):
            self.assertNotIn('posegrid', (SOURCE / name).read_text(errors='replace').lower(), name)

    def test_the_builder_allows_what_the_engine_draws(self):
        import pose_reach
        text = (SOURCE / 'aw_posegrid.h').read_text()
        self.assertEqual(float(re.search(r'#define AW_POSE_REACH\s+([\d.]+)f', text).group(1)), pose_reach.REACH)


if __name__ == '__main__':
    unittest.main()
