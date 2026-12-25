#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""The image step's checks of files that exist before any stage, run before any stage (BUILD-IMAGE-NO-RESUME-33):
entries of the builder's early checks (tools/build_preflight.py EARLY_CHECKS).

The v0.0.76-dev3 build ran 7 h 46 min through the world and then stopped in the image step's payload preflight on
files that come from the checkout alone: the script browser's library files (tests/macros, staged by
build_aga.stage_script_catalogue) had names over the image's 30 bytes and an extension the palette overlay does not
declare (IMAGE-SCRIPT-NAMES-OVER-30-76). Those files and their checks need no stage at all. So:

- checkout_files, early check image-checkout-files (phase inputs: before any stage, and in tools/build.py --check):
  what the image step stages from the checkout alone (stagers: the script browser, the game settings, the debug
  catalogues) is staged into a scratch folder with the image step's own functions, in its order, each one's own
  refusals kept as they are worded; then the payload preflight's checks that read nothing but the staged files run on
  it with the payload preflight's own functions and names (payload-names, file-formats, and host-paths once the run's
  name is given: its path is that check's needle). The same verdict and the same text the image step gives on those
  files, before the world instead of after it.
- soundtrack_stored, early check image-soundtrack (phase stored): the payload preflight's music check
  (payload_preflight.check_music) on the music stage's output that the build takes from an earlier run, before the
  first stage. A soundtrack the build makes itself is not there at the start; the image step checks it.

The image step still runs every one of these checks on the whole payload it stages: the late checks stay the final
word. Read only: nothing is written into the checkout or the run; the scratch folder goes when the check ends.
"""
import contextlib
import io
from pathlib import Path

# What the payload preflight reports as a check's error (tools/payload_preflight.py run)
ERRORS = (OSError, ValueError, KeyError)
SETUP_MODES = ('install_dependencies', 'install_sdk', 'versions')   # build.py NO_CONVERSION_MODES that run before the tools


def stagers(args=None):
    """(label, build_aga function, keyword arguments): what the image step (tools/build_aga.py image) stages from the
    checkout alone, in its order. The label starts each of that function's refusals."""
    return (('script-browser', 'stage_script_catalogue', {}),
            ('game-settings', 'stage_game_config', {'live_logs': bool(getattr(args, 'live_logs', False))}),
            ('debug-catalogues', 'stage_debug_catalogues', {}))


def image_folder(args, workspace=None):
    """The image step's output folder of this build (WORKSPACE/build/NAME/image), or None while the run is not named
    (tools/build.py chooses a name after the inputs phase)."""
    name = getattr(args, 'name', None)
    workspace = workspace if workspace is not None else getattr(args, 'workspace', None)
    if not name or workspace is None:
        return None
    return Path(workspace) / 'build' / str(name) / 'image'


def stage_checkout(id1, args=None, log=print):
    """Stage into ID1 what the image step stages from the checkout alone (stagers), with its own code: [problem]."""
    import build_aga
    problems = []
    for label, function, options in stagers(args):
        printed = io.StringIO()
        try:
            with contextlib.redirect_stdout(printed):
                getattr(build_aga, function)(id1, **options)
        except ERRORS as exc:
            problems.append('%s: %s' % (label, exc))
        for line in printed.getvalue().splitlines():
            log('  ' + line)
    return problems


def payload_checks(boot, image=None):
    """The payload preflight's checks that read nothing but the staged files (tools/payload_preflight.py run), with its
    functions on BOOT (BOOT/id1 staged): [problem], each worded as the payload preflight words it. IMAGE: the image
    step's output folder (host-paths' needle); None: host-paths is left to the image step."""
    import payload_preflight
    from amiga_fs import check_payload_host_paths, check_payload_names
    boot = Path(boot)
    calls = [('payload-names', check_payload_names, (boot,)),
             ('file-formats', payload_preflight.check_file_formats, (boot / 'id1',))]
    if image is not None:
        calls.append(('host-paths', check_payload_host_paths, (boot, [Path(image).resolve()])))
    problems = []
    for name, function, arguments in calls:
        try:
            function(*arguments)
        except ERRORS as exc:
            problems.append('%s: %s' % (name, exc))
    return problems


def checkout_files(context):
    """Phase inputs: the files the image step stages from the checkout alone, checked as the image step checks them.
    Not run in a setup mode (--install-dependencies, --install-sdk, --versions; build.py NO_CONVERSION_MODES): those run
    before the tools exist, and the stagers import the packages they install (tests/test_build_bootstrap_imports.py);
    every build that converts runs it, and the image step checks the same files again."""
    args = context.args
    if args is not None and any(getattr(args, mode, False) for mode in SETUP_MODES):
        context.log('  not run in a setup mode: the stagers need the Python packages it installs; the build runs it')
        return []
    import build_scratch            # the builder's scratch folder (never the system temp directory)
    image = image_folder(context.args, context.workspace)
    with build_scratch.scratch_dir(prefix='image-checkout-', keep_on_failure=False) as scratch:
        boot = Path(scratch) / 'boot'
        id1 = boot / 'id1'
        id1.mkdir(parents=True)
        problems = stage_checkout(id1, context.args, log=context.log)
        problems += payload_checks(boot, image)
        files = sum(1 for path in id1.rglob('*') if path.is_file())
    context.log('  %d files the image step stages from the checkout: names, formats%s checked as its payload '
                'preflight checks them' % (files, ' and build paths' if image is not None else
                                           ' (build paths: the run is not named yet, checked by the image step)'))
    return problems


def soundtrack_problems(music):
    """[problem] of the payload preflight's music check on the music stage's output folder MUSIC."""
    import payload_preflight
    try:
        payload_preflight.check_music(Path(music))
    except ERRORS as exc:
        return ['music: %s' % exc]
    return []


def soundtrack_stored(context):
    """Phase stored: the soundtrack this build takes from an earlier run, checked on that run's music stage output."""
    if 'music' not in context.steps:
        return []
    source = context.reused.get('music')
    if source is None:
        context.log('  music: made by this build; the image step checks its soundtrack')
        return []
    folder = Path(source) / 'music'
    if not (folder / 'soundtrack.json').is_file():
        context.log('  music: %s keeps no soundtrack to check' % Path(source).name)
        return []
    problems = soundtrack_problems(folder)
    if not problems:
        context.log('  music: the soundtrack of its output (from %s) passes' % Path(source).name)
    return problems
