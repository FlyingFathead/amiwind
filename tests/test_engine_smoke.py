# SPDX-License-Identifier: GPL-3.0-only
"""tools/engine_smoke.py (with its emulator-side PROBE script): the FS-UAE boot + map-load smoke (CHIM-DEV3-MAPLOAD-CRASH-36).

The emulator run itself needs Docker, an image and the maintainer's Kickstart, so it runs in the gate (step "smoke"), not
here. These checks keep the scripts runnable and the steps that caught the dev3 crash in place.
"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import engine_smoke  # noqa: E402



class DefaultFastRamTests(unittest.TestCase):
    """The maintainer, 27 October 2026: the game runs at 32 MB of Fast RAM by default from now on."""
    def test_smoke_runs_at_32_mb_by_default(self):
        self.assertEqual(engine_smoke.DEFAULT_FAST_MB, 32)
        self.assertIn('FASTMB=${FASTMB:-32}', engine_smoke.PROBE)
        self.assertIn("'--fast-mb', type=int, default=DEFAULT_FAST_MB", (ROOT / 'tools/engine_smoke.py').read_text())
        with unittest.mock.patch.object(engine_smoke, 'docker') as docker, \
                contextlib.redirect_stdout(io.StringIO()):
            code = engine_smoke.main(['--engine', '/nonexistent', '--volume', 'v', '--image-dir', 'i',
                                      '--scratch', 's', '--roms', '/nonexistent', '--out', '/nonexistent'])
        self.assertEqual(code, 2)
        docker.assert_not_called()

    def test_boot_ends_the_logo_before_typing(self):
        # SMOKE-M-KEY-SKIPS-CHIM-CACHE-57: the m of a command typed onto the start-up logo answered its memory notice
        # (CHIM cache off for that start); Escape ends the logo before the first console line
        # PERSISTING in v0.0.59: on a busy host the logo began after that Escape; the boot loop now only presses Escape
        # (the play copy's autoexec turns the remote on) and types the command only after 90 s
        # REGRESSION v0.0.60 (gate 6418): the logo came after 90 s on a loaded host; nothing is typed before ready now
        a = engine_smoke.PROBE.index('# BOOT-WAIT-BEGIN')
        boot = engine_smoke.PROBE[a:engine_smoke.PROBE.index('# BOOT-WAIT-END')]
        boot = '\n'.join(l for l in boot.splitlines() if not l.lstrip().startswith('#'))
        self.assertNotIn('con ', boot)
        self.assertNotIn('rc ', boot)
        self.assertNotIn('key ', boot)    # gate 6810: an early Escape held the AmigaDOS preflight
        with open(engine_smoke.__file__, encoding='utf-8') as f:
            self.assertIn("printf 'aw_remote 1", f.read())    # the autoexec the boot loop relies on

    @unittest.skipUnless(shutil.which('bash'), 'bash needed')
    def test_late_logo_gets_no_typed_key_before_ready(self):
        # Simulated loaded host: the remote answers at 110 s of the wait (past the old 90 s fallback, inside BOOT_WAIT's
        # 120 s). Every input the loop sends is logged; nothing may reach the screen before ready.
        a = engine_smoke.PROBE.index('# BOOT-WAIT-BEGIN')
        boot = engine_smoke.PROBE[a:engine_smoke.PROBE.index('# BOOT-WAIT-END')]
        with tempfile.TemporaryDirectory() as d:
            script = '''set -e
R=%s; K=1; T=0; mkdir -p $R/awctl
alive(){ return 0; }
finish(){ echo "FINISH $1" >> $R/sent; exit 0; }
sleep(){ T=$((T+$1)); [ $T -ge 110 ] && echo up > $R/awctl/state.txt; return 0; }
key(){ echo "key $1 at $T" >> $R/sent; }
con(){ echo "con $1 at $T" >> $R/sent; }
rc(){ echo "rc $1 at $T" >> $R/sent; }
%s
[ -s $R/awctl/state.txt ] && echo "READY at $T" >> $R/sent
''' % (d, boot)
            subprocess.run(['bash', '-c', script], check=True, timeout=30)
            sent = (Path(d) / 'sent').read_text().splitlines()
        self.assertEqual(len(sent), 1, sent)
        self.assertTrue(int(sent[0].split()[-1]) >= 110, sent)
        self.assertTrue(sent[0].startswith('READY at '), sent)

    def test_zone_full_names_a_skipped_cache(self):
        self.assertIn('SMOKE-M-KEY-SKIPS-CHIM-CACHE-57', engine_smoke.PROBE)
        self.assertIn('CHIM cache off (skipped for this start)', engine_smoke.PROBE)

    def test_sweep_step_is_logged_and_can_fail_the_smoke(self):
        """ENTITY-SWEEP-AB: dbg sweep's SWEEP RESULT line in the smoke; --sweep fail makes a FAIL result fatal."""
        self.assertIn('rc "aw_sweep"', engine_smoke.PROBE)
        self.assertIn('FAIL dbg sweep', engine_smoke.PROBE)


# GATE-SMOKE-NO-REMOTE-CONTROL-60: the game rewrites its state file in place once per aw_remote_period (0.5 s by
# default), empty for a frame or two each time. The boot check up to v0.0.77-dev1 looked at the file's size 10 times
# 0.5 s apart: the same period, so once one look fell into the empty moment the next nine fell there too. It is kept
# here word for word to show that lock-in next to the probe's own boot code, under the same fake clock.
OLD_REMOTE_UP = r'''remote_up(){ i=0; while [ $i -lt 10 ]; do [ -s $R/awctl/state.txt ] && return 0; sleep 0.5; i=$((i+1)); done; return 1; }
remote_up && for i in 1 2 3; do key Escape; sleep $((2*K)); done
remote_up || finish "FAIL no remote control after boot ($(( $(date +%s) - t0 )) s; the play copy's autoexec turns it on, nothing is typed before it answers)"
log "boot: remote up after $(( $(date +%s) - t0 )) s"; shot menu; emucheck
'''

# The fake world: T is the clock in ms (t0 = 0, so "date +%s" is T/1000); the game rewrites the state file every P ms
# and it is empty while T mod P is under W ms (MODE cycle), always without its end line (MODE part) or never there
# (MODE none). sleep and the emulator's key presses (40 ms each, as xdotool takes) move the clock; after each move the
# file is set as the game would have left it, and each sleep's argument and the state it left are logged.
FAKE_BOOT = r'''R=@DIR@; K=1; t0=0; T=@T@; P=@P@; W=@W@; MODE=@MODE@; FASTMB=@FASTMB@; mkdir -p $R/awctl
put(){ s=none; [ $MODE = none ] && return 0
  if [ $MODE = part ]; then printf 'commands 1\nrealtime 9.00\n' > $R/awctl/state.txt; s=part
  elif [ $((T % P)) -lt $W ]; then : > $R/awctl/state.txt; s=empty
  else printf 'commands 1\nrealtime 9.00\nscreen menu\nend\n' > $R/awctl/state.txt; s=whole; fi; }
sleep(){ T=$(awk -v t=$T -v s=$1 'BEGIN{printf "%d", t + s*1000 + 0.5}'); put; echo "$1 $s" >> $R/sleeps; return 0; }
date(){ if [ "$1" = +%s ]; then echo $((T/1000)); else command date "$@"; fi; }
alive(){ return 0; }
key(){ T=$((T+40)); put; echo "key $1 at $T" >> $R/sent; }
log(){ echo "LOG $*" >> $R/sent; }
finish(){ echo "FINISH $1" >> $R/sent; exit 0; }
shot(){ :; }
emucheck(){ :; }
put
@CODE@
'''

SHELLS = [s for s in ('sh', 'bash') if shutil.which(s)]


@unittest.skipUnless(SHELLS and shutil.which('awk'), 'a shell and awk needed')
class RemoteUpPhaseTests(unittest.TestCase):
    """GATE-SMOKE-NO-REMOTE-CONTROL-60: the boot check must not lock onto the game's rewrite of its state file, and a
    failure must say which side was silent."""

    @staticmethod
    def region():
        """The probe's own boot check: from remote_up's definition to the "boot: remote up" log line."""
        a = engine_smoke.PROBE.index('remote_up(){')
        b = engine_smoke.PROBE.index('\n', engine_smoke.PROBE.index('log "boot: remote up after', a))
        return engine_smoke.PROBE[a:b + 1]

    @staticmethod
    def boot_and_region():
        """The boot loop and the check after it."""
        a = engine_smoke.PROBE.index('# BOOT-WAIT-BEGIN')
        b = engine_smoke.PROBE.index('\n', engine_smoke.PROBE.index('log "boot: remote up after', a))
        return engine_smoke.PROBE[a:b + 1]

    def run_fake(self, code, shell, t=9400, p=500, w=60, mode='cycle', fastmb=32, emulog=None):
        with tempfile.TemporaryDirectory() as d:
            if emulog is not None:
                Path(d, 'home/Cache/Logs').mkdir(parents=True)
                Path(d, 'home/Cache/Logs/fs-uae.log.txt').write_text(emulog)
            script = FAKE_BOOT
            for key, value in (('@DIR@', d), ('@T@', str(t)), ('@P@', str(p)), ('@W@', str(w)), ('@MODE@', mode),
                               ('@FASTMB@', str(fastmb)), ('@CODE@', code)):
                script = script.replace(key, value)
            subprocess.run([shell, '-c', script], check=True, timeout=60)
            sent = Path(d, 'sent').read_text().splitlines() if Path(d, 'sent').exists() else []
            sleeps = [l.split() for l in Path(d, 'sleeps').read_text().splitlines()] if Path(d, 'sleeps').exists() else []
        return sent, sleeps

    def test_old_check_locks_onto_the_rewrite_as_the_logs_showed(self):
        # The lock: the game rewrites every 500 ms; the first look falls at 400 ms of the cycle (whole), the three
        # Escapes move the clock by 6.12 s, to 20 ms of it, inside the 60 ms empty moment, and every look 0.5 s later
        # falls at 20 ms again: 10 empty looks in a row, "no remote control after boot (20 s" as gate 9722 and the
        # MiniWind effects session reported it while their game ran.
        for shell in SHELLS:
            with self.subTest(shell=shell):
                sent, sleeps = self.run_fake(OLD_REMOTE_UP, shell)
                self.assertTrue(sent[-1].startswith('FINISH FAIL no remote control after boot (20 s; the play copy'), sent)
                looks = [s for a, s in sleeps if a == '2'][-1:] + [s for a, s in sleeps if a == '0.5'][:9]
                self.assertEqual(looks, ['empty'] * 10, sleeps)
                self.assertEqual(len([a for a, s in sleeps if a == '0.5']), 10, sleeps)

    def test_old_check_passes_when_the_rewrite_drifts(self):
        # Not an empty file as such: with the game's period at 520 ms (0.5 s rounded up to 26 frames of 20 ms) the
        # same 0.5 s looks drift 20 ms a look and leave the empty moment after three looks.
        for shell in SHELLS:
            with self.subTest(shell=shell):
                sent, sleeps = self.run_fake(OLD_REMOTE_UP, shell, t=9520, p=520)
                self.assertFalse([l for l in sent if l.startswith('FINISH')], sent)
                self.assertIn('LOG boot: remote up after 17 s', sent)
                self.assertEqual([s for a, s in sleeps if a == '0.5'], ['empty', 'empty', 'whole'], sleeps)

    def test_probe_check_does_not_lock_onto_the_rewrite(self):
        for shell in SHELLS:
            with self.subTest(shell=shell, world='locked, 500 ms'):
                sent, _ = self.run_fake(self.region(), shell)
                self.assertFalse([l for l in sent if l.startswith('FINISH')], sent)
                self.assertIn('LOG boot: remote up after 15 s', sent)
                self.assertIn('LOG boot: the state file read whole at look 2 (1 empty, 0 without its end line, '
                              '0 absent before it)', sent)
            with self.subTest(shell=shell, world='drifting, 520 ms'):
                sent, _ = self.run_fake(self.region(), shell, t=9520, p=520)
                self.assertFalse([l for l in sent if l.startswith('FINISH')], sent)
                self.assertTrue([l for l in sent if l.startswith('LOG boot: remote up after ')], sent)
            with self.subTest(shell=shell, world='empty 300 of every 500 ms'):
                sent, _ = self.run_fake(self.region(), shell, w=300)
                self.assertFalse([l for l in sent if l.startswith('FINISH')], sent)

    def test_probe_check_judges_the_content_not_the_size(self):
        region = self.region()
        boot = engine_smoke.PROBE[engine_smoke.PROBE.index('# BOOT-WAIT-BEGIN'):engine_smoke.PROBE.index('# BOOT-WAIT-END')]
        self.assertNotIn('-s $R/awctl/state.txt', region)
        self.assertNotIn('-s $R/awctl/state.txt', boot)
        self.assertIn('= end ]', region)
        self.assertIn('sleep 0.37', region)
        self.assertNotIn('sleep 0.5', region)

    def test_a_state_file_never_whole_is_named(self):
        for shell in SHELLS:
            with self.subTest(shell=shell, mode='always empty'):
                sent, _ = self.run_fake(self.region(), shell, w=500)
                self.assertEqual(len([l for l in sent if l.startswith('FINISH')]), 1, sent)
                self.assertIn('FINISH FAIL no remote control after boot (19 s): the state file was never whole in 27 '
                              'looks over about 10 s (27 empty, 0 without its end line, 0 absent): the game started its '
                              'remote and stopped finishing the file', sent[-1])
            with self.subTest(shell=shell, mode='never its end line'):
                sent, _ = self.run_fake(self.region(), shell, mode='part')
                self.assertIn('(0 empty, 27 without its end line, 0 absent)', sent[-1])

    def test_no_state_file_is_named_after_the_boot_wait(self):
        # 120 s (BOOT_WAIT, from the measured boots) after the first look at 9 s; no further looks once it ran out
        for shell in SHELLS:
            with self.subTest(shell=shell):
                sent, sleeps = self.run_fake(self.boot_and_region(), shell, t=9000, mode='none')
                self.assertEqual(sent, ['FINISH FAIL no remote control after boot (129 s): no state file in the '
                                        'remote-console folder after 120 s: the game never started its remote (console '
                                        'log absent; the emulator log shows the folder mounted: no)'])
                self.assertEqual({a for a, _ in sleeps}, {'2'})
        self.assertIn('${BOOT_WAIT:-120}', engine_smoke.PROBE)
        self.assertIn('1,609 gate smokes and 2,116 scripted sessions', engine_smoke.PROBE)

    def test_a_refused_fast_ram_size_fails_at_once(self):
        # A 48 MB session (v0.0.74-dev7): FS-UAE logged the size as unsupported and ran without Fast RAM; the wait ran
        # its whole 300 s. Now the first look names it.
        log = ('set option "z3mem_size" to "48" (result: 1)\n'
               'Unsupported Zorro III fastmem size 50331648 (0x3000000).\n')
        for shell in SHELLS:
            with self.subTest(shell=shell):
                sent, sleeps = self.run_fake(self.boot_and_region(), shell, t=9000, mode='none', fastmb=48, emulog=log)
                self.assertEqual(sent, ['FINISH FAIL the emulator refused 48 MB of Zorro III Fast RAM (FS-UAE takes a '
                                        'power of two: 16, 32, 64, 128 MB and up) and runs without Fast RAM, so the '
                                        'game does not start (9 s)'])
                self.assertEqual(sleeps, [])
                sent, _ = self.run_fake(self.boot_and_region(), shell, t=9000, fastmb=32,
                                        emulog='set option "z3mem_size" to "32" (result: 1)\n')
                self.assertIn('LOG boot: remote up after 15 s', sent)


class EngineSmokeTests(unittest.TestCase):
    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = engine_smoke.main(list(argv))
        return code, out.getvalue()

    def test_setup_errors_exit_2_before_any_container(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = Path(tmp, 'AmiWind')
            engine.write_bytes(b'x')
            roms = Path(tmp, 'roms')
            roms.mkdir()
            common = ['--volume', 'v', '--image-dir', 'build/image', '--roms', str(roms), '--out', str(Path(tmp, 'o'))]
            with unittest.mock.patch.object(engine_smoke, 'docker') as docker:
                code, out = self.run_main('--engine', str(engine), '--scratch', '../x', *common)
                self.assertEqual((code, out.splitlines()[-1]), (2, 'smoke-exit=2'))
                code, out = self.run_main('--engine', str(engine), '--scratch', 'workspaces/s', *common)
                self.assertEqual((code, out.splitlines()[-1]), (2, 'smoke-exit=2'))   # no Kickstart
                docker.assert_not_called()

    def test_probe_steps(self):
        text = engine_smoke.PROBE
        self.assertNotIn('\r', text)
        for needle in ('jit_compiler = 1', 'hard_drive_1_read_only = 1',
                       # CHIM-SEYDA-BALMORA-LOAD-HANG-43: the disks on the emulated A1200 IDE, not uaehf.device
                       'hard_drive_0_controller = ide0', 'hard_drive_1_controller = ide1','rc "map $MAP1"', 'aw_music_status off',
                       'aw_music_status on', 'rc "dbg tp $TP"', 'finish "PASS boot', 'FAIL emulator exited', 'FAIL music read while off',
                       # a one-area image (the whole-city Vivec MiniWind): --tp "same X Y" teleports inside --map
                       'rc "dbg tp ${TP#same }"', 'left $MAP1',
                       # --tp "view X Y Z [YAW]": the client view must arrive (wide network coordinates); --start enter;
                       # --log-illegal: FS-UAE logs unmapped accesses (JOB_PREAMBLE 53)
                       'rc "aw_view $1 $2 $3 ${4:-0} 0"', 'network coordinates', 'START:-map', 'uae_log_illegal_mem = 1',
                       # SMOKE-PASSES-WITHOUT-MAP-36: every map is proven in play, and the run must end in play
                       'inplay "$MAP1"', 'inplay "the second load', '[ "$(st screen)" = game ]', 'world_leafs',
                       'FAIL the run ended outside play'):
            self.assertIn(needle, text)

    def test_music_checks_wait_for_a_fresh_answer_and_a_silent_game_is_a_stall(self):
        # SMOKE-MUSIC-REREAD-FLAKY-57: the game stopped taking commands a few seconds after a load (state.txt no longer
        # written) and the music check failed on the previous status line; now a command not taken in RC_WAIT is a
        # stall (examined, an emulator disk stall retried once), and each music value is a NEW status answer
        text = engine_smoke.PROBE
        rc = next(l for l in text.splitlines() if l.startswith('rc(){'))
        self.assertIn('RC_WAIT:-60', rc)
        self.assertIn('stall "the game stopped taking commands', text)
        self.assertIn("grep -c 'reads='", text)                        # status waits for a new line
        self.assertIn('MUSIC_WAIT:-45', text)                            # a window, not one fixed sleep
        self.assertNotIn('rc "aw_music_status"; sleep $((3*K)); c=$(reads)', text)
        self.assertIn('[ -e $R/finished ] && exit 0', text)              # the first result stands
        self.assertIn('FAIL music did not read again after dbg music on', text)   # still strict on a real stall

    def test_map_change_repeats(self):
        """CHIM-SEYDA-BALMORA-LOAD-HANG-43: one map change passed 3 of 5 runs; the smoke repeats it (default 3)."""
        text = engine_smoke.PROBE
        for needle in ('REPEAT=${REPEAT:-3}', '[ $r -ge $REPEAT ] && break', 'rc "map $MAP1"; loaded "$MAP1"',
                       'load $r of $REPEAT', 'map change ran $r times'):
            self.assertIn(needle, text)
        with tempfile.TemporaryDirectory() as tmp:
            engine = Path(tmp, 'AmiWind')
            engine.write_bytes(b'x')
            roms = Path(tmp, 'roms')
            roms.mkdir()
            Path(roms, 'kickstart-3.1-a1200.rom').write_bytes(b'k')
            calls = []

            sha = engine_smoke.sha256(engine)

            def fake(*args, **kw):
                calls.append(args)
                return subprocess.CompletedProcess(args, 0, 'world=\nreadback=%s\n' % sha, '')
            with unittest.mock.patch.object(engine_smoke, 'docker', side_effect=fake):
                self.run_main('--engine', str(engine), '--volume', 'v', '--image-dir', 'build/image', '--scratch', 'workspaces/s',
                              '--roms', str(roms), '--out', str(Path(tmp, 'o')), '--repeat', '5')
        run = next(c for c in calls if '/out/probe.sh' in c)
        self.assertIn('REPEAT=5', run)

    def test_stall_is_examined_with_the_monitor(self):
        """CHIM-SEYDA-BALMORA-LOAD-HANG-43: a load that does not finish is examined (stall.py), not only timed out."""
        text = engine_smoke.PROBE
        for needle in ('console_debugger = 1', 'modifier_key = key_lalt', 'mkfifo $R/dbg.in', 'python3 $R/stall.py',
                       'stall "dbg tp $TP did not load a map', 'stall "$1 did not load',
                       'FAIL emulator disk stall (CHIM-SEYDA-BALMORA-LOAD-HANG-43)'):
            self.assertIn(needle, text)
        compile(engine_smoke.STALL_PY, 'stall.py', 'exec')

    def stall_classify(self):
        space = {'__name__': 'stall'}
        exec(compile(engine_smoke.STALL_PY, 'stall.py', 'exec'), space)
        return space['classify']

    def test_stall_classes(self):
        classify = self.stall_classify()
        dh0 = 0x40010618
        tasks = [('Initial CLI', 0x4000F8A8, 0x100, True), ('DH0', dh0, 0x40000100, True),
                 ('input.device', 0x40008CFA, 0xC0000000, False)]
        idle = [0xF81476, 0xF81478, 0xF81478]
        stack = [0x00F8161A, dh0 + 0x5C + 0x14, 0x4000F904]
        kind, details = classify(idle, tasks, stack)
        self.assertEqual(kind, 'emulator-disk')
        self.assertIn('request held by DH0', details)
        # the engine running (a loop in its own code), no request held, or the game not in a file call: unknown
        self.assertEqual(classify([0x400D85E2, 0xF81476], tasks, stack)[0], 'unknown')
        self.assertEqual(classify(idle, tasks, [0x00F8161A])[0], 'unknown')
        self.assertEqual(classify(idle, [('Initial CLI', 0x4000F8A8, 0x10, True)] + tasks[1:], stack)[0], 'unknown')
        self.assertEqual(classify([], tasks, stack)[0], 'unknown')
        # ARRIVAL-LONG-FRAME-DEV6-59: three samples or more, none idle: the processor works (a long frame), even with
        # the game in a file call; a real deadlock (every sample idle, a request held) stays the disk stall
        self.assertEqual(classify([0x00F811BC, 0x00FA838C, 0x00F828D2, 0x00F811BC], tasks, stack)[0], 'busy')
        self.assertEqual(classify(idle, tasks, stack)[0], 'emulator-disk')
        self.assertEqual(classify([0x00F811BC, 0x00FA838C], tasks, stack)[0], 'unknown')
        self.assertIn('FAIL long frame (busy)', engine_smoke.PROBE)

    def test_every_stop_is_examined_and_names_the_pending_request(self):
        """SMOKE-INPLAY-UNSAMPLED-63: the not-in-play stop goes through the examination too, any other FAIL is
        examined before the run ends, and the examination names the queued request and its handler."""
        text = engine_smoke.PROBE
        start = text.index('inplay(){')
        body = text[start:text.index('# stall:', start)]
        self.assertIn('stall "$1 is not in play', body)
        self.assertNotIn('finish "FAIL $1 is not in play', body)
        self.assertIn('stall "map ${TP#map:} did not load a map', text)
        self.assertIn('stall(){ : > $R/examined;', text)
        self.assertIn('log "examined at the stop:', text)
        classify = self.stall_classify()
        game = ('Initial CLI', 0x4000F8A8, 0x100, True)
        tasks = [game, ('DH0', 0x40010618, 0x40000100, True), ('AWCTL', 0x40020000, 0x40000100, True)]
        idle = [0xF81476, 0xF81478, 0xF81478]
        reply = game[1] + 0x5C
        kind, details = classify(idle, tasks, [], {'AWCTL': [(0x40030000, reply, 87, 0x40031000)]})
        self.assertEqual(kind, 'emulator-disk')
        self.assertIn("request WRITE (arg1 $40031000, packet $40030000) queued on AWCTL's port, not taken", details)
        kind, details = classify(idle, tasks, [], {'Initial CLI': [(0x40030000, reply, 82, 0x1234)]})
        self.assertEqual(kind, 'emulator-disk')
        self.assertIn('completion signal was lost', details)
        # another process's packet on a handler port is not the game's; nothing named, no stack holder: unknown
        kind, details = classify(idle, tasks, [], {'DH0': [(0x40030000, 0x40099999, 82, 0)]})
        self.assertEqual(kind, 'unknown')
        self.assertIn('no request of the game queued', details)
        self.assertIn('ports not read', classify(idle, tasks, [])[1])

    def test_a_running_game_is_not_read_as_waiting(self):
        """STALL-PROBE-RUNNING-GAME-66: the v0.0.66-dev4 and dev6 journey stops: every sample in game code, the game
        the running task (in neither exec list), its stale wait mask still holding SIGF_DOS; the probe said "game
        waits on SIGF_DOS" or "game task not found". Now: the running task is read from ExecBase, a wait is reported
        only for a task in the Wait list, the state file's age is given, and every handler's wait is named."""
        classify = self.stall_classify()
        busy = [0x401FEA88, 0x401FEA88, 0x401B71EE, 0x40200C0A, 0x40200C58]
        dh0 = 0x40010618
        handlers = [('DH0', dh0, 0x40000100, True, 'wait', 8), ('AWCTL', 0x40020000, 0x40000100, True, 'wait', 8)]
        game = ('Initial CLI', 0x4000F8A8, 0x100, True, 'running', 8)
        kind, details = classify(busy, [game] + handlers, [], {}, 'Initial CLI', 0.4)
        self.assertEqual(kind, 'busy')
        self.assertIn('game is the running task, not in a file call', details)
        self.assertNotIn('waits on SIGF_DOS', details)
        self.assertIn('state file written 0 s before the examination', details)
        self.assertIn('handlers: DH0 idle on its port (waits $40000100), AWCTL idle on its port (waits $40000100)', details)
        # between two frames the game sits in the Ready list: running too, whatever its last wait mask was
        kind, details = classify(busy, [('Initial CLI', 0x4000F8A8, 0x100, True, 'ready', 8)] + handlers, [], {},
                                 'input.device', 1.0)
        self.assertEqual(kind, 'busy')
        self.assertIn('game is ready to run, not in a file call', details)
        # the lists walked without the game and ThisTask names it: the running task, not a missing one
        kind, details = classify(busy, handlers, [], {}, 'Initial CLI', None)
        self.assertEqual(kind, 'busy')
        self.assertIn('game is the running task, not in a file call; pending: the game runs; no request pending', details)
        self.assertNotIn('state file written', details)
        # a wait on another signal than SIGF_DOS is said with its mask
        kind, details = classify(busy, [('Initial CLI', 0x4000F8A8, 0x1010, True, 'wait', 8)] + handlers, [], {})
        self.assertIn('game waits on $00001010, not in a file call', details)
        # the stall proper: every sample idle, the game in the Wait list on SIGF_DOS, and DH0 waiting on something
        # that is not its packet port: it holds the request and the layer below it has not answered
        idle = [0xF81476, 0xF81478, 0xF81478]
        waiting = ('Initial CLI', 0x4000F8A8, 0x100, True, 'wait', 8)
        kind, details = classify(idle, [waiting, ('DH0', dh0, 0x00001000, True, 'wait', 8), handlers[1]], [], {})
        self.assertEqual(kind, 'emulator-disk')
        self.assertIn('game waits on SIGF_DOS', details)
        self.assertIn('handlers: DH0 busy (waits $00001000, not its port bit 8), AWCTL idle on its port (waits $40000100)',
                      details)
        # every handler idle on its port and nothing else named: unknown, as before
        self.assertEqual(classify(idle, [waiting] + handlers, [], {})[0], 'unknown')
        # a handler whose mask is exactly its port bit: idle on its port, no mask repeated
        self.assertIn('handlers: DH0 idle on its port,', classify(idle, [waiting, ('DH0', dh0, 0x100, True, 'wait', 8),
                                                                           handlers[1]], [], {})[1])
        # the examination reads ThisTask and the port signal bits, and the load trace ring whenever the console names it
        self.assertIn('be32(base, 0x114)', engine_smoke.STALL_PY)
        self.assertIn("port[0x0F] if len(port) > 0x0F else None", engine_smoke.STALL_PY)
        self.assertNotIn("os.environ.get('LOADTRACE') != '1'", engine_smoke.STALL_PY)
        self.assertIn('state file written', engine_smoke.STALL_PY)

    def test_the_packet_the_handler_masks_and_the_units_are_named(self):
        """CHIM-SEYDA-BALMORA-LOAD-HANG-43, the repeat2 stop of 15 November 2026: every traced call had finished, the
        remote folder's unit (DH2) read "idle on its port" although the emulator's directory-drive handler waits for
        its port and the host side alike, and the game's packet was not read. Now: the packet off the game's stack,
        every handler's whole mask, the unit that serves the remote folder named, a signalled task that sleeps said."""
        space = {'__name__': 'stall'}
        exec(compile(engine_smoke.STALL_PY, 'stall.py', 'exec'), space)
        stack_packet, packet_text, unit_labels, classify = (space[k] for k in
                                                            ('stack_packet', 'packet_text', 'unit_labels', 'classify'))
        base, reply = 0x4000E000, 0x4000F8A8 + 0x5C
        # a StandardPacket at stack offset 0x100: sp_Msg (ln_Name -> sp_Pkt), then sp_Pkt (dp_Link -> sp_Msg, dp_Port)
        s = bytearray(3072)
        msg, pkt = 0x100, 0x114
        s[msg + 10:msg + 14] = (base + pkt).to_bytes(4, 'big')
        s[pkt:pkt + 4] = (base + msg).to_bytes(4, 'big')
        s[pkt + 4:pkt + 8] = reply.to_bytes(4, 'big')
        for k, v in ((8, 87), (12, 0), (16, 0), (20, 0x40031000), (24, 0x40040000), (28, 8192)):
            s[pkt + k:pkt + k + 4] = v.to_bytes(4, 'big')
        pk = stack_packet(bytes(s), base, reply)
        self.assertEqual(pk, (87, 0, 0, 0x40031000, 0x40040000, 8192))
        self.assertEqual(packet_text(pk), "the game's packet on its stack: WRITE (arg1 $40031000, arg2 $40040000, "
                                          "arg3 8192; res1 0, res2 0)")
        self.assertIn("FINDOUTPUT of 'AWCTL:console.log'", packet_text((1006, 0, 0, 1, 2, 3), 'AWCTL:console.log'))
        self.assertIn('res1 -1, res2 205', packet_text((82, 0xFFFFFFFF, 205, 1, 2, 3)))
        self.assertIsNone(stack_packet(bytes(s), base, reply + 4))      # another task's reply port: not the game's
        self.assertIsNone(packet_text(None))
        # the name of an open, lock or delete is a BCPL pointer: the address is the value times 4 (the A/B's stop of 16
        # November 2026, FINDINPUT with arg3 $106D9863, printed no name while the raw value was read as the address)
        name_addr, bstr = space['name_addr'], space['bstr']
        self.assertEqual(name_addr((1005, 0, 205, 0x106D978F, 0, 0x106D9863)), 0x41B6618C)
        self.assertEqual(name_addr((8, 0, 0, 0x1000, 0x2000, 0)), 0x8000)          # LOCATE_OBJECT names arg2
        self.assertIsNone(name_addr((87, 0, 0, 1, 2, 3)))                          # a WRITE names no file
        self.assertIsNone(name_addr(None))
        self.assertEqual(bstr(b'\x0dAWCTL:cmd.txt' + bytes(20)), 'AWCTL:cmd.txt')
        self.assertIsNone(bstr(b'\x00abc'))
        self.assertIsNone(bstr(b'\x40short'))                                      # the length runs past the bytes
        self.assertIsNone(bstr(b''))
        # the handler's word for the command (sp_Msg + 4, the directory-drive handler's queue state; 16 November 2026):
        # -1 = the host side finished it and the reply pass never came, the lost interrupt request of the two stops
        stack_message_status, status_text = space['stack_message_status'], space['status_text']
        self.assertEqual(stack_message_status(bytes(s), base, reply), 0)
        s[msg + 4:msg + 8] = (0xFFFFFFFF).to_bytes(4, 'big')
        self.assertEqual(stack_message_status(bytes(s), base, reply), -1)
        self.assertIsNone(stack_message_status(bytes(s), base, reply + 4))
        self.assertIn("the handler's word for it is -1: the emulator's host side finished the request and the handler "
                      "was never told", packet_text(pk, None, -1))
        self.assertTrue(packet_text(pk, None, 0).endswith("handed to the emulator's host side, not finished"))
        self.assertIn('is 1: queued by the handler, not started', status_text(1))
        self.assertIn('$40031000 (not a directory-drive queue word)', status_text(0x40031000))
        self.assertEqual(status_text(None), '')
        self.assertEqual(packet_text(pk), packet_text(pk, None, None))
        self.assertIn('packet_text(pk, pname, stack_message_status(s, sbase, node + 0x5C))', engine_smoke.STALL_PY)
        labels = unit_labels('FS: mounted virtual unit DH2 (/out/awctl)\nFS: AWCTL (flags=00000002) starting..\n')
        self.assertEqual(labels, {'DH2': 'the remote-console folder /out/awctl'})
        idle = [0xF81476, 0xF81478, 0xF81478]
        game = ('Initial CLI', 0x4000F8A8, 0x100, True, 'wait', 8, 0)
        dh2 = ('DH2', 0x40020000, 0x80000100, True, 'wait', 8, 0)
        ramlib = ('ramlib', 0x40021000, 0x10, True, 'wait', 8, 0)
        kind, details = classify(idle, [game, dh2, ramlib], [], {}, None, 96.0, labels, packet_text(pk))
        self.assertIn("the game's packet on its stack: WRITE", details)
        self.assertIn('handlers: DH2 (the remote-console folder /out/awctl) idle on its port (waits $80000100), '
                      'ramlib busy (waits $00000010, not its port bit 8)', details)
        # a task that holds the very signal it waits on was never woken by the scheduler: said on the task and the game
        kind, details = classify(idle, [('Initial CLI', 0x4000F8A8, 0x100, True, 'wait', 8, 0x100),
                                        ('DH2', 0x40020000, 0x80000100, True, 'wait', 8, 0x80000000)], [], {})
        self.assertIn('game waits on SIGF_DOS SIGNALLED BUT ASLEEP ($00000100 received)', details)
        self.assertIn('DH2 idle on its port (waits $80000100) SIGNALLED BUT ASLEEP ($80000000 received)', details)
        # STALL-PROBE-PROMPT-LOG-LINE-66 (repeat3): a prompt with an emulator log line after it on the same line is a
        # prompt; the echo of the command just sent is not; a debugger that activated without a readable prompt is resumed
        prompts, state_note = space['prompts'], space['state_note']
        self.assertEqual(len(prompts('WARNING: Activated debugger\n>need_metadata_file 6 WF_ALWAYS WF_EXISTS\n')), 1)
        self.assertEqual(len(prompts('>d\n00F81478 2080 MOVE.L D0,(A0)\n>', sent='d')), 1)
        self.assertEqual(prompts('>d\n00F81478 2080 MOVE.L D0,(A0)\n', sent='d'), [])
        self.assertEqual(len(prompts('>m $00000004 !1\n00000004 4000 0924\n>', sent='m $00000004 !1')), 1)
        self.assertEqual(prompts('some other output\n', sent=None), [])
        self.assertIn("if 'Activated debugger' in tail_from(pos):\n        paused = True\n        resume()", engine_smoke.STALL_PY)
        # the state file's content, not its modification time, says whether the game runs
        self.assertIn('the game runs', state_note(('100.00', '10'), ('100.52', '41')))
        self.assertIn('unchanged: the game is stopped', state_note(('100.00', '10'), ('100.00', '10')))
        self.assertIn('no end line', state_note(None, None))
        self.assertNotIn('os.path.getmtime', engine_smoke.STALL_PY)
        kind, details = classify(idle, [game, dh2], [], {}, None, state_note(None, None))
        self.assertIn('state file unreadable (no end line', details)
        # the write op of the load trace ring decodes, and the examine script step logs a baseline without failing
        self.assertEqual(space['LT_OPS'][5], 'write')
        # stall.py's stderr is kept, never dropped
        self.assertNotIn("stall check could not run') 2>/dev/null", engine_smoke.PROBE)
        self.assertEqual(engine_smoke.PROBE.count("2>>$R/logs/stall-errors.txt"), 3)

    def test_a_failed_examination_resumes_the_emulator_and_says_why(self):
        """STALL-PROBE-PROMPT-LOG-LINE-66 (repeat4, 15 November 2026): the examination failed after its break-in, its
        error went to /dev/null and the emulator stayed paused in the debugger. Now: whatever fails after a break-in,
        the emulator is resumed in the end, the STALL line names the exception, and the traceback goes to stderr."""
        import contextlib
        import io
        import types
        from unittest import mock
        space = {'__name__': 'stall'}
        exec(compile(engine_smoke.STALL_PY, 'stall.py', 'exec'), space)
        calls = []
        space['subprocess'] = types.SimpleNamespace(run=lambda *a, **k: types.SimpleNamespace(stdout='1234'))
        space['size'] = lambda: 0
        space['tail_from'] = lambda pos: ''
        space['wait_prompt'] = lambda pos, timeout=20, sent=None: '>'       # the break-in answers
        space['state_values'] = lambda: None

        def cmd(text, timeout=20):
            raise RuntimeError('boom')

        def resume():
            calls.append('g')
            space['paused'] = False
        space['cmd'], space['resume'] = cmd, resume
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), mock.patch.object(sys, 'argv', ['stall.py', '1']):
            space['main']()
        self.assertEqual(calls, ['g'])
        self.assertFalse(space['paused'])
        self.assertTrue(out.getvalue().startswith('STALL unknown: the examination failed after a break-in: RuntimeError: boom'),
                        out.getvalue())
        self.assertIn('RuntimeError: boom', err.getvalue())
        # no break-in at all (no emulator window): nothing to resume, the line says so
        calls.clear()
        space['subprocess'] = types.SimpleNamespace(run=lambda *a, **k: types.SimpleNamespace(stdout=''))
        space['state_values'] = lambda: (_ for _ in ()).throw(ValueError('bad state'))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()), mock.patch.object(sys, 'argv', ['stall.py', '1']):
            space['main']()
        self.assertEqual(calls, [])
        self.assertIn('failed after no break-in: ValueError: bad state', out.getvalue())
        self.assertIn('examine\\ *) S=$(', engine_smoke.PROBE)
        self.assertIn('log "examine ${line#examine }: $S"', engine_smoke.PROBE)
        self.assertIn('unit_labels(f.read(4 << 20)', engine_smoke.STALL_PY)

    def test_ide_trace_is_left_out_unless_asked(self):
        """SMOKE-IDE-TRACE-LOG-63: the IDE transfer lines (compiled into the emulator package) leave the kept logs by
        default; --ide-trace keeps them."""
        self.assertIn('idetrim $R/logs/fs-uae.log.txt $R/logs/fsuae.log', engine_smoke.PROBE)
        self.assertIn("f'IDETRACE={int(args.ide_trace)}'", (ROOT / 'tools/engine_smoke.py').read_text())
        text = engine_smoke.PROBE
        start = text.index('idetrim(){')
        body = text[start:text.index('done; }', start) + len('done; }')]
        if not shutil.which('sh'):
            self.skipTest('a POSIX shell is required')
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp, 'fs-uae.log.txt')
            for trace, kept, said in (('0', 2, '2 lines left out'), ('1', 4, '')):
                log.write_text('IDE0 read finished\nkeep one\nIDE INT 80 -> 08\nkeep two\n', encoding='utf-8')
                script = Path(tmp, 't.sh')
                script.write_text('log(){ echo "$*"; }\nIDETRACE=%s\n%s\nidetrim %s\n' % (trace, body, log.as_posix()),
                                  encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=60)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(len(log.read_text(encoding='utf-8').splitlines()), kept)
                self.assertIn(said, done.stdout)

    def test_load_trace_is_a_separate_switch_and_its_ring_is_read_at_a_stop(self):
        """LOAD-HANG-WATCHDOG-62: --load-trace (off by default) puts aw_loadtrace 1 into the play copy's autoexec and
        LOADTRACE=1 into the run; the examination decodes the engine's ring (aw_loadtrace.c layout) and names the
        calls that never finished."""
        source = (ROOT / 'tools/engine_smoke.py').read_text()
        self.assertIn("trace_line = 'aw_loadtrace 1\\\\n' if args.load_trace else ''", source)
        self.assertIn("printf 'aw_remote 1\\\\n{period_line}{trace_line}' > /tmp/autoexec.cfg", source)
        # (the remote console's look period goes before it when asked: --remote-period, tests/test_remote_period.py)
        self.assertIn("f'LOADTRACE={int(args.load_trace)}'", source)
        self.assertIn("default=os.environ.get('AW_SMOKE_LOAD_TRACE') == '1'", source)
        self.assertIn('trace = load_trace()', engine_smoke.STALL_PY)
        space = {'__name__': 'stall'}
        exec(compile(engine_smoke.STALL_PY, 'stall.py', 'exec'), space)
        ring_lines = space['ring_lines']

        def entry(t0, t1, nbytes, result, op, stage, name):
            return (t0.to_bytes(4, 'big') + t1.to_bytes(4, 'big') + (nbytes & 0xFFFFFFFF).to_bytes(4, 'big')
                    + (result & 0xFFFFFFFF).to_bytes(4, 'big') + bytes([op]) + stage.encode().ljust(11, b'\0')
                    + name.encode().ljust(36, b'\0'))
        entries = [entry(0, 0, 0, 0, 0, '', '')] * 4
        # 6 calls through a 4-entry ring: calls 3..6 kept, call N in entry (N - 1) mod 4
        entries[2] = entry(100, 110, 0, -1, 1, 'after-bsp', 'id1/combat/settings.txt')     # call 3
        entries[3] = entry(120, 130, 4096, 4096, 2, 'after-bsp', 'maps/balmora.chim')        # call 4
        entries[0] = entry(140, 141, 0, 0, 4, 'after-bsp', 'maps/balmora.chim')              # call 5
        entries[1] = entry(150, 0xFFFFFFFF, 512, 0, 2, 'after-actor', 'progs/a.mdl')         # call 6
        raw = b'AWLTRACE' + (6).to_bytes(4, 'big') + (4).to_bytes(4, 'big') + (64).to_bytes(4, 'big') + bytes(4)
        lines, unfinished = ring_lines(raw + b''.join(entries))
        self.assertEqual(lines, ['LT 3 after-bsp open id1/combat/settings.txt 0 bytes -> -1, at 100 ms, 10 ms',
                                 'LT 4 after-bsp read maps/balmora.chim 4096 bytes -> 4096, at 120 ms, 10 ms',
                                 'LT 5 after-bsp close maps/balmora.chim 0 bytes -> 0, at 140 ms, 1 ms',
                                 'LT 6 after-actor read progs/a.mdl 512 bytes, at 150 ms, NOT FINISHED'])
        self.assertEqual(unfinished, lines[-1:])
        self.assertEqual(ring_lines(b'NOTARING' + raw[8:]), ([], []))
        self.assertEqual(ring_lines(raw[:20]), ([], []))

    def test_emulator_disk_stall_is_retried_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = Path(tmp, 'AmiWind')
            engine.write_bytes(b'x')
            roms = Path(tmp, 'roms')
            roms.mkdir()
            Path(roms, 'kickstart-3.1-a1200.rom').write_bytes(b'k')
            sha = engine_smoke.sha256(engine)
            results = iter(['FAIL emulator disk stall (CHIM-SEYDA-BALMORA-LOAD-HANG-43) dbg tp: x',
                            'FAIL emulator disk stall (CHIM-SEYDA-BALMORA-LOAD-HANG-43) dbg tp: y'])
            runs = []

            def fake(*args, **kw):
                if '/out/probe.sh' in args:
                    out = Path(next(a for a in args if str(a).endswith(':/out'))[:-5])
                    (out / 'logs').mkdir(parents=True, exist_ok=True)
                    (out / 'logs' / 'steps.log').write_text('00:00 smoke RESULT %s\n' % next(results), encoding='utf-8')
                    self.assertTrue((out / 'stall.py').is_file())   # the stall check goes with every run
                    runs.append(out)
                return subprocess.CompletedProcess(args, 0, 'world=\nreadback=%s\n' % sha, '')
            with unittest.mock.patch.object(engine_smoke, 'docker', side_effect=fake):
                code, text = self.run_main('--engine', str(engine), '--volume', 'v', '--image-dir', 'build/image',
                                           '--scratch', 'workspaces/s', '--roms', str(roms), '--out', str(Path(tmp, 'o')))
        self.assertEqual(len(runs), 2)                     # one retry, not more
        self.assertEqual(runs[1].name, 'retry')
        self.assertIn('retrying once on a fresh play copy', text)
        self.assertEqual((code, text.splitlines()[-1]), (1, 'smoke-exit=1'))

    def test_saves_go_into_the_play_copy_and_come_back_out(self):
        """A macro waypoint (tests/macros/README.md): --saves-in writes a run's saves into the play copy's id1/saves
        before the boot, --saves-out reads them back into OUT/saves before the play copy goes."""
        with tempfile.TemporaryDirectory() as tmp:
            engine = Path(tmp, 'AmiWind')
            engine.write_bytes(b'x')
            roms = Path(tmp, 'roms')
            roms.mkdir()
            Path(roms, 'kickstart-3.1-a1200.rom').write_bytes(b'k')
            common = ['--engine', str(engine), '--volume', 'v', '--image-dir', 'build/image', '--scratch',
                      'workspaces/s', '--roms', str(roms), '--out', str(Path(tmp, 'o'))]
            with unittest.mock.patch.object(engine_smoke, 'docker') as docker:
                code, out = self.run_main(*common, '--saves-in', str(Path(tmp, 'none')))
                self.assertEqual((code, out.splitlines()[-1]), (2, 'smoke-exit=2'))
                self.assertIn('no saved character there', out)
                Path(tmp, 'empty').mkdir()
                code, out = self.run_main(*common, '--saves-in', str(Path(tmp, 'empty')))
                self.assertEqual(code, 2)
                docker.assert_not_called()
            saves = Path(tmp, 'kept')
            (saves / 'p5c144bf4').mkdir(parents=True)
            (saves / 'p5c144bf4' / 'm00a.aws').write_bytes(b'AWS')
            sha = engine_smoke.sha256(engine)
            calls = []

            def fake(*args, **kw):
                calls.append(args)
                if '/out/probe.sh' in args:
                    o = Path(next(a for a in args if str(a).endswith(':/out'))[:-5])
                    (o / 'logs').mkdir(parents=True, exist_ok=True)
                    (o / 'logs' / 'steps.log').write_text('00:00 smoke RESULT FAIL stub run\n', encoding='utf-8')
                return subprocess.CompletedProcess(args, 0, 'world=\nreadback=%s\n' % sha, '')
            with unittest.mock.patch.object(engine_smoke, 'docker', side_effect=fake):
                self.run_main(*common, '--saves-in', str(saves), '--saves-out')
            prep = next(c for c in calls if c[c.index('--name') + 1].endswith('-prep'))
            clean = next(c for c in calls if c[c.index('--name') + 1].endswith('-clean'))
            self.assertIn('%s:/si:ro' % saves.resolve().as_posix(), prep)
            self.assertIn('$X $D open part=DH0 + write "$P" "id1/saves/$N"', prep[-1])
            self.assertLess(prep[-1].index('id1/saves/$N'), prep[-1].index('read AmiWind /tmp/back'))
            # the named save files (dbg savegame file NAME: saves/files) go in too, when the kept saves hold any
            self.assertIn('if [ -d /si/files ]; then', prep[-1])
            self.assertIn('$X $D open part=DH0 + write /si/files id1/saves/files', prep[-1])
            self.assertLess(prep[-1].index('write /si/files id1/saves/files'), prep[-1].index('read AmiWind /tmp/back'))
            self.assertIn('%s:/out' % Path(tmp, 'o').resolve(), clean)
            script = next(a for a in clean if 'rm -rf /vol/workspaces/s' in str(a))
            self.assertLess(script.index('read id1/saves /out/saves'), script.index('rm -rf /vol/workspaces/s'))
            # and come back out: the whole id1/saves is read, its files folder with it (no narrower read)
            self.assertNotIn('read id1/saves/p', script)
            self.assertNotIn('read id1/saves/files', script)
            # without the switches, neither
            calls.clear()
            with unittest.mock.patch.object(engine_smoke, 'docker', side_effect=fake):
                self.run_main(*common)
            self.assertNotIn('id1/saves', ' '.join(str(a) for c in calls for a in c))
        src = (ROOT / 'tools/engine_smoke.py').read_text(encoding='utf-8')
        self.assertIn("lib.session_text(args.macro, saves=args.saves_in, equiv=args.equiv)", src)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_probe_parses(self):
        with tempfile.TemporaryDirectory() as tmp:
            probe = Path(tmp, 'probe.sh')
            probe.write_text(engine_smoke.PROBE, encoding='utf-8', newline='\n')
            result = subprocess.run(['sh', '-n', str(probe)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_state_reads_wait_for_a_complete_file(self):
        """Gate 1907 flake: a state file caught mid-write gave an empty value; st() reads only complete copies."""
        text = engine_smoke.PROBE
        start = text.index('st(){')
        body = text[start:text.index('done; }', start) + len('done; }')]
        with tempfile.TemporaryDirectory() as tmp:
            awctl = Path(tmp, 'awctl')
            awctl.mkdir()
            script = Path(tmp, 'st.sh')
            # 10 tries x 0.2 s: the half-written case below completes after 1 s, well inside them
            script.write_text('R=%s\nSTATE_TRIES=10\n%s\nst realtime\n' % (Path(tmp).as_posix(), body),
                              encoding='utf-8', newline='\n')
            state = awctl / 'state.txt'
            state.write_text('commands 1\nrealtime 62.10\nmap seyda\nend\n', encoding='utf-8', newline='\n')
            done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=120)
            self.assertEqual(done.stdout.strip(), '62.10')
            # half written: no "end" line yet; the game finishes the write while st() waits
            state.write_text('commands 1\nreal', encoding='utf-8', newline='\n')
            proc = subprocess.Popen(['sh', str(script)], stdout=subprocess.PIPE, text=True)
            import time
            time.sleep(1.0)
            state.write_text('commands 2\nrealtime 63.40\nmap seyda\nend\n', encoding='utf-8', newline='\n')
            out, _ = proc.communicate(timeout=120)
            self.assertEqual(out.strip(), '63.40')
            # never completed: an empty value after the retries, never a partial one
            state.write_text('commands 3\nrealtime 6', encoding='utf-8', newline='\n')
            done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=120)
            self.assertEqual(done.stdout.strip(), '')

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_a_window_with_ticks_moving_is_not_a_stall(self):
        """LOAD-STALL-SESSIONS-59: realtime standing while the engine's ticks move and a window is open (screen not
        game) passes the wait; neither moving, or the game screen with only ticks moving, is a stall as before."""
        text = engine_smoke.PROBE
        start = text.index('play(){')
        end = text.index('(realtime $r1 -> $r2)"; }', start) + len('(realtime $r1 -> $r2)"; }')
        body = text[text.index('stre(){'):start] + text[start:end]

        def verdict(before, after):
            stubs = ('P=1\nK=1\nst(){ if [ $P = 1 ]; then set -- "$1" %s; else set -- "$1" %s; fi\n'
                     '  case "$1" in realtime) echo "$2";; ticks) echo "$3";; screen) echo "$4";; esac; }\n'
                     'alive(){ return 0; }\nsleep(){ P=2; }\nlog(){ echo "log $*"; }\n'
                     'finish(){ echo "$1"; exit 0; }\n') % (before, after)
            done = subprocess.run(['sh', '-c', stubs + body + '\nplay 3 "a script"\necho ok\n'],
                                  capture_output=True, text=True, timeout=60)
            return done.stdout.strip().splitlines()[-1]
        self.assertEqual(verdict('71.20 10 game', '74.20 50 game'), 'ok')
        self.assertEqual(verdict('71.20 10 inventory', '71.20 14 inventory'), 'ok')
        self.assertEqual(verdict('71.20 10 inventory', '71.20 10 inventory'),
                         'FAIL game stalled during a script (realtime 71.20 -> 71.20)')
        # ARRIVAL-LONG-FRAME-DEV6-59: the game screen with only the ticks moving is a long frame (busy): it gets the
        # grace and, when realtime never moves again, fails as a long frame, never as a stall
        self.assertEqual(verdict('71.20 10 game', '71.20 14 game'),
                         'FAIL long frame (busy) during a script: realtime stood at 71.20 for 3 s and 60 s more while '
                         'the engine ran (ticks 10 -> 14), not a disk stall')
        # ... and passes, named a long frame, when realtime moves again inside the grace
        stubs = ('K=1\nN=0\nst(){ case "$1" in realtime) [ $N -ge 6 ] && echo 75.00 || echo 71.20;; '
                 'ticks) echo $((10+N));; screen) echo game;; esac; }\n'
                 'alive(){ return 0; }\nsleep(){ N=$((N+1)); }\nlog(){ echo "log $*"; }\nfinish(){ echo "$1"; exit 0; }\n')
        done = subprocess.run(['sh', '-c', stubs + body + '\nplay 3 "a script"\necho ok\n'],
                              capture_output=True, text=True, timeout=60)
        lines = done.stdout.strip().splitlines()
        self.assertEqual(lines[-1], 'ok')
        self.assertTrue(lines[-2].startswith('log long frame (busy) during a script: realtime stood at 71.20'), lines)
        # an engine without the ticks line: as before
        self.assertEqual(verdict('71.20 "" menu', '71.20 "" menu'),
                         'FAIL game stalled during a script (realtime 71.20 -> 71.20)')
        # the session patch (fsuae_session.py STALL_FROM) still finds its line exactly once
        self.assertEqual(text.count('|| finish "FAIL game stalled during $2 (realtime $r1 -> $r2)"; }'), 1)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_a_frame_without_heartbeat_gets_a_grace_before_the_stall(self):
        """SESSION-STALL-AFTER-LONG-FRAME-62: the state file is written between frames and on the heartbeat only, so a
        frame of several seconds without a heartbeat left realtime and ticks standing over a 1 s wait, and the session
        was called stalled while the game was still working. Both standing now get STALL_GRACE seconds; a frame that
        ends inside it is logged and the wait passes; a game that never moves again is still a stall."""
        text = engine_smoke.PROBE
        self.assertIn('STALL_GRACE:-30', text)
        start = text.index('play(){')
        end = text.index('(realtime $r1 -> $r2)"; }', start) + len('(realtime $r1 -> $r2)"; }')
        body = text[text.index('stre(){'):start] + text[start:end]

        def run(moves_at, what, grace=''):
            # sleep() is one second; from the sleep numbered moves_at on, realtime and/or the ticks move
            stubs = ('K=1\nN=0\n%s'
                     'st(){ case "$1" in realtime) [ %d -ge 0 ] && [ $N -ge %d ] && [ %s = 1 ] && echo 76.00 || echo 69.21;; '
                     'ticks) [ %d -ge 0 ] && [ $N -ge %d ] && echo $((14441+N)) || echo 14441;; screen) echo game;; esac; }\n'
                     'alive(){ return 0; }\nsleep(){ N=$((N+1)); }\nlog(){ echo "log $*"; }\n'
                     'finish(){ echo "$1 after $N s"; exit 0; }\n') % (
                         grace, moves_at, moves_at, 1 if what == 'clock' else 0, moves_at, moves_at)
            done = subprocess.run(['sh', '-c', stubs + body + '\nplay 1 "a script"\necho "ok after $N s"\n'],
                                  capture_output=True, text=True, timeout=60)
            return done.stdout.strip().splitlines()
        # the frame ends 8 s in (as the 6.8 s script-file frame of the talk session): logged, passes
        lines = run(8, 'clock')
        self.assertEqual(lines[-1], 'ok after 8 s', lines)
        self.assertEqual(lines[-2], 'log long frame during a script: realtime 69.21 and ticks 14441 stood for 1 s and '
                                    '7 s more, then went on (realtime 76.00, ticks 14449)')
        # nothing moves again: the stall verdict, after the grace (STALL_GRACE, 30 s by default)
        self.assertEqual(run(-1, 'clock')[-1], 'FAIL game stalled during a script (realtime 69.21 -> 69.21) after 31 s')
        self.assertEqual(run(-1, 'clock', grace='STALL_GRACE=5\n')[-1],
                         'FAIL game stalled during a script (realtime 69.21 -> 69.21) after 6 s')
        # only the ticks move after a while (a heartbeat inside the frame): the long-frame (busy) rules take over
        self.assertTrue(run(4, 'ticks')[-1].startswith('FAIL long frame (busy) during a script: realtime stood at 69.21'),
                        run(4, 'ticks'))

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_zone_full_fails_a_pass_from_32_mb(self):
        """CHIM-ZONE-BUDGET-33 (v0.0.51): a CHIM chunk waiting for room in the zone fails the smoke from 32 MB of Fast
        RAM; at 16 MB the retries are the known cost; --allow-zone-full only counts them."""
        text = engine_smoke.PROBE
        start = text.index('zonefull(){')
        body = text[start:text.index('exit 0; }', start) + len('exit 0; }')]
        line = ('CHIM: chunk 395 not loaded: zone full (model 7530, 10896 bytes; largest free 4544, free 5792, '
                'locked 6696768 of 6720064); retrying\n')

        def verdict(fast_mb, lines, allow='fail', result='PASS boot'):
            with tempfile.TemporaryDirectory() as tmp:
                awctl = Path(tmp, 'awctl')
                awctl.mkdir()
                (awctl / 'console.log').write_text('Loading audio: 12 mixer updates\n' + line * lines,
                                                   encoding='utf-8', newline='\n')
                stubs = ('st(){ case "$1" in efrags_bad) echo 0;; screen) echo game;; esac; }\n'
                         'alive(){ return 1; }\nsleep(){ :; }\nlog(){ echo "$*"; }\nFP=999999\nXP=999999\n')
                script = Path(tmp, 'finish.sh')
                script.write_text('R=%s\nFASTMB=%d\nZONEFULL=%s\n%s%s\nfinish "%s"\n'
                                  % (Path(tmp).as_posix(), fast_mb, allow, stubs, body, result),
                                  encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=60)
                return done.stdout.strip().splitlines()[-1]
        self.assertEqual(verdict(32, 0), 'smoke RESULT PASS boot')
        self.assertEqual(verdict(32, 3), 'smoke RESULT FAIL CHIM zone full 3 times at 32 MB of Fast RAM (none '
                                         'allowed from 32 MB: CHIM-ZONE-BUDGET-33)')
        self.assertEqual(verdict(128, 1)[:32], 'smoke RESULT FAIL CHIM zone full')
        self.assertEqual(verdict(16, 405), 'smoke RESULT PASS boot')
        self.assertEqual(verdict(32, 3, allow='allow'), 'smoke RESULT PASS boot')
        self.assertEqual(verdict(32, 3, result='FAIL music not reading'), 'smoke RESULT FAIL music not reading')

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_engine_error_lines_fail_a_pass(self):
        """ENGINE-REGRESSION-GUARDS-67: a packet overflow, a Message overflow, a dropped or unreadable frame update and any
        Host_Error in the console fail the run (the maintainer's game of 17 November 2026 ended on such lines); a clean
        console passes; --allow-engine-errors (ENGERR=allow) only counts them; an earlier FAIL stays the result."""
        text = engine_smoke.PROBE
        start = text.index('zonefull(){')
        body = text[start:text.index('exit 0; }', start) + len('exit 0; }')]

        def verdict(lines, allow='fail', result='PASS boot'):
            with tempfile.TemporaryDirectory() as tmp:
                awctl = Path(tmp, 'awctl')
                awctl.mkdir()
                (awctl / 'console.log').write_text('Scene ready: seyda, 1089 ms\nSaved Autosave 1 (13037 bytes, '
                                                   'generation 7).\n' + ''.join(l + '\n' for l in lines),
                                                   encoding='utf-8', newline='\n')
                stubs = ('st(){ case "$1" in efrags_bad) echo 0;; screen) echo game;; esac; }\n'
                         'alive(){ return 1; }\nsleep(){ :; }\nlog(){ echo "$*"; }\nFP=999999\nXP=999999\n')
                script = Path(tmp, 'finish.sh')
                script.write_text('R=%s\nFASTMB=32\nENGERR=%s\n%s%s\nfinish "%s"\n'
                                  % (Path(tmp).as_posix(), allow, stubs, body, result), encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=60)
                return done.stdout.strip().splitlines()[-1]
        self.assertEqual(verdict([]), 'smoke RESULT PASS boot')
        for bad in ('packet overflow', 'SZ_GetSpace: overflowHost_Error: CL_ParseServerMessage: Illegible server message',
                    'Message overflow caught (3 so far): the entity updates, 1490 bytes; not sent',
                    'Frame update dropped (1 so far): an entity update past the end of the message',
                    'Host_Error: ED_ParseEntity: unclosed render metadata', 'SZ_GetSpace: overflow'):
            got = verdict([bad, bad])
            self.assertTrue(got.startswith('smoke RESULT FAIL 2 engine error lines in the console '
                                           '(ENGINE-REGRESSION-GUARDS-67), the first: '), got)
            self.assertIn(bad[:40], got)
        self.assertEqual(verdict(['packet overflow'] * 5, allow='allow'), 'smoke RESULT PASS boot')
        self.assertEqual(verdict(['packet overflow'], result='FAIL music not reading'),
                         'smoke RESULT FAIL music not reading')
        # an ordinary line that only mentions an overflow in other words is not one of them
        self.assertEqual(verdict(['Explored map: 0 cells and 0 rooms did not fit the save']), 'smoke RESULT PASS boot')
        self.assertIn("'--allow-engine-errors'", Path(engine_smoke.__file__).read_text(encoding='utf-8'))

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_a_test_aids_forced_error_lines_never_fail_a_pass(self):
        """SMOKE-FORCED-ERROR-LINES-FAIL-RUN-74: a test aid (dbg loadfail, dbg hosterror, dbg mempurge test) prints a
        Host_Error line for each error it forces, and the state file counts those apart (errors_forced). A run whose
        state counts no error of its own leaves those lines out, as the AW-RECOVER rule does for the counts; an error of
        its own, no state read, or any other engine line still fails it (mechanics/performance/memory_purge failed on its
        own forced shortage in the v0.0.74-dev8 wave, its state file errors 0, errors_forced 2)."""
        text = engine_smoke.PROBE
        start = text.index('zonefull(){')
        body = text[start:text.index('exit 0; }', start) + len('exit 0; }')]

        def verdict(lines, errors, forced):
            with tempfile.TemporaryDirectory() as tmp:
                awctl = Path(tmp, 'awctl')
                awctl.mkdir()
                (awctl / 'console.log').write_text('Scene ready: seyda, 1089 ms\n' + ''.join(l + '\n' for l in lines),
                                                   encoding='utf-8', newline='\n')
                stubs = ('st(){ case "$1" in efrags_bad) echo 0;; screen) echo game;; errors) echo %s;; '
                         'errors_forced) echo %s;; esac; }\n'
                         'alive(){ return 1; }\nsleep(){ :; }\nlog(){ echo "$*"; }\nFP=999999\nXP=999999\n'
                         % (errors, forced))
                script = Path(tmp, 'finish.sh')
                script.write_text('R=%s\nFASTMB=32\nENGERR=fail\n%s%s\nfinish "PASS boot"\n'
                                  % (Path(tmp).as_posix(), stubs, body), encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=60)
                return done.stdout.strip().splitlines()[-1]
        purge = ['Host_Error: Not enough memory for the load: fast dbg mempurge test needs 2380896 bytes, 2315360 free',
                 'Memory: seyda loaded on the retry after the emergency purge.',
                 'Host_Error: forced error in a script step (dbg hosterror script)']
        self.assertEqual(verdict(purge, 0, 2), 'smoke RESULT PASS boot')
        # no forced error counted, or no state read: the lines are the run's own
        for errors, forced in ((0, 0), ('', ''), ('', 2)):
            got = verdict(purge, errors, forced)
            self.assertTrue(got.startswith('smoke RESULT FAIL 2 engine error lines in the console '
                                           '(ENGINE-REGRESSION-GUARDS-67), the first: Host_Error: Not enough memory'),
                            (errors, forced, got))
        # an error of the run's own fails it by its count first
        self.assertTrue(verdict(purge, 1, 2).startswith('smoke RESULT FAIL an error in play was recovered 1 times'))
        # every other engine line still fails a run with forced errors
        got = verdict(purge + ['Message overflow caught (3 so far): the entity updates, 1490 bytes; not sent'], 0, 2)
        self.assertTrue(got.startswith('smoke RESULT FAIL 1 engine error lines in the console '
                                       '(ENGINE-REGRESSION-GUARDS-67), the first: Message overflow caught'), got)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_a_netstat_reading_over_the_ceiling_or_with_updates_not_sent_fails_a_pass(self):
        """ENGINE-REGRESSION-GUARDS-67 (NET-VIVEC-ENTITY-PACKET-OVERFLOW-66): a dbg netstat reading in the console whose
        fullest frame since the map started wanted more than the game's own connection carries, or that counts a frame
        update not sent, fails the run; clean readings pass; ENGERR=allow only logs it; an earlier FAIL stays."""
        text = engine_smoke.PROBE
        start = text.index('zonefull(){')
        body = text[start:text.index('exit 0; }', start) + len('exit 0; }')]

        def reading(where, fullest, dropped):
            return ("Frame update on %s: 212 entities in sight want 6120 bytes, room 8000 (a network packet 1024, the "
                    "game's own connection up to 8192, its buffer 16388); 212 sent in 6120 bytes, 0 wait for the next "
                    "frames\nSince the map started: 812 frames, 4 with updates waiting, 300 over 1024 bytes; the fullest "
                    "wanted %d bytes for 260 entities (room 8000, 9 waited); %d frame updates not sent\n"
                    "  4410 bytes: 120 x vivec/static_0012.mdl\n" % (where, fullest, dropped))

        def verdict(console, allow='fail', result='PASS boot'):
            with tempfile.TemporaryDirectory() as tmp:
                awctl = Path(tmp, 'awctl')
                awctl.mkdir()
                (awctl / 'console.log').write_text('Scene ready: seyda, 1089 ms\n' + console, encoding='utf-8',
                                                   newline='\n')
                stubs = ('st(){ case "$1" in efrags_bad) echo 0;; screen) echo game;; esac; }\n'
                         'alive(){ return 1; }\nsleep(){ :; }\nlog(){ echo "$*"; }\nFP=999999\nXP=999999\n')
                script = Path(tmp, 'finish.sh')
                script.write_text('R=%s\nFASTMB=32\nENGERR=%s\n%s%s\nfinish "%s"\n'
                                  % (Path(tmp).as_posix(), allow, stubs, body, result), encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=60)
                return done.stdout.strip().splitlines()[-1]
        self.assertEqual(verdict(''), 'smoke RESULT PASS boot')
        self.assertEqual(verdict(reading('seyda', 3120, 0) + reading('vivec', 8192, 0)), 'smoke RESULT PASS boot')
        self.assertEqual(verdict(reading('seyda', 3120, 0) + reading('vivec', 9420, 0)),
                         'smoke RESULT FAIL dbg netstat in vivec: the fullest frame wanted 9420 bytes against the '
                         'ceiling 8192, 0 frame updates not sent (ENGINE-REGRESSION-GUARDS-67)')
        self.assertEqual(verdict(reading('vivec', 7410, 3)),
                         'smoke RESULT FAIL dbg netstat in vivec: the fullest frame wanted 7410 bytes against the '
                         'ceiling 8192, 3 frame updates not sent (ENGINE-REGRESSION-GUARDS-67)')
        self.assertEqual(verdict(reading('vivec', 9420, 3), allow='allow'), 'smoke RESULT PASS boot')
        self.assertEqual(verdict(reading('vivec', 9420, 3), result='FAIL music not reading'),
                         'smoke RESULT FAIL music not reading')
        # each stop of the plain route takes its reading
        for where in ('netstat_at "Seyda Neen"', 'netstat_at "$(st server)"', 'netstat_at "wild stop $ws"'):
            self.assertIn(where, text)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_engines_own_netstat_lines_are_judged(self):
        """SMOKE-NETSTAT-READING-NEVER-READ-71: the engine's dbg netstat prints "Method ... receive buffer N",
        "Last frame on MAP: ..." and "Since then: ... the fullest frame N bytes ...; N frame messages not sent" (sv_main.c
        SV_NetStat_f since v0.0.67-dev3), and the smoke looked only for the first engine's lines, so every reading went
        unjudged. The lines here are made from the engine's own format strings, so a change there fails this test."""
        sv = (ROOT / 'engine' / 'aga' / 'src' / 'sv_main.c').read_text(encoding='utf-8', errors='replace')
        for part in ('"Method %s (aw_net_method %ld)%s%ld; room %ld bytes (aw_net_frame %ld, up to aw_net_max %ld), "',
                     '"receive buffer %ld; grown %ld times',
                     '"Last frame on %s: %ld entities in sight want %ld bytes, budget %ld; %ld sent in %ld bytes, %ld wait',
                     '"Since then: %ld frames, %ld with updates waiting, %ld over %ld bytes; the fullest frame %ld bytes',
                     '"average; %ld frame messages not sent'):
            self.assertIn(part, sv)
        text = engine_smoke.PROBE
        start = text.index('zonefull(){')
        body = text[start:text.index('exit 0; }', start) + len('exit 0; }')]

        def reading(where, fullest, buffer, dropped):
            return ('Method FULL (aw_net_method 1), budget the room 32768; room 32768 bytes (aw_net_frame 32768, up to '
                    'aw_net_max 262144), receive buffer %d; grown 0 times (last 0 to 0 for a frame of 0 bytes)\n'
                    'Last frame on %s: 67 entities in sight want 900 bytes, budget 32744; 67 sent in 900 bytes, 0 wait\n'
                    'Since then: 85 frames, 0 with updates waiting, 0 over 1024 bytes; the fullest frame %d bytes (2%% of '
                    'the room, 67 entities, 0 waited); longest wait 0 frames, 0 updates waited 0.0 frames on average; %d '
                    'frame messages not sent\n  244 bytes: 16 x progs/c_f60026f23b07_k.mdl\n'
                    % (buffer, where, fullest, dropped))

        def verdict(console):
            with tempfile.TemporaryDirectory() as tmp:
                awctl = Path(tmp, 'awctl')
                awctl.mkdir()
                (awctl / 'console.log').write_text('Scene ready: seyda, 1089 ms\n' + console, encoding='utf-8',
                                                   newline='\n')
                stubs = ('st(){ case "$1" in efrags_bad) echo 0;; screen) echo game;; esac; }\n'
                         'alive(){ return 1; }\nsleep(){ :; }\nlog(){ echo "$*"; }\nFP=999999\nXP=999999\n')
                script = Path(tmp, 'finish.sh')
                script.write_text('R=%s\nFASTMB=32\nENGERR=fail\n%s%s\nfinish "PASS boot"\n'
                                  % (Path(tmp).as_posix(), stubs, body), encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=60)
                return done.stdout.strip().splitlines()[-1]
        self.assertEqual(verdict(reading('seyda', 938, 65536, 0) + reading('balmora', 300, 65536, 0)),
                         'smoke RESULT PASS boot')
        self.assertEqual(verdict(reading('seyda', 938, 65536, 0) + reading('vf0690', 70000, 65536, 0)),
                         'smoke RESULT FAIL dbg netstat in vf0690: the fullest frame 70000 bytes against the receive '
                         'buffer 65536, 0 frame messages not sent (ENGINE-REGRESSION-GUARDS-67)')
        self.assertEqual(verdict(reading('vivec_city', 2400, 65536, 2)),
                         'smoke RESULT FAIL dbg netstat in vivec_city: the fullest frame 2400 bytes against the receive '
                         'buffer 65536, 2 frame messages not sent (ENGINE-REGRESSION-GUARDS-67)')
        self.assertIn("grep '^Since then: '", text)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_wild_stops_count_the_creatures_near_the_player_sent_and_drawn(self):
        """OUTDOOR-CREATURES-MISSING-66, SMOKE-WILD-STOP-IN-TOWN-71: the one wild stop before lay in the Seyda Neen town
        map (-13677 -61720) and counted every creature edict of the map, so v0.0.70-dev7 passed with no creature near the
        player in the wild. A wild stop must be a region frame map, and there creatures must be alive near the player,
        sent to the client and in its draw list (the engine's "chim actors creatures near", whose line format the test
        takes from aw_actors.c); the old engine gives no answer and fails; each failure names itself."""
        src = (ROOT / 'engine' / 'aga' / 'src' / 'aw_actors.c').read_text(encoding='utf-8', errors='replace')
        fmt = ('"Creatures near: %d alive within %.0f units of the player (%d sent to the client in the last frame, %d in "\n'
               '\t\t"its draw list); %d dead there, %d alive farther away"')
        self.assertIn(fmt, src)
        text = engine_smoke.PROBE
        self.assertNotIn('${WILD:--13677 -61720}', text)       # the stop inside the Seyda Neen town map is gone
        self.assertIn('set -- ${WILDS:--27852 -70431 -9817 -48542}', text)   # the second: his v0.0.70-dev7 spot
        self.assertIn('near_creatures "wild stop $ws ($(st server))"', text)
        self.assertIn('near_creatures "wild stop 1 after a walk of ${WALK:-2048} units north ($(st server))"', text)
        # the default stops are outside the town maps' cells (Seyda Neen -3..0 x -11..-8, Balmora -4..-2 x -4..-1,
        # Vivec 1..6 x -14..-9; tools/chim town frames)
        towns = (((-3, 0), (-11, -8)), ((-4, -2), (-4, -1)), ((1, 6), (-14, -9)))
        pts = [int(v) for v in '-27852 -70431 -9817 -48542'.split()]
        for x, y in zip(pts[0::2], pts[1::2]):
            cx, cy = x // 8192, y // 8192
            self.assertFalse(any(a <= cx <= b and c <= cy <= d for (a, b), (c, d) in towns), (cx, cy))
        helpers = ''.join(line + '\n' for line in text.splitlines() if line.startswith(('clines(){', 'since(){')))
        start = text.index('# GUARDS-BEGIN')
        guards = text[start:text.index('\nif [ "$SAVES" = check ]; then\n', start) + 1]

        def line(alive, sent, drawn):
            return ('Creatures near: %d alive within 2048 units of the player (%d sent to the client in the last frame, %d '
                    'in its draw list); 0 dead there, 5 alive farther away; the nearest Mudcrab at 412 units, 3 units above '
                    "the player's feet\n" % (alive, sent, drawn))

        def run(call, answers, server='vf0690', extra=''):
            with tempfile.TemporaryDirectory() as tmp:
                awctl = Path(tmp, 'awctl')
                awctl.mkdir()
                (awctl / 'console.log').write_text('Scene ready: %s, 900 ms\n' % server, encoding='utf-8', newline='\n')
                Path(tmp, 'answers.txt').write_text(answers, encoding='utf-8', newline='\n')
                stubs = ('K=1\nMAP1=seyda\nalive(){ return 0; }\nsleep(){ :; }\nlog(){ echo "LOG $*"; }\n'
                         'finish(){ echo "RESULT $1"; exit 0; }\n'
                         'st(){ case "$1" in server) echo %s;; local) echo "-603 2442 166";; esac; }\n'
                         'rc(){ echo "RC $1"; [ -s $R/answers.txt ] || return 0\n'
                         '  head -n 1 $R/answers.txt >> $R/awctl/console.log\n'
                         '  tail -n +2 $R/answers.txt > $R/answers.next; mv $R/answers.next $R/answers.txt; }\n' % server)
                script = Path(tmp, 'wild.sh')
                script.write_text('R=%s\n%s%s%s%s\n%s\necho RESULT returned\n'
                                  % (Path(tmp).as_posix(), extra, stubs, helpers, guards, call),
                                  encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=60)
                return [l for l in done.stdout.splitlines() if l.startswith(('RESULT', 'LOG', 'RC '))]
        out = run('near_creatures "wild stop 1 (vf0690)"', line(3, 3, 3))
        self.assertEqual(out[-1], 'RESULT returned', out)
        self.assertIn('LOG creatures near the player at wild stop 1 (vf0690) after 1 s: ' + line(3, 3, 3).strip(), out)
        self.assertIn('RC chim actors creatures near 2048', out)
        # the queue spawns a few a tick: asked again every 5 s until one is drawn
        out = run('near_creatures "wild stop 1 (vf0690)"', line(0, 0, 0) + line(2, 2, 2))
        self.assertEqual(out[-1], 'RESULT returned', out)
        self.assertEqual(sum(1 for l in out if l == 'RC chim actors creatures near 2048'), 2, out)
        # v0.0.70-dev7 in play: none near the player
        out = run('near_creatures "wild stop 1 (vf0690)"', line(0, 0, 0), extra='CREATURES_WAIT=6\n')
        self.assertTrue(out[-1].startswith('RESULT FAIL no creature alive within 2048 units of the player at wild stop 1 '
                                           '(vf0690) within 6 s (OUTDOOR-CREATURES-MISSING-66): 0 alive within'), out)
        out = run('near_creatures "wild stop 1 (vf0690)"', line(4, 0, 0), extra='CREATURES_WAIT=2\n')
        self.assertTrue(out[-1].startswith('RESULT FAIL 4 creatures alive near the player at wild stop 1 (vf0690), none '
                                           'sent to the client (OUTDOOR-CREATURES-MISSING-66)'), out)
        out = run('near_creatures "wild stop 1 (vf0690)"', line(4, 4, 0), extra='CREATURES_WAIT=2\n')
        self.assertTrue(out[-1].startswith('RESULT FAIL 4 creatures near the player at wild stop 1 (vf0690) sent to the '
                                           'client, none in its draw list (OUTDOOR-CREATURES-MISSING-66)'), out)
        # an engine without the count (v0.0.70-dev7, v0.0.71-dev1): no answer fails
        out = run('near_creatures "wild stop 1 (vf0690)"', 'Unknown command "chim actors creatures near"\n',
                  extra='CREATURES_WAIT=2\n')
        self.assertEqual(out[-1], 'RESULT FAIL no answer to chim actors creatures near at wild stop 1 (vf0690) '
                                  '(OUTDOOR-CREATURES-MISSING-66)', out)
        # a stop that lands in a town map is not the wild (the old stop landed in seyda)
        out = run('near_creatures "wild stop 1 (seyda)"', line(48, 48, 48), server='seyda')
        self.assertEqual(out[-1], 'RESULT FAIL wild stop 1 (seyda) is not in the wild: the map seyda is not a region '
                                  'frame map (SMOKE-WILD-STOP-IN-TOWN-71)', out)
        out = run('near_creatures "wild stop 1 (vf0690)"', line(0, 0, 0), extra='CREATURES=known-gap\nCREATURES_WAIT=2\n')
        self.assertEqual(out[-1], 'RESULT returned', out)
        # the walk: noclip on, the engine's own walk 2048 units north of where the player stands, off again (north:
        # east of the Bitter Coast stop lies the Seyda Neen town map, which gate 14791's walk reached)
        out = run('walk_north 2048 "wild stop 1"', 'Walk to: -603 4490.\nWalk to: reached.\n')
        self.assertEqual(out[-1], 'RESULT returned', out)
        self.assertEqual([l for l in out if l.startswith('RC ')],
                         ['RC noclip', 'RC aw_view walk -603 4490', 'RC aw_view walk off', 'RC noclip'], out)
        self.assertIn('LOG walk from wild stop 1: 2048 units north from local -603 2442 in 1 s, now local -603 2442 166 '
                      '(vf0690)', out)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_a_fight_at_a_wild_stop_is_calmed_for_its_autosave(self):
        """SMOKE-WILD-STOP-FIGHT-HOLDS-AUTOSAVE-71: the v0.0.71-dev2 delivery smoke (a full image) met three slaughterfish
        that attacked on sight at the Bitter Coast stop; the engine holds the autosave while a fight is on (aw_save.c
        autosave_hold), and the smoke failed with no autosave within 30 s. Now a wild stop counts its creatures first,
        and where no autosave comes reads the save status: a fight is calmed (notarget on, so the aggro on sight does
        not start it again, and aw_combat_cmd calm) and the autosave waited for again, notarget off after it; any other
        hold, and any hold at a stop that is not a wild one, fails as before. The fixture is that delivery's console."""
        text = engine_smoke.PROBE
        # the engine's lines the smoke reads: the hold's words, the save status's line, the calm's line, notarget's reply
        save = (ROOT / 'engine' / 'aga' / 'src' / 'aw_save.c').read_text(encoding='utf-8', errors='replace')
        self.assertIn('if(AW_PlayerInCombat())return "a fight is on";', save)
        self.assertIn('Con_Printf("Held by: %s\\n",hold?hold:"nothing");', save)
        combat = (ROOT / 'engine' / 'aga' / 'src' / 'aw_combat.c').read_text(encoding='utf-8', errors='replace')
        self.assertIn('Con_Printf("Combat: everyone calms down.\\n");', combat)
        self.assertIn('if((int)p->v.flags&FL_NOTARGET)return 0;', combat)          # the aggro on sight skips notarget
        host = (ROOT / 'engine' / 'aga' / 'src' / 'host_cmd.c').read_text(encoding='utf-8', errors='replace')
        self.assertIn('SV_ClientPrintf ("notarget ON\\n");', host)
        # the stop counts its creatures first, then waits for the autosave with a fight allowed (the old order waited
        # for the autosave first and failed before any count)
        self.assertIn('near_creatures "wild stop $ws ($(st server))"; autosaved "$M" "wild stop $ws ($(st server))" '
                      'fight-ok', text)
        self.assertNotIn('autosaved "$M" "wild stop $ws ($(st server))"; near_creatures', text)
        helpers = ''.join(line + '\n' for line in text.splitlines() if line.startswith(('clines(){', 'since(){')))
        start = text.index('# GUARDS-BEGIN')
        guards = text[start:text.index('\nif [ "$SAVES" = check ]; then\n', start) + 1]
        end = text[text.index('# ENGINE-REGRESSION-GUARDS-67: at the end'):text.index('\nfinish "PASS boot') + 1]
        fight = ('Scene ready: vf0690, 1365 ms, 9502112 hunk bytes, arrival checked\n'
                 'Combat: slaughterfish_small (level 2) attacks; seed 12317641\n'
                 'Combat: slaughterfish_small attacks on sight (Fight 100, rating 113 at 1323)\n'
                 'Combat: slaughterfish (level 2) attacks; seed 12317641\n'
                 'Combat: slaughterfish attacks on sight (Fight 100, rating 103 at 3211)\n')
        saved = 'Saved Autosave 2 (12011 bytes, generation 7).'

        def run(call, answers, extra=''):
            # the fake game: each rc call appends the next line of answers.txt to the console, '|' as a line break
            with tempfile.TemporaryDirectory() as tmp:
                awctl = Path(tmp, 'awctl')
                awctl.mkdir()
                (awctl / 'console.log').write_text('Saved Autosave 1 (12953 bytes, generation 6).\n' + fight,
                                                   encoding='utf-8', newline='\n')
                Path(tmp, 'answers.txt').write_text(''.join(a + '\n' for a in answers), encoding='utf-8', newline='\n')
                stubs = ('K=1\nMAP1=seyda\nSAVES=check\nalive(){ return 0; }\nsleep(){ :; }\nlog(){ echo "LOG $*"; }\n'
                         'finish(){ echo "RESULT $1"; exit 0; }\nst(){ case "$1" in server) echo vf0690;; esac; }\n'
                         'rc(){ echo "RC $1"; [ -s $R/answers.txt ] || return 0\n'
                         "  head -n 1 $R/answers.txt | tr '|' '\\n' >> $R/awctl/console.log\n"
                         '  tail -n +2 $R/answers.txt > $R/answers.next; mv $R/answers.next $R/answers.txt; }\n')
                script = Path(tmp, 'fight.sh')
                script.write_text('R=%s\n%s%s%s%s\n%s\necho RESULT returned\n'
                                  % (Path(tmp).as_posix(), extra, stubs, helpers, guards, call),
                                  encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=60)
                return [l for l in done.stdout.splitlines() if l.startswith(('RESULT', 'LOG', 'RC '))]
        stop = 'autosaved 2 "wild stop 1 (vf0690)" fight-ok'
        # the delivery's case: held by the fight; calmed, the autosave comes, notarget off again
        out = run(stop, ['Held by: a fight is on', 'notarget ON', 'Combat: everyone calms down.|' + saved, 'notarget OFF'],
                  extra='AUTOSAVE_WAIT=2\n')
        self.assertEqual(out[-1], 'RESULT returned', out)
        self.assertEqual([l for l in out if l.startswith('RC ')],
                         ['RC aw_save_status', 'RC notarget', 'RC aw_combat_cmd calm', 'RC notarget'], out)
        self.assertIn('LOG the autosave after wild stop 1 (vf0690) is held: a fight is on (creatures attacked on sight); '
                      'calmed: notarget ON, everyone calms down.; the autosave waited for again '
                      '(SMOKE-WILD-STOP-FIGHT-HOLDS-AUTOSAVE-71)', out)
        self.assertIn('LOG autosave after wild stop 1 (vf0690) once the fight was calmed: ' + saved, out)
        self.assertIn('LOG notarget again after wild stop 1 (vf0690): notarget OFF', out)
        # the old smoke on the same console: no fight allowed, the failure the delivery had (no question asked)
        out = run('autosaved 2 "wild stop 1 (vf0690)"', ['Held by: a fight is on'], extra='AUTOSAVE_WAIT=2\n')
        self.assertEqual(out, ['RESULT FAIL no autosave within 2 s after wild stop 1 (vf0690) '
                               '(ENGINE-REGRESSION-GUARDS-67); the last save line: '], out)
        # any other hold fails as before, now with the hold named, and nothing is calmed
        out = run(stop, ['Held by: the player is under water'], extra='AUTOSAVE_WAIT=2\n')
        self.assertEqual(out, ['RC aw_save_status', 'RESULT FAIL no autosave within 2 s after wild stop 1 (vf0690) '
                               '(ENGINE-REGRESSION-GUARDS-67); the save status: held by the player is under water; the '
                               'last save line: '], out)
        # calmed, and still no autosave: the failure names what holds it then
        out = run(stop, ['Held by: a fight is on', 'notarget ON', 'Combat: everyone calms down.',
                         'Held by: the player is not on the ground'], extra='AUTOSAVE_WAIT=2\n')
        self.assertEqual(out[-1], 'RESULT FAIL no autosave within 2 s after wild stop 1 (vf0690) '
                                  '(ENGINE-REGRESSION-GUARDS-67); the save status: held by the player is not on the '
                                  'ground; the last save line: ', out)
        # an autosave written while the creatures were counted: no question, no calm
        out = run(stop, [], extra='AUTOSAVE_WAIT=2\nprintf "%s\\n" "' + saved + '" >> $R/awctl/console.log\n')
        self.assertEqual(out, ['LOG autosave after wild stop 1 (vf0690): ' + saved, 'RESULT returned'], out)
        # the end of the run: a fight the last stop's creatures started is calmed, then nothing may hold the save
        out = run(end, ['Held by: a fight is on', 'notarget ON', 'Combat: everyone calms down.',
                        'Held by: nothing|autosaves -> 3|Last save: Autosave 3 written', 'notarget OFF'])
        self.assertEqual(out[-1], 'RESULT returned', out)
        self.assertIn('LOG save status at the end: held by nothing; autosaves -> 3 Last save: Autosave 3 written ', out)
        self.assertIn('LOG notarget again after the end: notarget OFF', out)
        out = run(end, ['Held by: a fight is on', 'notarget ON', 'Combat: everyone calms down.',
                        'Held by: a menu or the console is open', 'notarget OFF'])
        self.assertEqual(out[-1], 'RESULT FAIL the save status at the end: held by a menu or the console is open '
                                  '(ENGINE-REGRESSION-GUARDS-67)', out)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_guards_an_autosave_on_every_map_change_and_creatures_outdoors(self):
        """ENGINE-REGRESSION-GUARDS-67: on the plain route (the gate's smoke) every map change must write its autosave
        within AUTOSAVE_WAIT s, the outdoor stops must have creatures alive, and the save status must hold nothing at
        the end; each failure names itself. The game's answers are written into a fake console by a fake rc."""
        text = engine_smoke.PROBE
        helpers = ''.join(line + '\n' for line in text.splitlines()
                          if line.startswith(('clines(){', 'since(){')))
        start = text.index('# GUARDS-BEGIN')
        guards = text[start:text.index('\nif [ "$SAVES" = check ]; then\n', start) + 1]
        self.assertIn('autosaved(){', guards)
        self.assertIn('creatures(){', guards)
        self.assertIn('M=$(clines); rc "dbg tp $TP"', text)                     # every load of the route is marked
        self.assertIn('autosaved "$M" "the load of $(st server) ($r of $REPEAT)"', text)
        self.assertIn('autosaved "$M" "$MAP1 again (before load $r of $REPEAT)"', text)
        self.assertIn('near_creatures "wild stop $ws ($(st server))"', text)   # the wild stops (v0.0.71), below
        self.assertIn('[ "$h" = nothing ] || finish "FAIL the save status at the end', text)

        def run(console, call, answers='', extra=''):
            with tempfile.TemporaryDirectory() as tmp:
                awctl = Path(tmp, 'awctl')
                awctl.mkdir()
                (awctl / 'console.log').write_text(console, encoding='utf-8', newline='\n')
                Path(tmp, 'answers.txt').write_text(answers, encoding='utf-8', newline='\n')
                stubs = ('K=1\nMAP1=seyda\nTP="-21800 -12300"\nalive(){ return 0; }\nsleep(){ :; }\n'
                         'log(){ echo "LOG $*"; }\nfinish(){ echo "RESULT $1"; exit 0; }\n'
                         'st(){ case "$1" in server) echo vf0877;; esac; }\n'
                         # the fake game: every answer at the first command, or with ROWS=1 one line per command
                         'rc(){ echo "RC $1"; [ -s $R/answers.txt ] || return 0\n'
                         '  if [ "${ROWS:-0}" = 1 ]; then head -n 1 $R/answers.txt >> $R/awctl/console.log\n'
                         '    tail -n +2 $R/answers.txt > $R/answers.next; mv $R/answers.next $R/answers.txt\n'
                         '  else cat $R/answers.txt >> $R/awctl/console.log; : > $R/answers.txt; fi; }\n')
                script = Path(tmp, 'guards.sh')
                script.write_text('R=%s\n%s%s%s%s\n%s\necho RESULT returned\n'
                                  % (Path(tmp).as_posix(), extra, stubs, helpers, guards, call),
                                  encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=60)
                return [l for l in done.stdout.splitlines() if l.startswith(('RESULT', 'LOG', 'RC '))]
        loads = 'Scene ready: seyda, 1089 ms\n'
        # an autosave after the mark: the step goes on and says which
        out = run(loads + 'Scene ready: balmora, 900 ms\nSaved Autosave 2 (13037 bytes, generation 8).\n',
                  'autosaved 1 "the load of balmora"', extra='AUTOSAVE_WAIT=2\n')
        self.assertEqual(out[-1], 'RESULT returned', out)
        self.assertIn('LOG autosave after the load of balmora: Saved Autosave 2 (13037 bytes, generation 8).', out)
        # an autosave only before the mark does not count; the failure names the last save line after it
        out = run('Saved Autosave 1 (12000 bytes, generation 7).\n' + loads +
                  'Save queued: Autosave 2 is written when the running script step ends.\n',
                  'autosaved 2 "the load of balmora"', extra='AUTOSAVE_WAIT=2\n')
        self.assertEqual(out[-1], 'RESULT FAIL no autosave within 2 s after the load of balmora '
                                  '(ENGINE-REGRESSION-GUARDS-67); the last save line: Save queued: Autosave 2 is written '
                                  'when the running script step ends.', out)
        # SAVES=off (a MiniWind, a script, another route): nothing is asked
        out = run(loads, 'autosaved 1 "a load"', extra='SAVES=off\n')
        self.assertEqual(out[-1], 'RESULT returned', out)
        table = ('chim actors table 1 (actors join from the actor table): joins 9, records 120, queued 40, without a model '
                 '0, not an actor 0, queue full 0; levelled 12 (kept picks 3, nothing 0, no model 0; player level 1, seed 7); '
                 'town cells joined 4, home cells joined 2\n')
        alive = 'Creatures on: 4 alive, 0 released now, 0 spawns skipped while off (outdoor creatures; not saved)\n'
        none = 'Creatures on: 0 alive, 0 released now, 0 spawns skipped while off (outdoor creatures; not saved)\n'
        sweep = ('Sweep of vf0877 (the loaded area; containers have no runtime class yet):\n'
                 ' actors: map 3, live 3; corpses: map 0, live 0; 0 without a model, 0 without animation; hidden on '
                 'purpose: 0 disabled by a script, 0 by the opening\nSWEEP RESULT ok failures=0 ms=12 map=vf0877\n')
        out = run(loads, 'creatures "the wild stop"', answers=alive + table + sweep)
        self.assertEqual(out[-1], 'RESULT returned', out)
        self.assertIn('LOG creatures at the wild stop: 4 alive after 1 s; the actor table: 12 levelled, 0 rolled nothing, '
                      '40 actors queued; dbg sweep actors: map 3, live 3 (ok failures=0)', out)
        # an engine without the sweep's answer: the count still stands
        out = run(loads, 'creatures "the wild stop"', answers=alive + table)
        self.assertEqual(out[-1], 'RESULT returned', out)
        self.assertIn('LOG creatures at the wild stop: 4 alive after 1 s; the actor table: 12 levelled, 0 rolled nothing, '
                      '40 actors queued; dbg sweep actors: no answer ()', out)
        out = run(loads, 'creatures "the wild stop"', answers=none + table)
        self.assertEqual(out[-1], 'RESULT FAIL no outdoor creature alive at the wild stop within 60 s '
                                  '(ENGINE-REGRESSION-GUARDS-67, OUTDOOR-CREATURES-MISSING-66); the actor table: 12 '
                                  'levelled, 0 rolled nothing, 40 actors queued', out)
        # gate 11306: none alive at the first count, the queued actors join later: the count is asked again
        # (the fake rc answers each call with the next line of the file)
        out = run(loads, 'creatures "Seyda Neen"',
                  answers=table + 'SWEEP RESULT ok failures=0 ms=4 map=seyda\n' + none + none + alive, extra='ROWS=1\n')
        self.assertEqual(out[-1], 'RESULT returned', out)
        self.assertIn('LOG creatures at Seyda Neen: 4 alive after 11 s; the actor table: 12 levelled, 0 rolled nothing, '
                      '40 actors queued; dbg sweep actors: no answer (ok failures=0)', out)
        self.assertEqual(sum(1 for l in out if l == 'RC chim actors creatures on'), 3, out)
        # a known gap (the form ACTOR-TABLE-SAME-MAP-RELOAD-67 had until its fix: no cell joined again when the preset
        # reloaded the map in play): asked for 10 s, logged, never failing; a count above none says the gap passes now
        out = run(loads, 'creatures "Seyda Neen after the reload" GAP-ONE-67', answers=none + table)
        self.assertEqual(out[-1], 'RESULT returned', out)
        self.assertIn('LOG known gap GAP-ONE-67 at Seyda Neen after the reload: still no creature alive', out)
        self.assertEqual(sum(1 for l in out if l == 'RC chim actors creatures on'), 2, out)
        out = run(loads, 'creatures "Seyda Neen after the reload" GAP-ONE-67', answers=alive + table)
        self.assertIn('LOG known gap GAP-ONE-67 passes now at Seyda Neen after the reload: check the register', out)
        # Seyda Neen's hard count is the map's first load, before the preset reloads it; the count after the reload is a
        # hard check too since the engine joins a map spawned again under its own name (ACTOR-TABLE-SAME-MAP-RELOAD-67):
        # no known gap left on it
        self.assertLess(text.index('  creatures "Seyda Neen"\n'), text.index('rc "aw_debug_hors 0"'))
        self.assertIn('  creatures "Seyda Neen after the preset\'s reload"\n', text)
        self.assertNotIn('ACTOR-TABLE-SAME-MAP-RELOAD-67\n', text)
        out = run(loads, 'creatures "Seyda Neen after the preset\'s reload"', answers=none + table)
        self.assertTrue(out[-1].startswith('RESULT FAIL no outdoor creature alive at Seyda Neen after the preset\'s '
                                           'reload within 60 s'), out)
        out = run(loads, 'creatures "the wild stop"', answers=none + table, extra='CREATURES=known-gap\n')
        self.assertEqual(out[-1], 'RESULT returned', out)
        # a stop's dbg netstat reading is logged (finish judges it, netover): the engine's own "Since then" line
        # (SMOKE-NETSTAT-READING-NEVER-READ-71: the first engine's "Since the map started" is printed by none since)
        out = run(loads, 'netstat_at "wild stop 1"',
                  answers='Since then: 90 frames, 0 with updates waiting, 0 over 1024 bytes; the fullest frame 812 bytes '
                          '(2% of the room, 30 entities, 0 waited); longest wait 0 frames, 0 updates waited 0.0 frames on '
                          'average; 0 frame messages not sent\n')
        self.assertEqual(out[-1], 'RESULT returned', out)
        self.assertTrue(any(l.startswith('LOG netstat at wild stop 1: Since then: 90 frames, 0 with updates waiting, 0 '
                                         'over 1024 bytes; the fullest frame 812 bytes (2% of the room, 30 entities, 0 '
                                         'waited); longest wait 0 frames, 0 updates waited 0.0 frames on average; 0 fr')
                            for l in out), out)
        self.assertIn("'ENGERR=%s' % ('allow' if args.allow_engine_errors else 'fail')",
                      Path(engine_smoke.__file__).read_text(encoding='utf-8'))

if __name__ == '__main__':
    unittest.main()


class ScriptedSessionTests(unittest.TestCase):
    """--script: a scripted session (evidence shots, replays) instead of the music and second-load steps."""

    def test_script_option_copies_the_script(self):
        self.assertIn("'--script'", Path(engine_smoke.__file__).read_text(encoding='utf-8'))
        self.assertIn('if [ -s $R/script.txt ]; then', engine_smoke.PROBE)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_every_step_runs_although_a_step_reads_stdin(self):
        """ffmpeg (shot) reads standard input: the script is read on fd 3, so a shot does not swallow the next steps."""
        text = engine_smoke.PROBE
        start = text.index('if [ -s $R/script.txt ]; then')
        block = text[start:text.index('\nfi\n', start) + 4]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'script.txt').write_text('cmd noclip\nshot a\nwait 1\nkey Return\n# note\nxdo mousedown 1 mouseup 1\nstate local\ncmd aw_view 1 2 3 0 0\n',
                                              encoding='utf-8', newline='\n')
            stubs = ('R=%s\nlog(){ echo "log $*"; }\nrc(){ echo "rc $1"; }\nkey(){ :; }\nxdo(){ echo "xdo $1"; }\nplay(){ echo "play $1"; }\n'
                     'shot(){ cat > /dev/null; echo "shot $1"; }\nst(){ case "$1" in screen) echo game;; signon) echo 4;; *) echo 1;; esac; }\nalive(){ return 0; }\n'
                     'finish(){ echo "finish $1"; exit 0; }\nt0=0\n' % Path(tmp).as_posix())
            script = Path(tmp, 'run.sh')
            script.write_text(stubs + block, encoding='utf-8', newline='\n')
            done = subprocess.run(['sh', str(script)], capture_output=True, text=True, timeout=60, input='')
        lines = done.stdout.splitlines()
        self.assertEqual([l for l in lines if l.startswith(('rc ', 'shot ', 'play ', 'xdo '))],
                         ['rc noclip', 'shot a', 'play 1', 'xdo mousedown 1 mouseup 1', 'rc aw_view 1 2 3 0 0'])
        self.assertTrue(lines[-1].startswith('finish PASS script'), done.stdout + done.stderr)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_rec_steps_start_and_stop_a_clip(self):
        """rec NAME / recstop (SKEL-ANIM-STAGE-52): an H.264 clip of the run while the script goes on; finish ends it."""
        text = engine_smoke.PROBE
        self.assertIn('-c:v libx264', text)
        self.assertIn('recstop; cp $R/home/Cache/Logs/fs-uae.log.txt', text)
        start = text.index('if [ -s $R/script.txt ]; then')
        block = text[start:text.index('\nfi\n', start) + 4]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'script.txt').write_text('rec cycle\nwait 1\nrecstop\nshot b\n', encoding='utf-8', newline='\n')
            stubs = ('R=%s\nlog(){ :; }\nrc(){ :; }\nplay(){ echo "play $1"; }\nrec(){ echo "rec $1"; }\n'
                     'recstop(){ echo recstop; }\nshot(){ echo "shot $1"; }\n'
                     'st(){ case "$1" in screen) echo game;; signon) echo 4;; *) echo 1;; esac; }\nalive(){ return 0; }\n'
                     'finish(){ echo "finish $1"; exit 0; }\nt0=0\n' % Path(tmp).as_posix())
            done = subprocess.run(['sh', '-c', stubs + block], capture_output=True, text=True, timeout=30, input='')
        self.assertEqual(done.stdout.splitlines()[:4], ['rec cycle', 'play 1', 'recstop', 'shot b'], done.stderr)

    def test_clip_is_fragmented_and_recstop_ends_the_recorder_in_time(self):
        """SESSION-CLIP-UNPLAYABLE-ON-STALL-67: the clip is a fragmented MP4 (no +faststart: its index comes only on a
        clean stop), recstop waits for ffmpeg to end and ends it hard after 5 s, and finish stops it before the stall
        examination."""
        text = engine_smoke.PROBE
        self.assertIn('+frag_keyframe+empty_moov+default_base_moof', text)
        self.assertNotIn('+faststart', text)
        self.assertIn('-g ${RECFPS:-15}', text)
        self.assertIn('-flush_packets 1', text)
        self.assertIn('kill -KILL $RP', text)
        finish = text[text.index('finish(){'):]
        self.assertLess(finish.index('recstop'), finish.index('stall.py'))

    @staticmethod
    def whole_fragments(clip):
        """The number of whole fragments of a fragmented MP4 on disk: a top-level moof box followed by its mdat box,
        both written to their full size (a box cut short by the end of the file does not count)."""
        try:
            data = clip.read_bytes()
        except OSError:
            return 0
        pos, count, moof = 0, 0, False
        while pos + 8 <= len(data):
            size, kind = int.from_bytes(data[pos:pos + 4], 'big'), data[pos + 4:pos + 8]
            if size == 1 and pos + 16 <= len(data):
                size = int.from_bytes(data[pos + 8:pos + 16], 'big')
            if size < 8 or pos + size > len(data):
                break
            if kind == b'moof':
                moof = True
            elif kind == b'mdat' and moof:
                count, moof = count + 1, False
            pos += size
        return count

    @unittest.skipUnless(shutil.which('sh') and shutil.which('ffmpeg') and shutil.which('ffprobe'), 'sh, ffmpeg and ffprobe are required')
    def test_a_clip_cut_off_by_kill_still_plays(self):
        """SESSION-CLIP-UNPLAYABLE-ON-STALL-67: rec's own ffmpeg flags, a recorder killed hard while it writes (a stall,
        the container going): ffprobe still reads a duration. The screen grab is a test pattern here; the flags are rec's.
        TEST-CLIP-KILL-TIMING-FLAKY-67: the kill waits on the clip's own state, not on a fixed time. With a fixed 4 s the
        kill came, while other gates loaded the machine, before ffmpeg had written its first fragment, and the clip held
        only its empty index (duration 0, no packets). Now the recorder is killed once two whole fragments are on disk,
        in the middle of writing the next (a minute at most for those two)."""
        import signal
        import time
        text = engine_smoke.PROBE
        rec = text[text.index('rec(){'):text.index('recstop(){')]
        with tempfile.TemporaryDirectory() as tmp:
            for sub in ('shots', 'logs'):
                Path(tmp, sub).mkdir()
            # the stand-in swaps only the input (x11grab of :N becomes a test pattern); every output flag is rec's
            stubs = ('R=%s\nN=0\nlog(){ :; }\n'
                     'ffmpeg(){ a=; while [ $# -gt 0 ]; do case "$1" in\n'
                     '    -f) shift;; -draw_mouse|-video_size|-framerate) shift;;\n'
                     '    -i) shift; a="$a -f lavfi -i testsrc=size=1024x768:rate=15";; *) a="$a $1";; esac; shift; done\n'
                     '  exec ffmpeg $a; }\n' % Path(tmp).as_posix())
            # -re: the test pattern runs in real time like a screen grab. rec starts the recorder in the background; its
            # pid (ffmpeg itself: the stand-in execs it) goes to a file, and the shell waits for it to end
            script = (stubs.replace('a="$a -f lavfi -i', 'a="$a -re -f lavfi -i') + rec +
                      '\nrec clip\necho $RP > $R/rp\nwait $RP 2>/dev/null\n')
            clip, rp = Path(tmp, 'shots', 'clip.mp4'), Path(tmp, 'rp')
            proc = subprocess.Popen(['sh', '-c', script], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True)
            pid, fragments, waited = None, 0, time.monotonic()
            try:
                while time.monotonic() - waited < 60 and proc.poll() is None:
                    if pid is None and rp.is_file() and rp.read_text().strip().isdigit():
                        pid = int(rp.read_text().strip())
                    fragments = self.whole_fragments(clip)
                    if pid is not None and fragments >= 2:
                        break
                    time.sleep(0.05)
                waited = time.monotonic() - waited
                if pid is not None:
                    with contextlib.suppress(ProcessLookupError):
                        os.kill(pid, signal.SIGKILL)  # rec's hard end, while ffmpeg writes the next fragment
                out, err = proc.communicate(timeout=30)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate()
            log = Path(tmp, 'logs', 'rec-clip.log')
            said = 'pid %s, %.1f s, shell %r %r, rec log %r' % (pid, waited, out[-300:], err[-300:],
                                                               log.read_text(errors='replace')[-600:] if log.is_file() else '')
            self.assertTrue(clip.is_file(), 'no clip was written: ' + said)
            self.assertGreaterEqual(fragments, 2, 'the recorder wrote %d whole fragments in 60 s: %s' % (fragments, said))
            probe = subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-show_entries', 'stream=nb_read_packets,duration',
                                    '-of', 'default=nw=1', str(clip)], capture_output=True, text=True, timeout=30)
            self.assertEqual(probe.returncode, 0, probe.stderr)
            values = dict(l.split('=', 1) for l in probe.stdout.split())
            self.assertGreater(float(values['duration']), 0.5, probe.stdout + probe.stderr)
            self.assertGreater(int(values['nb_read_packets']), 5, probe.stdout)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_play_rereads_a_half_written_state_file_before_judging(self):
        """SESSION-STALL-EMPTY-STATE-READ-67: the state file is rewritten in place and stayed half written (no end line)
        over the whole wait's reads; the empty realtime reading was called a stall while the game ran. play re-reads."""
        text = engine_smoke.PROBE
        funcs = text[text.index('st(){ i=0;'):text.index('reads(){')] + text[text.index('stre(){'):text.index('# inplay WHAT')]
        full = 'realtime %s\nticks %s\nscreen game\nend\n'
        with tempfile.TemporaryDirectory() as tmp:
            awctl = Path(tmp, 'awctl')
            awctl.mkdir()
            (awctl / 'state.txt').write_text(full % (100, 5), encoding='utf-8', newline='\n')
            # 0.5 s: a half-written file (no end line); 3.5 s: the game's next whole write, the clock and ticks moved on
            writer = ("(sleep 0.5; printf 'realtime 10' > $R/awctl/state.txt; sleep 3; "
                      "printf 'realtime 101\\nticks 9\\nscreen game\\nend\\n' > $R/awctl/state.txt) &\n")
            stubs = ('R=%s\nK=1\nSTATE_TRIES=2\nlog(){ echo "log $*"; }\nalive(){ return 0; }\n'
                     'finish(){ echo "finish $1"; exit 0; }\n' % Path(tmp).as_posix())
            done = subprocess.run(['sh', '-c', stubs + funcs + writer + 'play 1 test; echo played'], capture_output=True,
                                  text=True, timeout=60, input='')
        self.assertNotIn('finish', done.stdout, done.stdout + done.stderr)
        self.assertTrue(done.stdout.rstrip().endswith('played'), done.stdout + done.stderr)

    # SMOKE-INPLAY-WINDOW-SLOW-SIGNON-76: the in-play wait against a fake game on a fake clock (one sleep = one second)
    INPLAY_STUBS = ('K=1\nN=0\nsleep(){ N=$((N+1)); }\nalive(){ return 0; }\nlog(){ echo "log $*"; }\n'
                    'finish(){ echo "finish $1"; exit 0; }\n')

    def run_inplay(self, fake_st, env=None):
        """The probe's inplay (and its helpers) in sh with the fake state FAKE_ST and a stall stub that names its
        message, its second word and the clock: the shell's output lines."""
        text = engine_smoke.PROBE
        start = text.index('# inplay WHAT')
        block = text[start:text.index('# stall:', start)]
        stubs = self.INPLAY_STUBS + 'stall(){ echo "stall $1 [${2:-}] at $N"; exit 0; }\n' + fake_st + '\n'
        done = subprocess.run(['sh', '-c', stubs + block + 'inplay seyda; echo "returned at $N"\n'], capture_output=True,
                              text=True, timeout=120, env=dict(os.environ, **(env or {})))
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.splitlines()

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_inplay_waits_while_a_slow_signon_moves(self):
        """SMOKE-INPLAY-WINDOW-SLOW-SIGNON-76: a client signon that reaches 4 after 35 s while the state file's ticks move
        (the busy heartbeat of a long load frame) is in play: the wait went on past the old fixed 30 s and says so. The
        old inplay stopped it at 30 s as not in play (the v0.0.76-dev2 main quest session)."""
        lines = self.run_inplay('st(){ case "$1" in ticks) echo $((1000 + N*20));; signon) [ $N -ge 35 ] && echo 4 || echo 3;;'
                                ' world_leafs) echo 620;; screen) echo game;; map) echo maps/seyda-chim.chim;;'
                                ' local) echo "16 44 76";; esac; }')
        self.assertIn('log in-play wait extended: seyda in play after 35 s, 5 s past the window of 30 s, while the load '
                      'moved (ticks 1000 -> 1700, signon 3 -> 4, world leaves 620 -> 620)', lines)
        self.assertIn('log in play: seyda (map maps/seyda-chim.chim, 620 leaves, local 16 44 76)', lines)
        self.assertEqual(lines[-1], 'returned at 35', lines)
        self.assertFalse([l for l in lines if l.startswith(('stall', 'finish'))], lines)
        # a signon that moves (2, then 3 at 20 s, then 4 at 45 s) with the ticks standing still is a moving load too
        lines = self.run_inplay('st(){ case "$1" in ticks) echo 7;; signon) [ $N -ge 45 ] && echo 4 || { [ $N -ge 20 ] && echo 3 || echo 2; };;'
                                ' world_leafs) echo 620;; screen) echo game;; map) echo maps/seyda-chim.chim;;'
                                ' local) echo "16 44 76";; esac; }')
        self.assertEqual(lines[-1], 'returned at 45', lines)
        # the ceiling: a load whose ticks move for ever without play stops at 150 s, the smoke's own load limit
        lines = self.run_inplay('st(){ case "$1" in ticks) echo $N;; signon) echo 3;; world_leafs) echo 620;;'
                                ' screen) echo game;; map) echo maps/seyda-chim.chim;; esac; }')
        self.assertEqual(lines[-1], 'stall seyda is not in play: screen game, signon 3, world leaves 620 (map '
                         'maps/seyda-chim.chim); the wait reached its ceiling of 150 s while the load moved (the last move '
                         '0 s before) [inplay] at 150', lines)
        self.assertIn('log in-play wait extended: seyda not in play after 150 s, 120 s past the window of 30 s; the load '
                      'moved (ticks 0 -> 150, signon 3 -> 3, world leaves 620 -> 620), the last move at 150 s', lines)
        # INPLAY_CEILING and INPLAY_WAIT set both limits; K (3 for the interpreter) scales them as it scaled the window
        lines = self.run_inplay('st(){ case "$1" in ticks) echo $N;; signon) echo 3;; world_leafs) echo 620;;'
                                ' screen) echo game;; map) echo maps/seyda-chim.chim;; esac; }',
                                env={'INPLAY_CEILING': '50'})
        self.assertTrue(lines[-1].endswith('ceiling of 50 s while the load moved (the last move 0 s before) [inplay] at 50'),
                        lines)
        self.assertIn('ipw=$((${INPLAY_WAIT:-30}*K)); ipc=$((${INPLAY_CEILING:-150}*K))', engine_smoke.PROBE)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_inplay_still_stops_a_load_that_stands_still_at_the_old_window(self):
        """SMOKE-INPLAY-WINDOW-SLOW-SIGNON-76: a load whose state stands still (ticks fixed, signon 3) is still stopped
        and examined at 30 s, as before; its stop line now says how the wait ended. One that moved for 10 s and then
        stood is stopped 30 s after its last move; a map loaded under a menu (signon 4, its world, the screen not the
        game) is not a moving load: its ticks are the game's frames, and it is stopped at 30 s as before."""
        lines = self.run_inplay('st(){ case "$1" in ticks) echo 1962;; signon) echo 3;; world_leafs) echo 620;;'
                                ' screen) echo game;; map) echo maps/seyda-chim.chim;; esac; }')
        self.assertEqual(lines, ['stall seyda is not in play: screen game, signon 3, world leaves 620 (map '
                                 'maps/seyda-chim.chim); the load stood still for 30 s (30 s of waiting) [inplay] at 30'])
        lines = self.run_inplay('st(){ case "$1" in ticks) [ $N -le 10 ] && echo $N || echo 10;; signon) echo 3;;'
                                ' world_leafs) echo 620;; screen) echo game;; map) echo maps/seyda-chim.chim;; esac; }')
        self.assertEqual(lines[-1], 'stall seyda is not in play: screen game, signon 3, world leaves 620 (map '
                         'maps/seyda-chim.chim); the load stood still for 30 s (40 s of waiting) [inplay] at 40', lines)
        self.assertIn('log in-play wait extended: seyda not in play after 40 s, 10 s past the window of 30 s; the load '
                      'moved (ticks 0 -> 10, signon 3 -> 3, world leaves 620 -> 620), the last move at 10 s', lines)
        lines = self.run_inplay('st(){ case "$1" in ticks) echo $((N*50));; signon) echo 4;; world_leafs) echo 620;;'
                                ' screen) echo menu;; map) echo maps/seyda-chim.chim;; esac; }')
        self.assertEqual(lines, ['stall seyda is not in play: screen menu, signon 4, world leaves 620 (map '
                                 'maps/seyda-chim.chim); the load stood still for 30 s (30 s of waiting) [inplay] at 30'])

    @unittest.skipUnless(shutil.which('sh') and shutil.which('python3'), 'a POSIX shell and python3 are required')
    def test_a_stop_whose_examination_finds_the_map_in_play_passes(self):
        """SMOKE-INPLAY-WINDOW-SLOW-SIGNON-76: the stop at the end of the in-play wait is examined (stall.py, here a
        stand-in that ends the load while it runs, as the v0.0.76-dev2 session's did: its reading was screen game,
        signon 4, world leaves 620); the state read after it has the map in play, so the run goes on with a line that
        says so, and the examined mark goes (a later stop is examined again). The old probe failed it as not in play.
        An emulator disk stall is never passed so, and with the map still out of play the stop fails as before."""
        text = engine_smoke.PROBE
        start = text.index('# inplay WHAT')
        block = (text[text.index('st(){ i=0;'):text.index('reads(){')] + text[start:text.index('# loaded SERVER', start)])
        loading = 'ticks 1962\nsignon 3\nworld_leafs 620\nscreen game\nmap maps/seyda-chim.chim\nlocal 16 44 76\nend\n'
        in_play = loading.replace('ticks 1962', 'ticks 2555').replace('signon 3', 'signon 4')
        for verdict, after, want in (
                ('STALL unknown: the test examination', in_play, None),
                ('STALL busy: the test examination', in_play, None),
                ('STALL emulator-disk: the test examination', in_play,
                 'finish FAIL emulator disk stall (CHIM-SEYDA-BALMORA-LOAD-HANG-43) seyda is not in play'),
                ('STALL unknown: the test examination', loading, 'finish FAIL seyda is not in play')):
            with tempfile.TemporaryDirectory() as tmp:
                r = Path(tmp)
                (r / 'awctl').mkdir()
                (r / 'logs').mkdir()
                (r / 'awctl' / 'state.txt').write_text(loading, encoding='utf-8', newline='\n')
                # the examination's stand-in: the load ends while it runs (the state file rewritten), then its line
                (r / 'stall.py').write_text('import sys\nopen(sys.argv[0].rsplit("/", 1)[0] + "/awctl/state.txt", "w")'
                                            '.write(%r)\nprint(%r)\n' % (after, verdict), encoding='utf-8')
                stubs = 'R=%s\n' % r.as_posix() + self.INPLAY_STUBS
                done = subprocess.run(['sh', '-c', stubs + block + 'inplay seyda; echo "returned at $N"\n'],
                                      capture_output=True, text=True, timeout=120)
                lines = done.stdout.splitlines()
                said = done.stdout + done.stderr
                self.assertIn('log ' + verdict, lines, said)
                if want is None:
                    self.assertIn('log in play at the examination: map maps/seyda-chim.chim, 620 leaves, local 16 44 76; '
                                  'the stop at the end of the in-play wait (seyda is not in play: screen game, signon 3, '
                                  'world leaves 620 (map maps/seyda-chim.chim); the load stood still for 30 s (30 s of '
                                  'waiting)) was the load ending as the wait ran out, not a stall', lines, said)
                    self.assertEqual(lines[-1], 'returned at 30', said)
                    self.assertFalse([l for l in lines if l.startswith('finish')], said)
                    self.assertFalse((r / 'examined').exists(), said)
                else:
                    self.assertTrue(lines[-1].startswith(want), said)
                    self.assertTrue((r / 'examined').exists(), said)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_a_quoted_id_with_a_space_reaches_the_command_file_unchanged(self):
        """TEST-HARNESS-MINIWIND-62: cmd dbg npcs talk "agronian guy" goes into the game's command file as written,
        quotes kept (the engine's debug translator keeps it one argument)."""
        text = engine_smoke.PROBE
        start = text.index('if [ -s $R/script.txt ]; then')
        block = text[start:text.index('\nfi\n', start) + 4]
        rc = text[text.index('rc(){ '):text.index('log "cmd $1"; }') + len('log "cmd $1"; }')]
        line = 'cmd dbg npcs talk "agronian guy"'
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'awctl').mkdir()
            Path(tmp, 'script.txt').write_text(line + '\n', encoding='utf-8', newline='\n')
            stubs = ('R=%s\nK=1\nlog(){ :; }\nstall(){ echo "stall $1"; exit 0; }\nplay(){ :; }\nalive(){ return 0; }\n'
                     'st(){ case "$1" in screen) echo game;; signon) echo 4;; *) echo 1;; esac; }\n'
                     'finish(){ echo "finish $1"; exit 0; }\nt0=0\n' % Path(tmp).as_posix())
            done = subprocess.run(['sh', '-c', stubs + rc + '\n' + block], capture_output=True, text=True, timeout=30,
                                  input='')
            written = Path(tmp, 'awctl', 'cmd.txt').read_text(encoding='utf-8')
        self.assertEqual(written, line[len('cmd '):] + '\n', done.stdout + done.stderr)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_start_map_any_takes_the_map_the_image_starts_on(self):
        """TEST-HARNESS-MINIWIND-62: MAP1 any with START enter waits for whichever map the image loads (a MiniWind's
        one map), not a named one it does not hold."""
        text = engine_smoke.PROBE
        start = text.index('if [ "${START:-map}" = enter ]')
        block = text[start:text.index('\nelse rc "map $MAP1"', start)] + '\nfi\n'
        stubs = ('K=1\nSTART=enter\nMAP1=any\nkey(){ :; }\nsleep(){ :; }\nalive(){ return 0; }\nlog(){ echo "log $*"; }\n'
                 'loaded(){ echo "loaded $1"; }\nstall(){ echo "stall $1"; exit 0; }\nfinish(){ echo "finish $1"; exit 0; }\n'
                 'st(){ case "$1" in server) echo seyda;; map) echo maps/seyda-chim.chim;; local) echo "1 2 3";; esac; }\n')
        done = subprocess.run(['sh', '-c', stubs + block], capture_output=True, text=True, timeout=30)
        lines = done.stdout.splitlines()
        self.assertIn('log start map from the game: seyda', lines, done.stdout + done.stderr)
        self.assertIn('loaded seyda', lines)
        self.assertFalse([l for l in lines if l.startswith(('stall', 'finish'))], done.stdout)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_script_rejects_disconnected_game_after_host_error(self):
        text = engine_smoke.PROBE
        start = text.index('if [ -s $R/script.txt ]; then')
        block = text[start:text.index('\nfi\n', start) + 4]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'script.txt').write_text('cmd dbg tp 77348 17749\nwait 1\n')
            # Reproduce Host_Error: emulator and realtime remain alive, but the map is gone.
            stubs = ('R=%s\nrc(){ :; }\nplay(){ :; }\nalive(){ return 0; }\n'
                     'st(){ case "$1" in screen) echo game;; map) echo none;; *) echo 0;; esac; }\n'
                     'finish(){ echo "$1"; exit 0; }\nt0=0\n' % Path(tmp).as_posix())
            result = subprocess.run(['sh', '-c', stubs + block], capture_output=True, text=True, timeout=30)
        self.assertIn('FAIL scripted run ended outside play', result.stdout)
        self.assertNotIn('PASS', result.stdout)


class LoadHangExperimentTests(unittest.TestCase):
    """CHIM-SEYDA-BALMORA-LOAD-HANG-43, experiments E2 (remote console off against on) and E3 (extra emulator lines,
    e.g. deterministic = 1): what can be checked without the emulator."""

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = engine_smoke.main(list(argv))
        return code, out.getvalue()

    def setup_dirs(self, tmp):
        engine = Path(tmp, 'AmiWind')
        engine.write_bytes(b'x')
        roms = Path(tmp, 'roms')
        roms.mkdir()
        Path(roms, 'kickstart-3.1-a1200.rom').write_bytes(b'k')
        return engine, roms

    def test_route_autoexec(self):
        text = engine_smoke.route_autoexec('seyda', '-21800 -12300', 120, load_trace=True)
        lines = text.splitlines()
        self.assertEqual(lines[:3], ['dbg all on', 'dbg coords on', 'aw_loadtrace 1'])
        self.assertNotIn('aw_remote', text)
        self.assertEqual(lines[3], 'alias aw_e2w "%s"' % ';'.join(['wait'] * 50))
        self.assertEqual(lines[4], 'alias aw_e2p "aw_e2w;aw_e2w;aw_e2w"')        # 120 frames -> 3 x 50
        self.assertEqual(lines[5], 'alias aw_e2b "dbg tp -21800 -12300;aw_e2p;aw_e2s"')
        self.assertEqual(lines[6], 'alias aw_e2s "map seyda;aw_e2p;aw_e2b"')
        self.assertEqual(lines[7], 'aw_e2s')
        self.assertTrue(all(len(l) < 1000 for l in lines))
        self.assertNotIn('aw_loadtrace', engine_smoke.route_autoexec('seyda', '1 2', 1))
        for bad in (('seyda;quit', '1 2', 10), ('seyda', '1 2;quit', 10), ('seyda', '1 2', 0)):
            with self.assertRaises(ValueError):
                engine_smoke.route_autoexec(*bad)

    def test_emulator_options_parse_and_lines(self):
        opts = engine_smoke.parse_emu_options(['deterministic=1', 'cpu_idle = 0'])
        self.assertEqual(opts, [('deterministic', '1'), ('cpu_idle', '0')])
        self.assertEqual(engine_smoke.emu_config_lines(opts), 'deterministic = 1\ncpu_idle = 0\n')
        self.assertEqual(engine_smoke.parse_emu_options(['none']), [])
        for bad in ('deterministic', 'Bad=1', 'x=1\nhard_drive_9=y', 'zorro_iii_memory=1', 'hard_drive_2=/x',
                    'jit_compiler=0', 'x=a b'):
            with self.assertRaises(ValueError, msg=bad):
                engine_smoke.parse_emu_options([bad])

    def test_emulator_option_is_checked_in_the_log(self):
        log = 'something\nlibamiga enabling net play mode\n'
        self.assertEqual(engine_smoke.emu_check([('deterministic', '1')], [log]), [])
        self.assertEqual(engine_smoke.emu_check([('deterministic', '1')], ['nothing']), ['deterministic=1'])
        self.assertEqual(engine_smoke.emu_check([('cpu_idle', '0')], ['cpu_idle = 0']), [])
        self.assertEqual(engine_smoke.emu_check([('cpu_idle', '0')], ['cpu_idle = 1']), ['cpu_idle=0'])
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'judge.py').write_text(engine_smoke.JUDGE_PY, encoding='utf-8')
            Path(tmp, 'o.txt').write_text('deterministic = 1\n', encoding='utf-8')
            Path(tmp, 'a.log').write_text(log, encoding='utf-8')
            run = subprocess.run([sys.executable, str(Path(tmp, 'judge.py')), 'emucheck', str(Path(tmp, 'o.txt')),
                                  str(Path(tmp, 'missing.log')), str(Path(tmp, 'a.log'))], capture_output=True, text=True)
        self.assertEqual(run.stdout.strip(), 'EMUOPT ok deterministic=1 taken (emulator log)')
        probe = engine_smoke.PROBE
        self.assertIn('[ -s $R/emu-options.txt ] && cat $R/emu-options.txt >> $R/smoke.fs-uae', probe)
        self.assertIn('shot menu; emucheck', probe)              # remote on: checked once the game answers
        self.assertIn('[ $i = 1 ] && emucheck', probe)           # remote off: at the first screenshot

    def test_a_session_script_asks_for_its_emulator_lines(self):
        """CHIM-SEYDA-BALMORA-LOAD-HANG-43 (16 November 2026): a session script's "emu KEY=VALUE" lines are extra emulator
        lines like --emu-option, derived by the probe itself when the run brings no emu-options.txt (the session tool
        copies the script and writes probe.sh and stall.py alone), checked in the start-up log without judge.py, and
        refused for a key the smoke sets itself. tests/sessions/load_repeat_hops_det.txt asks for deterministic=1."""
        self.assertEqual(engine_smoke.script_emu_options('# a comment\nemu deterministic=1\ncmd dbg hud on\nemu x = y\n'),
                         ['deterministic=1', 'x=y'])
        self.assertEqual(engine_smoke.script_emu_options('wait 8\n'), [])
        det = Path(engine_smoke.HERE.parent, 'tests', 'sessions', 'load_repeat_hops_det.txt').read_text(encoding='utf-8')
        self.assertEqual(engine_smoke.parse_emu_options(engine_smoke.script_emu_options(det)), [('deterministic', '1')])
        plain = Path(engine_smoke.HERE.parent, 'tests', 'sessions', 'load_repeat_hops.txt').read_text(encoding='utf-8')
        self.assertEqual([l for l in det.splitlines() if not l.startswith('#') and l != 'emu deterministic=1'],
                         [l for l in plain.splitlines() if not l.startswith('#')])      # the same session otherwise
        probe = engine_smoke.PROBE
        self.assertNotIn('@EMU_MANAGED@', probe)
        self.assertNotIn('@EMU_PROOF', probe + engine_smoke.JUDGE_PY)
        self.assertIn(engine_smoke.EMU_PROOF_LINE, engine_smoke.JUDGE_PY)
        self.assertIn('else v=$(emucheck_sh); fi', probe)
        with tempfile.TemporaryDirectory() as tmp:
            engine, roms = self.setup_dirs(tmp)
            script = Path(tmp, 's.txt')
            script.write_text('emu jit_compiler=0\nwait 8\n', encoding='utf-8', newline='\n')
            common = ['--engine', str(engine), '--volume', 'v', '--image-dir', 'i', '--scratch', 's', '--roms',
                      str(roms), '--out', str(Path(tmp, 'o')), '--script', str(script)]
            with unittest.mock.patch.object(engine_smoke, 'docker') as docker:
                code, text = self.run_main(*common)
            self.assertEqual(code, 2)
            self.assertIn('the smoke sets jit_compiler itself', text)
            docker.assert_not_called()
        if not shutil.which('sh'):
            self.skipTest('a POSIX shell is required')
        start = probe.index('if [ ! -s $R/emu-options.txt ] && [ -s $R/script.txt ]')
        block = probe[start:probe.index('\nfi\n', start) + 4]
        fn = probe[probe.index('emucheck_sh(){'):]
        fn = fn[:fn.index('; fi; }\n') + 8]
        for lines, want_options, want_result in (
                ('# twin\nemu deterministic=1\nwait 8\n', 'deterministic = 1\n', None),
                ('emu deterministic = 1\nemu cpu_idle=0\n', 'deterministic = 1\ncpu_idle = 0\n', None),
                ('emu jit_compiler=0\nwait 8\n', None, 'names a key the smoke sets itself: jit_compiler'),
                ('emu Bad Line\n', None, 'malformed'),
                ('wait 8\n', None, None)):
            with tempfile.TemporaryDirectory() as tmp:
                r = Path(tmp)
                (r / 'logs').mkdir()
                (r / 'script.txt').write_text(lines, encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', '-c', 'R=%s\n%s' % (r.as_posix(), block)], capture_output=True, text=True,
                                      timeout=30)
                self.assertEqual(done.returncode, 0, done.stderr)
                if want_options is None:
                    self.assertFalse((r / 'emu-options.txt').exists(), lines)
                else:
                    self.assertEqual((r / 'emu-options.txt').read_text(encoding='utf-8'), want_options)
                steps = (r / 'logs' / 'steps.log').read_text(encoding='utf-8') if (r / 'logs' / 'steps.log').exists() else ''
                if want_result:
                    self.assertIn('smoke RESULT FAIL', steps)
                    self.assertIn(want_result, steps)
                    self.assertTrue((r / 'finished').exists())
                else:
                    self.assertEqual(steps, '')
            # a run that brought its own emu-options.txt keeps it: the script's lines are not added twice
            with tempfile.TemporaryDirectory() as tmp:
                r = Path(tmp)
                (r / 'logs').mkdir()
                (r / 'script.txt').write_text('emu deterministic=1\n', encoding='utf-8', newline='\n')
                (r / 'emu-options.txt').write_text('cpu_idle = 0\n', encoding='utf-8', newline='\n')
                subprocess.run(['sh', '-c', 'R=%s\n%s' % (r.as_posix(), block)], capture_output=True, text=True, timeout=30)
                self.assertEqual((r / 'emu-options.txt').read_text(encoding='utf-8'), 'cpu_idle = 0\n')
        # the probe's own check of the taken options, for a run without judge.py
        for options, log, want in (
                ('deterministic = 1\n', 'x\n%s\n' % engine_smoke.EMU_PROOF_LINE, 'EMUOPT ok deterministic=1 taken (emulator log)'),
                ('deterministic = 1\n', 'nothing\n', 'EMUOPT missing deterministic=1 (not in the emulator log)'),
                ('cpu_idle = 0\n', 'cpu_idle = 0\n', 'EMUOPT ok cpu_idle=0 taken (emulator log)'),
                ('cpu_idle = 0\ndeterministic = 1\n', 'cpu_idle = 1\n', 'EMUOPT missing cpu_idle=0 deterministic=1 (not in the emulator log)')):
            with tempfile.TemporaryDirectory() as tmp:
                r = Path(tmp)
                (r / 'logs').mkdir()
                (r / 'emu-options.txt').write_text(options, encoding='utf-8', newline='\n')
                (r / 'logs' / 'fsuae.log').write_text(log, encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', '-c', 'R=%s\n%s\nemucheck_sh' % (r.as_posix(), fn)], capture_output=True,
                                      text=True, timeout=30)
                self.assertEqual(done.stdout.strip(), want, done.stderr)

    def test_pass_fail_runs_are_deterministic_by_default(self):
        """Decided 22 November 2026 (CHIM-SEYDA-BALMORA-LOAD-HANG-43, LOAD-HANG-INVESTIGATE-66): deterministic = 1 for
        every run that does not name it (the remote-console folder's requests then complete on the emulator thread, and
        the lost wake that stopped about one test load in a hundred cannot occur). A measurement keeps the emulator's own
        mode with deterministic = 0 (a script line, or --emu-option none): the emulator's default, so the probe drops the
        line. Fails on the earlier smoke, which added no line of its own."""
        P = engine_smoke.pass_fail_options
        self.assertEqual(P([]), [('deterministic', '1')])
        self.assertEqual(P([('cpu_idle', '0')]), [('cpu_idle', '0'), ('deterministic', '1')])
        self.assertEqual(P([('deterministic', '0')]), [('deterministic', '0')])
        self.assertEqual(P([], plain=True), [('deterministic', '0')])
        self.assertEqual(P([('deterministic', '1')], plain=True), [('deterministic', '1')])
        probe = engine_smoke.PROBE
        derive = probe.index('if [ ! -s $R/emu-options.txt ] && [ -s $R/script.txt ]')
        start = probe.index("grep -q '^deterministic = ' $R/emu-options.txt")
        end = probe.index("sed -i '/^deterministic = 0$/d' $R/emu-options.txt\n") + len(
            "sed -i '/^deterministic = 0$/d' $R/emu-options.txt\n")
        self.assertLess(probe.index('\nfi\n', derive), start)            # after the script's own lines are taken
        self.assertLess(end, probe.index('[ -s $R/emu-options.txt ] && cat $R/emu-options.txt >> $R/smoke.fs-uae'))
        with tempfile.TemporaryDirectory() as tmp:
            engine, roms = self.setup_dirs(tmp)
            sha = engine_smoke.sha256(engine)

            def fake(*args, **kw):
                if '/out/probe.sh' in args:
                    out = Path(next(a for a in args if str(a).endswith(':/out'))[:-5])
                    (out / 'logs').mkdir(parents=True, exist_ok=True)
                    (out / 'logs' / 'steps.log').write_text('00:00 smoke RESULT PASS x\n', encoding='utf-8')
                return subprocess.CompletedProcess(args, 0, 'world=\nreadback=%s\n' % sha, '')
            for extra, want in (([], 'deterministic = 1\n'),
                                (['--emu-option', 'cpu_idle=0'], 'cpu_idle = 0\ndeterministic = 1\n'),
                                (['--emu-option', 'none'], 'deterministic = 0\n')):
                o = Path(tmp, 'o')
                env = {k: v for k, v in os.environ.items() if k != 'AW_SMOKE_EMU_OPTION'}
                with unittest.mock.patch.dict(os.environ, env, clear=True), \
                        unittest.mock.patch.object(engine_smoke, 'docker', side_effect=fake):
                    code, text = self.run_main('--engine', str(engine), '--volume', 'v', '--image-dir', 'build/image',
                                               '--scratch', 'workspaces/s', '--roms', str(roms), '--out', str(o), *extra)
                self.assertEqual(code, 0, text)
                self.assertEqual((o / 'emu-options.txt').read_text(), want, extra)
                self.assertIn('emulator options %s' % want.replace(' = ', '=').replace('\n', ' ').strip(),
                              (o / 'engine.txt').read_text())
        if not shutil.which('sh'):
            self.skipTest('a POSIX shell is required')
        block = probe[derive:probe.index('\nfi\n', derive) + 4] + probe[start:end]
        for script, options, want in (
                ('wait 8\n', None, 'deterministic = 1\n'),                          # a pass/fail session
                ('emu cpu_idle=0\n', None, 'cpu_idle = 0\ndeterministic = 1\n'),
                ('emu deterministic=1\n', None, 'deterministic = 1\n'),             # not twice
                ('emu deterministic=0\nemu cpu_idle=0\n', None, 'cpu_idle = 0\n'),  # a measurement: its own mode
                ('wait 8\n', 'deterministic = 0\n', ''),                            # --emu-option none
                ('wait 8\n', 'cpu_idle = 0\n', 'cpu_idle = 0\ndeterministic = 1\n')):
            with tempfile.TemporaryDirectory() as tmp:
                r = Path(tmp)
                (r / 'logs').mkdir()
                (r / 'script.txt').write_text(script, encoding='utf-8', newline='\n')
                if options is not None:
                    (r / 'emu-options.txt').write_text(options, encoding='utf-8', newline='\n')
                done = subprocess.run(['sh', '-c', 'R=%s\n%s' % (r.as_posix(), block)], capture_output=True, text=True,
                                      timeout=30)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual((r / 'emu-options.txt').read_text(encoding='utf-8'), want, (script, options))

    def test_warp_is_never_an_option_and_marks_its_result(self):
        """The maintainer's rule (17 November 2026): warp is off for every performance and bench test. No extra option
        and no script line can switch FS-UAE's warp on, so a smoke is never a warp run by accident; a session runner
        asks for it with WARP=1, which writes the config's last line, and the run's result line then says that its
        times are no verdict."""
        for bad in ('warp_mode=1', 'uae_warp=true', 'uae_warp_limit=500'):
            with self.assertRaises(ValueError, msg=bad):
                engine_smoke.parse_emu_options([bad])
        probe = engine_smoke.PROBE
        self.assertNotIn('@WARP_MARK@', probe)
        self.assertIn('log "smoke RESULT $1${WM:-}"', probe)
        if not shutil.which('sh'):
            self.skipTest('a POSIX shell is required')
        # a script's own emu line naming warp is refused before the emulator starts
        start = probe.index('if [ ! -s $R/emu-options.txt ] && [ -s $R/script.txt ]')
        block = probe[start:probe.index('\nfi\n', start) + 4]
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            (r / 'logs').mkdir()
            (r / 'script.txt').write_text('emu warp_mode=1\nwait 8\n', encoding='utf-8', newline='\n')
            done = subprocess.run(['sh', '-c', 'R=%s\n%s' % (r.as_posix(), block)], capture_output=True, text=True,
                                  timeout=30)
            self.assertEqual(done.returncode, 0, done.stderr)
            steps = (r / 'logs' / 'steps.log').read_text(encoding='utf-8')
            self.assertIn('smoke RESULT FAIL', steps)
            self.assertIn('names a key the smoke sets itself: warp_mode', steps)
            self.assertFalse((r / 'emu-options.txt').exists())
        # WARP=1: the warp line comes after the extra options and the mark is set; without it, neither
        line = next(l for l in probe.splitlines() if l.startswith('WM=; if [ "${WARP:-0}" = 1 ]'))
        # WARPLIMIT=N (digits) adds FS-UAE's warp limit after the warp line, only with WARP=1 (EMU-WARP-STARVES-GAME-CPU-67)
        for warp, limit, want_mark, want_lines in (
                ('1', None, engine_smoke.WARP_MARK, 'warp_mode = 1\n'),
                ('1', '100', engine_smoke.WARP_MARK, 'warp_mode = 1\nuae_warp_limit = 100\n'),
                ('1', '10x', engine_smoke.WARP_MARK, 'warp_mode = 1\n'),
                ('1', '', engine_smoke.WARP_MARK, 'warp_mode = 1\n'),
                ('0', '100', '', ''), (None, '100', '', ''), (None, None, '', '')):
            with tempfile.TemporaryDirectory() as tmp:
                r = Path(tmp)
                (r / 'smoke.fs-uae').write_text('jit_compiler = 1\n', encoding='utf-8', newline='\n')
                (r / 'emu-options.txt').write_text('cpu_idle = 0\n', encoding='utf-8', newline='\n')
                env = {'PATH': '/usr/bin:/bin'}
                if warp is not None:
                    env['WARP'] = warp
                if limit is not None:
                    env['WARPLIMIT'] = limit
                done = subprocess.run(['sh', '-c', 'R=%s\n[ -s $R/emu-options.txt ] && cat $R/emu-options.txt >> '
                                       '$R/smoke.fs-uae\n%s\nprintf "%%s" "$WM"' % (r.as_posix(), line)],
                                      capture_output=True, text=True, timeout=30, env=env)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(done.stdout, want_mark, (warp, limit))
                self.assertEqual((r / 'smoke.fs-uae').read_text(encoding='utf-8'),
                                 'jit_compiler = 1\ncpu_idle = 0\n' + want_lines, (warp, limit))
        # the readers of the result line still see PASS and FAIL with the mark at its end
        self.assertTrue(engine_smoke.WARP_MARK.startswith(' [warp run'))

    UNTIL_STUBS = r'''K=1; N=0; Q=0
mkdir -p $R/logs $R/awctl; : > $R/awctl/console.log
sleep(){ N=$((N+1)); }
alive(){ return 0; }
key(){ :; }
shot(){ :; }
log(){ echo "$*" >> $R/logs/steps.log; }
finish(){ echo "RESULT $*" >> $R/logs/steps.log; exit 0; }
stall(){ echo "STALL $*" >> $R/logs/steps.log; exit 0; }
'''

    def run_until(self, scenario, call):
        """The probe's walker block (the UNTIL-STEPS among it) in sh, with st/rc stubs on a fake clock (one sleep = one
        second of game clock): steps.log afterwards."""
        probe = engine_smoke.PROBE
        block = probe[probe.index('# WALKER-STEPS-BEGIN'):probe.index('# WALKER-STEPS-END')]
        with tempfile.TemporaryDirectory() as tmp:
            r = Path(tmp)
            done = subprocess.run(['sh', '-c', 'R=%s\n%s\n%s\n%s\n%s\n' % (r.as_posix(), self.UNTIL_STUBS, scenario, block,
                                                                       call)],
                                  capture_output=True, text=True, timeout=60)
            self.assertEqual(done.returncode, 0, done.stderr)
            return (r / 'logs' / 'steps.log').read_text(encoding='utf-8') if (r / 'logs' / 'steps.log').exists() else ''

    def test_until_steps_wait_by_condition(self):
        """ACCELERATED-PLAYTHROUGH-66 step 1 (17 November 2026): waits by condition instead of fixed seconds. until loaded
        returns once the map is in play and its game clock moved 2 s with a frame under 100 ms (a message box on arrival
        counts as in play); a map that never loads is examined as a stall; until journal asks getjournalindex until the
        index is reached, and fails naming an unknown quest or the last index read; until map is waitfor map."""
        if not shutil.which('sh'):
            self.skipTest('a POSIX shell is required')
        self.assertIn('until\\ *) set -- ${line#until }; until_step "$@";;', engine_smoke.PROBE)
        arrive = r'''st(){ case "$1" in signon) [ $N -ge 2 ] && echo 4 || echo 2;; world_leafs) echo 620;;
  screen) echo ${SCREEN:-game};; realtime) echo "$N";; frame_ms) [ $N -ge 4 ] && echo 20.0 || echo 100.0;;
  map) echo maps/census.bsp;; esac; }'''
        out = self.run_until(arrive, 'until_step loaded 30; echo done >> $R/logs/steps.log')
        self.assertIn('until loaded: maps/census.bsp after 4 s (game clock 2 -> 4, frame 20.0 ms, screen game)', out)
        self.assertIn('done', out)
        out = self.run_until('SCREEN=messagebox\n' + arrive, 'until_step loaded 30')
        self.assertIn('screen messagebox', out)
        never = r'''st(){ case "$1" in signon) echo 2;; world_leafs) echo 0;; screen) echo menu;; realtime) echo "$N";;
  frame_ms) echo 100.0;; map) echo none;; esac; }'''
        out = self.run_until(never, 'until_step loaded 5')
        self.assertIn('STALL the map did not load and settle in 5 s: screen menu, signon 2', out)
        # a frame still at the cap is not settled, however long the clock ran
        slow = arrive.replace('[ $N -ge 4 ] && echo 20.0 || echo 100.0', 'echo 100.0')
        self.assertIn('STALL the map did not load and settle in 6 s', self.run_until(slow, 'until_step loaded 6'))
        # until journal: asked until the index is reached, read from the console's answer line
        answers = r'''st(){ case "$1" in map) echo maps/census.bsp;; screen) echo game;; esac; }
rc(){ Q=$((Q+1)); [ $Q -ge ${READY:-2} ] && i=1 || i=0
  echo "dbg mwscript call journal: A1_1_FindSpymaster $i" >> $R/awctl/console.log; }'''
        out = self.run_until(answers, 'until_step journal a1_1_findspymaster 1 20')
        self.assertRegex(out, r'until journal a1_1_findspymaster 1: index 1 after \d+ s')
        out = self.run_until('READY=99\n' + answers, 'until_step journal A1_1_FindSpymaster 1 4')
        self.assertIn("RESULT FAIL until journal A1_1_FindSpymaster 1: read '0' after 4 s", out)
        unknown = r'''st(){ echo x; }
rc(){ echo "dbg mwscript call journal QUEST [INDEX]: no such quest (the file must be loaded)" >> $R/awctl/console.log; }'''
        out = self.run_until(unknown, 'until_step journal nosuchquest 1 10')
        self.assertIn('RESULT FAIL until journal nosuchquest 1: dbg mwscript call journal QUEST [INDEX]: no such quest', out)
        # until map / screen / server are the waitfor forms; an unknown condition stops the run
        out = self.run_until(arrive, 'until_step map census 5')
        self.assertIn('waitfor map census: after 0 s', out)
        self.assertIn('RESULT FAIL until fly: not a condition', self.run_until(arrive, 'until_step fly 3'))

    def test_every_session_file_uses_only_the_probes_words(self):
        """Every line of tests/sessions/*.txt is a comment, a word the probe's script loop knows (read from the probe's own
        dispatch), or a journey word (tools/journey_smoke.py): the probe skips any other line as a comment, so a mistyped
        step would pass unseen. The journeys also parse (ACCELERATED-PLAYTHROUGH-66: keep every existing session working)."""
        import journey_smoke
        probe = engine_smoke.PROBE
        loop = probe[probe.index('while IFS= read -r line <&3'):probe.index('done 3< $R/script.txt')]
        words = set(re.findall(r'^\s+([a-z]+)(?:\\ \*)?\)', loop, re.M))
        self.assertTrue({'cmd', 'wait', 'walkto', 'waitfor', 'until', 'state'} <= words, words)
        journey_words = {'part', 'step', 'probe', 'pick', 'expect', 'emu'}
        sessions = sorted(Path(engine_smoke.HERE.parent, 'tests', 'sessions').glob('*.txt'))
        self.assertTrue(sessions)
        for f in sessions:
            text = f.read_text(encoding='utf-8')
            is_journey = bool(re.search(r'^(part|step|expect) ', text, re.M))
            if is_journey:
                journey_smoke.parse(text)
            lines = text.splitlines()
            no = 0
            while no < len(lines):
                line = lines[no].strip()
                no += 1
                if not line or line.startswith('#'):
                    continue
                word = line.split()[0]
                allowed = words | {'emu'} | (journey_words if is_journey else set())
                self.assertIn(word, allowed, '%s line %d: %r is no step word the probe knows' % (f.name, no, line))
                if word == 'batch':
                    no = self.check_batch_block(f.name, no, line, lines)

    def check_batch_block(self, name, no, line, lines):
        """A "batch ID [options]" block of a session file, read as the probe's batch_run reads it: its steps are game
        console lines (not the probe's words) up to a bare "end" outside the steps' own if/until blocks; the command
        file it makes fits the game's limits (docs/FS-UAE-DEVELOPMENT.md "Batches": at most 64 steps of up to 255
        characters, 4096 bytes in all; no "|" or ">>" in a step, no ";" outside quotes). The line after the block."""
        head = line.split()
        self.assertGreater(len(head), 1, '%s line %d: a batch without its ID' % (name, no))
        bid, options, rest = head[1], [], head[2:]
        while rest:                                   # "expect K=STATE" pairs are the probe's own, not the game's
            if rest[0] == 'expect':
                rest = rest[2:]
            else:
                options.append(rest.pop(0))
        steps, depth, start = [], 0, no
        while True:
            self.assertLess(no, len(lines), '%s line %d: batch %s has no end' % (name, start, bid))
            step = lines[no].lstrip(' ')
            no += 1
            if step == 'end' and depth == 0:
                break
            if not step or step.startswith('#'):
                continue
            steps.append(step)
            if step.startswith(('until ', 'if ')):
                depth += 1
            elif step in ('end', 'endif') and depth:
                depth -= 1
        where = '%s batch %s (line %d)' % (name, bid, start)
        self.assertTrue(steps, where + ': no steps')
        self.assertLessEqual(len(steps), 64, where)
        for step in steps:
            self.assertLessEqual(len(step.encode('latin-1')), 255, '%s: %r' % (where, step))
            self.assertNotIn('|', step, '%s: %r' % (where, step))
            self.assertNotIn('>>', step, '%s: %r' % (where, step))
            self.assertNotIn(';', re.sub(r'"[^"]*"', '', step), '%s: %r' % (where, step))
        size = len(('awbatch begin %s steps %d%s\n' % (bid, len(steps), ''.join(' ' + o for o in options))).encode())
        size += sum(len(s.encode('latin-1')) + 1 for s in steps) + len(('awbatch end %s\n' % bid).encode())
        self.assertLessEqual(size, 4096, where)
        return no

    def test_frozen_clock_from_a_list_of_frames(self):
        judge = engine_smoke.judge_frames
        moving = [(t, 'd%d' % t) for t in range(0, 300, 10)]
        self.assertEqual(judge(moving, 150, final=True)[0], 'PASS')
        self.assertEqual(judge(moving, 150)[0], 'RUN')
        # a 60 s loading picture, then play again: no stop
        load = [(t, 'L' if 100 <= t <= 160 else 'd%d' % t) for t in range(0, 300, 10)]
        self.assertEqual(judge(load, 150, final=True)[0], 'PASS')
        # frozen from 100 s to the end (270 s): a stop, live and final
        frozen = [(t, 'F' if t >= 100 else 'd%d' % t) for t in range(0, 280, 10)]
        verdict, details = judge(frozen, 150)
        self.assertEqual(verdict, 'STOP')
        self.assertIn('from 100 s to 270 s', details)
        self.assertEqual(judge(frozen, 150, final=True)[0], 'STOP')
        # live judges only the newest run; final any run
        past = [(t, 'F' if 50 <= t <= 210 else 'd%d' % t) for t in range(0, 300, 10)]
        self.assertEqual(judge(past, 150)[0], 'RUN')
        self.assertEqual(judge(past, 150, final=True)[0], 'STOP')
        # a picture that never moved under the limit still fails the route
        self.assertEqual(judge([(0, 'a'), (10, 'a'), (20, 'b')], 150, final=True)[0], 'FAIL')
        self.assertEqual(judge([], 150, final=True)[0], 'FAIL')

    def test_remote_off_drops_the_folder_and_runs_the_route(self):
        probe = engine_smoke.PROBE
        cfg = probe[probe.index('cat > $R/smoke.fs-uae <<CFG'):probe.index('\nCFG\n')]
        self.assertNotIn('hard_drive_2', cfg)                  # only added with the remote on
        self.assertIn('[ "${REMOTE:-1}" = 0 ] || printf \'hard_drive_2 = %s', probe)
        block = probe[probe.index('# ROUTE-OFF-BEGIN'):probe.index('# ROUTE-OFF-END')]
        self.assertNotIn('rc ', block)
        self.assertNotIn('key ', block)
        self.assertIn('stall "frozen clock', block)            # a stop is examined like any other
        self.assertLess(probe.index('# ROUTE-OFF-END'), probe.index('# BOOT-WAIT-BEGIN'))
        with tempfile.TemporaryDirectory() as tmp:
            engine, roms = self.setup_dirs(tmp)
            sha = engine_smoke.sha256(engine)
            calls = []

            def fake(*args, **kw):
                calls.append(args)
                if '/out/probe.sh' in args:
                    out = Path(next(a for a in args if str(a).endswith(':/out'))[:-5])
                    (out / 'logs').mkdir(parents=True, exist_ok=True)
                    (out / 'logs' / 'steps.log').write_text('00:00 smoke RESULT PASS remote console off, route x\n',
                                                            encoding='utf-8')
                return subprocess.CompletedProcess(args, 0, 'world=\nreadback=%s\n' % sha, '')
            o = Path(tmp, 'o')
            with unittest.mock.patch.object(engine_smoke, 'docker', side_effect=fake):
                code, text = self.run_main('--engine', str(engine), '--volume', 'v', '--image-dir', 'build/image',
                                           '--scratch', 'workspaces/s', '--roms', str(roms), '--out', str(o),
                                           '--remote', 'off', '--emu-option', 'deterministic=1')
            self.assertEqual(code, 0, text)
            self.assertIn('alias aw_e2s "map seyda;aw_e2p;aw_e2b"', (o / 'autoexec.cfg').read_text())
            self.assertEqual((o / 'emu-options.txt').read_text(), 'deterministic = 1\n')
            self.assertTrue((o / 'judge.py').is_file())
            self.assertIn('remote console off', (o / 'engine.txt').read_text())
            prep = next(a for a in calls if '-prep' in ' '.join(map(str, a)))
            self.assertIn('cp /t/autoexec.cfg /tmp/autoexec.cfg', prep[-1])
            self.assertNotIn('aw_remote', prep[-1])
            run = next(a for a in calls if '/out/probe.sh' in a)
            self.assertIn('REMOTE=0', run)
            # remote on (default): the old autoexec, REMOTE=1
            calls.clear()
            with unittest.mock.patch.object(engine_smoke, 'docker', side_effect=fake):
                self.run_main('--engine', str(engine), '--volume', 'v', '--image-dir', 'build/image',
                              '--scratch', 'workspaces/s', '--roms', str(roms), '--out', str(o))
            prep = next(a for a in calls if '-prep' in ' '.join(map(str, a)))
            self.assertIn("printf 'aw_remote 1\\n' > /tmp/autoexec.cfg", prep[-1])
            self.assertIn('REMOTE=1', next(a for a in calls if '/out/probe.sh' in a))
            # no option of its own: the pass/fail default only (deterministic = 1 since v0.0.68-dev9)
            self.assertEqual((o / 'emu-options.txt').read_text(), 'deterministic = 1\n')

    def test_bad_options_exit_2_before_any_container(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine, roms = self.setup_dirs(tmp)
            common = ['--engine', str(engine), '--volume', 'v', '--image-dir', 'i', '--scratch', 's', '--roms',
                      str(roms), '--out', str(Path(tmp, 'o'))]
            for extra in (['--remote', 'maybe'], ['--emu-option', 'hard_drive_0=/x'],
                          ['--remote', 'off', '--tp', 'same 1 2'], ['--remote', 'off', '--start', 'enter'],
                          ['--alternate', 'emu']):
                with unittest.mock.patch.object(engine_smoke, 'docker') as docker:
                    code, _text = self.run_main(*common, *extra)
                self.assertEqual(code, 2, extra)
                docker.assert_not_called()
            with unittest.mock.patch.dict('os.environ', {'AW_SMOKE_EMU_OPTION': 'kickstart_file=/x'}), \
                    unittest.mock.patch.object(engine_smoke, 'docker'):
                self.assertEqual(self.run_main(*common)[0], 2)

    def test_alternating_counts(self):
        self.assertEqual(engine_smoke.count_class('PASS boot'), 'pass')
        self.assertEqual(engine_smoke.count_class('FAIL emulator disk stall (X) y'), 'stop')
        self.assertEqual(engine_smoke.count_class('FAIL frozen clock on the route, remote console off: z'), 'stop')
        self.assertEqual(engine_smoke.count_class('FAIL dbg music off not confirmed'), 'fail')
        self.assertEqual(engine_smoke.strip_options(['--a', '1', '--b=2', '--c', '3'], ('--a', '--b')), ['--c', '3'])
        with tempfile.TemporaryDirectory() as tmp:
            engine, roms = self.setup_dirs(tmp)
            seen = []

            def fake_main(argv):
                o = Path(argv[argv.index('--out') + 1])
                seen.append(argv)
                (o / 'logs').mkdir(parents=True)
                off = argv[argv.index('--remote') + 1] == 'off'
                (o / 'logs' / 'steps.log').write_text('smoke RESULT %s\n' % (
                    'FAIL frozen clock x' if off and len(seen) == 2 else 'PASS y'), encoding='utf-8')
                return 0
            argv = ['--engine', str(engine), '--volume', 'v', '--image-dir', 'i', '--scratch', 's', '--roms', str(roms),
                    '--out', str(Path(tmp, 'o')), '--alternate', 'remote', '--runs', '2', '--emu-option', 'deterministic=1']
            real = engine_smoke.main

            def route(a=None):
                return real(a) if '--alternate' in a else fake_main(a)
            with unittest.mock.patch.object(engine_smoke, 'main', side_effect=route):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = engine_smoke.main(argv)
            self.assertEqual(code, 0)
            self.assertEqual([a[a.index('--remote') + 1] for a in seen], ['on', 'off', 'on', 'off'])   # alternating
            self.assertTrue(all('--no-stall-retry' in a and a.count('--emu-option') == 1 for a in seen))
            self.assertNotIn('--alternate', seen[0])
            self.assertIn('COUNTS remote-on: 2 pass, 0 stop, 0 other fail of 2; '
                          'remote-off: 1 pass, 1 stop, 0 other fail of 2', out.getvalue())
            self.assertIn('1\tremote-off\tstop\tFAIL frozen clock x', Path(tmp, 'o', 'counts.tsv').read_text())
            # emu: plain (no option) then with it, the remote on in both
            seen.clear()
            argv[argv.index('remote')] = 'emu'
            with unittest.mock.patch.object(engine_smoke, 'main', side_effect=route):
                with contextlib.redirect_stdout(io.StringIO()):
                    engine_smoke.main(argv)
            self.assertEqual([a[a.index('--emu-option') + 1] for a in seen], ['none', 'deterministic=1'] * 2)
            self.assertTrue(all(a[a.index('--remote') + 1] == 'on' for a in seen))

    def test_judge_script_runs_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'judge.py').write_text(engine_smoke.JUDGE_PY, encoding='utf-8')
            Path(tmp, 'frames.txt').write_text(''.join('%d %s route-%03d\n' % (t, 'F' if t >= 50 else 'x%d' % t, t)
                                                       for t in range(0, 300, 10)), encoding='utf-8')
            run = subprocess.run([sys.executable, str(Path(tmp, 'judge.py')), 'live', str(Path(tmp, 'frames.txt')),
                                  '150'], capture_output=True, text=True)
        self.assertTrue(run.stdout.startswith('STOP the same picture from 50 s to 290 s'), run.stdout)


class WalkerStepTests(unittest.TestCase):
    """JOURNEY-WALK-DIALOGUE-DESYNC-66: the script steps that wait for the game and stop at the first wrong turn
    (walkto, waitfor, boxes, mark / saw, topic, face, aimed), run in a POSIX shell against a fake game: a console log
    and a state file that change as the fake clock (sleep) moves."""

    STUBS = ('K=1\nN=0\nlog(){ echo "log $*"; }\nalive(){ return 0; }\nshot(){ echo "shot $1"; }\n'
             'finish(){ echo "finish $1"; exit 0; }\nkey(){ echo "key $1"; [ "$1" = Return ] && : > $R/nobox; }\n'
             'xdo(){ echo "xdo $1"; }\nrc(){ echo "rc $1"; }\n'
             'st(){ case "$1" in screen) if [ -e $R/box ] && [ ! -e $R/nobox ]; then echo messagebox; else cat $R/screen 2>/dev/null || echo game; fi;; '
             'local) echo "10 20 30";; map) echo maps/census.bsp;; *) echo 1;; esac; }\n')

    def walker(self):
        text = engine_smoke.PROBE
        return text[text.index('# WALKER-STEPS-BEGIN'):text.index('# WALKER-STEPS-END')]

    def run_sh(self, tmp, body, sleep='sleep(){ N=$((N+1)); }\n', console=''):
        Path(tmp, 'awctl').mkdir(exist_ok=True)
        Path(tmp, 'awctl', 'console.log').write_text(console, encoding='utf-8', newline='\n')
        script = 'R=%s\n%s%s%s\n%s\necho done\n' % (Path(tmp).as_posix(), self.STUBS, sleep, self.walker(), body)
        done = subprocess.run(['sh', '-c', script], capture_output=True, text=True, timeout=60)
        return done.stdout.splitlines()

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_walkto_waits_for_the_engine_and_answers_a_box_on_the_way(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'box').write_text('')
            sleep = ('sleep(){ N=$((N+1)); [ $N = 3 ] && echo "Walk to: reached." >> $R/awctl/console.log; :; }\n')
            lines = self.run_sh(tmp, 'walk_to 47 100 20', sleep, console='Walk to: reached.\n')
        # an older "reached" line before the step does not count; the box is answered; the new line ends the step
        self.assertIn('rc aw_view walk 47 100', lines)
        self.assertIn('key Return', lines)
        self.assertIn('log walkto 47 100: a message box on the way, Enter', lines)
        self.assertIn('log walkto 47 100: reached after 3 s at local 10 20 30', lines)
        self.assertEqual(lines[-1], 'done')

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_walkto_not_reached_stops_the_run_with_the_position(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, 'walk_to 47 100 5')
        self.assertIn('rc aw_view walk off', lines)
        self.assertIn('shot walkto-stuck-47_100', lines)
        self.assertEqual(lines[-1], 'finish FAIL walkto 47 100: not reached in 5 s; the player stands at local 10 20 30 '
                                    '(screen game, map maps/census.bsp)')

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_waitfor_reads_the_state_until_it_holds_the_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'screen').write_text('game\n')
            sleep = 'sleep(){ N=$((N+1)); [ $N = 2 ] && echo dialogue > $R/screen; :; }\n'
            lines = self.run_sh(tmp, 'wait_for screen 10 dialogue', sleep)
            self.assertEqual(lines[-2:], ['log waitfor screen dialogue: after 2 s', 'done'])
            Path(tmp, 'screen').write_text('persuasion\n')
            lines = self.run_sh(tmp, 'wait_for screen 3 dialogue')
        self.assertEqual(lines[-1], "finish FAIL waitfor screen dialogue: read 'persuasion' after 3 s (map maps/census.bsp, "
                                    'screen persuasion, local 10 20 30)')

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_saw_looks_only_after_the_mark(self):
        with tempfile.TemporaryDirectory() as tmp:
            body = 'M0=$(clines)\nsaw 3 source ref: 172859'
            lines = self.run_sh(tmp, body, console='source ref: 172859\n')
            self.assertTrue(lines[-1].startswith("finish FAIL saw: no console line 'source ref: 172859' within 3 s"),
                            lines)
            sleep = 'sleep(){ N=$((N+1)); echo "source ref: 172859" >> $R/awctl/console.log; }\n'
            lines = self.run_sh(tmp, body, sleep, console='source ref: 1\n')
        self.assertEqual(lines[-2:], ["log saw 'source ref: 172859' after 1 s", 'done'])

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_aimed_takes_the_crosshair_pick_or_the_use_keys_focus(self):
        with tempfile.TemporaryDirectory() as tmp:
            sleep = 'sleep(){ N=$((N+1)); echo "source ref: 113889 / cell -2,-9" >> $R/awctl/console.log; }\n'
            lines = self.run_sh(tmp, 'aimed 113889', sleep)
            self.assertEqual(lines[:2], ['rc aw_placed aim', 'rc aw_inspect'])
            self.assertEqual(lines[-2:], ["log aimed 113889: the crosshair's pick (aw_inspect; the focus row none not in "
                                          "the report), try 1", 'done'])
            # the v0.0.66-dev2 papers: the pick hit the desk under the flat scroll, the game's focus is on the scroll
            focus = ('aw_placed aim: reach 48, 30 rows (room), eye 20 -30 79, aimed row 5\n'
                     '  4 B 406345 sc_paper plain: at 52 -44 65, edict 0 drawn 3 disabled 0, dist 35.0\n'
                     '  5 B 172859 chargen statssheet: at 37 -46 65, edict 40 drawn 0 disabled 0, dist 23.0\n'
                     'source ref: 119515\n')
            sleep = "sleep(){ N=$((N+1)); [ $N = 2 ] && printf '%s' \"$FOCUS\" >> $R/awctl/console.log; :; }\n"
            lines = self.run_sh(tmp, 'FOCUS=\'%s\'\naimed 172859' % focus, sleep)
            self.assertEqual(lines[-2:], ["log aimed 172859: the use key's focus row 5 (aw_placed aim), try 1", 'done'])
            # the pick lands on the papers only after a nudge of the aim (the third try: 1.5 degrees less pitch)
            sleep = ('sleep(){ N=$((N+1)); [ -n "$(grep -c "aw_aim" $R/turns 2>/dev/null)" ] && '
                     '[ "$(grep -c aw_aim $R/turns)" -ge 2 ] && echo "source ref: 172859" >> $R/awctl/console.log; :; }\n'
                     'rc(){ echo "rc $1"; echo "$1" >> $R/turns; }\n')
            lines = self.run_sh(tmp, 'st(){ case "$1" in angles) echo "28.7 317.8";; local) echo "20 -30 79";; *) echo 1;; esac; }\n'
                                     'aimed 172859', sleep)
            self.assertIn('rc aw_aim 317.8 30.2', lines)
            self.assertIn('rc aw_aim 317.8 27.2', lines)
            self.assertEqual(lines[-2:], ["log aimed 172859: the crosshair's pick (aw_inspect; the focus row none not in "
                                          "the report), try 3", 'done'])
            # the v0.0.66-dev2 crab meat: the pick names it, but the focus row the report prints is the plate under it,
            # and the use key takes the focus: never accepted
            plate = ("sleep(){ N=$((N+1)); printf 'aw_placed aim: reach 48, 154 rows (room), eye 141 192 79, aimed row 43\\n"
                     "  43 I 119580 Silverware Plate: at 145 176 63, edict 0 drawn 0 disabled 0, dist 23.6\\n"
                     "source ref: 454283\\n' >> $R/awctl/console.log; }\n")
            lines = self.run_sh(tmp, 'aimed 454283 2', plate)
            self.assertFalse([l for l in lines if l.startswith('log aimed')], lines)
            self.assertEqual(lines[-1], "finish FAIL aimed 454283: neither the use key's focus (aw_placed aim, aimed row 43) "
                                        "nor the crosshair's pick (aw_inspect: 454283) is on it in 13 tries around pitch 1 "
                                        "yaw 0 (local 10 20 30)")
            # aimed at the desk itself: neither names the reference in any of the thirteen tries
            sleep = ("sleep(){ N=$((N+1)); printf 'aw_placed aim: reach 48, 154 rows (room), eye 20 -30 79, aimed row 92\\n"
                     "source ref: 119515\\n' >> $R/awctl/console.log; }\n")
            lines = self.run_sh(tmp, 'aimed 172860 2', sleep)
        self.assertEqual(lines[-2], 'shot aimed-missing-172860')
        self.assertEqual(lines[-1], "finish FAIL aimed 172860: neither the use key's focus (aw_placed aim, aimed row 92) "
                                    "nor the crosshair's pick (aw_inspect: 119515) is on it in 13 tries around pitch 1 yaw 0 "
                                    "(local 10 20 30)")

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_aimed_refuses_a_door_whose_use_goes_to_an_actor(self):
        # JOURNEY-DOOR-USE-GOES-TO-ACTOR-66 (the v0.0.66-dev6 journey): the focus row is the census street door, the
        # Guard killed a step before lies in front of it, and the game says the use key goes to the actor: E would
        # search the body, not open the door. The focus row is not accepted; the step fails naming the actor.
        with tempfile.TemporaryDirectory() as tmp:
            corpse = ("sleep(){ N=$((N+1)); printf 'aw_placed aim: reach 48, 381 rows (outdoors), eye 266 36 70, aimed row 164\\n"
                      "  164 D 113833 Seyda Neen, Census and Excise Office: at 247 11 65, edict 0 drawn 0 disabled 0, dist 32.1\\n"
                      "aw_placed aim: use goes to the actor; actor Guard box 0.0..45.0, item -1.0, plant -1.0\\n"
                      "source ref: unavailable\\n' >> $R/awctl/console.log; }\n")
            lines = self.run_sh(tmp, 'aimed 113833 2', corpse)
        self.assertIn('log aimed 113833: the focus row 164 is on it, but the use key goes to the actor Guard standing in '
                      'front of it, try 1', lines)
        self.assertFalse([l for l in lines if l.startswith("log aimed 113833: the use key's focus row")], lines)
        self.assertEqual(lines[-2], 'shot aimed-missing-113833')
        self.assertEqual(lines[-1], 'finish FAIL aimed 113833: the use key goes to the actor Guard standing in front of it '
                                    '(the focus row 164 is on it) in 13 tries around pitch 1 yaw 0 (local 10 20 30); the '
                                    'use key would search or talk, not use it')

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_aimed_accepts_the_focus_row_when_the_use_goes_to_no_actor(self):
        # the same door with nobody in front of it (the v0.0.66-dev4 journey's line): accepted at the first try
        with tempfile.TemporaryDirectory() as tmp:
            clear = ("sleep(){ N=$((N+1)); printf 'aw_placed aim: reach 48, 381 rows (outdoors), eye 266 36 70, aimed row 164\\n"
                     "  164 D 113833 Seyda Neen, Census and Excise Office: at 247 11 65, edict 0 drawn 0 disabled 0, dist 32.1\\n"
                     "aw_placed aim: use goes to no actor; actor none box -1.0..-1.0, item -1.0, plant -1.0\\n' >> $R/awctl/console.log; }\n")
            lines = self.run_sh(tmp, 'aimed 113833 2', clear)
        self.assertEqual(lines[-2:], ["log aimed 113833: the use key's focus row 164 (aw_placed aim), try 1", 'done'])

    DOOR_AIM = ("rc(){ echo \"rc $1\"; [ \"$1\" = 'dbg door security' ] && : > $R/asked; :; }\n"
                "sleep(){ N=$((N+1)); printf 'aw_placed aim: reach 48, 381 rows (outdoors), eye -94 381 91, aimed row -1\\n"
                "aw_placed aim: the view ray meets no edict with a reference within the reach\\n"
                "  166 D 113836 Seyda Neen, Tradehouse: at -121 394 84, edict 0 drawn 0 disabled 0, dist 28.5\\n"
                "aw_placed aim: use goes to no actor; actor none box -1.0..-1.0, item -1.0, plant -1.0\\n"
                "aw_placed aim: focus the load door; actor -1.0..-1.0, thing -1.0, load door 28.4, hinged door -1.0\\n"
                "PINNED: entity 6 / frame bounds pick\\nsource ref: 128962\\n' >> $R/awctl/console.log; "
                "[ -e $R/asked ] && printf 'Security: load door %s \"Tradehouse\": lock 70 (data 70)\\n' "
                ">> $R/awctl/console.log; :; }\n")

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_aimed_takes_a_load_door_named_by_the_frames_focus(self):
        # the v0.0.75-dev2 lockpicking journey at the tradehouse back door: no aimed row (a load door's focus is its use
        # box), the crosshair's pick on a guard behind it, the focus line "the load door": dbg door security names it
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, 'aimed 113836 2', self.DOOR_AIM % 113836)
        self.assertEqual(lines.count('rc dbg door security'), 1, lines)
        self.assertEqual(lines[-2:], ["log aimed 113836: the frame's focus is the door, named by dbg door security, "
                                      'try 1', 'done'])

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_aimed_refuses_a_load_door_focus_on_another_door(self):
        # the focus is a load door, but dbg door security names another one: never accepted, the stop names it
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, 'aimed 113836 2', self.DOOR_AIM % 113973)
        self.assertFalse([l for l in lines if l.startswith('log aimed 113836: the frame')], lines)
        self.assertEqual(lines.count('rc dbg door security'), 13, lines)
        self.assertEqual(lines[-2], 'shot aimed-missing-113836')
        self.assertEqual(lines[-1], "finish FAIL aimed 113836: the frame's focus is the door 113973 (dbg door security), "
                                    'not it, in 13 tries around pitch 1 yaw 0 (local 10 20 30)')

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_aimed_answers_a_message_box_first(self):
        # the v0.0.66-dev4 journey: the release's "Press J" notice was still up when E was pressed at the door; the box
        # took the key as its button and the journey waited 45 s for a load it never asked for
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'box').write_text('')
            sleep = 'sleep(){ N=$((N+1)); echo "source ref: 113833" >> $R/awctl/console.log; }\n'
            lines = self.run_sh(tmp, 'aimed 113833', sleep)
        self.assertEqual(lines[:2], ['key Return', 'log aimed 113833: a message box was up, Enter'])
        self.assertEqual(lines[-2:], ["log aimed 113833: the crosshair's pick (aw_inspect; the focus row none not in the "
                                      "report), try 1", 'done'])

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_aim_is_computed_from_the_eye_as_it_is_now(self):
        # JOURNEY-AIM-RETRY-YAW-66, the v0.0.66-dev5 journey: the turn to door 113833 (242.6 10.3 61) was made from local
        # 247 8 70 (aw_aim 152.4 61.1), the eye then read 266 36 70 and the thirteen tries ran round yaw 45.0 while the
        # door lies at yaw 227.7 from there (the v0.0.66-dev4 journey's "face ... from local 266 36 70: aw_aim 227.7 14.5")
        with tempfile.TemporaryDirectory() as tmp:
            sleep = ('sleep(){ N=$((N+1)); grep -q "aw_aim 227.7" $R/turns 2>/dev/null && '
                     'echo "source ref: 113833 / cell -2,-9" >> $R/awctl/console.log; :; }\n'
                     'rc(){ echo "rc $1"; echo "$1" >> $R/turns; }\n')
            body = ('st(){ case "$1" in local) cat $R/loc;; angles) echo "0.0 45.0";; *) echo 1;; esac; }\n'
                    'printf "247 8 70" > $R/loc\nface 242.6 10.3 61\nprintf "266 36 70" > $R/loc\naimed 113833')
            lines = self.run_sh(tmp, body, sleep)
        aims = [l for l in lines if l.startswith('rc aw_aim')]
        self.assertEqual(aims, ['rc aw_aim 152.4 61.1', 'rc aw_aim 227.7 14.5'], lines)
        self.assertIn('log aimed 113833: the eye moved from 247 8 70 to 266 36 70 since the turn, aiming again: '
                      'aw_aim 227.7 14.5', lines)
        self.assertEqual(lines[-2:], ["log aimed 113833: the crosshair's pick (aw_inspect; the focus row none not in the "
                                      "report), try 1", 'done'])

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_tries_are_centred_on_the_aim_from_the_current_eye(self):
        # the door is only found 1.5 degrees to one side of the exact aim: every try is a turn round 227.7 14.5 (from the
        # eye read at that moment), never round the view the player happened to have (yaw 45.0)
        with tempfile.TemporaryDirectory() as tmp:
            sleep = ('sleep(){ N=$((N+1)); grep -q "aw_aim 227.7 16.0" $R/turns 2>/dev/null && '
                     'echo "source ref: 113833" >> $R/awctl/console.log; :; }\n'
                     'rc(){ echo "rc $1"; echo "$1" >> $R/turns; }\n')
            body = ('st(){ case "$1" in local) echo "266 36 70";; angles) echo "0.0 45.0";; *) echo 1;; esac; }\n'
                    'face 242.6 10.3 61\naimed 113833')
            lines = self.run_sh(tmp, body, sleep)
        aims = [l for l in lines if l.startswith('rc aw_aim')]
        self.assertEqual(aims, ['rc aw_aim 227.7 14.5', 'rc aw_aim 227.7 16.0'], lines)
        self.assertEqual(lines[-1], 'done')

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_a_face_is_forgotten_after_its_aimed_step(self):
        # a later aimed without a face of its own takes the view as it is, as before
        with tempfile.TemporaryDirectory() as tmp:
            sleep = 'sleep(){ N=$((N+1)); echo "source ref: 7" >> $R/awctl/console.log; }\n'
            lines = self.run_sh(tmp, 'face 20 30 20\naimed 7\naimed 7', sleep)
        self.assertEqual([l for l in lines if l.startswith('rc aw_aim')], ['rc aw_aim 45.0 35.3'])

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_lookat_turns_to_the_nearest_placed_items_until_one_is_the_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            # aw_placed.c look_command: the plate first (nearest), then the crab meat on it
            sleep = ('rc(){ echo "rc $1"; case "$1" in "aw_placed look 0") r=119580;; "aw_placed look 1") r=454283;; '
                     '*) r=;; esac; [ -n "$r" ] && echo "aw_placed look: reference $r at 37 units." >> $R/awctl/console.log; :; }\n'
                     'sleep(){ N=$((N+1)); }\n')
            lines = self.run_sh(tmp, 'look_at 454283', sleep)
            self.assertEqual([l for l in lines if l.startswith('rc ')], ['rc aw_placed look 0', 'rc aw_placed look 1'])
            self.assertEqual(lines[-2:], ['log lookat 454283: the nearest drawn placed item number 1', 'done'])
            # the list runs out: the game says how many there are, and the step stops naming what it saw
            sleep = ('rc(){ echo "rc $1"; case "$1" in "aw_placed look 0") echo "aw_placed look: reference 119580 at 37 units." '
                     '>> $R/awctl/console.log;; *) echo "aw_placed look: 1 drawn placed items near here." >> $R/awctl/console.log;; '
                     'esac; }\nsleep(){ N=$((N+1)); }\n')
            lines = self.run_sh(tmp, 'look_at 454283', sleep)
        self.assertEqual(lines[-2], 'shot lookat-missing-454283')
        self.assertEqual(lines[-1], 'finish FAIL lookat 454283: not among the nearest drawn placed items (saw: 119580; '
                                    'local 10 20 30)')

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_boxes_answers_every_box_showing(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'box').write_text('')
            lines = self.run_sh(tmp, 'boxes')
        self.assertEqual([l for l in lines if l.startswith(('key', 'log'))], ['key Return', 'log boxes: Enter on message box 1'])

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_topic_types_the_name_into_the_open_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, 'topic duties')
            self.assertEqual(lines[0], 'shot topic-no-window')
            self.assertTrue(lines[-1].startswith('finish FAIL topic duties: the dialogue window is not open (screen game'))
            Path(tmp, 'screen').write_text('dialogue\n')
            lines = self.run_sh(tmp, 'topic Caius Cosades')
        # the Find box ignores spaces (aw_listbox_rules.c fold): the name is typed without them, then Enter
        self.assertEqual(lines[:3], ['xdo type --delay 60 CaiusCosades', 'key Return', 'log topic Caius Cosades (typed CaiusCosades, Enter)'])
        # then the search box is cleared, one BackSpace per typed letter (a name not offered stays in the box)
        self.assertEqual(lines[3:-1], ['key BackSpace'] * len('CaiusCosades'))

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_ask_asks_until_the_window_shuts_and_never_stops_the_run_for_it(self):
        """PERSUASION-SESSION-ATTACK-REPORTED-FAIL-74: ask N T is topic T again and again while the window stays open;
        the window shutting (the person attacks) ends the step, not the run; the first ask needs the window."""
        # the third Enter shuts the window (the fake game: the person attacks)
        shuts = ('sleep(){ N=$((N+1)); }\nkey(){ echo "key $1"; [ "$1" = Return ] || return 0; A=$((A+1)); '
                 '[ $A = 3 ] && echo game > $R/screen; :; }\n')
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'screen').write_text('dialogue\n')
            lines = self.run_sh(tmp, 'ask 5 Taunt', shuts)
        self.assertEqual([l for l in lines if l.startswith(('log', 'shot'))],
                         ['log topic Taunt (typed Taunt, Enter)', 'shot ask01', 'log topic Taunt (typed Taunt, Enter)',
                          'shot ask02', 'log topic Taunt (typed Taunt, Enter)', 'shot ask03',
                          'log ask Taunt: the dialogue window shut after ask 3 of 5 (screen game)'])
        self.assertEqual(lines[-1], 'done')
        # open after N: both asks, logged, and the next steps decide
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'screen').write_text('dialogue\n')
            lines = self.run_sh(tmp, 'ask 2 Bribe 10 Gold')
        self.assertEqual([l for l in lines if l.startswith('log')],
                         ['log topic Bribe 10 Gold (typed Bribe10Gold, Enter)'] * 2 +
                         ['log ask Bribe 10 Gold: the dialogue window still open after 2 asks'])
        self.assertEqual(lines[-1], 'done')
        # no window at the first ask: topic's own failure
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, 'ask 5 Taunt')
        self.assertEqual(lines[0], 'shot topic-no-window')
        self.assertTrue(lines[-1].startswith('finish FAIL topic Taunt: the dialogue window is not open (screen game'))

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_face_turns_the_view_to_a_point_from_the_eye(self):
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, 'face 20 30 20\nface 0 20 30')
        aims = [l for l in lines if l.startswith('rc ')]
        # from the eye at 10 20 30: up and to the right, down 35.3 degrees; due west (yaw 180), level
        self.assertEqual(aims, ['rc aw_aim 45.0 35.3', 'rc aw_aim 180.0 0.0'])

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_face_steps_back_from_a_point_too_close_or_too_steep(self):
        # JOURNEY-AIM-RETRY-YAW-66: a target straight above the eye cannot be aimed at (pitch is clamped to 89 up, the
        # look range of PLAYER-LOOK-RANGE-ORIGINAL-76; 70 before): the player first steps back 12 units on the floor
        # plane (here straight along -x, the eye being right under it), the engine says it arrived, and the turn is
        # computed from where the eye stands then (the stub's eye stays at 10 20 30: still straight under it, so the
        # turn is the range's end)
        with tempfile.TemporaryDirectory() as tmp:
            sleep = 'sleep(){ N=$((N+1)); [ $N = 1 ] && echo "Walk to: reached." >> $R/awctl/console.log; :; }\n'
            lines = self.run_sh(tmp, 'face 10 20 90', sleep)
        self.assertIn('rc aw_view walk -2.0 20.0', lines)
        self.assertEqual([l for l in lines if l.startswith('rc aw_aim')], ['rc aw_aim 0.0 -89.0'])
        self.assertTrue(any('stepping back to -2.0 20.0' in l for l in lines), lines)
        # a target 1 unit away on the floor plane and 4 below the eye is too close as well
        with tempfile.TemporaryDirectory() as tmp:
            lines = self.run_sh(tmp, 'face 11 20 26', sleep)
        self.assertIn('rc aw_view walk -2.0 20.0', lines)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_script_loop_dispatches_the_walker_steps(self):
        text = engine_smoke.PROBE
        start = text.index('if [ -s $R/script.txt ]; then')
        block = text[start:text.index('\nfi\n', start) + 4]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'script.txt').write_text('walkto 1 2 3\nwaitfor screen 5 dialogue box\nboxes\nmark\nsaw 4 a b\n'
                                              'topic my trade\nask 40 Bribe 10 Gold\nface 1 2 3\naimed 42 7\n',
                                              encoding='utf-8', newline='\n')
            stubs = ('R=%s\nlog(){ :; }\nrc(){ :; }\nalive(){ return 0; }\nclines(){ echo 7; }\n'
                     'walk_to(){ echo "walk_to $*"; }\nwait_for(){ echo "wait_for $*"; }\nboxes(){ echo boxes; }\n'
                     'saw(){ echo "saw $* after $M0"; }\ntopic(){ echo "topic $*"; }\nface(){ echo "face $*"; }\n'
                     'aimed(){ echo "aimed $*"; }\nask(){ echo "ask $1 / ${2}_$3_$4"; }\n'
                     'st(){ case "$1" in screen) echo game;; signon) echo 4;; *) echo 1;; esac; }\n'
                     'finish(){ echo "finish $1"; exit 0; }\nt0=0\n' % Path(tmp).as_posix())
            done = subprocess.run(['sh', '-c', stubs + block], capture_output=True, text=True, timeout=30, input='')
        self.assertEqual(done.stdout.splitlines()[:8],
                         ['walk_to 1 2 3', 'wait_for screen 5 dialogue box', 'boxes', 'saw 4 a b after 7',
                          'topic my trade', 'ask 40 / Bribe_10_Gold', 'face 1 2 3', 'aimed 42 7'], done.stderr)


class PersuasionSessionTests(unittest.TestCase):
    """PERSUASION-SESSION-ATTACK-REPORTED-FAIL-74: tests/sessions/persuasion_in_play.txt run by the probe's own script
    loop and walker steps against a fake game in which the person attacks at a given taunt (the window shuts and the
    console names the conversation's fight) or never. The attack is the session's pass; a person who never attacks
    fails it. Up to v0.0.74-dev9 the session asked "topic Taunt" 40 times in a row: the attack (dev9, at the 40th
    taunt) stopped the run as a failure ("the dialogue window is not open"), and a person who never attacked (dev8)
    ran to the end and passed."""

    SESSION = ROOT / 'tests/sessions/persuasion_in_play.txt'
    ATTACK = ('Combat: Fargoth (level 2) attacks; seed 8577907; edict 8, started by its conversation (Fight 80, '
              'rating 107 at 557 units); target the player\n')
    # Morrowind's settings the rating reads (the image's combat/settings.txt "ai" lines) and Fargoth's distance at the
    # office's door (557 original units, the v0.0.74-dev9 run's attack line)
    DISTANCE_BASE, DISTANCE_MULT, DISP_MULT, DISTANCE = 20, 0.005, 0.2, 557

    def run_session(self, attack_at):
        text = engine_smoke.PROBE
        walker = text[text.index('# WALKER-STEPS-BEGIN'):text.index('# WALKER-STEPS-END')]
        start = text.index('if [ -s $R/script.txt ]; then')
        loop = text[start:text.index('\nfi\n', start) + 4]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'awctl').mkdir()
            Path(tmp, 'awctl', 'console.log').write_text('', encoding='utf-8')
            Path(tmp, 'attack.txt').write_text(self.ATTACK, encoding='utf-8', newline='\n')
            Path(tmp, 'screen').write_text('game\n')
            Path(tmp, 'script.txt').write_text(self.SESSION.read_text(encoding='utf-8'), encoding='utf-8', newline='\n')
            # the fake game: dbg npcs talk opens Fargoth's window; Enter on a typed Taunt counts a taunt, and the
            # ATTACK_AT-th shuts the window with the conversation's attack line; Escape shuts it (goodbye)
            fake = ('R=%s\nK=1\nN=0\nt0=0\nATTACK_AT=%d\n' % (Path(tmp).as_posix(), attack_at) +
                    'log(){ echo "log $*"; }\nalive(){ return 0; }\nshot(){ echo "shot $1"; }\nplay(){ :; }\n'
                    'finish(){ echo "finish $1"; exit 0; }\nsleep(){ N=$((N+1)); }\n'
                    'st(){ case "$1" in screen) cat $R/screen;; signon) echo 4;; world_leafs) echo 620;; '
                    'map) echo maps/seyda-chim.chim;; local) echo "261 -9 70";; *) echo 1;; esac; }\n'
                    'rc(){ echo "rc $1"; case "$1" in "dbg npcs talk"*) echo dialogue > $R/screen; '
                    'echo "Talk: Fargoth (139 units)" >> $R/awctl/console.log;; esac; }\n'
                    'xdo(){ case "$1" in "type --delay 60 "*) echo "${1#type --delay 60 }" > $R/typed;; esac; }\n'
                    'key(){ [ "$1" = Escape ] && { echo game > $R/screen; return 0; }\n'
                    '  [ "$1" = Return ] && [ "$(cat $R/screen)" = dialogue ] && [ "$(cat $R/typed)" = Taunt ] || return 0\n'
                    '  T=$(( $(cat $R/taunts 2>/dev/null || echo 0) + 1 )); echo $T > $R/taunts\n'
                    '  if [ $ATTACK_AT -gt 0 ] && [ $T -ge $ATTACK_AT ]; then echo game > $R/screen; '
                    'cat $R/attack.txt >> $R/awctl/console.log; fi; }\n')
            done = subprocess.run(['sh', '-c', fake + walker + loop], capture_output=True, text=True, timeout=120,
                                  input='')
        return done.stdout.splitlines(), done.stderr

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_attack_after_the_taunts_is_the_pass(self):
        # v0.0.74-dev9: the first taunt is p4's, the attack came at the 40th taunt in all (the 39th of the row)
        for attack_at, asks in ((40, 39), (3, 2)):
            lines, err = self.run_session(attack_at)
            self.assertTrue(lines[-1].startswith('finish PASS script'), (attack_at, lines[-12:], err))
            self.assertIn('log ask Taunt: the dialogue window shut after ask %d of 40 (screen game)' % asks, lines)
            self.assertIn("log saw 'started by its conversation' after 0 s", lines)
            self.assertIn('shot t99-attacked', lines)
            # the person named and waited for, and the Fight set after the bribes, before the row of taunts
            self.assertIn('rc dbg npcs talk fargoth', lines)
            self.assertIn("log saw 'Talk: Fargoth' after 0 s", lines)
            self.assertLess(lines.index('shot p7-bribe-1000'), lines.index('rc fargoth->setfight 76'))
            self.assertLess(lines.index('rc fargoth->setfight 76'), lines.index('shot ask01'))

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_a_person_who_never_attacks_fails_it(self):
        # v0.0.74-dev8: 41 taunts and no attack; the old session ran to its end and passed
        lines, err = self.run_session(0)
        self.assertIn('log ask Taunt: the dialogue window still open after 40 asks', lines)
        self.assertEqual(lines[-1], "finish FAIL waitfor screen game: read 'dialogue' after 10 s (map "
                                    "maps/seyda-chim.chim, screen dialogue, local 261 -9 70)", (lines[-12:], err))

    def test_the_fight_set_makes_the_attack_come_from_a_taunt(self):
        """The Fight the session sets: the rating (aw_combat_rules.c AW_CombatFightRating: Fight + int(distance bias +
        disposition bias)) reaches 100 once the taunts bring the disposition to 0, and stays below 100 at the
        disposition the bribes left on v0.0.74-dev9 (38), so the attack comes from a taunt in its conversation."""
        text = self.SESSION.read_text(encoding='utf-8')
        fight = int(re.search(r'(?m)^cmd fargoth->setfight (\d+)$', text).group(1))
        lines = [l for l in text.splitlines() if l and not l.startswith('#')]
        self.assertLess(lines.index('shot p7-bribe-1000'), lines.index('cmd fargoth->setfight %d' % fight))
        self.assertLess(lines.index('cmd fargoth->setfight %d' % fight), lines.index('ask 40 Taunt'))
        self.assertFalse([l for l in lines[lines.index('ask 40 Taunt'):] if l.startswith('topic ')])

        def rating(disposition):
            return fight + int(self.DISTANCE_BASE - self.DISTANCE_MULT * self.DISTANCE +
                               (50 - disposition) * self.DISP_MULT)
        self.assertGreaterEqual(rating(0), 100)
        self.assertLess(rating(38), 100)


def camera(group='walkforward2c', frame=1761, picks=12, playing=True, clock=True, hit='yes', frames=(1760, 1770),
           body='Assembled body: 9 parts (scale 1.000 x 1.000), table t, assembled 3 times, last 2.0 ms; slots 0 1 3'):
    """One dbg camera answer of the lines the stance check reads (aw_view.c AW_ViewCamera's report)."""
    lines = ['View: third person (primary first person), distance 60.0 (7.5..200.0), vanity off', body,
             'Body animation: frame %d/3200, group 1, layers 0, kit 1, water 0, torch 0' % frame,
             'Weapon stance: %s (aw_player_stances %d), group %s (moving or turning with the stance drawn: '
             'refreshMovementAnims + weapon short group), frames %d..%d, %d picks'
             % ('playing' if playing else 'not now', 1 if playing else 0, group, frames[0], frames[1], picks)]
    if clock:
        lines.append('Stance clock: %s at 0.40 s (loop), upper body - (frame -1), legs - (0 layered), hit played %s, '
                     'restarts 0' % (group, hit))
    return '\n'.join(lines) + '\n'


BLOW = 'Combat: you take a blow (dbg combat hit, no damage): the hit recovery plays from now; fatigue 60 of 240\n'


class StanceStepTests(unittest.TestCase):
    """PLAYER-READY-MOVEMENT-39: the smoke's third-person stance after a blow. From
    v0.0.66-dev4 to v0.0.71-dev1 a blow on the player left a drawn weapon's walk and crouched walk on their first frame
    (the body glided); the smoke now draws an axe, takes a blow (dbg combat hit), walks and walks crouched in third
    person and judges three dbg camera readings each, from the first that shows the body in the gait (at most two
    before it left out, SMOKE-STANCE-SAMPLE-CATCHES-BLOW-75). Run here against a fake game whose dbg camera answers are
    fixtures: the fixed engine's answers pass; the glide (one frame), the old way (aw_player_stances 0), a stance picked
    every frame, an engine without the readout or the blow fail, each naming itself."""

    def section(self):
        text = engine_smoke.PROBE
        helpers = ''.join(line + '\n' for line in text.splitlines() if line.startswith(('clines(){', 'since(){')))
        return helpers + text[text.index('# STANCE-STEPS-BEGIN'):text.index('# STANCE-STEPS-END')]

    def run_sh(self, cameras, blow=BLOW, env='', version=None):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'awctl').mkdir()
            Path(tmp, 'awctl', 'console.log').write_text('Scene ready: seyda, 1089 ms\n', encoding='utf-8', newline='\n')
            for n, answer in enumerate(cameras, 1):
                Path(tmp, 'camera.%d' % n).write_text(answer, encoding='utf-8', newline='\n')
            if blow:
                Path(tmp, 'blow.txt').write_text(blow, encoding='utf-8', newline='\n')
            if version:
                Path(tmp, 'build.json').write_text('{"version": "%s", "chim_world": {"version": "9"}}' % version,
                                                   encoding='utf-8')
            stubs = ('K=1\nN=0\nCAM=0\nIMGJSON=$R/build.json\nlog(){ echo "log $*"; }\nalive(){ return 0; }\n'
                     'finish(){ echo "finish $1"; exit 0; }\nsleep(){ N=$((N+1)); }\n'
                     'st(){ case "$1" in angles) echo "0.0 90.0 0.0";; screen) echo game;; *) echo 1;; esac; }\n'
                     # the fake game: the next dbg camera answer per reading, the blow's line
                     'rc(){ echo "rc $1"; case "$1" in aw_camera) CAM=$((CAM+1)); '
                     'cat $R/camera.$CAM >> $R/awctl/console.log 2>/dev/null;; '
                     '"aw_combat_cmd hit") cat $R/blow.txt >> $R/awctl/console.log 2>/dev/null;; esac; }\n')
            script = 'R=%s\n%s%s%s\nstance_check\necho "done${SKP:-}"\n' % (Path(tmp).as_posix(), env, stubs,
                                                                          self.section())
            done = subprocess.run(['sh', '-c', script], capture_output=True, text=True, timeout=60)
        return done.stdout.splitlines() + done.stderr.splitlines()

    def good(self):
        walk = [camera(frame=f, picks=p) for f, p in ((1761, 12), (1764, 12), (1768, 13))]
        sneak = [camera('sneakforward2c', f, p, frames=(1800, 1810)) for f, p in ((1801, 14), (1805, 14), (1802, 14))]
        return [camera()] + walk + sneak

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_fixed_body_walks_and_crouches_after_a_blow(self):
        lines = self.run_sh(self.good())
        self.assertEqual(lines[-1], 'done, the third-person stance after a blow walks and crouches', lines)
        self.assertFalse([l for l in lines if l.startswith('finish')], lines)
        for want in ('rc aw_setpov 3', 'rc dbg give adamantium_axe', 'rc aw_inventory equip adamantium_axe',
                     'rc impulse 202', 'rc aw_combat_cmd hit', 'rc +forward', 'rc -forward', 'rc +aw_sneak',
                     'rc aw_combat_cmd calm', 'rc aw_setpov off', 'rc aw_camera first'):
            self.assertIn(want, lines)
        self.assertIn('log stance: the walk with an axe drawn after a blow: walkforward2c frames 1761 1764 1768 of '
                      '1760..1770, picks +1, hit played yes', lines)
        self.assertIn('log stance: the crouched walk with an axe drawn after a blow: sneakforward2c frames 1801 1805 1802 '
                      'of 1800..1810, picks +0, hit played yes', lines)
        # the blow before the walk, the walk before the crouch
        self.assertLess(lines.index('rc aw_combat_cmd hit'), lines.index('rc +forward'))
        self.assertLess(lines.index('rc +forward'), lines.index('rc +aw_sneak'))

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_glide_fails_the_smoke(self):
        # v0.0.66-dev4 to v0.0.71-dev1: after the blow the stance's clock went back to its start every frame
        cameras = self.good()
        cameras[1:4] = [camera(frame=1760, picks=p) for p in (100, 130, 160)]
        lines = self.run_sh(cameras)
        self.assertEqual(lines[-1], 'finish FAIL stance: the walk with an axe drawn after a blow (PLAYER-READY-MOVEMENT-39): '
                                    'the body showed one frame of walkforward2c (1760 1760 1760, frames 1760..1770) in '
                                    'three readings about a second apart: its clock did not run', lines)
        # the clock running but the stance picked again every frame fails too
        cameras[1:4] = [camera(frame=f, picks=p) for f, p in ((1761, 100), (1764, 130), (1768, 160))]
        lines = self.run_sh(cameras)
        self.assertEqual(lines[-1], 'finish FAIL stance: the walk with an axe drawn after a blow (PLAYER-READY-MOVEMENT-39): '
                                    'the stance was picked 60 times over the readings: picked again every frame', lines)
        # the crouched walk on one frame fails it the same way
        cameras = self.good()
        cameras[4:7] = [camera('sneakforward2c', 1800, 14, frames=(1800, 1810))] * 3
        lines = self.run_sh(cameras)
        self.assertTrue(lines[-1].startswith('finish FAIL stance: the crouched walk with an axe drawn after a blow '
                                             '(PLAYER-READY-MOVEMENT-39): the body showed one frame of sneakforward2c'),
                        lines)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_old_way_and_an_old_engine_fail(self):
        # aw_player_stances 0, the body's own layout: no weapon stance plays
        cameras = self.good()
        cameras[1:4] = [camera(frame=f, playing=False) for f in (1761, 1764, 1768)]
        lines = self.run_sh(cameras)
        self.assertTrue(lines[-1].startswith('finish FAIL stance: the walk with an axe drawn after a blow '
                                             '(PLAYER-READY-MOVEMENT-39): the weapon stance is not playing: not now '
                                             '(aw_player_stances 0)'), lines)
        # an engine before the fix: no stance clock in its readout
        cameras = [camera()] + [camera(frame=f, clock=False) for f in (1761, 1764, 1768)] * 2
        lines = self.run_sh(cameras)
        self.assertEqual(lines[-1], 'finish FAIL stance: the walk with an axe drawn after a blow (PLAYER-READY-MOVEMENT-39): '
                                    'no Stance clock line from dbg camera: an engine without the stance clock of the fix',
                         lines)
        # an engine without dbg combat hit: its usage line, no blow
        lines = self.run_sh(self.good(), blow='Usage: dbg combat [on/off | seed N | calm]\n')
        self.assertEqual(lines[-1], 'finish FAIL stance: dbg combat hit took no blow (an engine before it; its answer: '
                                    'Usage: dbg combat [on/off | seed N | calm])', lines)
        self.assertIn('rc aw_setpov off', lines)     # the view and the stance put back first
        # the blow's recovery never played
        cameras = self.good()
        cameras[1:4] = [camera(frame=f, picks=12, hit='no') for f in (1761, 1764, 1768)]
        lines = self.run_sh(cameras)
        self.assertTrue(lines[-1].endswith('the recovery of the blow has not played: Stance clock: walkforward2c at 0.40 s '
                                           '(loop), upper body - (frame -1), legs - (0 layered), hit played no, restarts 0'),
                        lines)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_a_reading_before_the_body_is_in_the_gait_is_left_out(self):
        # SMOKE-STANCE-SAMPLE-CATCHES-BLOW-75: the v0.0.75 release delivery's smoke failed the crouched walk because its
        # first reading, a second after +forward, still showed the standing crouch (idlesneak, body frame 2697 of
        # 2679..2700, speed 0); the next two were sneakforward2c 1866 and 1872. The readings go on, and the three
        # judged start at the first that shows the body in the gait.
        idle = camera('idlesneak', 2697, 8, frames=(2679, 2700))
        sneak = [camera('sneakforward2c', f, 9, frames=(1866, 1892)) for f in (1866, 1872, 1878)]
        lines = self.run_sh(self.good()[:4] + [idle] + sneak)
        self.assertEqual(lines[-1], 'done, the third-person stance after a blow walks and crouches', lines)
        self.assertIn('log stance: sneak: the body was in a sneak group from reading 2 on; left out before it: '
                      'idlesneak frame 2697', lines)
        self.assertIn('log stance: the crouched walk with an axe drawn after a blow: sneakforward2c frames 1866 1872 1878 '
                      'of 1866..1892, picks +0, hit played yes', lines)
        # one reading for the assembled body, three for the walk, four for the crouched walk
        self.assertEqual(lines.count('rc aw_camera'), 8, lines)
        # the walk's first reading on the last frame of the blow's group, then the walk
        blow = camera('hit1', 2210, 12, frames=(2190, 2210))
        lines = self.run_sh([camera(), blow] + self.good()[1:])
        self.assertEqual(lines[-1], 'done, the third-person stance after a blow walks and crouches', lines)
        self.assertIn('log stance: walk: the body was in a walk group from reading 2 on; left out before it: '
                      'hit1 frame 2210', lines)
        self.assertIn('log stance: the walk with an axe drawn after a blow: walkforward2c frames 1761 1764 1768 of '
                      '1760..1770, picks +1, hit played yes', lines)
        # at most two readings are left out: the gait at the third reading still counts
        lines = self.run_sh(self.good()[:4] + [idle, camera('idlesneak', 2699, 8, frames=(2679, 2700))] + sneak)
        self.assertEqual(lines[-1], 'done, the third-person stance after a blow walks and crouches', lines)
        self.assertIn('log stance: sneak: the body was in a sneak group from reading 3 on; left out before it: '
                      'idlesneak frame 2697, idlesneak frame 2699', lines)
        self.assertEqual(lines.count('rc aw_camera'), 9, lines)
        # a body in the gait from the first reading: three readings, as before, nothing left out
        lines = self.run_sh(self.good())
        self.assertEqual(lines.count('rc aw_camera'), 7, lines)
        self.assertFalse([l for l in lines if 'left out before it' in l], lines)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_wait_for_the_gait_is_bounded_and_hides_no_fault(self):
        # SMOKE-STANCE-SAMPLE-CATCHES-BLOW-75: the wait ends at the third reading, and the judged readings keep the rule
        def sneak_at(frame, picks=9):
            return camera('sneakforward2c', frame, picks, frames=(1866, 1892))
        idle = camera('idlesneak', 2697, 8, frames=(2679, 2700))
        crouched = ('finish FAIL stance: the crouched walk with an axe drawn after a blow (PLAYER-READY-MOVEMENT-39): ')
        # the stance on the crouched walk but the body never in its frames within the three readings: the failure says so
        lines = self.run_sh(self.good()[:4] + [sneak_at(2697)] * 5)
        self.assertEqual(lines[-1], crouched + 'the body frames 2697 2697 2697 are not in the frames 1866..1892 of '
                         'sneakforward2c: the body did not reach that group in 3 readings about a second apart', lines)
        self.assertEqual(lines.count('rc aw_camera'), 7, lines)
        # the body never leaves the blow: the stance on the walk, the body on the blow's frames
        blow = [camera(frame=f, frames=(1760, 1770)) for f in (2205, 2208, 2210)]
        lines = self.run_sh([camera()] + blow + self.good()[1:])
        self.assertEqual(lines[-1], 'finish FAIL stance: the walk with an axe drawn after a blow (PLAYER-READY-MOVEMENT-39): '
                         'the body frames 2205 2208 2210 are not in the frames 1760..1770 of walkforward2c: the body '
                         'did not reach that group in 3 readings about a second apart', lines)
        # the walk frames never reached in any direction: the failure names the group the body stayed in
        lines = self.run_sh(self.good()[:4] + [idle] * 12)
        self.assertEqual(lines[-1], crouched + 'the group is idlesneak, not a sneak group', lines)
        self.assertEqual(len([l for l in lines if l.startswith('rc aw_aim ')]), 4, lines)
        self.assertEqual(lines.count('rc aw_camera'), 16, lines)
        # the gait first at the fourth reading is past the bound: the first three are judged as before (here, a wall)
        lines = self.run_sh(self.good()[:4] + [idle] * 3 + [sneak_at(f) for f in (1866, 1872, 1878)])
        self.assertEqual(lines[-1], 'done, the third-person stance after a blow walks and crouches', lines)
        self.assertIn('log stance: sneak: the group is idlesneak, not a sneak group (a wall ahead?): turning to yaw 180.0',
                      lines)
        # the glide after a late start still fails: one frame in the three judged readings
        lines = self.run_sh(self.good()[:4] + [idle] + [sneak_at(1866)] * 3)
        self.assertEqual(lines[-1], crouched + 'the body showed one frame of sneakforward2c (1866 1866 1866, frames '
                         '1866..1892) in three readings about a second apart: its clock did not run', lines)
        # a body that leaves the gait again after reaching it fails: every judged reading must be in it
        lines = self.run_sh(self.good()[:4] + [sneak_at(1866), sneak_at(2697), sneak_at(1878)])
        self.assertEqual(lines[-1], crouched + 'the body frames 1866 2697 1878 are not in the frames 1866..1892 of '
                         'sneakforward2c', lines)
        # a stance picked again every frame after a late start fails too
        lines = self.run_sh(self.good()[:4] + [idle] + [sneak_at(f, p) for f, p in ((1866, 100), (1872, 130), (1878, 160))])
        self.assertEqual(lines[-1], crouched + 'the stance was picked 60 times over the readings: picked again every frame',
                         lines)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_a_wall_ahead_turns_to_the_next_direction(self):
        cameras = self.good()
        cameras[1:1] = [camera('idle2c', f, 12, frames=(1700, 1710)) for f in (1701, 1704, 1707)]
        lines = self.run_sh(cameras)
        self.assertEqual(lines[-1], 'done, the third-person stance after a blow walks and crouches', lines)
        self.assertIn('rc aw_aim 180.0 0', lines)
        self.assertIn('log stance: walk: the group is idle2c, not a walk group (a wall ahead?): turning to yaw 180.0',
                      lines)
        # four walls: it fails naming the group
        lines = self.run_sh([camera()] + [camera('idle2c', f, 12, frames=(1700, 1710)) for f in (1701, 1704, 1707)] * 4)
        self.assertEqual(lines[-1], 'finish FAIL stance: the walk with an axe drawn after a blow (PLAYER-READY-MOVEMENT-39): '
                                    'the group is idle2c, not a walk group', lines)
        self.assertEqual(len([l for l in lines if l.startswith('rc aw_aim ')]), 4)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_images_before_the_assembled_body_and_the_switches(self):
        # the gate's smoke image (v0.0.54) predates the parts-assembled body: logged, nothing sent
        lines = self.run_sh(self.good(), version='0.0.54')
        self.assertEqual(lines[-2:], ['log stance: not checked: the image is v0.0.54, before the parts-assembled body '
                                      '(v0.0.59)', 'done'], lines)
        self.assertFalse([l for l in lines if l.startswith('rc ')], lines)
        # a newer image without the assembled body fails; with STANCE=report it is logged only
        off = [camera(body='Assembled body: off (unavailable in this image)')]
        lines = self.run_sh(off, version='0.0.71-dev1')
        self.assertEqual(lines[-1], 'finish FAIL stance: the third-person body is not assembled: Assembled body: off '
                                    '(unavailable in this image) (image v0.0.71-dev1)', lines)
        lines = self.run_sh(off, version='0.0.71-dev1', env='STANCE=report\n')
        self.assertIn('log stance (report only, not failing): stance: the third-person body is not assembled: Assembled '
                      'body: off (unavailable in this image) (image v0.0.71-dev1)', lines)
        self.assertEqual(lines[-1], 'done', lines)
        lines = self.run_sh(self.good(), env='STANCE=off\n')
        self.assertEqual(lines[-2:], ['log stance: off (--stance off)', 'done'], lines)
        # the body assembled at its first draws in third person: a reading before that is asked again
        lines = self.run_sh([camera(body='Assembled body: off (not drawn now)')] + self.good(), version='0.0.71-dev1')
        self.assertEqual(lines[-1], 'done, the third-person stance after a blow walks and crouches', lines)

    def test_the_route_runs_it_and_the_engine_has_the_blow(self):
        text = engine_smoke.PROBE
        guards = text[text.index('# GUARDS-BEGIN'):text.index('# GUARDS-END')]
        # on the plain route from Seyda Neen, after the Hors preset and its stops' checks, inside the SAVES=check block
        self.assertLess(guards.index('netstat_at "Seyda Neen"'), guards.index('  stance_check\nfi\n'))
        self.assertIn('${SKP:-}', text)
        source = (ROOT / 'tools' / 'engine_smoke.py').read_text(encoding='utf-8')
        self.assertIn("'-e', f'STANCE={args.stance}'", source)
        self.assertIn("default=os.environ.get('AW_SMOKE_STANCE', 'check')", source)
        # dbg combat hit: the state a damaging blow leaves (the hit recovery from now, the fight sheet below full
        # fatigue), its answer the line the smoke reads, and its own row of the debug commands (the route keeps "hit")
        combat = (ROOT / 'engine' / 'aga' / 'src' / 'aw_combat.c').read_text(encoding='latin-1')
        hit = combat[combat.index('if(!Q_strcasecmp(a,"hit")'):]
        hit = hit[:hit.index('return;\n    }') + 7]
        for want in ('you_hit_at=(float)sv.time;', 'AW_CombatPlayerFatigueLoss(', 'you_valid=1;',
                     'Combat: you take a blow (dbg combat hit, no damage)'):
            self.assertIn(want, hit)
        self.assertIn('\nPLAYTESTING|combat hit|aw_combat_cmd|[FATIGUE] for tests: you take a blow',
                      (ROOT / 'config' / 'debug-commands.txt').read_text(encoding='utf-8'))
        self.assertIn('(!strcmp(r->command,"aw_combat_cmd") && !strcmp(r->words,"combat hit"))',
                      (ROOT / 'engine' / 'aga' / 'src' / 'aw_console.c').read_text(encoding='latin-1'))
