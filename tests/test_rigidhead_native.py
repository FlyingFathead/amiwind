# SPDX-License-Identifier: GPL-2.0-or-later
"""NPC-FACE-POINTS-WOBBLE-IN-IDLE-72: a person's head drawn as one rigid piece on the head bone (the method aw_rigidhead
1, engine/aga/src/aw_rigidhead.h and r_alias.c), through the real alias renderer: the pose cache, R_AliasDrawModel and
both of its point paths (tests/aga_rigidhead_test.c). A synthetic table on the humanoid stick's 29 bones (the parents the
shipped humanoid table holds) moves every bone through eight frames; a model written by the builder (tools/
skeletal_actor.py write_table, write_verts, write_block) has a round head of 49 points on the head bone alone, a vertex
shared with the neck and a body. MEASURED in view space, AFTER THE ENCODING (the table, the stored rest positions and
the posed frame as the engine reads them), at rest (frame 0, the bind pose) and in the seven posed frames, against
the stored model posed in floats with the table as the engine reads it (before the posed frame's rounding). No game
data."""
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
import skeletal_actor as S  # noqa: E402
from test_skeletal_actor import axis_quat  # noqa: E402

# the humanoid stick's parents by name (tools/skeletal_actor.py STICK_BONES; the shipped humanoid table's, read from
# the v0.0.72-dev7 image's progs/humanoid.awsk): the head on the neck, the clavicles on the neck, the fingers on the hand
STICK_PARENT = {
    'bip01': None, 'bip01 pelvis': 'bip01', 'bip01 spine2': 'bip01 pelvis', 'bip01 neck': 'bip01 spine2',
    'bip01 head': 'bip01 neck',
    'bip01 l clavicle': 'bip01 neck', 'bip01 l upperarm': 'bip01 l clavicle', 'bip01 l forearm': 'bip01 l upperarm',
    'bip01 l hand': 'bip01 l forearm', 'shield bone': 'bip01 l hand', 'bip01 l finger0': 'bip01 l hand',
    'bip01 l finger01': 'bip01 l finger0', 'bip01 l finger1': 'bip01 l hand', 'bip01 l finger11': 'bip01 l finger1',
    'bip01 r clavicle': 'bip01 neck', 'bip01 r upperarm': 'bip01 r clavicle', 'bip01 r forearm': 'bip01 r upperarm',
    'bip01 r hand': 'bip01 r forearm', 'weapon bone': 'bip01 r hand', 'bip01 r finger0': 'bip01 r hand',
    'bip01 r finger01': 'bip01 r finger0', 'bip01 r finger1': 'bip01 r hand', 'bip01 r finger11': 'bip01 r finger1',
    'bip01 l thigh': 'bip01 pelvis', 'bip01 l calf': 'bip01 l thigh', 'bip01 l foot': 'bip01 l calf',
    'bip01 r thigh': 'bip01 pelvis', 'bip01 r calf': 'bip01 r thigh', 'bip01 r foot': 'bip01 r calf'}
PARENTS = [-1 if STICK_PARENT[b] is None else S.STICK_BONES.index(STICK_PARENT[b]) for b in S.STICK_BONES]
HEAD, NECK = S.STICK_BONES.index('bip01 head'), S.STICK_BONES.index('bip01 neck')
FRAMES = 8
MODELORG = np.array([-80.0, 0.0, 30.0])      # tests/aga_rigidhead_test.c's view
VIEW = np.array([[0.0, -1.0, 0.0], [0.0, 0.0, -1.0], [1.0, 0.0, 0.0]])
POSE16_STEPS = 257
TALK_UNIT, FACE_UNIT = 1 / 1024, 1 / 64       # aw_talkpack.c AW_TALK_OFF_UNITS, aw_npc_face.h AW_FACE_OFF_UNITS


def view_of(points):
    return (np.asarray(points) - MODELORG) @ VIEW.T


def stick_table(parents, seed=5):
    """FRAMES frames: every bone turns about its own axis by up to 14 degrees, the root slides; local positions shaped
    like a person's (the head 59 units up)"""
    rng = np.random.default_rng(seed)
    n = len(parents)
    base = np.zeros((n, 3))
    for b, name in enumerate(S.STICK_BONES[:n] if n <= len(S.STICK_BONES) else S.STICK_BONES + ('x',) * (n - 29)):
        side = 1.0 if ' l ' in name or name == 'shield bone' else -1.0 if ' r ' in name or name == 'weapon bone' else 0
        if name == 'bip01 pelvis':
            base[b] = (0, 0, 32)
        elif name == 'bip01 spine2':
            base[b] = (0, 0, 10)
        elif name == 'bip01 neck':
            base[b] = (0, 0, 12)
        elif name == 'bip01 head':
            base[b] = (0, 0, 5)
        elif 'thigh' in name or 'calf' in name or 'foot' in name:
            base[b] = (0, 4 * side, -10)
        elif b > 0:
            base[b] = (0, 5 * side, -2) if side else (1, 1, 1)
    rot = np.zeros((FRAMES, n, 4))
    pos = np.zeros((FRAMES, n, 3))
    axes = rng.normal(size=(n, 3))
    phases = rng.uniform(0, 2 * np.pi, n)
    for f in range(FRAMES):
        for b in range(n):
            rot[f, b] = axis_quat(axes[b], 14.0 * np.sin(2 * np.pi * f / FRAMES + phases[b]))
            pos[f, b] = base[b]
        pos[f, 0] = (0.6 * np.sin(f), 0.4 * np.cos(f), 0.5 * np.sin(2 * f))
    q, p, scale = S.quantise_table(rot, pos)
    table = S.write_table(parents, {'idle': (0, FRAMES - 1)}, q, p, scale)
    rot_q, pos_q = S.dequantise_table(q, p, scale)
    world = [S.pose_matrices(parents, [S.local_matrix(rot_q[f, b], pos_q[f, b]) for b in range(n)])
             for f in range(FRAMES)]
    return table, world


def person(world):
    """The model in its bind pose (the table's frame 0): (vertices, weights by bone, head ids, head and neck id)"""
    bind = world[0]
    centre = bind[HEAD][3, :3] + np.array([1.0, 0.0, 3.0])
    k = np.arange(48) + 0.5
    polar, azimuth = np.arccos(1 - 2 * k / 48), np.pi * (1 + 5 ** 0.5) * k
    head = centre + 3.0 * np.stack([np.cos(azimuth) * np.sin(polar), np.sin(azimuth) * np.sin(polar),
                                    np.cos(polar)], axis=1)
    head = np.vstack((head, centre + (3.6, 0, 0)))                      # the nose
    shared = centre + np.array([-2.0, 0.0, -2.5])                       # the nape: head and neck
    body = []
    for bone, off in ((2, (3, 4, 0)), (2, (-3, 4, 0)), (2, (3, -4, 0)), (2, (-3, -4, 0)), (1, (2, 3, -2)),
                      (1, (-2, -3, -2)), (8, (0, 2, 0)), (17, (0, -2, 0)), (25, (2, 0, -1)), (28, (2, 0, -1))):
        body.append((bone, bind[bone][3, :3] + np.array(off, float)))
    vertices = np.vstack((head, [shared], [p for _, p in body]))
    nh = len(head)
    weights = {HEAD: (list(range(nh)) + [nh], [1.0] * nh + [1.0]), NECK: ([nh], [0.5])}
    for i, (bone, _) in enumerate(body):
        ids, w = weights.setdefault(bone, ([], []))
        ids.append(nh + 1 + i)
        w.append(1.0)
    return vertices, weights, list(range(nh)), nh


def spread(points):
    """over the frames, the largest change of a distance between two of the points (points: frames x n x 3)"""
    d = np.linalg.norm(points[:, :, None, :] - points[:, None, :, :], axis=-1)
    return float(np.max(d.max(axis=0) - d.min(axis=0)))


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class RigidHeadNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.scratch.name)
        cls.exe = cls.dir / 'rigidhead'
        compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined,float-cast-overflow',
                                   '-fno-sanitize=alignment', '-fno-sanitize-recover=all', '-ffunction-sections',
                                   '-fdata-sections', '-Wl,--gc-sections', '-I' + str(SOURCE),
                                   str(ROOT / 'tests/aga_rigidhead_test.c'),
                                   *(str(SOURCE / n) for n in ('r_alias.c', 'aw_skel.c', 'r_aclip.c', 'mathlib.c')),
                                   '-lm', '-o', str(cls.exe)], capture_output=True, text=True)
        assert compiled.returncode == 0, compiled.stdout + compiled.stderr

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def model(self, parents, short=None):
        """(paths, world, vertices posed by the stored model, head ids, the shared id, the grid's step). SHORT: the grid
        ends that far above the head bone's lowest place over the frames, so it holds no whole head."""
        table, world = stick_table(parents)
        bind = world[0]
        vertices, weights, head, shared = person(world)
        inverse = {b: np.linalg.inv(bind[b]) for b in range(len(parents))}
        bone, second, weight, rest, rest2 = S.bind_skinned(vertices, weights, inverse)
        blob, rest_scale = S.write_verts(bone, second, weight, rest, rest2)
        # what the model stores (the i16 rest positions, the weight byte), posed in floats with the table as read
        stored = np.clip(np.round(rest / rest_scale), -32767, 32767) * rest_scale
        stored2 = np.clip(np.round(rest2 / rest_scale), -32767, 32767) * rest_scale
        weight_byte = np.where(second >= 0, np.round(weight * 255) / 255, 0.0)
        posed = np.array([S.skin(stored, bone, second, weight_byte, world[f], stored2) for f in range(FRAMES)])
        lo, hi = posed.reshape(-1, 3).min(axis=0) - 0.5, posed.reshape(-1, 3).max(axis=0) + 0.5
        if short is not None:
            hi[2] = min(w[HEAD][3, 2] for w in world) + short
        step = (hi - lo) / 255
        block = S.write_block('progs/humanoid.awsk', blob, rest_scale, len(vertices), FRAMES, lo, step)
        tag = 'p%d' % len(parents) + ('' if parents[5] == PARENTS[5] else 'x') + ('' if short is None else 's')
        (self.dir / (tag + '.awsk')).write_bytes(table)
        (self.dir / (tag + '.block')).write_bytes(block)
        return {'table': self.dir / (tag + '.awsk'), 'block': self.dir / (tag + '.block'), 'world': world,
                'posed': posed, 'stored': stored, 'head': head, 'shared': shared, 'step': step, 'nv': len(vertices),
                'rest_scale': rest_scale, 'lo': lo, 'hi': hi}

    def asked(self, m, plan, picture):
        """{(pose16, rigid, accept, frame, pass): (the box's answer, the answer after the draw, points outside)}"""
        path = self.dir / 'plan.txt'
        path.write_text(''.join('%d %d %d %d\n' % line for line in plan))
        run = subprocess.run([str(self.exe), str(m['block']), str(m['table']), str(m['nv']), str(path)],
                             capture_output=True, text=True,
                             env=dict(os.environ, AW_TEST_PICTURE='%d %d %d %d' % tuple(picture)))
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        out = {}
        for line in run.stdout.splitlines():
            head, tail = line.split(':')
            out[tuple(int(v) for v in head.split()[1:])] = tuple(int(v) for v in tail.split())
        self.assertEqual(len(out), 2 * len(plan))
        return out

    def draw(self, m, plan, moves=None, bone=None, unit=None, result=None):
        """{(pose16, rigid, accept, frame): (view xyz, projected uv)} from the fixture"""
        path = self.dir / 'plan.txt'
        path.write_text(''.join('%d %d %d %d\n' % line for line in plan))
        args = [str(self.exe), str(m['block']), str(m['table']), str(m['nv']), str(path)]
        if moves is not None:
            (self.dir / 'moves.txt').write_text(''.join('%d %d %d %d\n' % (i, *o) for i, o in moves))
            args += [str(self.dir / 'moves.txt'), str(bone), '%.9g' % unit, result]
        run = subprocess.run(args, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        out, lines = {}, run.stdout.splitlines()
        for at in range(0, len(lines), m['nv'] + 1):
            key = tuple(int(v) for v in lines[at].split()[1:])
            rows = np.array([[float(v) for v in line.split()] for line in lines[at + 1:at + 1 + m['nv']]])
            out[key] = (rows[:, :3], rows[:, 3:].astype(int))
        self.assertEqual(len(out), len(plan))
        return out

    def test_the_head_is_one_rigid_piece_at_rest_and_in_every_pose_after_the_encoding(self):
        m = self.model(PARENTS)
        plan = [(p16, rigid, accept, f) for f in range(FRAMES) for p16 in (0, 1) for rigid in (0, 1)
                for accept in (0, 3)]
        got = self.draw(m, plan)
        head, shared, step = m['head'], m['shared'], m['step']
        want = view_of(m['posed'])
        body = [i for i in range(m['nv']) if i not in head]
        err = {}
        for p16 in (0, 1):
            for rigid in (0, 1):
                e = max(float(np.max(np.linalg.norm(got[(p16, rigid, 0, f)][0][head] - want[f][head], axis=1)))
                        for f in range(FRAMES))
                pts = np.array([got[(p16, rigid, 0, f)][0][head] for f in range(FRAMES)])
                err[(p16, rigid)] = (e, spread(pts))
        print('NPC-FACE-POINTS-WOBBLE-IN-IDLE-72 head of %d points, radius 3, byte step %.3f %.3f %.3f (view space, '
              'after the encoding, against the stored model posed in floats; frame 0 rest, 1-7 posed):'
              % (len(head), *step))
        for (p16, rigid), (e, s) in sorted(err.items()):
            print('  %-7s aw_rigidhead %d: largest point error %.4f units, largest change of a distance between two '
                  'head points over the frames %.4f units' % ('16-bit' if p16 else 'byte', rigid, e, s))
        # the fault: on the byte grid the head's points are off their places and move against each other
        self.assertGreater(err[(0, 0)][0], 0.3 * step.min())
        self.assertLessEqual(err[(0, 0)][0], 0.5 * np.linalg.norm(step) + 1e-3)
        self.assertGreater(err[(0, 0)][1], 0.3 * step.min())
        # the method: on either grid every head point is where the stored model puts it, the distances fixed
        for p16 in (0, 1):
            self.assertLess(err[(p16, 1)][0], 2e-3, err)
            self.assertLess(err[(p16, 1)][1], 4e-3, err)
        for f in range(FRAMES):
            for p16 in (0, 1):
                plain, rigid = got[(p16, 0, 0, f)], got[(p16, 1, 0, f)]
                # the rest of the body and the vertex shared with the neck are drawn from the grid, as before
                self.assertTrue(np.array_equal(plain[0][body], rigid[0][body]), (f, p16))
                self.assertIn(shared, body)
                for r in (0, 1):
                    # the unclipped path projects the same points as the clipped one (within its rounding)
                    self.assertLessEqual(int(np.max(np.abs(got[(p16, r, 3, f)][1] - got[(p16, r, 0, f)][1]))), 1,
                                         (f, p16, r))

    def test_a_speaking_mouth_and_a_lent_face_move_on_the_rigid_head(self):
        m = self.model(PARENTS)
        head, world, stored, step = m['head'], m['world'], m['stored'], m['step']
        moved = [(head[2], (300, -200, 150)), (head[9], (-120, 80, 400)), (head[30], (50, 50, -250))]
        plan = [(p16, rigid, 0, f) for f in (0, 3, 6) for p16 in (0, 1) for rigid in (0, 1)]
        plain = self.draw(m, plan)
        want = view_of(m['posed'])
        for bone, unit in ((1, TALK_UNIT), (0, FACE_UNIT)):
            got = self.draw(m, plan, moved, bone, unit, 'count')
            for f in (0, 3, 6):
                for p16 in (0, 1):
                    expect = want[f].copy()
                    for i, o in moved:
                        if bone:        # the talk pack's offset: in the head bone's rest space
                            expect[i] = view_of((np.append(stored[i] + np.array(o) * unit, 1.0) @ world[f][HEAD])[:3])
                        else:           # the lent face's: the byte grid's steps, in the model's space
                            expect[i] = view_of(m['posed'][f][i] + np.array(o) * unit * step)
                    np.testing.assert_allclose(got[(p16, 1, 0, f)][0][head], expect[head], atol=2e-3,
                                               err_msg='bone %d frame %d grid %d' % (bone, f, p16))
                    # off the method the frame is the grid's (the hooks here move nothing on it)
                    self.assertTrue(np.array_equal(got[(p16, 0, 0, f)][0], plain[(p16, 0, 0, f)][0]))
        # moves that are not kept now, or not in rising order: the frame is drawn from its grid, which holds them
        for result in ('lost', 'unsorted'):
            got = self.draw(m, plan, moved, 1, TALK_UNIT, result)
            for f in (0, 3, 6):
                for p16 in (0, 1):
                    self.assertTrue(np.array_equal(got[(p16, 1, 0, f)][0], plain[(p16, 0, 0, f)][0]), (result, f))

    def test_a_head_past_the_grid_is_never_drawn_unclipped_past_the_picture(self):
        """SURFACE-CACHE-CHAIN-BROKEN-79: a body lying with its head past the grid's end. Its frame's box ends at the grid,
        the rigid head is drawn where the bone holds it. The picture's upper edge runs between the two: the box said
        inside, the model was drawn without clipping, and the head's rows went past the picture."""
        m = self.model(PARENTS, short=1.0)
        frames = range(FRAMES)
        uv = lambda p: view_of(p)[:, :2] / view_of(p)[:, 2:] * 4000 + 50000     # noqa: E731
        corners = np.array([[x, y, z] for x in (m['lo'][0], m['hi'][0]) for y in (m['lo'][1], m['hi'][1])
                            for z in (m['lo'][2], m['hi'][2])])
        grid = uv(corners)
        tops = [uv(m['posed'][f][m['head']])[:, 1].min() for f in frames]
        edge = int(np.floor(grid[:, 1].min())) - 90       # past the grid's box and the one step the box is widened by
        past = [f for f in frames if tops[f] < edge - 20]
        self.assertGreaterEqual(len(past), 3, (edge, tops))
        picture = (0, edge, 100000, 100000)
        plan = [(p16, rigid, accept, f) for f in past for p16 in (0, 1) for rigid in (0, 1) for accept in (8, 9)]
        got = self.asked(m, plan, picture)
        for (p16, rigid, accept, f, again), (box, after, outside) in sorted(got.items()):
            where = (p16, rigid, accept, f, again)
            # whoever says "inside", no point outside the picture reaches the rasteriser
            self.assertEqual(outside, 0, where)
            if rigid:
                self.assertEqual(after, 0, where)               # drawn the clipped way
                if accept == 8 and again:
                    self.assertEqual(box, 0, where)             # and the pose's own box knew it
            else:
                self.assertEqual((box, after), (3 if accept == 9 else 1, 3 if accept == 9 else 1), where)
        # a picture that holds the head too: nothing is clipped for nothing, by the box or by the points
        wide = (0, int(min(tops)) - 200, 100000, 100000)
        for where, (box, after, outside) in self.asked(m, [(p16, 1, 8, f) for f in past for p16 in (0, 1)], wide).items():
            self.assertEqual((box, after, outside), (1, 1, 0), where)

    def test_only_a_table_on_the_humanoid_stick_has_its_head_drawn_rigid(self):
        # the beast table: two more bones after the stick's 29 (a tail on the pelvis): the head is rigid
        beast = self.model(PARENTS + [1, 29])
        got = self.draw(beast, [(0, 1, 0, f) for f in range(FRAMES)])
        want = view_of(beast['posed'])
        for f in range(FRAMES):
            np.testing.assert_allclose(got[(0, 1, 0, f)][0][beast['head']], want[f][beast['head']], atol=2e-3)
        # a table of another shape (a creature's: the left clavicle on the spine): every vertex from the grid
        other = list(PARENTS)
        other[5] = 2
        m = self.model(other)
        got = self.draw(m, [(p16, rigid, 0, f) for f in (0, 5) for p16 in (0, 1) for rigid in (0, 1)])
        for f in (0, 5):
            for p16 in (0, 1):
                self.assertTrue(np.array_equal(got[(p16, 0, 0, f)][0], got[(p16, 1, 0, f)][0]), (f, p16))


class RigidHeadSourceTests(unittest.TestCase):
    def test_the_rigid_head_is_the_default_and_the_16_bit_grid_is_not(self):
        # The maintainer compared the three methods on a close view of a face in the idle animation in play (the byte
        # grid, aw_pose16 1 and aw_rigidhead 1; 7 December 2026, the v0.0.72-dev7 image with this method's engine) and
        # accepted only the rigid head: it is the default from v0.0.72-dev8, the 16-bit grid stays an off switch at 0.
        # The engine reads a cvar's default from its string (cvar.c Cvar_RegisterVariable); not saved, so no config
        # file holds an older value. This test fails on the old default "0".
        alias = (SOURCE / 'r_alias.c').read_text()
        rigid = re.search(r'cvar_t\s+aw_rigidhead = \{"aw_rigidhead","([^"]*)",false,false,0\};', alias)
        self.assertIsNotNone(rigid)
        self.assertEqual(rigid.group(1), '1')
        pose16 = re.search(r'cvar_t\s+aw_pose16 = \{"aw_pose16","([^"]*)",false,false,0\};', alias)
        self.assertIsNotNone(pose16)
        self.assertEqual(pose16.group(1), '0')
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        entry = next(ln for ln in catalogue.splitlines() if ln.startswith('DIAGNOSTICS|rigidhead|aw_rigidhead|'))
        self.assertIn('on, the default', entry)
        self.assertNotIn('off, the default', entry)

    def test_the_switch_its_cost_and_its_wiring(self):
        alias = (SOURCE / 'r_alias.c').read_text()
        header = (SOURCE / 'aw_rigidhead.h').read_text()
        # not saved; one head matrix per pose slot, no vertices of its own (the default: the test above)
        self.assertRegex(alias, r'cvar_t\s+aw_rigidhead = \{"aw_rigidhead","[01]",false,false,0\};')
        self.assertRegex(alias, r'static float\s+aw_posed_head\[AW_RIGID_SLOTS\]\[3\]\[4\];')
        self.assertIn('Cvar_RegisterVariable (&aw_rigidhead);', (SOURCE / 'r_main.c').read_text())
        # the humanoid stick's parents (STICK_PARENT above, the shipped table's) and its head
        stick = header[header.index('aw_rigid_stick[AW_RIGID_STICK_BONES] = {'):]
        stick = stick[stick.index('{') + 1:stick.index('}')]
        self.assertEqual([int(v) for v in stick.replace('\n', ' ').split(',')], PARENTS)
        self.assertRegex(header, r'#define AW_RIGID_STICK_HEAD\s+%d\b' % HEAD)
        # a change of the method gives the pool back, so no slot is drawn under the other one
        grant = alias[alias.index('static void R_AliasPoseGrant (void)'):]
        grant = grant[:grant.index('\n}\n')]
        self.assertLess(grant.index('if (aw_pose_grown && rigid != aw_pose_rigid)'),
                        grant.index('if (aw_pose_grown && want == aw_pose_method)'))
        self.assertNotIn('Con_Printf', grant)
        # the cull box one grid step wider on every side while the method is on (its points are not rounded)
        box = alias[alias.index('qboolean R_AliasCheckBBox (void)'):]
        box = box[:box.index('zclipped = false;')]
        self.assertIn('if (pahdr->aw_skel && aw_rigidhead.value)', box)
        self.assertIn('basepts[i][k] += side[i][k];', box)
        # aw_skel.h keeps its bytes (the creature-model unit key counts it whole, UNIT-KEY-HEADER-NAMED-IN-MESSAGE-72)
        self.assertNotIn('rigid', (SOURCE / 'aw_skel.h').read_text().lower())
        # the moves of a speaking mouth and a lent face, from the talk pack
        self.assertIn('R_AliasTalkRigid=AW_TalkRigidOf;', (SOURCE / 'aw_debug.c').read_text())
        talk = (SOURCE / 'aw_talkpack.c').read_text()
        self.assertIn('out->index=m->index;out->off=&m->off[0][talk-1][0];', talk)
        self.assertIn('out->index=f->face->index;out->off=&f->face->off[0][talk-AW_TALK_FACE_KEY-1][0];', talk)
        # dbg rigidhead switches it from the console (config/debug-commands.txt, tests/aga_console_test.c)
        self.assertIn('\nDIAGNOSTICS|rigidhead|aw_rigidhead|', (ROOT / 'config/debug-commands.txt').read_text(
            encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
