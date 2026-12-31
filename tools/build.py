#!/usr/bin/env python3
"""Guided local build; outputs stay in a private workspace.

CAPACITY FIRST: before starting the build, verify enough usable storage for ALL
required content, conversion intermediates, staging copies, temporary images,
readback verification and a margin. Include filesystem/quota limits and shared
RAM limits for memory-backed scratch. If capacity is insufficient, arrange it
before expensive work; never omit NPC models or the gallery to make a build fit.

All NPCs must be included and loadable by the engine for the game to be complete.
NPC gallery creation MUST NOT be skipped except for exceptional, explicitly
requested debugging purposes. Build time and disk usage are not reasons to omit it.

Normal builds and recovery MUST include the gallery; missing input/model/catalogue
content is an error, never an automatic opt-out. Only the maintainer's explicit
--no-npc-gallery permits debugging-only omission of inspection assets. It must
never remove required game NPC content or change the normal default.

Skipping NPC model creation together with the gallery is pointless and
counterproductive for a complete build: all character models are still required
in the final product. Exceptional debugging may temporarily isolate the gallery;
it cannot reduce the final game's required content.

BOTH GALLERIES REQUIRE OUTSIDE APPROVAL FOR EXCEPTIONS: the NPC gallery and
upcoming static-asset gallery, including their model generation, catalogues,
coverage, quality and validation, must not be disabled, reduced or bypassed
without a specific documented case/scenario and explicit approval from the
project owner. The builder or contributor cannot approve its own exception.
Time pressure, storage pressure and convenience are not approval. Existing
--no-npc-gallery support is only a mechanism for a maintainer-approved exceptional
debugging case; its availability does not grant permission to use it.

A complete game requires all of its NPC and other game assets intact, packaged
and loadable by the engine. Skipping model/asset creation with either gallery is
pointless and counterproductive: those assets are required in the final product
anyway. A debugging exception cannot redefine a complete build. Loadable does not
mean all assets must be resident in memory simultaneously. The static-asset
gallery remains planned; this contract does not claim it is implemented.
"""
if __name__ == '__main__':
    # Before the first NumPy import of the build and of every stage it starts: one BLAS kernel family,
    # so the same game data bakes the same bytes on every processor (TESTS-HEAD-REDUCER-BYTES-CI-45).
    import blas_kernel
    blas_kernel.pin()
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import halloween_cast
import shlex
import shutil
import subprocess
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parents[1]
# Release entity baseline (tools/entity_tracker.py baseline): counts and placement digests.
ENTITY_BASELINE = ROOT / "config/entity-baseline.json"
sys.path.insert(0, str(ROOT / "src"))
from mwad.paths import child_ci, ensure_external, inside, resolve_data_files, installed_game_path, is_wsl, is_game_input
from mwad import input_check
from mwad.progress import Progress, live_log, section
import build_versions
import build_dependencies
from build_jobs import add_jobs, jobs_warning, resolve_jobs
from build_host import executable_path, find_executable, fallback_font, host_name, setup_plan
from build_summary import BuildSummary
import placeholder_policy
import retired_flags
from build_font_options import (add_builder_options, add_disk_layout_options, add_font_options, add_heap_options, resolve_builder,
                                resolve_font_options, resolve_heap)
from build_aga import UPSTREAM_SHA256, RUNTIME_BUILD_DIR, VERSION, runtime_sources, check_quakec
from build_parser import (SEYDA_RECORDED_HELP, SEYDA_RECORDED_WARNING, ROOM_BATCHES_DEFAULT, RoomBatchesDefault,
                          add_stage_group, add_versions_group, add_accept_entity_loss_group, add_with_video_group,
                          add_no_harvest_group, add_media_catalogue_group, add_legacy_area_group,
                          add_direct_to_game_map_group, add_quick_character_group, add_serial_stages_group)


# --anim-kit on|off: the resident animation profile each value selects (tools/npc_anim.py, config/npc-anim-kit.json).
ANIM_KIT_PROFILES = {"on": "react+full", "off": "idle"}


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-files", type=Path, help=r"Morrowind installation root or Data Files; e.g. C:\GOG Games\Morrowind (Windows/WSL). Guided mode offers a detected GOG install")
    p.add_argument("--workspace", type=Path, default=ROOT / "out",
                   help="Build output parent (default: ignored out/ in this checkout)")
    add_stage_group(p)  # --stage .. --install-sdk
    p.add_argument("--tools-dir", type=Path, default=ROOT.parent / "amiwind-tools", help="External dependency environment parent (default: ../amiwind-tools)")
    add_versions_group(p)  # --versions .. --no-entity-baseline
    p.add_argument("--allow-placeholder", action="append", default=[], metavar="NAME",
                   help="TEST BUILDS ONLY: let the named stand-in asset ship instead of stopping the image step "
                        "(tools/placeholder_policy.py: shared-sky, night-sky, night-windows, ui-font, logo-font, "
                        "intro-video); a private-test waiver, refused for release candidates and finals")
    p.add_argument("--blas-shape-census", metavar="LOG",
                   help="TEST BUILDS ONLY: run every stage with the BLAS shape census preloaded (Linux; compiled from "
                        "tools/blas_shape_census.c with cc at the build's start), which writes the shape of every "
                        "large float64 matrix call to LOG and each process's largest shapes; changes no result and no "
                        "stage key (tools/blas_crash_check.py); refused for release candidates and finals")
    p.add_argument("--allow-toolchain-difference", action="store_true",
                   help="TEST BUILDS ONLY: build on although Python, its packages or the programs differ from the "
                        "reference (tools/build-reference.json; tools/toolchain_parity.py stops the build otherwise); "
                        "the image then says \"toolchain: not reference\" and no release takes it; a private-test "
                        "waiver, refused for release candidates and finals")
    add_accept_entity_loss_group(p)  # --accept-entity-loss .. --npc-root-rule
    import creature_residents
    creature_residents.add_option(p)
    import room_levelled
    room_levelled.add_option(p)
    import start_disabled
    start_disabled.add_option(p)
    import seyda_entities
    seyda_entities.add_option(p)
    import actor_hull_check
    actor_hull_check.add_options(p)  # --mesh-seam-stop, --actor-hull-stop (SEAM-STOP-MODE-FLAG-62)
    p.add_argument("--actor-methods", default=None, metavar="N[,N...]",
                   help="TEST BUILDS ONLY (the A/B gallery of the reduction methods, MESH-SEAM-METHOD-62): the stage "
                        "actor-methods after the actor library bakes its models named by --actor-methods-models again "
                        "with each method N (config/actor-reduction-methods.json, not 1) into methods/N/<model> "
                        "(tools/actor_methods.py); the image installs them with the library and the NPC gallery shows "
                        "them by method number (keys 1 to 9). Not given (the default): no such stage, nothing changes")
    p.add_argument("--actor-methods-models", default="listed", metavar="listed|all|NAMES",
                   help="With --actor-methods: listed (default: the A/B models, tools/actor_methods.py LISTED), all "
                        "(every model of the actor library) or creature meshes and NPC record ids, comma-separated")
    p.add_argument("--actor-search", choices=("wide", "near"), default="wide", help="Actor support search: wide (default; a ground actor that no spot within 32 units fits is also tried up to 48 units away, CHIM-VIVEC-FRAME-WIDE-41; an actor the 32-unit search places never moves) or near (32 units only: the method before v0.0.41). Part of the actor stages' cache keys (AMIWIND_ACTOR_SEARCH)")
    from build_exclusions import add_options as add_exclusion_options
    add_exclusion_options(p)
    add_with_video_group(p)  # --with-video .. --no-cell-progress
    p.add_argument('--live-tracker', nargs='?', const='file', choices=('file', 'server'), default=None,
                   help='Follow a CHIM build on the Toolkit map while it runs. file (default when no value is given): no server, a '
                        'static page in BUILD/toolkit/live that refreshes itself; server: a small local web server on 127.0.0.1 '
                        'only, read-only, stopped with the build. Guided builds ask once; other builds are off unless given')
    p.add_argument('--no-live-tracker', dest='tracker_declined', action='store_true', help='Do not offer or start the live build tracker')
    p.add_argument('--keep-tracker', action='store_true',
                   help='Keep the live tracker server running after the build until you press Enter (never left running unattended)')
    p.add_argument('--report', action='store_true',
                   help='Also write the build report logs/BUILD-REPORT-<run>.txt in the workspace when the build passes '
                        'or is cancelled, or when a --check or --plan stops on an error. A failed build always writes '
                        'it: what failed, every setting, the versions, the game data, the stage plan and the stage log '
                        'in one file that stays on this computer (tools/build_report.py)')
    add_no_harvest_group(p)  # --no-harvest .. --map-budget-policy
    from vis_options import VIS_MODES, DEFAULT_VIS_MODE
    p.add_argument('--vis', '--vis-mode', dest='vis_mode', choices=VIS_MODES, default=DEFAULT_VIS_MODE,
                   help='Map compiler vis pass for every converted map: fast (default; portal flood only, '
                        'outputs unchanged) or full (full portal flow, slower). vis threads follow --jobs. '
                        'See docs/performance/TOWN-VISIBILITY.md')
    from town_config import extra_towns as offered_towns, shipped_extra_towns
    # A registry row with "blocked": reason is configured but fails a limit; it
    # stays in the table (stable save IDs) and is not offered here. A row with
    # "shipped_since" is part of the release and built by default
    # (BUILD-EXTRA-TOWN-OPTIN-32); --extra-town adds the others.
    # A shipped row with "withdrawn": reason is left out of default builds (owner
    # decision) and offered here again like a town not shipped yet.
    extra_towns, shipped_towns = offered_towns(), shipped_extra_towns()
    p.add_argument('--extra-town', action='append', default=[], choices=extra_towns, metavar='TOWN',
                   help='Also import this town from config/towns.json (towns not shipped yet: '
                        + (', '.join(t for t in extra_towns if t not in shipped_towns) or 'none')
                        + '; shipped towns, ' + (', '.join(shipped_towns) or 'none')
                        + ', are built by default and need no option). See docs/TOWN_IMPORT.md.' + ' ' + retired_flags.vivec_help())
    p.add_argument('--no-extra-town', action='append', default=[], choices=shipped_towns, metavar='TOWN',
                   help='DEBUGGING ONLY: leave out this shipped town (' + (', '.join(shipped_towns) or 'none')
                        + '), which every default build makes; such an image does not match a release')
    p.add_argument('--only-core-towns', action='store_true',
                   help='DEBUGGING ONLY: build Seyda Neen and Balmora only, without the shipped towns ('
                        + (', '.join(shipped_towns) or 'none') + ') or any --extra-town; such an image does '
                        'not match a release')
    add_media_catalogue_group(p)  # --media-catalogue .. --chim-regions-status
    from map_files import DEFAULT_FRAME_EXT as FRAME_EXT_DEFAULT
    p.add_argument('--chim-region-rows', choices=('game-data', 'legacy'), default=None,
                   help='Where a CHIM region frame map takes its worldspawn and player start from: game-data (default: '
                        'the open-world worldspawn and the start on the frame own ground; the legacy map of the cell is '
                        'not read, docs/BUILD_MANIFEST.md) or legacy (the OLD METHOD, kept selectable: copied from the '
                        'compiled legacy open-world map of the cell)')
    p.add_argument('--chim-frame-ext', choices=('chim', 'bsp'), default=FRAME_EXT_DEFAULT,
                   help='File extension of CHIM frame maps: chim (default: <name>.chim in the maps folder, the '
                        'CHIM map format, a modified BSP that is not a playable map without its CHIM world) or bsp '
                        '(the OLD METHOD, kept selectable: region frames then replace the cell map under the Quake '
                        'map name vfNNNN.bsp). The engine finds either (docs/chim/WORLD_FORMAT.md "Frame maps")')
    add_legacy_area_group(p)  # --legacy-area .. --chim-draw-distance
    from miniwind_presets import add_options as add_miniwind_preset_options
    add_miniwind_preset_options(p)
    add_direct_to_game_map_group(p)  # --direct-to-game-map .. --miniwind-boot
    halloween_cast.add_options(p)
    add_quick_character_group(p)  # --quick-character .. --no-skip-census
    from hidden_surface_build import add_options as add_hidden_surface_options
    add_hidden_surface_options(p)
    from exterior_sky_build import add_options as add_exterior_sky_options
    add_exterior_sky_options(p)
    from world_bounds import add_option as add_world_bounds_option
    add_world_bounds_option(p)
    from chim_crossing import add_option as add_chim_crossing_option
    add_chim_crossing_option(p)
    from prepare_player_view import add_options as add_player_view_options
    add_player_view_options(p)
    p.add_argument('--estimate-world', type=Path, metavar='OUT',
                   help='Estimate every world map (heap, BSP limits, entities) from --data-files into OUT, '
                        'without converting; then exit. See docs/WORLD_ESTIMATE.md')
    p.add_argument('--estimate-sample', type=int, default=0, metavar='N',
                   help='With --estimate-world: also convert N stratified maps and report the estimate error '
                        '(uses --quake-tools and --sdk)')
    from scenery_reduce import add_options as add_scenery_reduce_options
    add_scenery_reduce_options(p)
    add_jobs(p)
    add_serial_stages_group(p)  # --serial-stages .. --resource-check
    add_font_options(p)
    add_disk_layout_options(p)
    import npc_lod
    npc_lod.add_options(p)
    add_builder_options(p, shipped=True)
    add_heap_options(p)
    # Engine profile (docs/ENGINE_PROFILES.md): c (default) or upstream; EXPERIMENTAL overrides.
    import engine_profile
    engine_profile.add_options(p)
    return p


def ask(value, prompt, interactive):
    if value is not None:
        return value
    if interactive:
        return input(prompt + ": ").strip() or None
    return None


def detected_sdk(args):
    """Find the SDK installed by our setup command, without writing anything."""
    candidate = ensure_external(args.tools_dir / "sdk", "SDK")
    assembler = executable_path(args.vasm or candidate / "bin/vasmm68k_mot")
    required = (executable_path(candidate / "bin/m68k-amigaos-gcc"), assembler,
                candidate / "m68k-amigaos/ndk-include/exec/exec_lib.i")
    return candidate if all(path.is_file() for path in required) else None


def select_sdk(args, interactive=False, game_data=None, install_requested=False):
    """Downloads require explicit selection and consent; plans never fetch."""
    if args.sdk:
        return ensure_external(args.sdk, "SDK")
    found = detected_sdk(args)
    if found:
        print(f"Using installed Amiga SDK: {found}")
        return found

    if host_name() == 'windows':
        raise ValueError('Windows SDK download is not implemented. Select an installed Windows SDK '
                         'with --sdk; use --host-plan and docs/WINDOWS_BUILD_ROADMAP.md.')

    from fetch_toolchain import SPEC, fetch
    destination = ensure_external(args.tools_dir / "sdk", "SDK download directory")
    command = [sys.executable, str(ROOT / "tools/fetch_toolchain.py"),
               "--out", str(destination)]
    print("Amiga SDK not configured. It provides the Amiga cross-compiler and assembler.")
    print(f"Pinned download: {SPEC['release']}, {SPEC['bytes']:,} bytes; size and SHA-256 checked before extraction.")
    print("SDK release page: https://github.com/AmigaPorts/m68k-amigaos-gcc/releases/tag/" + SPEC['release'])
    print("Source: " + SPEC['url'])
    print(f"Destination: {destination}")
    available = not destination.exists() and not destination.is_symlink()
    if available:
        print("Standalone SDK download command (no APT or pip installation):")
        print("  " + shlex.join(command))
    else:
        print("This destination already exists but is not a complete SDK; it will not be overwritten.")
        print("Select an existing SDK with --sdk, or choose a new --tools-dir for setup.")
    if install_requested and (args.plan or args.check):
        print("SDK setup preview only. No download or directory creation performed.")
        return None
    if args.plan:
        print("Plan mode never downloads; use the standalone command separately.")
    elif args.check:
        print("This is a prerequisite check. Only choosing 'install' and confirming will write SDK files; no build will run.")
    prompt = "SDK root, 'install' to download" if available and not args.plan else "Existing AmigaPorts SDK root"
    raw = 'install' if install_requested else ask(None, prompt + " (Enter to report missing)", interactive)
    if not raw:
        return None
    if raw.casefold() != 'install':
        return ensure_external(raw, "SDK")
    if args.plan or not available:
        print("SDK download unavailable in this mode or destination. Use the setup guidance above.")
        return None
    if game_data and (inside(destination, game_data) or inside(game_data, destination)):
        raise ValueError("Keep the SDK download directory separate from the game installation")
    if input("Download and extract this SDK now? [y/N] ").strip().casefold() in ("y", "yes"):
        try:
            fetch(destination)
        except tarfile.TarError as exc:
            raise ValueError(f"SDK extraction failed: {exc}") from exc
        return destination
    print("SDK download declined. No SDK files created.")
    return None


def gog_installation():
    if not (sys.platform == "win32" or is_wsl()):
        return None
    try:
        root = installed_game_path(r"C:\GOG Games\Morrowind")
        data = resolve_data_files(root)
        if input_check.matches_core(data):
            return root
    except (OSError, ValueError):
        pass
    return None


def game_input(value, interactive):
    if value is not None:
        return value
    if not interactive:
        return None
    print("Use your installed Morrowind files. Store pages:")
    print("  GOG: https://www.gog.com/en/game/the_elder_scrolls_iii_morrowind_goty_edition")
    print("  Steam: https://store.steampowered.com/app/22320/The_Elder_Scrolls_III_Morrowind_Game_of_the_Year_Edition/")
    print("Host: " + ("WSL" if is_wsl() else sys.platform))
    if sys.platform == "win32" or is_wsl():
        print(r"Checking C:\GOG Games\Morrowind for the reference core file sizes and SHA-256 hashes...", flush=True)
    candidate = gog_installation()
    if candidate:
        print(f"Found a matching GOG installation: {candidate}")
        print("Morrowind.esm and Morrowind.bsa match reference sizes and SHA-256 hashes; full input checks follow.")
        if input("Use this installation? [Y/n] ").strip().casefold() in ("", "y", "yes"):
            return candidate
    else:
        print("No matching default GOG installation detected. Select your installed game folder; another edition/location may still be usable.")
    return input("Morrowind installation root (or Data Files directory): ").strip() or None


def choose_installation(candidates):
    print("Multiple candidate installations found; choose the one to validate:")
    for number, path in enumerate(candidates, 1):
        print(f"  {number}. {path}")
    while True:
        answer = input("Installation number (Enter to cancel): ").strip()
        if not answer:
            raise ValueError("No installation selected; rerun with --data-files pointing to the desired folder")
        if answer.isdigit() and 1 <= int(answer) <= len(candidates):
            return candidates[int(answer)-1]
        print(f"Enter a number from 1 to {len(candidates)}.")


def executable(value, label, errors):
    found = find_executable(value)
    if not found:
        errors.append(f"{label}: executable not found ({value or 'not supplied'})")
        return None
    return str(Path(found).resolve())


def dependencies_first(args, argv, interactive):
    """Every dependency of an image build, before anything reads its game data, a cache or a model
    (tools/build_dependencies.py, BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75). With --autoinstall the setup into the
    builder's own environment runs first (and the build starts again in it when it installed Python packages); without
    it the builder's own environment is taken when there is one, and in an interactive terminal on Linux a missing
    dependency is offered for installation once. Anything still missing stops the build with one block
    (build_dependencies.Stop). True: the build goes on; False: an --autoinstall --plan preview, the build ends here.
    Other modes (an asset-free dry run, the setup and inventory modes) keep their own checks."""
    if (args.stage != 'aga' or args.dry_run or args.check_inputs or args.versions or args.install_dependencies
            or args.install_sdk or args.estimate_world):
        return True
    from setup_build import proposal, setup, use_environment
    use_environment(args, argv)
    began = time.monotonic()
    note = None
    if args.autoinstall:
        args.sdk = args.sdk or detected_sdk(args)
        if args.data_files:
            args.data_files = installed_game_path(args.data_files).expanduser().resolve()
        if not setup(args, argv, interactive=interactive, preview=args.plan):
            if args.plan:
                return False
            missing, notes = build_dependencies.check(args)
            if not missing:
                raise ValueError('Dependency setup was not accepted; build stopped before conversion')
            raise build_dependencies.Stop(build_dependencies.block(
                missing, args, argv, notes, 'The setup was not accepted, so nothing was installed.'), missing)
        args.sdk = args.sdk or detected_sdk(args)       # an SDK the setup has just installed
        note = 'The setup (--autoinstall) ran: it does not install what is listed above.'
    missing, notes = build_dependencies.check(args)
    if missing and not args.autoinstall and interactive and sys.platform == 'linux' and not args.plan:
        # the simple build: one question, the same setup as --autoinstall into the builder's own environment
        args.sdk = args.sdk or detected_sdk(args)
        try:
            commands = proposal(args)[0]
        except ValueError as error:
            commands, note = [], 'The builder cannot install them itself here: %s' % error
        if commands:
            print('Missing build dependencies: %s.' % ', '.join(row.name for row in missing), flush=True)
            print('The builder can install them now (the same setup as --autoinstall).', flush=True)
            if setup(args, argv, interactive=True):
                args.sdk = args.sdk or detected_sdk(args)
                missing, notes = build_dependencies.check(args)
                note = 'The setup ran: it does not install what is listed above.'
            else:
                note = 'The setup was declined, so nothing was installed.'
        elif note is None:
            note = 'The builder cannot install these itself: install them by hand as below.'
    if missing:
        raise build_dependencies.Stop(build_dependencies.block(missing, args, argv, notes, note), missing)
    args.dependency_record = {'packages': len(build_dependencies.PACKAGES), 'notes': notes,
                              'seconds': round(time.monotonic() - began, 3)}
    print(build_dependencies.passed_line(notes, time.monotonic() - began), flush=True)
    # The toolchain against its reference, before anything reads the game data (tools/toolchain_parity.py,
    # TOOLCHAIN-PARITY-NOT-CHECKED-AT-START-76): every difference stops the build with its fix, unless the
    # private-test waiver, which marks the build, its image and its report as not reference.
    import toolchain_parity
    args.toolchain_record = toolchain_parity.check(args, log=lambda line: print(line, flush=True))
    if args.toolchain_record['status'] != 'reference':
        from project_version import require_private_test_version
        require_private_test_version(VERSION, [toolchain_parity.OPTION])
    return True


def prepare_dependencies(args, interactive):
    if getattr(args, 'dependency_record', None) is not None:
        return      # checked, and with --autoinstall set up, at the build's start (dependencies_first)
    if args.autoinstall or (interactive and sys.platform == 'linux' and not args.plan):
        from setup_build import setup
        if not args.sdk:
            args.sdk = detected_sdk(args)
        if not setup(args, getattr(args, '_argv', []), interactive=interactive):
            raise ValueError('Dependency setup was not accepted; build stopped before conversion')
        if not args.sdk:
            args.sdk = detected_sdk(args)


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def prerequisites(args, interactive=False):
    errors, tools = [], {}
    args.workspace = ensure_external(args.workspace, "build workspace")
    raw = game_input(args.data_files, interactive)
    data = None
    if raw:
        try:
            print("Checking the installed file tree, containers and reference SHA-256 hashes...", flush=True)
            with Progress("Verifying game files, containers and reference hashes"):
                args.input_report = input_check.inspect(raw, args.stage, args.allow_data_differences,
                                                       notify=print, choose=choose_installation if interactive else None,
                                                       hasher=input_lock(args), expansions=expansion_selection(args))
            input_check.display(args.input_report)
            errors.extend(args.input_report["errors"])
            data = Path(args.input_report["data_files"])
            args.known_game_data = check_known_game_data(args, data)
            if inside(args.workspace, data) or inside(data, args.workspace):
                errors.append("Use an output workspace separate from the game installation, not its parent or child")
        except (OSError, ValueError) as exc:
            errors.append(str(exc))
    else:
        errors.append("Supply --data-files '/path/to/Morrowind/Data Files'")
    if errors:
        raise ValueError("Game inputs need attention before tool setup:\n  - " + "\n  - ".join(errors))
    args.data_files = data
    exterior_checklist = None
    if not getattr(args, 'dry_run', False) and args.stage == 'aga' and not getattr(args, 'miniwind', False):
        import exterior_plan
        from chim.regions import decode_cells
        # the selected masters, merged in load order, as the world survey reads them (EXTERIOR-PLAN-MASTER-LAYERS-66):
        # the base game file alone with --no-dlc, so the base world's checklist is unchanged
        cells, master_sha = exterior_plan.selected_cells(
            args.data_files, (getattr(args, 'expansion_layers', None) or {}).get('masters') or ('Morrowind.esm',))
        selected = decode_cells(getattr(args, 'chim_regions_cells', None) or '')
        if selected and (getattr(args, 'chim_region_rows', None) or 'game-data') != 'game-data':
            raise ValueError('Full builds require CHIM rows from game data: no duplicate legacy conversion')
        # the CHIM region cells outside the base game's grid (the cells an expansion adds to the shared grid): rows of
        # their own after every existing one; none with the base game alone. Mournhold's districts are never among
        # them: they are the module tribunal-mournhold's own world (resolve_tribunal_mournhold)
        args.layer_cells = exterior_plan.layer_cells(
            selected, args.data_files, (getattr(args, 'expansion_layers', None) or {}).get('masters'))
        exterior_checklist = exterior_plan.make(cells, selected,
            exterior_plan.town_cores(chim_native_towns(args, args.builder_options)), master_sha,
            ocean_cells=[c for c, kind in selected.items() if kind == 'ocean'], layer_cells=args.layer_cells)
        print('Exterior checklist before conversion: ' + ', '.join(
            '%d %s' % (n, kind) for kind, n in exterior_checklist['summary'].items()), flush=True)
    args.exterior_checklist = exterior_checklist
    if args.stage == "aga":
        prepare_dependencies(args, interactive)
        for package in build_dependencies.PACKAGES:      # the one list (checked first by dependencies_first)
            if importlib.util.find_spec(package.module) is None:
                errors.append(f"Python dependency missing: {package.requirement} (needed for {package.needed_for}); "
                              "use this Python environment's pip")
        if not errors and not args.plan:
            try:
                with Progress('Checking the PyFFI TES3 reader'):
                    from prepare_scenery import check_nif_reader
                    check_nif_reader()
            except (ImportError, AttributeError, ValueError, OSError) as exc:
                errors.append(f'PyFFI reader check failed: {exc}. Run --autoinstall to install required Python dependencies, including setuptools; see docs/BUILD_DEPENDENCIES.md')
        if errors:
            raise ValueError('Python conversion dependencies need attention:\n  - ' + '\n  - '.join(errors))
        for name in ("make",):
            tools[name] = executable(name, name, errors)
        for name in ("ffmpeg", "xdftool", "rdbtool"):
            tools[name] = executable(getattr(args, name), name, errors)
        sdk = select_sdk(args, interactive, game_data=data)
        if sdk:
            args.sdk = ensure_external(sdk, "SDK")
            tools["m68k-amigaos-gcc"] = executable(args.sdk / "bin/m68k-amigaos-gcc", "m68k-amigaos-gcc", errors)
            tools["vasmm68k_mot"] = executable(args.vasm or args.sdk / "bin/vasmm68k_mot", "vasmm68k_mot", errors)
            if not (args.sdk / "m68k-amigaos/ndk-include/exec/exec_lib.i").is_file():
                errors.append("SDK NDK includes missing: m68k-amigaos/ndk-include/exec/exec_lib.i")
        else:
            errors.append("Amiga SDK missing: use the download command above or supply --sdk /path/to/sdk")
        try:
            runtime_sources()
        except (OSError, ValueError) as exc:
            errors.append(str(exc))
        archive = args.upstream_archive
        if archive:
            args.upstream_archive = ensure_external(archive, "upstream source archive")
            if not args.upstream_archive.is_file() or sha256(args.upstream_archive) != UPSTREAM_SHA256:
                errors.append(f"AmiQuake archive must match SHA-256 {UPSTREAM_SHA256}")
        if interactive:
            print("Map tools: https://github.com/ericwa/ericw-tools/releases/tag/v0.18.1")
        tool_dir = build_versions.find_quake_tools(args)
        if not tool_dir and not all(shutil.which(name) for name in ('qbsp', 'vis', 'light')):
            tool_dir = ask(args.quake_tools, "ericw-tools bin directory (blank to use PATH)", interactive)
        for name in ("qbsp", "vis", "light"):
            value = Path(tool_dir).expanduser() / name if tool_dir else name
            tools[name] = executable(value, name, errors)
        qcc = build_versions.find_qcc(args)
        if not qcc:
            print("QuakeC compiler missing. Ubuntu/Debian package: sudo apt-get install fteqcc")
            print("FTEQCC: https://fte.triptohell.info/ | Reference compiler: https://github.com/id-Software/Quake-Tools")
            qcc = ask(args.qcc, "QuakeC compiler path (qcc-host, qcc or fteqcc)", interactive)
        tools["qcc"] = executable(qcc, "QuakeC compiler", errors)
        if tools["qcc"] and not args.plan:
            print(f"Checking QuakeC compilation with {tools['qcc']} (temporary files only)...", flush=True)
            try:
                check_quakec(tools['qcc'], args.hands)
                print("  [ok] AmiWind QuakeC compiled; program version and system-variable CRC match the engine.")
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                errors.append(f"QuakeC compile check failed: {exc}")
        try:
            args.fallback_font = fallback_font(args.fallback_font, args.tools_dir)
            tools['console-font'] = str(args.fallback_font)
        except ValueError as exc:
            errors.append(str(exc))
    args.version_report = build_versions.report(args, tools) if args.stage == "aga" else []
    if errors:
        raise ValueError("Prerequisites need attention:\n  - " + "\n  - ".join(errors) + "\nSee docs/LINUX_BUILD.md.")
    args.data_files = data
    return tools


def dry_run_prerequisites(args, interactive=False):
    errors, tools = [], {}
    args.workspace = ensure_external(args.workspace, "build workspace")
    if args.data_files:
        raise ValueError("The asset-free --dry-run does not accept --data-files")
    prepare_dependencies(args, interactive)
    sdk = select_sdk(args, interactive)
    if not sdk:
        raise ValueError("Amiga SDK missing: use the download command above or supply --sdk for the asset-free native compile")
    args.sdk = ensure_external(sdk, "SDK")
    for name, value in (("make", "make"), ("m68k-amigaos-gcc", args.sdk / "bin/m68k-amigaos-gcc"),
                        ("vasmm68k_mot", args.vasm or args.sdk / "bin/vasmm68k_mot")):
        tools[name] = executable(value, name, errors)
    if importlib.util.find_spec("amitools") is None:
        errors.append("Python dependency missing: amitools==0.8.1")
    if not (args.sdk / "m68k-amigaos/ndk-include/exec/exec_lib.i").is_file():
        errors.append("SDK NDK includes are missing")
    runtime_sources()
    args.version_report = build_versions.report(args, tools)
    if errors:
        raise ValueError("Dry-run prerequisites need attention:\n  - " + "\n  - ".join(errors))
    return tools


def engine_profile_arguments(args):
    import engine_profile
    return engine_profile.cli_arguments(args)


def serial_link_arguments(args):
    """The engine stage's --serial-link out for the minimal engine; nothing for the default (the link compiled in)."""
    return ["--serial-link", "out"] if getattr(args, "serial_link", "in") == "out" else []


def resolve_serial_link(args):
    """The serial debug link's choice (--serial-link, docs/EXPERIMENTAL-SERIAL.md) for the build record: in (the
    default: compiled in, closed until a local step sets its level) or out (the minimal engine). The retired
    --engine-experiment serialdebug asked for the link, so it conflicts with out."""
    link = getattr(args, "serial_link", None) or "in"
    if link == "out" and "serialdebug" in (getattr(args, "engine_experiment", None) or []):
        raise ValueError("--serial-link out conflicts with --engine-experiment serialdebug (the link compiled in)")
    return {"link": link, "selected_by": "--serial-link" if link != "in" else "shipped default"}


def engine_profile_record(args):
    import engine_profile
    return engine_profile.from_args(args)


def dry_run_commands(args, run):
    common = ["--sdk", str(args.sdk)] + (["--vasm", str(args.vasm)] if args.vasm else [])
    binary = run / "engine" / RUNTIME_BUILD_DIR / "build/AmiQuakeGCC"
    return [
        ("engine", [sys.executable, str(ROOT / "tools/build_aga.py"), "engine", *common,
                    "--out", str(run / "engine"), "--hands", args.hands, "--jobs", str(resolve_jobs(args.jobs)),
                    *engine_profile_arguments(args), *serial_link_arguments(args)]),
        ("dry-run-image", [sys.executable, str(ROOT / "tools/build_dry_run.py"), *common,
                           "--engine", str(binary), "--out", str(run / "image"),
                           *(["--kickstart-file", str(args.kickstart_file)] if getattr(args,"kickstart_file",None) else []),
                           *(["--amiga-libs", str(args.amiga_libs), "--amiga-libs-policy", getattr(args, "amiga_libs_policy", "warn")]
                             if getattr(args,"amiga_libs",None) else [])]),
    ]


def world_layout_ceiling():
    """Fixed survey ceiling of the recorded world layout (BUILD-WORLD-LAYOUT-DRIFT-32)."""
    layout = json.loads((ROOT / "config/world-region-refinements.json").read_text(encoding="utf-8"))
    return layout["survey_source_triangle_limit"]


def world_flora_status(args):
    """World flora (trees and grass) in this build: (built, status).

    Built by default in every real AGA image build, like the NPC gallery: every
    release since v0.0.28 ships it (BUILD-FLORA-OPTIN-32). Only explicit
    --no-tree-sprites (debugging only) removes it. Asset-free dry runs,
    terrain-only builds and the rc3 image recovery (which predates flora)
    make no image with flora.
    """
    if getattr(args, 'dry_run', False):
        return False, 'asset-free'
    if getattr(args, 'stage', 'aga') != 'aga':
        return False, 'not applicable (terrain stage)'
    if getattr(args, 'recover_image_from', None):
        return False, 'not part of the rc3 image recovery'
    if getattr(args, 'no_tree_sprites', False):
        return False, 'disabled by --no-tree-sprites'
    if getattr(args, 'miniwind', False):
        return False, 'not built (--miniwind: world flora needs the open-world terrain)'
    return True, 'enabled'


def hand_catalog_status(args):
    """Per-race first-person hands in this build: (built, status).

    Every release since v0.0.29 ships the catalogue (progs/hands/*.mdl,
    gfx/hand-models.awh, gfx/hand-torch.awt); it was made outside the builder
    until BUILD-HANDS-NOT-BUILT-32. Built in every real AGA image build with
    3D hands; sprite hands, asset-free dry runs, terrain-only builds and the
    rc3 image recovery (which predates it) make none.
    """
    if getattr(args, 'dry_run', False):
        return False, 'asset-free'
    if getattr(args, 'stage', 'aga') != 'aga':
        return False, 'not applicable (terrain stage)'
    if getattr(args, 'recover_image_from', None):
        return False, 'not part of the rc3 image recovery'
    if getattr(args, 'hands', '3d') != '3d':
        return False, 'not applicable (sprite hands)'
    return True, 'enabled'


def hand_catalog_steps(args, tool, run, jobs=None):
    """The catalogue step and its image option (BUILD-HANDS-NOT-BUILT-32).

    Converted against the runtime palette the image step derives from the
    scene palette (UI bank reserved), with the authored source topology:
    byte-identical to what v0.0.31 shipped.
    """
    step = ('hand-catalog', tool('prepare_hand_catalog.py', '--data-files', args.data_files,
            '--palette', run / 'intro-scene/id1/gfx/palette.lmp', '--runtime-palette',
            '--topology', 'source', '--out', run / 'hand-catalog', '--jobs', resolve_jobs(args.jobs if jobs is None else jobs)))
    return step, ['--hand-catalog', str(run / 'hand-catalog')]


def mwscript_status(args):
    """The compiled game scripts (id1/mwscript.awm) in this build: (built, status).

    Every real AGA image build compiles them (docs/MWSCRIPT_BYTECODE.md): one unit of a few seconds,
    reused from the pool when its inputs are unchanged. The engine runs them with aw_mwscript on
    (default on since v0.0.57; dbg mwscript off). Asset-free dry runs, terrain-only builds and the rc3 image recovery
    make none."""
    if getattr(args, 'dry_run', False):
        return False, 'asset-free'
    if getattr(args, 'stage', 'aga') != 'aga':
        return False, 'not applicable (terrain stage)'
    if getattr(args, 'recover_image_from', None):
        return False, 'not part of the rc3 image recovery'
    if getattr(args, 'builder', 'chim') == 'legacy':
        return False, 'not part of the legacy builder (kept unchanged for A/B regression tests)'
    return True, 'enabled (engine switch aw_mwscript, on by default; dbg mwscript off)'


def mwscript_steps(args, tool, run):
    """The mwscript step and its image option: every script compiled against the media stage's catalogue and the
    soundtrack (sounds by index, no audio copied)."""
    step = ('mwscript', tool('prepare_mwscript.py', '--data-files', args.data_files, '--media', run / 'media',
                             '--music', run / 'music', '--out', run / 'mwscript', *media_file_cache(args, run, 'mwscript')))
    return step, ['--mwscript', str(run / 'mwscript')]


def focus_status(args):
    """The focus table (id1/focus.awf, FOCUS-BOX-58) in this build: (built, status). A stage of its own beside the
    others (no stage's input or key changes): every real AGA image build makes it, as the compiled scripts."""
    built, status = mwscript_status(args)
    return built, ('enabled (the framed box of placed items, actors and doors in rooms)' if built else status)


def focus_steps(args, tool, run):
    """The focus stage and its image option: every interior placement's name, weight, value and owner."""
    step = ('focus', tool('prepare_focus.py', '--data-files', args.data_files, '--out', run / 'focus'))
    return step, ['--focus', str(run / 'focus')]


def books_steps(args, tool, run):
    """The book texts stage and its image option (BOOK-READER-58): the readable books' texts, read on demand by the
    reader; a stage of its own, depending on nothing, so no other stage's key changes."""
    step = ('books', tool('prepare_books.py', '--data-files', args.data_files, '--out', run / 'books'))
    return step, ['--books', str(run / 'books')]


def items_index_steps(args, tool, run):
    """The items index stage (ITEMS-INDEX-57): every placed item the player can pick up, by cell, kind and owner
    (tools/items_index.py build). Game data only, keyed by content; a build output, not an image input."""
    return ('items-index', tool('items_index.py', 'build', '--data-files', args.data_files,
                                '--out', run / 'items-index'))


def game_map_steps(args, tool, run, jobs):
    """The Toolkit Map's stage (tools/game_map.py stage; docs/TOOLKIT_MAP.md): the map of the player's own game files
    (tiles, heights, water, place names, placed objects) for the Toolkit's Map page; a build output, never an image
    input and never shipped. The game data only, so it starts with the first stages (tools/build_parallel.py
    DEPENDENCIES); it never fails the build: without the game files "no game data, no map", and a failure is written to
    RUN/game-map/game-map-status.json. Its cache in the workspace, keyed by the content of its inputs, makes the same
    map again in about a second, hard-linked into the run."""
    return ('game-map', tool('game_map.py', 'stage', '--data-files', args.data_files, '--out', run / 'game-map',
                             '--cache', args.workspace / 'cache/game-map-v1', '--jobs', jobs))


def install_ini(data_files):
    """The install's Morrowind.ini (the class questions, CHARGEN-CENSUS-57), beside Data Files or in it; None when
    the install has none (a game data folder copied alone)."""
    try:
        data = resolve_data_files(Path(data_files))
    except (OSError, ValueError):
        return None
    for folder in (data, data.parent):
        found = child_ci(folder, 'Morrowind.ini', required=False)
        if found is not None and found.is_file():
            return found
    return None


def chargen_steps(args, tool, run, tools=None):
    """The class questions stage and its image option (CHARGEN-CENSUS-57): a stage of its own beside the others,
    depending on nothing, so no other stage's key changes; the ini is named on its command line and hashed.
    CHARGEN-CLASS-CHOICE-NOT-ORIGINAL-71: it reads the game data too (the class windows' texts from the master, each
    question's voice line converted with the build's ffmpeg)."""
    ini = install_ini(args.data_files)
    ffmpeg = ['--ffmpeg', tools['ffmpeg']] if tools and tools.get('ffmpeg') else []
    step = ('chargen', tool('prepare_chargen.py', *(['--ini', ini] if ini else []), '--data-files', args.data_files,
                            *ffmpeg, '--out', run / 'chargen'))
    return step, ['--chargen', str(run / 'chargen')]


def item_model_steps(args, tool, run, jobs=None):
    """The item model table stage and its image option (ITEM-WORLD-MODELS-58): every carriable item's world model,
    one per distinct mesh, keyed by the mesh path, on the census palette; a stage of its own after the census, so no
    other stage's key changes; each mesh's result is cached on its own (pass cache)."""
    step = ('item-models', tool('prepare_item_models.py', '--data-files', args.data_files,
                                '--palette', run / 'intro-scene/id1/gfx/palette.lmp', '--out', run / 'item-models',
                                '--jobs', resolve_jobs(args.jobs if jobs is None else jobs)))
    return step, ['--item-models', str(run / 'item-models')]


def actor_methods_steps(args, tool, run, jobs, steps):
    """STEPS with the actor-methods stage before the image (TEST BUILDS ONLY, --actor-methods; MESH-SEAM-METHOD-62):
    the actor library's listed models baked again by each named reduction method (tools/actor_methods.py), and the
    image installing that stage's output as the actor library (its own files plus methods/N/<model>), so the image
    step needs no option of its own. The method numbers are checked here, before any stage runs."""
    import actor_methods
    methods = actor_methods.parse_methods(args.actor_methods)
    models = getattr(args, 'actor_methods_models', None) or 'listed'
    image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
    steps = list(steps)
    # a resident named (resident:<record id>, the set 'cases'): actor_methods_residents adds the resident stages once
    # the room batches are planned
    steps.insert(image_index, ('actor-methods', tool(
        'actor_methods.py', '--data-files', args.data_files, '--palette', run / 'intro-scene/id1/gfx/palette.lmp',
        '--library', run / 'actor-library', '--methods', ','.join(str(m) for m in methods),
        '--models', models, '--out', run / 'actor-methods', '--jobs', jobs)))
    out = []
    for name, command in steps:
        if name == 'image':
            command = list(command)
            at = [str(part) for part in command].index('--actor-library')
            command[at + 1] = str(run / 'actor-methods')
        out.append((name, command))
    return out


def actor_methods_residents(args, steps, run):
    """STEPS with the actor-methods stage reading the resident stages (--residents RUN/<folder>) when its model names
    name a resident (resident:<record id>, the set 'cases'; MESH-SEAM-METHOD-62): the room batches' folder first, then
    the opening's (intro-scene, whose resident records the area stage writes), each only when the plan has the stage
    that writes it (actor_methods.RESIDENT_STAGES; tools/build_parallel.py stage_dependencies makes the stage wait for
    them). Called after room_batch_commands: the room batches stage is planned there, after actor_methods_steps."""
    import actor_methods
    names = {name for name, _ in steps}
    if 'actor-methods' not in names or \
            not actor_methods.names_residents(getattr(args, 'actor_methods_models', None) or 'listed'):
        return steps
    extra = [part for folder, waits in actor_methods.RESIDENT_STAGES.items() if waits[0] in names
             for part in ('--residents', str(run / folder))]
    return [(name, list(command) + extra if name == 'actor-methods' else command) for name, command in steps]


def harvest_status(args):
    """Harvestable mushrooms in this build: (built, status).

    Every release since v0.0.29 ships them (id1/harvest-*.txt,
    progs/harvest/*.mdl); they were made outside the builder until
    BUILD-HARVEST-NOT-BUILT-32. Built in every real AGA image build; only
    explicit --no-harvest (debugging only) removes them. Asset-free dry runs,
    terrain-only builds and the rc3 image recovery (which predates it) make none.
    """
    if getattr(args, 'dry_run', False):
        return False, 'asset-free'
    if getattr(args, 'stage', 'aga') != 'aga':
        return False, 'not applicable (terrain stage)'
    if getattr(args, 'recover_image_from', None):
        return False, 'not part of the rc3 image recovery'
    if getattr(args, 'no_harvest', False):
        return False, 'disabled by --no-harvest'
    return True, 'enabled'


def harvest_steps(args, tool, run, jobs):
    """The harvest step and its image option (BUILD-HARVEST-NOT-BUILT-32).

    Shared mushroom models against the runtime palette (the scene palette after
    the census) and every original exterior placement plus, by default, every
    representable interior one (--harvest-interiors, HARVEST-INTERIOR-PICK-47);
    the image step derives
    the per-map plan from the maps it ships, gates and admits them.
    """
    step = ('harvest', tool('harvest_build.py', 'prepare', '--data-files', args.data_files,
            '--palette', run / 'intro-scene/id1/gfx/palette.lmp', '--out', run / 'harvest',
            *(['--interiors', 'off'] if getattr(args, 'harvest_interiors', 'on') == 'off' else []),
            '--jobs', jobs))
    return step, ['--harvest', str(run / 'harvest')]


def town_selection(args):
    """The towns after Seyda and Balmora this build imports (BUILD-EXTRA-TOWN-OPTIN-32).

    Every town config/towns.json marks "shipped_since" is part of the release
    and imported by every real AGA build (the Vivec Arena since v0.0.32), in
    table order; --extra-town adds towns not shipped yet, in command order.
    Only the debugging opt-outs --no-extra-town TOWN and --only-core-towns
    leave a shipped town out. Asset-free dry runs, terrain-only builds and the
    rc3 image recovery (which predates extra towns) import none.

    Returns {'towns': [...], 'shipped': [...], 'left_out': [...], 'status': text};
    contradictory options raise ValueError.
    """
    from town_config import shipped_extra_towns
    shipped = shipped_extra_towns()
    requested = list(dict.fromkeys(getattr(args, 'extra_town', None) or []))
    dropped = list(dict.fromkeys(getattr(args, 'no_extra_town', None) or []))
    only_core = getattr(args, 'only_core_towns', False)
    both = [town for town in requested if town in dropped]
    if both:
        raise ValueError('--extra-town and --no-extra-town both name ' + ', '.join(both) + '; use one')
    if only_core and (requested or dropped):
        raise ValueError('--only-core-towns already leaves out every extra town; drop --extra-town/--no-extra-town')
    record = {'shipped': shipped}
    if getattr(args, 'miniwind', False):
        if requested or dropped or only_core:
            raise ValueError('--miniwind builds one town (--miniwind-town); drop --extra-town/--no-extra-town/'
                             '--only-core-towns')
        town = getattr(args, 'miniwind_town', None) or 'balmora'
        if town == 'balmora':
            return dict(record, towns=[], left_out=list(shipped),
                        status='none; left out: ' + (', '.join(shipped) or 'none') + ' (--miniwind: Balmora only)')
        left = [t for t in shipped if t != town]
        return dict(record, towns=[town], left_out=left,
                    status=town + '; left out: ' + (', '.join(left) or 'none') + ' (--miniwind-town ' + town + ')')
    if getattr(args, 'dry_run', False):
        return dict(record, towns=[], left_out=[], status='asset-free')
    if getattr(args, 'stage', 'aga') != 'aga':
        return dict(record, towns=[], left_out=[], status='not applicable (terrain stage)')
    if getattr(args, 'recover_image_from', None):
        return dict(record, towns=[], left_out=[], status='not part of the rc3 image recovery')
    left_out = list(shipped) if only_core else [town for town in shipped if town in dropped]
    towns = [town for town in shipped if town not in left_out]
    towns += [town for town in requested if town not in towns]
    parts = [', '.join(towns) or 'none']
    if left_out:
        parts.append('left out for debugging: ' + ', '.join(left_out)
                     + (' (--only-core-towns)' if only_core else ' (--no-extra-town)'))
    status = '; '.join(parts) + (' (shipped by default)' if towns and towns == shipped and not left_out else '')
    return dict(record, towns=towns, left_out=left_out, status=status)


# Legacy region-map stage of each town (tools/import_town.py): balmora, else town-<id>.
def legacy_town_stage(town):
    return 'balmora' if town == 'balmora' else 'town-' + town


def chim_native_towns(args, builder=None):
    """CHIM areas built without their legacy region-map chain (CHIM-LEGACY-CHAIN-33): every CHIM
    area, Seyda Neen included since v0.0.36-dev5 (chim_town.prepare_seyda: no region maps are cut;
    maintainer order 2026-10-11, BUILD-LEGACY-TOWN-MAPS-SHIPPED-36), except towns named with the retired
    --legacy-area and a Seyda Neen from the retired --seyda-recorded (A/B regression tests only)."""
    builder = builder or getattr(args, 'builder_options', None) or resolve_builder(args)
    if builder['builder'] != 'chim' or getattr(args, 'chim_native_towns', 'on') != 'on':
        return []  # --chim-native-towns off: RETIRED since CHIM v0.1.0 (tools/retired_flags.py)
    legacy = set(getattr(args, 'legacy_areas', None) or [])
    if getattr(args, 'seyda_recorded', None) is not None:
        legacy.add('seyda')
    return [town for town in builder['chim_areas'] if town not in legacy]


def resolve_coord_range(args):
    """The build's coordinate range (--coord-range, tools/coord_range.py), set for every stage: tools read
    AMIWIND_COORD_RANGE (set only for narrow, so a default build's stage environment is unchanged).
    --engine-experiment widecoord (the v0.0.36 spike's switch) is the wide default and conflicts with narrow."""
    import coord_range
    name = getattr(args, 'coord_range', None) or coord_range.DEFAULT
    if name == 'narrow' and 'widecoord' in (getattr(args, 'engine_experiment', None) or []):
        raise ValueError('--coord-range narrow conflicts with --engine-experiment widecoord (wide coordinates)')
    if name == coord_range.DEFAULT:
        os.environ.pop(coord_range.ENV, None)
    else:
        os.environ[coord_range.ENV] = name
    values = coord_range.RANGES[name]
    return {'range': name, 'bound': values['bound'], 'coord_bytes': values['bytes'], 'protocol': values['protocol'],
            'selected_by': '--coord-range' if name != coord_range.DEFAULT else 'shipped default'}


def resolve_surface_extent(args):
    """The surface extent limit and the surface route (--surface-extent, --surface-route, --surface-density,
    --repeat-bake; tools/surface_extent.py, ENGINE-SURFACE-EXTENT-67), set for every stage: the engine is compiled with
    the limit, the CHIM rooms route the models of config/surface-extent-models.json. Only a given option sets anything,
    so a default build's stage environment and commands are unchanged; the table is checked here, before any stage."""
    import surface_extent
    record = surface_extent.apply_args(args)
    surface_extent.load_table()
    return record


CHIM_SOL_TEST_STAGES = ('chim-sol-data', 'chim-sol')


def chim_sol_test_commands(args, steps, tool, run, tools, jobs):
    """TEST BUILDS ONLY (--chim-sol-test CELLS, DLC-BUILD-LATER): the Bloodmoon layer's CHIM frames of CELLS, built
    after the base CHIM world into their own folder run/chim-sol (the store chimsol of the layer plan) from a layered
    test data folder (tools/chim_layer_data.py: Morrowind.esm + Bloodmoon.esm, Morrowind.bsa + Bloodmoon.bsa). Both
    stages are keyed by Bloodmoon's files (build_cache.STAGE_GAME_INPUTS); no base stage reads them and the image
    does not take them, so a build with or without this option has the same base keys. Off: STEPS unchanged."""
    cells = getattr(args, 'chim_sol_test', None)
    if not cells:
        return steps
    from chim.regions import decode_cells
    decode_cells(cells)                                  # a bad cell list stops here, before any stage
    # a test image: Solstheim is only the named cells (the Solstheim module is left out, below), so never a release
    # candidate or final
    from project_version import require_private_test_version
    require_private_test_version(VERSION, ['--chim-sol-test'])
    if getattr(args, 'bloodmoon_solstheim_cells', None):
        # the Solstheim module installs its world as the store chimsol, the name this route's test world takes: two
        # chimsol stores stop the image step (tools/bloodmoon_solstheim_module.py resolve leaves the module out of a
        # --chim-sol-test build; this refuses the plan, before any stage, if both are ever in it)
        raise SystemExit('--chim-sol-test and the Solstheim build module (bloodmoon-solstheim) both make the store '
                         'chimsol: drop --chim-sol-test for a build with the module, or build the test image without '
                         'the module (a --chim-sol-test build leaves it out; --no-dlc or --dlc tribunal do too)')
    index = next(i for i, (name, _) in enumerate(steps) if name == 'chim') + 1
    palette = run / 'intro-scene/id1/gfx/palette.lmp'
    copies = getattr(args, 'chim_sol_tree_copies', 'off') or 'off'
    star = copies == 'star'
    rally = copies in ('rally', 'rally-switch')
    # --chim-sol-tree-copies star (TREES-DEPTH-56): the same chim_build arguments through tools/chim_tree_star.py;
    # switch: the original trees in run/chim-sol AND the star trees in run/chim-sol-star, which the image adds to the
    # same store as alternative models for aw_tree_crowns 1 (tools/chim/alt_models.py)
    tree_config = Path(__file__).resolve().parents[1] / 'config/tree-copies.json'
    star_entry = ('chim_tree_star.py', '--tree-star', tree_config)
    # the mesh method set and the look-only image (SOL-GLACIER-METHODS-AB-COMPARE-68): the world stage through its own
    # runner (tools/solstheim_test_world.py: units from the shared storage pool, the set, the heap gate as a report)
    method_set = getattr(args, 'chim_mesh_method_set', None)
    look_only = bool(getattr(args, 'chim_sol_test_look_only', False))
    if (star or rally) and (method_set or look_only):
        raise SystemExit('--chim-sol-tree-copies %s does not take --chim-mesh-method-set or --chim-sol-test-look-only'
                         % copies)
    if look_only:
        # frames that do not fit 32 MB are for look-only sessions: refused for release candidates and finals
        from project_version import require_private_test_version
        require_private_test_version(VERSION, ['--chim-sol-test-look-only'])
    entry = star_entry
    if not star:
        # always through the runner, with or without a set: it reads the layered test folder with that folder's own
        # master alone, where the build's selection names masters the folder does not hold (the chim-sol stage stopped
        # on 'Missing Tribunal.esm', 21 November 2026)
        import storage_pool
        pool = storage_pool.resolve_dir(args.workspace, getattr(args, 'storage_pool_dir', None))[0]
        entry = ('solstheim_test_world.py', '--unit-pool', pool,
                 *(('--mesh-method-set', method_set) if method_set else ()), *(('--look-only',) if look_only else ()))
    # the rally-game trees (SOLSTHEIM-TREES-THREE-LOD-68, tools/chim_tree_rally.py: trunk polygons, the crown as
    # see-through picture planes rendered from the original): the same runner arguments through the rally tool.
    # rally: the chim-sol stage draws them so (the config's own pane picture and trunk); rally-switch: the original
    # trees in run/chim-sol and one stage per method of the config's rally 'methods' (chim-sol-altN, N the
    # aw_tree_crowns value), which the image adds to the same store as alternative models
    rally_methods = []
    if rally:
        def rally_entry(*kinds):
            return ('chim_tree_rally.py', '--tree-rally', tree_config, *kinds, '--unit-pool', pool)
        if copies == 'rally':
            entry = rally_entry()
        else:
            methods = json.loads(tree_config.read_text(encoding='utf-8'))['rally']['methods']
            rally_methods = [(int(value), m['pane_texture'], m['trunk'])
                             for value, m in sorted(methods.items(), key=lambda kv: int(kv[0]))]
            if not rally_methods or any(not 2 <= value <= 15 for value, _, _ in rally_methods):
                raise SystemExit('config/tree-copies.json rally methods: aw_tree_crowns values 2 to 15 (1 is the star)')
    trees = [('chim-sol-trees', tool('chim_tree_copies.py', '--data-files', run / 'chim-sol-data', '--palette', palette,
                                     '--out', run / 'chim-sol-trees', '--jobs', jobs))] if copies in ('star', 'switch') \
        else []

    def frames(name, how, out, units):
        return (name, tool(*how, '--data-files', run / 'chim-sol-data', '--palette', palette,
                           '--out', out, '--qbsp', tools['qbsp'],
                           *chim_stage_options(args), '--chim-regions-cells=' + cells,
                           '--lighting-type', 'hybrid', '--unit-cache', args.workspace / units,
                           '--jobs', jobs, '--validate', '--stats', '--sdk', args.sdk))
    # the rally methods' stages come before chim-sol, so chim-sol (which the image waits for) waits for them: each
    # stage without a rule of its own waits for the one before it (build_parallel.stage_dependencies)
    alt_stages = [frames('chim-sol-alt%d' % value, rally_entry('--pane-texture', panes, '--trunk', trunk),
                         run / ('chim-sol-alt%d' % value), 'cache/chim-sol-units')
                  for value, panes, trunk in rally_methods]
    steps[index:index] = [
        ('chim-sol-data', tool('chim_layer_data.py', '--data-files', args.data_files, '--layer', 'Bloodmoon',
                               '--out', run / 'chim-sol-data')),
        *trees,
        *alt_stages,
        frames('chim-sol', entry, run / 'chim-sol', 'cache/chim-sol-units'),
        *([frames('chim-sol-star', star_entry, run / 'chim-sol-star', 'cache/chim-sol-units')]
          if copies == 'switch' else [])]
    # the image takes the layer's frames as the store chimsol (tools/chim/sol_test.py), only with this option
    extra = ['--chim-sol-world', str(run / 'chim-sol')]
    if copies == 'switch':
        extra += ['--chim-sol-alt', '1=' + str(run / 'chim-sol-star')]
    for value, _, _ in rally_methods:
        extra += ['--chim-sol-alt', '%d=%s' % (value, run / ('chim-sol-alt%d' % value))]
    return [(name, list(command) + extra if name == 'image' else command) for name, command in steps]


def chim_sol_test_module_record(args):
    """build-state.json "bloodmoon_solstheim_module": the record tools/bloodmoon_solstheim_module.py resolve returns
    when a --chim-sol-test image leaves the Solstheim module out ({'built': False, 'reason'}), else None, so every
    other build's record is the one before."""
    record = getattr(args, 'bloodmoon_solstheim_record', None)
    return record if isinstance(record, dict) and record.get('built') is False else None


# THE EXPANSIONS AS BUILD MODULES (decided for the project 2026-11-18, MOURNHOLD-EXTERIOR-CELLS-66): an expansion's
# content is built by stages of its own, named by the expansion (tribunal-*, bloodmoon-*), in the plan only when its
# master is selected, keyed only by their own inputs; no base stage reads their outputs or takes an option from them
# (the image, which installs every stage's output, and the stages that make the merged variant of a small table are
# the readers). Without the master, or with the module off, the plan is the one before.
#
# Module tribunal-mournhold: Mournhold's outdoor districts as a small map of their own, not part of the Vvardenfell
# map (no Vvardenfell region, checklist row or cell list holds a district cell):
# - tribunal-mournhold-data: the presented data folder (tools/presented_data.py) of the base master and Tribunal.esm
#   only: the districts' interior cells as exterior cell blocks;
# - tribunal-mournhold: the districts' CHIM world (tools/tribunal_mournhold.py: tools/chim_build.py on that folder,
#   the module's own cells, its own unit cache), installed by the image as the store chimmh with its own frame maps
#   mhNNNN and its own rows file world/regions-mh.awr (tools/chim/layer_stores.py).
TRIBUNAL_MOURNHOLD_DATA_STAGE = 'tribunal-mournhold-data'
TRIBUNAL_MOURNHOLD_STAGE = 'tribunal-mournhold'
TRIBUNAL_MOURNHOLD_MASTERS = 'Morrowind.esm,Tribunal.esm'
# The stages that take the module's receipt and its cells after their unchanged base command: the image, the scripts,
# and the two stages that key placed things by area (the focus table with the areas' levelled creatures, and the
# placed item list): a district's containers, items, activators and doors are keyed outdoors at their moved places,
# where the game asks for them (tools/prepare_focus.py cells_presented). tools/build_parallel.py
# stage_dependencies makes each wait for the module's data stage.
TRIBUNAL_MOURNHOLD_READERS = ('image', 'mwscript', 'focus', 'item-models')


def module_chim_options(args, cells):
    """The opt-in CHIM settings of the build (chim_stage_options) for a module's own CHIM world, with the module's
    CELLS in place of the base world's cell list: the base list is not on the module's command line, so a change
    to it re-keys no module stage."""
    options, out, skip = chim_stage_options(args), [], False
    for part in options:
        if skip:
            skip = False
        elif part == '--chim-regions-cells':
            skip = True
        else:
            out.append(part)
    return out + ['--chim-regions-cells', cells]


def tribunal_mournhold_commands(args, steps, tool, run, tools, jobs):
    """The module tribunal-mournhold (the note above): with Tribunal selected and district cells to build
    (args.tribunal_mournhold_cells, resolve_tribunal_mournhold) its two stages join the plan before the base CHIM
    world stage, which they neither read nor change. The image takes the districts' world as a store of its own
    (chim_layer_image_commands) and, with the scripts stage, the presentation receipt and the module's cells: the
    districts' doors, arrivals, jail markers and PositionCell moves lead to the districts this build converts whole
    (tools/presented_exterior.py build_places); the focus and item-models stages take the same two options
    (TRIBUNAL_MOURNHOLD_READERS). Without the module: STEPS unchanged, every command line as before."""
    cells = getattr(args, 'tribunal_mournhold_cells', None)
    if not cells:
        return steps
    folder, world = run / TRIBUNAL_MOURNHOLD_DATA_STAGE, run / TRIBUNAL_MOURNHOLD_STAGE
    lighting = next((command[command.index('--lighting-type') + 1] for name, command in steps
                     if name == 'chim' and '--lighting-type' in command), 'hybrid')
    index = next(i for i, (name, _) in enumerate(steps) if name == 'chim')
    steps = list(steps)
    steps[index:index] = [
        (TRIBUNAL_MOURNHOLD_DATA_STAGE, tool('presented_data.py', '--data-files', args.data_files, '--out', folder,
                                             '--masters', TRIBUNAL_MOURNHOLD_MASTERS)),
        (TRIBUNAL_MOURNHOLD_STAGE, tool('tribunal_mournhold.py', '--data-files', folder,
                                        '--palette', run / 'intro-scene/id1/gfx/palette.lmp', '--out', world,
                                        '--qbsp', tools['qbsp'], *module_chim_options(args, cells),
                                        '--lighting-type', lighting,
                                        '--unit-cache', args.workspace / 'cache/tribunal-mournhold-units',
                                        '--jobs', jobs, '--validate', '--stats', '--sdk', args.sdk))]
    # strings only: the commands go into build-state.json (BUILD-NPCLOD-PATH-ARG-34)
    presented = ['--presented-receipt', str(folder / 'presented-data.json'), '--presented-cells', str(cells)]
    # the tracker data of the build counts the districts' world as the build's own (TRACKERS-MOURNHOLD-NOT-COUNTED-67)
    tracker = ['--presented', str(folder / 'presented-data.json'), '--module-chim-world', str(world)]
    return [(n, list(c) + presented if n in TRIBUNAL_MOURNHOLD_READERS else list(c) + tracker if n == 'cell-progress'
             else c) for n, c in steps]


def chim_layer_image_commands(args, steps, run):
    """The image takes ONE CHIM store per selected expansion layer whose CHIM world stage (chim-layer-<layer>, the
    layer stages) is in the plan (tools/chim/layer_stores.py). No layer selected (--no-dlc) or no such stage: STEPS
    unchanged, so the image is the one before."""
    from chim.layer_stores import image_options
    selected = (getattr(args, 'expansion_layers', None) or {}).get('selected') or []
    extra = image_options(selected, {name for name, _ in steps}, run)
    if not extra:
        return steps
    return [(name, list(command) + extra if name == 'image' else command) for name, command in steps]


def chim_town_commands(args, builder, steps, tool, run, tools, jobs):
    """Replace each CHIM-native town's legacy chain stage by its chim-town stage (tools/chim_town.py,
    after the CHIM world): residents, frame entities, region table and door bank from the game data.
    The image takes them (--chim-town) and drops the legacy-map-only options for that town (the
    Balmora layout repair and its night-window scenery: the town has no legacy maps)."""
    towns = chim_native_towns(args, builder)
    # Extra towns not on CHIM ship nothing in a CHIM image (the image step leaves them out whole,
    # chim.frame_map.remove_towns_not_on_chim): their import is not run either (CHIM-LEGACY-CHAIN-33).
    if getattr(args, 'chim_native_towns', 'on') != 'on':
        return steps  # the legacy chains (--chim-native-towns off: RETIRED, the v0.0.35 default)
    not_on_chim = {name for name, _ in steps if name.startswith('town-') and name[5:] not in builder['chim_areas']}
    steps = [(name, command) for name, command in steps if name not in not_on_chim]
    if not towns:
        return steps
    dropped = {legacy_town_stage(town) for town in towns}
    steps = [(name, command) for name, command in steps if name not in dropped]
    index = next(i for i, (name, _) in enumerate(steps) if name == 'chim') + 1
    names = {name for name, _ in steps}
    steps[index:index] = [('chim-town-' + town, tool(
        'chim_town.py', '--town', town, '--data-files', args.data_files, '--scene', run / 'intro-scene',
        '--chim-world', run / 'chim-world', '--out', run / ('chim-town-' + town), '--ffmpeg', tools['ffmpeg'],
        '--jobs', jobs, *(seyda_town_options(run, names) if town == 'seyda' else []))) for town in towns]
    from chim_town import missing_options  # refused here, before any stage (BUILD-MINIWIND-SEYDA-KELP-INDEX-54)
    for name, command in steps[index:index + len(towns)]:
        if missing_options(name[10:], command):
            raise ValueError('%s lacks %s' % (name, ', '.join(missing_options(name[10:], command))))
    # The town's listed rooms (config "interiors"), which only the legacy chain converted: their own stage, after
    # the town's chim-town stage (tools/chim_rooms.py; BUILD-MINIWIND-ARENA-PIT-REFUSED-36). Balmora's rooms keep
    # their balmora-interiors stage; a town that lists no rooms gets no stage.
    from chim_rooms import has_rooms
    rooms = [town for town in towns if town != 'balmora' and has_rooms(town)]
    vis_mode = getattr(args, 'vis_mode', 'fast')
    for town in rooms:
        at = next(i for i, (name, _) in enumerate(steps) if name == 'chim-town-' + town) + 1
        steps.insert(at, ('chim-rooms-' + town, tool(
            'chim_rooms.py', '--town', town, '--data-files', args.data_files, '--scene', run / 'intro-scene',
            '--chim-world', run / 'chim-world', '--out', run / ('chim-rooms-' + town), '--qbsp', tools['qbsp'],
            '--vis', tools['vis'], '--light', tools['light'], '--ffmpeg', tools['ffmpeg'], '--jobs', jobs,
            *(['--vis-mode', vis_mode] if vis_mode != 'fast' else []),
            # the residents' near/far model options, as the legacy town stage takes them (tools/npc_lod.py)
            *npc_lod_arguments(args, run, 'chim-rooms-' + town))))

    def image(command):
        command = [str(part) for part in command]
        if 'balmora' in towns:
            for option in ('--balmora-cache', '--balmora-scenery'):
                while option in command:
                    at = command.index(option)
                    del command[at:at + 2]
        for town in towns:
            command += ['--chim-town', str(run / ('chim-town-' + town))]
        for town in rooms:
            command += ['--chim-rooms', str(run / ('chim-rooms-' + town))]
        return command
    return [(name, image(command) if name == 'image' else command) for name, command in steps]


def chim_interior_commands(args, steps, tool, run, tools, jobs):
    """CHIM rooms (EXPERIMENTAL, docs/chim/INTERIOR_STORE.md; --interior-format chim): the stage chim-interiors, right
    before the image, makes the interior store and the room records from every room the run's room stages converted
    (their work folders), and the image installs them over the final room maps (--chim-interiors)."""
    names = [name for name, _ in steps]
    sources = [run / 'intro-scene' / 'area-work'] + [run / name / 'scene' / 'area-work' for name in names
                                                       if name.startswith('chim-rooms-')]
    # the room stages write shell rooms, no qbsp, vis or light: this stage keeps only a room's entities, boxes and
    # liquid brushes (BUILD-SEYDA-BSP-CARRIER-48; prepare_area.add_room_form_option)
    shells = {'area', 'balmora-interiors'} | {name for name in names if name.startswith('chim-rooms-')}
    steps = [(name, [*command, '--room-form', 'shell'] if name in shells and '--room-form' not in command else command)
             for name, command in steps]
    at = names.index('image')
    steps.insert(at, ('chim-interiors', tool(
        'chim_interiors.py', *[part for s in sources for part in ('--rooms-from', s)],
        '--palette', run / 'intro-scene/id1/gfx/palette.lmp', '--out', run / 'chim-interiors',
        '--qbsp', tools['qbsp'], '--unit-cache', args.workspace / 'cache/chim-units', '--jobs', jobs,
        # the early room heap check on the store (ROOM-AKULAKHAN-HEAP-52): the target structure sizes, as the image's
        # room heap gate probes them
        *(['--sdk', args.sdk] if getattr(args, 'sdk', None) else []),
        # the rooms leave the harvestable plants out; the image places them as harvest entities, as the CHIM world
        # does outdoors (CHIM-ROOM-HARVEST-DOUBLE-48; --no-harvest: no harvest stage, the plants stay placed meshes)
        *(['--harvest', run / 'harvest'] if 'harvest' in names else []),
        # the game data: the harvest source's master, and the scripts and models of the end poses of the scripts'
        # animation groups on placed objects (MWSCRIPT-PLAYGROUP-ACTORS-ONLY-68: the Halls of Penumbra's ice wall, the
        # Clockwork City's lever doors)
        '--data-files', args.data_files,
        # the surface route's settings (tools/surface_extent.py), only those not at their default (the route off):
        # a default build's command for this stage, so its key, is unchanged
        *__import__('surface_extent').stage_arguments())))
    return [(name, command + ['--chim-interiors', str(run / 'chim-interiors')] if name == 'image' else command)
            for name, command in steps]


def room_batch_selection(args):
    """The batches --room-batches selects (tools/room_batches.py), checked before any stage runs: [] or the batch
    numbers. Not given = ROOM_BATCHES_DEFAULT (all: the maintainer's decision of 23 October 2026) for a full build
    with CHIM rooms; not given, a MiniWind and a build with --interior-format bsp build none (the default never
    errors). A MiniWind takes explicit numbers only (all is a full interior build, not a sandbox); the batch rooms are
    CHIM rooms only, so an explicit selection with --interior-format bsp is refused."""
    import room_batches
    value = getattr(args, 'room_batches', None)
    if value is None or isinstance(value, RoomBatchesDefault):
        if getattr(args, 'miniwind', False) or getattr(args, 'interior_format', 'chim') != 'chim':
            return []
        value = str(value or ROOM_BATCHES_DEFAULT)
    if str(value).strip().casefold() == room_batches.SELECTION_NONE:
        return []
    doc = room_batches.load()
    if doc is None:
        raise ValueError('--room-batches: the repo has no room list (config/%s)' % room_batches.CONFIG)
    if getattr(args, 'miniwind', False) and str(value).strip().casefold() == room_batches.SELECTION_ALL:
        raise ValueError('--room-batches all is every interior of the list: a MiniWind takes batch numbers '
                         '(e.g. --room-batches 1)')
    # an expansion's batches only when its layer is selected (--no-dlc: the base batches alone); from the --dlc /
    # --no-dlc choice itself, so the answer does not depend on when the input check ran
    import build_cache
    masters = build_cache.master_list(expansion_selection(args))
    chosen = room_batches.parse_selection(value, doc, masters)
    if chosen and getattr(args, 'interior_format', 'chim') != 'chim':
        raise ValueError('--room-batches makes CHIM rooms only: drop --interior-format %s' % args.interior_format)
    if chosen and getattr(args, 'miniwind', False) and getattr(args, 'miniwind_scope', None) in ('exterior', 'interior'):
        raise ValueError('--room-batches: the MiniWind %s scope builds no batch rooms' % args.miniwind_scope)
    return chosen


def room_batch_commands(args, steps, tool, run, tools, jobs):
    """--room-batches (docs/chim/DOOR_GRAPH.md "Rooms by batch in the builder"): the stage chim-room-batches before the
    CHIM interiors stage converts the selected batches' rooms (tools/chim_room_batches.py: one unit per room on the
    shared pool, the unit cache), leaving every room another room stage of this plan converts to that stage (--held-by,
    after the MiniWind and exclusion filters, so a stage the plan dropped holds nothing); the CHIM interiors stage
    reads its rooms too, and the image installs them and links their doors both ways. No selection: the plan as
    before (no stage, no option)."""
    import room_batches
    chosen = room_batch_selection(args)
    names = [name for name, _ in steps]
    if not chosen or 'image' not in names:
        return steps
    if 'chim-interiors' not in names and isinstance(getattr(args, 'room_batches', None), (RoomBatchesDefault, type(None))):
        return steps            # the default on a plan without CHIM rooms (the legacy builder): nothing, no error
    if 'chim-interiors' not in names:
        raise ValueError('--room-batches needs the CHIM interiors stage (--builder chim, --interior-format chim)')
    stage = run / 'chim-room-batches'
    command = tool('chim_room_batches.py', '--batches', room_batches.selection_text(chosen).replace(' ', ''),
                   '--data-files', args.data_files, '--scene', run / 'intro-scene', '--out', stage,
                   *[part for held in room_batches.room_stages(names) for part in ('--held-by', held)],
                   '--ffmpeg', tools['ffmpeg'],
                   '--jobs', jobs, *npc_lod_arguments(args, run, 'chim-room-batches'))
    at = names.index('chim-interiors')
    steps = steps[:at] + [('chim-room-batches', command)] + steps[at:]
    out = []
    for name, command in steps:
        if name == 'chim-interiors':
            command = [*command, '--rooms-from', str(stage / 'scene' / 'area-work')]
        elif name == 'image':
            command = [*command, '--chim-room-batches', str(stage)]
        out.append((name, command))
    return out


def seyda_town_options(run, names):
    """chim_town.py options of a CHIM-native Seyda Neen: the image's town flora rule needs the world flora assets
    and the town scenery's source index and scene report (when the plan builds world flora). Without world flora (a
    MiniWind) the source index still goes: the frame's kelp additions are checked against it."""
    if 'world-flora-assets' not in names:
        return ['--town-source-index', run / 'scenery/scenery-index.json'] if 'scenery' in names else []
    return ['--flora', run / 'world-flora-assets', '--town-source-index', run / 'scenery/scenery-index.json',
            '--town-scene-report', run / 'alias-scene/scene-report.json']


def world_terrain_cache(args):
    """The per-map world terrain cache (development builds only; docs/BUILD_PROFILE.md).

    Release candidates and finals convert every map, like the from-scratch gate, unless
    --allow-release-reuse says that gate runs separately on the same commit.
    """
    if getattr(args, 'no_unit_cache', False):
        return []
    if not (re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+-dev[0-9]+', VERSION) or getattr(args, 'allow_release_reuse', False)):
        return []
    return ['--cache', args.workspace / 'cache/world-terrain-v1']


def stair_walk_scope(version, choice='auto'):
    """'all' or 'flights' for the stair walk (image step and CHIM gate): --stair-walk all|flights as given;
    auto = 'flights' for every version (decided for the project 20 October 2026, BUILD-STAIR-WALK-SCOPE-KEY-46:
    only flights gate a build; before, auto was 'all' for development versions, project decision 9 October 2026).
    A nightly or beta full report builds with --stair-walk all."""
    if choice in ('off', 'all', 'flights'):
        return choice
    if choice != 'auto':
        raise ValueError('--stair-walk must be auto, off, all or flights')
    return 'off'   # BUILD-STAIR-WALK-OFF-46: decided by the maintainer 20 October 2026: no stair walk by default


def reuse_cache_fallback(reuse_from, workspace):
    """The cache folder of the --reuse-from run's workspace (RUN is WORKSPACE/build/NAME), or None when
    there is no such run, it has no cache folder, or it is this build's own workspace."""
    if not reuse_from:
        return None
    try:
        other = Path(reuse_from).expanduser().resolve().parent.parent / 'cache'
        own = (Path(workspace).expanduser().resolve() / 'cache')
        if not other.is_dir() or other == own:
            return None
    except OSError:
        return None
    return other


def media_file_cache(args, run, stage):
    """The per-file sound and movie cache of the media and intro stages (development builds only).

    Same rule as the world terrain cache: release candidates and finals convert every file,
    unless --allow-release-reuse says the from-scratch gate runs separately on the same commit.
    The hit and miss counts go to the run's profile folder for the build summary.
    """
    if getattr(args, 'no_media_cache', False):
        return []
    if not (re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+-dev[0-9]+', VERSION) or getattr(args, 'allow_release_reuse', False)):
        return []
    return ['--cache', storage_pool_dir(args), '--cache-report', run / 'profile' / 'file-cache' / f'{stage}.json']


def npc_lod_arguments(args, run, stage):
    """Near/far NPC model options (tools/npc_lod.py) for the stages that bake residents: only
    non-default choices, so default command lines stay unchanged, plus the asset pool on
    development builds (the media cache's rule, media_file_cache)."""
    if stage not in ('area', 'balmora', 'balmora-interiors', 'chim-room-batches') and not stage.startswith(('town-', 'chim-rooms-')):
        return []
    import npc_lod
    options = npc_lod.resolve_options(args)
    pool = media_file_cache(args, run, stage)
    # Strings only: the commands go into build-state.json (BUILD-NPCLOD-PATH-ARG-34).
    return [str(item) for item in npc_lod.option_arguments(options) + (['--npc-model-pool', pool[1]] if pool else [])]


# Setup and report modes that check no build input: they print a note instead of stopping on a missing
# one (--check, --plan and --check-inputs still stop: they check what the build needs).
NO_CONVERSION_MODES = ('install_sdk', 'install_dependencies', 'versions', 'layout_selftest', 'estimate_world')


def seyda_source(args):
    """Where a CHIM build's Seyda Neen frame maps take their entities from: 'chim-native' (the default since
    v0.0.36-dev5: the scene stage's complete town, no region maps, chim_town.prepare_seyda), 'converted' (the
    retired legacy chain, --legacy-area seyda: region maps cut in the image step, then removed), 'recorded'
    (the retired --seyda-recorded) or None (no Seyda frame maps: legacy builder, Seyda Neen not a CHIM area,
    other stages, asset-free dry runs)."""
    builder = getattr(args, 'builder_options', None) or resolve_builder(args)
    if (builder['builder'] != 'chim' or 'seyda' not in builder['chim_areas'] or getattr(args, 'stage', 'aga') != 'aga'
            or getattr(args, 'dry_run', False)):
        return None
    if getattr(args, 'seyda_recorded', None) is not None:
        return 'recorded'
    return 'chim-native' if 'seyda' in chim_native_towns(args, builder) else 'converted'


def seyda_scene_source(args):
    """'carrier' or 'compiled': how the bsp stage makes Seyda Neen's scene map (tools/prepare_mesh_bsp.py
    --seyda-source). A CHIM-native Seyda Neen takes the source-only carrier (entities and exact model boxes,
    no qbsp/vis/light: its cell-aligned frame exceeds BSP29's node limit, BUILD-SEYDA-HULL2-32), and so does a CHIM
    MiniWind of another town, whose image leaves Seyda Neen out (BUILD-MINIWIND-SEYDA-COMPILE-42); the legacy
    chains (converted, recorded), other builds and --seyda-scene-source compiled (A/B) compile the town.
    A dry run plans what the real build would run."""
    choice = getattr(args, 'seyda_scene_source', 'auto') or 'auto'
    if choice == 'compiled':
        return 'compiled'
    import copy
    real = copy.copy(args)
    real.dry_run = False
    native = seyda_source(real) == 'chim-native'
    # A CHIM MiniWind of another town (vivec_city, balmora) does not hold Seyda Neen: the image step prunes its
    # maps and takes the carrier for a MiniWind (build_aga.py), so its bsp stage does not compile the whole town
    # either: that town exceeds BSP29's node limit (BUILD-MINIWIND-SEYDA-COMPILE-42, BUILD-SEYDA-HULL2-32).
    if not native and seyda_absent_miniwind(real):
        native = True
    if choice == 'carrier' and not native:
        raise ValueError('--seyda-scene-source carrier needs a CHIM-native Seyda Neen (--builder chim with Seyda '
                         'Neen on CHIM, no --legacy-area seyda or --seyda-recorded)')
    return 'carrier' if native else 'compiled'


def chim_actor_table(args):
    """'on' or 'off': --chim-actor-table (on by default since v0.0.47, decided for the project, 2026-10-21) for a CHIM
    builder; a legacy-builder build has no CHIM world and no actor table (its plan as before)."""
    value = getattr(args, 'chim_actor_table', None)
    if value != 'on':
        return 'off'
    builder = getattr(args, 'builder_options', None) or resolve_builder(args)
    return 'on' if builder['builder'] == 'chim' else 'off'


def chim_region_actors(args):
    """'on' or 'off': --chim-region-actors for a CHIM builder. On by default (the maintainer, 23 October 2026: "the
    switch should be on by default, we should have all the actors in their places by default"); off keeps the region
    frames without actors (the method before)."""
    if getattr(args, 'chim_region_actors', None) == 'off':
        return 'off'
    builder = getattr(args, 'builder_options', None) or resolve_builder(args)
    return 'on' if builder['builder'] == 'chim' else 'off'


def seyda_absent_miniwind(args):
    """True for a CHIM MiniWind build that does not hold Seyda Neen (its town is another one)."""
    if not getattr(args, 'miniwind', False) or getattr(args, 'stage', 'aga') != 'aga':
        return False
    builder = getattr(args, 'builder_options', None) or resolve_builder(args)
    return builder['builder'] == 'chim' and 'seyda' not in builder['chim_areas']


def seyda_scene_options(args):
    """The bsp stage's options for seyda_scene_source: none for the compiled town (the default command line
    of every other build stays unchanged), the carrier and the game data for a CHIM-native Seyda Neen."""
    if seyda_scene_source(args) != 'carrier':
        return []
    return ['--seyda-source', 'carrier', '--data-files', args.data_files]


def seyda_terrain_cull_options(args):
    """['--seyda-terrain-cull', 'off'] when a CHIM build converts Seyda Neen from the data files: those
    region maps are only the frame maps' check reference and leave the image, and the canonical terrain
    cull cannot complete from scratch (BUILD-SEYDA-CULL-STABLE-32). Otherwise nothing (legacy unchanged)."""
    return ['--seyda-terrain-cull', 'off'] if seyda_source(args) == 'converted' else []


def seyda_actor_contact_options(args):
    """['--seyda-chim-native'] for the actor-contact stage when Seyda Neen is CHIM-native: it cuts no Seyda Neen
    region maps (the chim-town-seyda stage fits Seyda Neen's actors on the CHIM frame), else nothing."""
    return ['--seyda-chim-native'] if seyda_source(args) == 'chim-native' else []


def chim_seyda_input(args):
    """Where a CHIM build's Seyda Neen comes from (seyda_source), with one line for a converted one.

    From v0.0.34 a CHIM build with Seyda Neen (the shipped default) needs no recorded input: the image step
    converts the Seyda Neen region maps from your own data (prepare_seyda_regions.convert_builder_scene,
    without the terrain visual cull) and the CHIM frame maps are checked against them (chim.frame_map:
    statics both ways, origin, harvest, actor contact) before they leave the image. `--seyda-recorded DIR`
    still installs the recorded v0.0.31 maps instead and checks them byte for byte (tools/recorded_stage.py;
    BUILD-SEYDA-REGEN-30)."""
    source = seyda_source(args)
    if any(getattr(args, mode, False) for mode in NO_CONVERSION_MODES):
        return source
    if source == 'chim-native':
        print('Seyda Neen: CHIM-native from your data (frame and special frame maps from the scene stage\'s town, '
              'actors fitted on the CHIM frame; no legacy region maps are made)', flush=True)
    elif source == 'converted':
        print('Seyda Neen: legacy region-map chain (RETIRED --legacy-area seyda): region maps converted from your '
              'data, the CHIM frame maps checked against them, then removed', flush=True)
    return source


def npc_model_arguments(args):
    """build_gallery.py options of the NPC model method; none for the default (whole)."""
    method = getattr(args, 'npc_models', 'whole') or 'whole'
    if method == 'whole':
        return []
    policy = getattr(args, 'npc_parts_policy', 'exact') or 'exact'
    cap = getattr(args, 'npc_parts_face_cap', 666) or 666
    if not (policy == 'exact' or (policy.startswith('levels') and policy[6:].isdigit() and 1 <= int(policy[6:]) <= 16)):
        raise ValueError('--npc-parts-policy must be exact or levelsN (N 1-16)')
    if not 64 <= cap <= 666:
        raise ValueError('--npc-parts-face-cap must be 64-666')
    cache = getattr(args, 'parts_cache', None) or args.workspace / 'cache/npc-parts-v1'
    return ['--npc-models', method, '--parts-cache', cache, '--npc-parts-policy', policy,
            '--npc-parts-face-cap', cap]


def scene_palette_problem(args):
    """Why the scene palette options cannot go together, or None: --scene-palette clean-room and --palette both
    give the scene's colours."""
    if getattr(args, 'scene_palette', 'originals') == 'clean-room' and getattr(args, 'palette', None):
        return '--scene-palette clean-room and --palette both give the scene palette; give one of them'
    return None


def scene_command(args, tool, work, run, jobs):
    """The scene stage's command. The scene palette (docs/PALETTE_PER_AREA.md "Two choices of scene palette"):
    sampled from the game files by tools/prepare_quake.py (the default; --palette gives a whole one instead), or the
    project's own formula with --scene-palette clean-room, where tools/clean_room_palette.py runs the same stage with
    it. The default command is unchanged, so are the default build's stage keys (tests/test_scene_palette_option.py)."""
    arguments = ["--workspace", work, "--scene", run / "scenery", "--out", run / "alias-scene", "--jobs", jobs,
                 *(['--fallback-font', args.fallback_font] if args.fallback_font else [])]
    problem = scene_palette_problem(args)
    if problem:
        raise ValueError(problem)
    if getattr(args, 'scene_palette', 'originals') == 'clean-room':
        return tool("clean_room_palette.py", "scene", *arguments)
    return tool("prepare_quake.py", *arguments, *(['--palette', args.palette] if getattr(args, 'palette', None) else []))


def commands(args, tools, run):
    """Include the NPC gallery and world flora in normal AGA builds.

    Only explicit --no-npc-gallery removes the gallery and only explicit
    --no-tree-sprites removes world flora; absence is never inferred from
    old scene contents. Both opt-outs are debugging-only: required game NPCs
    must never be removed by them. Asset-free dry runs use their separate recipe.
    """
    # One worker count for the whole plan: an explicit --jobs N exactly, auto
    # resolved once (BUILD-JOBS-RESOLVE-PER-STAGE-32).
    jobs = resolve_jobs(args.jobs)
    # --exclude and the older switches (--no-npc-gallery, --no-harvest) as one group list.
    from build_exclusions import fold as fold_exclusions
    groups = fold_exclusions(args)
    font_options = getattr(args, "font_options", None) or resolve_font_options(args)
    heap = getattr(args, "heap_options", None) or resolve_heap(args)
    py = sys.executable
    def tool(name, *items):
        return [py, str(ROOT / "tools" / name), *map(str, items)]
    work = run / "work"
    seyda_source = json.loads((ROOT / "config/seyda_area.json").read_text())
    from town_grid import audit_radius
    audit_radius(seyda_source)
    steps = [
        ("setup", tool("mwad.py", "setup", "--data-files", args.data_files, "--workspace", work, "--target", "a1200" if args.stage == "aga" else "a500")),
        ("terrain", tool("mwad.py", "convert", "--workspace", work,
                         "--center", *seyda_source["source_cell"], "--radius", seyda_source["source_radius"])),
    ]
    if args.stage == "aga":
        binary = run / "engine" / RUNTIME_BUILD_DIR / "build/AmiQuakeGCC"
        steps += [
            ("scenery", tool("prepare_scenery.py", "--workspace", work, "--out", run / "scenery", "--jobs", jobs)),
            ("scene", scene_command(args, tool, work, run, jobs)),
            ("bsp", tool("prepare_mesh_bsp.py", "--scene", run / "alias-scene", "--scenery", run / "scenery", "--out", run / "bsp-scene", "--jobs", jobs,
                *[part for name in ("qbsp", "vis", "light") for part in ("--" + name, tools[name])],
                *seyda_scene_options(args))),
            ("npcs", tool("prepare_npcs.py", "--data-files", args.data_files, "--scene", run / "bsp-scene", "--out", run / "npc-scene", "--ffmpeg", tools["ffmpeg"], "--jobs", jobs)),
            ("hands", tool("prepare_hands.py", "--data-files", args.data_files, "--scene", run / "npc-scene", "--out", run / "hands-scene", "--jobs", jobs)),
            ("interior", tool("prepare_interior.py", "--data-files", args.data_files, "--scene", run / "hands-scene", "--out", run / "interior-scene", "--jobs", jobs,
                *[part for name in ("qbsp", "vis", "light") for part in ("--" + name, tools[name])])),
            ("dialogue-lookup", tool("prepare_dialogue_lookup.py", "--data-files", args.data_files, "--out", run / "voice-lookup.json")),
            # the talk pack: the original heads' Talk morph for the skeletal NPCs' mouths, from the game data only
            # (NPC-TALK-MOUTH-STILL-69); the image copies run/talk/talk.awt
            ("talk", tool("talk_pack.py", "--data-files", args.data_files, "--out", run / "talk", "--jobs", jobs)),
            ("intro", tool("prepare_intro.py", "--jobs", jobs, "--data-files", args.data_files, "--scene", run / "interior-scene", "--out", run / "intro-scene", "--ffmpeg", tools["ffmpeg"], *media_file_cache(args, run, "intro"))),
            ("census", tool("prepare_census.py", "--data-files", args.data_files, "--scene", run / "intro-scene",
                "--jobs", jobs,
                *[part for name in ("qbsp", "vis", "light") for part in ("--" + name, tools[name])])),
            ("npc-gallery", tool("build_gallery.py", "--data-files", args.data_files,
                "--palette", run / "intro-scene/id1/gfx/palette.lmp", "--out", run / "npc-gallery",
                "--cache", getattr(args, "gallery_cache", None) or args.workspace / "cache/npc-gallery-v1",
                *(["--seed-run", args.gallery_seed_run] if getattr(args, "gallery_seed_run", None) else []),
                *npc_model_arguments(args),
                "--jobs", jobs,
                *[part for name in ("qbsp", "vis", "light") for part in ("--" + name, tools[name])])),
            ("area", tool("prepare_area.py", "--data-files", args.data_files, "--scene", run / "intro-scene",
                "--jobs", jobs, "--ffmpeg", tools["ffmpeg"],
                "--qbsp", tools["qbsp"], "--vis", tools["vis"], "--light", tools["light"])),
            ("balmora", tool("prepare_balmora.py", "--data-files", args.data_files, "--scene", run / "intro-scene",
                "--out", run / "balmora-work", "--jobs", jobs, "--ffmpeg", tools["ffmpeg"],
                "--qbsp", tools["qbsp"], "--vis", tools["vis"], "--light", tools["light"])),
            ("balmora-interiors", tool("prepare_balmora_interiors.py", "--data-files", args.data_files,
                "--scene", run / "intro-scene", "--jobs", jobs, "--ffmpeg", tools["ffmpeg"],
                "--qbsp", tools["qbsp"], "--vis", tools["vis"], "--light", tools["light"])),
            ("door-audio", tool("prepare_door_audio.py", "--data-files", args.data_files, "--scene", run / "intro-scene", "--ffmpeg", tools["ffmpeg"])),
            ("character", tool("prepare_character.py", "--jobs", jobs, "--data-files", args.data_files, "--scene", run / "intro-scene")),
            ("reading", tool("prepare_reading.py", "--data-files", args.data_files, "--scene", run / "intro-scene",
                "--bitmap-paper-ink", font_options["bitmap_paper_ink"])),
            ("opening-references", tool("prepare_opening_refs.py", "--data-files", args.data_files, "--scene", run / "intro-scene")),
            ("world-survey", tool("survey_vvardenfell.py", "--data-files", args.data_files,
                "--out", run / "world-survey", "--jobs", jobs,
                "--triangle-limit", world_layout_ceiling())),
            ("world-ui", tool("prepare_world_ui.py", "--data-files", args.data_files,
                "--survey", run / "world-survey", "--scene", run / "intro-scene",
                "--world-map", font_options.get("world_map") or "v2")),
            ("actor-contact", tool("check_scene_actors.py", "--scene", run / "intro-scene", "--jobs", jobs,
                "--data-files", args.data_files, "--out", run / "actor-contact",
                "--ericw-bin", Path(tools['qbsp']).parent,
                "--canonical-land-source", run / "world-survey/terrain-source.npz",
                *(["--allow-known-actor-ground-findings", args.allow_known_actor_ground_findings]
                  if getattr(args, "allow_known_actor_ground_findings", None) else []),
                *(["--seyda-recorded", args.seyda_recorded] if getattr(args, "seyda_recorded", None) else []),
                *seyda_terrain_cull_options(args), *seyda_actor_contact_options(args))),
            ("world-terrain", tool("prepare_world_regions.py", "--survey", run / "world-survey",
                "--data-files", args.data_files, "--scene", run / "intro-scene",
                "--out", run / "world-terrain", "--bindir", Path(tools['qbsp']).parent,
                "--jobs", jobs, *world_terrain_cache(args), *chim_region_skip(args))),
            ("seam-audit", tool("seam_audit.py", "gate", "--data-files", args.data_files,
                "--out", run / "seam-audit.json", "--jobs", jobs)),
            ("world-scenery-assets", tool("world_scenery.py", "--data-files", args.data_files,
                "--out", run / "world-scenery-source", "--export-meshes",
                "--jobs", jobs)),
            ("world-scenery", tool("prepare_world_scenery.py", "--terrain", run / "world-terrain",
                "--scenery", run / "world-scenery-source/scenery",
                "--palette", run / "intro-scene/id1/gfx/palette.lmp",
                "--out", run / "world-scenery", "--jobs", jobs, *chim_region_skip(args))),
            ("media", tool("prepare_media_assets.py", "--data-files", args.data_files, "--ffmpeg", tools["ffmpeg"], "--out", run / "media", "--jobs", jobs, *media_file_cache(args, run, "media"))),
            ("music", tool("prepare_music.py", "--data-files", args.data_files, "--ffmpeg", tools["ffmpeg"], "--out", run / "music", "--jobs", jobs)),
            ("engine", tool("build_aga.py", "engine", "--sdk", args.sdk, "--out", run / "engine", "--hands", args.hands, "--jobs", jobs,
                            *(["--vasm", args.vasm] if args.vasm else []),
                            # Only an asked heap adds an option: the default command line stays unchanged.
                            *(["--heap-mb", heap["heap_mb"]] if heap["selected_by"] != "engine default" else []),
                            # Likewise the engine profile: the default c adds nothing (docs/ENGINE_PROFILES.md).
                            *engine_profile_arguments(args),
                            # EXPERIMENTAL engine switches, only when asked (the default command line is unchanged)
                            *[part for name in (getattr(args, "engine_experiment", None) or []) for part in ("--engine-experiment", name)],
                            # the minimal engine, without the serial debug link, only when asked (in is the default)
                            *serial_link_arguments(args),
                            # narrow coordinates only when asked: the default (wide) command line has no option
                            *(["--coord-range", "narrow"] if getattr(args, "coord_range", "wide") == "narrow" else []),
                            # a surface extent limit over 256 only when asked (tools/surface_extent.py): the default
                            # command line has no option
                            *(["--surface-extent", str(__import__("surface_extent").limit())]
                              if __import__("surface_extent").limit() != __import__("surface_extent").DEFAULT else []))),
            ("image", tool("build_aga.py", "image", "--jobs", jobs, *(["--chim-actor-table", "on"] if chim_actor_table(args) == "on" else []), *(["--chim-region-actors", "on"] if chim_region_actors(args) == "on" else []), *(["--kickstart-file", args.kickstart_file] if getattr(args,"kickstart_file",None) else []), *(["--allow-known-actor-ground-findings", args.allow_known_actor_ground_findings] if getattr(args,"allow_known_actor_ground_findings",None) else []), *[part for fid in (getattr(args, "accept_known_stair_findings", None) or []) for part in ("--accept-known-stair-findings", fid)], *(["--intro-captions", args.intro_captions] if getattr(args,"intro_captions",None) else []), "--sdk", args.sdk, "--data-files", args.data_files, "--hands", args.hands, *__import__("gallery_v2").image_option(args, run), "--scene", run / "intro-scene", "--world-scenery", run / "world-scenery", "--music", run / "music", "--media", run / "media", "--talk", run / "talk", "--engine", binary, "--out", run / "image",
                *[part for name in ("qcc", "qbsp", "vis", "light", "xdftool", "rdbtool") for part in ("--" + name, tools[name])])),
        ]
        # Shipped towns (by default) and --extra-town towns convert in the same
        # scene chain, right after Balmora's interiors (BUILD-EXTRA-TOWN-OPTIN-32).
        towns = [(f'town-{town}', tool('import_town.py', '--town', town, '--data-files', args.data_files,
                  '--scene', run / 'intro-scene', '--out', run / f'{town}-work', '--jobs', jobs,
                  '--ffmpeg', tools['ffmpeg'], '--qbsp', tools['qbsp'], '--vis', tools['vis'], '--light', tools['light']))
                 for town in town_selection(args)['towns']]
        index = next(i for i, (name, _) in enumerate(steps) if name == 'balmora-interiors') + 1
        steps[index:index] = towns
        # Only a non-default vis mode adds an option: default command lines stay unchanged.
        vis_mode = getattr(args, 'vis_mode', 'fast')
        if vis_mode != 'fast':
            vis_steps = {'bsp', 'interior', 'census', 'area', 'balmora', 'balmora-interiors', 'actor-contact', 'world-terrain', 'image',
                         *(name for name, _ in towns)}
            steps = [(name, command + ['--vis-mode', vis_mode] if name in vis_steps else command)
                     for name, command in steps]
    if world_flora_status(args)[0]:
        image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
        flora_steps = [
            ('world-flora-assets', tool('prepare_tree_sprites.py', '--data-files', args.data_files,
                '--palette', run / 'intro-scene/id1/gfx/palette.lmp',
                '--out', run / 'world-flora-assets', '--jobs', jobs)),
            ('world-flora', tool('prepare_world_flora.py', '--terrain', run / 'world-terrain',
                '--base', run / 'world-scenery', '--flora', run / 'world-flora-assets',
                '--palette', run / 'intro-scene/id1/gfx/palette.lmp',
                '--out', run / 'world-flora', '--jobs', jobs, '--collision-packing', 'adaptive',
                *chim_region_skip(args))),
        ]
        steps[image_index:image_index] = flora_steps
        steps = [(name, command + ['--world-flora', str(run / 'world-flora'),
                      '--town-flora-source-index', str(run / 'scenery/scenery-index.json'),
                      '--town-flora-scene-report', str(run / 'alias-scene/scene-report.json')] if name == 'image' else command)
                 for name, command in steps]
    if 'on' in (chim_actor_table(args), chim_region_actors(args)) and any(name == 'image' for name, _ in steps):
        # with --chim-region-actors on the region frame maps name the same models
        # --chim-actor-table on (the default since v0.0.47; CHIM-EXTERIOR-ACTORS-MISSING-46): the actor library stage bakes
        # the models of the exterior creatures and of the NPCs outside the CHIM towns (tools/actor_library.py); the
        # image step installs them and gives the actor table their base texts. Off: no stage, no option.
        image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
        steps.insert(image_index, ('actor-library', tool(
            'actor_library.py', '--data-files', args.data_files, '--palette', run / 'intro-scene/id1/gfx/palette.lmp',
            '--run', run, '--out', run / 'actor-library', '--jobs', jobs)))
        steps = [(name, command + ['--actor-library', str(run / 'actor-library')] if name == 'image' else command)
                 for name, command in steps]
        if getattr(args, 'actor_methods', None):
            steps = actor_methods_steps(args, tool, run, jobs, steps)
    if harvest_status(args)[0]:
        step, options = harvest_steps(args, tool, run, jobs)
        image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
        steps.insert(image_index, step)
        steps = [(name, command + options if name == 'image' else command) for name, command in steps]
    if hand_catalog_status(args)[0]:
        step, options = hand_catalog_steps(args, tool, run, jobs)
        image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
        steps.insert(image_index, step)
        steps = [(name, command + options if name == 'image' else command) for name, command in steps]
    if mwscript_status(args)[0] and any(name == 'image' for name, _ in steps) and any(name == 'media' for name, _ in steps):
        step, options = mwscript_steps(args, tool, run)
        image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
        steps.insert(image_index, step)
        steps = [(name, command + options if name == 'image' else command) for name, command in steps]
    if focus_status(args)[0] and any(name == 'image' for name, _ in steps):
        step, options = focus_steps(args, tool, run)
        image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
        steps.insert(image_index, step)
        steps = [(name, command + options if name == 'image' else command) for name, command in steps]
        # BOOK-READER-58: the book texts go with the focus table (its rows say which placed books are read)
        step, options = books_steps(args, tool, run)
        image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
        steps.insert(image_index, step)
        steps = [(name, command + options if name == 'image' else command) for name, command in steps]
        # ITEMS-INDEX-57: the items index, beside the focus table; the image does not read it (a MiniWind test
        # spot leaves it out: tools/miniwind_plan.py OMITTED)
        image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
        steps.insert(image_index, items_index_steps(args, tool, run))
    # (not in a retained-run image recovery: that run's stage set is fixed, tools/recover_image.py)
    if args.stage == 'aga' and any(name == 'image' for name, _ in steps) and not getattr(args, 'recover_image_from', None):
        step, options = chargen_steps(args, tool, run, tools)
        image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
        steps.insert(image_index, step)
        steps = [(name, command + options if name == 'image' else command) for name, command in steps]
    # the Toolkit Map (docs/TOOLKIT_MAP.md): a build output the Toolkit reads, never an image input; it reads the game
    # data only, so it is planned with the first stages, and it never fails the build (game_map_steps)
    if args.stage == 'aga' and any(name == 'image' for name, _ in steps) and not getattr(args, 'recover_image_from', None):
        steps.insert(1, game_map_steps(args, tool, run, jobs))
    # the item model table (ITEM-WORLD-MODELS-58): the CHIM builder's images, as the focus table
    if (focus_status(args)[0] and any(name == 'image' for name, _ in steps) and any(name == 'census' for name, _ in steps)
            and not getattr(args, 'recover_image_from', None)):
        step, options = item_model_steps(args, tool, run, jobs)
        image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
        steps.insert(image_index, step)
        steps = [(name, command + options if name == 'image' else command) for name, command in steps]
    if args.stage == 'aga':
        image_options = ['--hidden-surface-cull', getattr(args, 'hidden_surface_cull', 'true'),
                         '--local-skybox', getattr(args, 'local_skybox', 'false'),
                         '--map-budget-policy', getattr(args, 'map_budget_policy', 'strict'),
                         # Seyda region conversion: same canonical LAND as actor-contact.
                         '--canonical-land-source', str(run / 'world-survey/terrain-source.npz'),
                         # Night window table sources: the scenery the towns came from.
                         '--town-scenery', str(run / 'scenery'),
                         '--balmora-scenery', str(run / 'balmora-work/scenery')]
        if not getattr(args, 'recover_image_from', None):
            # Measured bounded Balmora layout repair (since v0.0.27; the rc3 image
            # recovery predates it). Independent of world flora, which it used
            # to depend on (BUILD-FLORA-OPTIN-32).
            image_options += ['--balmora-cache', str(run / 'balmora-work')]
            if getattr(args, 'night_lamp_lightmaps', 'off') == 'on':
                image_options += ['--night-lamp-lightmaps']  # EXPERIMENTAL, off by default
        if getattr(args, 'media_catalogue', 'off') == 'on':
            image_options += ['--media-catalogue']  # DEBUGGING ONLY, off by default (IMAGE-MEDIA-CATALOGUE-ON-DISK-46)
        # on by default: aliases and skins since v0.0.47, shapes since v0.0.63; skin tiles EXPERIMENTAL, off by
        # default (docs/PAYLOAD_SHARING.md)
        for flag in ('file_aliases', 'shared_skins', 'shared_shapes', 'skin_tiles'):
            if getattr(args, flag, 'off') == 'on':
                image_options += ['--' + flag.replace('_', '-')]
        if getattr(args, 'shared_sky_source', None) is not None:
            image_options += ['--shared-sky-source', str(args.shared_sky_source.resolve())]
        if getattr(args, 'seyda_recorded', None) is not None:
            image_options += ['--seyda-recorded', str(args.seyda_recorded)]
        image_options += seyda_terrain_cull_options(args)
        # Entity tracker against the last release (BUILD-DRESSING-EXCLUDED-32): a placement the
        # release had and this image lacks stops the image step unless the loss is accepted.
        if not getattr(args, 'no_entity_baseline', False) and ENTITY_BASELINE.is_file():
            image_options += ['--entity-baseline', str(ENTITY_BASELINE)]
        if getattr(args, 'accept_entity_loss', None):
            image_options += ['--accept-entity-loss', args.accept_entity_loss]
        for name in sorted(placeholder_policy.parse(getattr(args, 'allow_placeholder', None))):
            image_options += ['--allow-placeholder', name]
        if getattr(args, 'live_logs', False):
            image_options += ['--live-logs']
        retired = retired_flags.image_option(getattr(args, 'retired_flags_record', None))
        if retired:
            image_options += ['--retired-flags-used', retired]  # image/build.json retired_flags_used
        # The disk layout (tools/layout_plan.py): CLI over --build-config over config/build-defaults.json, resolved
        # here so the image step gets the exact values and records them in build.json.
        import layout_plan
        # Passed only when they differ from the shipped defaults, which the image step resolves itself: a default build's
        # image command (and its stage key) stays as it was.
        disk = layout_plan.resolve(getattr(args, 'disk_layout', None), getattr(args, 'partition_headroom_mib', None),
                                   getattr(args, 'boot_partition_headroom_mib', None), getattr(args, 'build_config', None))
        if disk != layout_plan.resolve():
            image_options += ['--disk-layout', disk['mode'], '--partition-headroom-mib', str(disk['headroom_mib']),
                              '--boot-partition-headroom-mib', str(disk['boot_headroom_mib'])]
        if getattr(args, 'amiga_libs', None) is not None:
            image_options += ['--amiga-libs', str(args.amiga_libs),
                              '--amiga-libs-policy', getattr(args, 'amiga_libs_policy', 'warn')]
        if getattr(args, 'workbench_icon', None) is not None:  # not given = the image step's default (launch)
            image_options += ['--workbench-icon', args.workbench_icon]
        image_options += halloween_cast.full_image_args(args)  # the Halloween cast, image only
        steps = [(name, command + image_options if name == 'image' else command)
                 for name, command in steps]
    if getattr(args, 'skip_dressing', False):
        steps = [(name, command + ['--skip-dressing'] if name in ('interior', 'census', 'area') else command)
                 for name, command in steps]
    if args.stage == 'aga':
        steps = [(name, command + npc_lod_arguments(args, run, name)) for name, command in steps]
    if args.stage == 'aga':
        builder = getattr(args, 'builder_options', None) or resolve_builder(args)
        if builder['builder'] == 'chim':
            # The CHIM world (docs/chim/WORLD_FORMAT.md) of the selected areas, validated, with
            # its statistics (docs/chim/STATS.md). The palette is census's (BUILD-PALETTE-RACE-32).
            image_index = next(i for i, (name, _) in enumerate(steps) if name == 'image')
            steps.insert(image_index, ('chim', tool(
                'chim_build.py', *[part for area in builder['chim_areas'] for part in ('--area', area)],
                '--data-files', args.data_files, '--palette', run / 'intro-scene/id1/gfx/palette.lmp',
                '--out', run / 'chim-world', '--qbsp', tools['qbsp'],
                # opt-in CHIM texture effects (none by default; docs/chim/TEXTURE_EFFECTS.md)
                *[part for e in builder.get('chim_texture_effects', []) for part in ('--texture-effect', e['path'])],
                # opt-in CHIM settings (none by default): detail budget, large-model cut, a debug closer view
                *chim_stage_options(args),
                # how the CHIM world is lit (docs/chim/LIGHTING.md; default hybrid)
                '--lighting-type', builder.get('chim_lighting_type') or 'hybrid',
                '--unit-cache', args.workspace / 'cache/chim-units', '--jobs', jobs, '--validate', '--stats',
                # Seyda Neen's frame reads the scene chain of the same run (chim.seyda: scenery, terrain audit, town.wad).
                '--legacy-run', run,
                # the CHIM heap gate probes the engine's target ABI sizes (chim.heap)
                '--sdk', args.sdk,
                # private -devN tests only: accepted known stair findings (checked in main)
                *[part for fid in (getattr(args, 'accept_known_stair_findings', None) or [])
                  for part in ('--accept-known-stair-findings', fid)],
                # Payload parity: the image's harvest removal and town flora (CHIM-PAYLOAD-PARITY-33).
                *(['--harvest', run / 'harvest'] if any(n == 'harvest' for n, _ in steps) else []),
                *(['--flora', run / 'world-flora-assets'] if any(n == 'world-flora-assets' for n, _ in steps)
                  else []))))
            # The tracker data of this build's own CHIM world (tools/cell_progress_build.py), default on, in its own
            # stage with its own key: run inside the CHIM stage, its code (and the docs it can read) keyed the whole CHIM
            # world, or, left out, under-declared it (BUILD-CHIM-KEY-UNDERDECLARED-35). It never fails the build.
            if not getattr(args, 'no_cell_progress', False):
                steps.insert(image_index + 1, ('cell-progress', tool(
                    'cell_progress_build.py', '--out', run / 'toolkit', '--chim-world', run / 'chim-world',
                    '--data-files', args.data_files, '--never-fail')))
            # The image adds it as one more world volume, gated for classic FFS (tools/chim/disk.py).
            steps = [(name, command + ['--chim-world', str(run / 'chim-world'), '--chim-lighting-type',
                                       builder.get('chim_lighting_type') or 'hybrid'] if name == 'image' else command)
                     for name, command in steps]
            steps = tribunal_mournhold_commands(args, steps, tool, run, tools, jobs)
            # the module bloodmoon-solstheim (Solstheim's outdoor cells; its own file, the module rule above)
            steps = __import__('bloodmoon_solstheim_module').commands(args, steps, tool, run, tools, jobs,
                                                                     module_chim_options)
            steps = chim_sol_test_commands(args, steps, tool, run, tools, jobs)
            steps = chim_layer_image_commands(args, steps, run)
            steps = chim_town_commands(args, builder, steps, tool, run, tools, jobs)
            if getattr(args, 'interior_format', 'chim') == 'chim':
                steps = chim_interior_commands(args, steps, tool, run, tools, jobs)
    if args.no_npc_gallery or __import__("gallery_v2").method(args) == "v2":
        # NPC Gallery v2.0 (the default) bakes nothing: the image step lists the actors the build made
        steps = [(name, command) for name, command in steps if name != "npc-gallery"]
    if getattr(args, 'miniwind', False) and args.stage == 'aga':
        steps = miniwind_commands(args, steps)
    # Quick test builds (--exclude): one table says what each group skips (tools/build_exclusions.py).
    if groups and args.stage == 'aga' and not getattr(args, 'dry_run', False):
        import build_exclusions
        if 'music' in groups:
            # The image takes no soundtrack: drop --music DIR (the stage does not run).
            steps = [(name, _drop_option(command, '--music') if name == 'image' else command) for name, command in steps]
        lost = build_exclusions.removes_placements(groups)
        if lost and not getattr(args, 'accept_entity_loss', None):
            # Placements the group removes are recorded against the release baseline with this reason.
            reason = build_exclusions.summary(lost)
            steps = [(name, command + ['--accept-entity-loss', reason] if name == 'image' and '--entity-baseline' in command
                      else command) for name, command in steps]
        steps = build_exclusions.apply(steps, groups, run=run, area_cells=getattr(args, 'closure_cells', None),
                                       data_files=args.data_files,
                                       closure_groups=getattr(args, 'unreferenced_groups', None))
    if 'chim-interiors' not in dict(steps):  # an exterior MiniWind: no store (MINIWIND-EXTERIOR-CHIM-INTERIORS-52)
        steps = [(n, _drop_option(c, '--chim-interiors') if n == 'image' else c) for n, c in steps]
    # a filter that left the harvest stage out: the CHIM rooms keep their plants (CHIM-ROOM-HARVEST-DOUBLE-48)
    if not any(name == 'harvest' for name, _ in steps):
        steps = [(name, _drop_option(_drop_option(command, '--harvest'), '--data-files')
                  if name == 'chim-interiors' else command) for name, command in steps]
    # --room-batches (tools/room_batches.py): after the MiniWind and exclusion filters, so --held-by names only the room
    # stages this plan runs; a quick build without interiors (--exclude interiors) converts no batch room either
    if args.stage == 'aga' and not getattr(args, 'dry_run', False) and 'interiors' not in (groups or ()):
        steps = room_batch_commands(args, steps, tool, run, tools, jobs)
    # --actor-methods-models naming residents: after the room batches are planned, so their stage is known
    steps = actor_methods_residents(args, steps, run)
    # A direct start (tools/direct_start.py): the image resolves the start against its final maps.
    start = getattr(args, 'direct_start', None)
    character = getattr(args, 'quick_character_record', None)
    if args.stage == 'aga' and not getattr(args, 'dry_run', False) and (start or getattr(args, 'quick_character', None)):
        extra = (['--direct-start', start.text] if start else []) + \
            (['--quick-character', ','.join([character['race'], character['class'], character['name']])]
             if getattr(args, 'quick_character', None) else [])
        steps = [(name, command + extra if name == 'image' else command) for name, command in steps]
    # --world-bounds (tools/world_bounds.py, default on): the image writes aw_world_bounds 1 into the game's
    # defaults; off adds nothing (the image step's command as before).
    if args.stage == 'aga' and not getattr(args, 'dry_run', False):
        from world_bounds import configure as configure_world_bounds, image_arguments
        extra = image_arguments(getattr(args, 'world_bounds_record', None) or configure_world_bounds(args))
        if extra:
            steps = [(name, command + extra if name == 'image' else command) for name, command in steps]
        # --chim-crossing (tools/chim_crossing.py, default 0): 1 adds the image step's --chim-crossing 1 (the image
        # writes "chim crossing 1" into the game's defaults); 0 adds nothing (the image step's command as before).
        from chim_crossing import configure as configure_chim_crossing, image_arguments as crossing_arguments
        extra = crossing_arguments(getattr(args, 'chim_crossing_record', None) or configure_chim_crossing(
            args, (getattr(args, 'builder_options', None) or resolve_builder(args))['builder']))
        if extra:
            steps = [(name, command + extra if name == 'image' else command) for name, command in steps]
        # --player-body / --death-retry (tools/prepare_player_view.py, default on): off adds the image step's
        # --no-player-body / --no-death-retry; on adds nothing.
        from prepare_player_view import configure as configure_player_view, image_arguments as view_arguments
        extra = view_arguments(getattr(args, 'player_view_record', None) or configure_player_view(args))
        if extra:
            steps = [(name, command + extra if name == 'image' else command) for name, command in steps]
    # --skip-census (configure_skip_census): the image writes aw_skip_census 1 into the game's defaults.
    if args.stage == 'aga' and not getattr(args, 'dry_run', False) and \
            (getattr(args, 'skip_census_record', None) or {}).get('on'):
        steps = [(name, command + ['--skip-census'] if name == 'image' else command) for name, command in steps]
    # BUILD-RISKY-STAGES-FIRST-63: the player bodies, the riskiest bake, as their own stage right after the census
    # (tools/player_view_stage.py: a pre-flight of the stored models, then every unit into the image unit cache,
    # beside the world stages); the image step takes them from the unit cache. Not with --player-body off.
    names = [name for name, _ in steps]
    image = dict(steps).get('image')
    # the legacy builder's plan stays as it was (tests/test_chim_no_legacy.py pins it): CHIM builds only
    if 'census' in names and image is not None and '--no-player-body' not in map(str, image) and \
            'player-view' not in names and getattr(args, 'builder', 'chim') != 'legacy':
        # placed before the image (a stage without a DEPENDENCIES row waits for the one before it in the plan, so it
        # must not sit inside the scene chain); it starts once the census is done, risk first (build_parallel.RISK_FIRST)
        steps.insert(names.index('image'), ('player-view', tool(
            'player_view_stage.py', '--data-files', args.data_files,
            '--palette', run / 'intro-scene/id1/gfx/palette.lmp', '--out', run / 'player-view', '--jobs', jobs)))
        record = getattr(args, 'miniwind_record', None)
        if isinstance(record, dict) and isinstance(record.get('stages'), list) and 'image' in record['stages'] \
                and 'player-view' not in record['stages']:
            record['stages'].insert(record['stages'].index('image'), 'player-view')
    # Resolve the shipped format only after exclusions and MiniWind have chosen the actual image.
    # An exterior-only town can have no interior or layer store. No CHIM image means no new flags.
    if image and '--chim-world' in image:
        from chim.filepack import image_steps
        stores = '--chim-interiors' in image or '--chim-layer-world' in image
        single = getattr(args, 'chim_single_volume', False) and disk['mode'] == 'compact'
        if single:
            # an older config with a smaller reserve is refused here, not after hours of stages in the image step
            from chim.single_volume import require_saves
            require_saves(disk)
        steps = image_steps(steps, getattr(args, 'chim_file_blocks', None) or None,
                            (getattr(args, 'chim_store_blocks', None) or None) if stores else None, single,
                            getattr(args, 'model_blocks', None) or None,
                            getattr(args, 'sound_blocks', None) or None,
                            getattr(args, 'area_blocks', None) or None)
    # the plan is written to build-state.json when the first stage starts: every argument a string, checked here in
    # the plan's first second, for the build and for --check alike (BUILD-NPCLOD-PATH-ARG-34)
    from build_parallel import require_plan_arguments
    require_plan_arguments(steps)
    return steps


PRERENDERED_ACTIONS = ('list', 'verify', 'prune')


def storage_pool_dir(args):
    """The storage pool folder: --storage-pool-dir > build config storage_pool_dir > AMIWIND_STORAGE_POOL >
    WORKSPACE/cache/asset-pool-v1 (tools/storage_pool.resolve_dir)."""
    import storage_pool
    from build_font_options import configured_storage_pool_dir
    config, base = configured_storage_pool_dir(args)
    return storage_pool.resolve_dir(args.workspace, getattr(args, 'storage_pool_dir', None), config, base)[0]


def storage_pool_record(args, run, log=print):
    """Check once per build that the pool can be hard-linked with RUN (tools/storage_pool.setting); cached on ARGS.
    No links: one loud warning, and the callers copy instead (never a failed build, BUILD TIME RULE 5)."""
    record = getattr(args, '_storage_pool_record', None)
    if record is None:
        import storage_pool
        from build_font_options import configured_storage_pool_dir
        config, base = configured_storage_pool_dir(args)
        pool, origin = storage_pool.resolve_dir(args.workspace, getattr(args, 'storage_pool_dir', None), config, base)
        record = storage_pool.setting(pool, origin, run, log=log)
        args._storage_pool_record = record
    return record


def storage_pool_enabled(args, version=None):
    setting = getattr(args, 'storage_pool', 'auto')
    if setting == 'auto':
        return bool(re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+-dev[0-9]+', version or VERSION))
    return setting == 'on'


def pool_outputs(args, run, played=False):
    """After a passed build: store the run's outputs (and this build's new prerendered entries) once in the
    storage pool and link them back read-only (tools/storage_pool.py). Never fails the build."""
    if not storage_pool_enabled(args) or getattr(args, 'dry_run', False):
        return None
    import storage_pool
    record = storage_pool_record(args, run, log=lambda line: print(line, flush=True))
    if not record['links'] and storage_pool._can_protect():
        # Pooling across file systems or mounts would add a copy, never save one.
        summary = {'schema': storage_pool.SCHEMA, 'apply': False, 'skipped_reason': record['warning'], 'pool': record}
        try:
            (Path(run) / 'profile').mkdir(parents=True, exist_ok=True)
            (Path(run) / 'profile' / 'storage-pool.json').write_bytes(
                (json.dumps(summary, indent=1, sort_keys=True) + chr(10)).encode('utf-8'))
        except OSError:
            pass
        return summary
    folders = [path for path in sorted(Path(run).iterdir())
               if path.name not in ('logs', 'profile', 'scratch') and not (played and path.name == 'image')]
    try:
        stored = json.loads((Path(run) / 'profile' / 'prerendered.json').read_text())
        folders += [Path(stored['dir']) / relative / 'files' for relative in (stored.get('stored') or {}).values()]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        summary = storage_pool.adopt(storage_pool_dir(args), folders, apply=True,
                                     log=lambda line: print(line, flush=True))
        report = json.dumps(summary, indent=1, sort_keys=True) + chr(10)
        (Path(run) / 'profile' / 'storage-pool.json').write_text(report)
        return summary
    except OSError as exc:
        print(f'[warning] Storage pool not updated ({exc}); the build passed and its files are unchanged.', flush=True)
        return None


def prerendered_action(values):
    """--prerendered list|verify|prune DIR (tools/prerendered.py); nothing is built."""
    if len(values) != 2:
        raise ValueError(f'--prerendered {values[0]} takes the store folder: --prerendered {values[0]} DIR')
    import prerendered
    return prerendered.main([values[0], values[1]])


def without_option(command, flag):
    """command without `flag VALUE` (every occurrence)."""
    out, skip = [], False
    for part in command:
        if skip:
            skip = False
        elif str(part) == flag:
            skip = True
        else:
            out.append(part)
    return out


def miniwind_commands(args, steps):
    """The AmiWind "MiniWind" Playtester Build plan (tools/miniwind.py): the
    normal CHIM plan without the stages it leaves out, and an image step that
    ships Balmora only, with the boot notice and logo lines generated from the
    stages that remain. Recorded on args for the build receipt."""
    import miniwind
    scope = getattr(args, 'miniwind_scope', None) or miniwind.DEFAULT_SCOPE
    town = getattr(args, 'miniwind_town', None) or miniwind.TOWN
    debug = getattr(args, 'miniwind_debug', False)
    steps, left_out = miniwind.plan(steps, scope, town)
    # Stages the build type never generates: world flora, the extra towns and the
    # NPC gallery (the exterior scope sets --no-npc-gallery, which drops it earlier).
    from build_font_options import DEFAULT_CONFIG
    default_areas = json.loads(DEFAULT_CONFIG.read_text(encoding='utf-8')).get('chim_areas', [])
    for name in ('world-flora-assets', 'world-flora',
                 *(['npc-gallery'] if __import__('gallery_v2').method(args) == 'baked' else []),
                 *('town-' + t for t in town_selection(args)['left_out']),
                 *('chim-town-' + a for a in default_areas if a != town),
                 # and their rooms (tools/chim_rooms.py), for the default areas that list rooms
                 *('chim-rooms-' + a for a in default_areas if a not in (town, 'balmora')
                   and __import__('chim_rooms').has_rooms(a))):
        left_out.setdefault(name, miniwind.omitted(name, scope, town))
    if not room_batch_selection(args):
        # the default build converts every room batch; a MiniWind takes batch numbers only (--room-batches N)
        left_out.setdefault('chim-room-batches', 'room batches: a MiniWind converts the batches named with '
                                                 '--room-batches N only')
    names = [name for name, _ in steps]
    if 'chim' not in names:
        raise ValueError('--miniwind needs the CHIM builder stage')
    if town != miniwind.TOWN and not {'town-' + town, 'chim-town-' + town} & set(names):
        raise ValueError('--miniwind-town %s: the plan has no stage for it (chim-town-%s or town-%s)' % (town, town, town))
    feature_line = miniwind.features_line(names, scope, town)
    miniwind.data_file(feature_line, town, debug=debug)  # the engine's limits, before any stage runs
    description = getattr(args, 'miniwind_description', None)
    if scope == 'interior':
        # the interior scope converts its start room only (MINIWIND-NO-INTERIOR-SCOPE-42)
        cell = interior_start_cell(args)
        steps = [(name, [*command, '--only-cell', cell] if name == 'chim-rooms-' + town else command)
                 for name, command in steps]
    image = []
    for name, command in steps:
        if name == 'image':
            # Seyda Neen's region conversion and the open world are not built; the
            # release entity baseline would count every Seyda placement as lost.
            for flag in ('--world-scenery', '--canonical-land-source', '--entity-baseline', '--gallery'):
                command = without_option(command, flag)
            if town != miniwind.TOWN:
                # no Balmora in another town's sandbox: no layout repair, no Balmora night-window scenery
                for flag in ('--balmora-cache', '--balmora-scenery'):
                    command = without_option(command, flag)
            command = [*command, *([] if {'--no-npc-gallery', '--gallery-v2'} & set(command) else ['--no-npc-gallery']),
                       '--miniwind', '--miniwind-features', feature_line,
                       *(['--miniwind-description', description] if description else []),
                       *(['--miniwind-boot', args.miniwind_boot] if getattr(args, 'miniwind_boot', None) else []),
        *halloween_cast.image_args(args),
                       # only a non-default scope adds an option: the full scope's command stays as it was
                       *([miniwind.SCOPE_OPTION, scope] if scope != miniwind.DEFAULT_SCOPE else []),
                       *([miniwind.TOWN_OPTION, town] if town != miniwind.TOWN else []),
                       *([miniwind.DEBUG_OPTION] if debug else []),
                       *([miniwind.MAP_INSPECTION_OPTION] if getattr(args, 'miniwind_map_inspection', False) else []),
                       *(['--default-draw-distance', str(args.chim_draw_distance)]
                         if getattr(args, 'chim_draw_distance', None) else [])]
        image.append((name, command))
    args.miniwind_record = miniwind.record(names, left_out, description, scope, town, debug,
                                           debug_settings(args))
    return image


def chim_stage_options(args):
    """chim_build.py options of the opt-in CHIM settings (--chim-detail-budget, --chim-cut-models-over,
    --chim-draw-distance); none by default, so a default command line stays unchanged."""
    out = []
    if getattr(args, 'chim_detail_budget', None):
        out += ['--detail-budget', args.chim_detail_budget]
    if getattr(args, 'chim_cut_models_over', None) is not None:
        out += ['--cut-models-over', str(args.chim_cut_models_over)]
    if getattr(args, 'chim_draw_tiles', None) == 'on':
        out += ['--draw-tiles', 'on']
    if getattr(args, 'chim_draw_distance', None):
        out += ['--draw-distance', str(args.chim_draw_distance)]
    if getattr(args, 'chim_terrain_shoreline', 'on') != 'on':
        out += ['--terrain-shoreline', args.chim_terrain_shoreline]
    if getattr(args, 'chim_terrain_resident_detail', 'on') != 'on':
        out += ['--terrain-resident-detail', args.chim_terrain_resident_detail]
    if getattr(args, 'chim_terrain_hull', None) not in (None, 'auto'):
        out += ['--terrain-hull', args.chim_terrain_hull]
    if getattr(args, 'chim_terrain_refs', None) not in (None, 'off'):
        out += ['--terrain-refs', args.chim_terrain_refs]
    if getattr(args, 'chim_model_hull_patch', 'on') not in (None, 'on'):
        out += ['--model-hull-patch', args.chim_model_hull_patch]
    if getattr(args, 'chim_model_bevels', None) not in (None, 'profile'):
        out += ['--model-bevels', args.chim_model_bevels]
    if getattr(args, 'chim_fence_twosided_faces', None) not in (None, 'off'):
        out += ['--fence-twosided-faces', args.chim_fence_twosided_faces]
    if getattr(args, 'chim_placement_format', None) not in (None, '0.7'):
        out += ['--placement-format', args.chim_placement_format]
    if getattr(args, 'chim_reach_index', None) not in (None, 'copies'):
        out += ['--reach-index', args.chim_reach_index]
    # generate by default since v0.0.47 (world format 0.11); compact and generate need terrain references, so a
    # build with --chim-terrain-refs off keeps the BSP29 brush images (the method before)
    if getattr(args, 'chim_terrain_pack', None) not in (None, 'bsp29') and \
            getattr(args, 'chim_terrain_refs', None) not in (None, 'off'):
        out += ['--terrain-pack', args.chim_terrain_pack]
    if getattr(args, 'chim_mesh_method', None) not in (None, 'table'):
        out += ['--mesh-method', args.chim_mesh_method]
    if getattr(args, 'chim_model_weld', None) not in (None, 'base'):
        out += ['--model-weld', args.chim_model_weld]
    # turbulent by default since v0.0.47 (decided for the project, 2026-10-21); off = the still texture of before
    uv_scroll = getattr(args, 'chim_uv_scroll', None) or 'turbulent'
    if uv_scroll != 'off':
        out += ['--uv-scroll', uv_scroll]
    # EXPERIMENTAL placement light levels (CHIM-MESHLESS-LIGHTS-33): off by default, so a default command line
    # stays unchanged
    if getattr(args, 'chim_placement_light', None) not in (None, 'off'):
        out += ['--placement-light', args.chim_placement_light]
    if getattr(args, 'chim_regions_cells', None):
        # the cells themselves (resolve_chim_regions), so the stage key covers exactly them
        out += ['--chim-regions-cells', args.chim_regions_cells]
    return out


def chim_region_skip(args):
    """The open-world stages' option for the CHIM region cells (docs/BUILD_MANIFEST.md step 2): they make no legacy map
    for those cells. Only with region rows from the game data (--chim-region-rows game-data, the default); the earlier
    method (legacy) reads the legacy map, so it is still made (the manifest records why)."""
    cells = getattr(args, 'chim_regions_cells', None)
    if not cells or (getattr(args, 'chim_region_rows', None) or 'game-data') != 'game-data':
        return []
    return ['--chim-regions-cells', cells]


# The default of a full CHIM build with no --chim-regions (BUILD-CHIM-CELLS-PRIVATE-LIST-47): the cell list and the
# public tracker reference in the source tree. Kept here, not in tools/chim/regions.py, so no stage's source closure
# names these files: the chim stage gets the resolved cells on its command line and is keyed on exactly them.
CHIM_CELLS_DEFAULT_NAME = 'config/chim-cells.json'
CHIM_CELLS_DEFAULT = ROOT / 'config' / 'chim-cells.json'
# The recordless open sea inside the base game's box (tools/chim/sea_grid.py, SOL-SEA-CROSSING-68): part of the
# default cell list, after every other cell (tools/chim/regions.py, the recordless rule)
CHIM_SEA_GRID_DEFAULT = ROOT / 'config' / 'chim-sea-grid.json'
CHIM_CELLS_STATUS_DEFAULT = ROOT / 'docs' / 'chim' / 'cell-progress-reference.json'


def resolve_chim_regions(args, builder=None):
    """--chim-regions: the preflight of the selected cells against the tracker file, in seconds, before any stage
    (tools/chim/regions.py); sets args.chim_regions_cells (the chim stage's cells) and returns the record for the
    build log, or None when the build has no CHIM region cells. A full CHIM build without --chim-regions takes the
    cell list in the source tree (config/chim-cells.json, the release cells since v0.0.43) checked against the
    public tracker reference (BUILD-CHIM-CELLS-PRIVATE-LIST-47); --chim-regions none builds none (the earlier
    default, kept selectable)."""
    from chim import regions as chim_regions
    args.chim_regions_table = None
    values = list(getattr(args, 'chim_regions', None) or [])
    if chim_regions.NONE in values:
        if values != [chim_regions.NONE]:
            raise ValueError('--chim-regions none cannot be combined with other --chim-regions values')
        args.chim_regions_cells = None
        return None
    default = False
    if not values:
        builder = builder or resolve_builder(args)
        if builder['builder'] != 'chim' or getattr(args, 'miniwind', False):
            args.chim_regions_cells = None
            return None
        values, default = ['@' + str(CHIM_CELLS_DEFAULT)], True
        if CHIM_SEA_GRID_DEFAULT.is_file():
            values.append('@' + str(CHIM_SEA_GRID_DEFAULT))
        # The base world's cell list is this list alone, whatever expansions are selected: an expansion's cells (its
        # named set, tools/chim/regions.py layer_sets) belong to its build module (resolve_tribunal_mournhold below
        # for Mournhold's districts), so the base world's cell list, checklist and stages are the ones of a build
        # without expansions. (Until v0.0.67-dev2 the selected layers' sets were meant to be added here, but this runs
        # before the masters are selected, so no build ever took one: BUILD-LAYER-SETS-NEVER-TAKEN-67.)
    builder = builder or resolve_builder(args)
    if builder['builder'] != 'chim':
        raise ValueError('--chim-regions needs the CHIM builder (--builder chim)')
    if getattr(args, 'miniwind', False):
        raise ValueError('--chim-regions is for full builds; a MiniWind sandbox builds one town')
    # the tracker file: the public reference in the source tree unless one is given
    status = getattr(args, 'chim_regions_status', None) or CHIM_CELLS_STATUS_DEFAULT
    args.chim_regions_status = status
    # the earlier region method (--chim-region-rows legacy) copies one legacy map per cell: only it refuses divided
    # cells (CHIM-REGION-DIVIDED-CELLS-36); the default makes one frame row for the whole cell
    one_map = (getattr(args, 'chim_region_rows', None) or 'game-data') == 'legacy'
    table, problems = chim_regions.plan(values, status, towns=builder['chim_areas'], one_map_only=one_map)
    problems += chim_regions.ocean_land_problems(chim_regions.table_kinds(table), getattr(args, 'data_files', None))
    problems += chim_regions.owned_land_problems(chim_regions.table_kinds(table), getattr(args, 'data_files', None))
    # the recordless open sea of the map's box: no master has a record for any of them (seconds, SOL-SEA-CROSSING-68)
    problems += chim_regions.recordless_problems(table, getattr(args, 'data_files', None))
    # the world terrain planner's ocean rule, from the master in seconds (CHIM-OCEAN-CELL-RECORD-ROUTING-43)
    replaced, routing, more = chim_regions.ocean_map_split(chim_regions.table_kinds(table),
                                                           getattr(args, 'data_files', None))
    problems += more
    if replaced or routing:
        print('CHIM regions ocean cells: %d with a CELL record replace their classic map in place%s; %d get a '
              'routing row%s' % (len(replaced), (' (%s)' % ' '.join('%d,%d' % c for c in replaced)) if replaced else '',
                                 len(routing), (' (%s)' % ' '.join('%d,%d' % c for c in routing)) if routing else ''),
              flush=True)
    if problems:
        hint = (' (the default cell list %s; --chim-regions none builds without CHIM region cells)'
                % CHIM_CELLS_DEFAULT_NAME) if default else ''
        raise ValueError('CHIM regions preflight failed before any stage%s:%s' % (hint, chr(10) + '  ')
                         + (chr(10) + '  ').join(problems))
    args.chim_regions_cells = chim_regions.encode_cells(chim_regions.table_kinds(table),
                                                        after=chim_regions.table_after(table))
    args.chim_regions_table = (table, chim_regions.load_status(status))  # the world manifest
    c = table['counts']
    shown = ('default (%s)' % CHIM_CELLS_DEFAULT_NAME) if default else ', '.join(values)
    print('CHIM regions --chim-regions %s, tracker %s: %d cells on CHIM (%s) in %d frames, %d groups; %d '
          'dropped (inside a town frame); their open-world maps are replaced by CHIM frame maps'
          % (shown, Path(status).name, c['cells'], chim_regions.kind_summary(c), c['frames'], c['components'],
             len(table['dropped'])), flush=True)
    return {'selection': table['selection'], 'counts': c, 'dropped': table['dropped'], 'default': default}


TRIBUNAL_MASTER = 'Tribunal.esm'


def resolve_tribunal_mournhold(args, builder=None):
    """The module tribunal-mournhold's cells (MOURNHOLD-EXTERIOR-CELLS-66): Mournhold's presented districts that the
    tracker reference calls finished (the named set of Tribunal.esm, tools/chim/regions.py layer_sets), as the
    module's own cell list args.tribunal_mournhold_cells; None when the module is not built: Tribunal not selected
    (--no-dlc, --dlc bloodmoon), no CHIM builder, a MiniWind sandbox, a cell list of the caller's own (--chim-regions:
    a test of named cells builds those and nothing else), --presented-exteriors off, or no finished district cell.
    The base world's cell list (resolve_chim_regions) never holds these cells. Returns the record for the build log."""
    from chim import regions as chim_regions
    import build_cache
    args.tribunal_mournhold_cells = None
    # the selection itself (--dlc / --no-dlc): args.expansion_layers is set only later, with the game data check
    # (BUILD-LAYER-SETS-NEVER-TAKEN-67: read from there, the masters were always empty here)
    masters = build_cache.master_list(expansion_selection(args))
    if TRIBUNAL_MASTER not in masters or getattr(args, 'miniwind', False) or getattr(args, 'chim_regions', None):
        return None
    if (getattr(args, 'presented_exteriors', None) or 'on') == 'off':
        return None
    builder = builder or resolve_builder(args)
    if builder['builder'] != 'chim':
        return None
    status = getattr(args, 'chim_regions_status', None) or CHIM_CELLS_STATUS_DEFAULT
    table, problems = chim_regions.plan([chim_regions.layer_sets()[TRIBUNAL_MASTER]], status, towns=())
    kinds = chim_regions.table_kinds(table)
    problems += chim_regions.owned_land_problems(kinds, getattr(args, 'data_files', None))
    if problems:
        raise ValueError('The module tribunal-mournhold (Mournhold\'s districts) failed its cell preflight before any '
                         'stage (--presented-exteriors off builds without it):' + (chr(10) + '  ')
                         + (chr(10) + '  ').join(problems))
    if not kinds:
        return None
    args.tribunal_mournhold_cells = chim_regions.encode_cells(kinds)
    c = table['counts']
    print('Module tribunal-mournhold: %d Mournhold district cells in %d frames, a world of their own (the stages '
          'tribunal-mournhold-data and tribunal-mournhold); %d dropped' % (c['cells'], c['frames'], len(table['dropped'])),
          flush=True)
    return {'selection': table['selection'], 'counts': c, 'dropped': table['dropped']}


def debug_settings(args):
    """What a DEBUG ONLY MiniWind build changes from a playtest (recorded in its receipts)."""
    out = {}
    if getattr(args, 'chim_draw_distance', None):
        out['draw_distance'] = args.chim_draw_distance
    if getattr(args, 'chim_detail_budget', None):
        out['detail_budget'] = args.chim_detail_budget
    if getattr(args, 'chim_cut_models_over', None) is not None:
        out['cut_models_over'] = args.chim_cut_models_over
    if getattr(args, 'chim_draw_tiles', None) == 'on':
        out['draw_tiles'] = 'on'
    if getattr(args, 'accept_known_stair_findings', None):
        out['accepted_stair_findings'] = list(args.accept_known_stair_findings)
    return out


def _drop_option(command, flag):
    if flag not in command:
        return command
    index = command.index(flag)
    return command[:index] + command[index + 2:]


def execute(steps, run, metadata):
    if metadata.get('compiler_jobs', 1) > 1 and not metadata.get('serial_stages', False):
        from build_parallel import execute_parallel
        return execute_parallel(steps, run, metadata, ROOT)
    from build_parallel import create_run, require_plan_arguments
    require_plan_arguments(steps)       # before the run folder and the first stage (BUILD-NPCLOD-PATH-ARG-34)
    create_run(run, metadata)
    receipt = {**metadata, "status": "running", "steps": []}
    from build_parallel import state_text
    def save():
        temporary = run / "build-state.tmp"
        temporary.write_text(state_text(receipt))
        temporary.replace(run / "build-state.json")
    save()
    import build_profile
    profile = build_profile.start(run, steps, metadata)
    for number, (name, command) in enumerate(steps, 1):
        log = run / "logs" / f"{number:02}-{name}.log"
        title = name + " (pre-baking in-game character models...)" if name == "npc-gallery" else name
        section(f"Build [{number}/{len(steps)}]: {title}")
        print(f"Log: {log}", flush=True)
        entry = {"name": name, "command": command, "status": "running", "log": str(log),
                 "jobs": metadata.get("compiler_jobs", 1)}
        receipt["steps"].append(entry)
        save()
        start = time.monotonic()
        try:
            with log.open("w") as output:
                with Progress(f"[{number}/{len(steps)}] {name}"), live_log(log):
                    from build_parallel import THREAD_LIMITS
                    from build_scratch import stage_environment
                    # the fault handler (a native crash names its Python line) and the census when asked
                    # (tools/blas_crash_check.py, BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76): no stage key reads them
                    from blas_crash_check import stage_diagnostics
                    subprocess.run(profile.command(number, name, command, metadata.get('compiler_jobs', 1)),
                                   cwd=ROOT, stdout=output, stderr=subprocess.STDOUT, check=True,
                                   env=dict(os.environ, **THREAD_LIMITS, **stage_diagnostics(), **stage_environment(run),
                                            PYTHONUNBUFFERED='1',
                                            AMIWIND_BUILD_JOBS=str(metadata.get('compiler_jobs', 1))))
        except (OSError, subprocess.CalledProcessError, KeyboardInterrupt) as exc:
            status = "cancelled" if isinstance(exc, KeyboardInterrupt) else "failed"
            entry.update(status=status, elapsed_seconds=round(time.monotonic() - start, 3))
            if isinstance(exc, subprocess.CalledProcessError):
                entry["returncode"] = exc.returncode     # as the parallel scheduler records it (tools/build_failure.py)
            profile.finished(name, entry)
            receipt["status"] = status
            save()
            profile.close(receipt)
            if status == "failed":
                # the failure details beside the logs, FAILURE.md and failure.json (BUILD-FAILURE-NO-DETAILS-66;
                # tools/build_failure.py never raises); the stage's exit is in its row, not in the error
                try:
                    import build_failure
                    build_failure.write(run, None if isinstance(exc, subprocess.CalledProcessError) else exc)
                except ImportError:
                    pass
            if isinstance(exc, KeyboardInterrupt):
                print(f"Build cancelled. Earlier results and logs retained in {run}", flush=True)
                raise
            raise RuntimeError(f"{name} failed. Earlier results are retained. Read {log}; use a new --name after fixing the problem.") from exc
        entry.update(status="passed", elapsed_seconds=round(time.monotonic() - start, 3))
        profile.finished(name, entry)
        save()
        try:
            # the checks registered for right after this stage, on its output (BUILD-IMAGE-CHECKS-EARLY-66)
            from build_parallel import after_stage_checks
            after_stage_checks(name, run, metadata)
        except RuntimeError as exc:
            receipt["status"] = "failed"
            receipt["not_started"] = [later for later, _ in steps[number:]]
            save()
            profile.close(receipt)
            import build_failure
            build_failure.write(run, exc)
            raise
    receipt["status"] = "passed"
    save()
    profile.close(receipt)


def planned_sources(components):
    """{stage: source digest} of this build's stages from their fingerprint components (tools/build_cache.py), for
    the resource plan (BUILD-MEMPLAN-CHIM-5-OF-22-68); {} without them."""
    import resource_plan
    return {name: resource_plan.sources_digest((c or {}).get('sources')) for name, c in (components or {}).items()
            if isinstance(c, dict)}


def resource_plan_document(args, steps, running, got=None, units=None, sources=None):
    """The resource plan (tools/resource_plan.py) of STEPS of which RUNNING will run, against what the build gets.
    UNITS: {stage: [(cache, usable, held)]}, the unit caches' key lookups of the reuse check (NEW-WORK-FIRST-66).
    SOURCES: {stage: source digest} of this build (planned_sources): measurements of another source are left out."""
    import resource_plan
    got = got or resource_plan.limits(getattr(args, 'resource_memory_gb', None), getattr(args, 'resource_threads', None))
    gathered = resource_plan.gather(args.reuse_from, args.workspace, getattr(args, 'resource_from', None) or (),
                                    'miniwind' if getattr(args, 'miniwind', False) else 'full',
                                    stair_walk_scope(None, getattr(args, 'stair_walk', 'auto')), sources=sources)
    doc = resource_plan.plan(steps, running, resolve_jobs(args.jobs), got, gathered, args.reuse_from, units=units)
    line, record = resource_plan.state_line(resolve_jobs(args.jobs),
                                            max([r['peak_total_mib'] for r in doc['stages']] or [0]))
    doc['machine'] = record
    return doc, line


RESOURCE_PLAN_EXIT = 5   # a stage's single unit is larger than the memory the build gets
UNIT_STOP_EXIT = 6       # --check: the build would stop at its reuse stop (unit caches, whole stages)


def focus_box_preflight(args):
    """EXPANSION-BASE-ONLY-TABLES-66: before any stage, every named activator and container placed in the SELECTED
    masters (the merged master, build_cache.MASTERS_ENV set) has its measured box in tools/prepare_focus.py; the
    v0.0.66-dev2 build met a Bloodmoon activator without one only at its focus stage. Returns the error text, or None
    (also for asset-free dry runs and builds without the focus stage)."""
    if not focus_status(args)[0] or not getattr(args, 'data_files', None):
        return None
    sys.path.insert(0, str(ROOT / 'tools'))
    import prepare_focus
    from mwad.masters import master_path
    try:
        raw = master_path(resolve_data_files(Path(args.data_files))).read_bytes()
    except (OSError, ValueError, TypeError) as exc:   # no game data here (a test tree): the stages report it themselves
        print('Focus box preflight: skipped (%s)' % exc, flush=True)
        return None
    missing = prepare_focus.missing_boxes(raw)
    print('Focus box preflight: %d placed, named activators and containers of the selected masters lack a measured '
          'box' % len(missing), flush=True)
    if not missing:
        return None
    return ('the focus table has no measured box for %d models of the selected masters (tools/prepare_focus.py '
            'FOCUS_BOXES / CONTAINER_BOXES): %s' % (len(missing), ', '.join('%s %s (%s)' % row for row in missing[:20])))


def reuse_all_request(args):
    """build_cache.prepare's reuse_all request: None without --reuse-all-available; 'strict' (the first-minute stop) when
    it was given, False when it is the default of a plain build (BUILD-OFFER-EARLIER-RUNS-67: notices, no stop)."""
    if not getattr(args, 'reuse_all_available', False):
        return None
    record = getattr(args, 'reuse_default_record', None)
    return {'workspace': str(Path(args.workspace).resolve()), 'allowed': getattr(args, 'allow_rebuild_map', {}),
            'strict': not (record and record.get('on'))}


def unit_stop_check(args, tools, run):
    """`build.py --check` with --reuse-from or --reuse-all-available: the stage plan and the reuse stop of the build's
    first minute (build_cache.prepare with the same options: every stage's key, the reuse plan, the reuse preflight,
    and with --reuse-all-available the unit-cache report and its STOP lines), read only: no run folder, no stage index
    written (build_cache.CHECK_ONLY). Returns 0, or UNIT_STOP_EXIT when the build would stop there
    (PLAN-CHECK-UNIT-STOPS-66)."""
    import build_cache
    steps = commands(args, tools, run)
    # the same steps the build prepares: its world-terrain, world-scenery and world-flora commands carry the exterior
    # checklist (--exterior-plan) and its image the terrain folder (--exterior-terrain); without them their keys differ
    # from every earlier build's, the plan runs the three stages and the unit stop counts their stored units
    # (BUILD-REUSE-STOP-COUNTS-STORED-GROUP-64, second cause)
    if getattr(args, 'exterior_checklist', None) is not None:
        import exterior_plan
        steps = exterior_plan.bind_steps(steps, run / 'exterior-checklist.json')
    with Progress("Recording input, tool and source checksums for the reuse check"):
        metadata = provenance(args, tools)
    metadata['expansion_layers'] = getattr(args, 'expansion_layers', None)
    if getattr(args, 'exterior_checklist', None) is not None:
        # as the build records it: the unit report reads how many cells get an open-world map (reuse_all.region_limits)
        metadata['exterior_checklist'] = args.exterior_checklist['summary']
    os.environ[build_cache.MASTERS_ENV] = ','.join((metadata['expansion_layers'] or {}).get('masters')
                                                   or build_cache.master_list([]))
    problem = focus_box_preflight(args)
    if problem:
        print(f'Check FAILED: the build would stop before its first stage: {problem}', flush=True)
        return UNIT_STOP_EXIT
    lock = getattr(args, '_input_lock', None)
    lock_path = lock.save() if lock is not None else None
    if lock_path:
        os.environ['AMIWIND_INPUTS_LOCK'] = str(lock_path)
    metadata['build_argv'] = [str(part) for part in getattr(args, '_argv', None) or []]
    forced = [name for name in (getattr(args, 'rebuild_stage', '') or '').split(',') if name]
    print('Reuse check (--check): the stage plan and the reuse stop of this build, before any stage', flush=True)
    keep = build_cache.CHECK_ONLY
    build_cache.CHECK_ONLY = True
    try:
        build_cache.prepare(steps, run, metadata, args.reuse_from, args.reuse_mode,
                            scope=getattr(args, 'fingerprint_scope', 'units'), pool=storage_pool_dir(args),
                            forced=forced, accept_rebuild=getattr(args, 'accept_rebuild', False),
                            reuse_all=reuse_all_request(args))
    except ValueError as exc:
        print(f'Check FAILED: the build would stop before its first stage: {exc}', flush=True)
        return UNIT_STOP_EXIT
    finally:
        build_cache.CHECK_ONLY = keep
        # the stage source analysis of this source tree, for aw submit's check and the build that follow
        # (BUILD-PREFLIGHT-SERIAL-REPEATED-66): valid whether or not the plan stops, it depends on the files only
        save_preflight_analysis()
    print('Reuse check (--check): passed (no reuse stop)', flush=True)
    record = getattr(args, 'reuse_default_record', None)
    if record and record.get('on'):
        # the default build's question and cached-build notice as the build would print them (BUILD-OFFER-EARLIER-RUNS-67)
        import reuse_all
        reuse_all.settle_default(record, metadata.get('stage_cache') or {}, len(steps), args.workspace,
                                 interactive=False, write=lambda line: print(line, flush=True), check=True)
    problems = stored_early_problems(args, metadata, steps, run)
    if problems:
        print('Check FAILED: the build would stop before its first stage: early checks: %d problem%s:\n  %s' % (
            len(problems), '' if len(problems) == 1 else 's', '\n  '.join(problems)), flush=True)
        return UNIT_STOP_EXIT
    return 0


def early_masters(args):
    """The selected masters in load order, for the early checks (tools/build_preflight.py EarlyContext)."""
    try:
        import build_cache
        return build_cache.master_list(expansion_selection(args))
    except Exception:  # noqa: BLE001 - a check that needs them says so itself
        return []


def stored_early_problems(args, metadata, steps, run):
    """The registered early checks of the stored outputs this build reuses (tools/build_preflight.py EARLY_CHECKS,
    phase 'stored'; BUILD-IMAGE-CHECKS-EARLY-66): after the reuse plan, before the first stage; the build and its
    --check run them alike. Returns [problem]; each check prints one line."""
    import build_preflight
    reused = {name: row.get('from') for name, row in ((metadata.get('stage_cache') or {}).get('reused') or {}).items()
              if isinstance(row, dict) and row.get('from') and not str(row['from']).startswith('prerendered ')}
    return build_preflight.early_problems(build_preflight.EarlyContext(
                'stored', args, masters=early_masters(args), run=run, reused=reused,
                steps=[name for name, _ in steps], log=lambda line: print(line, flush=True),
                keys=(metadata.get('stage_cache') or {}).get('fingerprints')))


def save_preflight_analysis():
    """Keep this process's stage source analyses for the next check or build of the same tree (never fails)."""
    try:
        import fingerprint_prefetch
        fingerprint_prefetch.save_analyses(log=lambda line: print(line, flush=True))
    except Exception as exc:  # noqa: BLE001 - only an accelerator of the next start
        print(f'Pre-flight: the stage source analysis was not kept ({type(exc).__name__}: {exc})', flush=True)


def resource_plan_main(args, steps):
    """`build.py --resource-plan ...`: the checklist of this build, read only (the reuse plan from --reuse-from in
    seconds, as build.py --reuse-plan). Exit 0 (OK or WILL THROTTLE) or RESOURCE_PLAN_EXIT (WILL NOT FIT)."""
    import resource_plan
    names = [name for name, _ in steps]
    running = set(names)
    if args.reuse_from:
        import build_cache
        try:
            result = build_cache.predict_preflight(args.reuse_from, getattr(args, 'fingerprint_scope', 'units'))
            old_steps, _state = build_cache.old_run_steps(Path(args.reuse_from), ROOT)
            old = {name for name, _ in old_steps}
            rebuilt = {row['stage'] for row in result.get('rows') or []}
            running = {name for name in names if name not in old or name in rebuilt}
            print('Resource plan: reuse plan from %s: %d of %d stages run (%d reused)'
                  % (args.reuse_from, len(running), len(names), len(names) - len(running)), flush=True)
        except (OSError, ValueError, KeyError) as exc:
            print('Resource plan: reuse plan unavailable (%s: %s); every stage counted as running'
                  % (type(exc).__name__, exc), flush=True)
    sources = None
    if args.reuse_from:
        import build_cache
        sources = planned_sources(build_cache.PREDICTED_COMPONENTS.get(str(Path(args.reuse_from)))) or None
    doc, line = resource_plan_document(args, steps, running, sources=sources)
    print(line, flush=True)
    for text in resource_plan.checklist(doc):
        print(text, flush=True)
    rendered = resource_plan.text(doc)   # validated even when not written
    out = getattr(args, 'resource_plan_json', None)
    if out:
        Path(out).write_text(rendered, encoding='utf-8', newline='\n')
        print('Resource plan written: %s' % out, flush=True)
    return RESOURCE_PLAN_EXIT if doc['refusals'] else 0


def resource_preflight(args, steps, metadata, run=None):
    """The resource plan before the first stage of every build (input schema rule): printed, recorded as
    RESOURCE-PLAN.json in the run folder, the stage units handed to the scheduler's memory guard; a stage that
    WILL NOT FIT refuses the build here (--resource-check fail), before any stage runs. RUN: this build's run folder
    (its stages' fingerprint components, so measurements of another source are left out)."""
    mode = getattr(args, 'resource_check', 'fail')
    if getattr(args, 'memory_preflight', None):
        # the first minute's memory check (tools/memory_need.py): build-state.json and build-summary.md keep its lines
        metadata['memory_preflight'] = args.memory_preflight
    if mode == 'off' or args.dry_run:
        print('Resource plan: skipped (%s)' % ('--resource-check off' if mode == 'off' else '--dry-run'), flush=True)
        return None
    import resource_plan
    reused = set((metadata.get('stage_cache') or {}).get('reused') or {})
    running = {name for name, _ in steps if name not in reused}
    units = ((metadata.get('stage_cache') or {}).get('minute_one') or {}).get('units')
    sources = None
    if run is not None:
        import build_cache
        components = build_cache.DETAILS.get(str(run))
        sources = (planned_sources(components) if components is not None
                   else resource_plan.run_sources(run)) or None
    try:
        doc, line = resource_plan_document(args, steps, running, units=units, sources=sources)
        rendered = resource_plan.text(doc)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        # a plan that cannot be made is reported, never a reason to stop a build (the stages size themselves)
        print('Resource plan: could not be made (%s: %s); the build goes on' % (type(exc).__name__, exc), flush=True)
        return None
    print(line, flush=True)
    for item in resource_plan.checklist(doc):
        print(item, flush=True)
    metadata.setdefault('_run_files', {})[resource_plan.FILE] = rendered
    metadata['resource_plan'] = {'file': resource_plan.FILE, 'verdict': doc['verdict'],
                                 'advisory': (doc['advisory'] or {}).get('text'), 'refusals': doc['refusals']}
    metadata['resource_plan_units'] = {r['stage']: r['worker_mib'] for r in doc['stages'] if r['worker_mib'] >= 64}
    metadata['resource_plan_parents'] = {r['stage']: r['parent_mib'] for r in doc['stages'] if r['worker_mib'] >= 64}
    # NEW-WORK-FIRST-66: the stages with no history (new content) start first among the ready ones
    if doc.get('new_work'):
        metadata['resource_plan_new'] = list(doc['new_work'])
    # BUILD-CHIM-POOL-MEMORY-THROTTLE-59: stages the plan runs alone, and the memory-heavy stages held back beside them
    if doc.get('alone'):
        metadata['resource_plan_alone'] = list(doc['alone'])
        metadata['resource_plan_heavy'] = list(doc.get('memory_heavy') or doc['alone'])
    if doc['refusals']:
        if mode == 'fail':
            raise ValueError('Resource plan refused the build before any stage (WILL NOT FIT):\n  '
                             + '\n  '.join(doc['refusals']) + '\nGive the build more memory (--memory or its lease) '
                             'or pass --resource-check warn to build anyway')
        print('WARNING: resource plan: WILL NOT FIT (--resource-check warn: building anyway): '
              + '; '.join(doc['refusals']), flush=True)
    return doc


def resource_after_build(args, run):
    """After a passed build: the actual peaks next to the estimates in RESOURCE-PLAN.json, and the history."""
    if getattr(args, 'resource_check', 'fail') == 'off' or args.dry_run:
        return []
    import resource_plan
    try:
        return resource_plan.after_build(run, args.workspace, log=lambda line: print(line, flush=True))
    except Exception as exc:  # noqa: BLE001 - bookkeeping; never fails a passed build
        print('Resource plan: actual peaks not recorded (%s: %s)' % (type(exc).__name__, exc), flush=True)
        return []


PERF_GUARD_EXIT = 3   # the stages passed and their outputs are valid; the perf guard failed the build result


def perf_guard_step(args, run):
    """The perf guard after a passed build (tools/perf_guard.py): table printed, perf-guard.json/.txt in the run
    folder, a passed run's sections added to the baselines. Returns the build's exit code: PERF_GUARD_EXIT when the
    guard fails with --perf-guard fail (also when the guard itself could not run: a guard that cannot judge never
    passes silently), else 0."""
    mode = getattr(args, 'perf_guard', 'fail')
    if mode == 'off' or args.dry_run or args.no_profile or not (run / 'build-profile.json').is_file():
        why = ('--perf-guard off' if mode == 'off' else '--dry-run' if args.dry_run
               else 'no build profile (--no-profile)')
        print(f'Perf guard: skipped ({why})', flush=True)
        return 0
    import perf_guard
    print('Perf guard: started', flush=True)
    try:
        result = perf_guard.check(run, getattr(args, 'perf_guard_baselines', None), record=True)
    except Exception as exc:  # noqa: BLE001 - reported, and fails the result in fail mode
        print(f'Perf guard: FAILED to run ({type(exc).__name__}: {exc})', flush=True)
        try:
            (run / perf_guard.RESULT_NAME).write_text(json.dumps(
                {'schema': perf_guard.SCHEMA, 'verdict': 'error', 'detail': f'{type(exc).__name__}: {exc}'}) + '\n', encoding='utf-8', newline='\n')
        except OSError:
            pass
        return PERF_GUARD_EXIT if mode == 'fail' else 0
    if result['verdict'] == 'failed':
        print(f"PERF GUARD FAILED: {result['failed']} section(s) regressed or ran on a fraction of the cores "
              f"({run / perf_guard.TABLE_NAME}); the stages passed and their outputs stay valid and reusable"
              + ('' if mode == 'fail' else ' (--perf-guard warn: exit 0)'), flush=True)
        return PERF_GUARD_EXIT if mode == 'fail' else 0
    print(f"Perf guard: passed ({result['waived']} waived, {result['busy']} busy-host, "
          f"{result.get('recorded', 0)} baseline records added)", flush=True)
    return 0


SIZE_GUARD_EXIT = 4   # the stages passed and their outputs are valid; the size guard failed the build result
FLORA_FAUNA_GUARD_EXIT = 7   # the stages passed and their outputs are valid; the flora and fauna census failed it


def size_ledger_step(args, run):
    """The size ledger after a passed image build (tools/size_ledger.py): size-ledger.json in the run folder, read
    by the build summary (table at the end, record in build-summary.json). Returns the guard verdict ('skipped'
    for builds without an image)."""
    if args.stage != 'aga' or args.dry_run:
        print('Size ledger: skipped (%s)' % ('--dry-run' if args.dry_run else 'no image in this build'), flush=True)
        return 'skipped'
    import size_ledger
    return size_ledger.step(run, VERSION, [args.size_baseline] if getattr(args, 'size_baseline', None) else [],
                            getattr(args, 'size_guard', 'auto'), getattr(args, 'size_growth_margin', 0.05),
                            getattr(args, 'size_growth_reason', None), log=lambda line: print(line, flush=True))


def container_count_step(args, run):
    """CONTAINER-WINDOW-59: the container count after a passed image build (tools/container_census.py build_step):
    every placed container of the game masters against what this build makes openable, in the run folder
    (container-census.json, the summary docs/performance/CONTAINERS.json is made from, and the full table). A
    measurement: it never fails the build; its verdict against the known gaps is printed."""
    if args.stage != 'aga' or args.dry_run or not getattr(args, 'data_files', None):
        print('Container count: skipped (%s)' % ('--dry-run' if args.dry_run else 'no image in this build'), flush=True)
        return None
    import container_census
    return container_census.build_step(run, args.data_files, jobs=getattr(args, 'jobs', None),
                                       log=lambda line: print(line, flush=True))


def npc_body_count_step(args, run):
    """NPC-PARTS-RUNTIME-59 (v0.0.72): the bodies' methods measured after a passed image build (tools/npc_body_methods.py
    build_step): every placed person's fused model against its body from the player's parts and the slot mask's hidden
    layers, per place and island-wide, in the run folder (npc-body-methods.json). A measurement: it never fails the
    build."""
    if args.stage != 'aga' or args.dry_run or not getattr(args, 'data_files', None):
        print('Body methods: skipped (%s)' % ('--dry-run' if args.dry_run else 'no image in this build'), flush=True)
        return None
    import npc_body_methods
    return npc_body_methods.build_step(run, args.data_files, log=lambda line: print(line, flush=True))


def flora_count_step(args, run):
    """OUTDOOR-PLANTS-NOT-DRAWN-69: the plant count after a passed image build (tools/flora_draw_census.py build_step):
    every outdoor plant placement of the game masters (flora_ models, organic containers) and the route that draws it
    (a CHIM static, an aw_flora sprite, a harvest entity, or none), in the run folder (flora-draw-census.json and the
    full table). A measurement: it never fails the build; its verdict against the known gaps is printed. A MiniWind
    holds a part of the world only: skipped."""
    if args.stage != 'aga' or args.dry_run or not getattr(args, 'data_files', None) or getattr(args, 'miniwind', False):
        print('Plant count: skipped (%s)' % ('--dry-run' if args.dry_run else 'a MiniWind'
                                             if getattr(args, 'miniwind', False) else 'no image in this build'),
              flush=True)
        return None
    import flora_draw_census
    return flora_draw_census.build_step(run, args.data_files, jobs=getattr(args, 'jobs', None),
                                        log=lambda line: print(line, flush=True))


def world_item_count_step(args, run):
    """WORLD-OBJECT-PLACEMENT-59: the world item count after a passed full image build (tools/room_item_census.py
    world_build_step): every placed item of the game masters a player can take or steal against what this build makes
    of it (drawn, aimable, takeable, its owner kept), in the run folder (world-item-census.json, the summary
    docs/performance/WORLD_ITEMS.json is made from, and world-item-census-full.json, every item with a gap). A
    measurement: it never fails the build; its verdict against the known gaps is printed, and the gate test holds the
    committed measurement to them. A MiniWind holds a part of the world only: skipped."""
    if args.stage != 'aga' or args.dry_run or not getattr(args, 'data_files', None) or getattr(args, 'miniwind', False):
        print('World item count: skipped (%s)' % ('--dry-run' if args.dry_run else 'a MiniWind'
                                                  if getattr(args, 'miniwind', False) else 'no image in this build'),
              flush=True)
        return None
    import room_item_census
    return room_item_census.world_build_step(run, args.data_files, log=lambda line: print(line, flush=True),
                                             jobs=getattr(args, 'jobs', None))


def world_parity_step(args, run, refs_out=None):
    """WORLD-OBJECT-PARITY-SWEEP-72: the world object parity report after a passed full image build
    (tools/world_parity.py build_step): every placed reference of every kind of the game masters (statics, plants,
    activators, doors, containers, lights, items, people, creatures, levelled lists) against what this build carries,
    and the reason class of each one it leaves out, in the run folder (world-parity.json, world-parity.md); the build
    summary shows its numbers (tools/build_digest.py). Runs after the world item and container counts, whose
    per-reference findings it reads. A report: it never fails the build. A MiniWind holds a part of the world only:
    skipped."""
    if args.stage != 'aga' or args.dry_run or not getattr(args, 'data_files', None) or getattr(args, 'miniwind', False):
        print('World parity: skipped (%s)' % ('--dry-run' if args.dry_run else 'a MiniWind'
                                              if getattr(args, 'miniwind', False) else 'no image in this build'),
              flush=True)
        return None
    import world_parity
    return world_parity.build_step(run, args.data_files, jobs=getattr(args, 'jobs', None),
                                   log=lambda line: print(line, flush=True), refs_out=refs_out)


def flora_fauna_count_step(args, run, refs):
    """FLORA-FAUNA-PARITY-SWEEP-76: the flora and fauna census after a passed full image build
    (tools/flora_fauna_census.py build_step), from the world parity report's judged references REFS (world_parity_step:
    no second read of the run): every plant and creature the game masters place, per land and region, placed, rolled at
    run time, deferred, left out or missing, every levelled list against the build's actor table, in the run folder
    (flora-fauna-census.json and .md, the full table). A gate: a gap that no group of config/flora-fauna-census.json
    explains, a group past its most, or a census that could not be made fails the build result
    (FLORA_FAUNA_GUARD_EXIT; the stages passed and their outputs stay valid and reusable). Returns 'passed', 'failed'
    or None (skipped). A MiniWind holds a part of the world only: skipped."""
    if args.stage != 'aga' or args.dry_run or not getattr(args, 'data_files', None) or getattr(args, 'miniwind', False):
        print('Flora and fauna count: skipped (%s)' % ('--dry-run' if args.dry_run else 'a MiniWind'
                                                       if getattr(args, 'miniwind', False) else 'no image in this build'),
              flush=True)
        return None
    import flora_fauna_census
    problems = flora_fauna_census.build_step(run, args.data_files, refs, log=lambda line: print(line, flush=True))
    return 'passed' if problems == [] else 'failed'


def model_census_step(args, run):
    """MODEL-CENSUS-TOOL-67: the model census after a passed image build (tools/model_census.py build_step): every
    placed model's original triangles, what each mesh method makes of it outdoors and in the rooms, whether it keeps
    the model intact, and the method in use, in RUN/model-census/ (docs/MODEL_CENSUS.md). A measurement: it never
    fails the build. Not a stage, so it keys no stage and no stage keys it; each model's result is reused from the
    workspace's cache while its NIF, the census code and the method tables are unchanged. Skipped for dry runs,
    builds without an image and MiniWind builds (AMIWIND_MODEL_CENSUS=on runs it there too; =off skips it)."""
    if args.stage != 'aga' or args.dry_run or not getattr(args, 'data_files', None):
        print('Model census: skipped (%s)' % ('--dry-run' if args.dry_run else 'no image in this build'), flush=True)
        return None
    switch = os.environ.get('AMIWIND_MODEL_CENSUS', '').strip().lower()
    if getattr(args, 'miniwind', False) and switch != 'on':
        print('Model census: skipped (a MiniWind build; AMIWIND_MODEL_CENSUS=on runs it)', flush=True)
        return None
    import model_census
    commit = (getattr(args, 'run_name_record', None) or {}).get('commit')
    return model_census.build_step(run, args.data_files, jobs=getattr(args, 'jobs', None),
                                   cache_dir=Path(args.workspace) / 'cache' / 'model-census-v1', name=Path(run).name,
                                   commit=commit, log=lambda line: print(line, flush=True))


def inclusion_step(args, run):
    """The CHIM inclusion entry of a passed build with a CHIM world (tools/chim_inclusion.py build_step): RUN/toolkit/
    chim-inclusion.json/.js = the repository ledger with this run's entry (state built) on top, so the run's World map
    and the served Toolkit list the build they belong to (TRACKER-INCLUSION-NOT-RUN-SINCE-44-48). Always on; not a
    stage, so it keys no stage and no stage keys it; reused when its inputs are unchanged; under a second (two small
    JSON reads, two writes), run beside the size ledger. A problem is a warning, never a failed build."""
    if args.stage != 'aga' or args.dry_run or not (Path(run) / 'chim-world' / 'chim-source.json').is_file():
        return None
    try:
        import chim_inclusion
        import run_name
        commit = ((getattr(args, 'run_name_record', None) or {}).get('commit')
                  or run_name.source_commit(ROOT, getattr(args, 'source_commit', None))[0])
        return chim_inclusion.build_step(run, VERSION, commit, getattr(args, 'chim_regions_cells', None),
                                         log=lambda line: print(line, flush=True))
    except Exception as exc:     # noqa: BLE001 - never fail a build over the ledger copy
        print('WARNING: the CHIM inclusion entry was not written (%s: %s); the build is unaffected'
              % (type(exc).__name__, exc), flush=True)
        return None


def provenance(args, tools):
    """Capture inputs and build choices once, before any conversion stage runs."""
    def hashes(base, accept):
        return {str(path.relative_to(base)): sha256(path)
                for path in sorted(base.rglob("*")) if path.is_file() and accept(path)}
    builder = getattr(args, "builder_options", None) or resolve_builder(args)
    miniwind = getattr(args, "miniwind", False) and not args.dry_run and args.stage == "aga"
    extra = {"build_type": getattr(args, "miniwind_record", None)} if miniwind else {}
    exterior = miniwind and getattr(args, "miniwind_scope", None) == "exterior"
    mw_town = (getattr(args, "miniwind_town", None) or "balmora") if miniwind else "balmora"
    return {
        "schema": "amiwind-build-receipt-v1", "runtime_version": VERSION,
        **extra,
        # --clean / --public-defaults (tools/clean_build.py): only when given, so a default receipt is unchanged.
        **({"clean": True, "clean_build": args.clean_record} if getattr(args, "clean_record", None) else {}),
        **({"public_defaults": True, "public_defaults_check": args.public_defaults_record}
           if getattr(args, "public_defaults_record", None) else {}),
        "npc_gallery": "asset-free" if args.dry_run else
            "omitted (--miniwind-scope exterior: quick playtest, no NPC gallery)" if exterior else
            "omitted (--miniwind PARTIAL-AREA test)" if miniwind and not getattr(args, "npc_gallery_method", None) else
            ("disabled by --no-npc-gallery" if args.no_npc_gallery else "enabled" if __import__("gallery_v2").method(args)
             == "baked" else "enabled: NPC Gallery v2.0 (the actors the build made; nothing baked)"),
        "recipe": "asset-free-test-compile-v1" if args.dry_run else f"miniwind-{mw_town}-exterior-chim-v1" if exterior
            else f"miniwind-{mw_town}-chim-v1" if miniwind
            else "seyda-neen-prison-v1" if args.stage == "aga" else "seyda-neen-terrain-v1",
        "excluded_content": __import__('build_exclusions').record(getattr(args, 'exclude_groups', None) or []),
        "direct_start": ({**args.direct_start.record(), 'summary': __import__('direct_start').summary(args.direct_start)}
                         if getattr(args, 'direct_start', None) is not None else None),
        "quick_character": getattr(args, 'quick_character_record', None),
        "skip_census": getattr(args, 'skip_census_record', None),
        "world_bounds": getattr(args, 'world_bounds_record', None),
        "chim_crossing": getattr(args, 'chim_crossing_record', None),
        "player_view": getattr(args, 'player_view_record', None),
        "miniwind_preset": getattr(args, 'miniwind_preset_record', None),
        # Where the player starts and why (start_record; the image step checks it on the final payload).
        "start": getattr(args, 'start_record', None),
        "reference_closure": ({'groups': getattr(args, 'unreferenced_groups', []),
                               'cells': getattr(args, 'closure_cells', None)}
                              if 'unreferenced' in (getattr(args, 'exclude_groups', None) or []) else None),
        "npc_anim": getattr(args, "npc_anim", "idle"),
        "npc_anim_type": int(getattr(args, "npc_anim_type", 2) or 2),
        "npc_models": getattr(args, "npc_models", "whole"),
        "stage": args.stage, "hands": args.hands if args.stage == "aga" else None,
        "python": sys.version, "data_files": str(args.data_files), "tools": tools,
        "version_comparison": getattr(args, "version_report", []),
        "hidden_surface_cull": {"enabled": getattr(args, "hidden_surface_cull", "true") == "true",
                                "stage": "final serialized static exterior surfaces",
                                "scope": "certified hidden surfaces; not all-interior acceptance"},
        "exterior_sky": {"local_skybox": getattr(args, "local_skybox", "false") == "true",
                         "shared_sky_source": str(args.shared_sky_source.resolve()) if getattr(args, "shared_sky_source", None) else None,
                         "stage": "final serialized exterior sky before hidden surfaces and compaction",
                         "unknown_maps": "preserved and recorded"},
        "mesh_reduction": {"texinfo_snap_texels": getattr(args, "texinfo_snap", None),
                           "scenery_reduce_error": getattr(args, "scenery_reduce", None),
                           "scenery_reduce_texels": getattr(args, "scenery_reduce_texels", None),
                           "default": "both off; see docs/MESH_TIPS_AND_TRICKS.md"},
        "compiler_jobs": resolve_jobs(args.jobs),
        "jobs_requested": getattr(args, "jobs_requested", args.jobs),
        "vis_mode": getattr(args, "vis_mode", "fast"),
        "amiga_libs": str(args.amiga_libs) if getattr(args, "amiga_libs", None) else None,
        "seyda_recorded": str(args.seyda_recorded) if getattr(args, "seyda_recorded", None) else None,
        "seyda_recorded_not_recommended": getattr(args, "seyda_recorded", None) is not None,
        # Retired flags used by this build (tools/retired_flags.py): [] for a default build.
        "retired_flags_used": getattr(args, "retired_flags_record", None) or [],
        "extra_towns": town_selection(args)['towns'],
        "extra_town_selection": town_selection(args),
        "serial_stages": args.serial_stages,
        'world_flora': {'requested': world_flora_status(args)[0],
                        'status': world_flora_status(args)[1],
                        'policy_sha256': sha256(ROOT / 'config/world-flora.json') if world_flora_status(args)[0] else None},
        'hand_catalog': {'requested': hand_catalog_status(args)[0], 'status': hand_catalog_status(args)[1]},
        'harvest': {'requested': harvest_status(args)[0], 'status': harvest_status(args)[1]},
        "font_options": getattr(args, "font_options", None) or resolve_font_options(args),
        # The game heap (--heap-mb / build config heap_mb), with its warning when above the safe size.
        "heap": getattr(args, "heap_options", None) or resolve_heap(args),
        # How the engine sends positions and the bound the builder's checks follow (tools/coord_range.py).
        "coord_range": getattr(args, "coord_range_record", None) or resolve_coord_range(args),
        # The serial debug link: compiled in (the default) or left out (the minimal engine; docs/EXPERIMENTAL-SERIAL.md).
        "serial_link": getattr(args, "serial_link_record", None) or resolve_serial_link(args),
        # The engine profile (c = the C paths at -O1; upstream = the upstream AmiQuake assembly and -O2).
        "engine_profile": getattr(args, "engine_profile_record", None) or engine_profile_record(args),
        # The exterior world pipeline (legacy region maps or the CHIM world) and, for CHIM,
        # its own version and the world format it writes.
        "builder": builder["builder"], "chim_version": builder["chim_version"],
        "world_format": builder["world_format"], "builder_options": builder,
        "input_check": getattr(args, "input_report", None),
        "npc_root_rule": getattr(args, "npc_root_rule", "legacy"),
        "actor_search": getattr(args, "actor_search", "wide"),
        "interior_creatures": getattr(args, "interior_creatures", "listed"),
        "room_levelled_creatures": getattr(args, "room_levelled_creatures", "table"),
        "room_placed_creatures": getattr(args, "room_placed_creatures", "table"),
        "start_disabled": getattr(args, "start_disabled", None) or "placed",
        # The seam checks' modes and the outer-hull baseline (tools/actor_hull_check.py, SEAM-STOP-MODE-FLAG-62).
        "seam_checks": __import__('actor_hull_check').record(args),
        "tool_sha256": {name: sha256(path) for name, path in tools.items()},
        "input_sha256": {} if args.dry_run else input_hashes(args),
        "known_inputs": known_inputs_record(args),
        "source_sha256": hashes(ROOT, lambda path:
            (path.suffix in (".py", ".c", ".h", ".patch", ".qc", ".asm", ".sh", ".cfg")
             or path.name in ("Makefile", "VERSION", "CHIM_VERSION", "pyproject.toml"))
            and path.relative_to(ROOT).parts[0] != "out"
            and "__pycache__" not in path.parts),
    }


def input_lock(args):
    """The build's one input lock: amiwind-inputs.lock in the workspace (private)."""
    lock = getattr(args, '_input_lock', None)
    if lock is None:
        import known_inputs
        workspace = ensure_external(args.workspace, "build workspace")
        lock = known_inputs.InputLock(None if getattr(args, 'plan', False) else workspace / known_inputs.LOCK_NAME,
                                      getattr(args, 'check_hashes', 'core'))
        args._input_lock = lock
        if lock.mode == 'off':
            print('[WARNING] --check-hashes off: input files are NOT verified against known versions or the reference.', flush=True)
    return lock


def check_known_game_data(args, data):
    """Known-inputs verdicts of the masters and archives, at the start of the build."""
    import known_inputs
    report = known_inputs.check_game_data(data, input_lock(args), getattr(args, 'game_data_policy', 'warn'),
                                          input_report=getattr(args, 'input_report', None))
    for text in known_inputs.report_lines(report):
        print(text, flush=True)
    if report['warnings']:
        print(f"[warning] {len(report['warnings'])} game data file(s) not known (listed above); "
              'they are used (--game-data-policy warn). See docs/KNOWN_INPUTS.md', flush=True)
    args.known_game_data = report
    # Tribunal and Bloodmoon, plainly: found or not, used now, waiting (tools/expansions_report.py; report only).
    # --dlc / --no-dlc (DLC-BUILD-LATER) choose the layers; the default is both expansions (CHIM-SOL-FLORA-PATH-65).
    selected = expansion_selection(args)   # a contradictory choice stops the build here, before any stage
    # every selected layer's master and archive present and known, in the first seconds (fail fast)
    check_selected_layers(report, selected)
    import build_cache
    args.expansion_layers = {'requested': 'none' if selected == [] else (getattr(args, 'dlc', None) or 'default'),
                             'selected': list(selected), 'masters': build_cache.master_list(selected),
                             'layers': []}
    # the stages get it as build_cache.MASTERS_ENV when the build runs (main, beside the AMIWIND_RUN_* names)
    print('Masters in load order: ' + ','.join(args.expansion_layers['masters']), flush=True)
    try:
        import expansions_report
        args.expansions_record = expansions_report.report(report, no_dlc=selected == [], selected=selected)
        args.expansion_layers['layers'] = args.expansions_record.get('layers', [])
        print('Expansion layers: %s (requested: %s)' % (', '.join(args.expansion_layers['layers']) or 'none',
                                                        args.expansion_layers['requested']), flush=True)
        for text in expansions_report.lines(args.expansions_record):
            print(text, flush=True)
    except Exception as exc:  # the report never stops a build
        print('[warning] expansions report not made: %s' % exc, flush=True)
        args.expansions_record = None
    return report


DLC_CHOICES = {'tribunal': ['Tribunal'], 'bloodmoon': ['Bloodmoon'], 'both': ['Tribunal', 'Bloodmoon'], 'none': []}


DEFAULT_DLC = 'both'   # both expansions are built by default (CHIM-SOL-FLORA-PATH-65); --no-dlc / --dlc none turn them off
LAYER_FILES = {'Tribunal': ('Tribunal.esm', 'Tribunal.bsa'), 'Bloodmoon': ('Bloodmoon.esm', 'Bloodmoon.bsa')}
LAYER_FIX = 'put the expansion files in the data folder, or build without them: --no-dlc'


def check_selected_layers(report, selected):
    """Stop the build (ValueError, one plain line per file) when a SELECTED layer's master or archive is missing from
    the data folder or its SHA-256 is not the known value (config/known-inputs.json, the known-inputs check's verdicts
    in REPORT). --check-hashes off: an unchecked file is used with a warning. Nothing is checked for []."""
    records = {str(r.get('name', '')).casefold(): r for r in (report or {}).get('files') or ()}
    problems = []
    for layer in selected or ():
        for name in LAYER_FILES[layer]:
            record = records.get(name.casefold())
            if record is None:
                problems.append('%s is missing from the data folder (expected the known %s file); fix: %s'
                                % (name, layer, LAYER_FIX))
            elif record.get('verdict') == 'unchecked':
                print('[warning] %s not checked (--check-hashes off): used without verification' % name, flush=True)
            elif record.get('verdict') != 'known':
                problems.append('%s has SHA-256 %s, expected a known %s file (config/known-inputs.json); fix: %s'
                                % (name, record.get('sha256') or 'unreadable', layer, LAYER_FIX))
    if problems:
        raise ValueError('Expansion files: ' + '\n  - '.join(problems))


def expansion_selection(args):
    """The expansions --dlc / --no-dlc / --no-dlcs ask for: a list of names in load order, [] for none. Unset = both
    (DEFAULT_DLC). --no-dlc with --dlc naming an expansion is refused (ValueError)."""
    dlc = getattr(args, 'dlc', None)
    if getattr(args, 'dlc_off', False) or getattr(args, 'no_dlc', False):
        if dlc not in (None, 'none'):
            raise ValueError('--no-dlc and --dlc %s contradict each other: give one of them' % dlc)
        return []
    if dlc is None:
        dlc = DEFAULT_DLC
    if dlc not in DLC_CHOICES:
        raise ValueError('--dlc must be one of %s' % ', '.join(DLC_CHOICES))
    return list(DLC_CHOICES[dlc])


def input_hashes(args):
    """SHA-256 of every game input, from the build's input lock (one hashing path)."""
    lock = input_lock(args)
    paths = [path for path in sorted(args.data_files.rglob("*"))
             if path.is_file() and is_game_input(path.relative_to(args.data_files))]
    lock.prepare(paths)
    return {str(path.relative_to(args.data_files)): lock.sha256(path) for path in paths}


def check_known_kickstart(args):
    """Verdict of --kickstart-file (informational: the launcher checks the ROM too)."""
    rom = getattr(args, 'kickstart_file', None)
    if not rom or not Path(rom).is_file():
        return None
    import known_inputs
    lock = input_lock(args)
    lock.prepare([rom], core=True)
    record = known_inputs.classify('kickstart-rom', Path(rom).name, rom, lock.sha256(rom), lock.table)
    lock.note_verdict(rom, record)
    print('Kickstart ROM: ' + known_inputs.line(record), flush=True)
    return record


def known_inputs_record(args):
    """The known-inputs block of the build receipt and summary."""
    if getattr(args, '_input_lock', None) is None and not getattr(args, 'kickstart_file', None):
        return None
    kickstart = check_known_kickstart(args)
    lock = input_lock(args)
    return {'check_hashes': lock.summary(), 'game_data': getattr(args, 'known_game_data', None),
            'amiga_libs': getattr(args, 'known_amiga_libs', None), 'kickstart': kickstart}


def estimate_world(args):
    """--estimate-world: the builder's whole-world estimate (tools/world_estimate.py)."""
    import world_estimate
    raw = game_input(args.data_files, sys.stdin.isatty())
    if raw is None:
        raise ValueError("Supply --data-files with your Morrowind installation root")
    if args.estimate_sample and not args.quake_tools:
        raise ValueError('--estimate-sample needs --quake-tools (ericw-tools directory with qbsp, vis, light)')
    options = ['estimate', '--data-files', str(installed_game_path(raw)), '--out', str(args.estimate_world)]
    if args.jobs:
        options += ['--jobs', str(resolve_jobs(args.jobs))]
    if args.estimate_sample:
        options += ['--sample-convert', str(args.estimate_sample), '--quake-tools', str(args.quake_tools)]
        if args.sdk:
            options += ['--sdk', str(args.sdk)]
    return world_estimate.main(options)


def miniwind_mode(scope=None, town=None, debug=False):
    """The build summary's mode line of a MiniWind build."""
    import miniwind
    scope = scope or miniwind.DEFAULT_SCOPE
    tag = miniwind.label(scope)
    return (miniwind.NAME + ' (' + ('DEBUG ONLY, not a playtest; ' if debug else '')
            + miniwind.partial_area(scope, town or miniwind.TOWN) + (', ' + tag if tag else '') + ')')


def interior_start_cell(args):
    """The cell ID of a MiniWind interior scope's start (--direct-to-game-map interior:<cell>); ValueError when the
    start is not an interior (MINIWIND-NO-INTERIOR-SCOPE-42)."""
    import direct_start
    text = getattr(args, 'direct_to_game_map', None)
    start = direct_start.parse(text) if text else None
    if start is None or start.kind != 'interior':
        raise ValueError('--miniwind-scope interior builds one room: give its start, --direct-to-game-map '
                         '"interior:<cell id>" (e.g. "interior:Vivec, Palace of Vivec")')
    return start.cell


def configure_area_closure(args):
    """The cells an area build's reference closure covers (--exclude-unreferenced): a MiniWind
    build's Balmora (its exterior grid and, in the full scope, its rooms). Sets args.closure_cells."""
    args.closure_cells = None
    if 'unreferenced' not in (getattr(args, 'exclude_groups', None) or []):
        return None
    from content_closure import area_cells
    cells = area_cells(getattr(args, 'miniwind_town', None) or 'balmora')
    if getattr(args, 'miniwind_scope', None) == 'exterior':
        cells = [cell for cell in cells if cell.startswith('cell:')]
    elif getattr(args, 'miniwind_scope', None) == 'interior':
        # the start room and the town's exterior grid (the frame the room's doors lead to)
        cells = [cell for cell in cells if cell.startswith('cell:')] + ['interior:' + interior_start_cell(args)]
    args.closure_cells = cells
    return cells


def configure_direct_start(args):
    """--direct-to-game-map / --quick-character (tools/direct_start.py), checked before any work:
    -devN only, a real AGA image, the start point in the build. Sets args.direct_start,
    args.quick_character_record and, for an area build's reference closure, args.closure_cells."""
    import direct_start
    from project_version import require_private_test_version
    used = [flag for flag, value in ((direct_start.OPTION, getattr(args, 'direct_to_game_map', None)),
                                     (direct_start.CHARACTER_OPTION, getattr(args, 'quick_character', None)))
            if value is not None]
    args.direct_start = None
    args.quick_character_record = direct_start.parse_character(None)
    if used:
        require_private_test_version(VERSION, used)
        if args.stage != 'aga' or args.dry_run:
            raise ValueError(' and '.join(used) + ' need a real AGA image build')
        if getattr(args, 'quick_character', None) is not None:
            if getattr(args, 'direct_to_game_map', None) is None and not args.miniwind:
                raise ValueError(direct_start.CHARACTER_OPTION + ' needs ' + direct_start.OPTION + ' or a MiniWind build')
            args.quick_character_record = direct_start.parse_character(args.quick_character)
    if getattr(args, 'direct_to_game_map', None) is not None:
        start = direct_start.parse(args.direct_to_game_map)
        if args.miniwind:
            # the MiniWind build's one town (--miniwind-town, set by configure_miniwind; default Balmora)
            towns, world = [getattr(args, 'miniwind_town', None) or 'balmora'], False
        else:
            towns, world = ['seyda', 'balmora', *town_selection(args)['towns']], True
        scope = direct_start.build_scope(towns, world, 'interiors' in (getattr(args, 'exclude_groups', None) or []),
                                         args.miniwind_scope if args.miniwind else None)
        args.direct_start = direct_start.check(start, scope)
        if args.stage == 'aga' and not args.dry_run:
            # a town-table room of a CHIM-native town is made by no stage yet: fail here, not in the image step
            from chim_rooms import has_rooms
            direct_start.require_built_interior(args.direct_start, [
                town for town in chim_native_towns(args) if town != 'balmora' and not has_rooms(town)])
        if args.miniwind and getattr(args, 'miniwind_description', None) is None:
            # The startup screen's "Scene:" line names the start point unless a description is given.
            import miniwind
            args.miniwind_description = miniwind.check_description(start.describe())
        print('Direct start: ' + direct_start.summary(start), flush=True)
    if getattr(args, 'miniwind', False) and getattr(args, 'direct_start', None) is None:
        print("Start: the MiniWind town's arrival point (%s)" % (getattr(args, 'miniwind_town', None) or 'balmora'),
              flush=True)
    if args.direct_start is not None and 'unreferenced' in (getattr(args, 'exclude_groups', None) or []):
        # A direct start's closure covers the start area, room or cell.
        args.closure_cells = direct_start.closure_cells(args.direct_start)
    args.start_record = start_record(args)
    return args.direct_start


def start_record(args):
    """Where the player starts, and why (receipts; maintainer order 2026-10-11: a partial-area build starts inside what
    it holds). An explicit start was checked against the build's content above; without one, a MiniWind build
    starts at its town's arrival point and a full build with the new game."""
    recipe = (getattr(args, 'build_recipe_record', None) or {}).get('name')
    if getattr(args, 'direct_start', None) is not None:
        start = args.direct_start
        return {'start': start.text, 'kind': start.kind, 'town': getattr(start, 'town', None),
                'source': 'explicit (%s%s), checked against the built content' % (
                    __import__('direct_start').OPTION, ' or recipe ' + recipe if recipe else '')}
    if getattr(args, 'miniwind', False):
        town = getattr(args, 'miniwind_town', None) or 'balmora'
        return {'start': town, 'kind': 'area', 'town': town,
                'source': "derived: the MiniWind town's own arrival point (%s town)"
                          % getattr(args, 'miniwind_town_source', 'default')}
    return {'start': 'new game', 'kind': 'new-game', 'town': 'seyda',
            'source': 'default: the new game (Imperial Prison Ship, then Seyda Neen)'}


def configure_skip_census(args):
    """--skip-census / --no-skip-census, resolved before any work: default on for MiniWind and other
    direct-start builds without --quick-character, off otherwise; on for a normal build is -devN only.
    Sets args.skip_census_record ({'on', 'source'}) for the image step and the receipt."""
    quick = bool(getattr(args, 'miniwind', False)) or getattr(args, 'direct_start', None) is not None
    explicit = getattr(args, 'skip_census', None)
    if explicit is None:
        on = quick and getattr(args, 'quick_character', None) is None
        source = ('default: quick test build' if on else
                  'default: --quick-character gives the character' if quick else 'default: normal build')
    else:
        on, source = bool(explicit), '--skip-census' if explicit else '--no-skip-census'
    if on and not quick:
        from project_version import require_private_test_version
        require_private_test_version(VERSION, ['--skip-census'])
        if args.stage != 'aga' or args.dry_run:
            raise ValueError('--skip-census needs a real AGA image build')
    args.skip_census_record = {'on': on, 'source': source}
    if on:
        print('Quick character screen: New Game skips the ship and the census (%s)' % source, flush=True)
    return args.skip_census_record


def configure_miniwind(args):
    """--miniwind: the AmiWind "MiniWind" Playtester Build (tools/miniwind.py).

    A private -devN test only (refused for release candidates and finals, as
    the private-test waivers are); an AGA image build with the CHIM builder and
    Balmora as its only CHIM area. Options that contradict a Balmora-only
    build stop here, before any work."""
    import miniwind
    from project_version import require_private_test_version
    if not args.miniwind:
        raise ValueError(miniwind.DESCRIPTION_OPTION + '/' + miniwind.SCOPE_OPTION + '/' + miniwind.TOWN_OPTION
                         + '/' + miniwind.DEBUG_OPTION + ' require ' + miniwind.OPTION)
    # The player starts in what the build holds (maintainer order 2026-10-11): without --miniwind-town, an explicit start
    # inside a town (an area, a room or a cell of it) picks that town, so the build holds its start point.
    args.miniwind_town_source = '--miniwind-town' if getattr(args, 'miniwind_town', None) else 'default'
    if getattr(args, 'miniwind_town', None) is None and getattr(args, 'direct_to_game_map', None) is not None:
        import direct_start
        held = direct_start.start_town(direct_start.parse(args.direct_to_game_map))
        if held is not None and held not in miniwind.NOT_TOWNS and held != miniwind.TOWN:
            args.miniwind_town = held
            args.miniwind_town_source = 'derived from the start ' + args.direct_to_game_map
            print('MiniWind town: %s (derived from the start %s)' % (held, args.direct_to_game_map), flush=True)
    town = miniwind.check_town(getattr(args, 'miniwind_town', None) or miniwind.TOWN)
    debug = bool(getattr(args, 'miniwind_debug', False))
    scope = getattr(args, 'miniwind_scope', None)
    scope = miniwind.check_scope(miniwind.DEFAULT_SCOPE if scope is None else scope)
    require_private_test_version(VERSION, [miniwind.OPTION])
    if args.stage != 'aga' or args.dry_run or args.recover_image_from or args.estimate_world:
        raise ValueError('--miniwind is a real AGA image build (not --stage terrain, --dry-run, '
                         '--recover-image-from or --estimate-world)')
    if getattr(args, 'seyda_recorded', None) is not None:
        raise ValueError('--miniwind builds no Seyda Neen; drop --seyda-recorded')
    if getattr(args, 'builder', None) == 'legacy':
        raise ValueError('--miniwind is a pure CHIM build; drop --builder legacy')
    areas = list(dict.fromkeys(getattr(args, 'chim_areas', None) or []))
    if areas and areas != [town]:
        raise ValueError('--miniwind holds %s only; drop --chim-area %s' % (
            town, ', '.join(a for a in areas if a != town)))
    args.builder, args.chim_areas = 'chim', [town]
    args.miniwind_scope, args.miniwind_town, args.miniwind_debug = scope, town, debug
    if scope == 'interior':
        interior_start_cell(args)  # the one room it builds, before any work
    if getattr(args, 'chim_draw_distance', None) is not None:
        # a stated closer view: debugging only, never in a playtest
        if not debug:
            raise ValueError('--chim-draw-distance is DEBUG ONLY: add ' + miniwind.DEBUG_OPTION)
        if not 128 <= args.chim_draw_distance <= 540:
            raise ValueError('--chim-draw-distance must be 128..540 (a closer view than the default 540)')
    if miniwind.label(scope):
        # The exterior scope implies --no-npc-gallery (every MiniWind plan leaves the gallery out).
        args.no_npc_gallery = True
    args.miniwind_description = miniwind.check_description(args.miniwind_description)
    print('Build type: ' + miniwind.NAME + ' | ' + ('DEBUG ONLY, not a playtest | ' if debug else '')
          + miniwind.partial_area(scope, town), flush=True)
    print('MiniWind scope: ' + scope + (' (' + miniwind.label(scope) + ')' if miniwind.label(scope) else ''),
          flush=True)
    if args.miniwind_description:
        print('Startup screen: ' + miniwind.SCENE_PREFIX + args.miniwind_description, flush=True)


def check_payload(argv):
    """--check-payload RUN: the image step's payload preflight alone (read only) on RUN's staged payload,
    with the image command recorded in RUN/build-state.json (tools/payload_preflight.py)."""
    if len(argv) != 1:
        print('Usage: build.py --check-payload RUN', file=sys.stderr)
        return 2
    run = Path(argv[0])
    state = json.loads((run / 'build-state.json').read_text(encoding='utf-8'))
    step = next((s for s in state.get('steps', []) if s.get('name') == 'image'), None)
    command = step and step.get('command') or []
    script = next((i for i, part in enumerate(command) if Path(part).name == 'build_aga.py'), None)
    if script is None or command[script + 1:script + 2] != ['image']:
        print('No image step command in ' + str(run / 'build-state.json'), file=sys.stderr)
        return 2
    return subprocess.call([sys.executable, str(Path(__file__).resolve().parent / 'build_aga.py'),
                            *command[script + 1:], '--payload-preflight-only'])


def recipe_metadata(args):
    """The recipe record of this build (tools/build_recipe.py): the recipe it was given (name, file SHA-256,
    checked_with, overrides, inputs) or null, the SHA-256 of its effective options and inputs, and this builder."""
    import build_recipe
    import run_name
    from chim import CHIM_VERSION
    cached = getattr(args, 'build_recipe_metadata', None)
    if cached is not None:
        return cached
    record = getattr(args, 'build_recipe_record', None)
    options = getattr(args, 'build_recipe_effective', None) or build_recipe.effective_options(parser, args)
    try:
        inputs = build_recipe.effective_inputs(parser, options, (record or {}).get('inputs'), base=Path.cwd())
        effective = build_recipe.effective_sha256(options, inputs)
    except (OSError, ValueError):
        inputs, effective = None, None
    commit = ((getattr(args, 'run_name_record', None) or {}).get('commit')
              or run_name.source_commit(ROOT, getattr(args, 'source_commit', None))[0])
    args.build_recipe_metadata = {
        'recipe': record, 'effective_sha256': effective, 'inputs': inputs,
        'save_recipe': Path(args.save_recipe).as_posix() if getattr(args, 'save_recipe', None) else None,
        'builder': {'amiwind_version': VERSION, 'chim_version': CHIM_VERSION, 'builder_commit': commit}}
    return args.build_recipe_metadata


def save_recipe(args, result):
    """--save-recipe FILE: the exact recipe of this build, unverified (the master builder checks it in after a
    passed build). Never fails the build: a problem is one loud warning."""
    target = getattr(args, 'save_recipe', None)
    if target is None or getattr(args, 'build_recipe_saved', None):
        return None
    import build_recipe
    try:
        meta = recipe_metadata(args)
        record = meta['recipe'] or {}
        purpose = (getattr(args, 'run_name_record', None) or {}).get('purpose') or 'build'
        name = record.get('name') or (re.sub(r'[^a-z0-9]+', '-', purpose.lower()).strip('-') or 'build')
        description = ('The options of build %s' % args.name if getattr(args, 'name', None) else
                       'The options of one build') + (' (recipe %s)' % record['name'] if record.get('name') else '')
        builder = meta['builder']
        document = build_recipe.effective_document(
            parser, args.build_recipe_effective, builder['amiwind_version'], builder['chim_version'],
            builder['builder_commit'], name, description, run=getattr(args, 'name', None), result=result,
            recipe_inputs=record.get('inputs'), base=Path.cwd(), inputs=meta['inputs'])
        digest = build_recipe.write(target, document)
    except (OSError, ValueError) as exc:
        print('WARNING: --save-recipe ' + str(target) + ': not written: ' + str(exc), flush=True)
        return None
    args.build_recipe_saved = str(target)
    print('Recipe saved: %s (SHA-256 %s; unverified: checked_with is filled in by the master builder after a '
          'passed build)' % (target, digest), flush=True)
    return digest


def run_name_lenient(args):
    """The naming rule refuses only our own image builds (--developer-mode); a dry run, CI and public users
    following the docs get the loud warning instead (CI-NEW-BUILDER-RULES-35: CI's --dry-run --name ci)."""
    return bool(getattr(args, "any_run_name", False) or getattr(args, "dry_run", False)
                or not getattr(args, "developer_mode", False))


def resolve_log_level(args):
    """{'level', 'selected_by'}: --quiet / --log-level, else AMIWIND_LOG_LEVEL, else normal."""
    if getattr(args, 'quiet', False):
        if getattr(args, 'log_level', None) not in (None, 'quiet'):
            raise SystemExit('Error: --quiet and --log-level %s contradict each other' % args.log_level)
        return {'level': 'quiet', 'selected_by': '--quiet'}
    if getattr(args, 'log_level', None):
        return {'level': args.log_level, 'selected_by': '--log-level'}
    value = os.environ.get('AMIWIND_LOG_LEVEL', '').strip().lower()
    if value in ('quiet', 'normal', 'verbose'):
        return {'level': value, 'selected_by': 'AMIWIND_LOG_LEVEL'}
    return {'level': 'normal', 'selected_by': 'default'}


def release_readiness_step(args):
    """The release readiness block (tools/release_readiness.py), printed before any stage; None outside AGA
    builds. A real full AGA build (not --plan, --check, --dry-run or a MiniWind area test) refuses an item
    without a registered tracker ID."""
    if args.stage != 'aga':
        return None
    import project_version
    import release_readiness
    preview = bool(args.plan or args.check or args.dry_run)
    area = bool(getattr(args, 'miniwind', False))
    note = ('MiniWind area test build: never a release; tracker IDs listed, not required' if area else
            'preview (--plan/--check/--dry-run): tracker IDs listed, required when the build runs' if preview
            else None)
    record = release_readiness.check(args, project_version.private_test_options, not (preview or area), note)
    print('\n'.join(release_readiness.lines(record)), flush=True)
    problem = release_readiness.refusal(record)
    if problem:
        raise ValueError(problem)
    return record


def completeness_plan_step(args):
    """The completeness of the plan (tools/release_completeness.py, RELEASE-GATE-COMPLETENESS-LOST-67): which cells,
    rooms and load doors of the selected masters this build will not contain, by name, printed before the first stage
    of a full AGA build. A report only, never a stop (the release preflight and the release guard refuse an rc or final
    on the same check); a failure to count is printed and the build goes on. None for other builds."""
    if args.stage != 'aga' or getattr(args, 'miniwind', False) or args.dry_run:
        return None
    try:
        import release_completeness
        from chim.regions import decode_cells
        masters = (getattr(args, 'expansion_layers', None) or {}).get('masters') or ('Morrowind.esm',)
        base = decode_cells(getattr(args, 'chim_regions_cells', None) or '') or None
        module = decode_cells(getattr(args, 'bloodmoon_solstheim_cells', None) or '') or None
        # the CHIM towns this build makes: the region cells leave out the cells inside a town's frame ("dropped, inside
        # a town frame"), which the town holds (COMPLETENESS-PLAN-TOWN-CELLS-MISSING-68: without them the line counted
        # Balmora's, Seyda Neen's and Vivec's 61 cells and their 556 doors missing). The exterior checklist's towns,
        # the same cores as the run's exterior-checklist.json
        towns = (getattr(args, 'exterior_checklist', None) or {}).get('towns')
        if towns is None:
            import exterior_plan
            towns = exterior_plan.town_cores(chim_native_towns(args, getattr(args, 'builder_options', None)))
        result = release_completeness.build_start(ROOT, args.data_files, masters, base, module, VERSION,
                                                  town_cores=[t['core'] for t in towns])
    except Exception as exc:  # noqa: BLE001 (a report: it never stops a build)
        print('Completeness of the plan: not counted (%s: %s)' % (type(exc).__name__, exc), flush=True)
        return {'line': 'not counted', 'error': str(exc)}
    print('Completeness of the plan (report; an rc or final is refused on it): ' + result['line'], flush=True)
    return {'line': result['line'], 'missing': result['missing'], 'problems': result['problems'][:200]}


def export_option_environment(args, announce=True):
    """Export the build options the stage code reads from the environment (AMIWIND_*), from parsed ARGS.

    With export_converter_environment, the one place a build's stage environment is set: the build (main) and the
    standalone reuse plan (plan_stage_environment, build.py --reuse-plan) both call it, so the plan keys every stage
    as the build does (BUILD-REUSE-PLAN-ENV-36). ANNOUNCE: print the option lines (not in a host plan, which prints
    JSON only, nor in the reuse plan)."""
    # The shipped NPC bake settings, unless set (BUILD-INTRO-SEAM-STOP-CHARGEN-CLASS-64): here, so the build and the
    # reuse plan set them alike and the read-only commands (status, profile, --layout-selftest ...) leave them alone.
    apply_shipped_bake_defaults()
    # --mesh-seam-stop and --actor-hull-stop, when given, over both (SEAM-STOP-MODE-FLAG-62: the options, not the
    # launchers' environment, set the seam checks' modes; tools/actor_hull_check.py export).
    import actor_hull_check
    actor_hull_check.export(args)
    log_level = getattr(args, 'log_level_record', None) or resolve_log_level(args)
    os.environ['AMIWIND_LOG_LEVEL'] = log_level['level']
    # NPC root-node rule: stage code names AMIWIND_NPC_ROOT_RULE, so it is part of every NPC stage's key.
    os.environ['AMIWIND_NPC_ROOT_RULE'] = args.npc_root_rule
    # Actor support search (tools/actor_grounding.py reads AMIWIND_ACTOR_SEARCH; part of the actor stages' keys).
    os.environ['AMIWIND_ACTOR_SEARCH'] = getattr(args, 'actor_search', 'wide')
    # Interior creatures in the resident stage (tools/creature_residents.py reads AMIWIND_INTERIOR_CREATURES;
    # part of the resident stages' keys; INTERIOR-CREATURES-MISSING-41).
    os.environ['AMIWIND_INTERIOR_CREATURES'] = getattr(args, 'interior_creatures', 'listed')
    if os.environ['AMIWIND_INTERIOR_CREATURES'] == 'all' and announce:
        print('Interior creatures: all (experimental: every classified creature; docs/BUILDER.md)', flush=True)
    # The rooms' levelled creatures (tools/room_levelled.py reads AMIWIND_ROOM_LEVELLED; part of the room stages'
    # keys; TOMB-NO-CREATURES-60). Default table: the variable is removed, so a default build's environment is as
    # before; off writes no aw_levelled entity (the room maps before v0.0.61).
    if getattr(args, 'room_levelled_creatures', 'table') == 'table':
        os.environ.pop('AMIWIND_ROOM_LEVELLED', None)
    else:
        os.environ['AMIWIND_ROOM_LEVELLED'] = args.room_levelled_creatures
        if announce:
            print('Room levelled creatures: %s (no aw_levelled entity in the room maps; TOMB-NO-CREATURES-60)'
                  % args.room_levelled_creatures, flush=True)
    # The creatures placed in rooms (tools/room_levelled.py and chim.actors.room_placed_creatures read
    # AMIWIND_ROOM_PLACED; part of the room stages', the actor library's and the image step's keys;
    # TOMB-NO-CREATURES-61). Default table: the variable is removed; off: no placed list in the actor table, no model
    # in the actor library and no entity in the room maps (the rooms before v0.0.62).
    if getattr(args, 'room_placed_creatures', 'table') == 'table':
        os.environ.pop('AMIWIND_ROOM_PLACED', None)
    else:
        os.environ['AMIWIND_ROOM_PLACED'] = args.room_placed_creatures
        if announce:
            print('Room placed creatures: %s (only the listed room creatures; TOMB-NO-CREATURES-61)'
                  % args.room_placed_creatures, flush=True)
    # Actors the original's start scripts disable at a new game (tools/start_disabled.py reads
    # AMIWIND_START_DISABLED; part of the resident stages' keys; NPC-STORY-DISABLED-AT-START-42).
    # Default placed: the variable is removed, so a default build's environment is as before.
    from start_disabled import export_mode as export_start_disabled
    if export_start_disabled(getattr(args, 'start_disabled', None) or 'placed') == 'original' and announce:
        print('Start-disabled actors: original (off by default, A/B: the actors the start script disables are '
              'left out; nothing enables them during play yet)', flush=True)
    # Where the scene stages read Seyda Neen's entities (tools/seyda_entities.py reads AMIWIND_SEYDA_ENTITIES; part
    # of the scene stages' keys; BUILD-SEYDA-ENTITY-BUS-48). Default list: the variable is removed.
    from seyda_entities import export_mode as export_seyda_entities
    if export_seyda_entities(getattr(args, 'seyda_entities', None) or 'list') == 'bsp' and announce:
        print('Seyda Neen entities: bsp (the legacy read path: the seyda.bsp carrier\'s entity lump)', flush=True)
    # Resident animation kit profile (tools/npc_anim.py reads AMIWIND_NPC_ANIM; part of the stage cache identity).
    if getattr(args, 'npc_anim', 'idle') != 'idle':
        os.environ['AMIWIND_NPC_ANIM'] = args.npc_anim
        if announce:
            print(f'NPC animation kit: {args.npc_anim} (docs/ANIMATION.md)', flush=True)
    else:
        os.environ.pop('AMIWIND_NPC_ANIM', None)
    # Actor animation type (npc_anim.py reads AMIWIND_NPC_ANIM_TYPE; in the resident keys). Default 2: removed.
    if int(getattr(args, 'npc_anim_type', 2) or 2) == 1:
        os.environ['AMIWIND_NPC_ANIM_TYPE'] = '1'
        if announce:
            print('NPC animation type: 1 (the baked kit)', flush=True)
    else:
        os.environ.pop('AMIWIND_NPC_ANIM_TYPE', None)
    # The body's method (tools/npc_body_recipes.py reads AMIWIND_NPC_BODY_METHOD in the image step; NPC-PARTS-RUNTIME-59):
    # the default (2 since v0.0.72-dev2) removed; a method not built (3, 4) is refused here with its reason, before any
    # stage
    import npc_body_recipes
    body_method = npc_body_recipes.method(getattr(args, 'npc_body_method', npc_body_recipes.DEFAULT_METHOD) or
                                          npc_body_recipes.DEFAULT_METHOD)
    if body_method != npc_body_recipes.DEFAULT_METHOD:
        os.environ[npc_body_recipes.METHOD_ENV] = str(body_method)
        if announce:
            print('NPC body method: %d (%s)' % (body_method, npc_body_recipes.METHODS[body_method]), flush=True)
    else:
        os.environ.pop(npc_body_recipes.METHOD_ENV, None)
    # Converter workers read these from the environment (off unless given).
    from scenery_reduce import apply_options as apply_scenery_reduce_options
    apply_scenery_reduce_options(args)
    # Item cost history for longest-first pools (tools/build_costs.py): scheduling only.
    from build_costs import ENV as COST_HISTORY_ENV
    os.environ.setdefault(COST_HISTORY_ENV, str(Path(args.workspace).resolve() / 'cache' / 'item-costs'))
    # Image-step per-map pass results by content (tools/pass_cache.py): development builds, and release
    # candidates and finals with --allow-release-reuse (the from-scratch gate runs separately), so a late
    # image-step failure resumes from the finished maps (BUILD-IMAGE-NO-RESUME-33); otherwise every pass
    # runs on every map.
    from pass_cache import ENV as PASS_CACHE_ENV, setting as pass_cache_setting
    pass_cache_value = pass_cache_setting(VERSION, args.workspace, getattr(args, 'allow_release_reuse', False))
    if getattr(args, 'rebuild_unit', ''):
        from pass_cache import REBUILD_ENV
        os.environ[REBUILD_ENV] = args.rebuild_unit  # stage workers read it (pass_cache.forced)
    if pass_cache_value == 'off':
        os.environ[PASS_CACHE_ENV] = 'off'
    else:
        os.environ.setdefault(PASS_CACHE_ENV, pass_cache_value)
    # What the image step's stair walk covers (project decision 9 October 2026): every step and
    # ramp in development builds and nightly full reports, only the steps of flights (the rows
    # that can fail the gate) in release candidates and finals.
    STAIR_WALK_ENV = 'AMIWIND_STAIR_WALK'  # tools/stair_walk.py SCOPE_ENV
    stair_scope = stair_walk_scope(VERSION, getattr(args, 'stair_walk', 'auto'))
    os.environ[STAIR_WALK_ENV] = stair_scope
    # The stair walk's reuse (BUILD-CHIM-STAIR-WALK-UNCACHED-36): tools/stair_walk.py's names, not imported (numpy);
    # tests/test_chim_stair_cache.py checks they agree
    WALK_CACHE_ENV, WALK_SAMPLE_ENV, WALK_SAMPLE_DEFAULT = 'AMIWIND_STAIR_WALK_CACHE', 'AMIWIND_STAIR_WALK_SAMPLE', 2
    # end users (no --developer-mode) take the known-good stair records shipped with the source; development builds
    # walk what changed (B14, v0.0.42 plan 1.0b)
    walk_cache = getattr(args, 'stair_walk_cache', None) or (
        'cached' if getattr(args, 'developer_mode', False) else 'records')
    walk_sample = getattr(args, 'stair_walk_sample', None)
    walk_sample = WALK_SAMPLE_DEFAULT if walk_sample is None else walk_sample
    if walk_sample < 0:
        raise SystemExit('Error: --stair-walk-sample must be 0 or more')
    if walk_sample == 0 and walk_cache in ('cached', 'records'):
        from project_version import require_private_test_version
        try:
            require_private_test_version(VERSION, ['--stair-walk-sample 0'])
        except ValueError as exc:
            raise SystemExit('Error: %s' % exc)
    os.environ[WALK_CACHE_ENV] = walk_cache
    os.environ[WALK_SAMPLE_ENV] = str(walk_sample)
    if getattr(args, 'stair_walk_area', None):
        os.environ['AMIWIND_STAIR_WALK_AREA'] = args.stair_walk_area   # chim.collision.walk_area_mode
    if getattr(args, 'stair_walk_key', None):
        os.environ['AMIWIND_STAIR_WALK_KEY'] = args.stair_walk_key     # chim.collision.walk_key_method
    if getattr(args, 'stair_watch', None):
        os.environ['AMIWIND_STAIR_WATCH'] = args.stair_watch           # chim.collision.load_watch
    if getattr(args, 'stair_walk_places', None):
        from project_version import require_private_test_version
        try:
            require_private_test_version(VERSION, ['--stair-walk-places'])
        except ValueError as exc:
            raise SystemExit('Error: %s' % exc)
        os.environ['AMIWIND_STAIR_WALK_PLACES'] = args.stair_walk_places   # chim.collision.parse_places
        if announce:
            print('NOTE: --stair-walk-places: a TARGETED stair walk of %s only; no other step is walked or gated'
                  % args.stair_walk_places, flush=True)
    if getattr(args, 'collision_underside', None):
        os.environ['AMIWIND_COLLISION_UNDERSIDE'] = args.collision_underside   # mesh_geometry_env.underside_mode
    if getattr(args, 'stair_collision_method', None):
        from stair_collision_env import export_stair_collision_method   # chim.build: profile stair_collision
        export_stair_collision_method(args.stair_collision_method)
    if getattr(args, 'collision_source', None):
        from collision_source_env import export_collision_source   # prepare_scenery.export_refs: the source rule
        export_collision_source(args.collision_source)
    if getattr(args, 'scale_snap', None):
        os.environ['AMIWIND_SCALE_SNAP'] = '' if args.scale_snap == 'on' else 'off'   # chim.build.scale_snap_step
    if announce and walk_cache == 'full':
        print('NOTE: --stair-walk-cache full: every map and frame is stair-walked again (a regression or beta-test '
              'run)', flush=True)
    if announce:
        print('Stair walk: ' + {'all': 'every step and ramp', 'flights': 'flight steps only'}.get(
              stair_scope, 'off, nothing is walked (BUILD-STAIR-WALK-OFF-46)')
              + ' (--stair-walk ' + getattr(args, 'stair_walk', 'auto') + ')', flush=True)
    try:
        from chim_town import NATIVE_ENV
        native = chim_native_towns(args) if getattr(args, 'stage', 'aga') == 'aga' and not args.dry_run else []
        os.environ[NATIVE_ENV] = ','.join(native)
    except ValueError:
        pass  # contradictory builder options are reported by the plan itself


def export_converter_environment(args):
    """Export the converter options (args.font_options, resolve_font_options) the stage code reads from the
    environment; shared by the build and the reuse plan like export_option_environment (BUILD-REUSE-PLAN-ENV-36)."""
    # Converter and image workers read the stair rule from the environment
    # (mesh_geometry.stair_mitigation_mode, stair_walk gate).
    from mesh_geometry_env import (export_chim_stream_statics, export_model_hull, export_npc_head_detail,
                                   export_npc_head_reducer, export_stair_rules)
    export_stair_rules(args.font_options["follow_original_stair_rules"])
    export_model_hull(args.font_options["model_hull"])
    # the standing bevels of hollow collision plates (COLLISION-WORLDWIDE-REDUCTION-64): the option, else the config
    from hollow_bevels_env import export_hollow_bevels
    export_hollow_bevels(getattr(args, "chim_hollow_bevels", None))
    # the rooms' fine dressing (WORLD-OBJECT-PARITY-SWEEP-72): the option, else the method's own settings
    # (room_dressing_env); read by the CHIM rooms stage (tools/chim/room_dressing.py) and the interior stage's hold
    # (tools/room_map_dressing.py)
    from room_dressing_env import export_room_fine_dressing
    export_room_fine_dressing(getattr(args, "room_fine_dressing", None))
    # the draw tiles of a classic room map's shell (PRISON-SHIP-POLY-COLLISION-65): the option, else the default
    from room_map_env import export_room_draw_tiles, export_room_shapes, export_room_small_parts
    export_room_draw_tiles(getattr(args, "room_draw_tiles", None))
    export_room_small_parts(getattr(args, "room_small_parts", None))
    # the listed shell shapes drawn as the original draws them (PRISON-SHIP-FLOOR-STUCK-67): the option, else on
    export_room_shapes(getattr(args, "room_shapes", None))
    from lava import export_lava
    export_lava(args.font_options["lava"])
    from build_font_options import export_world_map
    export_world_map(args.font_options["world_map"])
    export_chim_stream_statics(args.font_options["chim_stream_statics"])
    # The fires' light in the CHIM frame maps (chim.flames, CHIM-EXTERIOR-FLAMES-MISSING-48): read by the image step
    # from the environment, with the master it reads the fires' light records from.
    from chim.flames import export_fire_light
    export_fire_light(getattr(args, 'chim_fire_light', None) or 'on', getattr(args, 'data_files', None))
    # CHIM frame map extension (tools/map_files.py): read by the image step from the environment.
    from map_files import DEFAULT_FRAME_EXT, export_frame_ext
    export_frame_ext(getattr(args, 'chim_frame_ext', None) or DEFAULT_FRAME_EXT)
    # CHIM region frame map rows (chim.frame_map region_rows_mode): read by the image step from the environment.
    from chim.frame_map import DEFAULT_REGION_ROWS, export_region_rows
    export_region_rows(getattr(args, 'chim_region_rows', None) or DEFAULT_REGION_ROWS)
    export_npc_head_detail(args.font_options["npc_head_detail"])
    export_npc_head_reducer(args.font_options["npc_head_reducer"])


def plan_stage_environment(argv):
    """Set the stage environment a build with the options ARGV would set, without building: parsed, folded with its
    recipe and resolved as main() does, then exported by the same two functions (BUILD-REUSE-PLAN-ENV-36: the
    standalone reuse plan keyed every stage with an empty environment and planned 31 of 39 stages as rebuilt).
    ValueError for options the builder would refuse. Returns the parsed options."""
    import build_recipe
    argv = [str(part) for part in argv]
    try:
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            args = parser().parse_args(argv)
    except SystemExit:
        raise ValueError('the build options do not parse (%s): %s' % (shlex.join(argv),
                                                                       errors.getvalue().strip().splitlines()[-1:]))
    args._argv = argv
    build_recipe.configure(parser, args, argv, VERSION, out=sys.stderr)
    resolve_coord_range(args)
    resolve_surface_extent(args)
    resolve_serial_link(args)
    if getattr(args, "npc_anim", None) is None:
        args.npc_anim = ANIM_KIT_PROFILES[getattr(args, "anim_kit", "on")]
    args.log_level_record = resolve_log_level(args)
    export_option_environment(args, announce=False)
    args.font_options = resolve_font_options(args)
    export_converter_environment(args)
    return args


def reuse_plan_environment(old_run, flags=None):
    """Set the stage environment for `build.py --reuse-plan OLD_RUN [-- FLAGS]` and say where its options came
    from: FLAGS when given, else the build command OLD_RUN recorded (build-state.json build_argv), else the
    build's defaults (runs from before 20 October 2026 record no command)."""
    if flags is not None:
        argv, source = list(flags), 'the build options after --: ' + (shlex.join(flags) or '(none)')
    else:
        try:
            state = json.loads((Path(old_run) / 'build-state.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            state = {}
        recorded = state.get('build_argv')
        if recorded is not None:
            argv, source = list(recorded), f'the build command {Path(old_run).name} recorded: ' + shlex.join(recorded)
        else:
            argv, source = [], (f'the build defaults ({Path(old_run).name} records no build command; '
                                'give its options after --)')
    plan_stage_environment(argv)
    return source


_STARTUP_WATCH = None      # (StartupWatch, final status) of the run main() is in


def main(argv=None):
    outcome = 'failed'    # the start-up watch's last status when the build stops in its start-up
    try:
        result = _main(argv)
        outcome = None
        return result
    except SystemExit as exc:
        outcome = None if exc.code in (None, 0) else 'stopped' if exc.code == 130 else 'failed'
        raise
    finally:
        # the start-up watch (tools/build_stall.py) ends with this call, also when main() is called in-process
        # (tests, wrappers): its stdout tee and its thread never outlive the run
        global _STARTUP_WATCH
        if _STARTUP_WATCH is not None:
            watch, final = _STARTUP_WATCH
            _STARTUP_WATCH = None
            watch.stop(outcome or final)
        # the reuse preflight is shared by the two asks of one --check / --plan run only, never past it
        cache = sys.modules.get('build_cache')
        if cache is not None and getattr(cache, 'PREFLIGHT_ONCE', False):
            cache.PREFLIGHT_ONCE = False
            cache._PREFLIGHT_DONE.clear()
        # the pre-flight's pool and analysis store belong to this run only (BUILD-PREFLIGHT-SERIAL-REPEATED-66)
        if cache is not None:
            cache.PREFLIGHT_WORKERS, cache.ANALYSIS_STORE, cache.ANALYSIS_READ_ONLY = None, None, False
            cache.ANALYSIS_ORIGIN = {}
        prefetch = sys.modules.get('fingerprint_prefetch')
        if prefetch is not None:
            prefetch.forget()


# modes that build nothing and end before a run name: no start-up watch (tools/build_stall.py)
STARTUP_WATCH_SKIP = ('host_plan', 'versions', 'check_inputs', 'install_dependencies', 'install_sdk', 'estimate_world',
                      'layout_selftest')


def begin_startup_watch(args):
    """The start-up watch (tools/build_stall.py, BUILDER-STALL-METRICS-66): build-progress.json with status "starting",
    the phase (the last line the builder printed), the cores now against the cores planned, the seconds since that line
    and the stall block, in build/.startup/<run>/ beside the runs with its status folder (heartbeat.json, stall.jsonl;
    docs/BUILD_STATUS.md), until the stage tracker takes over at the first stage; the Toolkit monitor lists it as a
    starting run. Called at the build's first second, once its options are read: a build started with --name has its
    files from then on; called again once the run name is chosen, it places the files of a build without --name and
    takes the resolved cores. A --check or --plan creates nothing in the workspace: its [stall] lines go to the log,
    its files only where AMIWIND_STATUS_DIR names a folder. Returns the watch, or None (a mode that builds nothing)."""
    if args.dry_run or any(getattr(args, mode, None) for mode in STARTUP_WATCH_SKIP) or (
            getattr(args, 'prerendered', None) and args.prerendered[0] in PRERENDERED_ACTIONS):
        return None
    import atexit
    import build_stall
    import run_name
    preview = args.check or args.plan
    named = os.environ.get('AMIWIND_STATUS_DIR', '').strip()
    name = args.name if args.name and run_name.NAME.fullmatch(str(args.name)) else None
    # a build refused in its start-up leaves no run folder: the start-up's files sit beside the runs
    # (build/.startup/<run>/) until the stage tracker writes <run>/build-progress.json and <run>/status/
    where = Path(named) if named else None if preview or not name else Path(args.workspace) / 'build' / '.startup' / name
    status = (build_stall.StatusWriter(where / build_stall.STATUS_DIR, resume='the same build.py command again',
                                       make_parents=True) if where is not None else None)
    planned = int(args.jobs or os.cpu_count() or 1)
    watch = getattr(args, 'startup_watch', None)
    if watch is None:
        global _STARTUP_WATCH
        watch = args.startup_watch = build_stall.StartupWatch(
            where / 'build-progress.json' if where is not None else None, planned, status=status).start()
        _STARTUP_WATCH = (watch, 'checked' if preview else 'stopped')
        atexit.register(watch.stop, 'checked' if preview else 'stopped')
    elif watch.path is None and where is not None:
        watch.place(where / 'build-progress.json', status, planned=planned)
    else:
        watch.place(planned=planned)
    return watch


SHIPPED_BAKE_DEFAULTS = (('AMIWIND_MESH_SEAM_STOP', 'warn'), ('AMIWIND_NPC_BODY_CHECK', 'warn'),
                         ('AMIWIND_NPC_BAKE_FALLBACK', 'dev1'))


def apply_shipped_bake_defaults(environ=None):
    """BUILD-INTRO-SEAM-STOP-CHARGEN-CLASS-64: the public builder builds what is shipped. Every release since v0.0.62 was
    built with these three NPC bake settings; a build started without them stopped in the intro stage on the character
    creation class NPC (a seam check against a baseline written from one copy of the game data). They are the builder's
    defaults, set here for the build and every stage it starts; a value set in the environment is kept."""
    environ = os.environ if environ is None else environ
    for name, value in SHIPPED_BAKE_DEFAULTS:
        if not str(environ.get(name, '')).strip():
            environ[name] = value
    return environ


def write_build_report(args, status, error=None, metadata=None, steps=None, result=None, code=None):
    """The one-file build report (tools/build_report.py, BUILD-FAILURE-REPORT-66): logs/BUILD-REPORT-<run>.txt in the
    workspace when the build fails, with --report also when it passes or is cancelled. Never raises."""
    try:
        import build_report
        if build_report.wanted(args, status):
            return build_report.write(args, status, error, metadata, steps, factory=parser, root=ROOT, version=VERSION,
                                      result=result, code=code)
    except Exception as exc:  # noqa: BLE001 - the report never hides the build's own result
        print('[report] the build report was not written: %s: %s' % (type(exc).__name__, exc), flush=True)
    return None


FAILURE_LINE = None     # the line that names a failed build's failure page (failure_details), for the build's last line


def cancel_hint(args, run=None):
    """The lines after "Cancelled." (BUILD-OOM-HELP-AND-TIP-68): the finished work is kept, and the command that
    continues the build from the same folder (RUN: the cancelled run, which a --reuse-from then names). Never raises."""
    try:
        import build_failure
        options, notes = build_failure.continue_options([str(part) for part in getattr(args, '_argv', None) or []],
                                                        run if run is not None and Path(run).is_dir() else None)
        return ('Your finished work is kept: run the same command again, from the same folder, to continue:\n  %s\n'
                % build_failure.command_line(options) + ''.join('  (%s)\n' % note for note in notes))
    except Exception:  # noqa: BLE001 - the hint never hides the cancel
        return ''


def failure_details(args, summary, error, metadata=None, steps=None):
    """The one failure page of a failed build and the line that names it (BUILD-FAILURE-NO-DETAILS-66,
    BUILD-FAILURE-REPORT-66): RUN/FAILURE.md and failure.json (written as the stage failed, or now for an error of the
    build itself; tools/build_failure.py), then the build report logs/BUILD-REPORT-<run>.txt in the workspace
    (tools/build_report.py), then the page printed with the report named in it. The returned line is the build's last
    line; without a run folder (a stop before the first stage) it names the build report. After it come the build's
    very last lines (BUILD-OOM-HELP-AND-TIP-68, tools/build_failure.py tip_lines): why it stopped, that the finished
    work is kept with the command that continues it, and what to try for that cause. Never raises."""
    global FAILURE_LINE
    line = None
    try:
        import build_failure
        run = summary.run if summary is not None else None
        if run is not None:
            build_failure.ensure(run, error)
        report = write_build_report(args, 'failed', error, metadata, steps)
        rec = build_failure.report(run, error) if run is not None else None
        if rec is not None:
            line = build_failure.last_line(run)
        elif report is not None:
            line = 'Failure details: %s (the build stopped before it made its run folder)' % report
        argv = [str(part) for part in getattr(args, '_argv', None) or []]
        workspace = getattr(args, 'workspace', None) or ROOT / 'out'
        tip = build_failure.tip_text(rec if rec is not None else build_failure.bare_record(error, argv),
                                     run=run if rec is not None else None, workspace=workspace, argv=argv, live=True,
                                     report=report)
        line = line + '\n' + tip if line else tip
    except Exception as exc:  # noqa: BLE001 - the failure page never hides the build's own failure
        print('[failure] the failure details were not written: %s: %s' % (type(exc).__name__, exc), flush=True)
    FAILURE_LINE = line
    return line


def _main(argv=None):
    # Also cover direct Python invocations and subsequent environment re-exec.
    os.environ['PYTHONUNBUFFERED'] = '1'
    # the AMIWIND_ settings as the build was started, before the builder sets any (the build report says which
    # setting came from where; tools/build_report.py); read only: the read-only commands leave the environment alone
    import build_report
    build_report.note_start()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(line_buffering=True)
    argv = list(sys.argv[1:] if argv is None else argv)
    # options read from a file written with a byte-order mark (BUILD-FLAGS-MARK-SILENT-REFUSAL-66): the mark in front
    # of the first option is removed; one anywhere else is refused by the option that holds it
    if argv and argv[0].startswith('﻿'):
        argv[0] = argv[0].lstrip('﻿')
        argv = argv if argv[0] else argv[1:]
    marked = [part for part in argv if '﻿' in part]
    if marked:
        raise SystemExit('Error: option %s holds a byte-order mark (U+FEFF): write the options without it'
                         % ascii(marked[0]))
    import project_version
    project_version.private_test_options.clear()  # this build's release readiness (tools/release_readiness.py)
    # Read-only commands on run folders (docs/BUILD_PROFILE.md): live progress and the profiler.
    if argv[:1] == ['status']:
        import build_progress
        return build_progress.main(argv[1:])
    if argv[:1] == ['--check-payload']:
        return check_payload(argv[1:])
    if argv[:1] == ['--reuse-report']:
        # Read only: every stage a --reuse-from run did not reuse, EXPECTED or UNEXPECTED (tools/reuse_report.py).
        import reuse_report
        return reuse_report.main(argv[1:])
    if argv[:1] == ['--reuse-plan']:
        # Read only, seconds: the reuse preflight of a run against this checkout (tools/reuse_report.py), in the
        # stage environment the build would set (BUILD-REUSE-PLAN-ENV-36): `--reuse-plan OLD_RUN [...] [-- FLAGS]`.
        import reuse_report
        rest = argv[1:]
        flags = None
        if '--' in rest:
            at = rest.index('--')
            rest, flags = rest[:at], rest[at + 1:]
        return reuse_report.plan_main(rest, environment=lambda old_run: reuse_plan_environment(old_run, flags))
    if argv[:1] == ['profile']:
        import build_profile
        return build_profile.main(argv[1:], prog='build.py profile')
    if argv[:1] == ['--check-entry']:
        # Read only, seconds: the worker entry check (tools/entry_check.py, docs/BUILD_CACHE.md "Entry check").
        import entry_check
        return entry_check.main(argv[1:], workspace_default=ROOT / 'out', pool_for=storage_pool_dir)
    p = parser()
    args = p.parse_args(argv)
    args._argv = argv
    # Import guard on every build (BUILD-IMAGE-STALE-PYTHONPATH-35): builder code only from this source tree;
    # other builder trees on PYTHONPATH (an old copy in a container image) are dropped before any stage runs.
    import entry_check
    refused = entry_check.guard_imports(ROOT)
    if refused:
        p.exit(1, 'Error: ' + refused + '\n')
    if getattr(args, 'autoinstall', False) or getattr(args, 'install_dependencies', False):
        # the dependency setup names each phase as it starts, here the builder's own start-up checks
        # (tools/setup_build.py phase, CI-TOOLS-FROM-NOTHING-BOOTSTRAP-HANG-75)
        from setup_build import RESTARTED_VARIABLE, phase
        phase('the start-up checks of tools/build.py (Python %s, %s)' % (
            '.'.join(map(str, sys.version_info[:3])),
            'restarted in the builder environment after the setup' if os.environ.get(RESTARTED_VARIABLE)
            else 'in the builder environment' if os.environ.get('AMIWIND_ACTIVE_ENV') else 'first start'))
    # Build recipes (tools/build_recipe.py, docs/BUILD_RECIPES.md): --recipe FILE, or a MiniWind preset (the recipe
    # config/recipes/miniwind/NAME.json), fills the options before anything reads them; command-line options win and
    # every difference is printed and recorded. Retired options in a recipe meet the check below like any other.
    import build_recipe
    if getattr(args, 'miniwind_preset', None) == 'list':
        import miniwind_presets
        print(miniwind_presets.listing())
        return 0
    try:
        args.build_recipe_record = build_recipe.configure(
            parser, args, argv, VERSION, out=sys.stderr if getattr(args, 'host_plan', False) else sys.stdout)
        # The recipe of this build (--save-recipe): the options now, before the build-type rules fill in theirs.
        args.build_recipe_effective = build_recipe.effective_options(parser, args)
    except ValueError as exc:
        p.exit(1, f'Error: {exc}\n')
    halloween_cast.check(args, p)
    # the build's live numbers from its first second (BUILDER-STALL-METRICS-66): phase, cores now against planned,
    # seconds since the last line and the stall block, where the Toolkit monitor and any stall catcher read them
    begin_startup_watch(args)
    # the workspace's free space at the start, for an out-of-disk failure's kind (tools/build_failure.py kinds)
    build_report.note_workspace(getattr(args, 'workspace', None) or ROOT / 'out')
    # Free space first: an image build stops here when short (tools/disk_need.py, BUILD-DISK-NEED-UNKNOWN-52)
    __import__('disk_need').entry(args, p, storage_pool_dir)
    # Memory next (tools/memory_need.py, BUILD-TESTER-32GB-OOM-67): the measured need against the memory and swap the
    # build has, in its first minute; a first build that cannot fit a stage even with the swap stops here
    args.memory_preflight = __import__('memory_need').entry(args, p)
    # Retired flags (tools/retired_flags.py, BUILD-LEGACY-CHAIN-DEFAULT-36): before any stage, refused in
    # developer mode unless named with --override NAME; elsewhere a loud warning. Recorded in every receipt.
    args.retired_flags_record, retired_errors, retired_warnings = retired_flags.check(args)
    retired_out = sys.stderr if getattr(args, 'host_plan', False) else sys.stdout  # a host plan prints JSON only
    for line in retired_warnings:
        print(line, file=retired_out, flush=True)
    if retired_errors:
        p.exit(2, '\n'.join(retired_errors) + '\n')
    if args.retired_flags_record:
        print('=' * 72 + '\n' + retired_flags.summary_line(args.retired_flags_record) + '\n' + '=' * 72,
              file=retired_out, flush=True)
    # --clean and --public-defaults (tools/clean_build.py): refused before anything reads a cache or the environment.
    import clean_build
    try:
        from build_font_options import configured_storage_pool_dir
        args.clean_record = clean_build.configure_clean(
            args, config_pool=configured_storage_pool_dir(args)[0] if getattr(args, 'clean', False) else None)
        args.public_defaults_record = clean_build.check_public_defaults(args, p)
    except ValueError as exc:
        p.exit(2, f'Error: {exc}\n')
    for record, line in ((args.clean_record, clean_build.clean_line),
                         (args.public_defaults_record, clean_build.public_line)):
        if record:
            print(line(record), file=retired_out, flush=True)
    from build_cache import resolve_release_reuse
    resolve_release_reuse(args)
    # The coordinate range (tools/coord_range.py): the engine compile switch and every builder check that
    # follows the engine's coordinate bound, before any stage.
    try:
        args.coord_range_record = resolve_coord_range(args)
        args.surface_extent_record = resolve_surface_extent(args)
        args.serial_link_record = resolve_serial_link(args)
    except ValueError as exc:
        p.exit(2, f'Error: {exc}\n')
    if scene_palette_problem(args):
        p.exit(2, 'Error: %s\n' % scene_palette_problem(args))
    # The animation kit (docs/ANIMKIT.md): --anim-kit on (default) = the react+full profile unless --npc-anim names one.
    if getattr(args, "npc_anim", None) is None:
        args.npc_anim = ANIM_KIT_PROFILES[getattr(args, "anim_kit", "on")]
    if args.layout_selftest:
        # Asset-free and read-only for the checkout: dummy payloads in an always-removed scratch folder.
        import layout_selftest
        found = [(name, find_executable(getattr(args, name))) for name in ('xdftool', 'rdbtool')]
        return layout_selftest.main([part for name, path in found if path for part in ('--' + name, path)])
    # One worker count per build (BUILD-JOBS-RESOLVE-PER-STAGE-32): an explicit
    # --jobs N exactly, automatic resolved here once; provenance, the scheduler
    # and every stage share it.
    args.jobs_requested = args.jobs
    if args.jobs is None:
        args.jobs = resolve_jobs(None)
    # The pre-flight before the first stage on the pool (BUILD-PREFLIGHT-SERIAL-REPEATED-66): the cache walk and the
    # stage source analysis on --jobs worker processes, capped by the cores this build may use
    # (tools/fingerprint_prefetch.py preflight_workers; AMIWIND_PREFLIGHT_JOBS=1: this process alone)
    # (real image builds, checks and plans; an asset-free dry run keeps the earlier serial path)
    import build_cache as _preflight_cache
    import fingerprint_prefetch
    if args.stage == 'aga' and not args.dry_run:
        _preflight_cache.PREFLIGHT_WORKERS = fingerprint_prefetch.preflight_workers(args.jobs)
    # Output level of the stages (build_profile.log_level; not part of any stage key: build_cache.IGNORED_ENV).
    args.log_level_record = resolve_log_level(args)
    # Every option the stage code reads from the environment, by the function the reuse plan also uses
    # (BUILD-REUSE-PLAN-ENV-36); a host plan prints JSON only.
    export_option_environment(args, announce=not getattr(args, 'host_plan', False))
    # Per-file caches of the --reuse-from run's workspace, read-only, when it is another workspace
    # (a new volume starts with an empty pool: BUILD-CACHE-PER-WORKSPACE-33).
    from file_cache import FALLBACK_ENV
    fallback = reuse_cache_fallback(getattr(args, 'reuse_from', None), args.workspace)
    if fallback:
        os.environ.setdefault(FALLBACK_ENV, str(fallback))
        print(f'Per-file caches: also reading the --reuse-from workspace cache {fallback} (read-only).', flush=True)
    if args.no_npc_gallery:
        print("WARNING: --no-npc-gallery is for debugging builds only. All NPC assets required by the game remain required; this flag omits only the inspection gallery.", flush=True)
    if args.no_tree_sprites:
        print("WARNING: --no-tree-sprites is for debugging builds only. World flora (trees, grass and reeds, "
              "shipped in every release since v0.0.28) is left out, so this image does not match a release; "
              "maps that place flora (such as reused Seyda Neen maps) stop the image step.", flush=True)
    elif args.tree_sprites:
        print("Note: --tree-sprites has no effect; world flora is built by default.", flush=True)
    if args.no_harvest:
        print("WARNING: --no-harvest is for debugging builds only. Harvestable mushrooms (shipped in every "
              "release since v0.0.29) are left out, so this image does not match a release.", flush=True)
    if args.no_extra_town or args.only_core_towns:
        print("WARNING: " + ("--only-core-towns" if args.only_core_towns else "--no-extra-town") + " is for "
              "debugging builds only. Towns the release ships (config/towns.json shipped_since) are left out, "
              "so this image does not match a release.", flush=True)
    from town_config import shipped_extra_towns
    for town in dict.fromkeys(args.extra_town):
        if town in shipped_extra_towns():
            print(f"Note: --extra-town {town} has no effect; {town} is shipped and built by default.", flush=True)
    summary = None
    metadata = steps = None      # as far as the build got, for the build report of a failure (write_build_report)
    try:
        if args.prerendered and args.prerendered[0] in PRERENDERED_ACTIONS:
            return prerendered_action(args.prerendered)
        if args.prerendered and len(args.prerendered) != 1:
            raise ValueError('--prerendered takes one store folder (or list|verify|prune DIR)')
        if args.tree_sprites and args.no_tree_sprites:
            raise ValueError('--tree-sprites (no effect, flora is the default) contradicts --no-tree-sprites; use one')
        # MiniWind test spots (--miniwind-preset NAME, --miniwind-NAME) are recipes in config/recipes/miniwind/,
        # folded into the options above with every other recipe (tools/build_recipe.py configure).
        if (args.miniwind or args.miniwind_description is not None or args.miniwind_scope is not None
                or args.miniwind_town is not None or args.miniwind_debug or args.miniwind_map_inspection):
            configure_miniwind(args)  # refused for rc/final and contradictory options, before any work
        if args.chim_draw_distance is not None and not args.miniwind:
            raise ValueError('--chim-draw-distance is DEBUG ONLY: a --miniwind --miniwind-debug build')
        room_batch_selection(args)  # --room-batches: unknown batches and contradictory options, before any work
        town_selection(args)  # contradictory town options stop here, before any work
        # Quick test builds: unknown/refused groups and rc/final versions stop here, before any work.
        import build_exclusions
        added = build_exclusions.miniwind_defaults(args)
        if added:
            print('MiniWind quick test defaults: ' + ', '.join(added) + ' (music and the shared sky stay; '
                  '--with-video / --exclude-unreferenced none turn them off)', flush=True)
        groups = build_exclusions.resolve(args, VERSION, area_build=bool(getattr(args, 'miniwind', False)))
        configure_area_closure(args)
        configure_direct_start(args)
        configure_skip_census(args)
        allowed = placeholder_policy.parse(getattr(args, 'allow_placeholder', None))
        if allowed:  # a private-test waiver: rc/final refuse it, release readiness lists it
            from project_version import require_private_test_version
            require_private_test_version(VERSION, [placeholder_policy.OPTION + ' ' + ','.join(sorted(allowed))])
            print('WARNING: ' + placeholder_policy.OPTION + ' ' + ', '.join(sorted(allowed)) + ': this image may ship '
                  'stand-in assets (test build only; refused for release candidates and finals)', flush=True)
        args.world_bounds_record = __import__('world_bounds').configure(args)
        args.chim_crossing_record = __import__('chim_crossing').configure(args, resolve_builder(args)['builder'])
        args.player_view_record = __import__('prepare_player_view').configure(args)
        if groups:
            if args.stage != 'aga' or args.dry_run:
                raise ValueError('--exclude needs a real AGA image build')
            print('WARNING: quick test build (--exclude): ' + build_exclusions.summary(groups)
                  + '. Such an image does not match a release; the game and receipts say so.', flush=True)
        if args.host_plan:
            if args.autoinstall or args.install_dependencies or args.install_sdk or args.autorun_fs_uae:
                raise ValueError('--host-plan cannot be combined with installation or launch modes')
            print(json.dumps(setup_plan(args), indent=2))
            return 0
        # the options that choose a mode, before the dependency step below acts on them
        if sys.version_info < (3, 10):
            raise ValueError("Python 3.10 or newer is required")
        if args.yes and not args.autoinstall:
            raise ValueError('--yes requires --autoinstall')
        if args.estimate_sample and not args.estimate_world:
            raise ValueError('--estimate-sample requires --estimate-world')
        if args.estimate_world and (args.install_dependencies or args.install_sdk or args.versions or args.check_inputs
                                    or args.dry_run or args.autorun_fs_uae or args.recover_image_from):
            raise ValueError('--estimate-world runs alone; use it separately from setup, inventory and build modes')
        if args.autoinstall and (args.install_sdk or args.versions or args.check_inputs or args.stage != 'aga'):
            raise ValueError('--autoinstall is for AGA builds/checks; use it separately from setup-only or inventory modes')
        if sum((args.install_dependencies or args.install_sdk, args.versions, args.check_inputs)) > 1:
            raise ValueError("Use dependency/SDK setup, --versions or --check-inputs separately")
        # FS-UAE and the ROM before any setup (--autorun-fs-uae)
        emulator = None
        if args.kickstart_file and args.stage != 'aga':
            raise ValueError('--kickstart-file requires an AGA image build')
        if args.autorun_fs_uae:
            if args.stage != 'aga' or args.install_dependencies or args.install_sdk or args.versions or args.check_inputs:
                raise ValueError('--autorun-fs-uae requires an AGA build; setup-only and inventory modes do not create an HDF')
            from run_fs_uae import prepare_launch
            emulator = prepare_launch(args.kickstart_file, interactive=sys.stdin.isatty() and not args.yes)
            args.kickstart_file = emulator[1]
            # Keep an interactively selected/relative ROM across managed-venv re-exec.
            argv.extend(['--kickstart-file', str(emulator[1])])
            if args.check or args.plan:
                print('Check/plan mode: FS-UAE will not launch and no emulator configuration will be written.')
        # Every dependency of an image build before anything reads the game data, a cache or a model: with
        # --autoinstall the setup into the builder's own environment first, then one check of every Python package,
        # program and kit, one block and one stop when any is missing (BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75)
        if not dependencies_first(args, argv, sys.stdin.isatty()):
            return 0
        # --blas-shape-census: the census library compiled and preloaded into every stage (a development build's
        # diagnostic; tools/blas_crash_check.py, BUILD-OPENBLAS-HASWELL-SINGLE-THREAD-SEGFAULT-76)
        if getattr(args, 'blas_shape_census', None):
            __import__('blas_crash_check').start_census(args, VERSION, log=lambda line: print(line, flush=True))
        # CHIM regions (default: the in-repo cell list, config/chim-cells.json): the cell preflight in seconds, before any stage
        args.chim_regions_record = resolve_chim_regions(args)
        # the expansions' modules: their own cells, never in the base world's list
        args.tribunal_mournhold_record = resolve_tribunal_mournhold(args)
        args.bloodmoon_solstheim_record = __import__('bloodmoon_solstheim_module').resolve(
            args, early_masters(args), lambda: resolve_builder(args),
            getattr(args, 'chim_regions_status', None) or CHIM_CELLS_STATUS_DEFAULT,
            log=lambda line: print(line, flush=True))
        if args.stage == 'aga' and not args.dry_run:
            # rc/final images contain the previous release (RELEASE-PREVIOUS-FIXES-MISSING-33)
            from previous_release import require_previous_release
            note = require_previous_release(ROOT, VERSION)
            if note:
                print(note, flush=True)
            # Seconds-long checks before any stage: cache ownership, game data (build_preflight.py); the cache's
            # millions of entries on the pre-flight's workers (BUILD-PREFLIGHT-SERIAL-REPEATED-66)
            import build_preflight
            import build_cache as _preflight_cache
            began = time.monotonic()
            # the phase the start-up watch shows while it runs (a minute on a large workspace)
            print('Build preflight: checking cache owners, game data and town budgets (%d worker processes) ...'
                  % (_preflight_cache.PREFLIGHT_WORKERS or 1), flush=True)
            problems = build_preflight.run(args.workspace, getattr(args, 'data_files', None), space=False,
                                           workers=_preflight_cache.PREFLIGHT_WORKERS)
            print('Build preflight: cache owners, game data and town budgets checked in %.1f s (%d worker processes)'
                  % (time.monotonic() - began, _preflight_cache.PREFLIGHT_WORKERS or 1), flush=True)
            preflight_builder = resolve_builder(args)
            if preflight_builder['builder'] == 'chim':
                problems += build_preflight.grounding_problems(getattr(args, 'data_files', None),
                                                               preflight_builder['chim_areas'])
                # every resident of the room batches' rooms, with the selected expansions (ROOM-BATCH-NPC-GROUNDING-48:
                # the stage's own check stopped the v0.0.66-dev2 build 14 minutes in)
                import build_cache as _room_masters
                problems += build_preflight.room_grounding_problems(
                    getattr(args, 'data_files', None), room_batch_selection(args),
                    _room_masters.master_list(expansion_selection(args)))
                problems += build_preflight.harvest_town_problems(chim_native_towns(args, preflight_builder),
                                                                  args.chim_regions_table, args.miniwind)
            # the registered early checks of the inputs (tools/build_preflight.py EARLY_CHECKS, phase 'inputs';
            # BUILD-IMAGE-CHECKS-EARLY-66): their problems join the preflight's, one stop before any stage
            problems += build_preflight.early_problems(build_preflight.EarlyContext(
                'inputs', args, masters=early_masters(args), log=lambda line: print(line, flush=True)))
            if problems:
                raise ValueError('Build preflight failed before any stage:\n  ' + '\n  '.join(problems))
            fill = build_preflight.fill_warning(args.workspace)
            if fill:
                print(fill, flush=True)
        if getattr(args, 'accept_known_stair_findings', None):
            from project_version import require_private_test_version
            require_private_test_version(VERSION, ['--accept-known-stair-findings'])
            from chim.known import known_stair_findings
            known_stair_findings(args.accept_known_stair_findings)
        if args.allow_known_actor_ground_findings:
            from project_version import require_private_test_version
            require_private_test_version(VERSION, ['--allow-known-actor-ground-findings'])
            if args.stage != 'aga' or args.dry_run:
                raise ValueError('--allow-known-actor-ground-findings requires a real AGA image build')
            from check_actor_ground import load_approved_report
            args.allow_known_actor_ground_findings = args.allow_known_actor_ground_findings.expanduser().resolve()
            load_approved_report(args.allow_known_actor_ground_findings)
        if getattr(args, 'seyda_recorded', None) is not None:
            if args.stage != 'aga':
                raise ValueError('--seyda-recorded requires an AGA image build')
            from recorded_stage import check_source
            args.seyda_recorded = args.seyda_recorded.expanduser().resolve()
            check_source(args.seyda_recorded)  # before any conversion: the pinned set or nothing
            print(SEYDA_RECORDED_WARNING, flush=True)
            print('Recorded-stage exception BUILD-SEYDA-REGEN-30: Seyda Neen from ' + str(args.seyda_recorded), flush=True)
        if args.amiga_libs is not None:
            if args.stage != 'aga':
                raise ValueError('--amiga-libs requires an AGA image build')
            import fpu_support
            args.amiga_libs = args.amiga_libs.expanduser().resolve()
            if not fpu_support.find(args.amiga_libs):
                print('FPU support library: none found in ' + str(args.amiga_libs) + ' (the build continues without one)', flush=True)
            else:
                # Verdicts at the start of the build; the image step applies the same policy.
                verdicts, warnings = fpu_support.inspect(args.amiga_libs, args.amiga_libs_policy, input_lock(args))
                args.known_amiga_libs = {'policy': args.amiga_libs_policy, 'files': verdicts, 'warnings': warnings}
                print(f'Amiga libraries (policy {args.amiga_libs_policy}):', flush=True)
                from known_inputs import line as known_line
                for row in verdicts:
                    print('  ' + known_line(row), flush=True)
        args.font_options = resolve_font_options(args)
        args.builder_options = resolve_builder(args)
        args.heap_options = resolve_heap(args)
        if args.heap_options["heap_warning"]:
            print("=" * 72 + "\nWARNING: " + args.heap_options["heap_warning"] + "\n" + "=" * 72, flush=True)
        # The engine profile, checked before any stage (a bad --engine-asm fails in seconds, not at the engine).
        import engine_profile
        args.engine_profile_record = engine_profile.from_args(args)
        if not engine_profile.is_default(args.engine_profile_record):
            print("Engine profile: " + engine_profile.short(args.engine_profile_record)
                  + " (EXPERIMENTAL; the default is c, docs/ENGINE_PROFILES.md)", flush=True)
        if args.recover_image_from and args.builder_options['builder'] != 'legacy':
            # The rc3 image recovery restores a legacy-builder run; it predates CHIM (the default from v0.0.33).
            raise ValueError('--recover-image-from restores a legacy-builder run: add --builder legacy')
        chim_seyda_input(args)
        # The converter options the stage code reads from the environment (shared with the reuse plan).
        export_converter_environment(args)
        if args.recover_image_from and (args.stage != 'aga' or args.dry_run or args.host_plan or args.check_inputs or args.versions or args.install_dependencies or args.install_sdk):
            raise ValueError('--recover-image-from requires an AGA build/check/plan, with a new run name')
        if args.reuse_from is not None:
            if args.no_profile or args.recover_image_from or args.dry_run:
                raise ValueError('--reuse-from needs a profiled AGA or terrain build (not --no-profile, '
                                 '--recover-image-from or --dry-run)')
            from build_cache import require_reuse_allowed
            require_reuse_allowed(VERSION, args.allow_release_reuse)
            args.reuse_from = args.reuse_from.expanduser().resolve()
        # BUILD-OFFER-EARLIER-RUNS-67: a plain build in a workspace that holds earlier builds takes every stage they hold
        # unchanged (--reuse-all-available, its first-minute stops as notices); --no-reuse, --clean and
        # --release-from-scratch keep it off; an explicit reuse option is the caller's choice (tools/reuse_all.py)
        import reuse_all as _reuse_default
        args.reuse_default_record = _reuse_default.default_choice(args)
        if args.reuse_default_record is not None:
            print(_reuse_default.default_line(args.reuse_default_record), flush=True)
            args.reuse_all_available = bool(args.reuse_default_record['on'])
        if getattr(args, 'reuse_all_available', False):
            if args.no_profile or args.recover_image_from or args.dry_run:
                raise ValueError('--reuse-all-available needs a profiled AGA or terrain build (not --no-profile, '
                                 '--recover-image-from or --dry-run)')
            from build_cache import require_reuse_allowed
            require_reuse_allowed(VERSION, args.allow_release_reuse)
            from reuse_all import parse_allowed
            args.allow_rebuild_map = parse_allowed(args.allow_rebuild)
        elif getattr(args, 'allow_rebuild', None):
            raise ValueError('--allow-rebuild goes with --reuse-all-available')
        if args.prerendered:
            if args.no_profile or args.recover_image_from or args.dry_run:
                raise ValueError('--prerendered needs a profiled AGA or terrain build (not --no-profile, '
                                 '--recover-image-from or --dry-run)')
            from prerendered import parse_stages
            parse_stages(args.prerendered_stages)
        if args.install_dependencies:
            if args.autoinstall:
                from setup_build import setup, use_environment
                use_environment(args, argv)
                args.sdk = args.sdk or detected_sdk(args)
                if args.data_files:
                    args.data_files = installed_game_path(args.data_files).expanduser().resolve()
                accepted = setup(args, argv, interactive=sys.stdin.isatty(), preview=args.plan or args.check)
                return 0 if accepted or args.plan or args.check else 1
            from install_dependencies import install
            return install(args)
        if args.install_sdk:
            if args.sdk:
                raise ValueError("--install-sdk installs into --tools-dir/sdk; use --sdk only to select an existing SDK for checks/builds")
            game = installed_game_path(args.data_files).expanduser().resolve() if args.data_files else None
            select_sdk(args, interactive=sys.stdin.isatty(), game_data=game, install_requested=True)
            return 0
        if not args.check_inputs and args.stage == 'aga':
            from setup_build import use_environment
            use_environment(args, argv)
        if args.autoinstall and args.plan:
            from setup_build import setup
            args.sdk = args.sdk or detected_sdk(args)
            if args.data_files:
                args.data_files = installed_game_path(args.data_files).expanduser().resolve()
            setup(args, argv, preview=True)
            return 0
        if args.estimate_world:
            return estimate_world(args)
        if args.versions:
            if not args.sdk:
                args.sdk = detected_sdk(args)
            build_versions.report(args)
            return 0
        if args.check_inputs:
            raw = game_input(args.data_files, sys.stdin.isatty())
            if raw is None:
                raise ValueError("Supply --data-files with your Morrowind installation root")
            print("Checking the installed file tree, containers and reference SHA-256 hashes...", flush=True)
            with Progress("Verifying game files, containers and reference hashes"):
                report = input_check.inspect(raw, args.stage, args.allow_data_differences,
                                             notify=print, choose=choose_installation if sys.stdin.isatty() else None,
                                             hasher=input_lock(args), expansions=expansion_selection(args))
            input_check.display(report)
            args.input_report = report
            check_known_game_data(args, Path(report["data_files"]))
            for line in input_lock(args).summary_lines():
                print(line)
            input_lock(args).save()
            return 1 if report["errors"] else 0
        # Run names carry date, version, purpose and commit (tools/run_name.py, docs/BUILD_CACHE.md "Run names").
        import run_name
        commit, commit_origin = run_name.source_commit(ROOT, getattr(args, "source_commit", None))
        label = None
        if getattr(args, "miniwind", False) and not args.dry_run:
            # The town, DEBUG-ONLY and the exterior scope's label (tools/miniwind.py run_name).
            import miniwind
            label = miniwind.run_name("-" + args.miniwind_town if args.miniwind_town == miniwind.TOWN else "",
                                      args.miniwind_scope, args.miniwind_town, args.miniwind_debug)
        what = run_name.purpose(args.stage, args.dry_run, label)
        if getattr(args, 'direct_start', None) is not None:
            # The direct-start area in the purpose (tools/direct_start.py area_label).
            import direct_start
            what = (what + '-' + direct_start.area_label(args.direct_start))[:48].rstrip('-.')
        explicit = bool(args.name)
        if explicit:
            warning = run_name.check_explicit(args.name, VERSION, run_name_lenient(args))
            if warning:
                print(warning, flush=True)
        else:
            args.name = run_name.default_name(VERSION, what, commit,
                                              exists=lambda name: (args.workspace / "build" / name).exists())
        if not run_name.NAME.fullmatch(args.name):
            raise ValueError("--name must be 1-100 letters, digits, dots, hyphens or underscores")
        args.run_name_record = run_name.record(args.name, VERSION, commit, commit_origin, what, explicit)
        print(f"Run name: {args.name}", flush=True)
        # The stage source analysis of this source tree, kept for the next check or build of the same tree and taken
        # from the last one (tools/fingerprint_prefetch.py, BUILD-PREFLIGHT-SERIAL-REPEATED-66): a check makes it, aw
        # submit's check and the build take it. A plan only reads it.
        import build_cache as _preflight_cache
        import fingerprint_prefetch
        if args.stage == 'aga' and not args.dry_run:
            _preflight_cache.ANALYSIS_STORE = Path(args.workspace) / 'cache' / fingerprint_prefetch.STORE_FOLDER
            _preflight_cache.ANALYSIS_READ_ONLY = bool(args.plan)
            _preflight_cache.ANALYSIS_ORIGIN = {'kind': 'check' if args.check else 'plan' if args.plan else 'build',
                                                'run': args.name}
        # the start-up watch began at the build's first second (begin_startup_watch); with the run name chosen its
        # files are in place now and its planned cores are the build's
        begin_startup_watch(args)
        # Who wrote a stair-walk record (tools/stair_records.py RUN_ENV; bookkeeping, never part of a stage key)
        os.environ['AMIWIND_RUN_NAME'] = args.name
        os.environ['AMIWIND_RUN_COMMIT'] = str(commit)
        os.environ['AMIWIND_RUN_VERSION'] = VERSION
        if args.check or args.plan:
            # the entry check and the resource plan ask for the same reuse preflight: the second gets a copy
            # (BUILD-REUSE-CHECK-ONE-CORE-59; about 2.4 min of the check on the v0.0.59 release run)
            import build_cache
            build_cache.PREFLIGHT_ONCE = True
        if getattr(args, 'developer_mode', False):
            # Developer mode (tools/entry_check.py): version, source, integration head, pool, run name, reuse.
            args.developer_mode_record = entry_check.check(
                ROOT, args.working_version, args.workspace, storage_pool_dir(args),
                getattr(args, 'source_commit', None), args.name, args.reuse_from,
                getattr(args, 'fingerprint_scope', 'units'), probe_pool=not (args.plan or args.check),
                accept_mismatch=args.accept_version_mismatch)
            print('\n'.join(entry_check.lines(args.developer_mode_record)), flush=True)
            if not args.developer_mode_record['ok']:
                raise ValueError('developer mode refused the build: '
                                 + '; '.join(args.developer_mode_record['refusals']))
        elif args.working_version or args.accept_version_mismatch:
            raise ValueError('--working-version and --accept-version-mismatch need --developer-mode '
                             '(or use build.py --check-entry)')
        # Release readiness (tools/release_readiness.py): everything a release candidate or final would refuse,
        # each with its tracker ID, before any stage; a full build with an item without one stops here.
        args.release_readiness_record = release_readiness_step(args)
        args.completeness_plan_record = completeness_plan_step(args)
        if args.stage == "aga" and not args.dry_run:
            print("Original stair rules: " + ("on" if args.font_options["follow_original_stair_rules"] else "OFF (debugging)") +
                  " (" + args.font_options["follow_original_stair_rules_selected_by"] + ")", flush=True)
            print("Model hulls: " + args.font_options["model_hull"] +
                  " (" + args.font_options["model_hull_selected_by"] + ")", flush=True)
            print("Lava: " + args.font_options["lava"] +
                  " (" + args.font_options["lava_selected_by"] + ")", flush=True)
            print("World map: " + args.font_options["world_map"] +
                  " (" + args.font_options["world_map_selected_by"] + ")", flush=True)
            if getattr(args, "world_bounds_record", None):
                print("World bounds: " + ("on" if args.world_bounds_record["on"] else "off") +
                      " (" + args.world_bounds_record["source"] + ")", flush=True)
            if getattr(args, "chim_crossing_record", None):
                print("Crossing: type " + str(args.chim_crossing_record["type"]) +
                      " (" + args.chim_crossing_record["source"] + ")", flush=True)
            print("NPC heads: " + args.font_options["npc_head_detail"] +
                  " (" + args.font_options["npc_head_detail_selected_by"] + "); head reducer " +
                  args.font_options["npc_head_reducer"] + " (" + args.font_options["npc_head_reducer_selected_by"] + ")",
                  flush=True)
            print("Bitmap paper ink: " + args.font_options["bitmap_paper_ink"] +
                  " (" + args.font_options["selected_by"] +
                  "); preferred TTF conversion and dialogue/menu fonts unchanged.")
            print("World flora (trees and grass): " + world_flora_status(args)[1])
            print("Per-race first-person hands: " + hand_catalog_status(args)[1])
            print("Harvestable mushrooms: " + harvest_status(args)[1])
            print("Extra towns: " + town_selection(args)['status'])
            print("Content: " + __import__('build_exclusions').summary(args.exclude_groups))
        tools =(dry_run_prerequisites if args.dry_run else prerequisites)(args, interactive=sys.stdin.isatty())
        exterior_checklist = getattr(args, 'exterior_checklist', None)
        if not args.dry_run and args.stage == 'aga':
            # The direct start against the maintainer's masters: the cell exists, the character is playable.
            import direct_start
            if getattr(args, 'direct_start', None) is not None:
                direct_start.check_cell_exists(args.direct_start, args.data_files)
            if getattr(args, 'quick_character', None) is not None:
                args.quick_character_record = direct_start.parse_character(args.quick_character, args.data_files)
        recovery = None
        if args.recover_image_from:
            from recover_image import inspect_run
            with Progress('Checking retained rc3 conversion for image recovery'):
                recovery = inspect_run(args, ROOT)
        run = ensure_external(args.workspace / "build" / args.name, "build run")
        print(f"Prerequisites passed. Scope: {'asset-free test compile' if args.dry_run else args.stage}; data: {args.data_files}")
        if args.check and (args.reuse_from or getattr(args, 'reuse_all_available', False)) and args.stage == 'aga':
            # the build's own first minute, read only: its stage plan and the unit-cache reuse stop
            # (PLAN-CHECK-UNIT-STOPS-66: the v0.0.66-dev2 check said 0 unexpected stages while the build stopped on
            # 16 stages of unit-cache STOP lines)
            code = unit_stop_check(args, tools, run)
            if code:
                save_recipe(args, 'planned')
                return code
        if args.check and not getattr(args, 'resource_plan', False):
            print("Checks completed. No build outputs created. Individual assets are validated during conversion; target performance is not tested here.")
            save_recipe(args, 'planned')
            return 0
        # the start-up's own status folder (tools/build_stall.py) is the only thing a new run folder may hold
        if run.exists() and any(p.name != 'status' for p in run.iterdir()):
            raise ValueError(f"Build already exists: {run}; choose a new --name")
        steps = dry_run_commands(args, run) if args.dry_run else commands(args, tools, run)
        if '--chim-single-volume' in dict(steps).get('image', ()):
            print("Disk layout: one FFS partition with at least 100 MiB free for saves", flush=True)
        if exterior_checklist is not None:
            import exterior_plan
            steps = exterior_plan.bind_steps(steps, run / 'exterior-checklist.json')
        if recovery:
            from recover_image import recovery_commands
            steps = recovery_commands(steps, args.recover_image_from.resolve(), run)
            args.serial_stages = True  # Two dependent stages; engine retains its job budget.
        if getattr(args, 'resource_plan', False):
            code = resource_plan_main(args, steps)
            if args.check:
                print("Checks completed. No build outputs created. Individual assets are validated during conversion; target performance is not tested here.")
            save_recipe(args, 'planned')
            return code
        if args.plan:
            for name, command in steps:
                print(name + ": " + shlex.join(command))
            if getattr(args, 'miniwind_record', None):
                record = args.miniwind_record
                print(record['name'] + ': ' + record['partial_area'])
                print('Left out: ' + '; '.join(name + ' (' + why + ')' for name, why in record['left_out'].items()))
                print('Boot notice: ' + ' / '.join(record['notice']))
                print('MiniWind scope: ' + record['scope'] + (' (' + record['label'] + ')' if record['label'] else ''))
            save_recipe(args, 'planned')
            return 0
        mode = 'AGA image recovery (retained rc3 conversion)' if recovery else 'asset-free dry run (not playable)' if args.dry_run else miniwind_mode(args.miniwind_scope, args.miniwind_town, args.miniwind_debug) if args.miniwind else 'AGA conversion and image' if args.stage == 'aga' else 'terrain conversion'
        # the machine at the start, in the log (BUILD-OOM-HELP-AND-TIP-68): a build ended without a report (the whole
        # build killed for memory) still shows the cores, the memory, the swap and the free space it started with
        print('\n'.join(build_report.start_lines(args, ROOT)), flush=True)
        summary = BuildSummary(run, VERSION, mode)
        with Progress("Recording input, tool and source checksums"):
            metadata = provenance(args, tools)
        metadata['build_started_at'] = summary.started_at
        if exterior_checklist is not None:
            metadata.setdefault('_run_files', {})['exterior-checklist.json'] = (
                json.dumps(exterior_checklist, indent=2, sort_keys=True) + '\n')
            metadata['exterior_checklist'] = exterior_checklist['summary']
        # Who wrote every cache entry of this run (tools/cache_provenance.py; bookkeeping, never part of a key).
        os.environ['AMIWIND_RUN_TOOLS_SHA256'] = hashlib.sha256(json.dumps(metadata.get('tool_sha256') or {}, sort_keys=True).encode()).hexdigest()
        os.environ['AMIWIND_RUN_CHIM_VERSION'] = str(metadata.get('chim_version') or '')
        os.environ['AMIWIND_RUN_WORLD_FORMAT'] = str(metadata.get('world_format') or '')
        os.environ['AMIWIND_RUN_JOB'] = os.environ.get('AW_REQUESTER', '')
        metadata["jobs_warning"] = jobs_warning(getattr(args, "jobs_requested", args.jobs))
        if metadata["jobs_warning"]:
            print(metadata["jobs_warning"], flush=True)  # once per build; recorded in build-state and summary
        summary.record_environment(metadata)
        summary.known_inputs = metadata.get('known_inputs')
        # The expansions block (tools/expansions_report.py): build-state.json and the summary, never a stage key.
        metadata['expansions'] = getattr(args, 'expansions_record', None)
        summary.expansions = metadata['expansions']
        # The layer set --dlc / --no-dlc chose (DLC-BUILD-LATER): recorded, never a key of a base stage.
        metadata['expansion_layers'] = getattr(args, 'expansion_layers', None)
        # A --chim-sol-test image leaves the Solstheim module out: said in build-state.json (chim_sol_test_module_record)
        solstheim_module = chim_sol_test_module_record(args)
        if solstheim_module is not None:
            metadata['bloodmoon_solstheim_module'] = solstheim_module
        # the selected master list in load order, for the stages that read the layers (build_cache.MASTERS_ENV; keyed
        # through their game_inputs only)
        import build_cache as _layer_keys
        os.environ[_layer_keys.MASTERS_ENV] = ','.join((metadata['expansion_layers'] or {}).get('masters')
                                                       or _layer_keys.master_list([]))
        problem = focus_box_preflight(args)   # EXPANSION-BASE-ONLY-TABLES-66: seconds, before any stage
        if problem:
            raise SystemExit('Build refused before its first stage: ' + problem)
        lock = getattr(args, '_input_lock', None)
        lock_path = lock.save() if lock is not None else None
        if lock_path:
            # Later stages take input hashes from the lock (known_inputs.input_sha256).
            os.environ['AMIWIND_INPUTS_LOCK'] = str(lock_path)
        if recovery:
            if metadata['input_sha256'] != recovery.pop('input_sha256'):
                raise ValueError('Game inputs changed since rc3; refusing mixed-input recovery')
            metadata['recovery'] = recovery
        metadata['profile'] = not args.no_profile
        metadata['log_level'] = getattr(args, 'log_level_record', None) or {'level': 'normal', 'selected_by': 'default'}
        if getattr(args, 'developer_mode_record', None) is not None:
            metadata['developer_mode'] = args.developer_mode_record  # tools/entry_check.py
        metadata['run_name'] = args.run_name_record  # date, version, suffix, purpose, commit (tools/run_name.py)
        # The build's own options, so `build.py --reuse-plan THIS_RUN` sets the same stage environment
        # (BUILD-REUSE-PLAN-ENV-36; reuse_plan_environment).
        metadata['build_argv'] = [str(part) for part in getattr(args, '_argv', None) or []]
        if getattr(args, 'release_readiness_record', None) is not None:
            metadata['release_readiness'] = args.release_readiness_record  # tools/release_readiness.py
        if getattr(args, 'toolchain_record', None) is not None:
            metadata['toolchain'] = args.toolchain_record  # tools/toolchain_parity.py
        if getattr(args, 'completeness_plan_record', None) is not None:
            metadata['completeness_plan'] = args.completeness_plan_record  # tools/release_completeness.py
        # The recipe record (tools/build_recipe.py): build-state.json, build-summary.json and, through the
        # environment (never a stage key), image/build.json.
        metadata['build_recipe'] = recipe_metadata(args)
        summary.build_recipe = metadata['build_recipe']
        os.environ[build_recipe.ENV] = json.dumps(build_recipe.image_record(
            metadata['build_recipe']['recipe'], metadata['build_recipe']['effective_sha256'], args.name,
            toolchain=__import__('toolchain_parity').image_record(getattr(args, 'toolchain_record', None))),
            sort_keys=True)
        if args.builder_options['builder'] == 'chim' and args.stage == 'aga' and not args.dry_run:
            # Which legacy exterior stages a CHIM plan still runs, and who reads them (tools/chim/plan.py).
            from chim.plan import record as chim_plan_record
            metadata['chim_plan'] = chim_plan_record([name for name, _ in steps], args.builder_options['chim_areas'])
            # The world map manifest from the CHIM coverage, before the first stage (docs/BUILD_MANIFEST.md):
            # which legacy maps of CHIM cells this build still makes and why; none of them ships.
            import world_manifest
            table, statuses = getattr(args, 'chim_regions_table', None) or (None, None)
            manifest = world_manifest.plan(args.builder_options['chim_areas'], chim_native_towns(args, args.builder_options),
                                           table, statuses, region_rows=getattr(args, 'chim_region_rows', None) or 'game-data',
                                           retired=getattr(args, 'retired_flags_record', None) or ())
            # The collision check, before the first stage: every cell has one owner (maintainer order 2026-10-11).
            collisions = world_manifest.collisions(manifest, steps)
            if collisions:
                raise ValueError('World map collision check refused the plan before any stage (a CHIM map and a '
                                 'legacy map of the same cell):\n  ' + '\n  '.join(collisions))
            # written when the run folder is made (build_parallel.create_run): a plan never makes the folder
            # itself, or the run's own creation is refused (BUILD-RUN-FOLDER-PRECREATED-36)
            metadata.setdefault('_run_files', {})['world-manifest.json'] = world_manifest.text(manifest)
            metadata['world_manifest'] = {'file': 'world-manifest.json', 'sha256': world_manifest.sha256(manifest),
                                          'summary': manifest['summary']}
            print('World map manifest: %s; legacy maps of CHIM cells still made: %d (%s)'
                  % (', '.join('%d %s' % (n, kind) for kind, n in manifest['summary']['kinds'].items()),
                     manifest['summary']['legacy_maps_of_chim_cells_made'],
                     '; '.join('%d: %s' % (n, why) for why, n in manifest['summary']['kept_because'].items()) or 'none'),
                  flush=True)
        # Stage fingerprints always; reuse only with an explicit --reuse-from (docs/BUILD_PROFILE.md).
        import build_cache
        store = None
        if getattr(args, 'prerendered', None):
            from prerendered import configure
            store = configure(args.prerendered[0], VERSION, args.allow_release_reuse, args.prerendered_stages)
        forced = [name for name in (getattr(args, 'rebuild_stage', '') or '').split(',') if name]
        if forced:
            unknown = sorted(set(forced) - {name for name, _ in steps})
            if unknown or not (args.reuse_from or getattr(args, 'reuse_all_available', False)):
                raise ValueError('--rebuild-stage needs --reuse-from (or --reuse-all-available) and stage names of '
                                 'this plan'
                                 + (': unknown ' + ', '.join(unknown) if unknown else ''))
        metadata['storage_pool_dir'] = str(storage_pool_dir(args))
        reuse_mode = args.reuse_mode
        if not args.dry_run and (reuse_mode in ('hardlink', 'pool') or storage_pool_enabled(args)):
            pool_record = storage_pool_record(args, run, log=lambda line: print(line, flush=True))
            metadata['storage_pool'] = dict(pool_record, reuse_mode_asked=reuse_mode)
            if reuse_mode in ('hardlink', 'pool') and not pool_record['links']:
                reuse_mode = 'copy'
            metadata['storage_pool']['reuse_mode'] = reuse_mode
        planned = steps
        try:
            steps = build_cache.prepare(steps, run, metadata, args.reuse_from, reuse_mode,
                                        scope=getattr(args, 'fingerprint_scope', 'units'), prerendered=store,
                                        pool=storage_pool_dir(args), forced=forced,
                                        accept_rebuild=getattr(args, 'accept_rebuild', False),
                                        reuse_all=reuse_all_request(args))
        finally:
            save_preflight_analysis()   # for the next start of the same tree (BUILD-PREFLIGHT-SERIAL-REPEATED-66)
        record = getattr(args, 'reuse_default_record', None)
        if record is not None:
            if record['on']:
                # the default build (BUILD-OFFER-EARLIER-RUNS-67): asked once in a terminal (no terminal: yes), then the
                # cached-build notice; the answer no plans the build again with no stage from an earlier build
                import reuse_all as _reuse_default
                _reuse_default.settle_default(record, metadata.get('stage_cache') or {}, len(planned), args.workspace,
                                              interactive=sys.stdin.isatty() and not args.yes,
                                              write=lambda line: print(line, flush=True))
                if not record['on']:
                    args.reuse_all_available = False
                    build_cache.PLANS.pop(str(run), None)
                    steps = build_cache.prepare(planned, run, metadata, None, reuse_mode,
                                                scope=getattr(args, 'fingerprint_scope', 'units'), prerendered=store,
                                                pool=storage_pool_dir(args), accept_rebuild=False, reuse_all=None)
            metadata['reuse_default'] = record   # build-state.json, the summary and the build report read it
        if args.reuse_from and args.allow_release_reuse:
            metadata['stage_cache']['release_reuse'] = 'allowed: the from-scratch gate runs separately'
        if args.stage == 'aga' and not args.dry_run:
            # the registered early checks of the stored outputs this build reuses, before the first stage
            problems = stored_early_problems(args, metadata, steps, run)
            if problems:
                raise ValueError('Early checks failed before the first stage (%d problem%s):\n  %s' % (
                    len(problems), '' if len(problems) == 1 else 's', '\n  '.join(problems)))
        resource_preflight(args, steps, metadata, run)
        if not args.dry_run:
            # every unit and pass cache folder writable by this build's user, in the first minute: a store never
            # raises, and a folder made by another user (root) lost every unit stored into it without a word
            # (UNIT-CACHE-STORE-ERRORS-SILENT-63)
            import unit_store
            unwritable = unit_store.unwritable_folders(Path(args.workspace) / 'cache' / 'image-passes')
            if unwritable:
                raise ValueError('%d unit cache folders are not writable by this build\'s user (uid %s), first: %s; '
                                 'give them to the build user (chown 1000:1000) and start again (every unit stored '
                                 'there would be lost)' % (len(unwritable), os.getuid() if hasattr(os, 'getuid')
                                                           else '?', ', '.join(unwritable[:3])))
        if args.builder_options['builder'] == 'chim' and not args.dry_run and any(name == 'chim' for name, _ in steps):
            # every reduction row checked against the collision surface gate before the CHIM stage meets it
            # (RECIPE-ROW-MOVES-COLLISION-57; tools/recipe_collision_preflight.py): seconds when cached
            import recipe_collision_preflight
            metadata['recipe_collision_preflight'] = recipe_collision_preflight.run(
                args.reuse_from, Path(storage_pool_dir(args)).parent / 'recipe-collision-v1',
                int(args.jobs or os.cpu_count() or 1), log=lambda line: print(line, flush=True))
        print(f"Build run: {run}\nLive tool output follows; per-stage logs are saved in {run / 'logs'}.", flush=True)
        live = None
        if args.builder_options['builder'] == 'chim' and args.stage == 'aga' and not args.dry_run and not args.no_cell_progress:
            import live_tracker
            mode = live_tracker.choose(args.live_tracker, args.tracker_declined, sys.stdin.isatty() and not args.yes)
            if mode:
                live = live_tracker.LiveTracker(run, mode, len(steps), data_files=args.data_files).start()
        import reuse_all
        if getattr(args, 'startup_watch', None):
            args.startup_watch.stop()            # the stage tracker writes build-progress.json from here on
        try:
            execute(steps, run, metadata)
        except BaseException:
            if live:
                live.stop()
            if not args.dry_run:
                reuse_all.record_run(run, args.workspace)   # its passed stages go into the stage index
            raise
        if not args.dry_run:
            reuse_all.record_run(run, args.workspace)
        if args.dry_run:
            result = run / "image" / f"AmiWind-v{VERSION}-dry-run.hdf"
            print('No game assets or ROMs were used. This is not a playable demo.')
        else:
            result = run / "image" / f"AmiWind-v{VERSION}.hdf" if args.stage == "aga" else run / "work/generated/seyda-neen"
            print('Private generated content: do not include it in the public source package.')
        acceptance = None
        if args.stage == 'aga' and not args.dry_run:
            image_receipt = run/'image/build.json'
            if image_receipt.is_file():
                record = json.loads(image_receipt.read_text())
                acceptance = record.get('actor_ground_audit')
                name = record.get('hdf_file', result.name)
                if Path(name).name != name:
                    raise ValueError('Image receipt contains an unsafe HDF filename')
                result = run/'image'/name
            if args.allow_known_actor_ground_findings and acceptance is None:
                raise ValueError('Private-test build is missing its actor acceptance receipt')
        # The run's CHIM inclusion entry (seconds at most) runs beside the size ledger, never in front of it.
        import threading
        inclusion = threading.Thread(target=inclusion_step, args=(args, run), name='chim-inclusion', daemon=True)
        inclusion.start()
        size_verdict = size_ledger_step(args, run)
        container_count_step(args, run)
        flora_count_step(args, run)
        world_item_count_step(args, run)
        parity_refs = []
        world_parity_step(args, run, parity_refs)
        fauna_verdict = flora_fauna_count_step(args, run, parity_refs)
        del parity_refs[:]
        model_census_step(args, run)
        npc_body_count_step(args, run)
        resource_after_build(args, run)
        inclusion.join()
        summary.finish('passed', result, actor_acceptance=acceptance)
        save_recipe(args, 'passed')
        if live:
            import live_tracker
            if args.keep_tracker:
                live_tracker.wait_for_enter(live)
            live.stop()
            if live.final_line():
                print(live.final_line(), flush=True)
        if emulator:
            from run_fs_uae import launch
            try:
                if launch(result, *emulator):
                    print('[warning] Build succeeded, but FS-UAE launch/playtest did not complete successfully. HDF retained.')
            except (OSError, ValueError) as exc:
                print(f'[warning] Build succeeded; FS-UAE launch skipped: {exc}. HDF retained: {result}')
        pool_outputs(args, run, played=bool(emulator))
        code = perf_guard_step(args, run)
        try:
            # the build summary's digest again, now with the perf guard (tools/build_digest.py)
            import build_digest
            record = build_digest.update(run)
            if record is not None:
                print('Build summary: %s (%d needing attention)' % (run / build_digest.MD, len(record['needs_attention'])),
                      flush=True)
        except Exception as exc:
            print('[summary] digest not updated: %s' % exc, flush=True)
        # --report: the one-file build report of a passed build too (tools/build_report.py)
        write_build_report(args, 'passed', None, metadata, steps, result=result,
                           code=code or (SIZE_GUARD_EXIT if size_verdict == 'failed' else
                                         FLORA_FAUNA_GUARD_EXIT if fauna_verdict == 'failed' else 0))
        if size_verdict == 'failed':
            print('SIZE GUARD FAILED: a payload folder grew past the margin without a named reason (%s); the '
                  'stages passed and their outputs stay valid and reusable' % (run / 'size-ledger.json'), flush=True)
            return code or SIZE_GUARD_EXIT
        if fauna_verdict == 'failed':
            print('FLORA AND FAUNA CENSUS FAILED: a plant or creature of the game masters is missing, deferred or left '
                  'out without a stated reason, or the census was not made (%s); the stages passed and their outputs '
                  'stay valid and reusable' % (run / 'flora-fauna-census.md'), flush=True)
            return code or FLORA_FAUNA_GUARD_EXIT
        return code
    except (KeyboardInterrupt, EOFError) as exc:
        if summary and not summary.finished:
            summary.finish('cancelled')
            save_recipe(args, 'cancelled')
        write_build_report(args, 'cancelled', exc, metadata, steps)      # --report only
        p.exit(130, "\nCancelled.\n" + cancel_hint(args, summary.run if summary else None))
    except build_dependencies.Stop as exc:
        # a dependency still missing at the build's start (dependencies_first): its one block, with the build report
        # (the one file to send when asking for help) named in it
        report = write_build_report(args, 'failed', exc, metadata, steps)
        p.exit(1, build_dependencies.with_report(exc.block, report) + '\n')
    except (OSError, ValueError, RuntimeError) as exc:
        if summary and not summary.finished:
            summary.finish('failed')
            save_recipe(args, 'failed')
        # the one failure page (RUN/FAILURE.md, printed here too) and the full build report, then the error and, as
        # the build's last line, the page's name (failure_details)
        line = failure_details(args, summary, exc, metadata, steps)
        p.exit(1, f"Error: {exc}\n" + (line + '\n' if line else ''))
    except SystemExit as exc:
        # a refusal inside the build's start-up (the focus box preflight, a tool's own exit): the report, the same
        # exit, the report's name as the last line
        if exc.code not in (None, 0):
            line = failure_details(args, summary, exc, metadata, steps)
            if line and isinstance(exc.code, str):
                exc.code = exc.code.rstrip('\n') + '\n' + line
            elif line:
                print(line, file=sys.stderr, flush=True)
        raise
    except Exception as exc:
        # an unexpected error of the builder itself keeps its traceback as Python prints it; the failure details
        # are written and printed first, and the page's name follows the traceback (the __main__ block)
        failure_details(args, summary, exc, metadata, steps)
        raise


if __name__ == "__main__":
    try:
        status = main()
    except Exception:
        # an unexpected error of the builder itself: its traceback as Python prints it, then the line that names
        # the failure page, so the build's last line says where the details are (BUILD-FAILURE-NO-DETAILS-66)
        import traceback
        traceback.print_exc()
        if FAILURE_LINE:
            print(FAILURE_LINE, file=sys.stderr, flush=True)
        status = 1
    raise SystemExit(status)
