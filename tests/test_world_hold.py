# SPDX-License-Identifier: GPL-3.0-only
"""The expansion stores' worlds read once for the image step (tools/chim/world_hold.py,
BUILD-IMAGE-FINALIZE-UNDERUSED-48): inside a hold each world folder is read once and its readers get the same loaded
world; outside one every call reads, as chim.frame_map.load does; an inner hold keeps the outer one's worlds; and the
image step's two readers of a store (its install and the effect links) both read through the hold."""
import ast
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools', ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from chim import world_hold  # noqa: E402


class WorldHoldTests(unittest.TestCase):
    def test_a_world_folder_is_read_once_inside_a_hold_only(self):
        reads = []

        def load(world_dir):
            reads.append(world_dir)
            return {'read': len(reads)}
        with tempfile.TemporaryDirectory() as tmp, mock.patch('chim.frame_map.load', load):
            first = world_hold.load(tmp)
            self.assertIsNot(world_hold.load(tmp), first)          # outside a hold: every call reads
            self.assertEqual(len(reads), 2)
            with world_hold.held():
                held = world_hold.load(tmp)
                self.assertIs(world_hold.load(Path(tmp) / '.'), held)
                self.assertEqual(world_hold.count(), 1)
                with world_hold.held():                            # an inner block keeps the outer's worlds
                    self.assertIs(world_hold.load(tmp), held)
                self.assertEqual(world_hold.count(), 1)
            self.assertEqual(len(reads), 3)
            self.assertEqual(world_hold.count(), 0)
            started = world_hold.begin()
            self.assertTrue(started)
            self.assertFalse(world_hold.begin())
            world_hold.load(tmp)
            world_hold.end(started)
            self.assertEqual(world_hold.count(), 0)

    def test_the_image_step_reads_the_stores_through_the_hold(self):
        def function(path, name):
            text = path.read_text(encoding='utf-8')
            node = next(n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and n.name == name)
            return ast.get_source_segment(text, node)
        self.assertIn('held_load(world_dir)', function(ROOT / 'tools' / 'chim' / 'sol_test.py', 'install'))
        self.assertIn('from chim.world_hold import load', function(ROOT / 'tools' / 'effect_links.py', 'stage'))
        image = function(ROOT / 'tools' / 'build_aga.py', 'finalize_image')
        begin, end = image.index('world_hold.begin()'), image.index('world_hold.end(held_worlds)')
        between = image[begin:end]
        for step in ('install_layer_stores(', 'install_chim_sol(', 'stage_effect_links('):
            self.assertIn(step, between)


if __name__ == '__main__':
    unittest.main()
