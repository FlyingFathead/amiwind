# SPDX-License-Identifier: GPL-3.0-only
"""tools/engine_smoke.py's Live Feed and watch profile (TOOLKIT-LIVE-TEST-VIEW-73; docs/LIVE_FEED.md, the wiring the
Live Feed's own worker wrote): --live DIR puts the Live Feed's lines into the probe and mounts the folder with the
session's names into the emulator's container; --watch paces the game for a person to follow (dbg watchpace on, dbg
menudelay 300) at the emulator's own speed. Without them the probe and the container's command are as they were, byte
for byte. A dry run of the probe's live lines in a shell, with an ffmpeg test pattern for the screen, gives the step N
of M, each step's result, the place with the HUD's facing and tilt, a stall, the end and a whole picture. Fails on a
smoke tool without --live and --watch."""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import engine_smoke  # noqa: E402


def run_main(tmp, *extra, script=True):
    """engine_smoke.main with a fake docker: the docker calls made, the exit code and the run's output folder."""
    engine = Path(tmp, 'AmiWind')
    engine.write_bytes(b'x')
    roms = Path(tmp, 'roms')
    roms.mkdir(exist_ok=True)
    Path(roms, 'kickstart-3.1-a1200.rom').write_bytes(b'k')
    sc = Path(tmp, 'walk.txt')
    sc.write_text('# a session\ncmd dbg pos\nwait 1\n', encoding='utf-8')
    out = Path(tmp, 'out', 'run-a')
    sha = engine_smoke.sha256(engine)
    calls = []

    def fake(*args, **kw):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, 'ide-cylinders=ok\nworld=w-world-01.hdf\nreadback=%s\n' % sha, '')
    argv = ['--engine', str(engine), '--volume', 'v', '--image-dir', 'builds/2026_12_18_v0.0.75-dev3_full',
            '--scratch', 'workspaces/s', '--roms', str(roms), '--out', str(out)] + (['--script', str(sc)] if script else [])
    with unittest.mock.patch.object(engine_smoke, 'docker', side_effect=fake), \
            contextlib.redirect_stdout(io.StringIO()):
        code = engine_smoke.main(argv + list(extra))
    return calls, code, out


def run_call(calls):
    return next(c for c in calls if '/out/probe.sh' in c)


class ProbeText(unittest.TestCase):
    def test_the_live_lines_only_with_live(self):
        self.assertEqual(engine_smoke.probe_text(), engine_smoke.PROBE)   # without it: as it was, byte for byte
        for word in ('live_feed.py', 'LIVE_ID', 'watch_keep', 'dbg watchpace'):
            self.assertNotIn(word, engine_smoke.PROBE)
        text = engine_smoke.probe_text(live=True)
        for part in (engine_smoke.LIVE_HEAD, engine_smoke.LIVE_STEP, engine_smoke.LIVE_RESULT,
                     engine_smoke.LIVE_STALLED, engine_smoke.LIVE_FINISH, engine_smoke.LIVE_SCRIPT_WAIT):
            self.assertEqual(text.count(part), 1)
        self.assertNotIn('watch_keep', text)
        # a library script (one step that can run for an hour) says where it is every 10 s while it runs
        run = text[text.index('script_run(){'):]
        self.assertIn('    [ -n "$md" ] && break\n' + engine_smoke.LIVE_SCRIPT_WAIT, run[:run.index('\n# MACRO-STEPS-END')])
        # each where WIRING.md puts it: the start after win(), the step first in the loop, the result after the step's
        # own check, the stall after its log line, the end's picture and verdict before the emulator is ended
        self.assertLess(text.index('win(){'), text.index('live start --macro'))
        self.assertLess(text.index('live start --macro'), text.index('st(){'))
        loop = text.index('while IFS= read -r line <&3')
        self.assertLess(loop, text.index('live update --n $LIVE_N'))
        self.assertLess(text.index('live update --n $LIVE_N'), text.index('    case "$line" in', loop))
        self.assertLess(text.index('alive || finish "FAIL emulator exited after script step: $line"'),
                        text.index('live update --result'))
        stall = text[text.index('stall(){'):]
        self.assertLess(stall.index('log "$S"'), stall.index('live stalled --text "$S"'))
        self.assertLess(stall.index('live stalled --text "$S"'), stall.index('case "$S" in'))
        finish = text[text.index('finish(){'):]
        for part in ('live frame --file $R/shots/final.png', 'live finish --state passed', 'kill $LGP'):
            self.assertLess(finish.index('alive && shot final'), finish.index(part))
            self.assertLess(finish.index(part), finish.index('kill $FP'))
        # the place: the server's map id, and the HUD's facing and tilt from the state file's angles
        self.assertIn('--map "$(st server)" --local "$(st local)"', text)
        self.assertIn('$(live_view "${1:-}" "${2:-}")', text)

    def test_the_watch_lines_only_with_watch(self):
        text = engine_smoke.probe_text(watch=True)
        for part in (engine_smoke.WATCH_HEAD, engine_smoke.WATCH_SCRIPT_TIMEOUT):
            self.assertEqual(text.count(part), 1)
        self.assertNotIn('LIVE_ID', text)
        self.assertIn('rc "dbg watchpace on"; rc "dbg menudelay ${MENUDELAY:-300}"', text)
        # at the session start, after every step and while a library script runs (its loads set them off)
        self.assertLess(text.index('if [ -s $R/script.txt ]; then\n  watch_keep'), text.index('while IFS= read -r line <&3'))
        self.assertIn('alive || finish "FAIL emulator exited after script step: $line"\n    watch_keep\n', text)
        run = text[text.index('script_run(){'):]
        run = run[:run.index('\n# MACRO-STEPS-END')]
        self.assertIn('    [ -n "$md" ] && break\n    watch_keep\n', run)
        self.assertLess(run.index('mto=$((mto*3))'), run.index('rc "dbgscript run $mn$mco"'))
        # both: the step's live result is read before the watch may log a line of its own
        both = engine_smoke.probe_text(live=True, watch=True)
        loop = both.index('while IFS= read -r line <&3 || [ -n "$line" ]; do')
        self.assertLess(both.index('live update --result', loop), both.index('    watch_keep\n', loop))
        self.assertEqual(engine_smoke.probe_text(watch=True, live=True), both)

    @unittest.skipUnless(shutil.which('sh'), 'a POSIX shell is required')
    def test_the_probes_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            for live, watch in ((True, False), (False, True), (True, True)):
                probe = Path(tmp, 'probe.sh')
                probe.write_text(engine_smoke.probe_text(live=live, watch=watch), encoding='utf-8', newline='\n')
                result = subprocess.run(['sh', '-n', str(probe)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_state_file_says_the_pace(self):
        remote = (ROOT / 'engine' / 'aga' / 'src' / 'aw_remote.c').read_text(encoding='latin-1')
        self.assertIn('fprintf(f,"pace %d %d\\n",aw_remote_watch,AW_MenuDelayMs());', remote)
        self.assertIn('aw_remote_watch=wp.on;',
                      (ROOT / 'engine' / 'aga' / 'src' / 'aw_watchpace.c').read_text(encoding='latin-1'))


class DockerCommand(unittest.TestCase):
    def test_the_mount_and_the_names_only_with_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            calls, code, out = run_main(tmp)
            plain = run_call(calls)
            self.assertEqual((out / 'probe.sh').read_text(encoding='utf-8'), engine_smoke.PROBE)
            self.assertFalse((out / 'live_feed.py').exists())
            joined = ' '.join(plain)
            for word in ('/live', 'LIVE_', 'WATCH=', 'MENUDELAY=', 'WARP='):
                self.assertNotIn(word, joined)
            live = Path(tmp, 'live')
            live.mkdir()
            calls, code, out = run_main(tmp, '--live', str(live), '--live-who', 'chain75')
            run = list(run_call(calls))
            self.assertEqual((out / 'probe.sh').read_text(encoding='utf-8'), engine_smoke.probe_text(live=True))
            self.assertEqual((out / 'live_feed.py').read_bytes(), (ROOT / 'tools' / 'live_feed.py').read_bytes())
        mount = run.index('%s:/live' % live.resolve())
        self.assertEqual(run[mount - 1], '-v')
        envs = [run[i + 1] for i, a in enumerate(run) if a == '-e']
        for env in ('LIVE_ID=run-a', 'LIVE_MACRO=walk.txt', 'LIVE_WHO=chain75', 'LIVE_VERSION=v0.0.75-dev3',
                    'LIVE_EVERY=2', 'LIVE_STALL=300'):
            self.assertIn(env, envs)
        # nothing else of the command changed
        extra = [mount - 1, mount] + [i for i, a in enumerate(run) if a == '-e' and run[i + 1].startswith('LIVE_')]
        extra += [i + 1 for i in extra if run[i] == '-e']
        self.assertEqual([a for i, a in enumerate(run) if i not in extra], list(plain))

    def test_the_watch_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            calls, code, out = run_main(tmp, '--watch')
            run = list(run_call(calls))
            self.assertEqual((out / 'probe.sh').read_text(encoding='utf-8'), engine_smoke.probe_text(watch=True))
        envs = [run[i + 1] for i, a in enumerate(run) if a == '-e']
        for env in ('WATCH=1', 'MENUDELAY=300', 'WARP=0'):   # the emulator at its own speed: never warp
            self.assertIn(env, envs)
        self.assertFalse([e for e in envs if e.startswith('LIVE_')])
        with tempfile.TemporaryDirectory() as tmp:
            live = Path(tmp, 'live')
            live.mkdir()
            calls, code, out = run_main(tmp, '--watch', '--live', str(live), '--watch-menudelay', '250')
            run = list(run_call(calls))
            self.assertEqual((out / 'probe.sh').read_text(encoding='utf-8'),
                             engine_smoke.probe_text(live=True, watch=True))
        envs = [run[i + 1] for i, a in enumerate(run) if a == '-e']
        self.assertIn('MENUDELAY=250', envs)
        self.assertIn('LIVE_ID=run-a', envs)
        # refused before any container: no script, a bad live folder, a bad delay, a bad session id
        for extra, script in ((('--watch',), False), (('--live', '/nonexistent/live'), True),
                              (('--watch', '--watch-menudelay', '20000'), True),
                              (('--live', '.', '--live-every', '0'), True)):
            with tempfile.TemporaryDirectory() as tmp:
                calls, code, out = run_main(tmp, *extra, script=script)
            self.assertEqual(code, 2, extra)
            self.assertEqual(calls, [], extra)

    def test_the_session_id_and_version(self):
        self.assertEqual(engine_smoke.live_id(Path('/o/run-a')), 'run-a')
        self.assertEqual(engine_smoke.live_id(Path('/o/run-a/retry')), 'run-a-retry')   # a stall retry: its own session
        self.assertEqual(engine_smoke.live_id(Path('/o/x'), 'msq full'), 'msq-full')
        self.assertEqual(engine_smoke.image_version('builds/2026_12_18_v0.0.75-dev3_full-v0.0.75-dev3_27b0c97'),
                         'v0.0.75-dev3')
        self.assertEqual(engine_smoke.image_version('build/image'), '')


@unittest.skipUnless(shutil.which('sh') and shutil.which('ffmpeg') and shutil.which('awk'),
                     'a POSIX shell, awk and ffmpeg are required')
class DryRun(unittest.TestCase):
    """The probe's own live lines (LIVE_HEAD, LIVE_STEP, LIVE_RESULT, LIVE_STALLED, LIVE_FINISH) in a shell, as WIRING.md
    2b's dry run: the live folder a temporary one, the screen an ffmpeg test pattern, the state file fixed values (the
    engine's angles: pitch -5, yaw 90), each step's work a log line."""

    def test_step_n_of_m_the_place_a_stall_the_end_and_a_whole_picture(self):
        with tempfile.TemporaryDirectory() as tmp:
            r, live = Path(tmp, 'out'), Path(tmp, 'live')
            (r / 'logs').mkdir(parents=True)
            (r / 'shots').mkdir()
            live.mkdir()
            shutil.copyfile(ROOT / 'tools' / 'live_feed.py', r / 'live_feed.py')
            # a comment, an emu line, an awdbg line with its two lines (not steps), and 4 steps
            (r / 'script.txt').write_text('# the dry run\nemu deterministic=1\nawdbg walk 2\nwaitfor line x\nsleep 1\n'
                                          'cmd dbg pos\nwait 1\nshot one\n', encoding='utf-8')
            sh = '\n'.join([
                'R=%s; N=99' % r,
                'log(){ echo "$(date -u +%T) $*" >> $R/logs/steps.log; }',
                'alive(){ return 0; }',
                'st(){ case "$1" in angles) echo "-5.0 90.0";; server) echo seyda;; local) echo "10 20 30";;'
                ' global) echo "-11264 -71680 228";; *) echo;; esac; }',
                'shot(){ ffmpeg -loglevel error -y -f lavfi -i testsrc=size=320x240 -frames:v 1 $R/shots/$1.png; }',
                engine_smoke.LIVE_HEAD,
                'awdbg_file(){ i=0; while [ $i -lt "$2" ] && IFS= read -r al <&3; do i=$((i+1)); done; log "awdbg $1"; }',
                'while IFS= read -r line <&3 || [ -n "$line" ]; do',
                engine_smoke.LIVE_STEP.rstrip('\n'),
                '    case "$line" in',
                '    cmd\\ *) log "cmd ${line#cmd }";;',
                '    wait\\ *) sleep 1; log "waited ${line#wait } s";;',
                '    shot\\ *) shot "${line#shot }"; log "shot ${line#shot } at local $(st local)";;',
                '    awdbg\\ *) set -- ${line#awdbg }; awdbg_file "$@";;',
                '    esac',
                '    alive || finish "FAIL emulator exited after script step: $line"',
                engine_smoke.LIVE_RESULT.rstrip('\n'),
                'done 3< $R/script.txt',
                'cp "$LIVE_DIR/$LIVE_ID/status.json" $R/steps.json',
                'S="STALL test: the game stopped answering"; log "$S"',
                engine_smoke.LIVE_STALLED.rstrip('\n'),
                'cp "$LIVE_DIR/$LIVE_ID/status.json" $R/stalled.json',
                'w=0; while [ ! -s "$LIVE_DIR/$LIVE_ID/frame.jpg" ] && [ $w -lt 40 ]; do sleep 0.25; w=$((w+1)); done',
                'cp "$LIVE_DIR/$LIVE_ID/frame.jpg" $R/grabbed.jpg 2>/dev/null',
                'set -- "PASS every step done"',
                'shot final',
                engine_smoke.LIVE_FINISH.rstrip('\n'),
                'wait',
            ]) + '\n'
            (r / 'dry.sh').write_text(sh, encoding='utf-8', newline='\n')
            env = dict(os.environ, LIVE_ID='dry-1', LIVE_DIR=str(live), LIVE_MACRO='dry', LIVE_WHO='test',
                       LIVE_EVERY='0.5', LIVE_STALL='300', LIVE_VERSION='v0.0.75-dev3',
                       LIVE_TESTSRC='testsrc=size=320x240:rate=2')
            started = time.time()
            done = subprocess.run(['sh', str(r / 'dry.sh')], env=env, capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0, done.stderr)
            errors = (r / 'logs' / 'live-errors.txt').read_text(encoding='utf-8') \
                if (r / 'logs' / 'live-errors.txt').exists() else ''
            self.assertEqual(errors, '')
            steps = json.loads((r / 'steps.json').read_text(encoding='utf-8'))
            stalled = json.loads((r / 'stalled.json').read_text(encoding='utf-8'))
            end = json.loads((live / 'dry-1' / 'status.json').read_text(encoding='utf-8'))
            grabbed = (r / 'grabbed.jpg').read_bytes()
            final = (live / 'dry-1' / 'frame.png').read_bytes()
        self.assertLess(time.time() - started, 120)
        # step N of M: the awdbg line is one step, its own lines none
        self.assertEqual(steps['step'], {'n': 4, 'of': 4, 'text': 'shot one'})
        self.assertEqual(steps['state'], 'running')
        self.assertIn('shot one at local 10 20 30', steps['result'])
        self.assertEqual(steps['macro'], 'dry')
        self.assertEqual(steps['version'], 'v0.0.75-dev3')
        # the place: the map id, local and global, and the HUD's facing and tilt (engine yaw 90 is north: 0; pitch -5)
        where = steps['where']
        self.assertEqual(where['map'], 'seyda')
        self.assertEqual(where['facing'], 0)
        self.assertEqual(where['tilt'], -5)
        self.assertIn('10', json.dumps(where['local']))
        self.assertEqual(stalled['state'], 'stalled')
        self.assertIn('STALL test', stalled['result'])
        self.assertEqual(end['state'], 'passed')
        self.assertIn('PASS every step done', json.dumps(end))
        self.assertTrue(grabbed.startswith(b'\xff\xd8') and grabbed.endswith(b'\xff\xd9'))   # a whole JPEG
        self.assertTrue(final.startswith(b'\x89PNG'))
        # the stall report and the end named this run (its id and start time, as its start printed them)
        self.assertEqual((end['run'], end['started']), (steps['run'], steps['started']))

    def test_a_start_that_is_not_written_sends_nothing_more(self):
        """The stall report and the end name the run by what its start printed, and each live_feed.py call binds to the
        run the folder holds when it first reads it: so a session whose start was not written (here its session folder
        cannot be made; the same when it cannot be locked) sends nothing more: no step, no stall, no picture, no end,
        no capture loop. The run itself goes on (exit 0) and says it once in logs/live-errors.txt."""
        with tempfile.TemporaryDirectory() as tmp:
            r, live = Path(tmp, 'out'), Path(tmp, 'live')
            (r / 'logs').mkdir(parents=True)
            (r / 'shots').mkdir()
            live.mkdir()
            (live / 'dry-1').write_bytes(b'not a folder')         # the session's folder cannot be made
            shutil.copyfile(ROOT / 'tools' / 'live_feed.py', r / 'live_feed.py')
            (r / 'script.txt').write_text('cmd dbg pos\nwait 1\n', encoding='utf-8')
            sh = '\n'.join([
                'R=%s; N=99' % r,
                'log(){ echo "$(date -u +%T) $*" >> $R/logs/steps.log; }',
                'st(){ case "$1" in angles) echo "-5.0 90.0";; *) echo;; esac; }',
                engine_smoke.LIVE_HEAD,
                'line="cmd dbg pos"',
                engine_smoke.LIVE_STEP.rstrip('\n'),
                'LIVE_N=1',
                engine_smoke.LIVE_RESULT.rstrip('\n'),
                'S="STALL test"',
                engine_smoke.LIVE_STALLED.rstrip('\n'),
                'ffmpeg -loglevel error -y -f lavfi -i testsrc=size=64x48 -frames:v 1 $R/shots/final.png',
                'set -- "PASS every step done"',
                engine_smoke.LIVE_FINISH.rstrip('\n'),
                'echo "LIVE_ID=[$LIVE_ID] LGP=[$LGP] LIVE_EXPECT=[$LIVE_EXPECT]"',
            ]) + '\n'
            (r / 'dry.sh').write_text(sh, encoding='utf-8', newline='\n')
            env = dict(os.environ, LIVE_ID='dry-1', LIVE_DIR=str(live), LIVE_MACRO='dry', LIVE_WHO='test',
                       LIVE_EVERY='0.5', LIVE_STALL='300', LIVE_TESTSRC='testsrc=size=320x240:rate=2', REMOTE='0')
            done = subprocess.run(['sh', str(r / 'dry.sh')], env=env, capture_output=True, text=True, timeout=120)
            errors = (r / 'logs' / 'live-errors.txt').read_text(encoding='utf-8')
            left = sorted(p.name for p in live.iterdir())
            folder = (live / 'dry-1').read_bytes()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('LIVE_ID=[] LGP=[] LIVE_EXPECT=[]', done.stdout)     # no later call, no capture loop
        self.assertIn('the start was not written: this run sends nothing more to it', errors)
        self.assertEqual(errors.count('live_feed:'), 1, errors)           # the start's line alone: nothing later ran
        self.assertEqual((left, folder), (['dry-1'], b'not a folder'))

    def test_the_hud_s_facing_from_the_engine_s_yaw(self):
        """aw_hud.c compass_heading: anglemod(90 - yaw + 360), 0 north and clockwise; the tilt is the pitch (P:)."""
        cases = {('0', '90'): '--facing 0 --tilt 0', ('0', '0'): '--facing 90 --tilt 0',
                 ('0', '-90'): '--facing 180 --tilt 0', ('12.7', '180'): '--facing 270 --tilt 12',
                 ('-30.2', '45'): '--facing 45 --tilt -30', ('0', '359.5'): '--facing 90 --tilt 0'}
        head = engine_smoke.LIVE_HEAD
        view = head[head.index('live_view(){'):head.index('# one still of the screen')]
        for (p, y), want in cases.items():
            got = subprocess.run(['sh', '-c', view + '\nlive_view "%s" "%s"' % (p, y)], capture_output=True,
                                 text=True).stdout.strip()
            self.assertEqual(got, want, (p, y))
        got = subprocess.run(['sh', '-c', view + '\nlive_view "" ""'], capture_output=True, text=True).stdout
        self.assertEqual(got, '')


if __name__ == '__main__':
    unittest.main()
