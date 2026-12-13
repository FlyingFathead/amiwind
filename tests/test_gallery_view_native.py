# SPDX-License-Identifier: GPL-2.0-or-later
"""NPC-FACE-GALLERY-RANKED-73: the NPC gallery's views for stills (engine/aga/src/aw_gallery_view.c, aw_gallery.c
dbg npcgallery view body|face|left|right) through the real alias renderer (tests/aga_gallery_view_test.c: r_alias.c's
R_AliasEntityBones and R_AliasDrawModel on both of its point paths). A model written by the builder (tools/
skeletal_actor.py) on a table of the humanoid stick's 29 bones, moved through its frames: a round head on the head bone
with a nose on the side the character faces (its local +Y), a vertex shared with the neck, a body, and a point on the
neck's bone raised above the head (where a raised hand or a hat would be). MEASURED on what the renderer draws (the pixel of each vertex after the encoding and the pose), against
the view's own arithmetic and record numbers:
- a model point projects, by the record's numbers, to the pixel the renderer draws it at (the rigid head's points to
  the pixel, the grid's within its step), and the ray back from that pixel passes through the point;
- the part framed is the head bone's own vertices (never the whole box: the raised point is not in it), posed as drawn,
  and follows the model's height (a model drawn 1.3 times taller is framed at its own head);
- the face view looks at the character's front, left and right from 90 degrees round on its left and its right side,
  whatever its yaw; the head fills most of the frame, the body view the whole model;
- a table without the humanoid head bone (a creature's) frames the top quarter of the model.
No game data."""
import math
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
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import skeletal_actor as S  # noqa: E402
from test_rigidhead_native import FRAMES, HEAD, NECK, PARENTS, person, stick_table  # noqa: E402

BODY, FACE, LEFT, RIGHT = 1, 2, 3, 4                    # aw_gallery_view.h AW_GVIEW_*
FILL, NEAR = 0.8, 8.0                                   # AW_GVIEW_FILL, AW_GVIEW_NEAR
TOP_SHARE = 0.25                                        # AW_GVIEW_TOP_SHARE
WIDTH, HEIGHT = 320, 200


def vectors(angles):
    """Quake's AngleVectors (mathlib.c): forward, right, up of (pitch, yaw, roll) in degrees"""
    p, y, r = (math.radians(a) for a in angles)
    sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    forward = np.array([cp * cy, cp * sy, -sp])
    right = np.array([-sr * sp * cy + cr * sy, -sr * sp * sy - cr * cy, -sr * cp])
    up = np.array([cr * sp * cy + sr * sy, cr * sp * sy - sr * cy, cr * cp])
    return forward, right, up


def ray(record, u, v):
    """The ray of pixel (u, v) of the still, from the record's numbers alone (docs/CHARACTER_MODEL_GALLERY.md
    "Views for stills"): the camera, the direction"""
    forward, right, up = vectors(record['angles'])
    xc, yc, xs, ys = record['projection']
    direction = forward + (u - xc) / xs * right - (v - yc) / ys * up
    return record['cam'], direction / np.linalg.norm(direction)


def off_ray(point, origin, direction):
    d = point - origin
    return float(np.linalg.norm(d - np.dot(d, direction) * direction))


def compile_fixture(directory):
    """the fixture (tests/aga_gallery_view_test.c) on the real renderer, the gallery's views and dbg facetrack's rules
    (aw_facetrack_rules.c, DBG-FACETRACK-73: tests/test_facetrack_native.py drives its facetrack and rules modes)"""
    exe = directory / 'galleryview'
    compiled = subprocess.run(['cc', '-std=gnu89', '-O1', '-fsanitize=undefined,float-cast-overflow',
                               '-fno-sanitize=alignment', '-fno-sanitize-recover=all', '-ffunction-sections',
                               '-fdata-sections', '-Wl,--gc-sections', '-I' + str(SOURCE),
                               str(ROOT / 'tests/aga_gallery_view_test.c'),
                               *(str(SOURCE / n) for n in ('r_alias.c', 'aw_skel.c', 'r_aclip.c', 'mathlib.c',
                                                           'aw_gallery_view.c', 'aw_facetrack_rules.c')),
                               '-lm', '-o', str(exe)], capture_output=True, text=True)
    assert compiled.returncode == 0, compiled.stdout + compiled.stderr
    return exe


def build_model(directory, parents, snout=False):
    """the person of tests/test_rigidhead_native.py with a nose on its front (+Y) and a point raised above its head
    on the neck's bone (a raised hand, a hat: the top of the whole model, not of the head), written into DIRECTORY: the
    paths, the vertex count, the ids of the nose, the raised point and the shared vertex, and the grid's step.
    SNOUT: six points more on the head's bone, 30 to 32 units ahead of the head (+Y), a creature's head end ahead
    of its body (DBG-FACETRACK-73)"""
    table, world = stick_table(parents)
    bind = world[0]
    vertices, weights, head, shared = person(world)
    centre = bind[HEAD][3, :3] + np.array([1.0, 0.0, 3.0])
    nose, hand = len(vertices), len(vertices) + 1
    vertices = np.vstack((vertices, [centre + (0, 3.6, 0)], [centre + (0, 0, 16.0)]))
    weights[HEAD][0].append(nose)
    weights[HEAD][1].append(1.0)
    if snout:
        tip = [centre + (x, y, z) for x, y, z in ((1, 30, 1), (-1, 30, 1), (1, 30, -1), (-1, 30, -1), (0, 32, 0),
                                                  (0, 31, 0.5))]
        weights[HEAD][0].extend(range(len(vertices), len(vertices) + len(tip)))
        weights[HEAD][1].extend([1.0] * len(tip))
        vertices = np.vstack((vertices, tip))
    weights[NECK][0].append(hand)
    weights[NECK][1].append(1.0)
    inverse = {b: np.linalg.inv(bind[b]) for b in range(len(parents))}
    bone, second, weight, rest, rest2 = S.bind_skinned(vertices, weights, inverse)
    blob, rest_scale = S.write_verts(bone, second, weight, rest, rest2)
    stored = np.clip(np.round(rest / rest_scale), -32767, 32767) * rest_scale
    stored2 = np.clip(np.round(rest2 / rest_scale), -32767, 32767) * rest_scale
    weight_byte = np.where(second >= 0, np.round(weight * 255) / 255, 0.0)
    posed = np.array([S.skin(stored, bone, second, weight_byte, world[f], stored2) for f in range(FRAMES)])
    lo, hi = posed.reshape(-1, 3).min(axis=0) - 0.5, posed.reshape(-1, 3).max(axis=0) + 0.5
    step = (hi - lo) / 255
    block = S.write_block('progs/humanoid.awsk', blob, rest_scale, len(vertices), FRAMES, lo, step)
    tag = 'p%d' % len(parents) + ('' if parents[5] == PARENTS[5] else 'x') + ('s' if snout else '')
    (directory / (tag + '.awsk')).write_bytes(table)
    (directory / (tag + '.block')).write_bytes(block)
    return {'table': directory / (tag + '.awsk'), 'block': directory / (tag + '.block'), 'nv': len(vertices),
            'nose': nose, 'hand': hand, 'shared': shared, 'head': head + [nose], 'step': step}


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class GalleryViewNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.scratch.name)
        cls.exe = compile_fixture(cls.dir)

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    def model(self, parents):
        return build_model(self.dir, parents)

    def draw(self, m, plan):
        """the fixture's records, one per plan line: the view's numbers and, per vertex, (head?, world point, its
        projection by the record's numbers, the pixel drawn)"""
        path = self.dir / 'plan.txt'
        path.write_text(''.join('%d %d %g %g %g %g %g %d %d\n' % line for line in plan))
        run = subprocess.run([str(self.exe), str(m['block']), str(m['table']), str(m['nv']), str(path)],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        lines, out = run.stdout.splitlines(), []
        for at in range(0, len(lines), m['nv'] + 3):
            head, box, proj = (line.split() for line in lines[at:at + 3])
            rows = np.array([[float(v) for v in line.split()] for line in lines[at + 3:at + 3 + m['nv']]])
            words = dict(zip(head[0::2], head[1::2]))
            out.append({'view': int(words['view']), 'frame': int(words['frame']), 'yaw': float(words['yaw']),
                        'scale': np.array([float(v) for v in head[7:10]]), 'accept': int(words['accept']),
                        'rigid': int(words['rigid']), 'head': int(words['head']), 'part': int(words['part']),
                        'points': int(words['points']),
                        'box': np.array([float(v) for v in box[1:7]]), 'aim': np.array([float(v) for v in box[8:11]]),
                        'cam': np.array([float(v) for v in box[12:15]]),
                        'angles': np.array([float(v) for v in box[16:19]]), 'dist': float(box[20]),
                        'projection': [float(v) for v in proj[1:5]], 'tan': (float(proj[6]) / 2, float(proj[8]) / 2),
                        'origin': np.array([float(v) for v in proj[10:13]]),
                        'is_head': rows[:, 0].astype(bool), 'world': rows[:, 1:4], 'uv': rows[:, 4:6],
                        'drawn': rows[:, 6:8].astype(int)})
        self.assertEqual(len(out), len(plan))
        return out

    def local(self, record, point):
        """a world point in the actor's posed units (its x right, y front, z up), undoing its yaw and scale"""
        y = math.radians(record['yaw'])
        forward, right = np.array([math.cos(y), math.sin(y), 0.0]), np.array([math.sin(y), -math.cos(y), 0.0])
        rel = np.asarray(point) - record['origin']
        return np.array([rel @ forward, -(rel @ right), rel[2]]) / record['scale']

    def check_pixels(self, r, step):
        """each vertex drawn where the record's numbers put it; the pixel's ray back through the point"""
        forward, _, _ = vectors(r['angles'])
        xc, yc, xs, ys = r['projection']
        inside = 0
        for i in range(len(r['world'])):
            w, uv, drawn = r['world'][i], r['uv'][i], r['drawn'][i]
            z = float((w - r['cam']) @ forward)
            self.assertGreater(z, NEAR - 1e-3)
            # how much a move of the point turns into a move on the screen grows with its angle off the view's axis
            slant = 1 + abs(uv[0] - xc) / xs + abs(uv[1] - yc) / ys
            if r['is_head'][i] and r['rigid']:
                # the rigid head's points are drawn from the bones in floats: the drawn pixel is the projection's,
                # truncated (r_alias.c R_AliasProjectFinalVert), within one pixel on the fixed-point path
                self.assertLessEqual(float(np.max(np.abs(drawn - np.floor(uv)))), 1.0, (r['view'], i, uv, drawn))
                tol = 1.0
            else:
                # from the pose grid: within half a step of the grid, scaled and projected, and one pixel
                tol = 0.5 * float(np.linalg.norm(step * r['scale'])) * xs / z * slant + 1.0
                self.assertLessEqual(float(np.max(np.abs(drawn - uv))), tol, (r['view'], i, uv, drawn, tol))
            # the ray of the point's projection passes through it
            origin, direction = ray(r, *uv)
            self.assertLess(off_ray(w, origin, direction), 1e-3 * max(1.0, z), (r['view'], i))
            # a pixel of the still: its ray (through its middle) passes within that pixel's error at the point's depth
            if 0 <= drawn[0] < WIDTH and 0 <= drawn[1] < HEIGHT:
                inside += 1
                origin, direction = ray(r, drawn[0] + 0.5, drawn[1] + 0.5)
                self.assertLess(off_ray(w, origin, direction), (tol + 0.75) * slant * z / xs + 1e-3, (r['view'], i))
        self.assertGreater(inside, 0)

    def check_frame(self, r, ids, low=0.55):
        """the points IDS inside the still, round its middle, the larger of their spans filling most of the frame"""
        drawn = r['drawn'][ids]
        self.assertTrue(np.all(drawn[:, 0] >= 0) and np.all(drawn[:, 0] < WIDTH), drawn)
        self.assertTrue(np.all(drawn[:, 1] >= 0) and np.all(drawn[:, 1] < HEIGHT), drawn)
        span = max((drawn[:, 0].max() - drawn[:, 0].min()) / WIDTH, (drawn[:, 1].max() - drawn[:, 1].min()) / HEIGHT)
        self.assertGreaterEqual(span, low, (r['view'], span))
        self.assertLessEqual(span, FILL + 2.0 / HEIGHT, (r['view'], span))
        middle = (drawn.max(axis=0) + drawn.min(axis=0)) / 2
        self.assertLess(abs(middle[0] - (WIDTH - 1) / 2), 0.12 * WIDTH, (r['view'], middle))
        self.assertLess(abs(middle[1] - (HEIGHT - 1) / 2), 0.12 * HEIGHT, (r['view'], middle))

    def check_camera(self, r):
        """the camera aims at the box's middle, level, from the fit's distance"""
        box = r['box']
        np.testing.assert_allclose(r['aim'], (box[:3] + box[3:]) / 2, atol=1e-4)
        forward, right, up = vectors(r['angles'])
        self.assertAlmostEqual(r['angles'][0], 0.0, places=4)
        np.testing.assert_allclose(r['cam'], r['aim'] - r['dist'] * forward, atol=1e-3)
        tx, ty = r['tan']
        need = 0.0
        for c in range(8):
            corner = np.array([box[3 + k] if (c >> k) & 1 else box[k] for k in range(3)]) - r['aim']
            x, y, z = corner @ right, corner @ up, corner @ forward
            need = max(need, abs(x) / (FILL * tx) - z, abs(y) / (FILL * ty) - z, NEAR - z)
        self.assertAlmostEqual(r['dist'], need, places=3)

    def test_views_frame_the_head_and_the_body_and_a_pixel_maps_back_to_the_model(self):
        m = self.model(PARENTS)
        plan = [(view, frame, 270, 1, 1, 1, 40 if view == BODY else 20, accept, 1)
                for view in (BODY, FACE, LEFT, RIGHT) for frame in (0, 5) for accept in (0, 3)]
        plan += [(view, 3, 30, 1, 1, 1, 20, 0, 1) for view in (FACE, LEFT, RIGHT)]      # another yaw
        plan += [(FACE, 3, 270, 1, 1, 1.3, 20, 0, 1), (FACE, 3, 270, 1, 1, 1, 20, 0, 1)]  # 1.3 times taller
        plan += [(FACE, 5, 270, 1, 1, 1, 12, 0, 0), (BODY, 5, 270, 1, 1, 1, 40, 3, 0)]    # the grid's head; fov 12
        records = self.draw(m, plan)
        head_ids = m['head']
        everything = list(range(m['nv']))
        print('NPC-FACE-GALLERY-RANKED-73 views (320 x 200, measured on the drawn pixels):')
        for r in records:
            self.assertEqual(r['head'], HEAD)
            self.check_camera(r)
            self.check_pixels(r, m['step'])
            heads = np.flatnonzero(r['is_head'])
            # the head part: bone 4's own vertices, the nose included, the vertex shared with the neck not
            self.assertEqual(sorted(heads.tolist()), sorted(head_ids))
            self.assertNotIn(m['shared'], heads.tolist())
            if r['view'] == BODY:
                self.assertEqual((r['part'], r['points']), (2, m['nv']))
                pts = r['world']
                self.check_frame(r, everything)
            else:
                self.assertEqual((r['part'], r['points']), (0, len(head_ids)))
                pts = r['world'][heads]
                self.check_frame(r, heads, 0.6)
                # the raised point above the head is not framed (above the box, out of the still or at its edge)
                self.assertGreater(r['world'][m['hand']][2], r['box'][5] + 5)
                self.assertTrue(r['drawn'][m['hand']][1] < 0.1 * HEIGHT)
            np.testing.assert_allclose(r['box'], np.concatenate((pts.min(axis=0), pts.max(axis=0))), atol=1e-4)
            # where the camera stands, in the model's own frame: before its face, on its left, on its right
            cam, aim = self.local(r, r['cam']), self.local(r, r['aim'])
            off = (cam - aim) * r['scale']
            d = r['dist']
            want = {BODY: (0, d, 0), FACE: (0, d, 0), LEFT: (-d, 0, 0), RIGHT: (d, 0, 0)}[r['view']]
            np.testing.assert_allclose(off, want, atol=1e-3, err_msg=str((r['view'], r['yaw'])))
            # the nose: nearest the camera in the face view, on the still's left in the left view and its right in
            # the right view (the character's front turned to the side)
            nose_u = r['drawn'][m['nose']][0]
            middle_u = (r['drawn'][heads][:, 0].max() + r['drawn'][heads][:, 0].min()) / 2
            if r['view'] == FACE:
                forward, _, _ = vectors(r['angles'])
                depth = (r['world'][heads] - r['cam']) @ forward
                self.assertEqual(heads[int(np.argmin(depth))], m['nose'])
            elif r['view'] == LEFT:
                self.assertLess(nose_u, middle_u - 5)
            elif r['view'] == RIGHT:
                self.assertGreater(nose_u, middle_u + 5)
            print('  view %d frame %d yaw %3.0f height x%.1f fov %2.0f path %d rigid %d: aim %s dist %.2f, part spans '
                  '%.0f%% of the frame' % (r['view'], r['frame'], r['yaw'], r['scale'][2], 2 * math.degrees(math.atan(
                      r['tan'][0])), r['accept'], r['rigid'], np.round(r['aim'], 2), r['dist'],
                      100 * max(np.ptp(r['drawn'][heads if r['view'] != BODY else everything][:, 0]) / WIDTH,
                                np.ptp(r['drawn'][heads if r['view'] != BODY else everything][:, 1]) / HEIGHT)))
        # the head followed through the frames (the posed head bone, not a fixed point)
        face0 = next(r for r in records if r['view'] == FACE and r['frame'] == 0)
        face5 = next(r for r in records if r['view'] == FACE and r['frame'] == 5)
        self.assertGreater(float(np.linalg.norm(face0['aim'] - face5['aim'])), 0.05)
        # 1.3 times taller: framed at its own head, 1.3 times as high above its origin
        tall, plain = records[-4], records[-3]
        self.assertAlmostEqual((tall['aim'][2] - tall['origin'][2]) / (plain['aim'][2] - plain['origin'][2]), 1.3, places=3)

    def test_a_table_without_the_head_bone_frames_the_top_quarter(self):
        other = list(PARENTS)
        other[5] = 2                    # a creature's table: not the humanoid stick, no head bone
        m = self.model(other)
        records = self.draw(m, [(view, 2, 270, 1, 1, 1, 20, 0, 1) for view in (FACE, LEFT, RIGHT)])
        for r in records:
            self.assertEqual((r['head'], r['part']), (-1, 1))
            self.assertFalse(r['is_head'].any())
            z = r['world'][:, 2]
            cut = z.max() - (z.max() - z.min()) * TOP_SHARE
            top = r['world'][z >= cut]
            self.assertEqual(r['points'], len(top))
            np.testing.assert_allclose(r['box'], np.concatenate((top.min(axis=0), top.max(axis=0))), atol=1e-4)
            self.check_camera(r)
            self.check_pixels(r, m['step'])


class GalleryViewSourceTests(unittest.TestCase):
    def test_the_views_cost_nothing_while_off_and_are_documented(self):
        gallery = (SOURCE / 'aw_gallery.c').read_text(encoding='utf-8')
        # one test a frame and one a spawn while no view is set; the light hook only while a view runs
        self.assertIn('if(view)view_frame_step();', gallery)
        self.assertIn('if(view && shown)view_begin();', gallery)
        self.assertIn('aw_gallery_view_light=view_light;', gallery)
        self.assertIn('aw_gallery_view_light=NULL;', gallery)
        self.assertIn('if (aw_gallery_view_light && aw_gallery_view_light ())', (SOURCE / 'r_main.c').read_text())
        # the bones of the measure are taken and given back at once (nothing kept)
        measure = gallery[gallery.index('static int view_measure('):]
        measure = measure[:measure.index('\n}\n')]
        self.assertIn('AW_TryMalloc(sizeof(float)*12*AW_SKEL_MAX_BONES)', measure)
        self.assertIn('free(bones);', measure)
        # the views end with a New Game and when the gallery is left
        self.assertIn('AW_ResetRegister("gallery views (dbg npcgallery view)",view_new_game,NULL);', gallery)
        leave = gallery[gallery.index('static void leave(void)'):]
        self.assertIn('view_reset();', leave[:leave.index('\n}\n')])
        # the command's help line, the generated page and the gallery's page name the views
        catalogue = (ROOT / 'config/debug-commands.txt').read_text(encoding='utf-8')
        entry = next(ln for ln in catalogue.splitlines() if ln.startswith('PLAYTESTING|npcgallery|aw_charplane|'))
        self.assertIn('view body/face/left/right/off', entry)
        self.assertIn('view body', (ROOT / 'docs/AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8'))
        page = (ROOT / 'docs/CHARACTER_MODEL_GALLERY.md').read_text(encoding='utf-8')
        self.assertIn('## Views for stills', page)
        for word in ('dbg npcgallery view face', 'Gallery view face:', 'aim=', 'cam=', 'angles=', 'center=', 'scale=',
                     'origin=', 'actor_angles=', 'axis_scale=', 'mdl_scale=', 'mdl_origin='):
            self.assertIn(word, page, word)


if __name__ == '__main__':
    unittest.main()
