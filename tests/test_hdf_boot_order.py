# SPDX-License-Identifier: GPL-3.0-only
"""The game's hard disk image starts ahead of any floppy (HDF-BOOT-NO-FLOPPY-SCAN-77).

Kickstart starts the bootable drive with the highest boot priority, and DF0: has 5. Every emulator configuration the
tools write gives the boot drive a priority above 5 and puts no floppy image in any drive. The remote-console folder of
a test session stays at -128 (mounted, never started from). The image's own partition table gives its boot partition
the same priority, and the image step refuses a drive whose partition table reads back otherwise
(tools/boot_order.py)."""
import configparser
import contextlib
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

DF0_PRIORITY = 5          # Kickstart's own priority for DF0: (the line every boot drive must be above)
AWCTL_PRIORITY = -128     # a test session's remote-console folder: mounted, never started from
TOOLS = Path(sys.executable).parent
XDFTOOL = shutil.which('xdftool') or (TOOLS / 'xdftool' if (TOOLS / 'xdftool').is_file() else None)
RDBTOOL = shutil.which('rdbtool') or (TOOLS / 'rdbtool' if (TOOLS / 'rdbtool').is_file() else None)
AMITOOLS = importlib.util.find_spec('amitools') is not None
FLOPPY_FS_KEY = re.compile(r'(?:floppy_drive_[0-3]|df[0-3]|(?:uae_)?floppy[0-3])')
MACHINE_PRESETS = ('AmiWind-68060-A4000-FS-UAE.fs-uae', 'AmiWind-68060-FS-UAE.fs-uae',
                   'AmiWind-Measure-68040-50MHz-FS-UAE.fs-uae', 'AmiWind-Measure-68060-82MHz-FS-UAE.fs-uae',
                   'AmiWind-SlowAccelerator-FS-UAE.fs-uae')


def version():
    return (ROOT / 'VERSION').read_text(encoding='utf-8').strip()


def load_launcher():
    spec = importlib.util.spec_from_file_location('amiwind_boot_order_launcher', ROOT / 'tools/AmiWind-FS-UAE-launcher.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fs_values(text):
    """An FS-UAE configuration's [config] values (keys lower case)."""
    parser = configparser.ConfigParser(interpolation=None, delimiters=('=',), strict=True)
    parser.read_string(text)
    return {k.lower(): v for k, v in parser['config'].items()}


def hardfile_priorities(text):
    """The boot priority field of every hardfile2 line of a WinUAE / Amiberry configuration, by device name."""
    found = {}
    for line in text.splitlines():
        if line.startswith('hardfile2='):
            fields = line[len('hardfile2='):].split(',')
            # rw, DEVICE:PATH, sectors, surfaces, reserved, blocksize, BOOTPRI, filesystem, controller
            found[fields[1].split(':', 1)[0]] = int(fields[6])
    return found


def floppy_images(text):
    """The floppy images a WinUAE / Amiberry configuration puts in DF0:..DF3: (an empty value is an empty drive)."""
    return {m.group(1): m.group(2) for m in re.finditer(r'(?m)^(floppy[0-3])=(.*)$', text) if m.group(2).strip()}


class TheValueTests(unittest.TestCase):
    def test_one_value_above_df0_and_the_launcher_keeps_the_same(self):
        import boot_order
        self.assertEqual(boot_order.FLOPPY_BOOT_PRIORITY, DF0_PRIORITY)
        self.assertGreater(boot_order.HDF_BOOT_PRIORITY, DF0_PRIORITY)
        self.assertLessEqual(boot_order.HDF_BOOT_PRIORITY, 127)
        self.assertEqual(boot_order.AWCTL_BOOT_PRIORITY, AWCTL_PRIORITY)
        # the launcher runs beside the image without the source tree: its own copy, the same value
        self.assertEqual(load_launcher().HDF_BOOT_PRIORITY, boot_order.HDF_BOOT_PRIORITY)

    def test_the_launcher_alone_beside_an_image(self):
        """The launcher as the build copies it beside the image: no tools tree, no PYTHONPATH (python -I), only the
        standard library; its configuration still starts the HDF ahead of DF0 with the Workbench disk off."""
        with tempfile.TemporaryDirectory(prefix='amiwind boot order ') as tmp:
            folder = Path(tmp)
            shutil.copyfile(ROOT / 'tools/AmiWind-FS-UAE-launcher.py', folder / 'AmiWind-FS-UAE-launcher.py')
            (folder / 'AmiWind-v0.0.1.hdf').write_bytes(b'boot fixture')
            code = ('import importlib.util, json, sys\n'
                    'spec = importlib.util.spec_from_file_location("l", "AmiWind-FS-UAE-launcher.py")\n'
                    'l = importlib.util.module_from_spec(spec); spec.loader.exec_module(l)\n'
                    'text = l.configured_text("[config]\\nworkbench_disk = 1\\n", "AmiWind-v0.0.1.hdf", "k.rom")\n'
                    'print(json.dumps(dict(text=text, outside=sorted(m for m in sys.modules\n'
                    '    if m in ("boot_order", "project_version") or m.startswith("mwad")))))\n')
            result = subprocess.run([sys.executable, '-I', '-B', '-c', code], cwd=folder, capture_output=True,
                                    text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            seen = json.loads(result.stdout)
        self.assertEqual(seen['outside'], [])
        values = fs_values(seen['text'])
        self.assertGreater(int(values['hard_drive_0_priority']), DF0_PRIORITY)
        self.assertEqual(values['workbench_disk'], '0')


class FsUaeWriterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='amiwind boot order ')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.image = self.root / ('AmiWind-v%s.hdf' % version())
        self.image.write_bytes(b'boot fixture')
        self.rom = self.root / 'owned.rom'
        self.rom.write_bytes(b'rom fixture')
        self.launcher = load_launcher()

    def assertHdfFirstNoFloppy(self, text, where):
        values = fs_values(text)
        self.assertGreater(int(values.get('hard_drive_0_priority', '0')), DF0_PRIORITY,
                           '%s: hard_drive_0_priority %r, not above DF0: (%d)'
                           % (where, values.get('hard_drive_0_priority'), DF0_PRIORITY))
        floppies = {k: v for k, v in values.items() if FLOPPY_FS_KEY.fullmatch(k.replace('-', '_')) and v.strip()}
        self.assertEqual(floppies, {}, '%s: a floppy image is set for an HDF start' % where)
        # FS-UAE puts the model's Workbench disk into DF0: only when workbench_disk = 1 (unset: off)
        workbench = {k: v for k, v in values.items() if k.replace('-', '_') == 'workbench_disk'}
        self.assertIn(workbench, ({}, {'workbench_disk': '0'}), '%s: the Workbench disk goes into DF0' % where)
        return values

    def test_the_launcher_preset_and_the_current_template(self):
        template = (ROOT / 'resources/emulators' / ('AmiWind-v%s-FS-UAE.fs-uae' % version())).read_text(encoding='utf-8')
        self.assertHdfFirstNoFloppy(template, 'the current template as shipped')
        out = self.launcher.configured_text(template, self.image, self.rom)
        self.assertHdfFirstNoFloppy(out, 'the launcher over the current template')
        with contextlib.redirect_stdout(io.StringIO()):
            path = self.launcher.write_config(self.root, version(), self.image, self.rom)   # no template: PRESET
        self.assertHdfFirstNoFloppy(path.read_text(encoding='utf-8'), 'the launcher preset')

    def test_a_players_own_config_is_brought_ahead_of_df0(self):
        for before in ('[config]\nhard_drive_0 = old.hdf\nfullscreen = 1\n',
                       '[config]\nhard_drive_0 = old.hdf\nhard_drive_0_priority = 0\nfloppy_drive_0 = game.adf\n',
                       '[config]\nhard_drive_0 = old.hdf\nworkbench_disk = 1\n',
                       '[config]\nhard_drive_0 = old.hdf\nworkbench-disk = 1\n'):
            values = self.assertHdfFirstNoFloppy(self.launcher.configured_text(before, self.image, self.rom), before)
            self.assertEqual(values['hard_drive_0'], str(self.image))

    def test_the_machine_presets(self):
        for name in MACHINE_PRESETS:
            self.assertHdfFirstNoFloppy((ROOT / 'resources/emulators' / name).read_text(encoding='utf-8'), name)

    def test_run_fs_uae(self):
        import run_fs_uae
        self.assertHdfFirstNoFloppy(run_fs_uae.configuration(self.image, self.rom), 'run_fs_uae')


class BuiltImageConfigTests(unittest.TestCase):
    """tools/emulator_configs.py: the FS-UAE and WinUAE configurations beside a built image."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='amiwind boot order ')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.image = self.root / ('AmiWind-v%s.hdf' % version())
        self.image.write_bytes(b'boot fixture')
        self.world = self.root / ('AmiWind-v%s-world-01.hdf' % version())
        self.world.write_bytes(b'world fixture')
        record = dict(version=version(), hdf_file=self.image.name, hdf_files=[
            dict(file=self.image.name, bytes=self.image.stat().st_size, bootable=True, readback='passed'),
            dict(file=self.world.name, bytes=self.world.stat().st_size, bootable=False, readback='passed')])
        (self.root / 'build.json').write_text(json.dumps(record), encoding='utf-8')

    def written(self):
        import emulator_configs
        with contextlib.redirect_stdout(io.StringIO()):
            names = emulator_configs.write_configs(self.image)
        return [(self.root / name).read_text(encoding='utf-8') for name in names]

    def test_both_configs_start_the_boot_drive_ahead_of_df0(self):
        fs, win = self.written()
        values = fs_values(fs)
        self.assertGreater(int(values.get('hard_drive_0_priority', '0')), DF0_PRIORITY)
        self.assertEqual({k: v for k, v in values.items() if FLOPPY_FS_KEY.fullmatch(k) and v.strip()}, {})
        priorities = hardfile_priorities(win)
        self.assertGreater(priorities['DH0'], DF0_PRIORITY, win)
        self.assertEqual(priorities['DH1'], 0)              # a world drive: not a boot drive, unchanged
        self.assertEqual(floppy_images(win), {})
        self.assertEqual(len(re.findall(r'(?m)^floppy[0-3]=$', win)), 4)   # the drives stay, empty

    def test_a_template_floppy_image_is_never_carried_in(self):
        import emulator_configs
        fake = self.root / 'tree'
        (fake / 'tools').mkdir(parents=True)
        (fake / 'resources/emulators').mkdir(parents=True)
        shutil.copyfile(ROOT / 'tools/AmiWind-FS-UAE-launcher.py', fake / 'tools/AmiWind-FS-UAE-launcher.py')
        for suffix in ('FS-UAE.fs-uae', 'WinUAE.uae'):
            name = 'AmiWind-v%s-%s' % (version(), suffix)
            text = (ROOT / 'resources/emulators' / name).read_text(encoding='utf-8')
            if suffix == 'WinUAE.uae':
                text = re.sub(r'(?m)^floppy0=.*$', 'floppy0=/home/player/bootable.adf', text)
                text = re.sub(r'(?m)^floppy2=.*$', 'floppy2=/home/player/other.adf', text)
            (fake / 'resources/emulators' / name).write_text(text, encoding='utf-8')
        with patch.object(emulator_configs, 'ROOT', fake):
            fs, win = self.written()
        self.assertEqual(floppy_images(win), {})
        self.assertGreater(hardfile_priorities(win)['DH0'], DF0_PRIORITY)


class SessionWriterTests(unittest.TestCase):
    def test_the_engine_smoke_probe(self):
        import engine_smoke
        probe = engine_smoke.PROBE
        cfg = probe[probe.index('cat > $R/smoke.fs-uae <<CFG\n'):probe.index('\nCFG\n')]
        values = dict(re.findall(r'(?m)^([a-z0-9_]+) = (.*)$', cfg))
        self.assertGreater(int(values.get('hard_drive_0_priority', '0')), DF0_PRIORITY)
        self.assertNotRegex(cfg, r'(?m)^floppy_drive_[0-3] =')
        # the remote-console folder: mounted, never a boot drive
        self.assertIn("hard_drive_2_label = AWCTL\\nhard_drive_2_priority = %d\\n" % AWCTL_PRIORITY, probe)
        # the session tool's anchors in this probe stay as they are, once each
        for anchor in ('hard_drive_0_type = hdf\n', 'hard_drive_0_controller = ide0\n', 'floppy_drive_volume = 0\n'):
            self.assertEqual(probe.count(anchor), 1, anchor)

    def test_the_crossing_route_session(self):
        import crossing_route
        with tempfile.TemporaryDirectory(prefix='amiwind boot order ') as tmp:
            a = types.SimpleNamespace(out=tmp, display=97, fast_mb=32, kickstart='/roms/k.rom', hdf='/w/play.hdf',
                                      audio=False)
            with patch.object(crossing_route.subprocess, 'Popen') as popen, patch.object(crossing_route.time, 'sleep'):
                session = crossing_route.Session(a)
                try:
                    session.start()
                finally:
                    session.samples.close()
                    for call in popen.call_args_list:      # the log files the (not started) processes were given
                        call.kwargs['stdout'].close()
            text = (Path(tmp) / 'amiwind.fs-uae').read_text(encoding='utf-8')
        values = fs_values(text)
        self.assertEqual(values['hard_drive_0'], '/w/play.hdf')
        self.assertGreater(int(values.get('hard_drive_0_priority', '0')), DF0_PRIORITY)
        self.assertEqual((values['hard_drive_1_label'], int(values['hard_drive_1_priority'])), ('AWCTL', AWCTL_PRIORITY))
        self.assertEqual({k: v for k, v in values.items() if FLOPPY_FS_KEY.fullmatch(k) and v.strip()}, {})

    def test_the_pi_stick_configuration(self):
        text = (ROOT / 'tools/pi_image/amiwind.uae').read_text(encoding='utf-8')
        self.assertGreater(hardfile_priorities(text)['DH0'], DF0_PRIORITY)
        self.assertEqual(floppy_images(text), {})
        # named, so the emulator's own default image names (df0.adf ...) are never looked for
        self.assertEqual(sorted(re.findall(r'(?m)^(floppy[0-3])=$', text)), ['floppy0', 'floppy1', 'floppy2', 'floppy3'])

    def test_the_current_winuae_template_has_empty_drives(self):
        text = (ROOT / 'resources/emulators' / ('AmiWind-v%s-WinUAE.uae' % version())).read_text(encoding='utf-8')
        self.assertEqual(floppy_images(text), {})


def part_block(drive):
    """(flags, de_BootPri) of the first partition block (PART) of an RDB drive, read from the bytes themselves."""
    data = Path(drive).read_bytes()[:64 * 512]
    for block in range(64):
        b = data[block * 512:(block + 1) * 512]
        if b[:4] == b'PART':
            return struct.unpack_from('>I', b, 20)[0], struct.unpack_from('>i', b, 188)[0]
    raise AssertionError('no PART block in ' + str(drive))


@unittest.skipUnless(AMITOOLS and XDFTOOL and RDBTOOL, 'needs amitools (xdftool, rdbtool)')
class ImagePartitionTests(unittest.TestCase):
    """The image step writes the boot partition's priority into the partition table and refuses a drive that reads
    back otherwise: an old-style DH0 at priority 0 fails, the drive as written passes."""
    def setUp(self):
        import world_volumes
        self.W = world_volumes
        self.tmp = tempfile.TemporaryDirectory(prefix='amiwind boot order ')
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        boot = root / 'boot'
        files = {'s/startup-sequence': b'echo\n', 'id1/default.cfg': b'bind x y\n'}
        for rel, data in files.items():
            (boot / rel).parent.mkdir(parents=True, exist_ok=True)
            (boot / rel).write_bytes(data)
        self.part = root / 'boot-partition.hdf'
        with patch('builtins.print'):
            world_volumes.write_boot_partition(XDFTOOL, self.part, boot, 4)
        self.boot_files = [dict(path=rel, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                           for rel, data in sorted(files.items())]
        self.plans = [dict(file='drive.hdf', mib=self.part.stat().st_size // world_volumes.MIB,
                           members=[dict(partition='DH0', volume='AMIWIND', bytes=self.part.stat().st_size)])]
        self.root = root

    def assemble(self, out, run=None):
        out = self.root / out
        out.mkdir()
        with patch('builtins.print'):
            return out / 'drive.hdf', self.W.assemble_drives(RDBTOOL, self.plans, out, self.part, self.boot_files,
                                                             run=run)

    def test_a_boot_partition_below_df0_is_refused(self):
        def old_writer(command):     # the image step before: DH0 at boot priority 0
            command = ['pri=0' if re.fullmatch(r'pri=-?\d+', str(c)) else str(c) for c in command]
            subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
        with self.assertRaisesRegex(ValueError, 'boot priority 0'):
            self.assemble('old', run=old_writer)

    def test_the_boot_partition_as_written_starts_ahead_of_df0(self):
        def writer(command):         # the command as the image step builds it, run unchanged (quietly)
            subprocess.run([str(c) for c in command], check=True, stdout=subprocess.DEVNULL)
        drive, (layout, drives, _) = self.assemble('new', run=writer)
        flags, priority = part_block(drive)
        self.assertEqual(flags & 1, 1)                     # bootable
        self.assertGreater(priority, DF0_PRIORITY)         # the partition table itself, read from its bytes
        self.assertEqual((layout[0]['partition'], layout[0]['rdb_flags'], layout[0]['boot_priority']),
                         ('DH0', flags, priority))         # and as the read-back receipt has it
        self.assertTrue(drives[0]['bootable'])

    def two_drives(self, out, boot_first):
        """A boot drive (DH0) and a data drive (DH1, an empty FFS partition), the boot drive planned first or second."""
        out = self.root / out
        out.mkdir()
        data = out / 'data-partition.hdf'
        subprocess.run([str(XDFTOOL), str(data), 'create', 'size=4Mi', '+', 'format', 'DATA', 'ffs'], check=True,
                       stdout=subprocess.DEVNULL)
        from amiga_fs import check_image
        check_image(data, normalize=True)       # as the image step does before packing
        boot = self.plans[0]
        world = dict(file='data-drive.hdf', mib=data.stat().st_size // self.W.MIB,
                     members=[dict(partition='DH1', volume='DATA', bytes=data.stat().st_size, file=data.name, files=[])])
        plans = [boot, world] if boot_first else [world, boot]

        def writer(command):
            subprocess.run([str(c) for c in command], check=True, stdout=subprocess.DEVNULL)
        with patch('builtins.print'):
            return self.W.assemble_drives(RDBTOOL, plans, out, self.part, self.boot_files, run=writer)

    def test_a_data_drive_after_the_boot_drive(self):
        layout, drives, _ = self.two_drives('both', boot_first=True)
        # bootable as each drive's partition table reads back: the boot drive first, the data drive after it
        self.assertEqual([(d['file'], d['bootable']) for d in drives], [('drive.hdf', True), ('data-drive.hdf', False)])
        self.assertEqual([r['rdb_flags'] & 1 for r in layout], [1, 0])

    def test_the_first_drive_is_the_one_that_starts(self):
        # a plan with the data drive first: its receipt must not say bootable because of its place in the plan
        with self.assertRaisesRegex(ValueError, 'data-drive.hdf reads back not bootable, planned the boot drive'):
            self.two_drives('reversed', boot_first=False)

    def test_the_dry_run_image_writes_the_same_priority(self):
        source = (ROOT / 'tools/build_dry_run.py').read_text(encoding='utf-8')
        self.assertTrue("'name=DH0', 'bootable=1', 'pri=%d' % HDF_BOOT_PRIORITY" in source and "'pri=0'" not in source,
                        'tools/build_dry_run.py does not give DH0 the boot priority of tools/boot_order.py')


if __name__ == '__main__':
    unittest.main()
