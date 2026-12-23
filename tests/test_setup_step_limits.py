"""The dependency setup fails fast (CI-TOOLS-FROM-NOTHING-BOOTSTRAP-HANG-75): each setup command runs within a time
limit by its kind and is stopped, with everything it started, and named when it runs over; a run without a terminal
asks nothing; each phase is printed as it starts and written to the status file; the restart into the builder's own
Python happens once."""
import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import build
import setup_build
from mwad.progress import command_title, setup_step
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/ (env_guard) when run as a file
import env_guard  # noqa: E402

PY = sys.executable
SLEEP = [PY, '-c', 'import time; time.sleep(20)']


def state(pid):
    """The one-letter state of process PID ('' when it is gone)."""
    try:
        return Path('/proc', str(pid), 'stat').read_text().rpartition(')')[2].split()[0]
    except OSError:
        return ''


@env_guard.isolated
class StepLimitTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='amiwind-setup-limits-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def quiet(self):
        return contextlib.redirect_stdout(io.StringIO())

    def test_every_kind_of_setup_command_has_its_own_limit_and_the_cap_lowers_it(self):
        kinds = {command_title(c) for c in (
            ['sudo', 'apt-get', 'update'], ['apt-get', 'install', '-y', 'ffmpeg'], ['/usr/bin/python3', '-m', 'venv', 'v'],
            ['v/bin/python', '-m', 'pip', 'install', 'numpy'], [PY, 'tools/fetch_toolchain.py', '--out', 'sdk'],
            [PY, 'tools/fetch_native.py', 'ericw', '--out', 'e'], [PY, 'tools/fetch_native.py', 'qcc', '--out', 'q'])}
        self.assertEqual(kinds, set(setup_build.STEP_LIMITS))
        venv = ['/usr/bin/python3', '-m', 'venv', 'v']
        self.assertEqual(setup_build.step_limit(venv, {}), setup_build.STEP_LIMITS['Create isolated Python environment'])
        self.assertEqual(setup_build.step_limit(venv, {'AMIWIND_SETUP_STEP_LIMIT': '120'}), 120)
        self.assertEqual(setup_build.step_limit(venv, {'AMIWIND_SETUP_STEP_LIMIT': '99999'}),
                         setup_build.STEP_LIMITS['Create isolated Python environment'])     # lowers, never raises
        for bad in ('0', '-5', 'soon'):
            with self.assertRaisesRegex(ValueError, 'AMIWIND_SETUP_STEP_LIMIT'):
                setup_build.step_limit(venv, {'AMIWIND_SETUP_STEP_LIMIT': bad})
        self.assertLessEqual(max(setup_build.STEP_LIMITS.values()), 3600)

    def test_a_stalled_setup_command_is_stopped_and_named_within_its_limit(self):
        began = time.monotonic()
        with self.quiet() as out, self.assertRaises(setup_build.StepTimeout) as caught:
            setup_build.run_step(SLEEP, 3, 5, environ={'AMIWIND_SETUP_STEP_LIMIT': '1'})
        self.assertLess(time.monotonic() - began, 15)
        self.assertIn('Setup [3/5]: Run setup command', str(caught.exception))
        self.assertIn('time limit of 1 s', str(caught.exception))
        self.assertIn('time.sleep(20)', str(caught.exception))          # the command itself is named
        self.assertIn('Time limit: 1 s', out.getvalue())

    @unittest.skipUnless(sys.platform.startswith('linux'), 'reads /proc')
    def test_what_a_stalled_command_started_is_stopped_too(self):
        pidfile = self.root / 'child.pid'
        command = [PY, '-c', 'import subprocess, sys, time\n'
                   'p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])\n'
                   'open(sys.argv[1], "w").write(str(p.pid))\n'
                   'time.sleep(60)\n', str(pidfile)]
        with self.quiet(), self.assertRaises(setup_build.StepTimeout):
            setup_build.run_step(command, 1, 1, environ={'AMIWIND_SETUP_STEP_LIMIT': '2'})
        child = int(pidfile.read_text())
        for _ in range(50):
            if state(child) in ('', 'Z', 'X'):
                break
            time.sleep(0.1)
        self.assertIn(state(child), ('', 'Z', 'X'), 'the stalled command\'s own child still runs')

    @unittest.skipUnless(os.name == 'posix', 'replaces file descriptor 0')
    def test_without_a_terminal_a_question_reads_an_end_of_input_instead_of_waiting(self):
        # the build's own input is a pipe nobody writes to (as a runner's may be): the command must not wait on it
        read, write = os.pipe()
        saved = os.dup(0)
        os.dup2(read, 0)
        began = time.monotonic()
        try:
            with self.quiet(), self.assertRaises(subprocess.CalledProcessError) as caught:
                setup_build.run_step([PY, '-c', 'import sys\ntry:\n    input()\nexcept EOFError:\n    sys.exit(3)\n'],
                                     1, 1, interactive=False, environ={'AMIWIND_SETUP_STEP_LIMIT': '30'})
        finally:
            os.dup2(saved, 0)
            for fd in (saved, read, write):
                os.close(fd)
        self.assertEqual(caught.exception.returncode, 3)       # the question met an end of input
        self.assertLess(time.monotonic() - began, 20)

    def test_apt_without_a_terminal_keeps_its_still_running_lines(self):
        with self.quiet() as out, patch('mwad.progress.threading.Thread') as thread:
            with setup_step(['sudo', 'apt-get', 'update'], 1, 4, prompts=False):
                pass
        thread.assert_called()
        self.assertNotIn('may ask for input', out.getvalue())
        with self.quiet() as out, patch('mwad.progress.threading.Thread') as thread:
            setup_build.run_step([PY, '-c', 'pass', 'apt-get', 'update'], 1, 4, interactive=False, environ={})
        thread.assert_called()
        self.assertNotIn('may ask for input', out.getvalue())

    def test_each_phase_is_printed_and_written_to_the_status_file(self):
        status = self.root / 'status.txt'
        environ = {'AMIWIND_SETUP_STATUS': str(status)}
        with self.quiet() as out:
            setup_build.run_step([PY, '-c', 'pass'], 2, 3, environ=environ)
        lines = status.read_text(encoding='utf-8').splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn('Setup [2/3]: Run setup command (time limit %d s)' % setup_build.DEFAULT_STEP_LIMIT, lines[0])
        self.assertIn('Setup [2/3]: Run setup command: done in', lines[1])
        self.assertIn('Setup phase: Setup [2/3]', out.getvalue())
        with self.quiet(), self.assertRaises(setup_build.StepTimeout):
            setup_build.run_step(SLEEP, 3, 3, environ=dict(environ, AMIWIND_SETUP_STEP_LIMIT='1'))
        self.assertIn('ran over its time limit of 1 s and was stopped',
                      status.read_text(encoding='utf-8').splitlines()[-1])

    def test_the_restart_after_the_setup_is_marked_and_happens_once(self):
        venv = self.root / 'venv'
        (venv / 'bin').mkdir(parents=True)
        (venv / 'pyvenv.cfg').write_text('fixture')
        (venv / 'bin/python').write_text('fixture')
        args = build.parser().parse_args(['--autoinstall', '--install-dependencies', '--yes',
                                          '--tools-dir', str(self.root)])
        with patch.object(setup_build, 'venv_python', return_value=venv / 'bin/python'), \
                patch.dict(os.environ, {}, clear=True), patch.object(setup_build.os, 'execve') as restart, \
                self.quiet():
            setup_build.use_environment(args, ['--yes'], force=True, restarted=True)
        self.assertEqual(restart.call_args.args[2][setup_build.RESTARTED_VARIABLE], str(venv.resolve()))
        # in the restarted build the packages still do not import: stop, naming them, instead of installing again
        pip = [str(venv / 'bin/python'), '-m', 'pip', 'install', 'numpy==2.5.3']
        with patch.object(setup_build, 'proposal', return_value=([pip], ['numpy'], [])), \
                patch.object(setup_build, 'run_step') as run, patch.object(setup_build, 'use_environment') as again, \
                patch.dict(os.environ, {setup_build.RESTARTED_VARIABLE: str(venv.resolve())}), self.quiet(), \
                self.assertRaisesRegex(RuntimeError, 'numpy still do not import'):
            setup_build.setup(args, ['--yes'])
        run.assert_not_called()
        again.assert_not_called()
        # the first setup restarts the build, marked as that restart
        with patch.object(setup_build, 'proposal', return_value=([pip], ['numpy'], [])), \
                patch.object(setup_build, 'run_step') as run, patch.object(setup_build, 'use_environment') as again, \
                patch.dict(os.environ, {}), self.quiet(), \
                self.assertRaisesRegex(RuntimeError, 'could not be activated'):
            os.environ.pop(setup_build.RESTARTED_VARIABLE, None)
            setup_build.setup(args, ['--yes'])
        run.assert_called_once()
        self.assertEqual(again.call_args.kwargs, {'force': True, 'restarted': True})

    def test_the_bootstrap_command_stops_in_seconds_naming_the_stalled_step(self):
        """The CI command itself, build.py --autoinstall --install-dependencies --yes, with one setup step that never
        finishes: it stops within the step's limit, naming the step (before, it waited for as long as the step did)."""
        tools = self.root / 'tools'
        with patch.object(setup_build, 'proposal', return_value=([SLEEP], [], [])), \
                patch.dict(os.environ, {'AMIWIND_SETUP_STEP_LIMIT': '2',
                                        'AMIWIND_SETUP_STATUS': str(self.root / 'status.txt')}), \
                patch('sys.stdin', io.StringIO()), \
                self.quiet(), contextlib.redirect_stderr(io.StringIO()) as err:
            began = time.monotonic()
            try:
                result = build.main(['--autoinstall', '--install-dependencies', '--yes', '--tools-dir', str(tools)])
            except SystemExit as stop:
                result = stop.code
            seconds = time.monotonic() - began
        self.assertEqual(result, 1)
        self.assertLess(seconds, 15)
        self.assertIn('Setup [1/1]: Run setup command did not finish within its time limit of 2 s', err.getvalue())
        phases = (self.root / 'status.txt').read_text(encoding='utf-8')
        self.assertIn('the start-up checks of tools/build.py', phases)
        self.assertIn('the dependency check of', phases)
        self.assertIn('ran over its time limit of 2 s', phases.splitlines()[-1])


if __name__ == '__main__':
    unittest.main()
