# SPDX-License-Identifier: GPL-2.0-or-later
"""TREE-VIEW-FLOAT-38: a placed rock or plant behind a marked sprite tree's foot is ground for the card's base.

A card the builder marks ("aw_depth_push" "1": a wall stands by its trunk) tests its base rows (d_sprite.c, the bottom
AW_FLORA_BASE_SHARE) against the depth of a plane a push behind its own, so the wall cuts the base (SEYDA-WALL-SHAPE-31);
the land mask (d_sprite.c d_flora_land, filled in d_edge.c D_DrawSurfaces) lets the base keep its plane's depth over the
ground. The mask held only the world's surfaces: placed models are submodels, so a placed rock or plant standing inside
the push behind the card cut through the trunk's foot as a wall does, and with the base storing its plane's depth the fog
drew those holes (the rock's own, farther depth) as pale shapes in the trunk (two f/terrain_rock_bc_14 placements at
the Bitter Coast tree 251616 by Seyda Neen).

r_main.c R_NeedsFloraLand now asks, once per entity, about every placed brush model whose box meets a visible marked
card's base box (r_sprite.c R_FloraBaseBox) whether its model's name is flora by the builder's rule (chim_room.c
ChimRoom_FloraGround through r_flora_ground, bound in aw_debug.c); d_edge.c draws a ground one into the mask.

tests/aga_flora_ground_frame_test.c draws such a frame with the real renderer: the rock under the foot is the card's,
the wall still cuts it, a pebble in front still hides it, the scene under the card is the same with and without the
marks, and every depth value the card changes is its plane's depth under one of its texels. The chim_room.c answers
are played in host C: tests/aga_chim_world_test.c 'floraground' (test_chim_engine_native.py)."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
import test_aga_native_source as native  # noqa: E402

SRC = Path(native.SOURCE) / 'src'
RENDERER = ('r_bsp.c', 'r_draw.c', 'r_edge.c', 'r_misc.c', 'r_main.c', 'r_vars.c', 'd_vars.c', 'd_edge.c', 'd_scan.c',
            'd_init.c', 'r_sprite.c', 'd_sprite.c', 'mathlib.c')


def code(name):
    """The C file without its comments."""
    text = (SRC / name).read_text(encoding='latin-1')
    return re.sub(r'//[^\n]*', '', re.sub(r'/\*.*?\*/', '', text, flags=re.S))


def body(text, head):
    part = text[text.index(head):]
    return part[:part.index('\n}\n')]


class FloraGroundFrame(unittest.TestCase):
    def frames(self, *flags):
        native.NativeSourceTests.compile_run(
            self, 'aga_flora_ground_frame_test.c', [SRC / name for name in RENDERER],
            defines=['USE_FAST_RECIPROCAL=1', 'USE_ASM_SPANS=0'], cflags=list(flags))

    def test_the_rock_under_the_trunks_foot_is_ground_and_the_wall_still_cuts_it(self):
        self.frames('-O1', '-fno-strict-aliasing')      # as the engine is built (Makefile OPT_FLAGS)

    def test_the_frames_under_the_address_and_undefined_behaviour_checks(self):
        self.frames('-fsanitize=address,undefined', '-fno-sanitize-recover=all')


class FloraGroundSource(unittest.TestCase):
    def test_the_mask_takes_the_world_and_the_ground_marked_placements_only(self):
        draw = body(code('d_edge.c'), 'void D_DrawSurfaces')
        self.assertEqual(draw.count('D_FloraLandSpans'), 1)
        self.assertIn('if (d_flora_land && (!s->insubmodel || currententity->aw_flora == AW_FLORA_GROUND))', draw)

    def test_the_hook_is_bound_to_the_chim_answer(self):
        self.assertIn('r_flora_ground=ChimRoom_FloraGround;', code('aw_debug.c'))
        self.assertIn('int (*r_flora_ground) (entity_t *ent, int frame);', code('r_main.c'))

    def test_the_answer_is_the_builders_flora_rule_read_a_few_names_a_frame(self):
        room = code('chim/chim_room.c')
        ground = body(room, 'int ChimRoom_FloraGround (entity_t *ent, int frame)\n{')
        self.assertIn('SightName (id, name) && ChimRoom_SightFlora (name)', ground)
        self.assertIn('strncmp (m->name, "chim:m", 6)', ground)
        self.assertIn('ground_left = GROUND_READS;', ground)
        self.assertRegex(room, r'#define GROUND_READS\s+2\b')
        # the verdicts are the store's: forgotten with the sight's at every map's end
        self.assertIn('memset (ground_seen, 0, sizeof(ground_seen));', body(room, 'static void SightForget (void)\n{'))

    def test_the_ask_runs_only_with_a_marked_card_in_view_and_keeps_its_answers(self):
        needs = body(code('r_main.c'), 'int R_NeedsFloraLand (void)\n{')
        self.assertIn('aw_flora_push_mode != AW_FLORA_PUSH_MARKED', needs)
        self.assertIn('if (!marked || !r_flora_ground || (!bases && !every))', needs)
        self.assertIn('e->aw_flora = ground ? AW_FLORA_GROUND : AW_FLORA_STANDS;', needs)
        self.assertIn('if (e->aw_flora || !m || m->type != mod_brush)', needs)


if __name__ == '__main__':
    unittest.main()
