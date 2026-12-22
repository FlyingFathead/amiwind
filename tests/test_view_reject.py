# SPDX-License-Identifier: GPL-2.0-or-later
"""HEART-CHAMBER-FPS-NO-FOG-75: a brush-model face that lies wholly behind one side of the view is left out before its
edges are copied and clipped, with the same picture.

aw_view_reject (saved, default 1; dbg view reject): R_FaceSkipped (r_bsp.c) walks a front face's vertices once, for the
far tests as before and for the sides of the view the model's box crosses (its clip flags). A face whose every vertex
lies more than R_VIEW_MARGIN (1 unit) behind one of those sides is left out on both submodel paths: R_ClipEdge would cut
each of its edges away at that side, so it would emit no edge and post no surface. A see-through face still goes to the
fence list first, which clips and draws it itself; a face the far test proves hidden is left out before it, as before.

tests/aga_view_reject_test.c checks the rule face by face on both paths; tests/aga_view_reject_frame_test.c draws whole
frames of a room packed with brush models with the real renderer, the reject off and on, and compares the edge and
surface records, the rows, every pixel and every depth value."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402

SRC = Path(native.SOURCE) / 'src'
RENDERER = ('r_bsp.c', 'r_draw.c', 'r_edge.c', 'r_misc.c', 'r_main.c', 'r_vars.c', 'd_vars.c', 'd_edge.c', 'd_scan.c',
            'd_init.c', 'mathlib.c')


def read(name):
    return (SRC / name).read_text(encoding='latin-1')


def body(text, head):
    part = text[text.index(head):]
    return part[:part.index('\n}\n')]


def code_only(text):
    return re.sub(r'//[^\n]*', '', re.sub(r'/\*.*?\*/', '', text, flags=re.S))


class ViewReject(unittest.TestCase):
    def frames(self, *flags):
        native.NativeSourceTests.compile_run(
            self, 'aga_view_reject_frame_test.c', [SRC / name for name in RENDERER],
            defines=['USE_FAST_RECIPROCAL=1', 'USE_ASM_SPANS=0'], cflags=list(flags))

    def test_faces_wholly_behind_one_side_are_left_out_on_both_paths(self):
        native.NativeSourceTests.compile_run(
            self, 'aga_view_reject_test.c', [SRC / n for n in ('r_bsp.c', 'r_efrag.c', 'mathlib.c')],
            cflags=['-fsanitize=undefined', '-fno-sanitize-recover=all'])

    def test_frames_are_the_same_with_the_reject_off_and_on(self):
        self.frames('-O1', '-fno-strict-aliasing')      # as the engine is built (Makefile OPT_FLAGS)

    def test_frames_under_the_address_and_undefined_behaviour_checks(self):
        self.frames('-fsanitize=address,undefined', '-fno-sanitize-recover=all')

    def test_setting_is_saved_on_by_default_and_registered(self):
        bsp = read('r_bsp.c')
        self.assertIn('cvar_t aw_view_reject = {"aw_view_reject", "1", true};', bsp)
        self.assertIn('#define R_VIEW_MARGIN\t1.0f', bsp)
        self.assertIn('Cvar_RegisterVariable (&aw_view_reject);', body(read('r_main.c'), 'void R_Init (void)\n{'))

    def test_both_paths_send_the_fence_list_its_faces_first(self):
        bsp = code_only(read('r_bsp.c'))
        for head, sides in (('void R_DrawSolidClippedSubmodelPolygo (model_t *pmodel)\n{', 'r_clipflags & 15'),
                            ('void R_DrawSubmodelPolygons (model_t *pmodel, int clipflags)\n{', 'clipflags & 15')):
            loop = body(bsp, head)
            self.assertIn('view = aw_view_reject.value ? %s : 0;' % sides, loop)
            far = loop.index('if (skip == R_FACE_FAR)')
            fence = loop.index('if (R_FenceDivert (psurf))')
            out = loop.index('if (skip == R_FACE_OUT)')
            self.assertLess(loop.index('skip = aw_far_faces || view ? R_FaceSkipped (pmodel, psurf, view) : 0;'), far)
            self.assertLess(far, fence)
            self.assertLess(fence, out)
        self.assertNotIn('R_FarFaceSkipped', bsp)

    def test_catalogue_names_the_setting(self):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        row = [r for r in rows if r.startswith('VIDEO|view reject|aw_view_reject|')]
        self.assertEqual(len(row), 1)
        self.assertIn('saved; default on', row[0])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('dbg view reject', page)


if __name__ == '__main__':
    unittest.main()
