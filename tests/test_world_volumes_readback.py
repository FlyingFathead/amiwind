# SPDX-License-Identifier: GPL-3.0-only
"""Parallel drive readback (world_volumes.verify_combined) equals the serial receipt; and the readback refuses a drive
whose partition table would not start it as planned (require_boot_order, HDF-BOOT-NO-FLOPPY-SCAN-77)."""
import hashlib
import importlib.util
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
from boot_order import HDF_BOOT_PRIORITY  # noqa: E402
TOOLS = Path(sys.executable).parent
XDFTOOL = shutil.which('xdftool') or (TOOLS / 'xdftool' if (TOOLS / 'xdftool').is_file() else None)
RDBTOOL = shutil.which('rdbtool') or (TOOLS / 'rdbtool' if (TOOLS / 'rdbtool').is_file() else None)
BOOT = ('bootable=1', 'pri=%d' % HDF_BOOT_PRIORITY)


@unittest.skipUnless(importlib.util.find_spec('amitools') and XDFTOOL and RDBTOOL, 'needs amitools (xdftool, rdbtool)')
class ReadbackTests(unittest.TestCase):
    def partition(self, root, count=9):
        files, command = [], [str(XDFTOOL), str(root / 'part.hdf'), 'create', 'size=4Mi', '+', 'format', 'TEST', 'ffs',
                              '+', 'makedir', 'id1']
        for index in range(count):
            raw = bytes([index]) * (3000 + 1500 * index)
            (root / f'f{index}.bin').write_bytes(raw)
            command += ['+', 'write', str(root / f'f{index}.bin'), f'id1/f{index}.bin']
            files.append(dict(path=f'id1/f{index}.bin', bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
        from amiga_fs import check_image
        check_image(root / 'part.hdf', normalize=True)  # as the image step does before packing
        return root / 'part.hdf', files

    def drive(self, root, count=9):
        part, files = self.partition(root, count)
        subprocess.run([str(RDBTOOL), str(root / 'drive.hdf'), 'create', 'chs=129,1,64', '+', 'init',
                        '+', 'addimg', str(part), 'name=DH0', *BOOT], check=True, stdout=subprocess.DEVNULL)
        return root / 'drive.hdf', [dict(partition='DH0', volume='TEST', files=files)]

    def test_sliced_parallel_readback_equals_serial(self):
        import world_volumes
        with tempfile.TemporaryDirectory() as temp:
            hdf, partitions = self.drive(Path(temp))
            serial = world_volumes.verify_combined(hdf, partitions, jobs=1)
            with patch.object(world_volumes, 'READBACK_CHUNK', 2):
                sliced = world_volumes.verify_combined(hdf, partitions, jobs=1)
                parallel = world_volumes.verify_combined(hdf, partitions, jobs=3)
                partitions[0]['files'][5]['sha256'] = '0' * 64
                with self.assertRaisesRegex(ValueError, 'readback mismatch: id1/f5.bin'):
                    world_volumes.verify_combined(hdf, partitions, jobs=3)
        self.assertEqual(serial, sliced)
        self.assertEqual(serial, parallel)
        self.assertEqual(serial[0]['files'], 9)
        self.assertTrue(serial[0]['highest_file'].startswith('id1/f'))

    def test_the_readback_judges_the_boot_fields_as_written(self):
        """Drives that differ only in one boot field of their partition table, the same two partitions (a boot
        partition and a data partition, the same contents) in each: the drive as the image step writes it passes,
        each change on its own is refused, in the serial and in the sliced, parallel readback."""
        import world_volumes
        cases = {   # name: (DH0 options, DH1 options, the refusal)
            'as written': (BOOT, ('bootable=0',), None),
            'DH0 at priority 0': (('bootable=1', 'pri=0'), ('bootable=0',), 'DH0: boot priority 0, planned %d'
                                  % HDF_BOOT_PRIORITY),
            'DH0 at priority 5': (('bootable=1', 'pri=5'), ('bootable=0',), 'DH0: boot priority 5'),
            'DH0 not bootable': (('bootable=0', 'pri=%d' % HDF_BOOT_PRIORITY), ('bootable=0',), 'DH0: not marked bootable'),
            'DH0 not mounted': (BOOT + ('automount=0',), ('bootable=0',), 'DH0: marked not to mount'),
            'a bootable data partition': (BOOT, ('bootable=1',), 'DH1: a data partition marked bootable'),
            'a data partition not mounted': (BOOT, ('bootable=0', 'automount=0'), 'DH1: marked not to mount'),
        }
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            part, files = self.partition(root)
            partitions = [dict(partition='DH0', volume='TEST', files=files),
                          dict(partition='DH1', volume='TEST', files=files)]
            receipts = {}
            for n, (name, (dh0, dh1, refusal)) in enumerate(cases.items()):
                hdf = root / ('drive-%d.hdf' % n)
                subprocess.run([str(RDBTOOL), str(hdf), 'create', 'chs=257,1,64', '+', 'init',
                                '+', 'addimg', str(part), 'name=DH0', *dh0, '+', 'addimg', str(part), 'name=DH1', *dh1],
                               check=True, stdout=subprocess.DEVNULL)
                for how, chunk, jobs in (('serial', world_volumes.READBACK_CHUNK, 1), ('sliced', 2, 3)):
                    with self.subTest(name, readback=how), patch.object(world_volumes, 'READBACK_CHUNK', chunk):
                        if refusal is None:
                            receipts[how] = world_volumes.verify_combined(hdf, partitions, jobs=jobs)
                        else:
                            with self.assertRaisesRegex(ValueError, 'would not start as planned: .*' + refusal):
                                world_volumes.verify_combined(hdf, partitions, jobs=jobs)
        self.assertEqual(receipts['serial'], receipts['sliced'])
        dh0, dh1 = receipts['serial']
        self.assertEqual((dh0['boot_priority'], dh0['rdb_flags'] & 3), (HDF_BOOT_PRIORITY, world_volumes.RDB_BOOTABLE))
        self.assertEqual(dh1['rdb_flags'] & 3, 0)

    def test_no_boot_fields_read_back_is_no_pass(self):
        import world_volumes
        good = [dict(partition='DH0', boot_priority=HDF_BOOT_PRIORITY, rdb_flags=world_volumes.RDB_BOOTABLE),
                dict(partition='DH1', boot_priority=0, rdb_flags=0)]
        world_volumes.require_boot_order('drive.hdf', good)
        for missing in (dict(good[0], rdb_flags=None), dict(good[0], boot_priority=None),
                        {k: v for k, v in good[0].items() if k != 'rdb_flags'}):
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, 'DH0: no boot flags or boot priority'):
                world_volumes.require_boot_order('drive.hdf', [missing, good[1]])
        for missing in (dict(good[1], rdb_flags=None), dict(good[1], boot_priority=None),
                        {k: v for k, v in good[1].items() if k != 'boot_priority'}):
            with self.subTest(missing=missing), self.assertRaisesRegex(ValueError, 'DH1: no boot flags or boot priority'):
                world_volumes.require_boot_order('drive.hdf', [good[0], missing])

    def table_drive(self, root, tag, members):
        """A drive of the same partition (PART) MEMBERS times, [(name, rdbtool options)], in that order."""
        made = self.__dict__.setdefault('made', {})
        if root not in made:
            made[root] = self.partition(root)
        part, files = made[root]
        hdf = root / ('drive-%s.hdf' % tag)
        command = [str(RDBTOOL), str(hdf), 'create', 'chs=%d,1,64' % (128 * len(members) + 1), '+', 'init']
        for name, options in members:
            command += ['+', 'addimg', str(part), 'name=' + name, *options]
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
        return hdf, files

    def test_the_whole_partition_table_is_judged(self):
        """A drive with a partition beyond the plan, or a name twice, is refused although every planned partition
        reads back well, in the serial and in the sliced, parallel readback (the asked-for names alone are not
        the drive)."""
        import world_volumes
        cases = {   # name: (the drive's partitions, the planned names, the refusal)
            'an extra bootable partition at priority 7': ([('DH0', BOOT), ('DH1', ('bootable=1', 'pri=7'))], ['DH0'],
                                                          'DH1 in the partition table, not in the plan'),
            'an extra data partition': ([('DH0', BOOT), ('DH1', ('bootable=0',))], ['DH0'],
                                        'DH1 in the partition table, not in the plan'),
            'the boot partition twice': ([('DH0', BOOT), ('DH0', ('bootable=1', 'pri=7'))], ['DH0'],
                                         'DH0 twice in the partition table'),
            'an extra partition beside a data drive': ([('DH1', ('bootable=0',)), ('DH2', ('bootable=1', 'pri=7'))],
                                                       ['DH1'], 'DH2 in the partition table, not in the plan'),
        }
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for n, (name, (members, planned, refusal)) in enumerate(cases.items()):
                hdf, files = self.table_drive(root, n, members)
                partitions = [dict(partition=p, volume='TEST', files=files) for p in planned]
                for how, chunk, jobs in (('serial', world_volumes.READBACK_CHUNK, 1), ('sliced', 2, 3)):
                    with self.subTest(name, readback=how), patch.object(world_volumes, 'READBACK_CHUNK', chunk), \
                            self.assertRaisesRegex(ValueError, 'does not hold its planned partitions: .*' + refusal):
                        world_volumes.verify_combined(hdf, partitions, jobs=jobs)

    def test_a_data_only_drive_passes(self):
        """A second drive of data partitions only (none bootable) is a legitimate drive: it reads back and passes."""
        import world_volumes
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for n, members in enumerate(([('DH1', ('bootable=0',))],
                                         [('DH1', ('bootable=0',)), ('DH2', ('bootable=0', 'pri=0'))])):
                hdf, files = self.table_drive(root, 'data%d' % n, members)
                partitions = [dict(partition=name, volume='TEST', files=files) for name, _ in members]
                receipts = {}
                for how, chunk, jobs in (('serial', world_volumes.READBACK_CHUNK, 1), ('sliced', 2, 3)):
                    with patch.object(world_volumes, 'READBACK_CHUNK', chunk):
                        receipts[how] = world_volumes.verify_combined(hdf, partitions, jobs=jobs)
                self.assertEqual(receipts['serial'], receipts['sliced'])
                self.assertEqual([r['rdb_flags'] & 3 for r in receipts['serial']], [0] * len(members))

    def test_the_plan_and_the_table_hold_the_same_names(self):
        import world_volumes
        table = [dict(partition='DH0'), dict(partition='DH1')]
        world_volumes.require_partition_table('drive.hdf', table, ['DH1', 'DH0'])    # order is not a membership
        for planned, refusal in ((['DH0', 'DH1', 'DH2'], 'DH2 planned, not in the partition table'),
                                 (['DH0', 'DH1', 'DH1'], 'DH1 planned twice'),
                                 (['DH0'], 'DH1 in the partition table, not in the plan')):
            with self.subTest(planned=planned), self.assertRaisesRegex(ValueError, refusal):
                world_volumes.require_partition_table('drive.hdf', table, planned)


if __name__ == '__main__':
    unittest.main()
