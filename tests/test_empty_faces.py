# SPDX-License-Identifier: GPL-2.0-or-later
"""A face with no edge record is not put on the surface list (PRISON-SHIP-RENDER-COST-56, engine/aga/src/r_draw.c
r_edgemade): it covers no place of the picture, and its depth gradients were worked out for nothing.

tests/aga_empty_faces_test.c draws thin faces around the lines of the picture, the room's tiles in any order and whole
cabins through the real renderer. It is built twice, with this rule and with the one before it, and every byte of the
pictures, the depths, the edge records and the faces that have one (their keys included) must be the same."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402
from test_ship_draw import RENDERER, SRC, body, code_only, read  # noqa: E402


class EmptyFaces(unittest.TestCase):
    def draw(self, folder, name, r_draw, *flags):
        out = [str(Path(folder) / (name + end)) for end in ('.pictures', '.counts')]
        sources = [r_draw if n == 'r_draw.c' else SRC / n for n in RENDERER + ('aw_faceuse.c',)]
        native.NativeSourceTests.compile_run(
            self, 'aga_empty_faces_test.c', sources,
            defines=['USE_FAST_RECIPROCAL=1', 'USE_ASM_SPANS=0', 'AW_FACE_USE=1'], cflags=list(flags), arguments=out)
        rows = [line.split() for line in Path(out[1]).read_text(encoding='utf-8').splitlines()]
        return Path(out[0]).read_bytes(), [(r[0], *map(int, r[1:])) for r in rows]

    def test_the_picture_the_depths_and_the_faces_kept_are_the_same(self):
        text = read('r_draw.c')
        self.assertEqual(text.count('if (!r_edgemade)'), 2)
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'before').mkdir()
            before = Path(tmp) / 'before' / 'r_draw.c'
            before.write_text(text.replace('if (!r_edgemade)', 'if (!r_emitted)'), encoding='latin-1')
            old, old_counts = self.draw(tmp, 'old', before, '-O1', '-fno-strict-aliasing')
            new, new_counts = self.draw(tmp, 'new', SRC / 'r_draw.c', '-O1', '-fno-strict-aliasing')
        self.assertGreater(len(new), 75 * 3 * 320 * 200)
        self.assertEqual(len(old), len(new))
        self.assertTrue(old == new, 'the two rules differ')
        left_out = {}
        for (what, posted, empty, off, line, sent), (_w, posted2, empty2, off2, line2, sent2) in zip(old_counts, new_counts):
            self.assertEqual((sent, off, line), (sent2, off2, line2))      # what the counter says of the view
            self.assertEqual((empty2, posted2), (0, posted - empty))       # only faces without an edge record are gone
            self.assertEqual(line, empty)
            left_out[what] = left_out.get(what, 0) + empty
        for what in ('one', 'thin', 'tiles', 'cabin'):
            self.assertGreater(left_out[what], 0, what)

    def test_the_same_views_under_the_address_and_undefined_behaviour_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.draw(tmp, 'checked', SRC / 'r_draw.c', '-fsanitize=address,undefined', '-fno-sanitize-recover=all')

    def test_where_the_mark_is_set(self):
        """After the return of an edge between two lines and before the record is taken; with a cached record as well."""
        draw = read('r_draw.c')
        emit = code_only(body(draw, 'void R_EmitEdge (mvertex_t *pv0, mvertex_t *pv1)\n{'))
        self.assertRegex(emit, r'(?s)if \(ceilv0 == r_ceilv1\)\s*\{.*?return;\s*\}\s*r_edgemade = 1;.*?edge = edge_p\+\+;')
        self.assertLess(emit.index('if (r_nearzionly)'), emit.index('r_emitted = 1;'))
        self.assertIn('r_emitted = r_edgemade = 1;', code_only(body(draw, 'void R_EmitCachedEdge (unsigned int cached_offset)\n{')))
        world = code_only(body(draw, 'void R_RenderFace (msurface_t *fa, int clipflags)\n{'))
        self.assertRegex(world, re.compile(r'if \(!r_edgemade\)\s*\{\s*if \(r_emitted\)\s*r_currentkey\+\+;'))
        self.assertIn('surface_p->key = r_currentkey++;', world)
        self.assertIn('surface_p->key = r_currentbkey;', draw)


if __name__ == '__main__':
    unittest.main()
