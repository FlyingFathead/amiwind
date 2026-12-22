# SPDX-License-Identifier: GPL-2.0-or-later
"""PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73: the drawing of a room packed with brush models (the prison ship's decks,
the docks) with less work and the same picture, each step behind its own switch.

aw_edge_hint (saved, default 1; dbg edge hint): R_EmitEdge (r_draw.c) puts each new edge into its row's list, sorted
from left to right. It walked there from the row's left end for every edge; at 1 it starts beside the row's last
insertion, kept in the prev link of the row's first edge, which nothing used before R_InsertNewEdges. The setting is
read once a frame, where R_BeginEdgeFrame empties the rows, since a row built the old way has no prev links.

aw_span_skip (saved, default 1; dbg span skip): where models and faces of one row overlap, AW_GenerateMeshSpans
(r_edge.c) looks at every one of them twice for every stretch of pixels between two edges. At 1 it leaves out looks that
cannot change the answer: the depth of a face behind the best one so far in the drawing order, and the whole second
round in a stretch of one pixel, which has no room for a crossing. Read once a frame too.

tests/aga_ship_frame_test.c draws whole frames of such a room with the real renderer and compares the rows, every pixel
and every depth value between the settings."""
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


class ShipDraw(unittest.TestCase):
    def frames(self, *flags):
        native.NativeSourceTests.compile_run(
            self, 'aga_ship_frame_test.c', [SRC / name for name in RENDERER],
            defines=['USE_FAST_RECIPROCAL=1', 'USE_ASM_SPANS=0'], cflags=list(flags))

    def test_frames_are_the_same_at_every_setting(self):
        self.frames('-O1', '-fno-strict-aliasing')      # as the engine is built (Makefile OPT_FLAGS)

    def test_frames_under_the_address_and_undefined_behaviour_checks(self):
        self.frames('-fsanitize=address,undefined', '-fno-sanitize-recover=all')

    def test_edge_setting_is_read_where_the_rows_are_emptied(self):
        edge = read('r_edge.c')
        self.assertIn('cvar_t aw_edge_hint = {"aw_edge_hint", "1", true};', edge)
        begin = code_only(body(edge, 'void R_BeginEdgeFrame (void)\n{'))
        self.assertLess(begin.index('r_edge_hint = aw_edge_hint.value != 0;'),
                        begin.index('newedges[v] = removeedges[v] = NULL;'))
        self.assertIn('Cvar_RegisterVariable (&aw_edge_hint);', body(read('r_main.c'), 'void R_Init (void)\n{'))
        # once per edge, never the setting itself: it may change in the middle of a frame
        emit = code_only(body(read('r_draw.c'), 'void R_EmitEdge (mvertex_t *pv0, mvertex_t *pv1)\n{'))
        self.assertEqual(emit.count('r_edge_hint'), 1)
        self.assertNotIn('aw_edge_hint', read('r_draw.c'))

    def test_rows_have_one_writer_one_clear_and_two_readers(self):
        # the prev links hold only while R_EmitEdge alone builds the rows and R_InsertNewEdges alone takes them
        uses = {}
        for path in sorted(SRC.glob('**/*.[ch]')):
            lines = [line for line in code_only(path.read_text(encoding='latin-1')).split('\n')
                     if re.search(r'\bnewedges\b', line) and 'extern' not in line]
            if lines:
                uses[path.name] = lines
        self.assertEqual(sorted(uses), ['r_draw.c', 'r_edge.c'])
        emit = code_only(body(read('r_draw.c'), 'void R_EmitEdge (mvertex_t *pv0, mvertex_t *pv1)\n{'))
        self.assertEqual(len(uses['r_draw.c']), sum('newedges' in line for line in emit.split('\n')))
        edge = [line.strip() for line in uses['r_edge.c']]
        self.assertEqual(sum(line.startswith('newedges[v] =') for line in edge), 1)
        self.assertEqual(sum('R_InsertNewEdges (newedges[iv], edge_head.next);' in line for line in edge), 2)
        self.assertEqual(len(edge), 6)      # and the definition, the two tests before the calls

    def test_rows_of_overlapping_faces_cut_the_same_at_both_settings(self):
        # rows of models and faces with random depths, slopes and orders, against a search written out in full
        for flags in (['-O1', '-fno-strict-aliasing'], ['-fsanitize=address,undefined', '-fno-sanitize-recover=all']):
            with self.subTest(flags=flags):
                native.NativeSourceTests.compile_run(self, 'aga_mesh_spans_test.c', [SRC / 'r_edge.c'], cflags=flags)

    def test_span_setting_is_read_once_a_frame_and_outside_the_loops(self):
        edge = read('r_edge.c')
        self.assertIn('cvar_t aw_span_skip = {"aw_span_skip", "1", true};', edge)
        self.assertIn('r_span_skip = aw_span_skip.value != 0;', code_only(body(edge, 'void R_BeginEdgeFrame (void)\n{')))
        self.assertIn('Cvar_RegisterVariable (&aw_span_skip);', body(read('r_main.c'), 'void R_Init (void)\n{'))
        self.assertEqual(len(re.findall(r'\baw_span_skip\.value\b', code_only(edge))), 1)
        spans = code_only(body(edge, 'void AW_GenerateMeshSpans (void)\n{'))
        self.assertEqual(spans.count('r_span_skip'), 1)
        # tested once for the first round and once for the second in each stretch, never for each face
        self.assertEqual(len(re.findall(r'\bskip\b', spans)), 3)

    def entry(self, name, variable):
        rows = (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8').splitlines()
        rows = [row for row in rows if row.startswith('VIDEO|%s|%s|' % (name, variable))]
        self.assertEqual(len(rows), 1)
        self.assertIn('[on/off or 1/0; no argument toggles]', rows[0])
        self.assertIn('saved; default on', rows[0])
        page = (ROOT / 'docs' / 'AMIWIND_CONSOLE_COMMANDS.md').read_text(encoding='utf-8')
        self.assertIn('| `dbg %s` | - | [on/off or 1/0; no argument toggles]' % name, page)

    def test_console_entries(self):
        self.entry('edge hint', 'aw_edge_hint')
        self.entry('span skip', 'aw_span_skip')


if __name__ == '__main__':
    unittest.main()
