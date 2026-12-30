"""Every dependency of an image build, checked at its start (docs/BUILD_DEPENDENCIES.md "The dependency check").

One check before the build reads its game data, a cache or a model: every Python package the builder imports
(PACKAGES: the recorded list that tools/install_dependencies.py installs; tests/test_build_dependencies.py fails when
the builder imports a package this list lacks) and every outside program and kit its stages call (program_problems).
A missing one stops the build in seconds with one block (block): each missing item, what needs it and the commands
that install it, the builder's own --autoinstall first. tools/build.py dependencies_first runs it: with --autoinstall
after the setup into the builder's own environment (tools/setup_build.py), in an interactive terminal without it
after one question.

Standard library only: it runs before the packages it checks are known to be there.
"""
from collections import namedtuple
import importlib
import importlib.metadata
import os
from pathlib import Path
import platform
import re
import shlex
import shutil
import subprocess
import sys

import build_versions
from build_host import fallback_font, find_executable

Package = namedtuple('Package', 'module distribution requirement needed_for')
Missing = namedtuple('Missing', 'kind name needed_for detail install')

# Every Python package the builder imports, in the order pip installs them. tools/install_dependencies.py
# PYTHON_PACKAGES (the --autoinstall and --install-dependencies routes) is made from this table. Each one is pinned to
# the version of the reference manifest tools/build-reference.json, which the toolchain check holds every image build
# to at its start (tools/toolchain_parity.py, TOOLCHAIN-PARITY-NOT-CHECKED-AT-START-76).
PACKAGES = (
    Package('setuptools', 'setuptools', 'setuptools==84.0.0', 'PyFFI on Python 3.12 and newer (it provides distutils)'),
    Package('pyffi', 'PyFFI', 'PyFFI==2.2.3', "reading the game's NIF models (scenery, people, creatures, items)"),
    Package('numpy', 'numpy', 'numpy==2.5.3', 'nearly every conversion stage (models, terrain, textures, sound)'),
    # pinned (BUILD-PALETTE-RAMP-PILLOW-VERSION-75): the scene palette is Pillow's quantization of the texture colours,
    # and only the reference version gives the measured palette (tools/scene_palette_ramps.py REFERENCE_PILLOW)
    Package('PIL', 'Pillow', 'Pillow==12.3.0', 'textures, palettes, fonts and every picture the build writes'),
    Package('fast_simplification', 'fast-simplification', 'fast-simplification==0.2.0', 'reducing model meshes'),
    Package('scipy', 'scipy', 'scipy==1.18.1', 'mesh, terrain and collision geometry'),
    Package('amitools', 'amitools', 'amitools==0.8.1', 'writing the Amiga hard disk image (its xdftool and rdbtool)'),
)
REQUIREMENTS = tuple(package.requirement for package in PACKAGES)

# Outside imports in the source tree that no build needs, each with the reason (read by the coverage test).
OUTSIDE_BUILD = {
    'matplotlib': 'src/mwad/preview.py: the mwad preview command only, never a build stage',
    'playtest_readmes': 'tools/emulator_configs.py: private playtest packaging, imported only when present',
    'serial': 'tools/pit_client.py: the Arena test client\'s live serial mode only (pySerial, imported when asked); '
              'its offline replay and every build stage run without it',
}

FS_UAE_URL = 'https://fs-uae.net/'
GUIDE = 'docs/BUILD_DEPENDENCIES.md'
RULE = '=' * 72


class Stop(ValueError):
    """A dependency is still missing: the build stops before anything else, with BLOCK as its whole message."""

    def __init__(self, block, missing=()):
        super().__init__(block)
        self.block = block
        self.missing = list(missing)


def _numbers(version):
    """The release numbers of VERSION ('2.2.3' -> (2, 2, 3); '1.26.0rc1' -> (1, 26, 0))."""
    out = []
    for part in str(version).split('.'):
        digits = re.match(r'\d+', part)
        if not digits:
            break
        out.append(int(digits.group()))
    return tuple(out)


def _requirement(text):
    """('>=', '68') for 'setuptools>=68'; ('==', '2.2.3') for 'PyFFI==2.2.3'."""
    found = re.fullmatch(r'[A-Za-z0-9_.-]+(>=|==)([0-9][0-9A-Za-z.]*)', text)
    if not found:
        raise ValueError('Unreadable requirement: ' + text)
    return found.group(1), found.group(2)


def _first_line(error):
    text = str(error).strip().splitlines()
    return text[0][:200] if text else ''


def dependency_of(error):
    """The PACKAGES row whose module ERROR (a ModuleNotFoundError) names, else None."""
    if not isinstance(error, ModuleNotFoundError):
        return None
    top = (error.name or '').split('.')[0]
    return next((package for package in PACKAGES if package.module == top), None)


def package_problems(importer=None, version=None):
    """([Missing], [note]) of the Python packages in the Python this build runs in: each one imported for real (an
    installed package that does not import counts as missing) and its version against the requirement (below a
    minimum = missing; another version than a pinned one = a note, the build goes on)."""
    importer = importer or importlib.import_module
    version = version or importlib.metadata.version
    missing, notes = [], []
    for package in PACKAGES:
        try:
            importer(package.module)
        except Exception as error:  # noqa: BLE001 - an installed package that does not import is missing too
            row = dependency_of(error)
            detail = ('not installed' if row is not None and row.module == package.module
                      else 'installed but does not import (%s: %s)' % (type(error).__name__, _first_line(error)))
            missing.append(Missing('package', package.requirement, package.needed_for, detail, None))
            continue
        try:
            found = version(package.distribution)
        except Exception:  # noqa: BLE001 - no version record: the import passed, the build goes on
            found = None
        operator, wanted = _requirement(package.requirement)
        if found and operator == '>=' and _numbers(found) < _numbers(wanted):
            missing.append(Missing('package', package.requirement, package.needed_for,
                                   'version %s is installed, too old' % found, None))
        elif found and operator == '==' and _numbers(found) != _numbers(wanted):
            notes.append('%s %s is installed; the build is tested with %s' % (package.distribution, found, wanted))
    return missing, notes


def _command(value):
    """The program of a compiler setting such as CC='ccache gcc' (its first word), None when unset."""
    words = shlex.split(value) if value else []
    return words[0] if words else None


def _ffprobe(ffmpeg):
    """ffprobe beside the selected ffmpeg, then on PATH (tools/prepare_video.py ffprobe_for)."""
    executable = shutil.which(str(ffmpeg))
    candidate = Path(executable or ffmpeg)
    suffix = '.exe' if candidate.suffix.casefold() == '.exe' else ''
    sibling = candidate.with_name('ffprobe' + suffix)
    return str(sibling) if sibling.is_file() else shutil.which('ffprobe' + suffix)


def _runs(command):
    """'' when COMMAND runs and exits 0, else what went wrong."""
    try:
        result = subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as error:
        return '%s: %s' % (type(error).__name__, _first_line(error))
    if result.returncode:
        return 'exit %d%s' % (result.returncode, ': ' + _first_line(result.stderr) if result.stderr.strip() else '')
    return ''


def program_problems(args, environ=None, run=None):
    """[Missing] of the outside programs and kits an image build calls: make and the C and C++ compilers (the engine,
    the image step's door, zone and body checks, the mesh simplifier), ffmpeg and ffprobe, amitools' xdftool and
    rdbtool, the Amiga cross SDK (compiler, assembler, system includes; the compiler is run once, since it needs its
    own libraries), ericw-tools (qbsp, vis, light), a QuakeC compiler, the console font, and FS-UAE with
    --autorun-fs-uae. RUN: runs a command, '' when it passed (tests replace it)."""
    environ = os.environ if environ is None else environ
    run = run or _runs
    tools = Path(args.tools_dir)
    missing = []

    def need(value, name, needed_for, install):
        found = find_executable(value) if value else None
        if not found:
            missing.append(Missing('program', name, needed_for, 'not found (%s)' % (value or 'not supplied'), install))
        return found

    essential = 'the system package build-essential'
    need('make', 'make', 'building the game engine', essential)
    need(_command(environ.get('CC')) or 'cc', 'C compiler (cc)', "the image step's door, zone and body checks",
         essential)
    need(_command(environ.get('AMIWIND_CXX')) or 'c++', 'C++ compiler (c++)', 'the mesh simplifier (meshoptimizer)',
         essential)
    ffmpeg = need(args.ffmpeg, 'ffmpeg', 'sound, music and video conversion', 'the system package ffmpeg')
    if ffmpeg and not _ffprobe(ffmpeg):
        missing.append(Missing('program', 'ffprobe', 'video conversion (it comes with ffmpeg)',
                               'not found beside %s or on PATH' % ffmpeg, 'the system package ffmpeg'))
    for name in ('xdftool', 'rdbtool'):
        need(getattr(args, name), name, 'writing the Amiga hard disk image',
             'comes with the Python package amitools==0.8.1 (installed with the Python packages)')
    sdk = Path(args.sdk).expanduser() if getattr(args, 'sdk', None) else tools / 'sdk'
    get_sdk = ('./build.sh --autoinstall downloads the tested SDK into %s (./build.sh --install-sdk does only that), '
               'or --sdk names one you have' % (tools / 'sdk'))
    gcc = sdk / 'bin' / 'm68k-amigaos-gcc'
    vasm = Path(args.vasm).expanduser() if getattr(args, 'vasm', None) else sdk / 'bin' / 'vasmm68k_mot'
    includes = sdk / 'm68k-amigaos' / 'ndk-include' / 'exec' / 'exec_lib.i'
    found_gcc = find_executable(gcc)
    if not found_gcc and not find_executable(vasm) and not includes.is_file():
        missing.append(Missing('program', 'Amiga cross SDK (m68k-amigaos-gcc, vasmm68k_mot, system includes)',
                               'compiling and assembling the game engine', 'not found in %s' % sdk, get_sdk))
    else:
        if not found_gcc:
            missing.append(Missing('program', 'm68k-amigaos-gcc', 'compiling the game engine',
                                   'not found (%s)' % gcc, get_sdk))
        need(vasm, 'vasmm68k_mot', 'assembling the game engine', get_sdk)
        if not includes.is_file():
            missing.append(Missing('program', 'Amiga system includes (exec/exec_lib.i)', 'compiling the game engine',
                                   'not found (%s)' % includes, get_sdk))
        if found_gcc:
            failed = run([found_gcc, '--version'])
            if failed:
                missing.append(Missing('program', 'm68k-amigaos-gcc', 'compiling the game engine',
                                       'found but does not run (%s)' % failed,
                                       'the system packages libgmp10, libmpfr6 and libmpc3 (the cross compiler '
                                       'needs them)'))
    # ericw-tools: --quake-tools, else the builder's own download, else PATH (tools/build.py prerequisites)
    map_tools = build_versions.find_quake_tools(args)
    names = ('qbsp', 'vis', 'light')
    absent = [name for name in names if not find_executable(Path(map_tools) / name if map_tools else name)]
    if absent:
        missing.append(Missing('program', 'ericw-tools (%s)' % ', '.join(absent), 'compiling and lighting the maps',
                               'not found in %s' % map_tools if map_tools
                               else 'not found on PATH or in %s' % (tools / 'ericw' / 'bin'),
                               './build.sh --autoinstall downloads ericw-tools 0.18.1 into %s, or --quake-tools '
                               'names its bin folder' % (tools / 'ericw')))
    qcc = build_versions.find_qcc(args)
    if not qcc or not find_executable(qcc):
        missing.append(Missing('program', 'QuakeC compiler (qcc-host, qcc or fteqcc)', 'compiling the game logic',
                               'not found (%s)' % (qcc or 'none on PATH or in %s' % (tools / 'Quake-Tools')),
                               './build.sh --autoinstall builds the tested qcc-host into %s, or install fteqcc '
                               '(sudo apt-get install fteqcc), or --qcc names one' % (tools / 'Quake-Tools')))
    try:
        fallback_font(getattr(args, 'fallback_font', None), tools)
    except ValueError as error:
        missing.append(Missing('program', 'console font DejaVuSansMono.ttf', 'the console and menu graphics',
                               _first_line(error), 'the system package fonts-dejavu-core, or --fallback-font FILE'))
    if getattr(args, 'autorun_fs_uae', False) and not shutil.which('fs-uae'):
        missing.append(Missing('program', 'fs-uae', 'starting the finished image (--autorun-fs-uae)',
                               'not found on PATH', 'FS-UAE from ' + FS_UAE_URL + ' (or leave out --autorun-fs-uae)'))
    return missing


def check(args, importer=None, version=None, environ=None, run=None):
    """(missing, notes): every dependency of the image build ARGS describes."""
    missing, notes = package_problems(importer, version)
    return missing + program_problems(args, environ, run), notes


# an install text that starts with the system packages that provide the program (their Debian and Ubuntu names)
APT_PACKAGE = re.compile(r'the system packages? ([a-z0-9.+-]+(?:(?:, | and )[a-z0-9.+-]+)*)')


def apt_packages(missing):
    """The Debian and Ubuntu package names the MISSING rows' install texts start with, in order, once each."""
    names = []
    for row in missing:
        found = APT_PACKAGE.match(row.install or '')
        if found:
            names += [name for name in re.split(r', | and ', found.group(1)) if name not in names]
    return names


def _debian():
    try:
        from install_dependencies import supported_host
        supported_host()
        return True
    except (OSError, ValueError):
        return False


def command_line(options, system=None):
    """The build command with OPTIONS as the player types it, as tools/build_failure.py command_line writes it (not
    imported from there: this module is part of the installer, whose import closure keys the hosted CI's tools,
    tools/ci_tools.py)."""
    if (system or platform.system()) == 'Windows':
        return ('.\\build.cmd ' + subprocess.list2cmdline(list(options))).rstrip()
    return ('./build.sh ' + shlex.join(list(options))).rstrip()


def environment_line(venv, prefix=None):
    """Which builder environment the build looked for and whether this Python is it: a stop on the system Python
    while the tools' environment lies elsewhere must say so (BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75)."""
    venv = Path(venv)
    if not (venv / 'pyvenv.cfg').is_file():
        return ('Builder environment: none at %s, so the packages were looked for in the Python above '
                '(--tools-dir names another tools folder)' % venv)
    try:
        inside = Path(prefix or sys.prefix).resolve() == venv.resolve()
    except OSError:
        inside = False
    if inside:
        return 'Builder environment: %s (in use)' % venv
    return 'Builder environment: %s exists but is not in use (AMIWIND_PYTHON set, or started outside it)' % venv


def block(missing, args, argv, notes=(), setup_note=None, python=None, system=None):
    """The one message of a dependency stop: what is missing, what needs it, and how to install it (the builder's own
    --autoinstall first, then the commands by hand)."""
    python = python or sys.executable
    tools = Path(args.tools_dir)
    venv = tools / 'venv'
    packages = [row for row in missing if row.kind == 'package']
    programs = [row for row in missing if row.kind == 'program']
    windows = (system or platform.system()) == 'Windows'
    lines = [RULE, 'BUILD DEPENDENCIES MISSING: the build stopped before its first step; nothing was built.',
             'Python: %s (%s)' % (python, '.'.join(str(part) for part in sys.version_info[:3])),
             environment_line(venv)]
    if packages:
        lines += ['', 'Python packages:']
        lines += ['  - %s (import %s): %s; needed for %s' % (
            row.name, next(package.module for package in PACKAGES if package.requirement == row.name), row.detail,
            row.needed_for) for row in packages]
    if programs:
        lines += ['', 'Programs and kits:']
        lines += ['  - %s: %s; needed for %s' % (row.name, row.detail, row.needed_for) for row in programs]
    if setup_note:
        lines += ['', setup_note]
    options = [str(part) for part in argv or []]
    lines += ['', 'To install them:']
    if windows:
        lines.append('  setup-windows.cmd -Yes installs the Windows build tools (docs/WINDOWS_BUILD.md).')
    elif '--autoinstall' not in options:
        lines += ['  The builder installs what it can itself: run the same command with --autoinstall',
                  '    ' + command_line(['--autoinstall', *options], system),
                  '  (it shows what it will install and asks first: system packages with apt, the Python packages',
                  '  into its own environment %s, and the Amiga SDK, ericw-tools and the QuakeC compiler' % venv,
                  '  into %s).' % tools]
    lines.append('  Or by hand:' if not windows else '  Or one by one:')
    apt = apt_packages(missing)
    if apt and not windows:
        lines.append('    sudo apt-get install ' + ' '.join(apt) if _debian()
                     else '    with your system\'s package manager: ' + ', '.join(apt) + ' (their Debian names)')
    if packages:
        wanted = ' '.join(shlex.quote(row.name) for row in packages)
        here = Path(sys.prefix).resolve() == venv.resolve() if venv.exists() else False
        if here or windows:
            lines.append('    %s -m pip install %s' % (shlex.quote(str(python)), wanted))
        else:
            if not (venv / 'pyvenv.cfg').is_file():
                lines.append('    python3 -m venv %s' % shlex.quote(str(venv)))
            lines.append('    %s -m pip install %s' % (shlex.quote(str(venv / 'bin' / 'python')), wanted))
            lines.append('    (the builder uses that environment by itself on its next start)')
    wanted_packages = {row.name for row in packages}
    for row in programs:
        if APT_PACKAGE.fullmatch(row.install or '') and not windows:
            continue                            # the apt line above installs it
        if any(row.install.startswith('comes with the Python package ' + name) for name in wanted_packages):
            continue                            # the pip line above installs it (amitools: xdftool and rdbtool)
        lines.append('    %s: %s' % (row.name, row.install))
    for note in notes:
        lines.append('Note: ' + note)
    lines += ['Then run the same command again. Help: ' + GUIDE, RULE]
    return '\n'.join(lines)


def with_report(text, report):
    """TEXT (a block) with the build report's line before its closing rule; TEXT itself without a report."""
    if not report:
        return text
    head, _, _ = text.rpartition('\n' + RULE)
    return '%s\nBuild report (the one file to send when you ask for help): %s\n%s' % (head, report, RULE)


def passed_line(notes, seconds):
    count = len(PACKAGES)
    return 'Dependencies: all %d Python packages and every program and kit of the build found (%.1f s)%s' % (
        count, seconds, ''.join('; note: ' + note for note in notes))
