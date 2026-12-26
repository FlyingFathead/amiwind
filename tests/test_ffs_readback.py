# SPDX-License-Identifier: GPL-3.0-only
"""The written partition's readback in slices (tools/ffs_readback.py, BUILD-IMAGE-FINALIZE-UNDERUSED-48): the same
rows, block lists, layout gate and receipt as the file by file readback in the caller, and the same first mismatch."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / 'tools', ROOT / 'src', ROOT / 'tests'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import ffs_readback  # noqa: E402
from chim.disk import IMAGE_BASE, layout_gate, pack_order, pack_partition  # noqa: E402
from test_chim_format import fixture  # noqa: E402

XDFTOOL = shutil.which('xdftool')


class SliceTests(unittest.TestCase):
    def test_one_slice_for_one_job_or_few_files(self):
        items = list(range(5000))
        self.assertEqual(ffs_readback.slices(items, 1), [items])
        self.assertEqual(ffs_readback.slices(items[:10], 8), [items[:10]])

    def test_slices_keep_every_item_in_order(self):
        items = list(range(5001))
        cut = ffs_readback.slices(items, 4)
        self.assertEqual(len(cut), 4 * ffs_readback.SLICES_PER_WORKER)
        self.assertEqual([i for s in cut for i in s], items)


@unittest.skipUnless(XDFTOOL, 'xdftool (amitools) not installed')
class ReadbackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / 'w'
        fixture(cls.out)
        cls.part = Path(cls.tmp.name) / 'p.hdf'
        cls.receipt = pack_partition(cls.out / 'chim', cls.part, 'AW_WORLD3', 8, XDFTOOL, IMAGE_BASE)
        order = pack_order(cls.out / 'chim')
        cls.paths = [IMAGE_BASE + '/' + rel for rel in order]
        cls.pairs = [(cls.out / 'chim' / rel, path) for rel, path in zip(order, cls.paths)]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def sliced(self, pairs, jobs=3):
        # every slice on a worker of its own, however few the fixture's files
        with mock.patch.object(ffs_readback, 'SERIAL_BELOW', 0):
            return ffs_readback.read_back(self.part, pairs, jobs=jobs, blocks=True)

    def test_slices_give_the_rows_and_nodes_of_the_serial_readback(self):
        serial = ffs_readback.read_back(self.part, self.pairs, jobs=1, blocks=True)
        self.assertGreater(len(self.pairs), 3)
        self.assertEqual(self.sliced(self.pairs), serial)
        self.assertIsNone(serial[2])
        self.assertEqual(serial[0], self.receipt['files'])

    def test_the_gate_on_the_looked_up_nodes_is_the_gate_that_walks_the_volume(self):
        files, nodes, _ = self.sliced(self.pairs)
        self.assertEqual(layout_gate(self.part, self.paths, nodes=nodes), layout_gate(self.part, self.paths))
        self.assertEqual(layout_gate(self.part, self.paths, nodes=nodes), self.receipt['layout'])

    def test_a_missing_node_is_reported_as_the_walk_reports_it(self):
        _, nodes, _ = self.sliced(self.pairs)
        nodes = list(nodes)
        nodes[1] = None
        gate = layout_gate(self.part, self.paths, nodes=nodes)
        self.assertIn('missing on the volume: ' + self.paths[1], gate['failures'])
        with self.assertRaisesRegex(ValueError, 'looked-up files'):
            layout_gate(self.part, self.paths, nodes=nodes[:-1])

    def test_the_first_mismatch_in_file_order_is_the_one_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            pairs = list(self.pairs)
            for at in (len(pairs) - 1, 2):          # two changed sources: the earlier one in file order is named
                changed = Path(tmp) / ('changed%d' % at)
                changed.write_bytes(Path(pairs[at][0]).read_bytes() + b'x')
                pairs[at] = (changed, pairs[at][1])
            serial = ffs_readback.read_back(self.part, pairs, jobs=1, blocks=True)
            self.assertEqual(serial[2], self.paths[2])
            self.assertEqual(len(serial[0]), 2)
            self.assertEqual(self.sliced(pairs), serial)

    def test_the_receipt_is_the_same_with_one_job_or_several(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(ffs_readback, 'SERIAL_BELOW', 0):
                several = pack_partition(self.out / 'chim', Path(tmp) / 'q.hdf', 'AW_WORLD3', 8, XDFTOOL, IMAGE_BASE,
                                         jobs=3)
        for key in ('files', 'layout', 'readback', 'bytes', 'mib', 'volume'):
            self.assertEqual(several[key], self.receipt[key], key)


if __name__ == '__main__':
    unittest.main()
