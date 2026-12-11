"""tools/toolkit_served_copy.py: a build's maps, CHIM world and rooms store copied into a folder that
tools/toolkit_serve.py --served-build serves, written whole before it is named, its SERVED-BUILD.json last, earlier copies
renamed aside and never removed, and the copies past the newest kept only listed."""
import errno
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'src'))
import toolkit_served_copy as copy_tool  # noqa: E402
import toolkit_serve  # noqa: E402


def write(path, data=b'x'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


class ServedCopyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.run, self.out = base / '2026_12_11_v0.0.73-dev3_full', base / 'served'
        write(self.run / 'image/boot/id1/maps/balmora.chim')
        write(self.run / 'image/boot/id1/maps/start.bsp')
        write(self.run / 'chim-world/chim/world.cwi')
        write(self.run / 'chim-world/chim/frames/f0/frame.cfr')
        write(self.run / 'chim-world/chim-heap.json', b'{}')
        write(self.run / 'chim-interiors/chimi/world.cwi')
        write(self.run / 'chim-interiors/chimi/rooms/census.crm')
        write(self.run / 'chim-interiors/rooms-receipt.json', b'{}')

    def tearDown(self):
        self.tmp.cleanup()

    def copy(self, *extra):
        with mock.patch('builtins.print'):
            return copy_tool.main(['copy', '--run', str(self.run), '--out', str(self.out)] + list(extra))

    def test_a_copy_is_whole_and_served(self):
        self.assertEqual(self.copy('--name', 'v0.0.73-dev3', '--label', 'v0.0.73-dev3 (abc12345)',
                                   '--version', '0.0.73-dev3', '--commit', 'abc12345'), 0)
        final = self.out / 'v0.0.73-dev3'
        for part in ('maps/balmora.chim', 'maps/start.bsp', 'chim/world.cwi', 'chim/frames/f0/frame.cfr',
                     'chimi/world.cwi', 'chimi/rooms/census.crm', 'chim-heap.json', 'rooms-receipt.json'):
            self.assertTrue((final / part).is_file(), part)
        self.assertFalse((self.out / 'v0.0.73-dev3.partial').exists())
        mark = json.loads((final / copy_tool.MARK).read_text(encoding='utf-8'))
        self.assertEqual((mark['label'], mark['version'], mark['run'], mark['commit'], mark['maps'], mark['rooms'],
                          mark['world']), ('v0.0.73-dev3 (abc12345)', '0.0.73-dev3', self.run.name, 'abc12345', 2, 1, True))
        self.assertEqual(copy_tool.MARK, toolkit_serve.SERVED_MARK)
        self.assertEqual(toolkit_serve.served_build_root(self.out), final)
        info = toolkit_serve.served_build_info(final)
        self.assertEqual((info['label'], info['rooms'], info['world'], info['interiors']),
                         ('v0.0.73-dev3 (abc12345)', ['census'], True, True))

    def test_the_name_defaults_to_the_run_and_an_earlier_copy_is_renamed_aside(self):
        self.assertEqual(self.copy(), 0)
        self.assertEqual(self.copy(), 0)
        names = sorted(p.name for p in self.out.iterdir())
        self.assertIn(self.run.name, names)
        self.assertEqual(len([n for n in names if n.startswith(self.run.name + '.old-')]), 1)

    def test_an_unfinished_copy_is_renamed_aside_and_finish_completes_one(self):
        write(self.out / 'v1.partial/maps/a.chim')
        self.assertEqual(self.copy('--name', 'v1'), 0)
        self.assertEqual(len([p for p in self.out.iterdir() if p.name.startswith('v1.partial.old-')]), 1)
        write(self.out / 'v2.partial/maps/b.chim')
        with mock.patch('builtins.print'):
            self.assertEqual(copy_tool.main(['finish', '--out', str(self.out), '--name', 'v2']), 0)
            self.assertTrue((self.out / 'v2' / copy_tool.MARK).is_file())
            self.assertEqual(copy_tool.main(['finish', '--out', str(self.out), '--name', 'v3']), 1)

    def test_a_run_without_an_image_fails_and_serves_nothing(self):
        bare = Path(self.tmp.name) / 'bare'
        write(bare / 'chim-world/chim/world.cwi')
        with mock.patch('builtins.print'):
            self.assertEqual(copy_tool.main(['copy', '--run', str(bare), '--out', str(self.out)]), 1)
        self.assertIsNone(toolkit_serve.served_build_root(self.out))

    def test_older_copies_are_listed_never_removed(self):
        now = time.time()
        for n, name in enumerate(('a', 'b', 'c')):
            write(self.out / name / copy_tool.MARK, b'{}')
            os.utime(self.out / name / copy_tool.MARK, (now - 100 + n, now - 100 + n))
        self.assertEqual([p.name for p in copy_tool.older(self.out, 2)], ['a'])
        with mock.patch('builtins.print') as said:
            self.assertEqual(copy_tool.main(['list', '--out', str(self.out)]), 0)
        self.assertTrue(any('nothing was removed' in str(c) for c in said.call_args_list))
        self.assertTrue((self.out / 'a').is_dir())

    def test_bad_names_are_refused(self):
        with mock.patch('sys.stderr'), self.assertRaises(SystemExit):
            copy_tool.main(['copy', '--run', str(self.run), '--out', str(self.out), '--name', '../x'])

    def test_a_busy_rename_is_tried_again(self):
        src, dst = self.out / 'from', self.out / 'to'
        src.mkdir(parents=True)
        real, tries = Path.rename, []

        def rename(path, target):
            tries.append(path)
            if len(tries) == 1:
                raise PermissionError(errno.EACCES, 'held by a scanner')
            return real(path, target)
        with mock.patch.object(Path, 'rename', rename):
            copy_tool.rename(src, dst, log=lambda t: None, sleep=lambda s: None)
        self.assertEqual(len(tries), 2)
        self.assertTrue(dst.is_dir())


if __name__ == '__main__':
    unittest.main()
