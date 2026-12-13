# SPDX-License-Identifier: GPL-2.0-or-later
"""DBG-FACETRACK-73: dbg facetrack's camera (engine/aga/src/aw_facetrack_rules.c, used by aw_facetrack.c) measured on
the pixels the real alias renderer draws (tests/aga_gallery_view_test.c in its facetrack and rules modes, the NPC
gallery's fixture: the same skeletal person the builder writes, a round head on the head bone with a nose on its front,
+Y, and a point raised above its head on the neck's bone). Measured, against the model's own posed points:
- the front view stands on the head's own forward axis: the head bone's turn from its idle pose, frame by frame, also
  where the head looks away from the body by more than 5 degrees; the camera follows the head, not the body;
- the middle of the head (the mean of its bone's own points) is the exact centre of the view, and every head point is
  drawn inside the framed share of the view (FILL) at the fit distance; the raised point is not framed;
- dist N puts the camera exactly N from the head's middle, never inside the head; a larger or smaller head is framed
  at its own size;
- orbit puts the camera at the given yaw and tilt round the head, head centred and whole;
- a table without the head bone frames the front share of the model along its facing (a creature's head end);
- a thing is framed whole as its box, from the side given; the easing keeps the head's middle at the exact centre in
  every frame and arrives;
- the command's words (any order after the id, dist and distance, ref N, a copy N), the menu's bottom row and the line
  it runs, read back by the same words.
The wiring (the cost while off, the reset, every way out, the catalogue and the pages) is checked in its source.
No game data."""
import math
import os
import re
import shlex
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
import test_gallery_view_native as G  # noqa: E402  (the fixture and the model, not its tests)
from test_rigidhead_native import FRAMES, PARENTS  # noqa: E402

FILL, NEAR, FRONT_SHARE = 0.8, 8.0, 0.3              # aw_facetrack.h AW_FT_FILL, AW_FT_NEAR, AW_FT_FRONT_SHARE
PART_HEAD, PART_FRONT, PART_WHOLE = 0, 1, 2          # AW_FT_PART_*
MENU, TRACK, OFF, STATUS, ORBIT, FRONT = 1, 2, 3, 4, 5, 6   # AW_FT_CMD_*
HALF_W, HALF_H = 160.0, 100.0                        # the 320 x 200 view's half sizes in pixels


def angle(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    c = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def project(r, point):
    """the pixel of POINT by the record's camera (Quake's projection: R_SetupFrame's axes, the alias scale)"""
    forward, right, up = G.vectors(r['angles'])
    d = np.asarray(point, float) - r['cam']
    z = float(d @ forward)
    xc, yc, xs, ys = r['projection']
    return np.array([xc + xs * float(d @ right) / z, yc - ys * float(d @ up) / z])


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class FaceTrackNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.scratch.name)
        cls.exe = G.compile_fixture(cls.dir)
        cls.person = G.build_model(cls.dir, PARENTS)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def run_fixture(self, m, mode, lines):
        path = self.dir / ('plan_%s.txt' % mode)
        path.write_text(''.join(line + '\n' for line in lines))
        run = subprocess.run([str(self.exe), str(m['block']), str(m['table']), str(m['nv']), str(path), mode],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return run.stdout.splitlines()

    def track(self, m, plan):
        """plan: (frame, yaw, scale xyz, fov, accept, distance, orbit, orbit yaw, orbit pitch, nohead); the records"""
        lines = self.run_fixture(m, 'facetrack', ['%d %g %g %g %g %g %d %g %d %g %g %d' % p for p in plan])
        out, at = [], 0
        while at < len(lines):
            head, cam, proj = (line.split() for line in lines[at:at + 3])
            words = dict(zip(head[1::2], head[2::2]))
            rows = np.array([[float(v) for v in line.split()] for line in lines[at + 3:at + 3 + m['nv']]])
            out.append({'frame': int(words['frame']), 'yaw': float(words['yaw']),
                        'scale': np.array([float(v) for v in head[6:9]]), 'asked': float(head[head.index('asked') + 1]),
                        'orbit': int(words['orbit']), 'oyaw': float(words['oyaw']), 'opitch': float(words['opitch']),
                        'part': int(head[head.index('part') + 1]), 'points': int(head[head.index('points') + 1]),
                        'cam': np.array([float(v) for v in cam[1:4]]), 'aim': np.array([float(v) for v in cam[5:8]]),
                        'angles': np.array([float(v) for v in cam[9:12]]), 'dist': float(cam[13]), 'fit': float(cam[15]),
                        'facing': np.array([float(v) for v in cam[17:20]]),
                        'projection': [float(v) for v in proj[1:5]], 'tan': (float(proj[6]), float(proj[7])),
                        'kept': rows[:, 0].astype(bool), 'on_head': rows[:, 1].astype(bool), 'world': rows[:, 2:5],
                        'uv': rows[:, 5:7], 'drawn': rows[:, 7:9]})
            at += 3 + m['nv']
        self.assertEqual(len(out), len(plan))
        return out

    def check_framed(self, r, ids):
        """the framed points' middle is the camera's aim and the view's exact centre; each framed point is drawn inside
        the framed share of the view; the camera at least NEAR in front of the nearest one"""
        pts = r['world'][ids]
        np.testing.assert_allclose(r['aim'], pts.mean(axis=0), atol=2e-3)
        xc, yc = r['projection'][:2]
        np.testing.assert_allclose(project(r, r['aim']), (xc, yc), atol=1e-3)
        np.testing.assert_allclose(r['uv'][ids], [project(r, p) for p in pts], atol=0.05)
        du, dv = np.abs(r['drawn'][ids][:, 0] - xc), np.abs(r['drawn'][ids][:, 1] - yc)
        if r['dist'] >= r['fit'] - 1e-4:     # dist N nearer than the fit shows the head larger than the view
            self.assertLessEqual(float(du.max()), FILL * HALF_W + 1.5)
            self.assertLessEqual(float(dv.max()), FILL * HALF_H + 1.5)
        forward, right, up = G.vectors(r['angles'])
        self.assertGreaterEqual(float(((pts - r['cam']) @ forward).min()), NEAR - 1e-3)
        np.testing.assert_allclose(np.linalg.norm(r['cam'] - r['aim']), r['dist'], atol=1e-3)
        # the fit, worked out here from the points alone, point by point: the nearest camera at which each one is drawn
        # within FILL of the view's half width and half height, at least NEAR from the nearest
        q = pts - r['aim']
        tx, ty = r['tan']
        z = q @ -forward
        front = float(z.max())
        need = max(front + NEAR, float((z + np.abs(q @ right) / (FILL * tx)).max()),
                   float((z + np.abs(q @ up) / (FILL * ty)).max()))
        self.assertAlmostEqual(r['fit'], need, delta=2e-3 * need)
        spans = max(float(du.max()) / HALF_W, float(dv.max()) / HALF_H)
        r['near_bound'] = need - (front + NEAR) < 1e-3       # the near limit, not the view, holds the camera back
        return spans

    def head_facing(self, m, r):
        """the head's facing by the model's own posed points: its middle to the nose on its front (the round head's
        points without its two noses: their mean is the middle within a hundredth of a unit)"""
        sphere = [i for i in m['head'] if i != m['nose']][:-1]
        return r['world'][m['nose']] - r['world'][sphere].mean(axis=0)

    def test_the_front_view_stands_on_the_heads_own_axis_and_frames_the_whole_head_at_the_centre(self):
        m = self.person
        plan = [(f, yaw, 1, 1, sz, fov, accept, 0, 0, 0, 0, 0)
                for f in range(FRAMES) for yaw in (270, 30) for sz in (1, 1.3) for fov in (90, 20) for accept in (0, 3)
                if accept == 0 or (fov == 90 and sz == 1)]
        records = self.track(m, plan)
        away, near_bound = 0.0, 0
        print('DBG-FACETRACK-73 front view (320 x 200, measured on the drawn pixels):')
        for r in records:
            self.assertEqual((r['part'], r['points']), (PART_HEAD, len(m['head'])))
            ids = np.flatnonzero(r['kept'])
            self.assertEqual(sorted(ids.tolist()), sorted(m['head']))
            self.assertNotIn(m['hand'], ids.tolist())
            self.assertNotIn(m['shared'], ids.tolist())
            fill = self.check_framed(r, ids)
            np.testing.assert_allclose(r['dist'], r['fit'], atol=1e-4)
            if not r['near_bound']:
                self.assertAlmostEqual(fill, FILL, delta=0.02)   # as near as lets the head fit: it fills the share
            near_bound += r['near_bound']
            # on the head's own forward axis: the camera where the face looks, whatever the body does
            want = self.head_facing(m, r)
            self.assertLess(angle(r['facing'], want), 2.0, (r['frame'], r['yaw']))
            self.assertLess(angle(r['cam'] - r['aim'], r['facing']), 0.05)
            body = np.array([math.cos(math.radians(r['yaw'] + 90)), math.sin(math.radians(r['yaw'] + 90)), 0.0])
            away = max(away, angle(want, body))
            if angle(want, body) > 5:
                self.assertGreater(angle(r['cam'] - r['aim'], body), angle(want, body) - 2.0)
            print('  frame %d yaw %3.0f height x%.1f fov %2.0f: head %4.1f deg from the body, camera %.2f deg from the '
                  'head axis, dist %.2f%s, head spans %.0f%%' % (
                      r['frame'], r['yaw'], r['scale'][2], 2 * math.degrees(math.atan(r['tan'][0])), angle(want, body),
                      angle(r['cam'] - r['aim'], want), r['dist'], ' (near limit)' if r['near_bound'] else '',
                      100 * fill))
        self.assertGreater(away, 5.0)           # the head did turn away from the body in some frames
        self.assertLess(near_bound, len(records))   # and the view, not only the near limit, set some distances

    def test_dist_sets_the_distance_and_never_puts_the_camera_inside_the_head(self):
        m = self.person
        records = self.track(m, [(3, 270, 1, 1, 1, 20, 0, d, 0, 0, 0, 0) for d in (0, 80, 30, 2)] +
                             [(3, 270, k, k, k, 20, 0, 0, 0, 0, 0, 0) for k in (2, 0.5)])
        fit, far, mid, close, big, small = records
        for r in records:
            self.check_framed(r, np.flatnonzero(r['kept']))
        self.assertAlmostEqual(far['dist'], 80.0, places=3)
        self.assertAlmostEqual(mid['dist'], 30.0, places=3)
        self.assertAlmostEqual(far['fit'], fit['fit'], places=3)
        # 2 units would be inside the head: the camera stops NEAR in front of its nearest point
        back = (close['cam'] - close['aim']) / close['dist']
        front = float(((close['world'][close['kept']] - close['aim']) @ back).max())
        self.assertAlmostEqual(close['dist'], front + NEAR, places=3)
        # a head twice as large is framed twice as far, one half as large about half as far (never nearer than NEAR)
        self.assertAlmostEqual(big['fit'] / fit['fit'], 2.0, delta=0.05)
        self.assertLess(small['fit'], 0.75 * fit['fit'])
        print('DBG-FACETRACK-73 distances: fit %.2f, dist 80 %.2f, dist 30 %.2f, dist 2 -> %.2f; head x2 %.2f, x0.5 %.2f'
              % (fit['dist'], far['dist'], mid['dist'], close['dist'], big['dist'], small['dist']))

    def test_orbit_puts_the_camera_at_the_given_yaw_and_tilt_round_the_head(self):
        m = self.person
        plan = [(4, 270, 1, 1, 1, 90, 0, d, 1, oyaw, opitch, 0) for oyaw in (0, 90, 225, 359) for opitch in (0, 20, -30)
                for d in (0, 60)]
        plan.append((4, 270, 1, 1, 1, 90, 0, 0, 0, 0, 0, 0))     # the same frame in front: the switch back
        records = self.track(m, plan)
        for r in records[:-1]:
            ids = np.flatnonzero(r['kept'])
            self.assertEqual(sorted(ids.tolist()), sorted(m['head']))
            self.check_framed(r, ids)
            forward, _, _ = G.vectors((r['opitch'], r['oyaw'], 0))
            self.assertLess(angle(r['cam'] - r['aim'], -forward), 0.01, (r['oyaw'], r['opitch']))
            self.assertAlmostEqual(r['dist'], r['asked'] or r['fit'], places=3)
        front = records[-1]
        self.assertLess(angle(front['cam'] - front['aim'], self.head_facing(m, front)), 2.0)
        # the head's middle is the same whichever side the camera stands
        for r in records:
            np.testing.assert_allclose(r['aim'], front['aim'], atol=1e-3)

    def test_a_table_without_the_head_bone_frames_the_front_of_its_head_end(self):
        other = list(PARENTS)
        other[5] = 2                    # a creature's table: not the humanoid stick, no head bone
        records = []
        for snout in (True, False):
            m = G.build_model(self.dir, other, snout=snout)
            records += [(snout, m, r) for r in self.track(m, [(f, yaw, 1, 1, 1, 20, 0, 0, 0, 0, 0, 1)
                                                            for f in (0, 5) for yaw in (270, 30)])]
        for snout, m, r in records:
            if not snout:
                # a person's shape: fewer than four points in its front share, so the whole model is framed
                self.assertEqual((r['part'], r['points']), (PART_WHOLE, m['nv']))
                self.assertTrue(r['kept'].all())
                self.check_framed(r, np.arange(m['nv']))
                continue
            self.assertEqual(r['part'], PART_FRONT)
            self.assertFalse(r['on_head'].any())
            body = np.array([math.cos(math.radians(r['yaw'] + 90)), math.sin(math.radians(r['yaw'] + 90)), 0.0])
            self.assertLess(angle(r['facing'], body), 0.05)
            along = r['world'] @ body
            cut = along.max() - FRONT_SHARE * (along.max() - along.min())
            want = np.flatnonzero(along >= cut - 1e-4)
            self.assertEqual(sorted(np.flatnonzero(r['kept']).tolist()), sorted(want.tolist()))
            self.assertEqual(r['points'], len(want))
            self.assertLess(len(want), m['nv'])
            self.check_framed(r, want)
            self.assertLess(angle(r['cam'] - r['aim'], body), 0.05)

    def rules(self, lines):
        return self.run_fixture(self.person, 'rules', lines)

    def camera(self, line):
        w = line.split()
        return {'cam': np.array([float(v) for v in w[w.index('cam') + 1:w.index('cam') + 4]]),
                'aim': np.array([float(v) for v in w[w.index('aim') + 1:w.index('aim') + 4]]),
                'angles': np.array([float(v) for v in w[w.index('angles') + 1:w.index('angles') + 4]]),
                'dist': float(w[w.index('dist') + 1]), 'fit': float(w[w.index('fit') + 1]),
                'uv': np.array([float(v) for v in w[w.index('uv') + 1:w.index('uv') + 3]])}

    def test_a_thing_is_framed_whole_as_its_box_from_the_side_given(self):
        for yaw, pitch, dist in ((30, 15, 0), (200, -10, 0), (30, 15, 120)):
            out = self.rules(['box 100 -50 20 6 3 %g %g 90 %g' % (yaw, pitch, dist)])
            self.assertEqual(out[0].split()[:3], ['box', 'points', '8'])
            centre, corners = self.camera(out[1]), [self.camera(line) for line in out[2:10]]
            xc, yc = 320 * 0.5 - 0.5, 200 * 0.5 - 0.5          # XCENTERING, YCENTERING
            np.testing.assert_allclose(centre['uv'], (xc, yc), atol=1e-3)
            np.testing.assert_allclose(centre['aim'], (100, -50, 20), atol=1e-4)
            forward, _, _ = G.vectors((pitch, yaw, 0))
            self.assertLess(angle(centre['cam'] - centre['aim'], -forward), 0.01)
            for c in corners:
                self.assertLessEqual(abs(c['uv'][0] - xc), FILL * HALF_W + 1e-3)
                self.assertLessEqual(abs(c['uv'][1] - yc), FILL * HALF_H + 1e-3)
            spans = max(max(abs(c['uv'][0] - xc) / HALF_W, abs(c['uv'][1] - yc) / HALF_H) for c in corners)
            print('DBG-FACETRACK-73 a box seen from yaw %g tilt %g: dist %.2f, its corners span %.0f%% of the view'
                  % (yaw, pitch, centre['dist'], 100 * spans))
            if dist:
                self.assertAlmostEqual(centre['dist'], dist, places=3)
                continue
            # as near as lets it fit, worked out here corner by corner (the view's share, or NEAR before the nearest)
            _, right, up = G.vectors(centre['angles'])
            q = np.array([[100 + sx * 6, -50 + sy * 6, 20 + sz * 3] for sz in (-1, 1) for sy in (-1, 1)
                          for sx in (-1, 1)]) - centre['aim']
            z = q @ -forward
            tan = math.tan(math.radians(45)), math.tan(math.radians(45)) / 1.6
            need = max(float(z.max()) + NEAR, float((z + np.abs(q @ right) / (FILL * tan[0])).max()),
                       float((z + np.abs(q @ up) / (FILL * tan[1])).max()))
            self.assertAlmostEqual(centre['dist'], need, delta=1e-3 * need)
            if need > float(z.max()) + NEAR + 1e-3:
                self.assertAlmostEqual(spans, FILL, delta=0.005)

    def test_the_easing_keeps_the_middle_at_the_exact_centre_and_arrives(self):
        out = self.rules(['ease 0 0 50 270 0 40  30 -20 60 300 10 70  0.0333333 8 40 90'])
        steps = [self.camera(line) for line in out]
        self.assertEqual(len(steps), 41)
        xc, yc = 320 * 0.5 - 0.5, 200 * 0.5 - 0.5
        np.testing.assert_allclose(steps[0]['aim'], (0, 0, 50), atol=1e-4)     # the first frame: there at once
        self.assertAlmostEqual(steps[0]['dist'], 40, places=4)
        for s in steps:
            np.testing.assert_allclose(s['uv'], (xc, yc), atol=1e-3)            # the middle at the centre, every frame
        dists = [s['dist'] for s in steps]
        self.assertTrue(all(40 - 1e-4 <= a <= b <= 70 + 1e-4 for a, b in zip(dists, dists[1:])))
        end = steps[-1]
        np.testing.assert_allclose(end['aim'], (30, -20, 60), atol=0.05)
        self.assertAlmostEqual(end['dist'], 70, delta=0.05)
        forward, _, _ = G.vectors((10, 300, 0))
        self.assertLess(angle(end['cam'] - end['aim'], -forward), 0.5)
        # it moves toward the new camera every frame, never past it
        d = [float(np.linalg.norm(s['aim'] - (30, -20, 60))) for s in steps[1:]]
        self.assertTrue(all(b < a for a, b in zip(d, d[1:])))

    def args(self, *words):
        line = self.rules(['args ' + ' '.join('"%s"' % w if ' ' in w else w for w in words)])[0]
        if line == 'args bad':
            return None
        w = line.split(' ', 13)
        return {'command': int(w[1]), 'ref': int(w[3]), 'copy': int(w[5]), 'orbit': int(w[7]), 'dist': float(w[9]),
                'fov': float(w[11]), 'id': w[13] if len(w) > 13 else ''}

    def test_the_words_any_order_after_the_id(self):
        self.assertEqual(self.args()['command'], MENU)
        for word, command in (('off', OFF), ('status', STATUS), ('orbit', ORBIT), ('front', FRONT), ('OFF', OFF)):
            self.assertEqual(self.args(word)['command'], command, word)
        plain = self.args('dralsea', 'arethi')
        self.assertEqual((plain['command'], plain['id'], plain['orbit'], plain['dist'], plain['copy']),
                         (TRACK, 'dralsea arethi', 0, 0.0, 0))
        self.assertEqual(self.args('dralsea arethi')['id'], 'dralsea arethi')           # one quoted word
        self.assertEqual(self.args('dralsea', 'arethi', 'dist', '80')['dist'], 80.0)
        self.assertEqual(self.args('dralsea', 'arethi', 'orbit')['orbit'], 1)
        for words in (('dralsea', 'arethi', 'orbit', 'dist', '80'), ('dralsea', 'arethi', 'dist', '80', 'orbit'),
                      ('dralsea', 'arethi', 'distance', '80', 'orbit'), ('dralsea', 'arethi', 'Orbit', 'DIST', '80')):
            a = self.args(*words)
            self.assertEqual((a['command'], a['id'], a['orbit'], a['dist']), (TRACK, 'dralsea arethi', 1, 80.0), words)
        self.assertEqual(self.args('dralsea', 'arethi', 'fov', '70')['fov'], 70.0)
        copy = self.args('ring_keley', '2', 'orbit')
        self.assertEqual((copy['id'], copy['copy'], copy['orbit']), ('ring_keley', 2, 1))
        ref = self.args('ref', '123456', 'orbit', 'dist', '50')
        self.assertEqual((ref['command'], ref['ref'], ref['id'], ref['orbit'], ref['dist']), (TRACK, 123456, '', 1, 50.0))
        for words in (('dist', '80'), ('dralsea', 'dist'), ('dralsea', 'dist', 'x'), ('dralsea', 'dist', '0'),
                      ('dralsea', 'dist', '2000'), ('dralsea', 'orbit', 'arethi'), ('ref', 'x'), ('ref', '12', 'name'),
                      ('5',), ('dralsea', 'fov', '200'), ('dralsea', '2', '3')):
            self.assertIsNone(self.args(*words), words)

    def test_the_menu_row_runs_the_typed_command_and_defaults_to_the_fit_front_view(self):
        steps = {int(w.split()[1]): w.split(None, 5) for w in self.rules(['dist'])}
        self.assertEqual([(float(steps[i][2]), steps[i][5]) for i in range(4)],
                         [(0.0, 'Fit head'), (40.0, 'Close'), (96.0, 'Medium'), (200.0, 'Far')])
        self.assertEqual((int(steps[0][3]), int(steps[3][4])), (0, 3))        # held within the steps
        self.assertEqual((int(steps[1][3]), int(steps[1][4])), (0, 2))
        lines = self.rules(['menu fargoth 1 0 0', 'menu fargoth 3 1 2', 'menu ring_keley 1 0 3', 'menu a;b 1 0 0'])
        texts = ['aw_facetrack "fargoth"',                                     # the defaults: the front, the fit
                 'aw_facetrack "fargoth" 1 orbit dist 96', 'aw_facetrack "ring_keley" dist 200']
        for line, text in zip(lines, texts):
            self.assertEqual(line, 'menu %d %s' % (len(text) + 1, text))       # the length with its line end
        self.assertEqual(lines[3], 'menu -1')                                  # a word that would end the command
        # read back by the same words: the state the menu showed
        back = self.args(*shlex.split(lines[1].split(' ', 2)[2])[1:])
        self.assertEqual((back['id'], back['copy'], back['orbit'], back['dist']), ('fargoth', 1, 1, 96.0))
        back = self.args(*shlex.split(lines[0].split(' ', 2)[2])[1:])
        self.assertEqual((back['orbit'], back['dist']), (0, 0.0))


class FaceTrackSourceTests(unittest.TestCase):
    """the wiring, in the engine's own source"""

    @classmethod
    def setUpClass(cls):
        cls.track = (SOURCE / 'aw_facetrack.c').read_text(encoding='utf-8')

    def body(self, signature):
        text = self.track[self.track.index(signature):]
        return text[:text.index('\n}\n')]

    def test_off_it_costs_one_flag_test_a_frame_and_a_key(self):
        screen = (SOURCE / 'screen.c').read_text(encoding='latin-1')
        self.assertIn('if (aw_facetrack_on)\n            AW_FaceTrackFrame ();', screen)
        keys = (SOURCE / 'keys.c').read_text(encoding='latin-1')
        hook = 'if (aw_facetrack_on && down && key_dest == key_game && AW_FaceTrackKey (key, keydown[K_CTRL])) return;'
        self.assertIn(hook, keys)
        self.assertLess(keys.index(hook), keys.index('AW_PhotoKey(key)'))     # before photo mode's Ctrl keys
        self.assertEqual(len(re.findall(r'AW_FaceTrack\w+ \(', screen + keys)), 2)
        makefile = (SOURCE.parent / 'Makefile').read_text(encoding='utf-8')
        self.assertIn('aw_gallery_view.c aw_facetrack_rules.c aw_facetrack.c', makefile)
        self.assertIn('AW_FaceTrackInit();', (SOURCE / 'aw_debug.c').read_text(encoding='latin-1'))
        # the bones are held only while it runs, and given back at its end
        self.assertIn('AW_TryMalloc(sizeof(float)*12*AW_SKEL_MAX_BONES)', self.track)
        self.assertIn('if(bones){free(bones);bones=NULL;}', self.body('static void idle(void)'))
        self.assertIn('aw_facetrack_on=0;', self.body('static void idle(void)'))

    def test_it_ends_with_a_new_game_and_a_load_and_its_reset_is_registered(self):
        init = self.body('void AW_FaceTrackInit(void)')
        self.assertIn('AW_ResetRegister("dbg facetrack",facetrack_reset,facetrack_digest);', init)
        self.assertIn('Cvar_RegisterVariable(&hint_cvar);', init)
        self.assertIn('Cmd_AddCommand("aw_facetrack",facetrack_command);', init)
        # the load hook chained, never replaced (dbg vanish and the gym hold it too)
        self.assertIn('load_before=aw_save_load_started;aw_save_load_started=load_started;', init)
        self.assertIn('if(load_before)load_before();', self.body('static void load_started(void)'))
        self.assertIn('idle();', self.body('static void facetrack_reset(int new_game)'))

    def test_every_way_out_puts_the_player_back(self):
        ends = re.findall(r'end_track\(("[^"]*"|\w+),(\d)\)', self.track)
        self.assertGreater(len(ends), 10)
        without = sorted({w for w, back in ends if back == '0'})
        self.assertEqual(without, ['"a saved game loads"', '"the game ended"'])   # they place the player themselves
        key = self.body('int AW_FaceTrackKey(int key,int control)')
        for word in ('end_track("Ctrl+X",1)', 'end_track("Esc",1)', 'end_track("the right button",1)'):
            self.assertIn(word, key)
        frame = self.body('static void track_frame(void)')
        for word in ('"the map changed under it",1', '"the target is gone (unloaded)",1', '"the target died",1',
                     'end_track("the target is not drawn (outside the scene\'s view)",1)',
                     '"its camera was ended by another camera command",1'):
            self.assertIn(word, frame)
        self.assertIn('end_track("dbg facetrack off",1)', self.body('static void facetrack_command(void)'))
        end = self.body('static void end_track(const char *why,int back)')
        # the same map: at once, exactly; another (an interior left for the land, or the other way): dbg recall's
        # route to the place recorded at the start, then exactly on arrival
        self.assertIn('put_back(p);say_back();idle();return;', end)
        self.assertIn('AW_SceneDebugRecall(ft.start.mark.global?ft.start.mark.ground:NULL,ft.start.mark.map,', end)
        back = self.body('static void return_frame(void)')
        self.assertIn('if(!strcmp(sv.name,ft.start.map)){put_back(p);say_back();}', back)
        start = self.body('static void record_start(edict_t *p)')
        for word in ('cl.viewangles', 'movetype', 'flags', 'noclip_anglehack', 'AW_VanishOn()', 'AW_PhotoModeActive()',
                     'sv.name', 'AW_DbgMarkPlace(p,&ft.start.mark)'):
            self.assertIn(word, start)
        put = self.body('static void put_back(edict_t *p)')
        self.assertIn('VectorCopy(ft.start.view,cl.viewangles)', put)
        self.assertIn('restore_switches(p);', put)

    def test_the_world_runs_on_untouched(self):
        # the player is dbg vanish's ghost (no one sees, greets, chases or reports him: aw_vanish.c and its readers)
        self.assertIn('AW_VanishSet(1);', self.body('static void start(const aw_ft_args_t *a)'))
        # no actor's state, no time, no pause: the only entity it writes is the player's
        writes = re.findall(r'\b(\w+)->v\.\w+\s*=(?!=)', self.track)
        self.assertEqual(sorted(set(writes)), ['p'])
        for word in ('sv.paused', 'cl.paused=', 'host_frametime', 'timescale', 'ED_Alloc', 'SV_StartSound'):
            self.assertNotIn(word, self.track.replace('!cl.paused', ''), word)
        vanish = (SOURCE / 'aw_vanish.c').read_text(encoding='utf-8')
        self.assertIn('int AW_VanishSet(int on)', vanish)

    def test_it_reuses_the_existing_tools(self):
        for word in ('AW_GalleryDrawnPose(', 'AW_FaceTrackMeasure(', 'AW_TpIdsFind(', 'AW_TpIdsPlace(', 'AW_TpLiveBeing(',
                     'AW_TpNameToId(', 'AW_TpIdMeasure(', 'AW_CamRefEdict(', 'AW_CamOrbitStep(', 'AW_ViewFixedStart(',
                     'AW_PhotoModeSetCamera(', 'AW_SceneTpHold("aw_facetrack")', 'aw_tp_id', 'AW_ListBoxOpen('):
            self.assertIn(word, self.track, word)
        gallery = (SOURCE / 'aw_gallery.c').read_text(encoding='utf-8')
        self.assertIn('int AW_GalleryDrawnPose(', gallery)

    def test_the_command_is_catalogued_and_documented(self):
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        row = next(ln for ln in catalogue.splitlines() if '|facetrack|aw_facetrack|' in ln)
        self.assertIn('ID [orbit] [dist N]', row)
        page = (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('dbg facetrack', page)
        marks = (ROOT / 'docs/CAMERA_MARKS.md').read_text(encoding='utf-8')
        self.assertIn('## Face tracking', marks)
        section = marks[marks.index('## Face tracking'):]
        for word in ('dbg facetrack dralsea arethi', 'Ctrl+X', 'aw_facetrack_hint 0', 'dist 80', 'orbit',
                     'not paused', 'vanish'):
            self.assertIn(word, section, word)
        keymaps = (ROOT / 'docs/KEYMAPS.md').read_text(encoding='utf-8')
        self.assertIn('dbg facetrack', keymaps)
        cost = (ROOT / 'docs/performance/DEBUG_COST.md').read_text(encoding='utf-8')
        self.assertIn('dbg facetrack', cost)
        self.assertIn('Ctrl+X: leave face tracking', self.track)
        self.assertIn('"aw_facetrack_hint","1"', self.track)


if __name__ == '__main__':
    unittest.main()
