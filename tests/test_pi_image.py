"""The Pi boot image tool (tools/pi_image, docs/PI_BOOT_IMAGE.md): the lessons of the first stick stay in it, it
checks every download and never writes to a disk."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'tools/pi_image/make_pi_image.sh'
PRESET = ROOT / 'tools/pi_image/amiwind.uae'


def preset():
    return dict(line.split('=', 1) for line in PRESET.read_text(encoding='utf-8').splitlines()
                if '=' in line and not line.startswith('#'))


class PiImageTests(unittest.TestCase):
    def test_script_is_valid_bash(self):
        if not shutil.which('bash'):
            self.skipTest('no bash here')
        subprocess.run(['bash', '-n', str(SCRIPT)], check=True)

    def test_preset_keeps_the_jit_on(self):
        p = preset()
        # cycle-exact switches the JIT off; above 16384 Amiberry reads 0 (JIT off); indirect is 26x slower on FPU code
        for key in ('cycle_exact', 'cpu_cycle_exact', 'cpu_memory_cycle_exact', 'blitter_cycle_exact', 'cpu_compatible'):
            self.assertEqual(p[key], 'false', key)
        self.assertEqual(p['cachesize'], '16384')
        self.assertEqual(p['compfpu'], 'true')
        for key in ('comp_trustbyte', 'comp_trustword', 'comp_trustlong', 'comp_trustnaddr'):
            self.assertEqual(p[key], 'direct', key)

    def test_preset_stays_safe(self):
        p = preset()
        self.assertEqual(p['cpu_threaded'], 'false')  # SPRITE-BAD-TYPE-THREADED-56
        self.assertGreaterEqual(int(p['z3mem_size']), 32)  # 32 MB Fast RAM is the minimum
        self.assertIn('/opt/amiwind/current.hdf', p['hardfile2'])
        self.assertEqual(p['kickstart_rom_file'], '/opt/amiwind/data/kick.rom')

    def test_downloads_are_checked_and_no_disk_is_written(self):
        s = SCRIPT.read_text(encoding='utf-8')
        self.assertIn('set -euo pipefail', s)
        self.assertIn('.sha256', s)             # Raspberry Pi OS against its published sum
        self.assertIn('SHA256SUMS', s)          # Amiberry against its release's sums
        self.assertNotIn('of=/dev', s)          # never dd to a device
        self.assertNotIn('force_turbo=1', s)
        for lesson in ('libegl1', 'libegl-mesa0', 'libgles2', 'video=HDMI-A-1:', 'RuntimeWatchdogSec',
                       'getty@tty2', 'id -u amiwind'):
            self.assertIn(lesson, s, lesson)
        self.assertIn('sort -V', (PRESET.parent / 'clean/amiwind-start').read_text(encoding='utf-8'))

    def test_no_first_boot_ssh_banner(self):
        # PI-STICK-LOGIN-NOISE-58: Raspberry Pi OS's first-boot wizard leaves a Banner in sshd_config.d that tells
        # every SSH login "SSH may not work until a valid user has been set up"; with our key-only user it is wrong
        # and buries the real output, so the image leaves it out
        s = SCRIPT.read_text(encoding='utf-8')
        wizard = s.index('systemctl disable userconfig.service')
        self.assertIn('rm -f "$R/etc/ssh/sshd_config.d/rename_user.conf"', s[wizard:wizard + 400])

    def test_serial_preset_and_both_boot_paths(self):
        self.assertEqual(preset().get('serial_port'), 'TCP://127.0.0.1:1234')
        boot = PRESET.parent / 'clean' / 'amiwind-start'
        startup = boot.read_text(encoding='utf-8')
        personal = SCRIPT.read_text(encoding='utf-8')
        clean = (PRESET.parent / 'build_clean_image.py').read_text(encoding='utf-8')
        self.assertIn('install -m 755 "$HERE/clean/amiwind-start"', personal)
        self.assertIn('ExecStartPre=+/usr/local/bin/amiwind-start --personal', personal)
        self.assertIn('ExecStartPre=+/usr/local/bin/amiwind-start',
                      (boot.parent / 'amiwind.service').read_text(encoding='utf-8'))
        self.assertIn('CONF=/home/amiwind/.config/amiberry/conf/default.uae', startup)
        self.assertIn('! serial_ok "$CONF" cable', startup)
        self.assertIn('Local serial configured', startup)
        self.assertLess(personal.index('--check-serial'), personal.index('W=$OUT/work'))
        self.assertLess(clean.index('--check-serial'), clean.index('hdf_sha = sha256(hdf)'))
        if not shutil.which('bash') or not shutil.which('awk'):
            self.skipTest('needs bash and awk')
        subprocess.run(['bash', '-n', str(boot)], check=True)
        original = PRESET.read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'default.uae'

            def accepts(text):
                path.write_text(text, encoding='utf-8', newline='\n')
                return subprocess.run(['bash', str(boot), '--check-serial', str(path)]).returncode == 0

            for mb in (32, 64, 128, 256):
                self.assertTrue(accepts(original.replace('z3mem_size=32', 'z3mem_size=%d' % mb)))
            for addr in ('0.0.0.0:1234', '192.0.2.1:1234', '[::]:1234', '127.0.0.1:1234/wait', 'localhost:1234'):
                self.assertFalse(accepts(original.replace('127.0.0.1:1234', addr)), addr)
            for key in ('serial_port', 'serial_translate', 'serial_hardware_ctsrts', 'serial_on_demand'):
                line = next(s for s in original.splitlines() if s.startswith(key + '='))
                self.assertFalse(accepts(original.replace(line, '')))
                self.assertFalse(accepts(original + '\n' + line + '\n'))
            self.assertFalse(accepts(original + '\n Amiberry.Serial_Port = TCP://0.0.0.0:1234\n'))
            self.assertFalse(accepts(original + '\nserial_port.utf8=TCP://0.0.0.0:1234\n'))
            self.assertFalse(accepts(original.replace('serial_translate=disabled', 'serial_translate=crlf_cr')))

    def test_a_usb_serial_adapter_is_taken_at_the_start_only(self):
        # the cable between two machines: the installed preset may name a USB serial adapter; the makers' template may
        # not, and no network address but the loopback one is taken anywhere
        boot = PRESET.parent / 'clean' / 'amiwind-start'
        text = boot.read_text(encoding='utf-8')
        for name in ('clean/amiwind-firstboot', 'make_pi_image.sh'):       # who may open /dev/ttyUSB0 on Raspberry Pi OS
            lines = (PRESET.parent / name).read_text(encoding='utf-8').splitlines()
            made = next(i for i, s in enumerate(lines) if 'useradd -m' in s)
            self.assertIn('usermod -aG ', lines[made + 1], name)           # its own line: a user who is there gets them too
            self.assertNotIn('||', lines[made + 1], name)
            self.assertIn('dialout', lines[made + 1].split(' -aG ')[1].split()[0].split(','), name)
        if not shutil.which('bash') or not shutil.which('awk'):
            self.skipTest('needs bash and awk')
        original = PRESET.read_text(encoding='utf-8')
        with tempfile.TemporaryDirectory() as folder:
            dev = Path(folder) / 'dev'
            (dev / 'serial' / 'by-id').mkdir(parents=True)
            (dev / 'ttyUSB0').symlink_to('/dev/null')                      # a character device
            (dev / 'serial' / 'by-id' / 'usb-FTDI_FT232R_A1-if00-port0').symlink_to('../../ttyUSB0')
            (dev / 'mem').symlink_to('/dev/null')
            (dev / 'ttyUSB1').write_text('a file\n', encoding='utf-8')
            self.assertEqual(text.count('\nDEV=/dev\n'), 1)
            script, path = Path(folder) / 'amiwind-start', Path(folder) / 'default.uae'
            script.write_text(text.replace('\nDEV=/dev\n', '\nDEV=%s\n' % dev), encoding='utf-8', newline='\n')

            def answer(preset_text, how='--check-serial-start'):
                path.write_text(preset_text, encoding='utf-8', newline='\n')
                return subprocess.run(['bash', str(script), how, str(path)]).returncode

            def port(value):
                return original.replace('serial_port=TCP://127.0.0.1:1234', 'serial_port=' + value)

            self.assertEqual(answer(original), 0)
            for name in ('ttyUSB0', 'serial/by-id/usb-FTDI_FT232R_A1-if00-port0'):
                self.assertEqual(answer(port('%s/%s' % (dev, name))), 0, name)
                self.assertNotEqual(answer(port('%s/%s' % (dev, name)), '--check-serial'), 0, name)   # the makers
            self.assertEqual(answer(port('%s/ttyUSB0' % dev).replace('\n', '\r\n')), 0)
            for name in ('ttyUSB1', 'ttyUSB7', 'ttyACM0', 'serial/by-id/usb-gone'):
                self.assertEqual(answer(port('%s/%s' % (dev, name))), 2, name)     # no character device there
            for value in ('%s/serial/by-id/.' % dev, '%s/serial/by-id/..' % dev, '%s/serial/by-id/' % dev, '%s/mem' % dev, '%s/null' % dev, '%s/ttyUSB0/../mem' % dev, '%s/serial/by-id/../../mem' % dev,
                          '%s/ttyUSB' % dev, '%s/ttyUSB0 ' % dev, ' %s/ttyUSB0' % dev, 'ttyUSB0', 'COM1', '', '%s/' % dev,
                          'TCP://0.0.0.0:1234', 'TCP://192.0.2.1:1234', 'TCP://[::]:1234', 'TCP://127.0.0.1:1234/wait',
                          'TCP://localhost:1234', 'TCP://127.0.0.1:1235'):
                self.assertEqual(answer(port(value)), 1, value)
            good = port('%s/ttyUSB0' % dev)
            line = 'serial_port=%s/ttyUSB0' % dev
            for bad in (good + '\n' + line + '\n', good + '\nserial_port=TCP://0.0.0.0:1234\n',
                        good + '\nAmiberry.serial_port=%s/ttyUSB0\n' % dev, good.replace(line, line.upper()),
                        good.replace('serial_on_demand=true', 'serial_on_demand=false'),
                        good.replace('serial_translate=disabled', 'serial_translate=' + str(dev) + '/ttyUSB0')):
                self.assertEqual(answer(bad), 1, bad[-120:])

    def test_the_start_waits_in_place_for_what_is_missing(self):
        # systemd gives up after three failed starts in two minutes: a cable or a drive that comes later was then never
        # seen. Both images wait inside the one start, however long, and a preset that is not allowed still ends it
        for service in ((PRESET.parent / 'clean' / 'amiwind.service').read_text(encoding='utf-8'),
                        SCRIPT.read_text(encoding='utf-8')):
            part = service[service.index('[Service]'):service.index('[Install]')]
            self.assertIn('\nTimeoutStartSec=infinity\n', part)
            self.assertLess(part.index('TimeoutStartSec=infinity'), part.index('ExecStartPre='))
        if not shutil.which('bash') or not shutil.which('awk'):
            self.skipTest('needs bash and awk')
        text = (PRESET.parent / 'clean' / 'amiwind-start').read_text(encoding='utf-8')
        original = PRESET.read_text(encoding='utf-8')
        for mode in ([], ['--personal']):
            for late in ('adapter', 'rom', 'image', 'preset'):
                with self.subTest(mode=mode, late=late), tempfile.TemporaryDirectory() as folder:
                    base = Path(folder)
                    dev, data, tools = base / 'dev', base / 'data', base / 'tools'
                    for part in (dev, data, tools):
                        part.mkdir()
                    wanted = original.replace('serial_port=TCP://127.0.0.1:1234', 'serial_port=%s/ttyUSB0' % dev)
                    if late == 'preset':
                        wanted = wanted.replace('/ttyUSB0', '/mem')
                    (base / 'default.uae').write_text(wanted, encoding='utf-8', newline='\n')
                    come = {'adapter': 'ln -s /dev/null "%s/ttyUSB0"' % dev, 'rom': ': > "%s/kick.rom"' % data,
                            'image': ': > "%s/AmiWind-v0.0.78.hdf"' % data}
                    for name, how in come.items():
                        if name != late:
                            subprocess.run(['bash', '-c', how], check=True)
                    # the clock is the sleeps asked for; what is late comes once 130 s of them have gone by
                    (tools / 'sleep').write_text(
                        '#!/bin/bash\nt=$(( $(cat "%s/t" 2>/dev/null || echo 0) + $1 )); echo $t > "%s/t"\n'
                        'if [ $t -ge 130 ] && [ $(( t - $1 )) -lt 130 ]; then %s; fi\n[ $t -lt 1000 ] || kill $PPID\n'
                        % (base, base, come.get(late, ':')), encoding='utf-8', newline='\n')
                    (tools / 'sleep').chmod(0o755)
                    script = base / 'amiwind-start'
                    changed = text
                    for old, new in (('\nDEV=/dev\n', '\nDEV=%s\n' % dev),
                                     ('\nCONF=/home/amiwind/.config/amiberry/conf/default.uae\n',
                                      '\nCONF=%s/default.uae\n' % base),
                                     ('\nT=/dev/tty1; D=/opt/amiwind/data\n', '\nT=%s/screen; D=%s\n' % (base, data)),
                                     (' > "$T"; }', ' >> "$T"; }'),
                                     (' /opt/amiwind/current.hdf\n', ' %s/current.hdf\n' % base)):
                        self.assertEqual(changed.count(old), 1, old)
                        changed = changed.replace(old, new)
                    script.write_text(changed, encoding='utf-8', newline='\n')
                    (base / 'screen').write_text('', encoding='utf-8')
                    ran = subprocess.run(['bash', str(script)] + mode, capture_output=True, text=True, timeout=60,
                                         env={'PATH': '%s:/usr/bin:/bin' % tools})
                    screen = (base / 'screen').read_text(encoding='utf-8')
                    if late == 'preset':                                    # refused at once, nothing waited for
                        self.assertEqual(ran.returncode, 1, ran.stderr)
                        self.assertFalse((base / 't').exists())
                        self.assertIn('Check default.uae', screen)
                        continue
                    self.assertEqual(ran.returncode, 0, ran.stderr)
                    self.assertEqual(screen.count('checking again every 10 s'), 13)
                    self.assertEqual((base / 't').read_text().strip(), '132')          # 13 looks, and the start line's 2 s
                    self.assertIn('Starting AmiWind v0.0.78', screen)
                    self.assertIn('Serial cable configured at %s/ttyUSB0' % dev, screen)
                    self.assertTrue((base / 'current.hdf').is_symlink())

    def test_doc_warns_about_the_overclock(self):
        d = (ROOT / 'docs/PI_BOOT_IMAGE.md').read_text(encoding='utf-8')
        self.assertIn('⚠️ **AmiWind is measured on a Pi 4 at 2.0 GHz, and the image runs a Pi 4 at 2.0 GHz by default.**', d)
        s = SCRIPT.read_text(encoding='utf-8')
        self.assertIn('OVERCLOCK=1', s)       # the maintainer: the 2.0 GHz setting is the Pi 4 default
        self.assertIn('[pi4]', s)              # only a Pi 4 takes it
        self.assertIn('heatsink **and** a fan', d)
        self.assertIn('never share it', d)


if __name__ == '__main__':
    unittest.main()
