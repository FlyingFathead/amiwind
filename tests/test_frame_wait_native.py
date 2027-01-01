"""FRAME-WAIT-COUNTERS-59: per-frame disk, c2p and vbl wait counters (engine/aga/src/aw_spike.h)."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'engine/aga/src'


@unittest.skipIf(os.name == 'nt', 'native fixtures run in the Linux Docker gate')
@unittest.skipUnless(shutil.which('cc'), 'a Linux C compiler is required')
class FrameWaitNativeTests(unittest.TestCase):
    def test_nested_disk_calls_count_once(self):
        with tempfile.TemporaryDirectory() as scratch:
            exe = Path(scratch) / 'frame-wait-check'
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-I' + str(SOURCE),
                                    str(ROOT / 'tests/aga_frame_wait_test.c'), '-o', str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn('frame wait counters ok', run.stdout)

    def test_a_seek_to_where_a_read_only_stream_stands_is_kept(self):
        """ROOM-FIRST-LOAD-SLOW-67 (fix 3): the engine's C library drops its buffer and asks the file system on every
        fseek, the place the stream stands at included. The wrapper keeps those (counted), passes every other seek on,
        and with aw_seek_same 0 passes every one on; every read after a kept seek gets the file's own bytes."""
        with tempfile.TemporaryDirectory() as scratch:
            exe = Path(scratch) / 'seek-same-check'
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Werror', '-I' + str(SOURCE),
                                    str(ROOT / 'tests/aga_seek_same_test.c'), '-o', str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            run = subprocess.run([str(exe), str(Path(scratch) / 'seek-same.bin')], capture_output=True, text=True,
                                 timeout=30)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn('switch on: 2 seeks reached the library, 2 asked, 4 kept', run.stdout)
            self.assertIn('switch off: 3 seeks reached the library, 3 asked, 0 kept', run.stdout)
            self.assertIn('seek same ok', run.stdout)

    def test_a_run_of_long_frames_is_summed_up(self):
        """CONSOLE-LONG-FRAME-FLOOD-76: an isolated long frame prints whole and nothing more (ARRIVAL-LONG-FRAME-DEV6-59);
        a run prints its first frame whole, a summary line every 5 s and a closing line (32 frames of 500 to 750 ms:
        6 console lines, not 64); another map, a hitch of twice the run's worst and a frame chim spikes asked for
        print whole."""
        with tempfile.TemporaryDirectory() as scratch:
            exe = Path(scratch) / 'long-frame-check'
            built = subprocess.run(['cc', '-std=gnu89', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined',
                                    '-fno-sanitize-recover=all', '-I' + str(SOURCE),
                                    str(ROOT / 'tests/aga_longframe_test.c'), str(SOURCE / 'aw_longframe_rules.c'),
                                    '-o', str(exe)],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn('long frame runs ok', run.stdout)


class FrameWaitSourceTests(unittest.TestCase):
    def read(self, name):
        return (SOURCE / name).read_text(encoding='utf-8', errors='replace')

    def test_wait_sites_are_timed(self):
        self.assertIn('AW_WAIT_END (AW_WAIT_C2P', self.read('vid_amiga.c'))
        self.assertIn('AW_WAIT_END (AW_WAIT_VBL', self.read('vid_amiga.c'))
        self.assertIn('AW_DISK_END (disk_t0)', self.read('common.c'))
        # quakedef.h asks for the wrappers; aw_spike.h (the timing header, BUILD-ENGINE-SOURCE-KEY-BROAD-36) has them
        quakedef = self.read('quakedef.h')
        self.assertIn('#define AW_DISKWAIT_WRAPPED\n#include "aw_spike.h"', quakedef)
        wrapped = self.read('aw_spike.h').split('#if defined(AW_DISKWAIT_WRAPPED)', 1)[1]
        for name in ('fopen', 'fread', 'fseek'):
            self.assertIn('#define %s(' % name, wrapped)

    def test_seek_same_asks_the_library_and_has_a_switch(self):
        # ROOM-FIRST-LOAD-SLOW-67 (fix 3): on the Amiga only a stream the C library opened read-only, whose position it
        # knows without asking and with no pushed-back byte, keeps a seek; aw_seek_same 0 passes every one on
        header = self.read('aw_spike.h')
        self.assertIn('#define AW_SEEK_KNOWN(f)\t(((f)->_flags & (__SOFF | __SWR | __SRW)) == __SOFF '
                      '&& !(f)->_ub._base)', header)
        # FILE-LOOKUPS-FEWER-SHORTER-79: and a place its buffer holds (tests/aga_seek_buffer_test.c)
        self.assertIn('if(aw_seek_same && whence==SEEK_SET && AW_SEEK_KNOWN(f) && !feof(f) && !ferror(f) &&\n'
                      '       (ftell(f)==offset || AW_SEEK_BUFFERED(f,offset))){aw_seeks_kept++;return 1;}', header)
        wrapped = header.split('#if defined(AW_DISKWAIT_WRAPPED)', 1)[1]
        self.assertIn('r=AW_SeekKept(f,offset,whence)?0:AW_LibrarySeek(f,offset,whence);', wrapped)
        # every other seek of a read-only stream is made from the sector's start, with the switch on (aga_seek_sector_test.c)
        self.assertIn('return aw_seek_same && AW_SEEK_STRAIGHT(f,whence==SEEK_SET?offset:-1);', header)
        trace = self.read('aw_loadtrace.c')
        self.assertIn('#define AW_SEEK_SAME_BODY', trace)
        self.assertIn('static cvar_t seeksame_cvar = {"aw_seek_same", "1"};', trace)
        self.assertIn('Cvar_RegisterVariable (&seeksame_cvar);', trace)
        self.assertIn('aw_seek_same = seeksame_cvar.value != 0;', trace)

    def test_lines_and_report_carry_the_waits(self):
        spike = self.read('aw_spike.c')
        self.assertIn('"Long frame %d ms f%ld %s (%s):%s\\n"', spike)
        self.assertIn('"%s | %s%s%s\\n", line, waits', spike)
        self.assertIn('waits in %lu frames', spike)
        self.assertIn('{"disk", "c2p", "vbl"}', spike)

    def test_long_frame_lines_follow_the_run_rule(self):
        # CONSOLE-LONG-FRAME-FLOOD-76: the three "Long frame" lines print only when the run rule (aw_longframe.h) says
        # the frame prints whole, after the run's own line; no line prints by the frame's length alone any more; the
        # spike line of chim spikes MS keeps its own threshold
        spike = self.read('aw_spike.c')
        frame = spike[spike.index('void AW_SpikeFrame (void)'):]
        frame = frame[:frame.index('\n}\n')]
        self.assertTrue('#include "aw_longframe.h"' in spike, 'aw_spike.c does not include the run rule')
        self.assertTrue('typedef char\t\tlongrun_slots_fit[AW_SP_SLOTS <= AW_LONGRUN_SLOTS ? 1 : -1];' in spike,
                        'aw_spike.c does not check that its stages fit the run sums')
        self.assertTrue('whole = AW_LongFrameRun (&longrun, now, dt, (long)host_framecount, ms >= AW_SPIKE_LONG_MS,\n'
                        '\t\t\tthreshold > 0 && ms >= threshold, sv.active ? sv.name : "-", frame_time, slot_name, '
                        'AW_SP_SLOTS,' in frame, 'AW_SpikeFrame does not ask the run rule')
        self.assertEqual(frame.count('AW_SPIKE_LONG_MS'), 1, 'a "Long frame" line prints by the frame length alone')
        run_line = frame.index('Con_Printf ("%s\\n", runline);')
        stages = frame.index('Con_Printf ("Long frame %d ms f%ld stages:%s\\n"')
        self.assertLess(run_line, stages)
        for guard in ('if (whole)\n\t{\n\t\tchar st[200];', 'if (whole && (threshold <= 0 || ms < threshold))',
                      'if (whole && traced)'):
            self.assertTrue(guard in frame, 'a "Long frame" line without the run rule: ' + guard)
        spike_line = frame.index('Con_Printf ("%s | %s%s%s\\n", line, waits')
        self.assertTrue('if (ms >= threshold)' in frame[stages:spike_line], 'the spike line lost its own threshold')
        make = (ROOT / 'engine/aga/Makefile').read_text(encoding='utf-8')
        self.assertTrue(' aw_longframe_rules.c aw_spike.c ' in make, 'the Makefile does not build the run rule')

    def test_host_stubs_in_step(self):
        header = self.read('aw_spike.h')
        stubs = header.split('#else', 1)[1]
        for name in ('AW_DISK_BEGIN', 'AW_DISK_END', 'AW_WAIT_BEGIN', 'AW_WAIT_END'):
            self.assertIn('#define %s(' % name, header.split('#else', 1)[0])
            self.assertIn('#define %s(' % name, stubs)


if __name__ == '__main__':
    unittest.main()
