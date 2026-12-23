"""One confirmed setup proposal, followed by the original build invocation.

Fail fast (CI-TOOLS-FROM-NOTHING-BOOTSTRAP-HANG-75): every setup command runs with a time limit by its kind
(STEP_LIMITS, lowered by AMIWIND_SETUP_STEP_LIMIT) and is stopped and named when it runs over; a run without a terminal
gives every command an empty input, so no question can wait for an answer; each phase is printed as it starts and,
when AMIWIND_SETUP_STATUS names a file, written there too (the hosted CI prints that file when a step fails or is
cancelled); the restart into the builder's own Python happens once, never in a loop."""
import importlib.util
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import time

from mwad.paths import ensure_external, inside
from mwad.progress import command_title, section, setup_step
import build_versions
from build_dependencies import PACKAGES
from build_host import venv_python
from fetch_toolchain import SPEC
from fetch_native import ERICW, QCC_COMMIT, QCC_URL
from install_dependencies import HOST_PACKAGES, PYTHON_PACKAGES, missing_packages, supported_host

ROOT = Path(__file__).resolve().parents[1]

# The time limit of each setup command by its kind (mwad.progress.command_title), in seconds. The whole setup takes
# about a minute on a hosted runner; the limits leave a slow home connection room (the SDK is 63 MB, the Python
# packages and the system packages a few hundred) and still stop a stalled command with its name instead of waiting
# for ever. AMIWIND_SETUP_STEP_LIMIT=SECONDS lowers every one of them (the hosted CI sets 300).
STEP_LIMITS = {
    'Refresh APT package lists': 900,
    'Install missing system packages': 3600,
    'Create isolated Python environment': 300,
    'Install Python dependencies into the isolated environment': 2700,
    'Download and verify Amiga SDK': 2700,
    'Download and verify ericw map tools': 1200,
    'Download, build and test reference QuakeC compiler': 600,
}
DEFAULT_STEP_LIMIT = 1800
LIMIT_VARIABLE = 'AMIWIND_SETUP_STEP_LIMIT'
STATUS_VARIABLE = 'AMIWIND_SETUP_STATUS'
# set for the builder's own Python when the setup restarts the build in it after installing its packages: a package
# that still does not import there stops the setup instead of another install and another restart
RESTARTED_VARIABLE = 'AMIWIND_SETUP_RESTARTED'
STOP_GRACE = 10     # seconds between the polite stop of an overdue command and the forced one


class StepTimeout(RuntimeError):
    """A setup command ran past its time limit and was stopped."""


def step_limit(command, environ=None):
    """The time limit in seconds of setup COMMAND: its kind's (STEP_LIMITS), lowered by AMIWIND_SETUP_STEP_LIMIT."""
    environ = os.environ if environ is None else environ
    limit = STEP_LIMITS.get(command_title(command), DEFAULT_STEP_LIMIT)
    cap = (environ.get(LIMIT_VARIABLE) or '').strip()
    if cap:
        try:
            value = float(cap)
        except ValueError:
            value = 0
        if not value > 0:
            raise ValueError('%s must be a number of seconds above 0, not %r' % (LIMIT_VARIABLE, cap))
        limit = min(limit, value)
    return limit


def phase(text, environ=None):
    """Print one phase of the setup as it starts, and write it as the last line of the file AMIWIND_SETUP_STATUS
    names (when set): the line a stopped or cancelled run shows last."""
    environ = os.environ if environ is None else environ
    line = 'Setup phase: %s' % text
    print(line, flush=True)
    status = (environ.get(STATUS_VARIABLE) or '').strip()
    if status:
        try:
            with open(status, 'a', encoding='utf-8', newline='\n') as stream:
                stream.write('%s pid %d: %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime()), os.getpid(),
                                                  text))
        except OSError as error:
            print('Setup phase: the status file %s could not be written (%s)' % (status, error), flush=True)


def _children(pid):
    """The pids whose parent is PID, read from /proc (Linux, the only host of the automatic setup); [] elsewhere."""
    found = []
    try:
        names = os.listdir('/proc')
    except OSError:
        return found
    for name in names:
        if not name.isdigit():
            continue
        try:
            text = Path('/proc', name, 'stat').read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        fields = text.rpartition(')')[2].split()     # pid (comm) state ppid ...: comm may hold spaces
        if len(fields) > 1 and fields[1].isdigit() and int(fields[1]) == pid:
            found.append(int(name))
    return found


def descendants(pid):
    """Every process below PID, parents before their children."""
    out, todo = [], [pid]
    while todo:
        for child in _children(todo.pop(0)):
            if child not in out:
                out.append(child)
                todo.append(child)
    return out


def _signal(pids, number):
    for pid in pids:
        try:
            os.kill(pid, number)
        except (ProcessLookupError, PermissionError):
            pass                    # gone, or another user's (sudo passes the stop on to its command)


def stop_tree(process, grace=STOP_GRACE):
    """Stop PROCESS and every process below it: a polite stop first (the deepest first), then, after GRACE seconds,
    the forced one for whatever is left."""
    tree = descendants(process.pid)
    _signal(list(reversed(tree)) + [process.pid], signal.SIGTERM)
    try:
        process.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        pass
    left = [pid for pid in tree if Path('/proc', str(pid)).exists()]
    if process.poll() is None:      # never a pid already collected: it may belong to another process by now
        left.append(process.pid)
    _signal(left, getattr(signal, 'SIGKILL', signal.SIGTERM))
    try:
        process.wait(timeout=grace)
    except subprocess.TimeoutExpired:
        pass


def run_step(command, number, total, interactive=False, environ=None):
    """Run one setup COMMAND (step NUMBER of TOTAL) within its time limit (step_limit). Without a terminal
    (INTERACTIVE false) its input is empty, so a question it asks reads an end of input instead of waiting for ever.
    Raises subprocess.CalledProcessError on a failure and StepTimeout, naming the step, when it runs over."""
    limit = step_limit(command, environ)
    title = 'Setup [%d/%d]: %s' % (number, total, command_title(command))
    phase('%s (time limit %.0f s): %s' % (title, limit, shlex.join(command)), environ)
    began = time.monotonic()
    asks = interactive and ('sudo' in command or 'apt-get' in command)
    with setup_step(command, number, total, prompts=asks, limit=limit):
        process = subprocess.Popen(command, stdin=None if interactive else subprocess.DEVNULL)
        try:
            code = process.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            stop_tree(process)
            phase('%s ran over its time limit of %.0f s and was stopped' % (title, limit), environ)
            raise StepTimeout('%s did not finish within its time limit of %.0f s and was stopped (%s; the limits: '
                              'tools/setup_build.py STEP_LIMITS, %s): %s'
                              % (title, limit, 'its last output is above', LIMIT_VARIABLE, shlex.join(command))) from None
        except BaseException:
            stop_tree(process)       # an interrupted setup leaves no command running behind it
            raise
    phase('%s: %s in %.1f s' % (title, 'done' if code == 0 else 'failed (exit %d)' % code,
                                time.monotonic() - began), environ)
    if code:
        raise subprocess.CalledProcessError(code, command)


def use_environment(args, argv, force=False, restarted=False):
    """Use a previously created environment without shell activation. RESTARTED: the setup has just installed the
    Python packages into it (setup), so the build restarted in it must find them (RESTARTED_VARIABLE)."""
    venv = ensure_external(args.tools_dir / 'venv', 'Python environment')
    python = venv_python(venv)
    here = '%s (Python %s)' % (sys.executable, '.'.join(str(part) for part in sys.version_info[:3]))
    if not (venv/'pyvenv.cfg').is_file() or not python.is_file():
        # never silent: a build on the system Python without the tools' packages was a tester's PyFFI stop
        # (BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75)
        print(f'No builder Python environment at {venv}: running on {here}; '
              '--tools-dir names another tools folder', flush=True)
        return
    if os.environ.get('AMIWIND_PYTHON') and not force:
        print(f'AMIWIND_PYTHON is set: running on {here}, not the builder environment {venv}', flush=True)
        return
    # Keep the venv path, not the interpreter symlink target, for exec.
    os.environ['PATH'] = str(python.parent) + os.pathsep + os.environ.get('PATH', '')
    current = Path(sys.prefix).resolve() == venv
    if current and not force:
        return
    if not current and os.environ.get('AMIWIND_ACTIVE_ENV') == str(venv):
        raise ValueError('The selected virtual environment did not activate correctly: ' + str(venv))
    env = dict(os.environ, VIRTUAL_ENV=str(venv), AMIWIND_ACTIVE_ENV=str(venv))
    if restarted:
        env[RESTARTED_VARIABLE] = str(venv)
    print(f'Using Python environment: {venv}', flush=True)
    sys.stdout.flush(); sys.stderr.flush()
    os.execve(str(python), [str(python), str(ROOT/'tools/build.py'), *argv], env)


def proposal(args):
    """Only inspect and plan here. No package install, download or mkdir."""
    supported_host()
    directory = ensure_external(args.tools_dir, 'dependency tools directory')
    if args.data_files and (inside(directory, args.data_files) or inside(args.data_files, directory)):
        raise ValueError('Keep the tools directory separate from the game installation')
    packages = list(HOST_PACKAGES)
    missing = missing_packages(packages)
    modules = ('amitools',) if args.dry_run else tuple(package.module for package in PACKAGES)
    python_missing = [name for name in modules if importlib.util.find_spec(name) is None]
    if args.autoinstall and not (directory/'venv/pyvenv.cfg').is_file():
        python_missing = list(modules)  # An empty tools directory must exercise fresh Python setup.
    commands = []
    if missing:
        prefix = [] if os.geteuid() == 0 else ['sudo']
        if prefix and not shutil.which('sudo'):
            raise ValueError('Automatic APT setup needs sudo for missing packages')
        commands += [prefix + ['apt-get', 'update'], prefix + ['apt-get', 'install', '--no-remove', *(['-y'] if args.yes else []), *missing]]
    if python_missing:
        venv = directory/'venv'
        if venv.is_symlink() or (venv.exists() and not (venv/'pyvenv.cfg').is_file()):
            raise ValueError('Refusing to overwrite a non-venv directory: ' + str(venv))
        if not venv.exists():
            commands.append(['/usr/bin/python3', '-m', 'venv', str(venv)])
        elif not (venv/'bin/python').is_file():
            raise ValueError('Incomplete Python environment: ' + str(venv))
        requirements = ('amitools==0.8.1',) if args.dry_run else PYTHON_PACKAGES
        commands.append([str(venv/'bin/python'), '-m', 'pip', 'install', '--verbose', *requirements])
    downloads = []
    if not args.sdk:
        downloads.append(('sdk', directory/'sdk', SPEC['url']))
    if not args.dry_run:
        map_dir = build_versions.find_quake_tools(args)
        if not map_dir and (args.autoinstall or not all(shutil.which(name) for name in ('qbsp', 'vis', 'light'))):
            downloads.append(('ericw', directory/'ericw', ERICW['url']))
        qcc = build_versions.find_qcc(args)
        # --autoinstall follows the tested reference recipe unless explicitly overridden.
        reference_needed = args.autoinstall and not args.qcc and not shutil.which(str(directory/'Quake-Tools/qcc-host'))
        if not qcc or reference_needed:
            downloads.append(('qcc', directory/'Quake-Tools', QCC_URL))
    for component, target, url in downloads:
        if target.exists() or target.is_symlink():
            raise ValueError(f'Incomplete/unselected {component} destination will not be overwritten: {target}; use --tools-dir for a new location or supply its existing tool path')
        script = 'fetch_toolchain.py' if component == 'sdk' else 'fetch_native.py'
        command = [sys.executable, str(ROOT/'tools'/script)]
        if component != 'sdk':
            command.append(component)
        commands.append([*command, '--out', str(target)])
    return commands, python_missing, downloads


def setup(args, argv, interactive=False, preview=False):
    phase('the dependency check of %s (Python %s at %s)' % (args.tools_dir, '.'.join(map(str, sys.version_info[:3])),
                                                           sys.executable))
    commands, python_missing, downloads = proposal(args)
    if not commands:
        print('Build dependencies already available; continuing.')
        phase('nothing to install')
        return True
    venv = ensure_external(args.tools_dir / 'venv', 'Python environment')
    if python_missing and os.environ.get(RESTARTED_VARIABLE) == str(venv):
        # the build was restarted in this environment right after the setup installed its packages: installing and
        # restarting again would repeat for ever (CI-TOOLS-FROM-NOTHING-BOOTSTRAP-HANG-75)
        pip = next((command for command in commands if 'pip' in command), None)
        raise RuntimeError('The Python packages %s still do not import in %s, although the setup has just installed '
                           'them and restarted the build there; the setup stops instead of installing them again. '
                           'See why with: %s' % (', '.join(python_missing), venv,
                                                 shlex.join(pip) if pip else 'its pip install'))
    section('Build dependency setup proposal')
    print(f'Tools and Python environment: {args.tools_dir.resolve()}')
    section('System packages (APT)')
    apt = next((c for c in commands if 'apt-get' in c and 'install' in c), None)
    packages = [item for item in apt[apt.index('install') + 1:] if not item.startswith('-')] if apt else []
    print('APT packages requested: ' + (', '.join(packages) or 'none; all required system packages are already installed.'))
    if packages:
        print('APT refreshes package lists first, then resolves these packages and any dependencies.')
        print('APT shows the final changes and sizes before its confirmation (unless --yes was selected).')
    section('Python environment')
    for command in commands:
        if 'venv' in command or 'pip' in command:
            print('  ' + shlex.join(command))
    if not python_missing:
        print('Python dependencies already available.')
    section('Native tool downloads')
    print('SDK releases: https://github.com/AmigaPorts/m68k-amigaos-gcc/releases')
    print('Map tools: https://github.com/ericwa/ericw-tools/releases/tag/v0.18.1')
    print('Reference QuakeC source: https://github.com/id-Software/Quake-Tools/tree/' + QCC_COMMIT)
    for component, target, url in downloads:
        detail = ('pinned source files checked by size/SHA-256, then compiled with cc' if component == 'qcc'
                  else f"{(SPEC if component == 'sdk' else ERICW)['bytes']:,} bytes; pinned SHA-256 checked before extraction")
        print(f'  {component}: {detail}\n    {url}\n    -> {target}')
    if not downloads:
        print('No native tool downloads required.')
    if preview or args.plan:
        print('Preview only. No dependency installation or directory creation performed.')
        return False
    if not interactive and not args.autoinstall:
        print('Rerun with --autoinstall to confirm setup and continue the build.')
        return False
    section(f'Confirm setup: {len(commands)} steps')
    try:
        answer = 'yes' if args.yes else input("Install these dependencies and continue? [y/N, or 'paths' to supply existing tools] ").strip().casefold()
    except EOFError:
        answer = ''             # no terminal and no answer: declined (--yes installs without the question)
    if answer == 'paths':
        for component, _, _ in downloads:
            value = input(f'Existing {component} path (SDK root / ericw bin directory / qcc executable): ').strip()
            if not value:
                raise ValueError('No path selected; setup cancelled')
            if component == 'sdk': args.sdk = ensure_external(value, 'SDK')
            elif component == 'ericw': args.quake_tools = Path(value).expanduser().resolve()
            else: args.qcc = str(Path(value).expanduser().resolve())
        return setup(args, argv, interactive=interactive)
    if answer not in ('y', 'yes'):
        print('Setup declined. No dependencies changed.')
        return False
    try:
        for number, command in enumerate(commands, 1):
            run_step(command, number, len(commands), interactive=interactive)
    except (OSError, subprocess.CalledProcessError, StepTimeout) as exc:
        print('Manual host/Python setup: docs/LINUX_BUILD.md (Manual or partial setup)')
        print('Online guide: https://github.com/FlyingFathead/amiwind/blob/main/docs/LINUX_BUILD.md')
        raise RuntimeError('Dependency setup stopped. Completed tools were preserved; rerun the same build command to retry. ' + str(exc)) from exc
    print('Dependency setup complete; continuing the build.')
    if python_missing:
        resumed = list(argv)
        if args.data_files:
            resumed += ['--data-files', str(args.data_files)]
        for flag, value in (('--sdk', args.sdk), ('--quake-tools', args.quake_tools), ('--qcc', args.qcc)):
            if value: resumed += [flag, str(value)]
        phase('the restart of the build in the builder environment %s (once)' % venv)
        use_environment(args, resumed, force=True, restarted=True)
        raise RuntimeError('Python environment could not be activated after setup')
    phase('setup finished')
    return True
