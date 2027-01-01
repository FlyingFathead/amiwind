# SPDX-License-Identifier: GPL-3.0-only
"""The files of a crowded folder lie in subfolders on the disk (tools/disk_folders.py, FILE-LOOKUPS-FEWER-SHORTER-79,
FFS-DIRECTORY-HASH-32): the rule, its list, the partition the image step writes with it, the plan that counts the
subfolders, and the engine's own search over the same names."""
import hashlib
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]    # src before tools (TEST-WORKER-SYSPATH-32)
import disk_folders  # noqa: E402
import layout_plan  # noqa: E402
import test_file_once as once  # noqa: E402

TOOLS = Path(sys.executable).parent
XDFTOOL = shutil.which('xdftool') or (TOOLS / 'xdftool' if (TOOLS / 'xdftool').is_file() else None)
AMITOOLS = importlib.util.find_spec('amitools') is not None
CROWD = 900                                        # models in the small image's crowded folder
PINNED = ['ad', 'ad', 'dk', 'dj']
LONGEST = 9                                        # header blocks of the longest lookup allowed on it


def ffs_chain(name):
    """The chain of a folder the file system puts NAME in (classic FFS)."""
    value = len(name)
    for c in name.upper().encode('latin-1'):
        value = (value * 13 + c) & 0x7ff
    return value % 72


def payload(boot, crowd=CROWD):
    """A small boot payload with a crowded folder, two that are not, and loose files beside them."""
    tree = {'AmiWind': b'engine' * 900, 'S/startup-sequence': b'AmiWind\n', 'id1/autoexec.cfg': b'',
            'id1/progs/body/b.mdl': b'b' * 900, 'id1/sound/pool/s.wav': b's' * 60000, 'id1/awdbg/list.txt': b'x'}
    for n in range(crowd):
        tree['id1/progs/m%04d.mdl' % n] = bytes([n % 251]) * (1 + n * 7 % 2000)
    for n in range(150):
        tree['id1/progs/items/i%03d.mdl' % n] = bytes([n]) * 40
    for rel, data in tree.items():
        (boot / rel).parent.mkdir(parents=True, exist_ok=True)
        (boot / rel).write_bytes(data)
    return tree


class RuleTests(unittest.TestCase):
    ROWS = ('progs/body/', 'doors-', 'progs/')

    def test_the_subfolders_lie_in_chains_of_their_own(self):
        names = {chr(97 + n // 13) + chr(97 + n % 13) for n in range(72)}
        self.assertEqual(len({ffs_chain(name) for name in names}), 72)
        seen = {disk_folders.bucket('m%04d.mdl' % n) for n in range(4000)}
        self.assertEqual(seen, names)

    def test_a_name_and_its_place(self):
        place = disk_folders.place
        # fixed: an image and an engine of different builds must agree on them
        self.assertEqual([disk_folders.bucket(n) for n in ('a', 'guar.mdl', 'np_jiub.mdl', 'sl0112.bsp')], PINNED)
        self.assertEqual(place('progs/guar.mdl', self.ROWS), 'progs/%s/guar.mdl' % PINNED[1])
        self.assertEqual(place('Progs/GUAR.mdl', self.ROWS), 'Progs/%s/GUAR.mdl' % PINNED[1])
        self.assertEqual(place('doors-x.txt', self.ROWS), disk_folders.bucket('doors-x.txt') + '/doors-x.txt')
        for name in ('progs/items/i.mdl', 'doors-', 'progs/', 'doors.txt', 'autoexec.cfg', 'maps/x.bsp'):
            self.assertEqual(place(name, self.ROWS), name)
        self.assertEqual(place('progs/guar.mdl', ()), 'progs/guar.mdl')

    def test_the_list_reads_back_and_a_bad_one_is_refused(self):
        text = disk_folders.list_text(self.ROWS)
        self.assertEqual(text, 'AWFOLDERS1 72\nprogs/body/\ndoors-\nprogs/\n')
        self.assertEqual(disk_folders.read_list(text.encode()), self.ROWS)
        for bad in ('', 'AWFOLDERS1 72\n', 'AWFOLDERS1 16\nprogs/\n', 'AWFOLDERS1 72\nprogs/', 'AWFOLDERS1 72\n\n',
                    'AWFOLDERS1 72\nProgs/\n', 'AWFOLDERS1 72\n' + 'x' * 32 + '\n', 'AWFOLDERS1 72\n' + 'a/\n' * 25):
            with self.assertRaises(ValueError, msg=bad):
                disk_folders.read_list(bad)

    def test_only_a_crowded_folder_of_the_search_path_is_split(self):
        many = ['id1/%s%04d.x' % (base, n) for base in ('progs/', 'saves/', 'awdbg/', 'music/', 'doors-') for n in range(201)]
        self.assertEqual(disk_folders.rows_for(many), ('doors-', 'progs/'))
        self.assertEqual(disk_folders.rows_for(many[1:]), ('doors-',))
        self.assertEqual(disk_folders.rows_for('id1/progs/items/%d.mdl' % n for n in range(300)), ('progs/items/',))
        with patch.dict(os.environ, {disk_folders.METHOD_ENV: 'plain'}):
            self.assertEqual(disk_folders.rows_for(many), ())
        with patch.dict(os.environ, {disk_folders.METHOD_ENV: 'other'}), self.assertRaises(ValueError):
            disk_folders.rows_for(many)

    def test_a_name_in_the_way_of_a_subfolder_is_refused_by_the_plan(self):
        rows = {'id1/progs/m%d.mdl' % n: 9 for n in range(201)}
        where = 'id1/progs/' + disk_folders.bucket('m7.mdl')
        layout_plan.plan_compact(rows, headroom_mib=1)
        for entry in (where, where.upper().replace('ID1', 'id1') + '/x.txt'):
            with self.assertRaisesRegex(ValueError, 'name of a subfolder'):
                layout_plan.plan_compact(dict(rows, **{entry: 1}), headroom_mib=1)

    def test_the_write_list(self):
        ops = [('dir', 'id1'), ('dir', 'id1/progs'), ('file', 'A', 'id1/progs/a.mdl'), ('file', 'B', 'id1/b.cfg')]
        where = 'id1/progs/' + disk_folders.bucket('a.mdl')
        self.assertEqual(disk_folders.split_ops(ops, ('progs/',)),
                         [('dir', 'id1'), ('dir', 'id1/progs'), ('dir', where), ('file', 'A', where + '/a.mdl'),
                          ('file', 'B', 'id1/b.cfg')])
        self.assertEqual(disk_folders.split_ops(ops, ()), ops)
        for entry in (('dir', where.upper()), ('file', 'C', where)):
            with self.assertRaisesRegex(ValueError, 'name of a subfolder'):
                disk_folders.split_ops(ops + [entry], ('progs/',))
        self.assertEqual(disk_folders.on_disk([dict(path='id1/progs/a.mdl', bytes=1), dict(path='id1/b.cfg')], ('progs/',)),
                         [dict(path='id1/progs/a.mdl', bytes=1, disk=where + '/a.mdl'), dict(path='id1/b.cfg')])


@unittest.skipUnless(AMITOOLS and XDFTOOL, 'needs amitools')
class SmallImageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.boot = self.tmp / 'boot'
        self.tree = payload(self.boot)

    def write(self, name='p.hdf'):
        import world_volumes
        part = self.tmp / name
        with patch.dict(os.environ, {'AMIWIND_PASS_CACHE': ''}):
            world_volumes.write_boot_partition(XDFTOOL, part, self.boot, 8)
        return part

    def volume(self, part):
        from amitools.fs.ADFSVolume import ADFSVolume
        from amitools.fs.blkdev.BlkDevFactory import BlkDevFactory
        device = BlkDevFactory().open(str(part), read_only=True)
        self.addCleanup(device.close)
        volume = ADFSVolume(device)
        volume.open()
        return volume

    def test_every_lookup_is_short_and_every_file_is_where_the_engine_looks(self):
        from amitools.fs.FSString import FSString
        import ffs_chains
        plain = ffs_chains.buffer_plan(self.write('plain.hdf'))
        self.assertGreater(plain['longest'], LONGEST)
        rows = disk_folders.write_list(self.boot)
        self.assertEqual(rows, ('progs/',))
        part = self.write()
        split = ffs_chains.buffer_plan(part)
        self.assertLessEqual(split['longest'], LONGEST, split)
        self.assertEqual(split['buffers'], ffs_chains.BUFFERS_FLOOR)
        volume = self.volume(part)
        # by the engine's rule, with the list as the disk has it: the subfolder first, then the plain path
        rows = disk_folders.read_list(bytes(volume.read_file(FSString('id1/' + disk_folders.LIST_FILE))))
        plain_paths = 0
        for path, data in self.tree.items():
            written = disk_folders.disk_path(path, rows)
            plain_paths += written == path
            self.assertEqual(bytes(volume.read_file(FSString(written))), data, path)
        self.assertEqual(plain_paths, len(self.tree) - CROWD)

    def test_the_plan_counts_the_subfolders(self):
        disk_folders.write_list(self.boot)
        rows = {p.relative_to(self.boot).as_posix(): p.stat().st_size for p in self.boot.rglob('*') if p.is_file()}
        made = {disk_folders.disk_path(p, ('progs/',)).rpartition('/')[0] for p in rows}
        plan = layout_plan.plan_compact(rows, headroom_mib=1)['partitions'][0]
        with patch.dict(os.environ, {disk_folders.METHOD_ENV: 'plain'}):
            before = layout_plan.plan_compact(rows, headroom_mib=1)['partitions'][0]
        self.assertEqual(plan['used_blocks'] - before['used_blocks'], len([p for p in made if p.count('/') == 2
                                                                         and len(p.rsplit('/', 1)[1]) == 2]))
        self.assertEqual(before['largest_directory'], dict(path='id1/progs', entries=CROWD))
        # the boot partition as written has exactly the free blocks the plan gives one of its size
        self.assertEqual(self.volume(self.write()).bitmap.get_num_free() * 512, layout_plan.free_bytes(8, plan['used_blocks']))

    def test_the_drive_is_read_back_at_the_paths_on_the_disk(self):
        import world_volumes
        disk_folders.write_list(self.boot)
        rows = disk_folders.staged_rows(self.boot)
        part = self.write()
        files = [dict(path=p.relative_to(self.boot).as_posix(), bytes=p.stat().st_size,
                      sha256=hashlib.sha256(p.read_bytes()).hexdigest())
                 for p in sorted(self.boot.rglob('*')) if p.is_file()]
        rdbtool = shutil.which('rdbtool') or TOOLS / 'rdbtool'
        plans = world_volumes.plan_drives(world_volumes.planned_partition('DH0', files, 'AMIWIND') | {'bytes': 8 << 20}, [],
                                          name=lambda index: 'game.hdf')
        out = self.tmp / 'out'
        out.mkdir()
        layout, drives, _ = world_volumes.assemble_drives(rdbtool, plans, out, part, disk_folders.on_disk(files, rows))
        self.assertEqual((layout[0]['files'], layout[0]['readback'], drives[0]['readback']), (len(files), 'passed', 'passed'))
        out2 = self.tmp / 'out2'
        out2.mkdir()
        with self.assertRaises(Exception):        # the plain paths are not on the disk
            world_volumes.assemble_drives(rdbtool, plans, out2, part, files)


@unittest.skipIf(os.name == 'nt', 'native fixtures run on Linux, including the Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a host C compiler is required')
class EngineTests(unittest.TestCase):
    """The engine's own search (common.c) over a folder laid out by tools/disk_folders.py."""

    def test_the_engine_finds_every_file_where_the_tool_puts_it(self):
        rows = ('doors-', 'progs/')
        with tempfile.TemporaryDirectory() as tmp:
            scratch = Path(tmp)
            game = scratch / 'game'
            once.game_file(game, disk_folders.place('progs/m0007.mdl', rows), 3000)
            once.game_file(game, 'progs/loose.mdl', 700)
            once.game_file(game, 'progs/body/b.mdl', 900)
            once.game_file(game, 'PROGS/%s/M0007.MDL' % disk_folders.bucket('m0007.mdl'), 3000)
            (game / 'mod/progs').mkdir(parents=True)
            (game / 'mod/progs/m0007.mdl').write_bytes(b'm' * 50)
            (game / 'id1' / disk_folders.LIST_FILE).write_text(disk_folders.list_text(rows), newline='\n')
            names = ['%s%s%d.%s' % (base, stem, n * 37, ext) for base in ('progs/', 'Progs/', 'doors-', 'progs/body/', 'maps/', '')
                     for stem in ('a_', 'NP', 'sl0', '\xe4') for ext in ('mdl', 'BSP') for n in range(60)]
            names += ['progs/', 'doors-', 'doors-sub/x.txt', 'progs', 'progs/' + 'n' * 100]
            (scratch / 'names').write_text(''.join('%s\t%s\n' % (n, disk_folders.place(n, rows)) for n in names),
                                           encoding='latin-1', newline='\n')
            out = once.run_search(self, scratch, (game, scratch / 'names'))
        self.assertIn('%d names where the disk has them' % len(names), out)
        self.assertIn('file folders ok', out)

    def test_the_engine_and_the_tool_keep_the_same_limits(self):
        common = once.source('common.c')
        for line in ('#define COM_FOLDER_FILE "%s"' % disk_folders.LIST_FILE, '#define COM_FOLDER_ROWS %d' % disk_folders.MAX_ROWS,
                     '#define COM_FOLDER_PREFIX %d' % disk_folders.MAX_PREFIX, 'strcmp (line, "%s")' % disk_folders.HEADER):
            self.assertIn(line, common)


if __name__ == '__main__':
    unittest.main()
