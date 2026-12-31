#!/usr/bin/env python3
"""Stage fingerprints, output manifests and explicit reuse of unchanged stages.

Every build records, for each stage, an input fingerprint and (after the stage
passed) a manifest of the files it created, changed or deleted in the run
folder. `tools/build.py --reuse-from OLD_RUN` then copies (or hard-links) the
outputs of stages whose fingerprint did not change, instead of running them.
Reuse is explicit and never silent: the build state, the stage log and the build
summary say "reused (fingerprint ...)" for every such stage.

A fingerprint covers everything a stage can depend on:
  * its command line, with the run folder, the --jobs value and every absolute
    location normalized ({RUN}, {REPO}, {PYTHON}, {DATA}, {TOOL}, {WORKSPACE},
    {EXTERNAL}): what counts is content, so a moved workspace or checkout keeps
    its fingerprints (stage outputs do not depend on the worker count; the
    parallel tests and the from-scratch release gate check that contract);
  * the SHA-256 of the repository code the stage can run and the data files
    that code names. Scope "units" (default): from the stage script's own
    code, the functions and classes it can reach (names, module attributes,
    imports inside reached functions, scripts named by path), transitively,
    each reached module hashed as its import-time code plus the source of
    each reached function (an edit to a function the stage never reaches,
    such as the builder's own scheduler in a module every stage imports,
    keeps the fingerprint); scope "symbols": the same reach, whole files
    hashed; scope "modules" (the first method): every module imported
    anywhere in an imported module (both still selectable);
  * the game input hashes from the build's input lock, when it reads game data;
  * the binaries it runs (map compilers, ffmpeg) and every other file or folder
    outside the run named on its command line (by content);
  * the AMIWIND_* environment variables its reached code names (all of them
    when the code builds such names dynamically), the Python version and
    package versions;
  * the fingerprints of the stages it depends on.

Any doubt means rebuild: a stage is reused only when its fingerprint matches,
the old stage passed, its manifest is complete and unambiguous, every stage it
depends on is reused too, its run-folder input files have the recorded content
and every old output still has its recorded SHA-256. Failing any check, the
stage runs normally. Release candidates and finals refuse reuse unless the
from-scratch gate runs separately (--allow-release-reuse). See docs/BUILD_PROFILE.md.
"""
import argparse
import ast
import errno
from collections.abc import MutableMapping
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import platform
import posixpath
import re
import shutil
import stat as stat_module
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_SCHEMA = 'amiwind-stage-outputs-v1'
# v2: per-stage sources and environment, path-independent commands (BUILD-ENV-FINGERPRINT-GLOBAL-33,
# BUILD-CACHE-CLOSURE-WIDE-33, BUILD-CACHE-ABSOLUTE-PATHS-33). v1 runs are not reuse sources.
CACHE_SCHEMA = 'amiwind-stage-cache-v2'
# 'units' (default): the code a stage can reach, hashed per reached function (BUILD-CACHE-OVERBROAD-33);
# 'symbols': the same code, whole files hashed; 'modules': every import of every imported module.
SCOPES = ('units', 'symbols', 'modules')
DEFAULT_SCOPE = 'units'
# Forms of a module's import-time code in scope 'units' (unit_texts): 1 counts every function's default values,
# 2 only defaults that run code on import. Stage fingerprints use 2; a reuse source fingerprinted with 1 is
# compared in its own form (comparable), so the change costs no rebuild (BUILD-KEY-FUNCTION-DEFAULTS-TOP-36).
# Form 3 (stage keys only, BUILD-STAGE-KEY-WHOLE-CLASS-48): form 2, and a plain class (split_classes) is no longer
# import-time code but units of its own, its body and each method, so an edit to a method a stage never reaches keeps
# its key; the reach also follows the code a stage hands to a cache key (keyed_scripts) and the Python files it
# reads as data (FOLDER.glob('*.py')). Per-unit caches (code_key, pass_cache) keep their forms.
# Form 4 (stage keys, BUILD-KEY-TOP-DEFAULTS-NAME-54): form 3, and of a function's defaults the import-time code lists
# only those that run code, each by its parameter's name (a literal one is the function's own text): adding
# partial_area=False to a function whose defaults also name COVERAGE_REPORT re-keyed every stage reaching the module.
# The same reach as form 3, so a form 3 record is compared in form 3 (previous_selections).
TOP_FORMATS = (1, 2, 3, 4)
STAGE_TOP_FORMAT = 4
TOP_TEXT = {1: '<top>', 2: '<top>#2', 3: '<top>#3', 4: '<top>#4'}
UNIT_PREFIX = {1: 'units:', 2: 'units2:', 3: 'units3:', 4: 'units4:'}
ENV_PREFIX = 'AMIWIND_'
ENV_NAME = re.compile(r'AMIWIND_[A-Z0-9_]*[A-Z0-9]')
ENV_ANY = '*'
PLAN_NAME = 'reuse-plan.json'
# Stages whose inputs are not fully fingerprinted always run.
FORCED_REASON = 'forced to run again (--rebuild-stage)'
NON_REUSABLE = {
    'engine': 'compiles with the Amiga SDK, whose files are not fingerprinted (about 15 s)',
    'image': 'final image: always assembled and verified from the stage outputs',
    'dry-run-image': 'final image: always assembled',
}
# Command options whose folder is a content-addressed cache the stage verifies itself.
# The CHIM unit cache keys every unit by its own fingerprint (tools/chim/units.py); hashing the
# folder made the chim stage's fingerprint change with every build that added units
# (BUILD-CACHE-CHIM-UNITS-33). The media and intro stages use the per-file asset pool the same way.
CONTENT_ADDRESSED = {('npc-gallery', '--cache'), ('world-terrain', '--cache'), ('chim', '--unit-cache'),
                     ('media', '--cache'), ('intro', '--cache'),
                     # the module tribunal-mournhold's own unit cache (the same UnitCache as the chim stage's, in a
                     # folder of its own): hashed as an outside folder, the units a run stored re-keyed the stage for
                     # the next run (BUILD-MODULE-UNIT-CACHE-IN-KEY-67: a resumed build would have run it again)
                     ('tribunal-mournhold', '--unit-cache'),
                     # the module bloodmoon-solstheim's own unit cache, the same way
                     ('bloodmoon-solstheim', '--unit-cache'),
                     # and its second world's, the recordless open sea of the map's box (SOL-SEA-CROSSING-68)
                     ('bloodmoon-solstheim-sea', '--unit-cache')}
# Content-addressed cache folders by place, whatever stage or option names them. The CHIM unit cache is shared:
# the chim stage and the CHIM rooms stage (chim-interiors, tools/chim/interior.py: the same UnitCache, every unit
# keyed by its own fingerprint and code key) both name WORKSPACE/cache/chim-units. Listed by stage only, the
# rooms stage hashed the shared folder, which other builds grow past EXTERNAL_DIRECTORY_LIMIT: the stage was
# never reusable (CHIM-INTERIORS-REUSE-MISS-48, "unexpected rebuild: chim-interiors (other)").
CONTENT_ADDRESSED_FOLDERS = frozenset({'{WORKSPACE}/cache/chim-units', '{WORKSPACE}/cache/tribunal-mournhold-units',
                                       '{WORKSPACE}/cache/bloodmoon-solstheim-units',
                                       '{WORKSPACE}/cache/bloodmoon-solstheim-sea-units'})
# Content-addressed caches whose row is in the stage key from the stage's first run on, before the folder exists (the
# other rows above appear with their folder, as they always have: their keys stay as they are). A new stage with a
# cache of its own belongs here.
CONTENT_ADDRESSED_FROM_THE_START = frozenset({('game-map', '--cache'),
                                              ('tribunal-mournhold', '--unit-cache'),
                                              ('bloodmoon-solstheim', '--unit-cache'),
                                              ('bloodmoon-solstheim-sea', '--unit-cache')})
# The shared storage pool (WORKSPACE/cache/asset-pool-v1, --storage-pool-dir, tools/storage_pool.py) is
# content-addressed whatever stage or option names it: every object is stored by its own SHA-256 and every
# reader (tools/file_cache.py FileCache) looks objects up by a reuse key made of the inputs the object depends
# on (source file hashes, settings, conversion code) and verifies the bytes against the stored SHA-256. What a
# stage reads from it is therefore fixed by inputs its own fingerprint already covers (game data, code). Hashing
# the folder made a stage's fingerprint change with every object any build added, and once the pool grew past
# EXTERNAL_DIRECTORY_LIMIT it made the stage never reusable (BUILD-POOL-ARG-UNFINGERPRINTED-35: balmora's
# --npc-model-pool). Any argument naming the pool or a folder inside it counts as its token, never by content.
POOL_TOKEN = '{WORKSPACE}/cache/asset-pool-v1'
POOL_CONTENT = 'not hashed (content-addressed storage pool)'
# Worker counts (outputs do not depend on them), bookkeeping, and interpreter locations
# (the Python version and packages are fingerprinted themselves).
IGNORED_ENV = {'AMIWIND_BUILD_JOBS', 'AMIWIND_FINGERPRINT_JOBS','AMIWIND_INPUTS_LOCK', 'AMIWIND_PROFILE_SECTIONS', 'AMIWIND_COST_HISTORY', 'AMIWIND_PASS_CACHE',
               # the pre-flight's worker processes (tools/fingerprint_prefetch.py): the same keys either way
               'AMIWIND_PREFLIGHT_JOBS',
               'AMIWIND_BUILD_PROFILE', 'AMIWIND_PROFILE_INTERVAL', 'AMIWIND_BUILD_JOBS_FILE',
               'AMIWIND_BUILD_BUDGET', 'AMIWIND_ACTIVE_ENV', 'AMIWIND_PYTHON', 'AMIWIND_STAGE_TRACE',
               'AMIWIND_REBUILD_UNITS', 'AMIWIND_CACHE_FALLBACK', 'AMIWIND_SOURCE_COMMIT', 'AMIWIND_STORAGE_POOL',
               'AMIWIND_BUILD_RECIPE',
               # the selected master list (MASTERS_ENV): keyed through game_inputs for the stages that read it
               'AMIWIND_MASTERS',
               # how many small units go out in one pool task (build_parallel completed_map, BUILD-POOL-TINY-UNITS-48):
               # every unit's result is the same either way
               'AMIWIND_POOL_CHUNKS',
               # the CHIM stats' pool method (chim.stats, BUILD-STATS-SERIAL-36) and the over-budget naming method
               # (chim.budget_tiles.run_fitting, CHIM-BUDGET-RERUN-SERIAL-48): the same document and the same units
               # either way, only how the work is spread over the cores
               'AMIWIND_STATS_POOL', 'AMIWIND_BUDGET_RERUN',
               # how parallel_json hands its batches to the pool (BUILD-STATS-SERIAL-36): the same text either way
               'AMIWIND_JSON_POOL',
               # BUILD-IMAGE-UNDERUSED-32: the engine map limits audit on the pool or one by one, the layout plan's
               # file walk (os.walk or pathlib) and the room batch install's checks and copies: the same report,
               # plan and files either way
               'AMIWIND_MAP_LIMITS_POOL', 'AMIWIND_LAYOUT_WALK', 'AMIWIND_ROOM_INSTALL_THREADS',
               'AMIWIND_PREFLIGHT_METHOD',
               # the stair walk's reuse and its check sample: the same rows either way (stair_walk.walk_cache_mode)
               'AMIWIND_STAIR_WALK_CACHE', 'AMIWIND_STAIR_WALK_SAMPLE', 'AMIWIND_STAIR_WALK_REUSE',
               # what the stages print and when the builder's heartbeat speaks: logs only (build_profile.phase)
               'AMIWIND_LOG_LEVEL', 'AMIWIND_HEARTBEAT_SECONDS', 'AMIWIND_BUILD_EPOCH',
               # the host's UTC offset for the local clock in progress lines (build_progress.clock_text): logs only.
               # As a key it rebuilt the chim stage when the launcher did not pass it (the reuse plan) and would at
               # every summer-time change (+0300 -> +0200)
               'AMIWIND_LOCAL_UTC_OFFSET',
               # who wrote a stair-walk record (tools/stair_records.py): provenance, not an input
               'AMIWIND_RUN_NAME', 'AMIWIND_RUN_COMMIT', 'AMIWIND_RUN_VERSION', 'AMIWIND_AW_REQUEST',
               # who wrote any cache entry (tools/cache_provenance.py): provenance, not an input (CACHE-NO-PROVENANCE-36)
               'AMIWIND_RUN_JOB', 'AMIWIND_RUN_TOOLS_SHA256', 'AMIWIND_RUN_CHIM_VERSION', 'AMIWIND_RUN_WORLD_FORMAT',
               'AMIWIND_RUN_KIND',
               # how much free space the machine must have and the disk watch (tools/disk_need.py,
               # BUILD-DISK-NEED-UNKNOWN-52): machine settings, never an output's input
               'AMIWIND_MIN_FREE_GIB', 'AMIWIND_DISK_MARGIN_PERCENT', 'AMIWIND_DISK_WATCH',
               # the memory check of the first minute (tools/memory_need.py, BUILD-TESTER-32GB-OOM-67): a switch
               'AMIWIND_MEMORY_CHECK',
               # where the CHIM world stage holds its frames (tools/chim/frame_store.py, BUILD-CHIM-MAIN-MEMORY-46):
               # disk, intern or memory write the same world files
               'AMIWIND_CHIM_FRAMES', 'AMIWIND_CHIM_VALIDATE_FRAMES',
               # the folder of an early reader's copies (build_parallel.EARLY_READS, BUILD-ACTOR-LIBRARY-WAITS-REUSED-
               # TOWNS-72): the scheduler keeps that stage's result only when they are the bytes its dependencies write
               'AMIWIND_EARLY_INPUTS'}
SEPARATORS = '/' + os.sep
EXTERNAL_DIRECTORY_LIMIT = 512 * 1024 ** 2
SKIP_DIRECTORIES = {'.git', '__pycache__', 'out', 'tests', 'node_modules'}
SKIP_PREFIXES = ('docs/images/',)
SKIP_SUFFIXES = ('.md', '.pyc')
PYTHON_ROOTS = ('tools', 'src', '')
PATH_CALLS = {'Path', 'PurePath', 'PurePosixPath', 'joinpath', 'join', 'open', 'child_ci', 'exists', 'isfile', 'isdir'}
# Instrumentation modules: observability only (the profiler, its progress display, this
# module). Every stage imports them (through build_parallel) but they never change a stage's
# outputs (tests/test_build_profile.py checks that); they are left out of every fingerprint and
# not followed further, so a profiler or progress fix does not force a full rebuild. Explicit
# list, tested (tests/test_build_cache.py): add a module here only if it cannot change outputs.
# tools/unit_tree.py: the output-record hashes the stage cache computes (never a stage's outputs).
# tools/progress_line.py: the one form of the stages' progress lines (print only, never an output file).
# tools/cache_provenance.py: who/when/which version wrote a cache entry (CACHE-NO-PROVENANCE-36); it reads only
# the environment, never a repository file, and its statements in the cache writers are left out of every key
# (strip_provenance below).
# tools/resource_plan.py: the resource plan and the memory governor (how many units a pool keeps in flight, never what
# a unit computes or the order of any output; tests/test_resource_plan.py checks a governed map against the serial one).
# tools/pool_status.py, tools/stage_watch.py: the scheduler's live supervisor (queued and running units, cores used,
# worker shares lent to queued work, underuse warnings; BUILD-STAGE-ALLOWANCE-STUCK-43), never what a unit computes.
# tools/build_digest.py: the build summary's digest and build-summary.md (reads the run's records only).
# tools/code_key.py: the code keys of the per-unit caches and the trace that checks them (which units are reused,
# never what a unit computes; BUILD-CACHE-CLOSURE-WIDE-33).
INSTRUMENTATION_MODULES = frozenset({'tools/build_profile.py', 'tools/build_progress.py', 'tools/build_cache.py',
                                     'tools/unit_tree.py', 'tools/progress_line.py', 'tools/cache_provenance.py',
                                     'tools/resource_plan.py', 'tools/pool_status.py', 'tools/stage_watch.py',
                                     'tools/build_digest.py', 'tools/code_key.py',
                                     # the CHIM label's key line (BUILD-CHIM-LABEL-IN-KEYS-48): loaded only by this
                                     # module's key code; read in a stage, it refused 5 rc1 stages
                                     # (BUILD-REUSE-RC1-RECORDS-REFUSED-48)
                                     'tools/chim_compat.py',
                                     # engine C files counted by their use (BUILD-STAGE-KEY-ENGINE-HEADERS-54)
                                     'tools/engine_facts.py'})
OUTPUT_NEUTRAL = INSTRUMENTATION_MODULES
# Single functions that can never change a stage's outputs although they read files: the closure does not follow them
# (explicit list with the reason, tested in tests/test_build_cache.py; add one only if no output can depend on it).
# - tools/chim/regions.py converter_note: words of a CHIM regions preflight refusal (a refused build writes nothing);
#   it hashes the whole converter (chimport.code_identity: every file of tools/, src/ and config/), so every stage
#   that can reach the preflight keyed tools/release-files.json and the other files there, and a release file list
#   edit rebuilt the chim stage (BUILD-REUSE-KEYS-TOO-BROAD-35, v0.0.44-dev1 build try 2).
OUTPUT_NEUTRAL_UNITS = frozenset({('tools/chim/regions.py', 'converter_note')})
# Units that name repository scripts only in the command lines they write for someone else to run, never running one:
# the closure does not follow those names as a run of the script (its main() and everything it reaches). Each holds
# only while its module cannot start a process or load code by name (runs_no_files, read from the module's text every
# time: a module that gains a process call has its script names followed again). In every key form, stage keys
# included; SCRIPT_LABELS below is the other list, a later unit key rule for unit keys only. Explicit list with the
# reason, tested in tests/test_build_cache.py (ScriptLabelTests).
# - tools/macro_library.py Library._plan, <top> and lookbook_commands: the run plans of a sweep and of the look book
#   (Library._plan, a unit of its own in the stage forms, where Library is a plain class; <top> in forms 1 and 2,
#   where every class is import-time code; lookbook_commands) are command lines for the sweep runner and the person:
#   tools/engine_smoke.py, journey_smoke.py, lookbook.py. Followed as runs, tools/engine_smoke.py (its import-time code
#   runs exec) made the closure of tools/build_aga.py uncertain once its image step (stage_script_catalogue,
#   DBG-SCRIPT-MENU-PLAYTHROUGH-76) imported the macro library, so every stage the script runs read every file and
#   every AMIWIND_* setting (the v0.0.76-dev3 line, gate 18213). The image step now reads the library through
#   CatalogueLibrary, which reaches no run plan (BUILD-AGA-KEY-UNCERTAIN-SCRIPT-CATALOGUE-76); the labels keep every
#   other reader of the Library certain.
RUN_PLAN_LABELS = frozenset({('tools/macro_library.py', 'Library._plan'), ('tools/macro_library.py', '<top>'),
                             ('tools/macro_library.py', 'lookbook_commands')})
# Lists of repository files that their module only hashes, byte for byte (GAME-MAP-KEY-FOLLOWS-CLI-DEFAULT-77): in a stage
# key every file such a list names counts whole, as a data file, and a script it names is not followed as a run. What the
# module really imports or runs is followed from the imports and the runs themselves. Whole means by its bytes, as the list's
# own hash has it: a content-keyed reader (CONTENT_KEYED_READERS) the list names counts by its bytes too, not as its fixed
# text (hashed_files). An entry holds only while the list is read by nothing but one function that hashes what it names
# (hashes_only, read from the module's text every time).
# Explicit list with the reason, tested in tests/test_build_cache.py (HashedListTests).
# - tools/game_map.py CODE: the code the game map is made with, whose bytes are in the map's own key (code_digest).
#   Followed as runs, tools/world_mechanisms.py came with its main(), whose --features default names
#   docs/mwscript-features.json, a page's data no map reads: an edit of it rebuilt the map stage (v0.0.77, v0.0.78-dev4).
#   And an edit of a listed file outside the functions the map reaches changed the map's own key, not the stage's.
HASHED_LISTS = frozenset({('tools/game_map.py', 'CODE')})
# Content-keyed readers (BUILD-UNIT-KEYS-REACH-64): modules whose output is keyed by its content, never by their code.
# The merging reader (src/mwad/masters.py) hands every reader the base game file itself when only the base game is
# selected (byte for byte, tests/test_mwad_masters.py) and the merged master of the selected layers otherwise; the
# layered archive reader (src/mwad/archives.py) hands out the base archive alone, or the layers' files over it. What
# they hand out is keyed as content: the game input files and the selection in the stage keys (game_inputs, the
# load order) and in the unit keys (pass_cache.game_data_digest: the input lock, and with layers the selection, the
# merged master's SHA-256 and the archive files the layers replace). Their code was in every key that reaches them:
# about 20 unit caches, the CHIM mesh units and most stages, so a reader edit with the same output rebaked every unit
# (the v0.0.66-dev1 build: 1,769 room residents again, about 7 h). They stay in the reach (the AMIWIND_* names they
# read, the coverage and trace checks); each counts in a key as the fixed text below, never as its code. A change of
# what such a module hands out for the same inputs needs the text below changed (a new form), as masters.FORMAT says.
# Explicit list, tested (tests/test_content_keyed_readers.py); add a module only when its output is keyed this way.
CONTENT_KEYED_READERS = {
    'src/mwad/masters.py': 'content-keyed reader: the merged master of the selected masters (aw-merged-master-1)',
    'src/mwad/archives.py': 'content-keyed reader: the archives of the selected masters (layered-archives-1)',
}


def content_keyed_value(path, enabled=True):
    """The fixed key text of a content-keyed reader PATH (CONTENT_KEYED_READERS), or None (hash its code)."""
    return CONTENT_KEYED_READERS.get(path) if enabled else None


# Row-carried tables (BUILD-VISUAL-RECIPES-LAYER-ROWS-KEY-67): a data table that a cache's worker reads only through
# named consumer functions whose results the unit's own inputs already hold. The table leaves that cache key's sources
# (entry_digest), so a row the unit never reads re-keys nothing, and the rows it does read re-key it through its inputs.
# {(entry module, worker function): {table: rule}}; a rule names the table's reader module ('module' as imported,
# 'reader' as a repository path), the reader's units the reach may run ('reads') and the only reached units outside the
# reader that may import it or name the table ('consumers'). The rule holds only while the reach is exactly that
# (row_carried): any other reader unit or consumer in the reach, a broken module, or an uncertain reach counts the table
# whole again, as before. Explicit list, tested (tests/test_row_carried_tables.py).
# - The CHIM area source catalogue (tools/chim/source_units.py, unit cache chim-area-source) keys import_town.collect.
#   Of config/visual-recipes.json, collect reads only the fixed visibility state of the cells in the area's source
#   radius, through import_town.fixed_visibility_cells (visual_recipes.cell_settings). That function's result is the
#   receipt's "fixed_visibility_cells" (import_town.source_receipt), and the area's own cell row is in its settings
#   (chim.regions.frame_settings), both in the unit's inputs. Keyed whole, the three lines of cell 10,1 re-keyed all
#   2,496 stored areas of the base world, Mournhold, Solstheim and its sea (v0.0.72-dev2 check); now only the areas
#   whose radius holds the cell.
ROW_CARRIED_TABLES = {
    ('tools/import_town.py', 'collect'): {
        'config/visual-recipes.json': {
            'module': 'visual_recipes', 'reader': 'tools/visual_recipes.py',
            'reads': frozenset({'<top>', 'load_recipes', 'cell_settings'}),
            'consumers': frozenset({('tools/import_town.py', 'fixed_visibility_cells')}),
        },
    },
}
# The second form: readers inside the module the worker itself is in (UNIT-KEY-WHOLE-FILE-63). The room roof table
# (config/collision-room-roof.json, ROOM-PYLON-ROOF-48) is read by prepare_area.room_roof_meshes, which only
# prepare_area.interior_visual_profile asks, and only whether the one model it is given is listed; the room converters
# ask that about each model their room places (prepare_area.build_room, the room unit interior-room, and
# chim_room_batches.build_shell, interior-room-chim). The reader is the worker's own module, which the form above leaves
# out of its consumer check and holds to the reader units in 'reads', so it never held, and the room keys counted the
# whole file: any edit of the table, its survey notes included, re-keyed every room (1,120 in the CHIM room stage). In
# this form the rule names, for each module-level name the table's rows pass through ('held'), the only units that may
# name it, and the readers' use is pinned: room_roof_meshes's code as the rule was written for it ('code', its text
# without the docstring), interior_visual_profile asking only `<its model> in room_roof_meshes()`, and each converter
# asking only about `'meshes/' + ref['model'].replace('\\', '/').lower()` for the refs it chose from its cell
# (select_geometry, leave_out_liquids). A unit's inputs then carry the listed meshes its room places when they differ
# from those it placed of the rows the table had when the room keys last counted it whole ('recorded_rows';
# prepare_area.room_roof_inputs, every placement of the cell counted, so never fewer), and the key counts the table as
# the value it had then ('recorded'), so every room stored while the table had those bytes keeps its key, a mesh newly
# listed or left out re-keys only the rooms that place it, and an edit that changes no listed mesh re-keys none. The
# rule holds only while the reach is exactly that (reader_rows_hold): any other unit naming a held name, the table or
# the module whole, a changed reader, another question asked, a broken module or an uncertain reach counts the table's
# bytes again, as before; so does every stage key (form 3) and every unit key form before the constant-named tables.
# 'recorded': the SHA-256 of the table's bytes, git blob bdc2f394ad, its text since 735c35fbb (the v0.0.76-dev4 line)
# and at the v0.0.77-dev1 build's commit 67909ec and the v0.0.77-dev2 line, the value the room keys of that build
# counted it by; 'recorded_rows': its 'meshes' then, as room_roof_meshes gives them. Tested
# (tests/test_room_roof_rows.py).
ROOM_ROOF_TABLE = 'config/collision-room-roof.json'
ROOM_ROOF_ROWS = {
    'module': 'prepare_area', 'reader': 'tools/prepare_area.py', 'constant': 'ROOM_ROOF_TABLE',
    'reads': frozenset({'room_roof_meshes', 'interior_visual_profile'}),
    'consumers': frozenset({('tools/prepare_area.py', 'build_room'), ('tools/chim_room_batches.py', 'build_shell')}),
    'held': {
        'ROOM_ROOF_TABLE': frozenset({('tools/prepare_area.py', 'room_roof_meshes')}),
        '_ROOM_ROOF': frozenset({('tools/prepare_area.py', 'room_roof_meshes')}),
        'room_roof_meshes': frozenset({('tools/prepare_area.py', 'interior_visual_profile')}),
        'interior_visual_profile': frozenset({('tools/prepare_area.py', 'build_room'),
                                              ('tools/chim_room_batches.py', 'build_shell')}),
    },
    'loader': 'room_roof_meshes',
    'code': '2de70ae6a4eb3666f75cf7cea8950bcf5d30e81e0ee81ea925df0b47f9873a30',
    'asker': 'interior_visual_profile',
    'asked': "'meshes/' + ref['model'].replace('\\\\', '/').lower()",
    'chosen_by': frozenset({'select_geometry', 'leave_out_liquids'}),
    'recorded': '192b7c3bd98c3100bbb69ea60ec9dddab317c021fa2b3c21851eb1f1121b8176',
    'recorded_rows': frozenset({
        'meshes/x/ex_stronghold_pylon01.nif', 'meshes/x/ex_strongruin_fort05.nif', 'meshes/x/ex_dwrv_bridge00.nif',
        'meshes/x/ex_dae_molagbal.nif', 'meshes/x/ex_dae_mehrunesdagon.nif', 'meshes/x/ex_dae_pillar_03.nif',
        'meshes/x/ex_dae_azura.nif', 'meshes/x/ex_redwall_b_01.nif', 'meshes/x/terrain_volcano.nif',
        'meshes/x/ex_vivec_h_15.nif', 'meshes/x/ex_dwrv_bridge10.nif'}),
}
ROW_CARRIED_TABLES[('tools/prepare_area.py', 'build_room')] = {ROOM_ROOF_TABLE: ROOM_ROOF_ROWS}
ROW_CARRIED_TABLES[('tools/chim_room_batches.py', 'build_shell')] = {ROOM_ROOF_TABLE: ROOM_ROOF_ROWS}


def function_code(source, name):
    """SHA-256 of the top-level function NAME of the module text SOURCE as code (ast.unparse, its docstring left out),
    or None when SOURCE does not parse or defines NAME otherwise than once (ROOM_ROOF_ROWS 'code')."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    found = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
             and node.name == name]
    if len(found) != 1 or _bindings_of(tree, name) != 1:
        return None
    node = found[0]                     # the tree is this call's own: its docstring is left out in place
    body = node.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        node.body = body[1:] or [ast.Pass()]
    return hashlib.sha256(ast.unparse(node).encode('utf-8')).hexdigest()


def _asks_membership(function, loader):
    """True when every use of the name LOADER in FUNCTION (an ast function) is `<its first parameter> in LOADER()`."""
    arguments = function.args.posonlyargs + function.args.args
    if not arguments:
        return False
    first = arguments[0].arg
    allowed = set()
    for node in ast.walk(function):
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.In) \
                and isinstance(node.left, ast.Name) and node.left.id == first:
            call = node.comparators[0]
            if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == loader \
                    and not call.args and not call.keywords:
                allowed.add(id(call.func))
    for node in ast.walk(function):
        if isinstance(node, ast.Name) and node.id == loader and id(node) not in allowed:
            return False
        if isinstance(node, ast.arg) and node.arg in (first, loader) and node is not arguments[0]:
            return False                # the parameter or the loader rebound inside
    return all(not (isinstance(node, ast.Name) and node.id == first and isinstance(node.ctx, (ast.Store, ast.Del)))
               for node in ast.walk(function))


def _own_nodes(function):
    """{id(node): parent} of the nodes of FUNCTION's own scope (an ast function): every node in it but the bodies,
    arguments and decorators of a function, lambda or class it defines (each of those nodes itself is in)."""
    parents, todo = {}, [(child, function) for child in ast.iter_child_nodes(function)]
    nodes = []
    while todo:
        node, parent = todo.pop()
        parents[id(node)] = parent
        nodes.append(node)
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            todo.extend((child, node) for child in ast.iter_child_nodes(node))
    return nodes, parents


def _binds(node, name):
    """True when NODE (one node of a scope) binds NAME there: a stored or deleted name, an import, an exception
    handler's or a match pattern's name, a global or nonlocal statement, a definition."""
    if isinstance(node, ast.Name):
        return node.id == name and isinstance(node.ctx, (ast.Store, ast.Del))
    if isinstance(node, ast.alias):
        return (node.asname or node.name.split('.')[0]) == name
    if isinstance(node, ast.ExceptHandler):
        return node.name == name
    if isinstance(node, (ast.MatchAs, ast.MatchStar)):
        return node.name == name
    if isinstance(node, ast.MatchMapping):
        return node.rest == name
    if isinstance(node, (ast.Global, ast.Nonlocal)):
        return name in node.names
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return node.name == name
    return False


def _asks_placed_models(function, asker, asked, chosen_by, module):
    """True when FUNCTION (an ast function) asks ASKER (of MODULE, the module name it is imported from: bound in
    FUNCTION, if at all, only by `from MODULE import ASKER`) only in its own scope, as ASKER(<name>, ...) inside a loop
    `for ref in refs` (ref bound nowhere else in it), with that name bound last before the call, in the same loop body,
    to the expression ASKED (its text as ast.unparse gives it), and binds refs only to the refs one of CHOSEN_BY returns
    (`refs, omitted = ...`) or to some of the same refs (`[r for r in refs ...]`, `[dict(r, ...) for r in refs]`, no
    model given): the refs of a room are chosen from its cell's placements, so the models it asks about are some of the
    models its cell places."""
    nodes, parents = _own_nodes(function)
    own = {id(node) for node in nodes}
    calls = [node for node in nodes if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and node.func.id == asker]
    if not calls or any(isinstance(node, ast.Name) and node.id == asker and not any(node is c.func for c in calls)
                        for node in ast.walk(function)):
        return False                    # asked nowhere, asked in a scope of its own, or used as a value
    for node in nodes:
        if _binds(node, asker):
            source = parents.get(id(node))
            if not (isinstance(node, ast.alias) and node.name == asker and node.asname in (None, asker)
                    and isinstance(source, ast.ImportFrom) and not source.level and source.module == module):
                return False
    parameters = {argument.arg for argument in ast.walk(function.args) if isinstance(argument, ast.arg)}
    if parameters & {'ref', 'refs'} or any(isinstance(node, (ast.Global, ast.Nonlocal)) for node in nodes):
        return False

    def binds_in(statements, name):
        return any(_binds(n, name) for statement in statements for n in ast.walk(statement) if id(n) in own)
    for call in calls:
        if not call.args or not isinstance(call.args[0], ast.Name) or any(
                isinstance(argument, ast.Starred) for argument in call.args) or call.args[0].id in parameters:
            return False
        name = call.args[0].id
        # the nearest loop around the call that binds ref, and the statement of its body that holds the call
        node, loop, statement = call, None, None
        while id(node) in parents:
            parent = parents[id(node)]
            if isinstance(parent, (ast.For, ast.AsyncFor)) and any(node is s for s in parent.body) and any(
                    _binds(n, 'ref') for n in ast.walk(parent.target)):
                loop, statement = parent, node
                break
            node = parent
        if loop is None or not (isinstance(loop.target, ast.Name) and loop.target.id == 'ref'
                                and isinstance(loop.iter, ast.Name) and loop.iter.id == 'refs'):
            return False
        if binds_in(loop.body + loop.orelse, 'ref'):
            return False                # ref bound again inside the loop
        at = next(i for i, s in enumerate(loop.body) if s is statement)
        earlier = [i for i in range(at) if binds_in([loop.body[i]], name)]
        if not earlier or binds_in(loop.body[earlier[-1] + 1:at + 1], name):
            return False
        bound = loop.body[earlier[-1]]
        if not (isinstance(bound, ast.Assign) and len(bound.targets) == 1 and isinstance(bound.targets[0], ast.Name)
                and bound.targets[0].id == name and ast.unparse(bound.value) == asked):
            return False
    for node in nodes:
        if not _binds(node, 'refs'):
            continue
        statement = parents.get(id(node))
        if isinstance(statement, ast.Tuple):
            statement = parents.get(id(statement))       # (refs, omitted) = ...
        target = statement.targets[0] if isinstance(statement, ast.Assign) and len(statement.targets) == 1 else None
        if isinstance(target, ast.Tuple) and len(target.elts) == 2 and target.elts[0] is node:
            value = statement.value
            if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id in chosen_by:
                continue
            return False
        if target is not node or not isinstance(statement.value, ast.ListComp):
            return False
        comprehension = statement.value
        generator = comprehension.generators[0] if len(comprehension.generators) == 1 else None
        if generator is None or not isinstance(generator.target, ast.Name) or not (
                isinstance(generator.iter, ast.Name) and generator.iter.id == 'refs'):
            return False
        element, each = comprehension.elt, generator.target.id
        if isinstance(element, ast.Name) and element.id == each:
            continue                    # some of the same refs
        if not (not generator.ifs and isinstance(element, ast.Call) and isinstance(element.func, ast.Name)
                and element.func.id == 'dict' and len(element.args) == 1 and isinstance(element.args[0], ast.Name)
                and element.args[0].id == each
                and all(keyword.arg not in (None, 'model') for keyword in element.keywords)):
            return False
    return True


def _unit_reads_table(facts, module, table):
    """True when a unit's FACTS import MODULE (any form) or name the file TABLE (a constant or a path)."""
    for name, _, names in facts.get('imports') or ():
        if name == module or name.endswith('.' + module) or module in (names or ()):
            return True
    if any(name == module or name.endswith('.' + module) for name in facts.get('dynamic_imports') or ()):
        return True
    return _unit_names_file(facts, table)


def _unit_names_file(facts, path):
    """True when a unit's FACTS name the file PATH by its base name (a constant or a path)."""
    base = path.rsplit('/', 1)[-1]
    return any(base in str(text) for text, _ in facts.get('constants') or ()) or \
        any(base in str(text) for text, _ in facts.get('paths') or ())


# Input-carried code (BUILD-UNIT-KEYS-REACH-64, its v0.0.72-dev3 sighting): code a unit's worker runs only for a choice
# the unit's inputs carry. The actor reduction methods (tools/seam_methods.py with config/actor-reduction-methods.json,
# MESH-SEAM-METHOD-62) and the outer-measures reducer (tools/outer_reduce.py) run in an NPC appearance, a creature model
# or a room resident only when the model's method is not method 1 (today's reduction, the default):
# skeletal_actor.skeletal_from_shapes runs their code only in its branches for the other methods, and
# skeletal_actor.skeletal_resident and creature_tables.model only ask seam_methods.reducer_for which method a model
# takes. The inputs of those unit caches carry the choice whenever it is not method 1 (seam_methods.unit_inputs: the
# reducer, the digest of the whole reach with the method code counted, and the settings that reach reads), so a
# method-1 unit's key leaves out the method code, the method file and the settings only they read, and a unit of
# another method still holds all of it. Counted whole, the methods 5 and 6 (v0.0.72-dev3) re-keyed all 530 NPC
# appearances, 95 creature models and 2,324 residents, whose default bake they do not change: 3 appearances, 3 creature
# models (both creature routes) and 2 residents of two stages baked byte for byte the same with the code before the
# methods and after. {rule: {'entries': the unit workers (repository path, function) whose reach it narrows,
# 'modules': {repository path: module name} left out of that reach, 'tables': data files only those modules read,
# 'consumers': the only reached units outside them that may import them or name a table}}. The rule holds only while
# the reach is exactly that (input_carried): any other reached unit that imports a module of the rule or names one of
# its tables, a broken module or an uncertain reach keeps the whole reach, as before. It narrows the unit keys, the
# settings they count and the code a cache hit names in a stage's trace; a stage key still counts the method code
# through the stage's own reach (its pool runs the workers). Explicit list, tested (tests/test_input_carried_code.py).
INPUT_CARRIED_CODE = {
    'actor reduction method': {
        'entries': frozenset({('tools/npc_library.py', 'bake_standing'), ('tools/creature_library.py', '_unit'),
                              ('tools/prepare_area.py', 'build_resident'),
                              ('tools/prepare_area.py', 'publish_resident')}),
        'modules': {'tools/seam_methods.py': 'seam_methods', 'tools/outer_reduce.py': 'outer_reduce'},
        'tables': frozenset({'config/actor-reduction-methods.json'}),
        'consumers': frozenset({('tools/skeletal_actor.py', 'skeletal_from_shapes'),
                                ('tools/skeletal_actor.py', 'skeletal_resident'),
                                ('tools/creature_tables.py', 'model')}),
    },
}
# Nested key code (UNIT-KEY-WHOLE-FILE-63, its v0.0.76-dev2 sighting; BUILD-UNIT-KEYS-BY-INPUT-BYTES-76): a function that
# only makes the key of a cache nested inside a unit's bake, never anything the unit's bake outputs. npc_lod.code_identity
# is the key of the resident asset pool (npc_lod._pool hands it to FileCache as its 'code' and does nothing else with
# it): the source text of sixteen whole modules (inspect.getsource) and two tables. Its bare uses of those modules made
# the walk take every function of each of them into every resident key, prepare_scenery.export_refs included, though
# a resident bake runs only what its own calls reach (which the key still follows). In v0.0.76-dev2 an edit to export_refs alone re-keyed every resident: 318 of 318 re-made residents came out
# byte for byte as stored, from the same inputs (the comparison of the dev2 build's units with the stored ones). A pool
# hit is what that same code makes, since the pool's own key holds it whole, so the unit key needs only the code the
# unit runs. {(repository path, unit): the only reached units that may name it}. The rule holds only while no other
# reached unit names it (nested_key_stop); a unit key leaves it out (forms 1 and 2, SourceIndex nested_keys); a stage key
# keeps it (form 3), so the code a cache hit names in a stage's trace (pass_cache.covered_lines) and the settings a unit
# key counts (unit_store.unread_settings) stay as they were. The units stored under the earlier form are found under it
# (OLDER_UNIT_KEY_FORMS) and stored again under the new key, so no unit is made again for the change. Explicit list,
# tested (tests/test_nested_key_code.py).
NESTED_KEY_CODE = {
    ('tools/npc_lod.py', 'code_identity'): frozenset({('tools/npc_lod.py', '_pool')}),
}
# The keys units were stored under while the nested key code was followed, for the builds whose units are still worth
# finding: {form label: {(repository path, function): (its entry digest now, its entry digest then)}}, the form label as
# OLDER_UNIT_KEY_FORMS names it (nested_keys=label). An entry whose digest in this checkout (the nested code left out) is
# the recorded one runs exactly the code it ran then, and its digest in that form is the one it had then; any other
# entry keeps its digest of this checkout, so the form finds nothing else. Recorded here, in a module that counts in no
# key, so a row re-keys no stage (a unit_store LEGACY_SOURCES row counts in every stage that reaches unit_store).
# Worked out in the container with this key code, entry by entry (prepare_area.publish_resident does not reach
# npc_lod, so it has the same digest in both forms): the resident workers' digests with code_identity left out are the
# same on the v0.0.76-dev1 build source (d1be9475), the v0.0.76-dev2 build source (84e7854a) and the v0.0.76-dev3 line
# (03302be95), and with it followed they give the keys the v0.0.76-dev2 build stored its residents under (f03dbaa9,
# from the build's provenance records) and those the v0.0.73-dev6 builds stored theirs under, which the v0.0.76-dev1
# build reused (b31fe106). The dev2 build made 318 residents again under its new key, and all 318 came out byte for
# byte as the ones stored under the dev1 key, from the same inputs.
NESTED_KEY_RECORDED = {
    # the keys of the v0.0.76 release build (5f696ee; UNIT-CACHE-SCRIPT-KEY-MISSES-BAKE-CODE-77): the shared animation
    # table cache (skeletal_actor.cached_table) was keyed on skeletal_actor.py as a script, its import-time code only,
    # so an edit to stick_table would have handed every skeletal bake its stored table, built by the earlier code. It
    # is keyed on the code that builds a table now (stick_table's reach and npc_geometry's import-time code, where the
    # Skeleton class lives). The line that opens that cache is in the reach of every bake that plays a table: of the
    # NPC appearances, creature models, residents and outer-hull rows the line alone moved the key (their reach differs
    # from the release build's in that unit of tools/skeletal_actor.py only, the settings they count are the same;
    # worked out in the container on the dc3173656d tree and on this change). cached_table hands those bakes the bytes
    # its build makes or the stored ones, and the stored tables are what the code builds now: the two records were
    # stored by v0.0.69-dev6 (d1d1dde), the from-scratch builds of v0.0.71 (0978884) and v0.0.72 (1a669e3) made the
    # same bytes again (outputs 766a2112, fd557dc9), and stick_table's reach and the Skeleton class with the code it
    # reads (blend_keys, quat_matrix, prepare_scenery.nif_reader and bsa_read, nif_common's root rules) have the same
    # text in every build source from d1d1dde to dc3173656d. So a unit stored under the release build's key is the unit
    # this code makes; each entry's digest in this form is recorded with the one the release build stored under (the
    # resident key's publish_resident too, unchanged, so the form gives the whole key). Any further edit of their reach
    # gives today's digest. The 4 creature models of another reduction method carry the whole reach in their inputs
    # (seam_methods.unit_inputs) and are made again.
    'recorded v0.0.76': {
        ('tools/npc_library.py', 'bake_standing'): (
            'ea489041df4476d5e71ab8d6fa12be869f678c886e09bdffb55fffe1ba58eef8',
            '930d0c4aabec7c807bdb3c9b90df902f9d6a963e3142efe5dde3f4735ffa5839'),
        ('tools/creature_library.py', '_unit'): (
            '53ce9a97ab2b212c6eed644a15f70498f5cb252508bfe242afe8f758f68ddd19',
            'd6dc6c20057171073d488813b2e5285dfc75be2db00eb5d7b71fc6cbd121ea83'),
        ('tools/prepare_area.py', 'build_resident'): (
            '3f7630bc744ae6c65532923fccef42e298eab1b795ad0853bc4caa270b9e14ec',
            'ffe8e402ed85c8d15ccdb739946d387bca570baba545785acc90c683246db4c1'),
        ('tools/prepare_area.py', 'publish_resident'): (
            '6e6820b6931bb8da224d12752582e6e2593d599dc384e7a5476bcc77d80edaa3',
            '8a26ae3eb6f3b14bfd94bfc5ee98b83bd75ab46fcc42d692bca3a03081de8f91'),
        ('tools/actor_hull_check.py', 'measure_task'): (
            'c9701fcbd4688884dde5efa56a985cd66b8501e364910bb446537161ba2b9d41',
            'a64812893ed034267ce573424eb68cddccd096d27c11b467445541be9afd6c36'),
    },
    # the keys of the v0.0.76-dev3 line (the nested code left out, as now): no entry had another digest, so the form
    # gives every unit the key it had there before LATER_UNIT_KEY_RULES (OLDER_UNIT_KEY_FORMS)
    'recorded v0.0.76-dev3': {},
    'recorded v0.0.76-dev2': {
        ('tools/prepare_area.py', 'build_resident'): (
            '17c03ede296059c839d93fe8f0aa82fc8684b8f49de264895246af6c449b57c9',
            'fd0b8c65a52328734e1f0dca8616cc8ac9b18238f50c5dcdcb860c3c08af225f'),
    },
    'recorded v0.0.76-dev1': {
        ('tools/prepare_area.py', 'build_resident'): (
            '17c03ede296059c839d93fe8f0aa82fc8684b8f49de264895246af6c449b57c9',
            '5932bffb412431b709b91355870733551bebe59a4d5c34d46c32cb0640dacb89'),
    },
}


def _unit_names_unit(symbols, facts, path, module, unit):
    """True when a reached unit (FACTS of a unit of PATH, SYMBOLS its module's) names the top-level UNIT of MODULE:
    by its own name in MODULE itself, by a name bound to it (from MODULE import UNIT, any alias), or as MODULE.UNIT
    through a module binding. Matched by the module's last name, so a module of that name elsewhere counts too: it can
    only keep the rule from holding."""
    stem = module.rsplit('/', 1)[-1][:-3] if module.endswith('.py') else module.rsplit('/', 1)[-1]
    head = unit.split('.')[0]

    def binding(name):
        return facts['bindings'].get(name) or symbols['bindings'].get(name) or symbols['fallback'].get(name)

    def is_module(name):
        return name == stem or name.endswith('.' + stem)

    for name in set(facts.get('names') or ()) | set(facts.get('whole') or ()):
        if path == module and name == head:
            return True
        bound = binding(name)
        if bound is None:
            continue
        if bound[0] == 'module' and is_module(str(bound[1])):
            return True                 # the module used as a value: any of its units
        if bound[0] == 'from' and str(bound[3]) == head and is_module(str(bound[1])):
            return True
        if bound[0] == 'from' and is_module(str(bound[1]) + '.' + str(bound[3])):
            return True                 # the module itself bound by a from-import
    for name, chain in facts.get('attributes') or ():
        bound = binding(name)
        if bound is None or not chain:
            continue
        if bound[0] == 'module' and is_module(str(bound[1])) and chain[0] == head:
            return True
        if bound[0] == 'from' and is_module(str(bound[1]) + '.' + str(bound[3])) and chain[0] == head:
            return True
    return False


def whole_reach(entries, root=None):
    """(code digest, {AMIWIND_* setting: value or None}, trace lines) of the whole reach of ENTRIES [(path,
    function)], the code their unit inputs may carry (INPUT_CARRIED_CODE) counted: what the inputs of a unit that runs
    that code hold (seam_methods.unit_inputs). The digest is the unit key pass_cache.source_digest gave the same
    entries before that code left it (its key form, the content-keyed readers, its neutral files), the settings as
    actor_units.reach_environment reads them, the lines as pass_cache.covered_lines writes them into a stage's trace
    (so a stage that took such a unit from the cache names the whole reach as used). Here, not in the cache modules:
    this module counts in no key, so the unit inputs' code moves no stage key."""
    import pass_cache
    from build_scratch import ENV as SCRATCH_ENV
    root = Path(root) if root else pass_cache.ROOT
    exclude = pass_cache.PASS_KEY_NEUTRAL
    # the key form those entries had then: an engine folder a header reader names counted whole (ENTRY_ENGINE_READ),
    # and so every later rule as then (a script label followed, SCRIPT_LABELS)
    index = SourceIndex(root, top_format=pass_cache.PASS_KEY_FORM, entry_engine=False)
    stage = SourceIndex(root, top_format=STAGE_TOP_FORMAT)
    stage._files = index.files            # the same checkout: its file hashes once
    parts, keyed = [], []
    for path, function in entries:
        path = Path(path).resolve()
        value, _, uncertain = index.entry_digest(path, function, exclude, carried=False)
        parts.append([str(path.name), function, value, uncertain])
        keyed.append((path.relative_to(root.resolve()).as_posix(), function))
    python, data, uncertain, names, units = stage.keyed_coverage(keyed, carried=False)
    if uncertain or ENV_ANY in names:
        names = {key for key in os.environ if key.startswith(ENV_PREFIX)}
    settings = {key: os.environ.get(key) for key in sorted(names) if key not in IGNORED_ENV and key != SCRATCH_ENV}
    lines = []
    for path in sorted(stage.files if uncertain else python | data):
        if path in exclude:
            continue
        reached = None if uncertain else units.get(path)
        if path.endswith('.py') and path not in data and reached:
            lines += ['@%s\t%s' % (path, unit) for unit in sorted(reached) if not unit.startswith('<')]
            lines.append('@%s\t<module>' % path)
        else:
            lines.append('=' + path)
    code = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
    return code, settings, sorted(set(lines))


# Entry-keyed tables (UNIT-KEY-WHOLE-FILE-63, BUILD-UNIT-KEYS-REACH-64): a per-model data table that only its reader
# module loads, and whose rows only the bake of that model reads. The gallery quality profiles
# (config/gallery_model_quality.json) are loaded by tools/prepare_gallery.py quality_profiles, a cached function whose
# decorator makes it import-time code, so every key that imports the module for anything (npc_seam_audit's catalogue,
# mesh_seam_check's creature_shapes) counted the whole table; and tools/gallery_cache.py names the module's file as a
# label (CONVERTER_ENTRY, a selection's start, never run), which the reach follows as a script run into main(). One
# changed profile (the cliff racer's) re-keyed every resident, player view part, item model and NPC appearance, which
# never read a profile (the v0.0.72-dev7 racer check). The table now leaves a key whose reach holds no reader of it,
# decided from the code itself, never from a list of the readers (entry_table_left): the reader module's own functions
# that read it (they name the table, or call one that does, worked out from the module's text), and in every other
# reached unit any import of one of them, of the module whole, by star or by a computed name, any name of the table or
# of a folder or pattern that holds it (_match_data, unit by unit), and any naming of the reader's file as a script
# but the declared labels, each in a module that cannot start a process or load code by name. The table stays whole
# when the reach is uncertain, a module is broken, the reader is the script itself, the reader module looks names up at
# run time or reads the table at import, or any one of those holds. A unit cache whose worker reads only the row of the
# model a unit bakes keeps the table out too, when its inputs carry that row ('carried': the worker entry, the reader
# units in its reach, each reading only READER().get(ARG) with ARG one of 'entry_args'; actor_units.profile_inputs).
# Explicit rules, tested (tests/test_entry_keyed_tables.py).
PROFILE_TABLE = 'config/gallery_model_quality.json'
ENTRY_KEYED_TABLES = {
    PROFILE_TABLE: {
        'reader': 'tools/prepare_gallery.py',
        'labels': frozenset({('tools/gallery_cache.py', '<top>')}),
        'carried': {
            ('tools/creature_library.py', '_unit'): frozenset({
                ('tools/creature_library.py', 'bake_kf'), ('tools/creature_residents.py', 'bake_task'),
                ('tools/creature_tables.py', 'library_unit')}),
        },
        'entry_args': frozenset({"normpath(app['mesh'])", 'normpath(mesh)'}),
        # The file's SHA-256 when the keys that counted it whole were last written (the v0.0.72-dev7 run, 6d65849, the
        # value its stage keys recorded), and the SHA-256 of each of its rows then (pass_cache.input_digest). A unit
        # stored then is looked up with the table counted as that value (entry_tables 'recorded'); a creature model's
        # inputs carry its row only when the row differs from that row (actor_units.profile_inputs), so a unit whose
        # inputs carry none was made from the row it has now, whichever form stored it.
        'recorded': '725d53a0965602f71afb8982b7967e5c7347e9a14245419694739b666c038673',
        'recorded_rows': {
            'r/ashvampire.nif': 'e917407a45a589444c97ca416aaa2d968f186b2d9a4f3cb9938f47970bf3f570',
            'r/byagram.nif': 'f574deebb04ba0e631caf1b15269f741b306b624ff47216a0a4de8e371e5c2ef',
            'r/cliffracer.nif': '11c7e1aa3d3183fd85c4b975098bde16966acb3aa95491698cb29774f938a891',
            'r/dagothr.nif': '26335a5baaefb11ba899f2db65c5a6a0aaf83341ffc8a86a3681486aa2b75cf9',
            'r/kwama queen.nif': '2424c505aac8c781b032e779bd61f57cd12acd6e95e0f14805c6ca23de1e25fb',
            'r/lordvivec.nif': 'ac1819c17ef54253e806eebb8fef466b51a5ff821c77bda007b57bf4fb782797',
        },
    },
}
# The older forms of the unit and pass cache keys (pass_cache.previous_digests): on a miss each is worked out on this
# checkout and looked up, and a hit is stored again under the current key. Each is the key options of one change of the
# key rule, with the rules that held when its keys were written: form 1 (BUILD-PASS-KEY-OVERBROAD-36), the content-keyed
# readers counted as code (BUILD-UNIT-KEYS-REACH-64), the entry-keyed tables counted whole (UNIT-KEY-WHOLE-FILE-63; every
# key before it, the two above included). A unit found under one was made from the files its reach keyed then, each
# exactly as it is now. The last form counts each entry-keyed table that a key leaves out as the value the keys last
# counted it by (ENTRY_KEYED_TABLES 'recorded'): a unit found so was made from the code it has now and that table, which
# no unit of its reach reads but for the rows its inputs carry (a creature model's inputs carry any row that changed
# since, actor_units.profile_inputs), so one changed profile re-keys only the units whose own row changed, also before
# any unit was stored under the current key. The nested key code followed (NESTED_KEY_CODE, nested_keys False) is
# every key before UNIT-KEY-WHOLE-FILE-63's v0.0.76-dev2 sighting, the forms above it included; the two recorded forms
# after it are those keys as two builds had them (NESTED_KEY_RECORDED), found while the code the unit runs is the same.
# The list lives here, in a module that counts in no key, so adding a form re-keys no stage.
# The rules made after them (LATER_UNIT_KEY_RULES) are read in every form here as its keys had them (SourceIndex resolves
# them): so each form keeps its digests, and a key that a later rule moves is found under the form that gave its
# earlier value. The form before the last is the key of the v0.0.76-dev3 line, the nested key code left out and every
# later rule as it was then (NESTED_KEY_RECORDED 'recorded v0.0.76-dev3', no entry recorded otherwise): the key a later
# rule's unit had before it, also where the unit runs nested key code (the residents), which the forms before it do not
# give. The last form gives the bakes that play the shared animation table the keys of the v0.0.76 release build,
# whose table cache keyed the import-time code of its module only (NESTED_KEY_RECORDED 'recorded v0.0.76').
OLDER_UNIT_KEY_FORMS = ({'form': 1, 'entry_tables': False, 'nested_keys': False},
                        {'content_keyed': False, 'entry_tables': False, 'nested_keys': False},
                        {'entry_tables': False, 'nested_keys': False}, {'entry_tables': 'recorded', 'nested_keys': False},
                        {'nested_keys': False}, {'nested_keys': 'recorded v0.0.76-dev2'},
                        {'nested_keys': 'recorded v0.0.76-dev1'}, {'nested_keys': 'recorded v0.0.76-dev3'},
                        {'nested_keys': 'recorded v0.0.76'})
# The engine files in a unit key (BUILD-UNIT-KEYS-BY-INPUT-BYTES-76, BUILD-ENGINE-SOURCE-KEY-BROAD-36): a unit key of
# one function's reach (entry_digest, forms 1 and 2) whose reach reaches a header reader that names an engine folder
# (C_HEADER_READERS: tools/engine_limits.py SOURCE, tools/map_engine_limits.py through it) counts the engine files as
# a stage key does: the files the readers name and their #include closure, each by its use (tools/engine_facts.py:
# a file read only for single defines as the values read, a header as the C facts the reached code can use). Before,
# such a reach keyed the folder whole: the world flora region key (tools/prepare_world_flora.py convert_region, whose
# module computes its reserves from both readers at import) held all 634 engine files, so a one-line edit of any of
# them re-keyed every flora region. A reach that names engine files any other way counts them whole, as before, and
# so does every other key form (whole_reach: the key of before; stage keys read the engine their own way). The units
# stored under the earlier key are found and stored again under the new key, so no unit is made again for the change:
# the only key the rule moves, the flora region's, reaches no nested key code and no entry-keyed table, so the older
# forms, which read the engine whole as then, give its earlier value (the forms from entry_tables False on). Tested
# (tests/test_unit_key_engine_reads.py).
ENTRY_ENGINE_READ = True
# The unit key rules made after the forms of OLDER_UNIT_KEY_FORMS that name content_keyed, entry_tables and
# nested_keys, in their order. Each is a SourceIndex option whose default (None) is the rule, except in an index of an
# earlier key form (unit form 1, an earlier value of those three, or an earlier rule of this list given False), which
# reads it as the keys of that form did: so the forms written before a rule keep the digests they had.
LATER_UNIT_KEY_RULES = ('entry_engine', 'entry_labels', 'chim_package_label', 'constant_tables')
# Constant-named tables (RESIDENT-KEY-MOVED-BY-REDUCTION-MEMO-76, UNIT-KEY-WHOLE-FILE-63): a data table that its module
# names in one top-level constant, `NAME = <a path built from literals>`, and reads only in functions that name that
# constant. The constant is import-time code ('<top>'), so every reach that imports the module named the table and its
# key counted the file's bytes, though building the path reads nothing. The room roof table
# (config/collision-room-roof.json, read only by prepare_area.room_roof_meshes for interior_visual_profile, which the room
# converters run) re-keyed every resident (prepare_area.build_resident and publish_resident) when the v0.0.76-dev4 line
# listed nine meshes in it (b8e782474, 735c35fbb), though no resident bake runs a function that reads it. A unit key
# (forms 1 and 2, SourceIndex constant_tables) whose reach holds the module and nothing that can read the table counts
# the table as the fixed value below instead of its bytes (constant_table_left): its rows then re-key no such unit, and
# every unit stored while the table had those bytes keeps its key. The rule holds only while nothing in the reach can
# read the table: the constant is the module's only binding of that name and only builds a path (_path_only: no call
# but a path builder and resolve() or absolute(), no read), no other import-time statement of the module names the
# table, and no reached unit names the constant (a reader, a default value other than a bare NAME, a from-import,
# module.NAME), names the file or a folder or pattern that holds it, reads the module whole (globals() in it, a star
# import, the module used as a value, getattr() on it) or imports it by a computed name. A broken module or an
# uncertain reach keeps the bytes, and so does every stage key (form 3: the stages that convert rooms do read the
# table). Explicit list, tested (tests/test_constant_named_tables.py).
# 'recorded': the SHA-256 of the table's bytes as git blob 0bbb2dc545, its text from v0.0.48 (e2ed59d42) to the
# v0.0.76-dev3 line, unchanged at 39af4b348 (v0.0.76-dev3), ecf193dd5e (the reduction memo's key rows) and cad533837
# (the v0.0.76-dev3 kit) and first changed by b8e782474. It is fixed, never moved with the file: every resident key
# recorded so far counted the table by it (the dev3 line's 20e0249463c7, the v0.0.76-dev2 build's f03dbaa9f39c, the
# v0.0.73-dev6 builds' b31fe106d276, and the reduction memo's b9dfc21985b7, whose unit_store LEGACY_SOURCES row finds
# them), and a key whose reach cannot read the table must not move when its rows change.
CONSTANT_NAMED_TABLES = {
    'config/collision-room-roof.json': {
        'module': 'tools/prepare_area.py', 'constant': 'ROOM_ROOF_TABLE',
        'recorded': 'a3fa7b30f1d81b67be5311608f8ec397798a6cc36226e8a4a4d1446d9d441f1c',
    },
}
# What makes a module able to run a file or load code by name: a module holding any of them may run a script whose path
# it names, so that naming is no label (entry_table_left).
RUNNING_MODULES = frozenset({'subprocess', 'runpy', 'multiprocessing', 'concurrent', 'pty', 'code', 'ctypes'})
RUNNING_NAMES = frozenset({'exec', 'eval', 'compile', '__import__'})
RUNNING_ATTRIBUTES = frozenset({
    'system', 'popen', 'Popen', 'startfile', 'execv', 'execve', 'execvp', 'execvpe', 'execl', 'execle', 'execlp',
    'execlpe', 'spawnv', 'spawnve', 'spawnvp', 'spawnvpe', 'spawnl', 'spawnle', 'spawnlp', 'spawnlpe', 'posix_spawn',
    'posix_spawnp', 'executable', 'import_module', 'spec_from_file_location', 'module_from_spec', 'exec_module',
    'load_module', 'run_path', 'run_module', 'SourceFileLoader', 'reload'})
# Names that look a function up at run time: a reader module holding any of them has readers no text shows.
LOOKUP_NAMES = frozenset({'globals', 'vars', 'getattr', 'setattr', 'locals', 'exec', 'eval', 'compile', '__import__'})
_ENTRY_TREES = {}


def _entry_tree(raw):
    """The parsed module text RAW (None when it does not parse), once per text."""
    if raw not in _ENTRY_TREES:
        try:
            _ENTRY_TREES[raw] = ast.parse(raw)
        except SyntaxError:
            _ENTRY_TREES[raw] = None
    return _ENTRY_TREES[raw]


def _is_main_block(statement):
    test = getattr(statement, 'test', None) if isinstance(statement, ast.If) else None
    return (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name) and test.left.id == '__name__'
            and any(isinstance(c, ast.Constant) and c.value == '__main__' for c in test.comparators))


def table_readers(raw, table):
    """The names of the top-level functions and classes of the module text RAW that read TABLE (they name the file, or
    use a name that does, transitively within the module), with '<main>' when its main block does; None when that
    cannot be told from the text: it does not parse, it looks names up at run time (LOOKUP_NAMES), or its import-time
    code reads the table (names it, or uses a reader: a decorator, a default value, a class body or a top statement)."""
    tree = _entry_tree(raw)
    if tree is None:
        return None
    if any(isinstance(node, ast.Name) and node.id in LOOKUP_NAMES for node in ast.walk(tree)):
        return None
    base = table.rsplit('/', 1)[-1]

    def walk(nodes):
        for node in nodes:
            yield from ast.walk(node)

    def names_table(nodes):
        return any(isinstance(n, ast.Constant) and isinstance(n.value, str) and base in n.value for n in walk(nodes))

    def used(nodes):
        return {n.id for n in walk(nodes) if isinstance(n, ast.Name)} | \
            {n.attr for n in walk(nodes) if isinstance(n, ast.Attribute)}
    bodies, top, main = {}, [], []
    for statement in tree.body:
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            bodies[statement.name] = statement.body
            arguments = statement.args
            top += statement.decorator_list + arguments.defaults + [d for d in arguments.kw_defaults if d is not None]
            top += [a.annotation for a in arguments.args + arguments.kwonlyargs + arguments.posonlyargs if a.annotation]
            top += [statement.returns] if statement.returns else []
        elif isinstance(statement, ast.ClassDef):
            bodies[statement.name] = statement.body
            top += statement.decorator_list + statement.bases + [k.value for k in statement.keywords]
            top += [s for s in statement.body if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))]
        elif _is_main_block(statement):
            main.append(statement)
        else:
            top.append(statement)
    reads = {name for name, body in bodies.items() if names_table(body)}
    while True:
        more = {name for name, body in bodies.items() if name not in reads and used(body) & reads}
        if not more:
            break
        reads |= more
    if names_table(top) or used(top) & reads:
        return None
    if names_table(main) or used(main) & reads:
        reads.add('<main>')
    return frozenset(reads)


def runs_no_files(raw):
    """True when the module text RAW holds nothing that starts a process or loads code by name (RUNNING_*): a script
    path it names can then only be a label."""
    tree = _entry_tree(raw)
    if tree is None:
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in RUNNING_NAMES:
            return False
        if isinstance(node, ast.Attribute) and node.attr in RUNNING_ATTRIBUTES:
            return False
        if isinstance(node, ast.Import) and any(a.name.split('.')[0] in RUNNING_MODULES for a in node.names):
            return False
        if isinstance(node, ast.ImportFrom) and ((node.module or '').split('.')[0] in RUNNING_MODULES
                                                 or any(a.name in RUNNING_ATTRIBUTES | RUNNING_NAMES
                                                        for a in node.names)):
            return False
    return True


# The one shape of a function that reads a list of HASHED_LISTS (hashes_only): it hashes the bytes of every file the list
# names and hands out the digest, nothing else. READER and NAMES stand for its own name and the list's.
HASHING_READER = '''
def READER(root=ROOT):
    h = hashlib.sha256()
    for name in NAMES:
        p = Path(root) / name
        h.update(name.encode() + b'\\0' + (hashlib.sha256(p.read_bytes()).digest() if p.is_file() else b'-'))
    return h.digest()
'''
HASHING_IMPORTS = {'hashlib': 'import hashlib', 'Path': 'from pathlib import Path'}   # what the reader's names must be
LOOKING_NAMES = frozenset({'globals', 'locals', 'vars', 'exec', 'eval', 'setattr'})   # reach a module's names by text


def hashes_only(raw, name):
    """True when the module text RAW binds its list NAME once, to file names written out, and reads it in one function of
    exactly the shape HASHING_READER, so that nothing but the digest of the files' bytes ever leaves it. Everything else
    is refused, and the list's files are then followed as runs, as an undeclared list's: another use or binding of NAME
    (an alias, an attribute, its name as text, a global statement), another binding of the reader or of the names it calls,
    a star import, or code that looks a module's names up by text."""
    tree = _entry_tree(raw)
    if tree is None:
        return False
    lists = [node for node in tree.body if isinstance(node, ast.Assign) and len(node.targets) == 1
             and isinstance(node.targets[0], ast.Name) and node.targets[0].id == name
             and isinstance(node.value, (ast.Tuple, ast.List))
             and all(isinstance(item, ast.Constant) and isinstance(item.value, str) for item in node.value.elts)]
    readers = [node for node in tree.body if isinstance(node, ast.FunctionDef) and ast.unparse(node) == ast.unparse(
        ast.parse(HASHING_READER.replace('READER', node.name).replace('NAMES', name)))]
    if len(lists) != 1 or len(readers) != 1:
        return False
    imports = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))
               and ast.unparse(node) in HASHING_IMPORTS.values()]
    if sorted(map(ast.unparse, imports)) != sorted(HASHING_IMPORTS.values()):    # each once: the count alone let one stand twice
        return False
    known = {id(node) for part in lists + readers + imports for node in ast.walk(part)}
    names = {name, readers[0].name, *HASHING_IMPORTS}
    for node in ast.walk(tree):
        if id(node) in known:
            continue
        if isinstance(node, ast.Name) and (node.id == name or node.id in LOOKING_NAMES
                                           or (node.id in names and not isinstance(node.ctx, ast.Load))):
            return False
        if isinstance(node, ast.Attribute) and (node.attr == name or (
                not isinstance(node.ctx, ast.Load) and isinstance(node.value, ast.Name) and node.value.id in names)):
            return False
        if isinstance(node, ast.Constant) and node.value == name:
            return False
        if isinstance(node, ast.alias) and (node.name == '*' or (node.asname or node.name).split('.')[0] in names):
            return False
        if isinstance(node, (ast.Global, ast.Nonlocal)) and names & set(node.names):
            return False
        if isinstance(node, ast.arg) and node.arg == name:
            return False
        if (getattr(node, 'name', None) in names and not isinstance(node, ast.alias)) or getattr(node, 'rest', None) in names:
            return False                            # a function, a class, an exception or a match pattern of that name
    return True


def reads_own_entry(raw, function, readers, shapes):
    """True when the top-level function FUNCTION of the module text RAW uses the names READERS only as
    READER().get(ARG), ARG written as one of SHAPES (the row of the model the unit bakes), and never rebinds them."""
    tree = _entry_tree(raw)
    node = next((s for s in (tree.body if tree is not None else ())
                 if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) and s.name == function), None)
    if node is None:
        return False
    parents = {child: parent for parent in ast.walk(node) for child in ast.iter_child_nodes(parent)}
    for sub in ast.walk(node):
        if isinstance(sub, ast.Attribute) and sub.attr in readers:
            return False
        if isinstance(sub, ast.alias) and (sub.name in readers or (sub.asname or '') in readers) \
                and (sub.asname or sub.name) != sub.name:
            return False                            # a reader under another name, or another name as a reader's
        if not (isinstance(sub, ast.Name) and sub.id in readers):
            continue
        call = parents.get(sub)
        get = parents.get(call)
        outer = parents.get(get)
        if not (isinstance(sub.ctx, ast.Load) and isinstance(call, ast.Call) and call.func is sub and not call.args
                and not call.keywords and isinstance(get, ast.Attribute) and get.value is call and get.attr == 'get'
                and isinstance(outer, ast.Call) and outer.func is get and len(outer.args) == 1 and not outer.keywords
                and ast.unparse(outer.args[0]) in shapes):
            return False
    return True


# Row-keyed tables (BUILD-UNIT-KEYS-REACH-64, UNIT-KEY-WHOLE-FILE-63): the per-model face entries
# (config/model-face-overrides.json), the seam ratchet's baseline (config/mesh-seam-baseline.json) and the per-body head
# floors (config/model-head-floors.json), all read through tools/model_face_overrides.py. Its module-level path
# constants made every key whose reach holds the module count the three files whole: one changed row re-keyed every
# creature model, NPC appearance, resident, arena fighter, guard, player view part and town region unit and 18 stage
# keys, while a bake reads only the rows of the model it bakes, and most of them none (a bake without model= and
# body_key= reads no row). The tables now leave a key whose reach reads no row but those its unit's inputs carry,
# decided from the code (row_flow): each row key is followed from the reader's row reads (a load of the table whose
# result is looked up only by a key built from the function's own parameters) through every call that hands it on, a
# parameter at a time (model, body_key, kind), *args/**kwargs forwarding and dict(locals()) included; a ** of a dict
# whose keys the text shows (a display, dict(), a module constant assigned once and changed nowhere in the reach, a
# local given keys only by keyword update(), setdefault() or a constant subscript) hands on exactly those keys, and a
# * of a local tuple display its items; a call that leaves a row key out reads no row only where the callee reads it
# behind a test of that key. Where a row key is computed, it must be one of the declared expressions of a declared
# consumer of that unit cache (ROW_CARRIED), whose names that consumer never rebinds or changes, and whose unit inputs
# carry those rows (row_inputs: only a row that differs from the row the keys last counted, 'recorded_rows', so the
# units stored then are found). Anything the text does not show keeps the table whole: a row key computed
# anywhere else, a reader handed on as a value (but to a function's parameter, followed there, or to
# inspect.signature), a method or a nested function that would take a row key, a module of a reader imported by star,
# by a computed name, used as a value, looked up through globals() or sys.modules, or named as a script, a table named
# outside a message (print, raise), the reader reading a table at import or looking names up at run time, a worker
# that takes the row key from its task. The asset pool key of npc_lod (ROW_KEY_ONLY) reads two tables whole only to key
# its own pool: a pool hit needs the same whole tables, so it is the bake those inputs make. Explicit rules, tested
# (tests/test_row_keyed_tables.py).
FACE_TABLE = 'config/model-face-overrides.json'
SEAM_TABLE = 'config/mesh-seam-baseline.json'
FLOOR_TABLE = 'config/model-head-floors.json'
ROW_TABLES = (FACE_TABLE, SEAM_TABLE, FLOOR_TABLE)
ROW_TABLES_READER = 'tools/model_face_overrides.py'
# Parameters that only select the kind of a row ('npc' or 'creature'): a constant string for them reads no fixed row.
ROW_QUALIFIERS = frozenset({'kind'})
ROW_KEY_BUILTINS = frozenset({'str', 'int', 'repr', 'format'})
ROW_KEY_METHODS = frozenset({'strip', 'lower', 'casefold', 'replace'})
# {unit cache worker (path, function): {consumer (path, function): the row-key expressions its inputs carry}}: the NPC
# appearance and the resident bake read the rows of their own appearance (actor_units.npc_inputs,
# prepare_area.resident_unit), a creature model those of its own mesh (actor_units.creature_inputs).
ROW_CARRIED = {
    ('tools/npc_library.py', 'bake_standing'): {
        ('tools/npc_library.py', '_bake_standing'): frozenset({"appearance['id']", 'body_key(appearance)'})},
    ('tools/prepare_area.py', 'build_resident'): {
        ('tools/prepare_area.py', '_bake_resident'): frozenset({"appearance['id']", 'body_key(appearance)'})},
    ('tools/creature_library.py', '_unit'): {
        ('tools/creature_library.py', 'bake_kf'): frozenset({"normpath(app['mesh'])"})},
}
# {unit that reads a table whole only for a nested cache's own key: the only units that may use it}
ROW_KEY_ONLY = {
    ('tools/npc_lod.py', 'code_identity'): frozenset({('tools/npc_lod.py', '_pool')}),
    ('tools/npc_lod.py', 'BAKE_DATA'): frozenset({('tools/npc_lod.py', 'code_identity')}),
}
# Units that name a reader module's file as a label, never run (each in a module that cannot start a process)
ROW_LABELS = frozenset({('tools/gallery_cache.py', '<top>')})
# Script labels in a unit key (BUILD-UNIT-KEYS-BY-INPUT-BYTES-76): a unit of SCRIPT_LABELS names script paths only as
# labels, never to run them. tools/gallery_cache.py's import-time code names the model converter (CONVERTER_ENTRY,
# tools/prepare_gallery.py) as the entry of the gallery cache's previous key form, whose reach it reads as code
# (previous_sources), and the module can neither start a process nor load code by name (runs_no_files). Followed as
# a run of that script, the name took the converter's main() and 14 more of its units into every unit key whose bake
# imports gallery_cache for its small helpers (the NPC appearance, the residents, the creature models and five more
# unit caches), so an edit of the converter's command line re-keyed them all. A unit key of one function's reach
# (forms 1 and 2, entry_digest; SourceIndex entry_labels) does not follow such a label while its module runs no files
# and the reach came to it from another module; whatever the bake runs of the converter it still follows. The
# module's own entries keep following it: the gallery cache's converter code key (gallery_cache.CODE_ENTRIES, through
# tools/code_key.py) is the key of every converted model, which the rule leaves as it was. Stage keys keep following
# it (form 3), and so do
# the code a cache hit names in a stage's trace and the settings a unit key counts, which the stage index reads. The
# units stored under the earlier key are found under it (OLDER_UNIT_KEY_FORMS, which follow the label as then: the
# v0.0.76-dev3 line's form gives every such key its earlier value) and stored again under the new key, so no unit is
# made again for the change. Explicit list, tested (tests/test_unit_key_script_labels.py).
SCRIPT_LABELS = frozenset({('tools/gallery_cache.py', '<top>')})
_ROW_PURE_PATH_CALLS = frozenset({'Path', 'resolve', 'absolute', 'joinpath', 'join', 'dirname', 'abspath', 'normpath'})
_MISSING = object()
_FORWARD = object()
_FAILED = object()


class _RowScope:
    """The names of one function: parameters, defaults, local stores and single assignments, local imports."""

    def __init__(self, function):
        self.function = function
        a = function.args
        self.positional = [x.arg for x in a.posonlyargs + a.args]
        self.kwonly = [x.arg for x in a.kwonlyargs]
        self.named = set(self.positional) | set(self.kwonly)
        self.vararg = a.vararg.arg if a.vararg else None
        self.kwarg = a.kwarg.arg if a.kwarg else None
        self.defaults = {}
        positional = a.posonlyargs + a.args
        for arg, default in zip(positional[len(positional) - len(a.defaults):], a.defaults):
            self.defaults[arg.arg] = default
        for arg, default in zip(a.kwonlyargs, a.kw_defaults):
            if default is not None:
                self.defaults[arg.arg] = default
        self.stores, self.assigns, self.imports, self.globals = {}, {}, [], set()
        own = set(id(x) for x in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg] if x is not None)
        for node in ast.walk(function):
            name = None
            if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                name = node.id
            elif isinstance(node, ast.arg) and id(node) not in own:
                name = node.arg
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node is not function:
                name = node.name
            elif isinstance(node, ast.ExceptHandler) and node.name:
                name = node.name
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                self.imports.append(node)
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                self.globals |= set(node.names)
            if name is not None:
                self.stores[name] = self.stores.get(name, 0) + 1
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                self.assigns.setdefault(node.targets[0].id, []).append(node.value)

    def position(self, name):
        return self.positional.index(name) if name in self.positional else None

    def single(self, name):
        """The value of NAME's only assignment, or None."""
        values = self.assigns.get(name) or []
        return values[0] if len(values) == 1 and self.stores.get(name) == 1 and name not in self.named else None


def _row_asserts(test, name):
    """True when TEST is true only while NAME is truthy (NAME, NAME and ..., NAME is not None)."""
    if isinstance(test, ast.Name):
        return test.id == name
    if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And):
        return any(_row_asserts(value, name) for value in test.values)
    return (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name) and test.left.id == name
            and len(test.ops) == 1 and isinstance(test.ops[0], ast.IsNot)
            and isinstance(test.comparators[0], ast.Constant) and test.comparators[0].value is None)


def _row_guard_exit(statement, name):
    """True when STATEMENT is `if not NAME (or NAME is None): ... return/raise` with no else."""
    if not isinstance(statement, ast.If) or statement.orelse or not statement.body \
            or not isinstance(statement.body[-1], (ast.Return, ast.Raise)):
        return False
    test = statement.test
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not) and isinstance(test.operand, ast.Name):
        return test.operand.id == name
    return (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name) and test.left.id == name
            and len(test.ops) == 1 and isinstance(test.ops[0], ast.Is)
            and isinstance(test.comparators[0], ast.Constant) and test.comparators[0].value is None)


def _row_guarded(function, site, name, parents):
    """True when SITE (a node of FUNCTION) runs only while NAME is truthy."""
    child, node = site, parents.get(site)
    while node is not None and node is not function:
        if isinstance(node, ast.If) and child in node.body and _row_asserts(node.test, name):
            return True
        if isinstance(node, ast.IfExp) and child is node.body and _row_asserts(node.test, name):
            return True
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.And) and child in node.values \
                and any(_row_asserts(v, name) for v in node.values[:node.values.index(child)]):
            return True
        child, node = node, parents.get(node)
    if node is function:
        for statement in function.body:
            if statement is child:
                break
            if _row_guard_exit(statement, name):
                return True
    return False


def _row_is_none(node):
    return isinstance(node, ast.Constant) and node.value is None


class _RowFlow:
    """The row-flow check of the row-keyed tables (ROW_TABLES) for one reach: {table: the reason it stays, or None}.
    Works on the module texts of the reach; see the comment above ROW_TABLES."""

    def __init__(self, index, start, function, python, data, units):
        self.index, self.start, self.function, self.data = index, start, function, set(data)
        self.carried = ROW_CARRIED.get((start, function), {}) if function is not None else {}
        self.fails = {}
        self._trees, self._bindings, self._scopes, self._parents, self._constants = {}, {}, {}, {}, {}
        self.defs = {}
        self.walk_units = []
        modules = sorted(set(python) | {path for path in data if path.endswith('.py')})
        self.broken = None
        for path in modules:
            if not path.endswith('.py') or path not in index.files:
                continue
            tree = self.tree(path)
            if tree is None:
                self.broken = path
                continue
            whole = path in data or not units.get(path)
            names = sorted(index._module_symbols(path)['units'] if whole else units[path])
            for unit in names:
                nodes, owner, scope_node = self._unit_ast(path, tree, unit)
                self.walk_units.append((path, unit, nodes, owner, scope_node))
            for statement in tree.body:
                if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.defs[(path, statement.name)] = statement

    # -- module texts and names
    def tree(self, path):
        if path not in self._trees:
            self._trees[path] = _entry_tree(self.index._text(path)) if path in self.index.files else None
        return self._trees[path]

    @staticmethod
    def _unit_ast(path, tree, unit):
        """(nodes, owner (path, name) of a top-level function or None, the function node whose names apply)."""
        top = [s for s in tree.body if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        if unit.startswith('<'):
            return top, None, None
        head, _, method = unit.partition('.')
        for statement in tree.body:
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and statement.name == head:
                if method:
                    found = [m for m in getattr(statement, 'body', ()) if getattr(m, 'name', None) == method]
                    scope = found[0] if len(found) == 1 and isinstance(found[0], (ast.FunctionDef,
                                                                                  ast.AsyncFunctionDef)) else None
                    return found or [statement], None, scope
                if isinstance(statement, ast.ClassDef):
                    return [statement], None, None
                return [statement], (path, head), statement
        assigned = [s for s in top if any(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id == head
                                          for n in ast.walk(s))]
        return assigned or top, None, None

    def parents(self, root):
        key = id(root)
        if key not in self._parents:
            found = {}
            for parent in ast.walk(root):
                for child in ast.iter_child_nodes(parent):
                    found[child] = parent
            self._parents[key] = (root, found)
        return self._parents[key][1]

    def scope(self, node):
        if node is None:
            return None
        if id(node) not in self._scopes:
            self._scopes[id(node)] = (node, _RowScope(node))
        return self._scopes[id(node)][1]

    def _import_bindings(self, node, path):
        out = []
        folder = path.rsplit('/', 1)[0] if '/' in path else ''
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    out.append((alias.asname, ('module', alias.name, None)))
                else:
                    out.append((alias.name.split('.')[0], ('module', alias.name.split('.')[0], None)))
            return out
        base = None
        if node.level:
            base = folder
            for _ in range(node.level - 1):
                base = base.rsplit('/', 1)[0] if '/' in base else ''
        module = node.module or ''
        for alias in node.names:
            if alias.name == '*':
                out.append(('*', ('star', module, base)))
                continue
            sub = '%s.%s' % (module, alias.name) if module else alias.name
            if self.index._exact_module(sub, base):
                out.append((alias.asname or alias.name, ('module', sub, base)))
            else:
                files = self.index._exact_module(module, base) if module else []
                out.append((alias.asname or alias.name, ('func', frozenset((f, alias.name) for f in files))))
        return out

    def bindings(self, path):
        """{name: [binding]} of the module-level names of PATH: ('def', target), ('func', targets),
        ('module', name, base), ('star', name, base), ('other',)."""
        if path not in self._bindings:
            out = {}
            tree = self.tree(path)
            pending = list(tree.body) if tree is not None else []
            while pending:
                statement = pending.pop()
                if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out.setdefault(statement.name, []).append(('def', (path, statement.name)))
                elif isinstance(statement, ast.ClassDef):
                    out.setdefault(statement.name, []).append(('other', (path, statement.name)))
                elif isinstance(statement, (ast.Import, ast.ImportFrom)):
                    for name, binding in self._import_bindings(statement, path):
                        out.setdefault(name, []).append(binding)
                else:
                    for node in ast.walk(statement):
                        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                            out.setdefault(node.id, []).append(('other', (path, node.id)))
                    for field in ('body', 'orelse', 'finalbody', 'handlers'):
                        pending += [s for s in getattr(statement, field, None) or () if isinstance(s, ast.stmt)]
                        if field == 'handlers':
                            for handler in getattr(statement, 'handlers', None) or ():
                                pending += list(handler.body)
            self._bindings[path] = out
        return self._bindings[path]

    def canonical(self, path, name, depth=0):
        """The top-level functions the module-level NAME of PATH is (following re-exports)."""
        if depth > 8 or path not in self.index.files:
            return set()
        out = set()
        for binding in self.bindings(path).get(name) or ():
            if binding[0] == 'def':
                out.add(binding[1])
            elif binding[0] == 'func':
                for file, inner in binding[1]:
                    out |= self.canonical(file, inner, depth + 1)
            elif binding[0] == 'other' and (binding[1] in self.pathconsts or binding[1] in ROW_KEY_ONLY):
                out.add(binding[1])
        return out

    def resolve_name(self, name, path, scope):
        """[binding] NAME refers to in a unit of PATH with SCOPE (None: module level)."""
        if scope is not None and name not in scope.globals:
            if scope.stores.get(name):
                return [('local',)]
            local = [b for n, b in (x for node in scope.imports for x in self._import_bindings(node, path)) if n == name]
            if local:
                return local
            if name in scope.named or name in (scope.vararg, scope.kwarg):
                return [('local',)]
        return self.bindings(path).get(name) or []

    def targets(self, bindings):
        out, modules = set(), []
        for binding in bindings:
            if binding[0] == 'def':
                out.add(binding[1])
            elif binding[0] == 'func':
                for file, inner in binding[1]:
                    out |= self.canonical(file, inner)
            elif binding[0] == 'module':
                modules.append(binding)
            elif binding[0] == 'other' and (binding[1] in self.pathconsts or binding[1] in ROW_KEY_ONLY):
                out.add(binding[1])
        return out, modules

    def resolve_attribute(self, node, path, scope):
        """The targets of a module attribute chain (np.x, G.bake, a.b.f), or (set(), [])."""
        chain, value = [], node
        while isinstance(value, ast.Attribute):
            chain.append(value.attr)
            value = value.value
        if not isinstance(value, ast.Name):
            return set(), []
        _, modules = self.targets(self.resolve_name(value.id, path, scope))
        chain.reverse()
        out, found = set(), []
        for _, module, base in modules:
            for index, attr in enumerate(chain):
                sub = '%s.%s' % (module, attr)
                if self.index._exact_module(sub, base):
                    module = sub
                    if index == len(chain) - 1:
                        found.append(('module', sub, base))
                    continue
                if index == len(chain) - 1:
                    for file in self.index._exact_module(module, base):
                        out |= self.canonical(file, attr) | ({(file, attr)} if (file, attr) in self.pathconsts else set())
                break
        return out, found

    # -- the reader module
    def read_reader(self):
        """Loaders {(reader, function): tables}, path constants {(reader, name): table}; failures of the reader."""
        reader = ROW_TABLES_READER
        self.loaders, self.pathconsts = {}, {}
        tree = self.tree(reader)
        if tree is None:
            return self.fail_all('the reader module does not parse')
        if any(isinstance(node, ast.Name) and node.id in LOOKUP_NAMES for node in ast.walk(tree)):
            return self.fail_all('the reader module looks names up at run time')
        docs = _docstring_ids(tree)
        bases = {table.rsplit('/', 1)[-1]: table for table in ROW_TABLES}

        def named(nodes):
            return {bases[b] for n in nodes for c in ast.walk(n) if isinstance(c, ast.Constant)
                    and isinstance(c.value, str) and id(c) not in docs for b in bases if b in c.value}
        for statement in tree.body:
            if isinstance(statement, ast.Assign) and named([statement.value]):
                tables = named([statement.value])
                pure = all(isinstance(c.func, ast.Name) and c.func.id in _ROW_PURE_PATH_CALLS
                           or isinstance(c.func, ast.Attribute) and c.func.attr in _ROW_PURE_PATH_CALLS
                           for c in ast.walk(statement.value) if isinstance(c, ast.Call))
                if len(statement.targets) != 1 or not isinstance(statement.targets[0], ast.Name) or not pure \
                        or len(tables) != 1:
                    for table in tables:
                        self.fail(table, 'the reader module reads the table at import')
                    continue
                self.pathconsts[(reader, statement.targets[0].id)] = next(iter(tables))
        consts = {name: table for (_, name), table in self.pathconsts.items()}
        for statement in tree.body:
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                tables = named(statement.body) | {consts[n.id] for n in ast.walk(statement)
                                                  if isinstance(n, ast.Name) and n.id in consts}
                if tables:
                    self.loaders[(reader, statement.name)] = frozenset(tables)
                    head = statement.decorator_list + statement.args.defaults + \
                        [d for d in statement.args.kw_defaults if d is not None]
                    for table in named(head) | {consts[n.id] for x in head for n in ast.walk(x)
                                                if isinstance(n, ast.Name) and n.id in consts}:
                        self.fail(table, 'the reader module reads the table at import')
            elif not (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                      and isinstance(statement.targets[0], ast.Name)
                      and (reader, statement.targets[0].id) in self.pathconsts):
                for table in named([statement]) | {consts[n.id] for n in ast.walk(statement)
                                                   if isinstance(n, ast.Name) and n.id in consts}:
                    self.fail(table, 'the reader module reads the table at import')
        loaders = {name for (_, name) in self.loaders}
        for statement in tree.body:
            if not isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)) and not (
                    isinstance(statement, ast.Assign) and len(statement.targets) == 1
                    and isinstance(statement.targets[0], ast.Name)
                    and (reader, statement.targets[0].id) in self.pathconsts):
                if any(isinstance(n, ast.Name) and n.id in loaders for n in ast.walk(statement)):
                    self.fail_all('the reader module calls a reader at import')

    # -- failures and rows
    def fail(self, table, reason):
        self.fails.setdefault(table, reason)

    def fail_all(self, reason, tables=ROW_TABLES):
        for table in tables:
            self.fail(table, reason)

    def tables_of(self, target):
        if target in self.loaders:
            return set(self.loaders[target])
        if target in self.pathconsts:
            return {self.pathconsts[target]}
        if target in ROW_KEY_ONLY:
            return set(ROW_TABLES)
        return {t for info in (self.rows.get(target) or {}).values() for t in info['tables']}

    def gated(self, target):
        return target in self.loaders or target in self.pathconsts or target in ROW_KEY_ONLY or bool(
            self.rows.get(target))

    def add_row(self, owner, param, info):
        rows = self.new_rows.setdefault(owner, {})
        old = rows.get(param)
        if old is None:
            rows[param] = dict(info, tables=frozenset(info['tables']))
            return
        rows[param] = dict(old, tables=old['tables'] | frozenset(info['tables']),
                           guarded=old['guarded'] and info['guarded'], qualifier=old['qualifier'] and info['qualifier'],
                           redirect=old['redirect'] or info['redirect'])

    def own_info(self, scope, param, tables, guarded, redirect=False):
        return {'tables': frozenset(tables), 'guarded': guarded, 'qualifier': param in ROW_QUALIFIERS,
                'redirect': redirect, 'position': scope.position(param),
                'default': scope.defaults.get(param, _MISSING)}

    # -- the walk
    def check(self):
        self.read_reader()
        if self.broken:
            self.fail_all('%s does not parse' % self.broken)
        self.rows, self.aliases = {}, {}
        for _ in range(40):
            self.new_rows, self.new_aliases, self.round_fails = {}, {}, {}
            self.round_files = self.gated_files()
            saved, self.fails = self.fails, {}
            for unit in self.walk_units:
                self.walk(*unit)
            self.round_fails, self.fails = self.fails, saved
            if self.new_rows == self.rows and self.new_aliases == self.aliases:
                break
            self.rows, self.aliases = self.new_rows, self.new_aliases
        else:
            self.fail_all('the row keys of the reach do not settle')
        for table, reason in self.round_fails.items():
            self.fail(table, reason)
        if self.function is not None:
            for table in self.tables_of((self.start, self.function)):
                self.fail(table, '%s %s takes a row key from its task' % (self.start, self.function))
        self.check_names()
        return {table: self.fails.get(table) for table in ROW_TABLES}

    def walk(self, path, unit, nodes, owner, scope_node):
        if (path, unit) in ROW_KEY_ONLY:
            return
        if path == ROW_TABLES_READER and owner in self.loaders:
            return
        scope = self.scope(scope_node)
        where = '%s %s' % (path, unit)
        for root in nodes:
            parents = self.parents(root)
            for node in ast.walk(root):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                    if owner is not None and (owner, node.id) in self.aliases:
                        targets, modules = set(self.aliases[(owner, node.id)]), []
                    else:
                        targets, modules = self.targets(self.resolve_name(node.id, path, scope))
                elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load):
                    targets, modules = self.resolve_attribute(node, path, scope)
                else:
                    continue
                parent = parents.get(node)
                if modules and not (isinstance(parent, ast.Attribute) and parent.value is node):
                    for _, module, base in modules:
                        if set(self.index._exact_module(module, base)) & self.round_files:
                            self.fail_all(where + ' uses a module of a row reader as a value')
                gated = sorted(t for t in targets if self.gated(t))
                if not gated:
                    continue
                for target in gated:
                    if target in ROW_KEY_ONLY:
                        if (path, unit) not in ROW_KEY_ONLY[target]:
                            self.fail_all(where + ' uses %s %s' % target)
                        continue
                    if isinstance(parent, ast.Call) and parent.func is node:
                        self.call(target, parent, path, scope, scope_node, owner, parents, where)
                    elif isinstance(parent, ast.Call) and (node in parent.args or any(
                            k.value is node for k in parent.keywords)):
                        self.passed(target, node, parent, path, scope, where)
                    else:
                        self.fail_all(where + ' uses %s %s as a value' % target, self.tables_of(target))

    def gated_files(self):
        found = {ROW_TABLES_READER}
        for group in (self.loaders, self.pathconsts, self.rows, ROW_KEY_ONLY):
            found |= {path for path, _ in group}
        return found

    def passed(self, target, node, call, path, scope, where):
        function = call.func
        if (isinstance(function, ast.Name) and function.id == 'signature') or (
                isinstance(function, ast.Attribute) and function.attr == 'signature'):
            return
        tables = self.tables_of(target)
        if isinstance(function, ast.Name):
            callees, _ = self.targets(self.resolve_name(function.id, path, scope))
        elif isinstance(function, ast.Attribute):
            callees, _ = self.resolve_attribute(function, path, scope)
        else:
            callees = set()
        callees = {c for c in callees if c in self.defs}
        if len(callees) != 1 or any(isinstance(a, ast.Starred) for a in call.args) or target in self.pathconsts:
            return self.fail_all(where + ' hands %s %s on as a value' % target, tables)
        callee = next(iter(callees))
        inner = self.scope(self.defs[callee])
        if node in call.args:
            index = call.args.index(node)
            param = inner.positional[index] if index < len(inner.positional) else None
        else:
            param = next(k.arg for k in call.keywords if k.value is node)
            param = param if param in inner.named else None
        if param is None or inner.stores.get(param):
            return self.fail_all(where + ' hands %s %s on as a value' % target, tables)
        self.new_aliases.setdefault((callee, param), set()).add(target)

    def call(self, target, call, path, scope, function, owner, parents, where):
        if target in self.pathconsts:
            return self.fail(self.pathconsts[target], where + ' opens the table by its path')
        if target in self.loaders:
            return self.loader_call(target, call, scope, function, owner, parents, where)
        self.bind(target, call, path, scope, function, owner, parents, where)

    def key_params(self, expression, scope, seen=()):
        """The parameters of SCOPE a row key EXPRESSION is built from (through locals assigned once), or None when it
        holds anything else."""
        out = set()
        for node in ast.walk(expression):
            if isinstance(node, ast.Name):
                if node.id in ROW_KEY_BUILTINS and not scope.stores.get(node.id) and node.id not in scope.named:
                    continue
                if node.id in scope.named and not scope.stores.get(node.id):
                    out.add(node.id)
                    continue
                value = scope.single(node.id)
                if value is None or node.id in seen:
                    return None
                inner = self.key_params(value, scope, seen + (node.id,))
                if inner is None:
                    return None
                out |= inner
            elif isinstance(node, ast.Call):
                if not ((isinstance(node.func, ast.Name) and node.func.id in ROW_KEY_BUILTINS)
                        or (isinstance(node.func, ast.Attribute) and node.func.attr in ROW_KEY_METHODS)):
                    return None
            elif isinstance(node, ast.Attribute):
                if node.attr not in ROW_KEY_METHODS:
                    return None
            elif not isinstance(node, (ast.Constant, ast.Tuple, ast.BinOp, ast.BoolOp, ast.JoinedStr,
                                       ast.FormattedValue, ast.expr_context, ast.operator, ast.boolop)):
                return None
        return out

    def loader_call(self, target, call, scope, function, owner, parents, where):
        tables = self.loaders[target]
        if owner is None or scope is None:
            return self.fail_all(where + ' reads a table whole', tables)
        redirect = None
        if call.keywords or len(call.args) > 1:
            return self.fail_all(where + ' reads a table whole', tables)
        if call.args:
            arg = call.args[0]
            if not (isinstance(arg, ast.Name) and arg.id in scope.named and not scope.stores.get(arg.id)
                    and _row_is_none(scope.defaults.get(arg.id))):
                return self.fail_all(where + ' reads a table whole', tables)
            redirect = arg.id
        sites = []
        parent = parents.get(call)
        if isinstance(parent, ast.Attribute) and parent.value is call and parent.attr == 'get':
            outer = parents.get(parent)
            if not (isinstance(outer, ast.Call) and outer.func is parent and len(outer.args) == 1
                    and not outer.keywords):
                return self.fail_all(where + ' reads a table whole', tables)
            sites.append((outer, outer.args[0]))
        elif isinstance(parent, ast.Assign) and parent.value is call and len(parent.targets) == 1 \
                and isinstance(parent.targets[0], ast.Name):
            name = parent.targets[0].id
            if scope.stores.get(name) != 1 or (name in scope.named and not _row_is_none(scope.defaults.get(name))):
                return self.fail_all(where + ' reads a table whole', tables)
            for node in ast.walk(function):
                if not (isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Load)):
                    continue
                up = parents.get(node)
                if isinstance(up, ast.Compare) and up.left is node and len(up.ops) == 1 \
                        and isinstance(up.ops[0], (ast.Is, ast.IsNot)) and _row_is_none(up.comparators[0]):
                    continue
                outer = parents.get(up)
                if isinstance(up, ast.Attribute) and up.attr == 'get' and isinstance(outer, ast.Call) \
                        and outer.func is up and len(outer.args) == 1 and not outer.keywords:
                    sites.append((outer, outer.args[0]))
                    continue
                return self.fail_all(where + ' reads a table whole', tables)
            if name in scope.named:
                self.add_row(owner, name, self.own_info(scope, name, tables, True, redirect=True))
        else:
            return self.fail_all(where + ' reads a table whole', tables)
        if redirect:
            self.add_row(owner, redirect, self.own_info(scope, redirect, tables, True, redirect=True))
        for site, key in sites:
            params = self.key_params(key, scope)
            if not params or params <= ROW_QUALIFIERS:
                self.fail_all(where + ' reads a row whose key is not one of its parameters', tables)
                continue
            for param in params:
                self.add_row(owner, param, self.own_info(scope, param, tables,
                                                         _row_guarded(function, site, param, parents)))

    def kwargs_touched(self, function, name, params):
        """True when FUNCTION changes or hands on its **NAME other than by spreading it into calls."""
        parents = self.parents(function)
        for node in ast.walk(function):
            if not (isinstance(node, ast.Name) and node.id == name):
                continue
            if not isinstance(node.ctx, ast.Load):
                return True
            up = parents.get(node)
            if isinstance(up, ast.keyword) and up.arg is None:
                continue
            if isinstance(up, ast.Attribute) and up.attr in ('get', 'items', 'keys', 'values', 'copy') \
                    and isinstance(parents.get(up), ast.Call):
                continue
            if isinstance(up, ast.Attribute) and up.attr in ('pop', 'setdefault') \
                    and isinstance(parents.get(up), ast.Call) and parents[up].func is up and parents[up].args \
                    and isinstance(parents[up].args[0], ast.Constant) and isinstance(parents[up].args[0].value, str) \
                    and parents[up].args[0].value not in params:
                continue
            if isinstance(up, ast.Subscript) and up.value is node:
                if isinstance(up.ctx, ast.Load):
                    continue
                key = up.slice
                if isinstance(key, ast.Constant) and isinstance(key.value, str) and key.value not in params:
                    continue
            return True
        return False

    def local_changes(self, name, scope, path, depth=0):
        """([the values NAME is assigned], {keys it gains later}) for a local name of SCOPE's function that is only
        assigned (whole or from the same place of a tuple), read, copied, spread, or given keys by update() with
        keywords or a dict, setdefault() or a subscript store with a constant key; None when it is a parameter, used in
        a nested function, handed on or changed any other way."""
        function = scope.function
        if name in scope.named or name in (scope.vararg, scope.kwarg) or name in scope.globals:
            return None
        parents = self.parents(function)
        values, added = [], set()
        for node in ast.walk(function):
            if node is not function and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda,
                                                           ast.ClassDef)):
                if any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(node)):
                    return None
                continue
            if not (isinstance(node, ast.Name) and node.id == name):
                continue
            up = parents.get(node)
            if isinstance(node.ctx, ast.Store):
                if isinstance(up, ast.Assign) and any(t is node for t in up.targets):
                    values.append(up.value)
                    continue
                assign = parents.get(up)
                if isinstance(up, ast.Tuple) and isinstance(assign, ast.Assign) and any(t is up for t in assign.targets) \
                        and isinstance(assign.value, ast.Tuple) and len(assign.value.elts) == len(up.elts) \
                        and not any(isinstance(e, ast.Starred) for e in up.elts + assign.value.elts):
                    values.append(assign.value.elts[[i for i, e in enumerate(up.elts) if e is node][0]])
                    continue
                return None
            if not isinstance(node.ctx, ast.Load):
                return None
            call = parents.get(up)
            if isinstance(up, ast.keyword) and up.arg is None:
                continue
            if isinstance(up, ast.Attribute) and isinstance(call, ast.Call) and call.func is up:
                if up.attr in ('get', 'items', 'keys', 'values', 'copy', 'pop'):
                    continue
                if up.attr == 'setdefault' and call.args and isinstance(call.args[0], ast.Constant) \
                        and isinstance(call.args[0].value, str):
                    added.add(call.args[0].value)
                    continue
                if up.attr == 'update' and len(call.args) <= 1 and all(k.arg is not None for k in call.keywords):
                    keys = self.known_keys(call.args[0], scope, path, depth + 1) if call.args else set()
                    if keys is None:
                        return None
                    added |= keys | {k.arg for k in call.keywords}
                    continue
                return None
            if isinstance(up, ast.Subscript) and up.value is node:
                if isinstance(up.ctx, ast.Load):
                    continue
                if isinstance(up.slice, ast.Constant) and isinstance(up.slice.value, str):
                    added.add(up.slice.value)
                    continue
                return None
            if isinstance(up, ast.Call) and isinstance(up.func, ast.Name) and up.func.id in (
                    'dict', 'len', 'sorted', 'list', 'tuple', 'set', 'bool') and any(a is node for a in up.args):
                continue
            if isinstance(up, (ast.If, ast.IfExp, ast.While)) and up.test is node or isinstance(
                    up, (ast.BoolOp, ast.UnaryOp, ast.Compare)):
                continue
            return None
        return values, added

    def module_value(self, expression, path, scope, depth=0):
        """(file, value) of the module constant EXPRESSION names (NAME or module.NAME) when that file assigns it once at
        its top level and no module of the reach changes it; None otherwise."""
        if isinstance(expression, ast.Name):
            bindings = self.resolve_name(expression.id, path, scope)
            places = set()
            for binding in bindings:
                if binding[0] == 'other':
                    places.add(binding[1])
                elif binding[0] == 'func':
                    places |= set(binding[1])
                else:
                    return None
        elif isinstance(expression, ast.Attribute) and isinstance(expression.value, ast.Name):
            _, modules = self.targets(self.resolve_name(expression.value.id, path, scope))
            places = {(f, expression.attr) for _, module, base in modules
                      for f in self.index._exact_module(module, base)}
        else:
            return None
        if len(places) != 1:
            return None
        file, name = next(iter(places))
        return self.module_constant(file, name, depth)

    def module_constant(self, file, name, depth=0):
        key = (file, name)
        if key in self._constants:
            return self._constants[key]
        self._constants[key] = None
        tree = self.tree(file)
        if tree is None or depth > 6:
            return None
        bindings = self.bindings(file).get(name) or []
        if len(bindings) == 1 and bindings[0][0] == 'func' and len(bindings[0][1]) == 1:
            found = self.module_constant(*next(iter(bindings[0][1])), depth=depth + 1)
            self._constants[key] = found
            return found
        assigns = [s for s in tree.body if isinstance(s, ast.Assign) and len(s.targets) == 1
                   and isinstance(s.targets[0], ast.Name) and s.targets[0].id == name]
        stores = [n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == name
                  and not isinstance(n.ctx, ast.Load)]
        if len(assigns) != 1 or len(stores) != 1 or len(bindings) != 1:
            return None
        changing = ('update', 'setdefault', 'pop', 'popitem', 'clear', 'append', 'extend', 'insert', 'remove')
        for path in {file} | {unit[0] for unit in self.walk_units}:
            other = self.tree(path)
            if other is None:
                continue
            parents = self.parents(other)
            for node in ast.walk(other):
                if not ((isinstance(node, ast.Name) and node.id == name and path == file)
                        or (isinstance(node, ast.Attribute) and node.attr == name)):
                    continue
                up = parents.get(node)
                if (isinstance(up, ast.Subscript) and up.value is node and not isinstance(up.ctx, ast.Load)) or (
                        isinstance(up, ast.Attribute) and up.value is node and up.attr in changing) or (
                        isinstance(up, ast.AugAssign)) or (
                        isinstance(node, ast.Attribute) and not isinstance(node.ctx, ast.Load)):
                    return None
        self._constants[key] = (file, assigns[0].value)
        return self._constants[key]

    def known_keys(self, expression, scope, path, depth=0):
        """The keys of the dict EXPRESSION builds, or None when they cannot be told."""
        if depth > 6:
            return None
        if isinstance(expression, ast.Dict):
            if all(isinstance(k, ast.Constant) and isinstance(k.value, str) for k in expression.keys):
                return {k.value for k in expression.keys}
            return None
        if isinstance(expression, ast.IfExp):
            left = self.known_keys(expression.body, scope, path, depth + 1)
            right = self.known_keys(expression.orelse, scope, path, depth + 1)
            return None if left is None or right is None else left | right
        if isinstance(expression, ast.Name) and scope is not None and (
                scope.stores.get(expression.id) or expression.id in scope.named
                or expression.id in (scope.vararg, scope.kwarg)):
            changes = self.local_changes(expression.id, scope, path, depth + 1)
            if changes is None:
                return None
            values, added = changes
            found = set(added)
            for value in values:
                keys = self.known_keys(value, scope, path, depth + 1)
                if keys is None:
                    return None
                found |= keys
            return found
        if isinstance(expression, (ast.Name, ast.Attribute)):
            constant = self.module_value(expression, path, scope)
            return None if constant is None else self.known_keys(constant[1], None, constant[0], depth + 1)
        if isinstance(expression, ast.Call) and isinstance(expression.func, ast.Name):
            if expression.func.id == 'dict' and len(expression.args) <= 1 and \
                    all(k.arg is not None for k in expression.keywords):
                inner = self.known_keys(expression.args[0], scope, path, depth + 1) if expression.args else set()
                return None if inner is None else inner | {k.arg for k in expression.keywords}
            callees, _ = self.targets(self.resolve_name(expression.func.id, path, scope))
            callees = {c for c in callees if c in self.defs}
            if len(callees) != 1:
                return None
            node = self.defs[next(iter(callees))]
            inner_scope = self.scope(node)
            found = set()
            for sub in ast.walk(node):
                if isinstance(sub, (ast.Lambda,)) or (isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef))
                                                      and sub is not node):
                    return None
                if isinstance(sub, ast.Return):
                    keys = self.known_keys(sub.value, inner_scope, next(iter(callees))[0], depth + 1) \
                        if sub.value is not None else None
                    if keys is None:
                        return None
                    found |= keys
            return found
        return None

    def spread_value(self, spread, param, scope, function, path, params):
        """What the ** SPREAD of a call gives for PARAM: _MISSING, _FORWARD (the caller's own **kwargs), a node, or
        _FAILED."""
        if isinstance(spread, ast.Name) and scope is not None and spread.id == scope.kwarg:
            if self.kwargs_touched(function, spread.id, params):
                return _FAILED
            return _MISSING if param in scope.named else _FORWARD
        if isinstance(spread, ast.Call) and isinstance(spread.func, ast.Name) and spread.func.id == 'dict' \
                and scope is not None and len(spread.args) == 1 and isinstance(spread.args[0], ast.Name) \
                and all(k.arg is not None for k in spread.keywords):
            changes = self.local_changes(spread.args[0].id, scope, path)
            base = changes[0][0] if changes is not None and len(changes[0]) == 1 and not changes[1] else None
            if isinstance(base, ast.Call) and isinstance(base.func, ast.Name) and base.func.id == 'dict' \
                    and len(base.args) == 1 and not base.keywords and isinstance(base.args[0], ast.Call) \
                    and isinstance(base.args[0].func, ast.Name) and base.args[0].func.id == 'locals' \
                    and not base.args[0].args:
                given = {k.arg: k.value for k in spread.keywords}
                if param in given:
                    return given[param]
                if param in scope.named and not scope.stores.get(param):
                    return ast.Name(id=param, ctx=ast.Load())
                return _MISSING if not scope.stores.get(param) else _FAILED
        keys = self.known_keys(spread, scope, path)
        if keys is None:
            return _FAILED
        if param not in keys:
            return _MISSING
        if isinstance(spread, ast.Dict):
            return next(v for k, v in zip(spread.keys, spread.values) if k.value == param)
        return _FAILED

    @staticmethod
    def kept(expression, scope):
        """True when no name EXPRESSION uses is rebound or changed in SCOPE's function (a parameter never assigned, a
        local assigned once, neither given an item or attribute): a carried row key is the one the unit's task holds."""
        names = {n.id for n in ast.walk(expression) if isinstance(n, ast.Name)}
        for name in names:
            if scope.stores.get(name, 0) > (0 if name in scope.named else 1) or name in scope.globals:
                return False
        for node in ast.walk(scope.function):
            target = node.value if isinstance(node, (ast.Subscript, ast.Attribute)) and not isinstance(
                node.ctx, ast.Load) else None
            if isinstance(target, ast.Name) and target.id in names:
                return False
        return True

    @staticmethod
    def starred_args(args, scope):
        """ARGS with every *NAME of a local tuple assigned once (a tuple display) put in its place, or None."""
        out = []
        for arg in args:
            if not isinstance(arg, ast.Starred):
                out.append(arg)
                continue
            value = scope.single(arg.value.id) if scope is not None and isinstance(arg.value, ast.Name) else None
            if not isinstance(value, ast.Tuple) or any(isinstance(e, ast.Starred) for e in value.elts):
                return None
            out += value.elts
        return out

    def bind(self, target, call, path, scope, function, owner, parents, where):
        rows = self.rows.get(target) or {}
        if not rows:
            return
        tables = self.tables_of(target)
        name = '%s %s' % target
        args = call.args
        if any(isinstance(a, ast.Starred) for a in call.args):
            spreads = [k for k in call.keywords if k.arg is None]
            forwards = owner is not None and len(call.args) == 1 and isinstance(call.args[0].value, ast.Name) \
                and call.args[0].value.id == scope.vararg and not scope.positional \
                and not scope.stores.get(scope.vararg) and len(call.keywords) == 1 and len(spreads) == 1 \
                and isinstance(spreads[0].value, ast.Name) and spreads[0].value.id == scope.kwarg \
                and not self.kwargs_touched(function, scope.kwarg, rows)
            if forwards:
                # G(*args, **kwargs) inside F(*args, ..., **kwargs): F takes G's row parameters at the same places
                for param, info in rows.items():
                    if param in scope.named:
                        self.fail_all(where + ' takes %s of %s itself' % (param, name), info['tables'])
                        continue
                    self.add_row(owner, param, dict(info))
                return
            args = self.starred_args(call.args, scope)
            if args is None:
                if any(info['position'] is not None for info in rows.values()):
                    return self.fail_all(where + ' spreads arguments into %s' % name, tables)
                args = []           # no row parameter takes a place: positional arguments never reach them
        explicit = {k.arg: k.value for k in call.keywords if k.arg is not None}
        spreads = [k.value for k in call.keywords if k.arg is None]
        for param, info in rows.items():
            if param in explicit:
                arg = explicit[param]
            elif info['position'] is not None and info['position'] < len(args):
                arg = args[info['position']]
            else:
                arg = _MISSING
                for spread in spreads:
                    got = self.spread_value(spread, param, scope, function, path, rows)
                    if got is _FAILED:
                        arg = _FAILED
                        break
                    if got is not _MISSING:
                        arg = _FAILED if arg is not _MISSING else got
                if arg is _FAILED:
                    self.fail_all(where + ' spreads arguments into %s' % name, info['tables'])
                    continue
            self.take(owner, scope, function, name, param, info, arg, call, parents, where)

    def take(self, owner, scope, function, name, param, info, arg, call, parents, where):
        tables = info['tables']
        if info['redirect']:
            if arg is not _MISSING and not _row_is_none(arg):
                self.fail_all(where + ' hands %s its own %s' % (name, param), tables)
            return
        if arg is _FORWARD:
            if owner is None:
                return self.fail_all(where + ' hands its **keywords on to %s' % name, tables)
            return self.add_row(owner, param, dict(info, position=None))
        if arg is _MISSING:
            default = info['default']
            if info['qualifier']:
                ok = isinstance(default, ast.Constant) and isinstance(default.value, str)
            else:
                ok = info['guarded'] and _row_is_none(default)
            if not ok:
                self.fail_all(where + ' calls %s without %s' % (name, param), tables)
            return
        if _row_is_none(arg):
            if info['qualifier'] or not info['guarded']:
                self.fail_all(where + ' calls %s with %s None' % (name, param), tables)
            return
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and info['qualifier']:
            return
        if owner is not None and isinstance(arg, ast.Name) and arg.id in scope.named and not scope.stores.get(arg.id):
            guarded = info['guarded'] or _row_guarded(function, call, arg.id, parents)
            return self.add_row(owner, arg.id, dict(self.own_info(scope, arg.id, tables, guarded),
                                                    qualifier=info['qualifier']))
        if owner is not None and ast.unparse(arg) in self.carried.get(owner, ()) and self.kept(arg, scope):
            return
        self.fail_all(where + ' hands %s a row key it computes (%s)' % (name, ast.unparse(arg)[:80]), tables)

    # -- names of tables and modules
    def check_names(self):
        gated_files = self.gated_files()
        for path, unit, nodes, owner, _ in self.walk_units:
            if path == ROW_TABLES_READER or (path, unit) in ROW_KEY_ONLY:
                continue
            where = '%s %s' % (path, unit)
            facts = self.index._module_symbols(path)['units'].get(unit)
            if facts is not None:
                named = set(self.index._unit_names_data(path, unit, facts)) & set(ROW_TABLES)
                if named:
                    named &= self.names_outside_messages(path, unit, nodes, facts)
                for table in sorted(named):
                    self.fail(table, where + ' names the table, or a folder or pattern that holds it')
                folder = path.rsplit('/', 1)[0] if '/' in path else ''
                for text, _ in facts.get('constants') or ():
                    if isinstance(text, str) and text.endswith('.py') and '\n' not in text and len(text) < 200 \
                            and any(posixpath.normpath(base + text) in gated_files
                                    for base in ('', 'tools/', folder + '/' if folder else '')) \
                            and not ((path, unit) in ROW_LABELS and runs_no_files(self.index._text(path))):
                        self.fail_all(where + ' may run a row reader as a script')
                for module in [m for m, _ in facts.get('star') or ()] + list(facts.get('dynamic_imports') or ()):
                    if set(self.index._module_files(module, None)) & gated_files:
                        self.fail_all(where + ' imports a module of a row reader by star or by a computed name')
            binds_gated = path in gated_files or any(
                self.gated(t) for name in self.bindings(path) for t in self.targets(self.bindings(path)[name])[0])
            if binds_gated:
                for root in nodes:
                    for node in ast.walk(root):
                        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                                and node.func.id in ('globals', 'vars') and not node.args) or (
                                isinstance(node, ast.Attribute) and node.attr == 'modules'
                                and isinstance(node.value, ast.Name) and node.value.id == 'sys'):
                            self.fail_all(where + ' looks names of a row reader up at run time')

    def names_outside_messages(self, path, unit, nodes, facts):
        """The tables the unit names when the texts it uses only inside messages (print, raise) are left out; the
        registries of the reach in view (a computed name under a folder resolves through them)."""
        docs = _docstring_ids(self.tree(path))
        every, inside = {}, {}
        for root in nodes:
            parents = self.parents(root)
            for node in ast.walk(root):
                if not (isinstance(node, ast.Constant) and isinstance(node.value, str)) or id(node) in docs:
                    continue
                every[node.value] = every.get(node.value, 0) + 1
                up = parents.get(node)
                while up is not None and up is not root:
                    if isinstance(up, ast.Raise) or (isinstance(up, ast.Call) and isinstance(up.func, ast.Name)
                                                     and up.func.id == 'print'):
                        inside[node.value] = inside.get(node.value, 0) + 1
                        break
                    up = parents.get(up)
                else:
                    if isinstance(root, ast.Raise):
                        inside[node.value] = inside.get(node.value, 0) + 1
        constants = [(text, extra) for text, extra in facts.get('constants') or ()
                     if not (text in inside and inside[text] == every.get(text))]
        return set(self.index._match_data(constants, facts.get('paths') or (), context=self.data))


def table_rows(table, root=None):
    """{row key: row} of a row-keyed table (ROW_TABLES) as tools/model_face_overrides.py hands its rows out,
    validated: the face entries by 'kind:model', the seam baseline lines by 'kind:model', the head floors by body
    key ('head part id|hair part id')."""
    import model_face_overrides as faces
    path = (Path(root) if root else ROOT) / table
    if table == FACE_TABLE:
        return {'%s:%s' % key: row for key, row in faces.load(path).items()}
    if table == SEAM_TABLE:
        return dict(faces.load_seam_baseline(path))
    if table == FLOOR_TABLE:
        return dict(faces.load_head_floors(path))
    raise KeyError(table)


def npc_row_keys(appearance):
    """[(table, row key)] an NPC bake of APPEARANCE reads (ROW_CARRIED: npc_library._bake_standing,
    prepare_area._bake_resident): its face entry and seam baseline line by its record id, its head floor by its body
    key; none without an id or a head part. An appearance whose parts are not part records has no body key here: the
    bake's own body_key call fails on it in the same way, so no head floor row is read for it."""
    from model_face_overrides import body_key
    model = str((appearance or {}).get('id') or '').strip().lower()
    try:
        body = body_key(appearance)
    except (AttributeError, TypeError):
        body = None
    return ([(FACE_TABLE, 'npc:' + model), (SEAM_TABLE, 'npc:' + model)] if model else []) + \
        ([(FLOOR_TABLE, str(body).strip().lower())] if body else [])


def creature_row_keys(mesh):
    """[(table, row key)] a creature model bake of MESH reads (ROW_CARRIED: creature_library.bake_kf, the mesh
    normalized as it passes it on): its face entry and seam baseline line; it reads no head floor."""
    from mwad.audit import normpath
    model = str(normpath(mesh or '')).strip().lower() if mesh else ''
    return [(FACE_TABLE, 'creature:' + model), (SEAM_TABLE, 'creature:' + model)] if model else []


def row_inputs(rows, root=None):
    """What a unit's inputs carry of the row-keyed tables: {'table_rows': {table: {row key: row or None}}} for each
    (table, row key) of ROWS whose row differs from the row the keys last counted (ENTRY_KEYED_TABLES 'recorded_rows';
    None: no such row now), {} when none does: the inputs the unit had then, so a unit stored then is found while its
    rows are unchanged, and only then."""
    from pass_cache import input_digest
    out, loaded = {}, {}
    for table, key in rows:
        if table not in loaded:
            loaded[table] = table_rows(table, root)
        row = loaded[table].get(key)
        now = None if row is None else input_digest(row)
        if now != ENTRY_KEYED_TABLES[table]['recorded_rows'].get(key):
            out.setdefault(table, {})[key] = None if row is None else json.loads(json.dumps(row, sort_keys=True))
    return {'table_rows': out} if out else {}


# The value each row-keyed table was counted by while the keys counted it whole (the v0.0.72-dev7 run; the files are
# unchanged since), and the SHA-256 of each of its rows then (pass_cache.input_digest of table_rows).
ROW_RECORDED = {
    FACE_TABLE: {'recorded': '6f4a0d4dd739d96389ded452d4faf606089bad353cecf0993cdc01e8be1f506f', 'rows': {
        'creature:r/ascendedsleeper.nif': '6986757384e667eb0744bf49107d5a9b9bf1d1dc4fd84cfa37b8539b4dea997d',
        'creature:r/ashslave.nif': 'c2a9d4ed2e3c9b05de0d622919234e824bce02e328469fab7e3cb9742a8241fb',
        'creature:r/ashzombie.nif': '6c8d63910480b935ab31ee374b0dfe05233af5f590bb73897e74072928fdbe91',
        'creature:r/byagram.nif': '5bcab00fbdd5ea89dcb6a415ddea07a5a8d8808ca8eb1464d71f90e73a025051',
        'creature:r/clannfear.nif': '0d1873c66a551a1c0237de835473b23e0b5c4d16090630ee3fb41a25ef3e894b',
        'creature:r/duskyalit.nif': '536fb16c47fa7676c68b7eb42ea0d40184b6859c1c4864742b6d53f70c011aec',
        'creature:r/greatbonewalker.nif': 'a115a19b7b9d44b9b85d5148c220230a94b8b02f976ba3f771622e0874862b14',
        'creature:r/kwama queen.nif': 'a4e7c9d838db381c071c7f4f10649c4a45b762db0fdbe6ef8deb9846c65460c1',
        'creature:r/kwama warior.nif': '87842e32931aba31cd365590672573cb8014250025c836d3c60caceec5e2d6a4',
        'creature:r/kwama worker.nif': '38e204c13c3d8ec60ffc4f3ac4dbca09926f86bca08431caaa4e14406a27d9d9',
        'creature:r/scamp_fetch.nif': '33167e2db6bab0e846ee3814522d919a07032dd2999688c80cd267960acc93c9',
        'creature:r/shalk.nif': '070e648341fbcf8c023b136341b177a6c051e0cda46d2b7d8a7e249054fc027c',
        'creature:r/sphere_centurions.nif': '4d2cbf97bd4e463b086a8757da4c6d08cfc8daad3f902b4efab79b51d5049c92',
        'creature:r/wingedtwilight.nif': '2d020bb54844bcd4b6710ec6ad2c0e3c093554a343245d4cb0b3094ed0459e67',
        'npc:imperial guard': '5415b4a3b39b9b8ee19b31b70dfafed9d7f0b4b50d673538e2d67508696e6dd3',
        'npc:nels llendo': 'bb52d8ce3cf77b8602d0b96b5eb1cab8a0e3a19ec0f7edd1ee9cc43a748f86f0',
    }},
    SEAM_TABLE: {'recorded': '4d397687630d88e49c57d08a7b73641963fd4addc6e16c1e200e11451faca714', 'rows': {
        'creature:r/ancestorghost.nif': '8df88517dabdda42c157ffbfae58ca380a824124db2afe74f5743224f9dc600a',
        'creature:r/ashghoul.nif': '4b42ef3d5f59d5407d2c016433de9fda4fe8c59f221204f6d31191dc8e526d1b',
        'creature:r/ashvampire.nif': '21f96a1bc048dc5c77b81bc54dcbb40d72452804f8b7e6a119786632ee99d905',
        'creature:r/atronach_fire.nif': '212d406841c742bd6afa30c7af13758ef254f553d2f06ebeb2a34931c57ca34b',
        'creature:r/atronach_frost.nif': '63d16ca90c888208d3dbbb97a7c9729ff87a59b0cab87d410aeec7a9c4b13044',
        'creature:r/atronach_storm.nif': 'ef244be56b45ebb47fa47c85921a9b11ebef074b1541793fb388fd45045d3e4f',
        'creature:r/bonewalker.nif': '9874b606f2f31072e6fe26cbe7871f0f205dfba6ca2b50d8158a5d7f87ea13fd',
        'creature:r/byagram.nif': '42c3b46b85286fad230f8f721453b87a265cd5524212795b9945e1eb7260b43b',
        'creature:r/cavemudcrab.nif': 'e472d57461117609eea18019fafafe3255c7b540dcf7a9ce26dbd00fa2aae370',
        'creature:r/clannfear.nif': '627729c58033d10e2333d3c7d21c1e60f37d38d19897eb90421eb8b4ac9132ca',
        'creature:r/clannfear_daddy.nif': 'b89da9841474e23053e18707c6de9d01116228be32531040b05c2fae687815be',
        'creature:r/corprus_stalker.nif': 'd91620712f0aa0c0d559b7a760e630d349ee99724c20bc02a61aff9e8c037bae',
        'creature:r/daedroth.nif': '22fa905a182dd9b536d5407daaadccd58126bfa6b745a45d32e5a2aa7c5de5e6',
        'creature:r/dremora.nif': '21f96a1bc048dc5c77b81bc54dcbb40d72452804f8b7e6a119786632ee99d905',
        'creature:r/dreugh.nif': '56475a806ab6b49b8e64080a0e0e8513a70e2766e63782aff5b1962226f2b5f8',
        'creature:r/duskyalit.nif': '9b79f1ec4363e04b74734007d55732cd09951a4482f0d72a124eafe5a5a72dac',
        'creature:r/dwarvenspecter.nif': '89aafc17286ab6adfe749fa53d717927d29f181ee537fe3f80628a79a3cd4d81',
        'creature:r/g_centurionspider.nif': '89c42d89ed227adaf5feecef037c17437a7444c4481b9bfa48c14d7812a8aee3',
        'creature:r/golden saint.nif': 'e7072bc9d5aeffcaddae367fc128ed5295d8b68427bda46f23b6b2ba8f5cd4e2',
        'creature:r/guar.nif': '67f9eea2833d7ce23602e7fd8be1932ba3216ae83784c3645622359bbd036cb0',
        'creature:r/guar_white.nif': '67f9eea2833d7ce23602e7fd8be1932ba3216ae83784c3645622359bbd036cb0',
        'creature:r/guar_withpack.nif': 'fe12517236871b2264ee70c6eb3dc8d3afa92a5e84b090cde04a3c5f346d578a',
        'creature:r/kwama queen.nif': 'b7b363f7cd4a047bf5dc9da50397dd13e778f121a65b3bb1f6948a1315f81907',
        'creature:r/kwama warior.nif': '421e2ed0b91b8517f51fef7e9988b0df1a564005f1637ce362dc86b28bb2b50d',
        'creature:r/lame_corprus.nif': 'a4abd63efea38530aff314199f5c7c1d7e0506a2949a79f3f242d95667038cbb',
        'creature:r/leastkagouti.nif': '827c48b346f2dbf7578f1650d878b57837012266f0f64aab88b4bdd39dea8a39',
        'creature:r/minescrib.nif': '56475a806ab6b49b8e64080a0e0e8513a70e2766e63782aff5b1962226f2b5f8',
        'creature:r/netch_betty.nif': '12d851145f102442b943ae4500981da05fedf91dbf25e2b1d4b35e2c9b295cc7',
        'creature:r/netch_bull.nif': '25cfe2e23e5288428f38fae22cd6447e62704dc5b69dd7cd9e82d4b6002fe308',
        'creature:r/rust rat.nif': '9b79f1ec4363e04b74734007d55732cd09951a4482f0d72a124eafe5a5a72dac',
        'creature:r/sphere_centurions.nif': 'f6836ba81450998de758026252ca59de4b479902e3331dbfee4ef87dfb865074',
        'creature:r/steam_centurions.nif': '1154271dd00a632a4c73f105f9506add6a33b32b8878f86b0a34569f51b4f651',
        'creature:r/wingedtwilight.nif': '940194153da0acd506097136de136b4eb95c65fc73e8e13a7f59dfb7dbbf4cfe',
        'npc:agarond': 'e6fc6974d90e9e828898f974a3898ce29150d282f1317aefaf1e9e1973e1649a',
        'npc:ah-meesei': '2ae97a1040e973bbba616b36a3515aa2b017e81fb784afeeec5ca97458cbe263',
        'npc:akish': '2b6c204cb30782cb6e479aafe7c1ff6f0993dcd1f224407a2182d40d9527d3ce',
        'npc:an-zaw': 'dabe505c64041677640ae9a5e6643b85658700d13f33c4a85eec179bee397c0c',
        'npc:argonian slave male': 'bb7d3b906834ba8ea5b3c96c580db4595eb62ce362de461f3b665e5c92073f23',
        'npc:chargen boat guard 1': '99eb24fafab80bfb41159a495d5917d4c492f1c7bfd7fd9d862e36bd0df721f1',
        'npc:chargen boat guard 2': '0a3c670f1048cfc7f827e4dd0f37d218754415025438f684bef4792e59d4a30d',
        'npc:chargen class': '48002035174bc11bd14824b5332d261291625cdbbdda6654a4a253ddebc10726',
        'npc:chargen dock guard': '70d4a5ad35b55d48be2cd429351cd50022c26f1b9ef4850a58daa4050ce6ab21',
        'npc:chargen door guard': '4c84541e0cb1757ba30becbe4d1169f1d7b3aedf9a68479bbebc95d0577be7f3',
        'npc:company guard_unique': '4c84541e0cb1757ba30becbe4d1169f1d7b3aedf9a68479bbebc95d0577be7f3',
        'npc:dreamer guard': '353d323630acc252dbcede51be2f5ed92a044204dd758bbc8011eda07b22cb9f',
        "npc:duke's guard": '4e9b44dff88c4aafe8d6848cbd5afced7c3fb7ae1e6e315b0d7000d4a6854937',
        "npc:duke's guard_tomb2": '4e9b44dff88c4aafe8d6848cbd5afced7c3fb7ae1e6e315b0d7000d4a6854937',
        'npc:hlaalu guard': '8706973001be9bf7e92f5eb3c61c725b1ef983dcd66e4ae3cc86d882c22451ed',
        'npc:imperial guard': 'aea187a8641ace8d39ac39c7947d695777dd78c0b5e65f47792071f1b6b9dfbd',
        'npc:imperial guard_prisoner': '66a7a8970af328f283a643f2e04328f8aab2f05e3b7877ba9da3034df61d575d',
        'npc:nels llendo': 'adabe87d496071b7da7042c5dbdaca7f9241fcb4acd2a40c28ff2d9b4eb20d6e',
        'npc:redguard dancer girl': '78801f253f323fd86f91af9b5a3edae983023343894ad181706505bfbde49485',
        'npc:redoran guard female': 'cc38fce70056890f0a36cd9910b65c9bc417a2e5492b5b13d40d19ef841728d4',
        'npc:redoran guard male': 'a1b89e71a430ef38214b73cc65e545017347f56fa715670ddad555eae8f5dfdc',
        'npc:redoran guard sarethi4': '8c329408337aee331fae61ddd629c31ade062724e9feb61bd8d8ffeaf876a7d7',
    }},
    FLOOR_TABLE: {'recorded': '30af7c2736d60476ce43a1dd43151aab1750e2a0adffad99aa6e8f3f430325ff', 'rows': {
        'b_n_dark elf_m_head_01|b_n_dark elf_m_hair_13': 'ae0d20a13c57b9fca1e13c8b54a1a47f253ffa52a457cef5513802e0d802be39',
        'b_n_dark elf_m_head_06|b_n_dark elf_m_hair_14': 'b86eb7eba812ae20d47faeeb19828f7c01ff365469378b6972cf1c4b608322ee',
        'b_n_high elf_f_head_04|b_n_high elf_f_hair_04': '6aaf0bc2405278b3e13da7d349419dee471ca08ff44a9688e2552c23c966a77f',
        'b_n_high elf_m_head_03|b_n_high elf_m_hair_05': '76dbd3ad28eb49153c13d135ab41ef51ddf0fb3d4beca01fed0c654c9fd57a43',
        'b_n_high elf_m_head_04|b_n_high elf_m_hair_05': '7786f0841240116ffd60048ae6bbcd9733b8b5beeada7e0d574cc843f5069afe',
        'b_n_nord_f_head_01|b_n_nord_f_hair_01': '610b7d03fab6a238f82f97e0b02ac1e3ab34ebc4312ea8b849947587b44b7c65',
        'b_n_nord_f_head_04|b_n_nord_f_hair_01': '00083dee733c0bfda66712f6f53f8dbbc8107c780e377b5b7fe95e137dbaed59',
        'b_n_nord_m_head_02|b_n_nord_m_hair02': '5a6c46a69eacc410c311bc22367eaf6ccd2bd9aff9e9df39f05de2d4c60a0bfd',
        'b_n_orc_f_head_02|b_n_orc_f_hair03': 'f26e2161614a63a89c6af63834a109043c07840f7bfb260ae9edae20bc01be8e',
        'b_n_orc_f_head_02|b_n_orc_f_hair05': 'df00319b9f06277542690c249215e9ec2927b00e4c54c6f32dc2415dcca6567e',
        'b_n_orc_f_head_03|b_n_orc_f_hair02': '26a33a0beb67afb7711bf8d9f64c4ec4d347a2d6d10c40847d83403b3a233a11',
        'b_n_wood elf_m_head_03|b_n_wood elf_m_hair_05': 'd1763dade5f38fcae7c9ad446ccfbf93db7a6ea6f963adae015be6ce904023f8',
        'b_v_redguard_m_head_01|b_n_redguard_m_hair_05': 'a710c09a328c8e2a5fa858b73b08228aab8253ba8d204d5b95d488b5fc477068',
    }},
}
for _table in ROW_TABLES:
    ENTRY_KEYED_TABLES[_table] = {
        'reader': ROW_TABLES_READER, 'row_flow': True, 'labels': ROW_LABELS, 'carried': {}, 'entry_args': frozenset(),
        'recorded': (ROW_RECORDED.get(_table) or {}).get('recorded'),
        'recorded_rows': (ROW_RECORDED.get(_table) or {}).get('rows') or {}}
del _table


# Stage key edits proven to change no output (BUILD-STAGE-KEY-EQUAL-EDITS-66), the stage-key twin of
# tools/unit_store.py LEGACY_SOURCES: {stage: {repository path: ((recorded value, this checkout's value), ...)}}. A stage
# whose recorded key differs from this checkout's only in its sources (its dependencies may differ too, as in narrowed
# reuse), and there only in files listed here for it, each from exactly a recorded value to exactly this checkout's
# value, is reused (plan_reuse, predict). Each pair is one edit, compared with what the stage makes of the file and
# shown to change none of its outputs; the proof is written beside the entry. A pair holds only while both values are
# exactly these: any further edit of the file keys the stage as before. This module counts in no key
# (INSTRUMENTATION_MODULES), so an entry re-keys nothing. Explicit list, tested (tests/test_build_cache.py
# ProvenEqualSourcesTests); a pair is added only with its proof, never to get past a rebuild.
PROVEN_EQUAL_SOURCES = {
    # v0.0.66-dev3 (the dev3 line after 392721a7) against the v0.0.66-dev2 run of 3988c6e4, compared file by file:
    # - tools/chim/world.py, build_frames: the format 0.11 terrain module imported under another local name (7585dc23,
    #   three lines, the same calls); no other unit of the file changed;
    # - engine/aga/src/aw_state.h: the item instances (397d51e2) add a structure and fields to the item, inventory and
    #   magic state structures. The stage counts them as C facts only because the target size probe of
    #   tools/check_world_map_heap.py includes aw_harvest.h, which includes aw_state.h, and names aw_state_t behind a
    #   pointer. The probe compiled for the target in both trees gives the same 68 sizes; the one value the stage
    #   reads of the file (AW_INVENTORY_DROPS, tools/map_engine_limits.py) is 32 in both; no CHIM C file uses those
    #   structures.
    'chim': {
        'tools/chim/world.py': (('units4:caf246a1dff6d2f5a277c7e321e95912f8ae051890ffd4fceece228c99c0b823',
                                 'units4:aa4376f48a57f6f0de04ccc1c7cc8dac1c57df0a1842207e302ddb2c192d00ee'),),
        'engine/aga/src/aw_state.h': (('cfacts5:e02371ae2a61e46a9f6b0e9ca563f8497f408a06a149b52f0e14bc7745afbffc',
                                       'cfacts5:c487d1c84470a6a41b4c1075e0c3b70dc40d03a82a38db2a9314d66062d01067'),),
    },
    # - tools/unit_store.py in the world scenery and world flora stages: of the eight units of the file their keys
    #   reach, only the LEGACY_SOURCES table changed, by two rows for other unit caches (interior-room-chim, 872924c1;
    #   creature-model, BUILD-CREATURE-KEY-REASON-TEXT-66). The stages look the table up for their own region caches
    #   only, whose rows are unchanged, and no build of this line converts a region (every region is a CHIM cell).
    # The same again on the v0.0.67-dev3 line (BUILD-ROOM-ACTOR-REKEY-67): one LEGACY_SOURCES row for the room-actor
    # cache, which neither stage opens; the second pair is the v0.0.67-dev2 run's recorded value (0d6f7ab7) and this
    # checkout's, measured in the container.
    # And on the v0.0.72-dev2 line (BUILD-VISUAL-RECIPES-LAYER-ROWS-KEY-67): one LEGACY_SOURCES row for the CHIM area
    # source cache (chim-area-source); the third pair is the v0.0.72-dev1 run's recorded value (d47fca2) and this
    # checkout's, measured in the container. The same row is the only change of tools/unit_store.py in the stages
    # below (the actor, area, room, script and player view stages), each of its pairs measured the same way: the
    # table is looked up by cache name (unit_store.legacy_sources), only tools/chim/source_units.py opens that cache,
    # and none of these stages reaches it, so no lookup of theirs returns anything else.
    # And on the v0.0.72-dev5 line (UNIT-REKEY-IMPORT-TIME-DEFS-72): three LEGACY_SOURCES rows, for the chim-area-source,
    # room-actor and actor-ground caches, and no other change of the file; the fourth pair is the v0.0.72-dev4 run's
    # recorded value (1d7ed40) and this checkout's, measured in the container from the run's recorded stage sources
    # and this checkout's stage sources. Only tools/chim/source_units.py,
    # tools/actor_units.py and tools/actor_grounding.py open those three caches, and neither stage's reach holds any of
    # the three, so no lookup of theirs returns anything else.
    # And on the v0.0.73-dev6 line (UNIT-REKEY-IMPORT-TIME-DEFS-72, BUILD-STAGE-KEY-UNIT-STORE-63): four LEGACY_SOURCES
    # rows, for the chim-area-source, interior-room-chim, interior-room and creature-model caches, and no other change
    # of the file; the fifth pair of world-scenery and world-flora and the second of actor-contact are the
    # v0.0.73-dev5 run's recorded value (492b540) and this checkout's, measured in the container from the run's recorded
    # stage sources and this checkout's stage sources (tools/unit_store.py the only file whose value moved in these three
    # stages). Only tools/chim/source_units.py, tools/chim_room_batches.py, tools/prepare_area.py and
    # tools/actor_units.py open those four caches, and the recorded sources of world-scenery, world-flora and
    # actor-contact hold none of the four, so no lookup of theirs returns anything else.
    'world-scenery': {
        'tools/unit_store.py': (('units4:ce06698122d4567894f4170f8e71dfadf60be760a621941fdeb62e16afa9f7b7',
                                 'units4:976fb8dc7acb1645f06122a56520758c639e284d2988547759678bcf323f3a7f'),
                                ('units4:976fb8dc7acb1645f06122a56520758c639e284d2988547759678bcf323f3a7f',
                                 'units4:92f2b9c805c125f511001c78122614297a5852a4b889034f1c71e3f57277ba52'),
                                ('units4:92f2b9c805c125f511001c78122614297a5852a4b889034f1c71e3f57277ba52',
                                 'units4:7b132d2a1e81acf9f39ec56f4b2a0f98a419c1d1682223f38b099093bb6d50f0'),
                                ('units4:94a776cd5bd8aba73b0254a96aa64801c13b9ac951eea75f8088d900cad53dcc',
                                 'units4:dd368377544de245e1ad609027ea5868f9d234d8934119a6944110847f49339b'),
                                ('units4:dd368377544de245e1ad609027ea5868f9d234d8934119a6944110847f49339b',
                                 'units4:c2105f4d45e671f36cef5294bfa5b125cb9ffc93799560410384c81e9ae2dc31')),
    },
    'world-flora': {
        'tools/unit_store.py': (('units4:ce06698122d4567894f4170f8e71dfadf60be760a621941fdeb62e16afa9f7b7',
                                 'units4:976fb8dc7acb1645f06122a56520758c639e284d2988547759678bcf323f3a7f'),
                                ('units4:976fb8dc7acb1645f06122a56520758c639e284d2988547759678bcf323f3a7f',
                                 'units4:92f2b9c805c125f511001c78122614297a5852a4b889034f1c71e3f57277ba52'),
                                ('units4:92f2b9c805c125f511001c78122614297a5852a4b889034f1c71e3f57277ba52',
                                 'units4:7b132d2a1e81acf9f39ec56f4b2a0f98a419c1d1682223f38b099093bb6d50f0'),
                                ('units4:94a776cd5bd8aba73b0254a96aa64801c13b9ac951eea75f8088d900cad53dcc',
                                 'units4:dd368377544de245e1ad609027ea5868f9d234d8934119a6944110847f49339b'),
                                ('units4:dd368377544de245e1ad609027ea5868f9d234d8934119a6944110847f49339b',
                                 'units4:c2105f4d45e671f36cef5294bfa5b125cb9ffc93799560410384c81e9ae2dc31')),
    },
    'actor-contact': {
        'tools/unit_store.py': (('units4:0450947418e9dc62fb7e10aa68ed20e137812f8f807ae7f70834a53033287d13',
                                 'units4:c3f5cd33b5c4546ac63ab7097290caa22491fadd9cd5c2ee0cd0717e72599e48'),
                                ('units4:2e74fbb162763a5a42c2fe58317c203375173cca6998ecf1a30b191088af8bfd',
                                 'units4:f429c9d0543a9d763c60b4a50744554b29b1e7379f06c50c95da731fd11010c4')),
    },
    'actor-library': {
        'tools/unit_store.py': (('units4:b0b6e3e9e6b6bba22af78980cc338f5328bc3394a256f009096dc3e6c4072b44',
                                 'units4:f04c4bc13dea99d2b98c785313fe160981e0e744df326b1423b65907fd571a82'),),
    },
    'mwscript': {
        'tools/unit_store.py': (('units4:b0b6e3e9e6b6bba22af78980cc338f5328bc3394a256f009096dc3e6c4072b44',
                                 'units4:f04c4bc13dea99d2b98c785313fe160981e0e744df326b1423b65907fd571a82'),),
    },
    'area': {
        'tools/unit_store.py': (('units4:e88311684aae043bacff3a112b79b16ee7bf193d42522049144c270948f72af7',
                                 'units4:ed3f3c68d48a92d19938bb2e63efcb25099d06ab0fe3e7f3cd0dc98a23b2aa44'),),
    },
    'balmora-interiors': {
        'tools/unit_store.py': (('units4:e88311684aae043bacff3a112b79b16ee7bf193d42522049144c270948f72af7',
                                 'units4:ed3f3c68d48a92d19938bb2e63efcb25099d06ab0fe3e7f3cd0dc98a23b2aa44'),),
    },
    'chim-room-batches': {
        'tools/unit_store.py': (('units4:e88311684aae043bacff3a112b79b16ee7bf193d42522049144c270948f72af7',
                                 'units4:ed3f3c68d48a92d19938bb2e63efcb25099d06ab0fe3e7f3cd0dc98a23b2aa44'),),
    },
    'player-view': {
        'tools/unit_store.py': (('units4:504fccddceef4a18ccb70e05e5d95497912ac19dffcb595dfa5cbf0588e3f547',
                                 'units4:6056b0a6333a805c0a73050259bec58bf074a1c89eaaedc01c8114ccb2f2f456'),),
    },
}
# And on the v0.0.72-dev7 line (UNIT-KEY-WHOLE-FILE-63, BUILD-UNIT-KEYS-REACH-64): the gallery quality profiles left the
# keys whose reach reads none of them (ENTRY_KEYED_TABLES). Of tools/pass_cache.py only the lookup keying changed:
# source_digest takes the older key forms as options, previous_digests tries each form of OLDER_UNIT_KEY_FORMS, and
# _source_digest hands them to the source index. A unit found under any of those forms was stored from the same code;
# its bake read no profile row, or it carries its own row in its inputs, so it is the unit a fresh bake makes, and no
# output of these stages depends on the form that found it. Of tools/actor_units.py only the creature model inputs
# changed: profile_inputs adds the unit's own profile row, and only when that row differs from the one the
# v0.0.72-dev7 run baked with (ENTRY_KEYED_TABLES recorded_rows). With the table as it is, every row is as recorded, so
# every creature unit keeps its inputs and its key, and the actor library and actor method stages make the same units.
# Each pair is the v0.0.72-dev7 run's recorded value (6d65849) and this checkout's, measured in the container from the
# run's recorded stage sources and this checkout's stage sources. A further edit of either file keys the stages as
# before.
_ENTRY_KEYED_LOOKUP_PAIRS = {
    'tools/pass_cache.py': (
        (('units4:171e8f755a29dc0c390ac12e166f5ad54f32baebef81c346d89b85a0e6756c71',
          'units4:12b5cebf5974a0731c26a74a59c4fa4e79eee736f94e702abcbe5be229410cfd'), ('actor-contact',)),
        (('units4:185993caef9496132fd1033cd172fb2ddf3133e7cca60ff34ebed0f3af7ba7ee',
          'units4:84d3159deb8c8156f08cb517a671440bad2c01cec7b6af19aa03475d5e00b9f7'),
         ('actor-library', 'actor-methods', 'chim-town-balmora', 'chim-town-seyda', 'chim-town-vivec_city', 'engine',
          'image', 'mwscript', 'player-view')),
        (('units4:ded298732d876e51c0bd891ffd8df1191392477d6b5c81f7ba2de70ace9c398d',
          'units4:bb73167b13fc484ba66c0a738f6e90cdcbf64cf08ff65630a40e2500dd8bd6b9'),
         ('area', 'balmora-interiors', 'chim-room-batches', 'chim-rooms-vivec_city')),
        (('units4:d0b3dd1baaa38e1b18fa5eca3ad3a7a5694e5e9780d789f055422f09e1548efe',
          'units4:a1cc1392e999f0c2fcc86eda003c82463fbd4aad820a823021cb50d2a42a6ad8'),
         ('bloodmoon-solstheim', 'bloodmoon-solstheim-sea', 'character', 'chim', 'item-models', 'tribunal-mournhold')),
        (('units4:be17f21d9d8d12cbdfd8df8149c0c7f96ab6c21e9f4f66caf8337982d2bc0350',
          'units4:cb21e6e5cb228aad9791c0f86b06afaee6257ec53ac653a406127a48530b8ae6'), ('world-flora', 'world-scenery')),
    ),
    'tools/actor_units.py': (
        (('units4:4b94c18b22f3724d2b7dcc6e4542ee999be27e1333b9d11452f3a21be06300b6',
          'units4:f5fd9e4c4583b999362cbdf3932ccfbbb71e35b1ad36765af07f3aa40f74ac9b'), ('actor-library', 'actor-methods')),
    ),
}
# And on the v0.0.72-dev8 line (BUILD-UNIT-KEYS-REACH-64): the three row-keyed tables left the keys whose reach reads no
# row of them but those its unit's inputs carry (ROW_TABLES). Of tools/actor_units.py only the NPC appearance and creature
# model inputs changed (npc_inputs, creature_inputs), and of tools/prepare_area.py only the resident's (resident_unit):
# each adds the rows of the per-model tables its bake reads (row_inputs), and only a row that differs from the row the
# v0.0.72-dev7 run baked with (ROW_RECORDED). With the tables as they are, every row is as recorded
# (tests/test_row_keyed_tables.py CarriedRows), so every unit keeps its inputs and its key, and these stages make the same
# units. Each pair is the v0.0.72-dev7 run's recorded value (a7fbc68) and this checkout's, measured in the container from
# the run's recorded stage sources and this checkout's stage sources; for tools/actor_units.py also the value with the
# profile rows alone (the dev8 line before this change), which a build of that line would have recorded.
_ROW_KEYED_LOOKUP_PAIRS = {
    'tools/actor_units.py': (
        (('units4:4b94c18b22f3724d2b7dcc6e4542ee999be27e1333b9d11452f3a21be06300b6',
          'units4:2675bb56fb603e460e67f9148122cd49bc0de0a49774f8c5284fc9b44f3cd140'), ('actor-library', 'actor-methods')),
        (('units4:f5fd9e4c4583b999362cbdf3932ccfbbb71e35b1ad36765af07f3aa40f74ac9b',
          'units4:2675bb56fb603e460e67f9148122cd49bc0de0a49774f8c5284fc9b44f3cd140'), ('actor-library', 'actor-methods')),
    ),
    'tools/prepare_area.py': (
        (('units4:34d3730b1cf16250f899531828bf8ee4eddca72ac827e49c94ff0d6b4969a3ce',
          'units4:82f9182ed88304f0733c9b4ad845c23ac788cc156c624812eff7e16a3d00e7a2'), ('area',)),
        (('units4:5b46efea1001a0b84c03c93244d5aaf41bf81cda02465ee7accd6470105d4488',
          'units4:17acf00b8c0f88b6a07f75a6548f1a62da5904a03b9cba70458359e8852a87fc'), ('balmora-interiors',)),
        (('units4:6f3d09a16c9f2a7b234228ade75d164c25f94739f3ebbb8a805b2ffc5bf13fd5',
          'units4:2976ce7ffe531a95471e04186eba952d39903b958ef9ef0c75f893bf8109741d'), ('chim-rooms-vivec_city',)),
        (('units4:708df53bc0a9397b4172224afc5ef3a9a5ba670148825df01186f02774311691',
          'units4:df132c689e9958b9ba893511e6fedb5497521c4d3cb7b266ad33b6f575b182aa'), ('chim-room-batches',)),
    ),
}
# And on the v0.0.76-dev3 line (RESIDENT-BAKE-VIVEC-COST-59): npc_seams.simplify_body keeps each body reduction for the
# rest of the process. Of tools/npc_seams.py the import-time code, simplify_body and three new units changed (their text
# digests are written beside the LEGACY_SOURCES rows of tools/unit_store.py and pinned in tests/test_npc_seams.py);
# every stage below reaches simplify_body, whose result is mold_shell.quadric_simplify's own for the same inputs, handed
# out as a copy. In each unit cache the change re-keys (creature-model, npc-appearance, npc-scene-actor, resident-bake,
# arena-fighter, guard-torch-skip) units compared one by one against 39af4b348 (v0.0.76-dev3), units that take the seam
# fallbacks among them and, in the caches whose bakes take them, units that take the dev1 body rules, were byte for byte
# the same (the table is the message of the commit that added these pairs: git log -S <a value below>
# tools/build_cache.py). Of tools/unit_store.py only LEGACY_SOURCES changed, by the six rows of those caches, each
# looking up every key 39af4b348 looks up: actor-library and actor-methods open the creature and NPC appearance caches,
# area, balmora-interiors, chim-room-batches and chim-rooms-vivec_city the resident cache, and a unit any of them takes
# from its cache is one a fresh bake of this line makes. character, hand-catalog, hands, intro and item-models open none
# of the six and bake through simplify_body itself. Each pair is the v0.0.76-dev2 run's recorded value (84e7854) and
# this checkout's, measured in the container from the run's recorded stage sources and this checkout's stage sources;
# build_cache.predict of that run then keeps the same 39 stages as 39af4b348 (tests/test_npc_seams.py
# PredictKeepsWhatTheCodeBeforeKept). A further edit of either file keys the stages as before.
_REDUCTION_MEMO_PAIRS = {
    'tools/npc_seams.py': (
        (('units4:038ac5ca3738d982636e75074032104d24825bfc29b23a3998a7edf9a4f40b64',
          'units4:314ff072ead01d56398aec3e2ffbf7d37e381260b5d9692f9c721d9834f02e32'),
         ('character', 'hand-catalog', 'hands', 'intro', 'item-models')),
        (('units4:6726f127d9e43c2414d97c20ef763f646bb91df8655c2e9c369fac0106862526',
          'units4:abbd4f99125328610c018999b177bef217f77ca3856df7d88cafa485b86cfdc0'),
         ('actor-library', 'actor-methods', 'area', 'balmora-interiors', 'chim-room-batches',
          'chim-rooms-vivec_city')),
    ),
    'tools/unit_store.py': (
        (('units4:49afb80b44565fcff033079f9a792207fc9a591f4ac0087310b862068438f2e8',
          'units4:cf9a40245ba3e32d3d05c88f14d03b6f47f38d5e168c8b777615d2620a8e95d0'),
         ('area', 'balmora-interiors', 'chim-room-batches', 'chim-rooms-vivec_city')),
        (('units4:772229a9f6d47caa053082b867433384132fb67ef250a17a470786bf90b8517a',
          'units4:c9e8781a595b085dd3f69d7e2fff6a4b37940735fbaebd350017751220c4c1e9'),
         ('actor-library', 'actor-methods')),
    ),
}
# And on the v0.0.77 line (UNIT-CACHE-SCRIPT-KEY-MISSES-BAKE-CODE-77): of tools/skeletal_actor.py only cached_table
# changed, the line that opens the shared animation table cache (keyed on stick_table's reach and npc_geometry's
# import-time code instead of this module's import-time code) and its docstring. It hands out the same bytes: the two
# stored tables are what stick_table makes now (NESTED_KEY_RECORDED 'recorded v0.0.76' has the proof), and every bake of
# these stages that plays a table finds its unit under the release build's key in that recorded form, or, for the four
# creature models of another reduction method whose inputs carry the whole reach, would make it again from the same
# code and the same table. So these stages make the outputs the v0.0.76 release build recorded. Each pair is the
# release build's recorded value (5f696ee) and this checkout's, measured in the container from the run's recorded stage
# sources and this checkout's (build_cache.predict of that run with its recorded settings: these seven stages differed
# in this file alone). player-view, engine and image are not listed: player-view bakes the player parts and
# first-person parts again (their keys hold their bake code now), and the engine and image stages always run.
_TABLE_KEY_LINE_PAIRS = {
    'tools/skeletal_actor.py': (
        (('units4:6736ba0002bffe119ddd9389ee5ed85f076247e4cf71712bbefdb09c71cb0811',
          'units4:9d3eb30906871ee2caf6d08cf6a0eb85af583f88fd0a83a881450839a94e9266'),
         ('actor-library', 'area', 'balmora-interiors', 'chim-room-batches', 'chim-rooms-vivec_city')),
        (('units4:72a58a06fc8f38e06de773fdcfd5a2c3043ebc4c10e52bfb85379d04c93f7436',
          'units4:d38d17d95638c7273f64b7d5b8bf806ebeabc8ab36aa68b62011612dafc84a04'),
         ('chim-town-balmora', 'chim-town-vivec_city')),
    ),
}
for _path, _rows in (list(_ENTRY_KEYED_LOOKUP_PAIRS.items()) + list(_ROW_KEYED_LOOKUP_PAIRS.items())
                     + list(_REDUCTION_MEMO_PAIRS.items()) + list(_TABLE_KEY_LINE_PAIRS.items())):
    for _pair, _stages in _rows:
        for _stage in _stages:
            _files = PROVEN_EQUAL_SOURCES.setdefault(_stage, {})
            _files[_path] = tuple(_files.get(_path, ())) + (_pair,)
del _path, _rows, _pair, _stages, _stage, _files


def proven_equal_files(name, old_components, new_components, table=None):
    """The changed source files of stage NAME when every one is a pair of PROVEN_EQUAL_SOURCES (TABLE) for it and
    nothing but its sources (and dependencies) changed; None otherwise."""
    pairs = (PROVEN_EQUAL_SOURCES if table is None else table).get(name)
    if not pairs or not only_sources_changed(old_components, new_components):
        return None
    old = ((old_components or {}).get('sources') or {}).get('by_file')
    new = ((new_components or {}).get('sources') or {}).get('by_file')
    if not isinstance(old, dict) or not isinstance(new, dict):
        return None
    changed = sorted(path for path in set(old) | set(new) if old.get(path) != new.get(path))
    if not changed or any((old.get(path), new.get(path)) not in tuple(pairs.get(path) or ()) for path in changed):
        return None
    return changed
# The engine's C folders in the stage keys (BUILD-ENGINE-SOURCE-KEY-BROAD-36): the modules of C_HEADER_READERS name
# an engine folder only to read the engine files they name (engine_limits.define('client.h', ...)), to compile the
# files they name (zone_sim: chim/chim_zone.c) or to give the compiler include folders (check_world_map_heap's target
# ABI probe). Read whole, the folder put every engine file into the CHIM world's keys (chim_build 344 files), so any
# engine edit rebuilt the world. In those modules a folder of C_HEADER_FOLDERS counts as the engine files the reach
# names plus their #include closure (include_closure); named anywhere else, it is still the whole folder. Explicit
# list, reviewed: a reader that lists the folder (glob, os.walk) or opens a file by a name it never writes out does
# not belong here. Stage keys only (form 3 and its companion); the unit caches keep their reach. Tested in
# tests/test_stage_engine_key.py.
C_HEADER_FOLDERS = ('engine/aga', 'engine/aga/src', 'engine/aga/CDPlayerSDK', 'engine/aga/build/version')
C_HEADER_READERS = frozenset({'tools/engine_limits.py', 'tools/chim/zone_sim.py', 'tools/check_world_map_heap.py'})
C_INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*"([^"\n]+)"', re.M)
C_SOURCE_SUFFIXES = ('.c', '.h', '.inc')


def names_header_folder(text):
    """True when TEXT (a string constant of the code) names one of C_HEADER_FOLDERS."""
    folder = posixpath.normpath(text.replace('\\', '/')) if isinstance(text, str) and text else ''
    return folder in C_HEADER_FOLDERS


# The CHIM label in the keys (BUILD-CHIM-LABEL-IN-KEYS-48): a stage that reaches the CHIM_VERSION file counts it as
# that file with the label replaced by its compatibility line (config/chim-compatibility.json, tools/chim_compat.py),
# and the table itself counts in no key (the line is all of it a key needs). The x.x.1 label bump of a final release
# then rebuilds nothing whose output does not show the label (v0.0.48: 0.2.1 -> 0.2.2 rekeyed about 25 stages, the
# CHIM world among them); a new line still rebuilds every stage that reaches the file. Receipts keep the real label.
# A key whose reach runs one of CHIM_LABEL_SHOWN_UNITS can write the label into an output (the engine's chim_version.h,
# the boot check's "CHIM vY", the engine tree's CHIM_VERSION copy): it keys the raw file (shows_chim_label). Explicit
# lists, tested (tests/test_build_cache.py ChimLabelKeyTests):
# - CHIM_LABEL_SHOWN: the modules that hold those units (a reach without them never shows the label);
# - CHIM_LABEL_HIDDEN_UNITS: units that run a shown unit for a host-side check whose result never holds the label:
#   tools/chim/zone_sim.py build_library compiles chim_zone.c for the zone walk gate with the generated headers
#   (generate_native), and chim_zone.c prints no CHIM version; the chim stage reached the label only through it.
# SourceIndex(chim_label_keys=True) is the earlier method (every reach keys the raw label and the table), kept.
CHIM_LABEL_FILE = 'CHIM_VERSION'
CHIM_COMPAT_TABLE = 'config/chim-compatibility.json'
CHIM_LABEL_SHOWN = frozenset({'tools/project_version.py', 'tools/miniwind.py', 'tools/build_aga.py'})
CHIM_LABEL_SHOWN_UNITS = frozenset({('tools/project_version.py', 'chim_version'),
                                    ('tools/project_version.py', 'read_chim_version'),
                                    ('tools/project_version.py', 'generate_native'),
                                    ('tools/miniwind.py', 'version_segments'),
                                    ('tools/miniwind.py', 'version_line'),
                                    ('tools/miniwind.py', 'logo_lines'),
                                    ('tools/build_aga.py', 'stage_runtime')})
CHIM_LABEL_HIDDEN_UNITS = frozenset({('tools/chim/zone_sim.py', 'build_library')})
# The chim package's own read of the label (BUILD-SCENE-KEY-CHIM-VERSION-76): tools/chim/__init__.py reads CHIM_VERSION
# at import (_chim_version, run by the package's import-time code) only to set the package's CHIM_VERSION name, so
# importing any module of the package (chim.land_fit for the terrain land fit) reached the file. The scene stage
# (tools/prepare_quake.py) keyed it since its terrain fit imports chim.land_fit, which never reads the label, so a new
# CHIM line would have re-run the scene stage and the stages after it for nothing. The file counts in no key whose
# reach names it only through CHIM_PACKAGE_READ and in which no reached unit outside the package uses the package's
# CHIM_VERSION name (an import of it, an attribute chain through it, a star import, the module used whole:
# names_chim_label); a reach that uses the name or reads the file any other way keys its line as before (the CHIM
# stages import CHIM_VERSION for their world headers). Stage records made before the rule are compared as they hold
# the file (chim_label_as_recorded), and units stored under the earlier key are found under it (OLDER_UNIT_KEY_FORMS,
# which key the label as then), so the change runs no stage and makes no unit again. Explicit, tested
# (tests/test_chim_package_label_key.py).
CHIM_PACKAGE = 'tools/chim/__init__.py'
CHIM_PACKAGE_READ = frozenset({(CHIM_PACKAGE, '_chim_version')})
CHIM_LABEL_NAME = 'CHIM_VERSION'
# The AmiWind version in the keys (BUILD-CHIM-KEY-VERSION-48; decided for the project, 24 October 2026: a version
# number change must not rebuild anything but what shows the version): the VERSION file counts in a key only when the reach
# names it other than through VERSION_HIDDEN_UNITS, the units that read it only for a record's provenance, a refusal
# or a host-side check whose result never holds the version (names_version). v0.0.48 rebuilt the whole CHIM world
# for its rc1 label: project_version read VERSION at import, so every stage importing it keyed the file. A version
# change now rekeys only what shows the version (the engine, the image); tests/test_stage_version_key.py keeps it so
# for every stage script of tools/build.py. Explicit list, tested:
# - project_version.run_version: the version for provenance fields and the private-test refusal;
# - zone_sim.build_library: compiles chim_zone.c for the zone walk gate with the generated headers; it prints none.
VERSION_FILE = 'VERSION'
VERSION_HIDDEN_UNITS = frozenset({('tools/project_version.py', 'run_version'),
                                  ('tools/chim/zone_sim.py', 'build_library')})
# Units whose output holds only the release name of the version ('0.0.58-dev5' -> 'v0.0.58'): a reach that names the
# VERSION file only through these (and VERSION_HIDDEN_UNITS) keys it as its release line (release_line_digest), so a
# dev or rc number change re-keys none of it (BUILD-CHIM-KEY-VERSION-48, v0.0.58-dev5: the cell-progress stage
# rebuilt for every dev label because its headline names the release the eligible cells are for). Explicit, tested
# in tests/test_stage_version_key.py:
# - cell_progress.working_release: the tracker headline's eligible release.
VERSION_RELEASE_UNITS = frozenset({('tools/cell_progress.py', 'working_release')})
# Pool scheduling functions: how many units run at once, in which order and how long a pool waits before it starts
# more. They hand each unit to the same function with the same item and return its result, so no output depends on
# their code. Unlike OUTPUT_NEUTRAL_UNITS they are still followed (what they call, such as worker_environment(),
# keys every stage that reaches it); only their own text is left out of the digests. Origin: v0.0.45, the
# BUILD-CHIM-SERIAL-SECTIONS-44 pool changes turned 34 of 37 reusable stages into rebuilds. A function joins this
# list only if it schedules and never builds, reads or writes a unit's data (tests/test_build_cache.py).
# spread_map (ROOM-BATCH-CORES-49) also offers each unit a number of cores; the caller's own spread() turns that into
# its task (keyed: it is the caller's code), and the unit's output must not depend on it.
SCHEDULING_UNITS = frozenset({
    ('tools/build_parallel.py', '_running'),
    ('tools/build_parallel.py', '_grow_seconds'),
    ('tools/build_parallel.py', '_submit'),
    ('tools/build_parallel.py', 'completed_map'),
    ('tools/build_parallel.py', 'governed_map'),
    ('tools/build_parallel.py', '_sized_map'),
    ('tools/build_parallel.py', 'spread_map'),
    # the idle-worker watcher (BUILD-POOL-MEMORY-PEAK-48): ends idle worker processes above a stage's allowance; a
    # unit's result never depends on which process runs it
    ('tools/build_parallel.py', '_trim_after_seconds'),
    ('tools/build_parallel.py', '_trim_poll_seconds'),
    ('tools/build_parallel.py', '_watch_stage_pool'),
    ('tools/build_parallel.py', '_watch_idle_workers'),
    ('tools/build_parallel.py', '_can_retire'),
    ('tools/build_parallel.py', '_trim_idle_loop'),
    ('tools/build_parallel.py', '_retire_idle'),
    ('tools/build_parallel.py', '_retire_worker'),
    # chunks of small units in completed_map (BUILD-POOL-TINY-UNITS-48): every unit still runs its function on its
    # item and yields its own result; only how many go out in one pool task changes
    ('tools/build_parallel.py', '_chunks_on'),
    ('tools/build_parallel.py', '_chunks_per_worker'),
    ('tools/build_parallel.py', '_chunk_seconds'),
    ('tools/build_parallel.py', '_chunk_plan'),
    ('tools/build_parallel.py', '_chunk_size'),
    ('tools/build_parallel.py', '_submit_chunk'),
    ('tools/build_parallel.py', '_chunk_call'),
    ('tools/build_parallel.py', '_chunk_results'),
    ('tools/build_parallel.py', '_chunk_report'),
    # completed_map's results put back in input order (BUILD-STATS-SERIAL-36): every unit runs its function on its
    # item once; only the order in which units start and finish changes, never a result or its place
    ('tools/build_parallel.py', '_indexed_call'),
    ('tools/build_parallel.py', 'in_order_map'),
    # a lost worker's units sent out again at half the units in flight (completed_map, BUILD-OOM-DEGRADE-NOT-DIE-54): each
    # unit still runs its function on its item and is handed back once; only which pool and how many at once change
    ('tools/build_parallel.py', '_oom_kills'),
    ('tools/build_parallel.py', '_pool_lost'),
    ('tools/build_parallel.py', '_pool_loss_retries'),
    # a map that takes more units while it runs, lowest order key first (CHIM-LONG-UNITS-SIDE-BY-SIDE-67): every unit
    # still runs its function on its item once and its own result is handed back with it; only when units start changes
    ('tools/build_parallel.py', 'growing_map'),
})
# Pool sizing constants: module-level literals (one line each) that only size and order a pool's units. Their
# assignment lines are left out of their module's import-time text, so a new or changed sizing constant keys no
# stage and no walk. tools/stair_parallel.py: read only by unit_size and plan_units (how many candidate steps a unit
# takes) and by the pass's orchestration check (a progress line; the cost history the next build orders its units
# by); a map's rows are its units' rows put back in order whatever the unit sizes. Origin: v0.0.45 added
# UNIT_MIN_HEAVY and COST_POOL there and the legacy-map stair walk key changed with them, although no row could
# (BUILD-REUSE-SCHEDULER-TOP-45 part 2). tests/test_build_cache.py checks that each one is a one-line literal and
# that only those functions name it.
SCHEDULING_CONSTANTS = frozenset({
    ('tools/stair_parallel.py', 'UNITS_PER_WORKER'),
    ('tools/stair_parallel.py', 'UNIT_MIN'),
    ('tools/stair_parallel.py', 'UNIT_MAX'),
    ('tools/stair_parallel.py', 'UNIT_MIN_HEAVY'),
    ('tools/stair_parallel.py', 'COST_POOL'),
})


def scheduling_top_text(relative, top):
    """A module's import-time text without the default-value lines of its SCHEDULING_UNITS functions and without the
    assignment lines of its SCHEDULING_CONSTANTS. Top format 1 lists every plain function's defaults
    (`\\0defaults NAME: ...`), so adding a scheduling function, or a default to one, still changed the import-time
    code of tools/build_parallel.py and with it every stage, NPC gallery face and stair walk that reaches it
    (BUILD-REUSE-SCHEDULER-TOP-45: the v0.0.45 release build reconverted all 3,551 gallery faces and walked all 1,351
    stair frames again for _grow_seconds and governed_map's item_mib=None)."""
    names = {unit for path, unit in SCHEDULING_UNITS if path == relative}
    constants = sorted(name for path, name in SCHEDULING_CONSTANTS if path == relative)
    if not names and not constants:
        return top
    prefixes = tuple('\0defaults %s: ' % name for name in names)
    assigned = re.compile(r'(?:%s)\s*=(?!=)' % '|'.join(map(re.escape, constants))) if constants else None
    return ''.join(line for line in top.splitlines(keepends=True)
                   if not line.startswith(prefixes) and not (assigned is not None and assigned.match(line)))


INSTRUMENTATION_STEMS = frozenset(path.rsplit('/', 1)[-1][:-3] for path in INSTRUMENTATION_MODULES)
# The reuse step of a reused stage (`build_cache.py apply`) also loads the storage pool (tools/storage_pool.py) to
# link verified files; it never changes their bytes, so where it was loaded from is no reason to refuse the stage's
# record (it stays in fingerprints that reach it).
APPLY_STEMS = INSTRUMENTATION_STEMS | {'storage_pool'}
# scratch: the builder's scratch folder (build_scratch.stage_environment: AMIWIND_SCRATCH = RUN/scratch) holds
# only transient per-use folders; counted as an undeclared output, it made every stage running when it first
# appeared non-reusable, and every later stage with them (BUILD-REUSE-SCRATCH-UNDECLARED-33).
RUN_PRIVATE = {'logs', 'profile', 'scratch', 'build-state.json', 'build-state.tmp', 'build-profile.json',
               'build-profile.json.tmp', 'build-summary.json', 'build-summary.tmp',
               # the scheduler's live summary and supervisor (tools/build_digest.py, tools/stage_watch.py), written
               # while stages run; never a stage's output
               'build-summary.md', 'build-summary.md.tmp', 'underused.jsonl',
               # the progress display (tools/build_progress.py PROGRESS_NAME and its temporary, written and renamed
               # by the builder's own process while stages run): the temporary, seen by a stage that started before
               # it, refused that stage's record (v0.0.70-dev6, bloodmoon-solstheim-sea)
               'build-progress.json', 'build-progress.json.tmp',
               # the builder's checks right after a stage (tools/build_preflight.py EARLY_CHECKS, phase after:STAGE)
               # run in the builder's own process while other stages run: the outer-hull verdicts
               # (tools/actor_hull_check.py ROWS, RUN/outer-hull/<stage>.json), written after chim-room-batches, were
               # counted as an output of the player-view stage running beside it and refused its record in
               # v0.0.72-dev5 and dev6 (BUILD-PLAYER-VIEW-OUTER-HULL-UNDECLARED-72). A new top-level entry of such a
               # check goes here (tests/test_build_cache.py runs every after:STAGE check beside a recorded stage)
               'outer-hull'}
TEMPORARY_SUFFIX = '.amiwind-reuse-tmp'


def reuse_temporary(path):
    """A reused stage's in-flight copy (NAME + TEMPORARY_SUFFIX, apply_stage): never any stage's output or deletion.
    A stage whose watched folder another stage was being reused into saw these appear and vanish; recorded as its
    deletions, its reuse removed the other stage's temporaries in the next build (BUILD-REUSE-TMP-RECORDED-DELETED-48)."""
    return str(path).endswith(TEMPORARY_SUFFIX)


# Provenance statements (tools/cache_provenance.py) in the cache writers: `import cache_provenance` and bare calls
# `cache_provenance.NAME(...)`, each on lines of its own. They record who, when and from which version a cache
# entry was written, check an entry's output SHA-256 on read (a mismatch is a miss: the unit is built again) and
# append reuse lines; they never change an output. Every key computation reads module source with them removed
# (strip_provenance), so adding provenance to a writer keeps every stage, unit and pass key (maintainer order
# 2026-10-11: "KEEP USING all existing results and hashes WITHOUT REDOING ANYTHING"; tests/test_cache_provenance.py).
PROVENANCE_MODULE = 'cache_provenance'


def _provenance_statement(node):
    if isinstance(node, ast.Import):
        return all(alias.name == PROVENANCE_MODULE and alias.asname is None for alias in node.names)
    if not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)):
        return False
    func = node.value.func
    while isinstance(func, ast.Attribute):
        func = func.value
    return isinstance(func, ast.Name) and func.id == PROVENANCE_MODULE and isinstance(node.value.func, ast.Attribute)


def strip_provenance(text):
    """TEXT without its provenance statements (whole lines), or TEXT itself when it has none (or any doubt)."""
    if PROVENANCE_MODULE not in text:
        return text
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return text
    lines = text.splitlines(keepends=True)
    drop = set()
    for node in ast.walk(tree):
        for field in ('body', 'orelse', 'finalbody', 'handlers'):
            block = getattr(node, field, None)
            if not isinstance(block, list):
                continue
            statements = [item for item in block if isinstance(item, ast.stmt)]
            found = [item for item in statements if _provenance_statement(item)]
            if not found or len(found) == len(statements):
                continue  # never empty a block: the statement stays (and counts)
            for item in found:
                first, last = lines[item.lineno - 1], lines[item.end_lineno - 1]
                if first[:item.col_offset].strip() or last[item.end_col_offset:].strip().split('#')[0].strip():
                    continue  # shares a line with other code: it stays
                drop.update(range(item.lineno, item.end_lineno + 1))
    if not drop:
        return text
    stripped = ''.join(line for number, line in enumerate(lines, 1) if number not in drop)
    try:
        ast.parse(stripped)
    except SyntaxError:
        return text
    return stripped


# Converter options that are off by default and leave every output as it was while off (CHIM-KEYS-TOO-BROAD-62): a
# stage key (form 3 and later, engine_facts reading 5) reads the code without each switch's own code, so adding such a
# method re-keys nothing while it is off. v0.0.64-dev4: the two-sided see-through planes (05e60666, both methods off)
# put tools/chim/fence.py, tools/chim/build.py and tools/chim_build.py into the chim stage key, and the word "mirror"
# of its option text kept a glquake.h declaration: about 3.8 h of CHIM world converted again, the same bytes.
# Left out of the text (strip_switches; whole lines only, never a block emptied, the module must still parse):
# - DEFINITIONS: the switch's own top-level functions and constants;
# - an `if` without else whose test calls GUARD (the method's only entry);
# - a call statement whose first argument is one of FLAGS (the add_argument line);
# - a dict entry or call argument `**({SETTING: ...} if ... else {})` (the setting passed on only when it is not the
#   default), on lines of its own.
# While a stage command carries a FLAG with a value other than DEFAULT, the stage key counts MODULES whole as its
# 'switches' component (stage_components), so the method's code still keys every build that runs it.
# Explicit list, reviewed: add a switch only when its off state runs none of its code. Tested in
# tests/test_stage_key_switches.py.
DEFAULT_OFF_SWITCHES = (
    {'id': 'ROOM-DECAL-ALPHA-62', 'flags': ('--fence-twosided-faces', '--chim-fence-twosided-faces'),
     'default': 'off', 'setting': 'fence_twosided_faces', 'guard': 'twosided_mode',
     'definitions': {'tools/chim/fence.py': ('TWOSIDED_MODES', 'twosided_mode', 'FACE', 'MODEL', 'mirror_faces')},
     'modules': ('tools/chim/fence.py', 'tools/chim/build.py', 'tools/chim_build.py')},
)
SWITCH_READING = 5      # the engine_facts reading from which stage keys leave switch code out


def _calls_name(node, name):
    return any(isinstance(n, ast.Call) and (getattr(n.func, 'id', None) == name or getattr(n.func, 'attr', None) == name)
               for n in ast.walk(node))


def strip_switches(relative, text, switches=DEFAULT_OFF_SWITCHES):
    """TEXT without the code of the default-off SWITCHES (DEFAULT_OFF_SWITCHES, whole lines), or TEXT itself when it
    has none (or any doubt)."""
    mine = [s for s in switches if s['guard'] in text or s['setting'] in text or relative in s['definitions']
            or any(flag in text for flag in s['flags'])]
    if not mine:
        return text
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return text
    lines = text.splitlines(keepends=True)
    drop = set()

    def whole_lines(node):
        first, last = lines[node.lineno - 1], lines[node.end_lineno - 1]
        return not first[:node.col_offset].strip() and not last[node.end_col_offset:].split('#')[0].strip()

    def drop_with_comments(node):
        number = node.lineno - 1
        while number >= 1 and lines[number - 1].strip().startswith('#'):
            drop.add(number)
            number -= 1
        drop.update(range(node.lineno, node.end_lineno + 1))

    for switch in mine:
        names = set(switch['definitions'].get(relative, ()))
        for statement in tree.body:
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and statement.name in names \
                    and not statement.decorator_list:
                drop_with_comments(statement)
            elif isinstance(statement, ast.Assign) and statement.targets and all(
                    isinstance(t, ast.Name) and t.id in names for t in statement.targets):
                drop_with_comments(statement)
        for node in ast.walk(tree):
            for field in ('body', 'orelse', 'finalbody'):
                block = getattr(node, field, None)
                if not isinstance(block, list):
                    continue
                statements = [item for item in block if isinstance(item, ast.stmt)]
                found = [item for item in statements
                         if (isinstance(item, ast.If) and not item.orelse and _calls_name(item.test, switch['guard']))
                         or (isinstance(item, ast.Expr) and isinstance(item.value, ast.Call) and item.value.args
                             and isinstance(item.value.args[0], ast.Constant)
                             and item.value.args[0].value in switch['flags'])]
                if not found or len(found) == len(statements):
                    continue   # never empty a block
                for item in found:
                    if whole_lines(item):
                        drop_with_comments(item)
            entries = (list(zip(node.keys, node.values)) if isinstance(node, ast.Dict) else
                       [(k.arg, k.value) for k in node.keywords] if isinstance(node, ast.Call) else [])
            if entries:
                for key, value in entries:
                    if key is not None or not isinstance(value, ast.IfExp) or not isinstance(value.body, ast.Dict) \
                            or not (isinstance(value.orelse, ast.Dict) and not value.orelse.keys) \
                            or not any(isinstance(k, ast.Constant) and k.value == switch['setting']
                                       for k in value.body.keys):
                        continue
                    first, last = lines[value.lineno - 1], lines[value.end_lineno - 1]
                    if re.fullmatch(r'\s*\*\*\(?', first[:value.col_offset]) and \
                            re.fullmatch(r'\)?,?\s*(#.*)?', last[value.end_col_offset:].rstrip('\r\n')):
                        drop.update(range(value.lineno, value.end_lineno + 1))
    if not drop:
        return text
    stripped = ''.join(line for number, line in enumerate(lines, 1) if number not in drop)
    try:
        ast.parse(stripped)
    except SyntaxError:
        return text
    return stripped


def switches_on(command, switches=DEFAULT_OFF_SWITCHES):
    """The DEFAULT_OFF_SWITCHES a stage COMMAND turns on (a FLAG with a value other than the default)."""
    command = [str(part) for part in command]
    found = []
    for switch in switches:
        for at, part in enumerate(command):
            flag, _, inline = part.partition('=')
            if flag in switch['flags']:
                value = inline if inline else (command[at + 1] if at + 1 < len(command) else '')
                if value != switch['default']:
                    found.append(switch)
                    break
    return found


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


# Machine settings in the build defaults (BUILD-DISK-NEED-UNKNOWN-52): how much free space this machine must have
# (tools/disk_need.py MACHINE_SETTINGS, the same names; tests/test_disk_need.py) changes no output, so the file counts
# in every key without them: the digest of the file as written without those settings (json indent 2), which is the
# digest of its bytes before they existed. Changing the minimum or the margin re-keys nothing.
MACHINE_SETTINGS_FILE = 'config/build-defaults.json'
MACHINE_SETTINGS = frozenset({'min_free_gib', 'disk_margin_percent'})


def machine_neutral_digest(path):
    raw = Path(path).read_bytes()
    try:
        values = json.loads(raw)
    except ValueError:
        values = None
    if not isinstance(values, dict) or not MACHINE_SETTINGS & set(values):
        return hashlib.sha256(raw).hexdigest()
    kept = {key: value for key, value in values.items() if key not in MACHINE_SETTINGS}
    return hashlib.sha256((json.dumps(kept, indent=2) + '\n').encode('utf-8')).hexdigest()


def digest_json(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def resolve_release_reuse(args):
    """Release reuse is the default (tools/build.py --allow-release-reuse; the maintainer, 2026-10-24: "IF THE WORLD
    HASN'T CHANGED; WE CAN USE IT CACHED NO MATTER IF IT'S RC1 RC2 RC3 RC1000 or the FINAL ACTUAL RELEASE"): the caches
    are keyed by content, so an rc or final reuses verified caches and --reuse-from like a -devN build unless
    --release-from-scratch is given; a --clean build is the from-scratch check. Called after the --clean check
    (tools/clean_build.py refuses only an explicit flag)."""
    if getattr(args, 'allow_release_reuse', None) is None:
        args.allow_release_reuse = not getattr(args, 'clean', False)
    return args.allow_release_reuse


def require_reuse_allowed(version, allow_release=False):
    """--reuse-from is for -devN builds; rc and final images are built from scratch."""
    if re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+-dev[0-9]+', version) or allow_release:
        return
    raise ValueError(f'Version {version} is a release candidate or final: --reuse-from is refused. Release images '
                     'are built from scratch (the from-scratch gate). Use --allow-release-reuse only while that gate '
                     'runs separately on the same commit.')


# --------------------------------------------------------------------------
# Repository sources

class FileHashes(MutableMapping):
    """{relative path: SHA-256}: the file list is known at once, each hash on first use.

    A converter that fingerprints its own code (the world terrain map cache) then opens
    only the files it covers, which the stage read trace expects.
    """

    def __init__(self, paths):
        self._paths = paths
        self._hashes = {}

    def __getitem__(self, key):
        if key not in self._hashes:
            self._hashes[key] = (machine_neutral_digest(self._paths[key]) if key == MACHINE_SETTINGS_FILE
                                 else sha256_file(self._paths[key]))
        return self._hashes[key]

    def __setitem__(self, key, value):
        self._paths.setdefault(key, None)
        self._hashes[key] = value

    def __delitem__(self, key):
        del self._paths[key]
        self._hashes.pop(key, None)

    def __contains__(self, key):
        return key in self._paths

    def __iter__(self):
        return iter(self._paths)

    def __len__(self):
        return len(self._paths)


# Source text -> _parse_text / module_symbols result, shared by every SourceIndex of this process. Both are pure
# functions of the text (and the scope's REFINED flag): an index of an edited file reads a new text and gets a new
# entry, so a shared result is always the one a fresh parse would give. Callers only read the results.
_PARSE_MEMO = {}
_SYMBOL_MEMO = {}


def _parse_text(raw):
    """(imports, string constants, broken) of one module's source text: a pure function of RAW, so every
    index shares one result per text (_PARSE_MEMO); the AST walk is most of a closure's cost."""
    text = strip_provenance(raw)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return ([], [], True)
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                docstrings.add(id(first.value))
    # Constants used as path parts: ROOT / 'engine', Path('config'), os.path.join(..., 'docs').
    path_parts = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            path_parts.update(id(side) for side in (node.left, node.right))
        elif isinstance(node, ast.Call):
            function = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, 'id', '')
            if function in PATH_CALLS:
                path_parts.update(id(argument) for argument in node.args)
    imports, constants = [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend((alias.name, 0, None) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append((node.module or '', node.level, [alias.name for alias in node.names]))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            constants.append((node.value, '/' in node.value or id(node) in path_parts))
        elif isinstance(node, (ast.BinOp, ast.JoinedStr)):
            joined = folded_string(node)
            if joined is not None:
                constants.append((joined, '/' in joined or id(node) in path_parts))
    return (imports, constants, False)


class SourceIndex:
    """SHA-256 of every repository file a stage may read (docs prose and tests excluded).

    SCOPE 'units' (default) and 'symbols' follow what a stage's code can reach ('units'
    hashes a reached module as its import-time code plus each reached function,
    'symbols' the whole file); 'modules' (the first method) follows every import of
    every imported module. All are kept.
    """

    def __init__(self, root=ROOT, scope=DEFAULT_SCOPE, top_format=1, chim_label_keys=False, narrow_headers=None,
                 engine_facts=None, content_keyed=True, entry_tables=True, nested_keys=True,
                 entry_engine=None, entry_labels=None, chim_package_label=None, constant_tables=None):
        if scope not in SCOPES:
            raise ValueError(f'fingerprint scope must be one of {", ".join(SCOPES)}')
        if top_format not in TOP_FORMATS:
            raise ValueError(f'top_format must be one of {TOP_FORMATS}')
        self.root = Path(root)
        self.scope = scope
        # Stage fingerprints use STAGE_TOP_FORMAT; the per-unit caches (gallery models, image passes, world
        # regions) keep format 1 until their own key format changes (BUILD-KEY-FUNCTION-DEFAULTS-TOP-36).
        self.top_format = top_format
        # Form 3 (stage keys): plain classes are units of their own (scope 'units'), and the reach follows keyed
        # scripts and globbed Python files. The older forms of the same stages come from a companion index
        # (previous_selections), so a reuse source keyed in them is compared in its own form.
        self.stage_form = top_format >= 3
        self.split = self.stage_form and scope == 'units'
        self._companion = None
        self._files = None
        self._closures = {}
        self._parsed = {}
        self._modules = {}
        self._symbols = {}
        self._exact = {}
        self._data_maps = None
        self._reached = {}
        self._keyed = {}
        # {(repository path, function): the stop of INPUT_CARRIED_CODE that holds for that entry} (input_carried)
        self._input_carried = {}
        # {(repository path, unit): the data files its own names reach} (entry_table_left, ENTRY_KEYED_TABLES)
        self._unit_data = {}
        # {script: AMIWIND_* names of the stage's own closure}: environment_names without the code the stage hands to
        # cache keys (stage_reads_layers, BUILD-KEY-CHIM-READS-LAYERS-VIA-UNIT-KEY-68)
        self._own_names = {}
        self._json_values = {}
        # True: the earlier method, the raw CHIM_VERSION label and the compatibility table in every key that reaches
        # them (BUILD-CHIM-LABEL-IN-KEYS-48); False: the label counts as its compatibility line (_keyed_source)
        self.chim_label_keys = chim_label_keys
        self._chim_line = None
        # C_HEADER_READERS name only the engine files they read (stage keys: form 3; its companion follows it)
        self.narrow_headers = self.stage_form if narrow_headers is None else narrow_headers
        # ... and each engine C file by its use: C facts, or left out (tools/engine_facts.py); False: whole files
        self.engine_facts = self.narrow_headers if engine_facts is None else engine_facts
        # True: a content-keyed reader (CONTENT_KEYED_READERS) counts as its fixed text; False: the earlier form, its
        # code (pass_cache.previous_digests and comparable() look units and stages up under it)
        self.content_keyed = content_keyed
        # True: a table of ENTRY_KEYED_TABLES leaves a key whose reach reads none of it (entry_keyed); False: the earlier
        # form, the table counted whole wherever the reach names it; 'recorded': the earlier form with each table that
        # leaves counted as the value the keys last counted it by (pass_cache.previous_digests looks units up under both)
        self.entry_tables = entry_tables
        # True: a unit key (forms 1 and 2) leaves out the code that only makes the key of a cache nested in the unit
        # (NESTED_KEY_CODE, nested_key_stop); False: the earlier form, that code followed like any other
        # (pass_cache.previous_digests looks units up under it, OLDER_UNIT_KEY_FORMS); a label of NESTED_KEY_RECORDED:
        # left out, and an entry recorded there with today's digest has the digest it had then (entry_digest). Stage
        # keys keep that code either way.
        self.nested_keys = nested_keys
        # True: a unit key of one function's reach (forms 1 and 2) whose header readers name an engine folder counts
        # the engine files as a stage key does (ENTRY_ENGINE_READ; tools/engine_facts.py VERSION; an int: that
        # reading's version); False: the earlier form, the folder whole (OLDER_UNIT_KEY_FORMS). None: the rule, or
        # False in an index of an earlier key form (LATER_UNIT_KEY_RULES). Stage keys (form 3) read the engine by
        # narrow_headers and engine_facts either way.
        earlier = top_format == 1 or content_keyed is not True or entry_tables is not True or nested_keys is not True
        self.entry_engine = (False if earlier else ENTRY_ENGINE_READ) if entry_engine is None else entry_engine
        earlier = earlier or self.entry_engine is False
        # True: a unit key of one function's reach (forms 1 and 2) does not follow a script path a unit of SCRIPT_LABELS
        # names (while its module runs no files); False: the earlier key, followed as a run (OLDER_UNIT_KEY_FORMS).
        # None: the rule, or False in an index of an earlier key form (LATER_UNIT_KEY_RULES). Stage keys (form 3)
        # follow it either way.
        self.entry_labels = (not earlier) if entry_labels is None else entry_labels
        earlier = earlier or self.entry_labels is False
        # True: the CHIM label counts in no key whose reach reads it only through the chim package's import
        # (CHIM_PACKAGE_READ, names_chim_label); False: the earlier form, its line wherever the reach names it
        # (OLDER_UNIT_KEY_FORMS; chim_label_as_recorded for stage records). None: the rule, or False in an index of an
        # earlier key form (LATER_UNIT_KEY_RULES).
        self.chim_package_label = (not earlier) if chim_package_label is None else chim_package_label
        earlier = earlier or self.chim_package_label is False
        # True: a unit key of one function's reach (forms 1 and 2) counts a table of CONSTANT_NAMED_TABLES that nothing
        # in the reach can read as its fixed value (constant_table_left); False: the earlier form, its bytes wherever
        # the reach names it (OLDER_UNIT_KEY_FORMS). None: the rule, or False in an index of an earlier key form
        # (LATER_UNIT_KEY_RULES). Stage keys (form 3) count its bytes either way.
        self.constant_tables = (not earlier) if constant_tables is None else constant_tables
        # {(module, constant): (its import-time facts without the constant, the constant's own facts) or None}
        self._constant_split = {}
        # {(repository path, function): the stop of NESTED_KEY_CODE that holds for that entry} (nested_key_stop)
        self._nested_stop = {}
        # {script: the tables its key leaves out} (_left_tables)
        self._entry_left = {}
        # {(start, function, reach): {row-keyed table: why it stays, or None}} (row_flow)
        self._row_flows = {}
        self._includes = {}
        # {(script, top format): (selection, uncertain)}, or None: each stage selection worked out once per index (a
        # pure function of the checkout; refresh forgets it), as the stage key, its older forms and the reach checks ask
        # for it again (BUILD-PREFLIGHT-SERIAL-REPEATED-66). Off (None) unless the build's pre-flight turns it on
        # (tools/fingerprint_prefetch.py use_memo, which fills it on the pool and keeps it per source tree): a test that
        # shows one index an edited file (index.files[path] = ..., a patched reader) gets a new selection, as before.
        self._selections = None

    def switch_neutral(self):
        """True when this index leaves the default-off switches' code out (DEFAULT_OFF_SWITCHES): stage keys (form 3
        and later) read by engine_facts reading SWITCH_READING or later. An index of an earlier reading (a record's
        own method, engine_facts.translate) keeps the code, as that record was keyed. The unit cache keys (forms 1
        and 2, pass_cache) leave it out too: their import-time text of tools/chim/fence.py held the switch's constants,
        so the room-actor cache missed all 2,342 placements in v0.0.64-dev4 (BUILD-ROOM-ACTOR-KEY-SWITCH-64)."""
        if not self.stage_form:
            return True
        if self.engine_facts is False:
            return False
        if self.engine_facts is True:
            import engine_facts
            return engine_facts.VERSION >= SWITCH_READING
        return int(self.engine_facts) >= SWITCH_READING

    def chim_line_digest(self):
        """SHA-256 of the CHIM_VERSION file with its label replaced by its compatibility line (chim_compat.key_bytes):
        equal to the raw file's hash when the label is its own line, so keys made before the table still match. The
        raw hash when the checkout has no table (an older tree, a test repository)."""
        if self._chim_line is None:
            raw = (self.root / CHIM_LABEL_FILE).read_bytes()
            import chim_compat
            rows = chim_compat.load(self.root)
            self._chim_line = (self.files[CHIM_LABEL_FILE] if rows is None
                               else hashlib.sha256(chim_compat.key_bytes(raw, rows)).hexdigest())
        return self._chim_line

    def shows_chim_label(self, script, function=None):
        """True when the reach of SCRIPT (or of its FUNCTION, entry_digest) can write the CHIM label into an output:
        it runs one of CHIM_LABEL_SHOWN_UNITS other than through CHIM_LABEL_HIDDEN_UNITS. Uncertain reaches, scope
        'modules' and a label module counted whole (as data) show it."""
        if function is None:
            python, data, uncertain = self.closure(script)
        else:
            python, data, uncertain, _ = self.entry_units(script, function)
        if uncertain or set(data) & CHIM_LABEL_SHOWN:
            return True
        if not set(python) & CHIM_LABEL_SHOWN:
            return False
        if self.scope == 'modules':
            return True
        script = Path(script).resolve()
        key = '%s::%s::chim-label' % (script, function or '')
        if key not in self._closures:
            start = script.relative_to(self.root.resolve()).as_posix()
            found = self._closure_symbols(start, key, entry=function, stop=CHIM_LABEL_HIDDEN_UNITS)
            self._closures[key] = found
        units = self._reached.get(key) or {}
        return self._closures[key][2] or any(unit in units.get(path, ()) for path, unit in CHIM_LABEL_SHOWN_UNITS)

    def names_chim_label(self, script, function=None):
        """True when the reach of SCRIPT (or of its FUNCTION) reads the CHIM label other than through the chim
        package's import (CHIM_PACKAGE_READ: the file named by another unit), or a reached unit outside the package
        uses the package's CHIM_VERSION name (BUILD-SCENE-KEY-CHIM-VERSION-76). Uncertain reaches and scope 'modules'
        read it."""
        if function is None:
            python, data, uncertain = self.closure(script)
        else:
            python, data, uncertain, _ = self.entry_units(script, function)
        if uncertain or self.scope != 'units':
            return True
        if CHIM_LABEL_FILE not in data:
            return False
        script = Path(script).resolve()
        key = '%s::%s::chim-package' % (script, function or '')
        if key not in self._closures:
            start = script.relative_to(self.root.resolve()).as_posix()
            self._closures[key] = self._closure_symbols(start, key, entry=function, stop=CHIM_PACKAGE_READ)
        found = self._closures[key]
        if found[2] or CHIM_LABEL_FILE in found[1]:
            return True
        return self._uses_chim_label(self._reached.get(key) or {})

    def _uses_chim_label(self, reached):
        """True when a unit of REACHED ({module: units}) outside the chim package can use the package's CHIM_VERSION
        name: it imports the name (or every name), names it, follows an attribute chain through it, or uses a module
        whole or by a computed name."""
        for relative, units in reached.items():
            if relative == CHIM_PACKAGE or not relative.endswith('.py'):
                continue
            symbols = self._module_symbols(relative)
            if symbols['broken']:
                return True
            for unit in units:
                facts = symbols['units'].get(unit) or {}
                if CHIM_LABEL_NAME in (facts.get('names') or ()) or CHIM_LABEL_NAME in (facts.get('whole') or ()):
                    return True
                if any(CHIM_LABEL_NAME in tuple(chain) for _, chain in facts.get('attributes') or ()):
                    return True
                if any(names and (CHIM_LABEL_NAME in names or '*' in names) for _, _, names in facts.get('imports') or ()):
                    return True
                if facts.get('star') or facts.get('dynamic_imports') or facts.get('globals') or facts.get('uncertain'):
                    return True
                if 'chim' in (facts.get('whole') or ()):
                    return True
        return False

    def names_version(self, script, function=None):
        """True when the reach of SCRIPT (or of its FUNCTION) names the VERSION file other than through
        VERSION_HIDDEN_UNITS (BUILD-CHIM-KEY-VERSION-48). Uncertain reaches and scope 'modules' name it."""
        if function is None:
            python, data, uncertain = self.closure(script)
        else:
            python, data, uncertain, _ = self.entry_units(script, function)
        if uncertain:
            return True
        if VERSION_FILE not in data:
            return False
        if self.scope == 'modules':
            return True
        script = Path(script).resolve()
        key = '%s::%s::version' % (script, function or '')
        if key not in self._closures:
            start = script.relative_to(self.root.resolve()).as_posix()
            self._closures[key] = self._closure_symbols(start, key, entry=function, stop=VERSION_HIDDEN_UNITS)
        if not (self._closures[key][2] or VERSION_FILE in self._closures[key][1]):
            return False
        release = key + '::release'
        if release not in self._closures:
            start = script.relative_to(self.root.resolve()).as_posix()
            self._closures[release] = self._closure_symbols(start, release, entry=function,
                                                            stop=VERSION_HIDDEN_UNITS | VERSION_RELEASE_UNITS)
        found = self._closures[release]
        return True if found[2] or VERSION_FILE in found[1] else 'release'

    def release_line_digest(self):
        """SHA-256 of the VERSION file's release line ('0.0.58-dev5' -> 'release v0.0.58'), for the keys whose reach
        shows only the release name (VERSION_RELEASE_UNITS)."""
        text = (self.root / VERSION_FILE).read_text(encoding='utf-8', errors='replace').strip()
        line = 'release v' + text.lstrip('v').split('-')[0]
        return hashlib.sha256(line.encode('utf-8')).hexdigest()

    def _keyed_source(self, path, shows_label, names_version=None, names_label=None):
        """(counts, value) of a whole-file source PATH in a key: the CHIM label as its compatibility line and the table
        in no key (BUILD-CHIM-LABEL-IN-KEYS-48), unless SHOWS_LABEL() (shows_chim_label, asked only for these two
        files) or the index keys the raw label (chim_label_keys); the label in no key at all when NAMES_LABEL() is
        False (names_chim_label: a reach that reads it only through the chim package's import, CHIM_PACKAGE_READ); the
        VERSION file only when NAMES_VERSION() (names_version: a reach that reads it only through
        VERSION_HIDDEN_UNITS keys it nowhere)."""
        if path == VERSION_FILE and names_version is not None:
            named = names_version()
            if not named:
                return False, None
            if named == 'release':
                return True, self.release_line_digest()
        if not self.chim_label_keys and path in (CHIM_LABEL_FILE, CHIM_COMPAT_TABLE) and not shows_label():
            if path == CHIM_COMPAT_TABLE:
                return False, None
            if self.chim_package_label and names_label is not None and not names_label():
                return False, None
            return True, self.chim_line_digest()
        return True, self.files[path]

    @property
    def files(self):
        if self._files is None:
            files = {}
            for folder, directories, names in os.walk(self.root):
                relative = Path(folder).relative_to(self.root).as_posix()
                relative = '' if relative == '.' else relative + '/'
                directories[:] = sorted(d for d in directories
                                        if not d.startswith('.') and d not in SKIP_DIRECTORIES
                                        and not (relative + d + '/').startswith(SKIP_PREFIXES))
                for name in sorted(names):
                    path = relative + name
                    if name.startswith('.') or name.endswith(SKIP_SUFFIXES) or path.startswith(SKIP_PREFIXES):
                        continue
                    full = Path(folder) / name
                    if full.is_file():
                        files[path] = full
            self._files = FileHashes(files)
        return self._files

    def _parse(self, relative):
        if relative not in self._parsed:
            raw = (self.root / relative).read_text(encoding='utf-8', errors='replace')
            known = _PARSE_MEMO.get(raw)
            if known is None:
                known = _PARSE_MEMO[raw] = _parse_text(raw)
            self._parsed[relative] = known
        return self._parsed[relative]

    def _module_files(self, name, base=''):
        """Repository files that can provide module NAME (relative paths; BASE for relative imports)."""
        parts = [part for part in name.split('.') if part]
        key = (name, base)
        if key not in self._modules:
            # Every root that could provide the module counts (tools/mwad.py and src/mwad/ both do).
            # Existence comes from the index: no file system call per import.
            roots = [base] if base is not None else list(PYTHON_ROOTS)
            found = []
            for root in roots:
                prefix = root + '/' if root else ''
                for depth in range(1, len(parts) + 1):
                    stem = prefix + '/'.join(parts[:depth])
                    found += [c for c in (stem + '.py', stem + '/__init__.py') if c in self.files]
            self._modules[key] = found
        return self._modules[key]

    def closure(self, script):
        """(python files, data files, uncertain) for a stage script, transitively; without a table no reached unit
        reads (ENTRY_KEYED_TABLES, entry_keyed), so neither the key nor the trace check counts it."""
        python, data, uncertain = self._analysis(script)[:3]
        left = self._left_tables(script)
        return python, (set(data) - left) if left else data, uncertain

    def _left_tables(self, script):
        """The tables of ENTRY_KEYED_TABLES the key of SCRIPT (run as a script) leaves out (entry_keyed), once."""
        key = str(Path(script).resolve())
        if key not in self._entry_left:
            python, data, uncertain = self._analysis(script)[:3]
            left = set()
            if self.scope != 'modules' and not uncertain and any(table in data for table in ENTRY_KEYED_TABLES):
                left = self.entry_keyed(script, None, python, data, self.reached_units(script) or {})
            self._entry_left[key] = frozenset(left)
        return self._entry_left[key]

    def recorded_tables(self, tables):
        """{table: the value the keys counted it by while it counted whole (ENTRY_KEYED_TABLES 'recorded')} for
        TABLES a key leaves out, in the older form that looks units stored then up (entry_tables 'recorded');
        empty in every other form."""
        if self.entry_tables != 'recorded':
            return {}
        return {table: ENTRY_KEYED_TABLES[table]['recorded'] for table in tables if table in ENTRY_KEYED_TABLES}

    def environment_names(self, script):
        """AMIWIND_* names the stage's code can read; {ENV_ANY} when it builds names dynamically."""
        return self._analysis(script)[3]

    def own_environment_names(self, script):
        """AMIWIND_* names the stage's OWN code can read: environment_names without the names of the code it hands to
        cache keys (keyed_coverage; those count in its key as code, and their caches key what they read themselves).
        {ENV_ANY} as environment_names. Worked out again when the closure came from a stored analysis without it."""
        script = Path(script).resolve()
        key = str(script)
        self._analysis(script)
        if key not in self._own_names:
            try:
                start = script.relative_to(self.root.resolve()).as_posix()
            except ValueError:
                self._own_names[key] = {ENV_ANY}
                return self._own_names[key]
            if self.scope == 'modules':
                _, _, uncertain, constants = self._closure_modules(start)
            else:
                _, _, uncertain, constants = self._closure_symbols(start, 'own-names::' + key)
            names = environment_names(constants, uncertain)
            self._own_names[key] = names if not uncertain else {ENV_ANY}
        return self._own_names[key]

    def _analysis(self, script):
        script = Path(script).resolve()
        key = str(script)
        if key not in self._closures:
            try:
                start = script.relative_to(self.root.resolve()).as_posix()
            except ValueError:
                self._closures[key] = (set(), set(), True, {ENV_ANY})
                self._own_names[key] = {ENV_ANY}
                return self._closures[key]
            if self.scope == 'modules':
                python, data, uncertain, constants = self._closure_modules(start)
            else:
                python, data, uncertain, constants = self._closure_symbols(start, key)
            names = environment_names(constants, uncertain)
            self._own_names[key] = names if not uncertain else {ENV_ANY}
            if self.stage_form and self.scope == 'units':
                # a cache key computed from that code reads it (pass_cache.source_digest, environment): its reach
                # counts in the stage key (BUILD-ROOM-BATCHES-KEY-UNDERDECLARED-48). Stage form with units: by the
                # units that reach runs, as the cache key itself hashes them (index.digest, entry_digest); counted
                # whole, a helper added to a shared module rebuilt the CHIM world (BUILD-KEY-KEYED-REACH-WHOLE-51).
                # Units no reach can name (a function missing from its module) still count whole. The code the
                # keyed code itself hands to a cache key counts too (keyed_coverage follows them all).
                k_python, k_data, k_uncertain, k_names, k_units = self.keyed_coverage(self._keyed.get(key) or ())
                python = set(python) | k_python
                reached = self._reached.setdefault(key, {})
                for path, units in k_units.items():
                    reached[path] = set(reached.get(path, ())) | set(units)
                data = set(data) | k_data
                uncertain = uncertain or k_uncertain
                names = names | k_names
            else:
                for target, function in sorted(self._keyed.get(key) or (), key=lambda item: (item[0], item[1] or '')):
                    k_python, k_data, k_uncertain, k_names = self.companion()._keyed_reach(target, function)
                    data = set(data) | k_python | k_data
                    uncertain = uncertain or k_uncertain
                    names = names | k_names
            self._closures[key] = (python, data, uncertain, names if not uncertain else {ENV_ANY})
        return self._closures[key]

    def keyed_coverage(self, keyed, carried=True):
        """(python files, data files, uncertain, AMIWIND_* names, {python file: units}) a stage key counts for the
        code handed to cache keys, KEYED: [(repository path, function or None for the whole script)]. Stage form
        with units (_analysis): each one by the units its reach runs (_keyed_units), and, transitively, the code that
        reach itself hands to a cache key. Data files: what the reaches name, each module no reach can name a unit of
        (counted whole), and a CHIM label module (shows_chim_label reads it as shown). CARRIED: each function's reach
        without the code its unit inputs carry (entry_units, INPUT_CARRIED_CODE); False: the whole reach.

        The same lines are what a cache that gave a stage a result writes into the stage's trace
        (pass_cache.covered_lines), so a hit names only code the stage key counts: written from the cache's own
        key form (2), whose import-time code holds every class body, the hits named 43 functions of the chim, room,
        area and character stages that their form 3 keys leave out, and their records were refused on every reuse
        (BUILD-STAGE-READS-UNFINGERPRINTED-48)."""
        python, data, uncertain, names, units = set(), set(), False, set(), {}
        pending = sorted(set(keyed), key=lambda item: (item[0], item[1] or ''))
        done = set()
        while pending:
            target, function = pending.pop(0)
            if (target, function) in done:
                continue
            done.add((target, function))
            k_python, k_data, k_uncertain, k_names, k_units = self._keyed_units(target, function, carried)
            if not k_uncertain and any(table in k_data for table in ENTRY_KEYED_TABLES):
                # a table that cache key leaves out (entry_digest) is not code the stage hands to it either
                k_data = set(k_data) - self.entry_keyed(self.root / target, function, k_python, k_data, k_units)
            python |= k_python
            for path, reached in k_units.items():
                units[path] = set(units.get(path, ())) | set(reached)
            # a label module the keyed code reaches still counts whole: shows_chim_label reads it as shown
            data |= (k_python - set(k_units)) | (k_python & CHIM_LABEL_SHOWN) | k_data
            uncertain = uncertain or k_uncertain
            names |= k_names
            nested = self._keyed.get(self._keyed_key(target, function, carried)) or ()
            pending.extend(sorted((item for item in nested if item not in done),
                                  key=lambda item: (item[0], item[1] or '')))
        return python, data, uncertain, names, units

    def _keyed_key(self, relative, function=None, carried=True):
        """The closure key _keyed_units reaches RELATIVE (or its FUNCTION, CARRIED as entry_units) under."""
        script = Path(self.root / relative).resolve()
        return '%s::keyed' % script if function is None else self.entry_key(script, function, carried)

    def _keyed_units(self, relative, function=None, carried=True):
        """(python files, data files, uncertain, AMIWIND_* names, {python file: units}) of the code a cache key
        computed from RELATIVE (as a script, or its FUNCTION's reach) reads, in this index's form, with the units it
        runs (stage keys, _analysis). The code it hands to a cache key in turn: keyed_coverage. CARRIED: as
        entry_units."""
        script = self.root / relative
        if function is None:
            key = '%s::keyed' % Path(script).resolve()
            if key not in self._closures:
                python, data, uncertain, constants = self._closure_symbols(relative, key)
                self._closures[key] = (python, data, uncertain, environment_names(constants, uncertain))
            python, data, uncertain, names = self._closures[key]
            return set(python), set(data), uncertain, set(names), self._reached.get(key) or {}
        if function not in self._module_symbols(relative)['units']:
            return {relative}, set(), False, set(), {}
        python, data, uncertain, units = self.entry_units(script, function, carried=carried)
        names = self._closures[self.entry_key(script, function, carried)][3]
        return set(python), set(data), uncertain, set(names), units

    def _keyed_reach(self, relative, function=None):
        """(python files, data files, uncertain, AMIWIND_* names) a cache key computed from RELATIVE (as a script, or
        its FUNCTION's reach) reads, in this index's form (tools/pass_cache.py keys in form 2)."""
        script = self.root / relative
        if function is None:
            python, data, uncertain = self.closure(script)
            return set(python), set(data), uncertain, set(self.environment_names(script))
        if function not in self._module_symbols(relative)['units']:
            return {relative}, set(), False, set()
        python, data, uncertain, _ = self.entry_units(script, function)
        names = self._closures[self.entry_key(script, function)][3]
        return set(python), set(data), uncertain, set(names)

    def _closure_modules(self, start):
        """The earlier method: every import of every imported module (scope 'modules')."""
        python, constants, uncertain = set(), [], False
        pending = [start]
        while pending:
            relative = pending.pop()
            if relative in python or relative in OUTPUT_NEUTRAL or relative not in self.files:
                continue
            python.add(relative)
            imports, strings, broken = self._parse(relative)
            uncertain = uncertain or broken
            constants.extend(strings)
            folder = relative.rsplit('/', 1)[0] if '/' in relative else ''
            for module, level, names in imports:
                if level:
                    base = folder
                    for _ in range(level - 1):
                        base = base.rsplit('/', 1)[0] if '/' in base else ''
                    targets = [(module, base)] + [(f'{module}.{n}' if module else n, base) for n in names or ()]
                else:
                    targets = [(module, None)] + [(f'{module}.{n}', None) for n in names or ()]
                for target, base in targets:
                    pending.extend(self._module_files(target, base))
            for text, _ in strings:
                # Scripts named by path (spec_from_file_location, subprocess of a repo tool).
                if text.endswith('.py') and '\n' not in text and len(text) < 200:
                    for base in ('', 'tools/', folder + '/' if folder else ''):
                        candidate = posixpath.normpath(base + text)
                        if candidate in self.files:
                            pending.append(candidate)
        data = set()
        segments = set()
        basenames = []
        for text, path_like in constants:
            if len(text) > 400 or '\n' in text:
                continue
            basenames.append(text)
            if path_like:
                for match in re.finditer(r'(?:^|/)([A-Za-z0-9_.-]+)(?=/|$)', text):
                    segments.add(match.group(1))
        for relative in self.files:
            if relative.endswith('.py'):
                continue
            top, _, rest = relative.partition('/')
            if not rest or top in ('tools', 'src'):
                name = relative.rsplit('/', 1)[-1]
                if any(name in text for text in basenames):
                    data.add(relative)
            elif top in segments:
                data.add(relative)
        return python, data, uncertain, constants

    # ----------------------------------------------------------------------
    # Scope 'symbols': what the stage's code can reach

    def _exact_module(self, name, base=None):
        """Repository files that are module NAME itself (not its parent packages)."""
        key = (name, base)
        if key not in self._exact:
            parts = [part for part in name.split('.') if part]
            found = []
            if parts:
                for root in ([base] if base is not None else list(PYTHON_ROOTS)):
                    stem = (root + '/' if root else '') + '/'.join(parts)
                    found += [c for c in (stem + '.py', stem + '/__init__.py') if c in self.files]
            self._exact[key] = found
        return self._exact[key]

    def symbol_key(self, relative, raw):
        """The _SYMBOL_MEMO key of RELATIVE's text RAW in this index's form."""
        return (raw, self.scope == 'units', self.split) + ((relative, 'switches') if self.switch_neutral() else ())

    def _module_symbols(self, relative):
        if relative not in self._symbols:
            raw = (self.root / relative).read_text(encoding='utf-8', errors='replace')
            key = self.symbol_key(relative, raw)
            known = _SYMBOL_MEMO.get(key)
            if known is None:
                text = strip_provenance(raw)
                if len(key) > 3:
                    text = strip_switches(relative, text)
                try:
                    tree = ast.parse(text)
                except SyntaxError:
                    tree = None
                known = _SYMBOL_MEMO[key] = module_symbols(tree, text, refined=key[1], split=key[2])
            self._symbols[relative] = known
        return self._symbols[relative]

    def refresh(self, paths):
        """Forget what this index knew about PATHS (edited files) and every closure."""
        for path in paths:
            self._parsed.pop(path, None)
            self._symbols.pop(path, None)
            self._includes.pop(path, None)
            if self._files is not None and path in self._files:
                self._files._hashes.pop(path, None)
        self._closures.clear()
        self._reached.clear()
        self._keyed.clear()
        self._input_carried.clear()
        self._unit_data.clear()
        self._entry_left.clear()
        self._row_flows.clear()
        self._own_names.clear()
        self._json_values.clear()
        if self._selections is not None:
            self._selections.clear()
        self._companion = None
        self.__dict__.pop('_prefetched', None)

    def reached_units(self, script):
        """{python file: reached units} of a stage script (scopes 'units' and 'symbols'), or None."""
        script = Path(script).resolve()
        self._analysis(script)
        return self._reached.get(str(script))

    def _unit_texts(self, relative, top_format):
        """{unit: text} as unit_digest and unit_hashes hash them: the import-time text without the default-value
        lines of the module's scheduling functions (scheduling_top_text)."""
        texts = dict(self._module_symbols(relative).get('texts') or {})
        top = TOP_TEXT[top_format]
        if top in texts:
            texts[top] = scheduling_top_text(relative, texts[top])
        return texts

    def unit_digest(self, relative, units, top_format=None):
        """SHA-256 over a module's import-time code and the source of each reached function.
        TOP_FORMAT (default: the index's): which form of the import-time code (TOP_FORMATS)."""
        top_format = top_format or self.top_format
        texts = self._unit_texts(relative, top_format)
        text = {'<top>': TOP_TEXT[top_format]}
        rows = {unit: hashlib.sha256(texts[text.get(unit, unit)].encode('utf-8', 'surrogateescape')).hexdigest()
                for unit in sorted(set(units) | {'<top>'}) if text.get(unit, unit) in texts
                and (relative, unit) not in SCHEDULING_UNITS}
        return UNIT_PREFIX[top_format] + digest_json(rows)

    def _closure_symbols(self, start, key=None, entry=None, stop=frozenset()):
        """(python files, data files, uncertain, constants) reachable from START run as a script.

        A module's top level runs when it is imported (its `if __name__ == '__main__'`
        block only when it is the script). A function or class counts once something
        reached names it: a call, a reference (callbacks, tables), `module.name`, or a
        re-export. Decorated definitions, `from m import *`, getattr()/vars() on a
        module and globals() count the whole module; import_module()/__import__()
        with a computed name, eval() or exec() make the closure uncertain (all files).
        STOP: {(path, unit)} not followed in this closure only (entry_units: a loader whose output the caller
        verifies by content); (path, '*') stops the whole module without reading it (code_key.KEY_NEUTRAL: reading
        a module to list its units made the NPC gallery stage read tools/chim/units.py, a file its fingerprint leaves
        out, so the stage was never reused: BUILD-NPC-GALLERY-KEY-NEUTRAL-READ-47).
        """
        reached, pending, constants = set(), [], []
        state = {'uncertain': False}
        whole_done = set()
        keyed = set()     # (module, function or None) handed to a cache key (form 3: _analysis adds their reach)
        stopped = frozenset(path for path, unit in stop if unit == '*')
        narrowed = set()  # C_HEADER_FOLDERS a C_HEADER_READERS module named: its named files and their includes
        # the header readers name only the files they read: stage keys, and a unit key of one function's reach
        # (entry_engine, ENTRY_ENGINE_READ)
        narrow = self.narrow_headers or (entry is not None and not self.stage_form and bool(self.entry_engine))

        def header_folder(text):
            if names_header_folder(text):
                narrowed.add(posixpath.normpath(text.replace('\\', '/')))
                return True
            return False

        def reach(relative, unit):
            if relative in OUTPUT_NEUTRAL or relative in stopped or relative not in self.files or (relative, unit) in reached \
                    or (relative, unit) in OUTPUT_NEUTRAL_UNITS or (relative, unit) in stop:
                return
            reached.add((relative, unit))
            pending.append((relative, unit))

        def reach_module(relative, main=False):
            reach(relative, '<top>')
            if main:
                reach(relative, '<main>')

        def reach_whole(relative):
            if relative in whole_done or relative in OUTPUT_NEUTRAL or relative in stopped or relative not in self.files:
                return
            whole_done.add(relative)
            for unit in self._module_symbols(relative)['units']:
                if unit != '<main>':
                    reach(relative, unit)

        def reach_name(relative, name, chain=()):
            """A top-level unit NAME of RELATIVE named by reached code (as NAME.chain). A class of its own (form 3,
            split_classes): its body, and every method unless the use is Class.static_method (a staticmethod runs
            without an instance, and any instance comes from a bare use of the class, which reaches them all)."""
            reach(relative, name)
            info = self._module_symbols(relative).get('classes', {}).get(name)
            if info is None:
                return
            if chain and chain[0] in info['static']:
                reach(relative, name + '.' + chain[0])
                return
            for method in info['methods']:
                reach(relative, method)

        def keyed_modules(relative, unit, symbols, name):
            """Repository modules the module name NAME (bound in RELATIVE's UNIT) is, for a keyed script."""
            binding = lookup(symbols, unit, name)
            if binding is None:
                return []
            if binding[0] == 'module':
                return self._exact_module(binding[1], relative_base(relative, binding[2]) if binding[2] else None)
            _, module, level, attribute = binding
            return self._exact_module(f'{module}.{attribute}' if module else attribute,
                                      relative_base(relative, level) if level else None)

        def folder_of(relative):
            return relative.rsplit('/', 1)[0] if '/' in relative else ''

        def relative_base(relative, level):
            base = folder_of(relative)
            for _ in range(level - 1):
                base = folder_of(base)
            return base

        def import_targets(relative, module, level, names):
            base = relative_base(relative, level) if level else None
            targets = [(module, base)] + [((f'{module}.{n}' if module else n), base) for n in names or () if n != '*']
            for target, target_base in targets:
                for found in self._module_files(target, target_base):
                    reach_module(found)

        def descend(relative, module, level, chain, whole, seen):
            """Module MODULE (imported in RELATIVE) used as MODULE.chain."""
            base = relative_base(relative, level) if level else None
            files = self._exact_module(module, base)
            for found in files:
                reach_module(found)
            if not chain:
                if whole:
                    for found in files:
                        reach_whole(found)
                return
            head, rest = chain[0], chain[1:]
            if self._exact_module(f'{module}.{head}' if module else head, base):
                descend(relative, f'{module}.{head}' if module else head, level, rest, whole, seen)
                return
            for found in files:
                reach_symbol(found, head, rest, whole, seen)

        def resolve(relative, binding, chain, whole, seen):
            if binding[0] == 'module':
                descend(relative, binding[1], binding[2], chain, whole, seen)
            else:
                _, module, level, attribute = binding
                base = relative_base(relative, level) if level else None
                name = f'{module}.{attribute}' if module else attribute
                if self._exact_module(name, base):
                    descend(relative, name, level, chain, whole, seen)
                else:
                    descend(relative, module, level, (attribute, *chain), whole, seen)

        def reach_symbol(relative, name, chain, whole, seen):
            if (relative, name) in seen or relative in stopped or relative not in self.files:
                return
            seen = seen | {(relative, name)}
            symbols = self._module_symbols(relative)
            if name in symbols['units'] and not name.startswith('<'):
                reach_name(relative, name, () if whole else chain)
                return
            binding = symbols['bindings'].get(name)
            if binding is not None:  # re-exported name
                resolve(relative, binding, chain, whole, seen)

        def lookup(symbols, unit, name):
            facts = symbols['units'][unit]
            if name in facts['bindings']:
                return facts['bindings'][name]
            if name in symbols['bindings']:
                return symbols['bindings'][name]
            return symbols['fallback'].get(name)

        whole_files = set()
        if entry is None:
            reach_module(start, main=True)
        else:
            # one function of the module (entry_digest): its import-time code and that function
            reach_module(start)
            reach(start, entry)
        while pending:
            relative, unit = pending.pop()
            symbols = self._module_symbols(relative)
            if symbols['broken']:
                state['uncertain'] = True
                continue
            facts = symbols['units'].get(unit)
            if facts is None:
                continue
            reach_module(relative)
            if narrow and relative in C_HEADER_READERS:
                constants.extend(item for item in facts['constants'] if not header_folder(item[0]))
            else:
                constants.extend(facts['constants'])
            state['uncertain'] = state['uncertain'] or facts['uncertain']
            for module, level, names in facts['imports']:
                import_targets(relative, module, level, names)
            for module, level in facts['star']:
                base = relative_base(relative, level) if level else None
                for found in self._exact_module(module, base):
                    reach_whole(found)
            for module in facts['dynamic_imports']:
                for found in self._module_files(module, None):
                    reach_module(found)
            if facts['globals']:
                reach_whole(relative)
            if self.stage_form:
                # code handed to a cache key: read in the key's own form (_keyed_reach), not reached here
                for name, function in facts.get('keyed', ()):
                    for target in [relative] if name is None else keyed_modules(relative, unit, symbols, name):
                        keyed.add((target, function))
            for name in facts['names'] | facts['whole']:
                if name in symbols['units'] and not name.startswith('<'):
                    reach_name(relative, name)
                    continue
                binding = lookup(symbols, unit, name)
                if binding is not None:
                    resolve(relative, binding, (), name in facts['whole'] or binding[0] == 'module'
                            or self._binding_is_module(relative, binding), frozenset())
            for name, chain in facts['attributes']:
                if name in symbols['units'] and not name.startswith('<'):
                    reach_name(relative, name, chain)
                    continue
                binding = lookup(symbols, unit, name)
                if binding is not None:
                    resolve(relative, binding, chain, False, frozenset())
            folder = folder_of(relative)
            # a script path a unit of SCRIPT_LABELS names only as a label: not followed in a unit key's entry reach
            # that came to the module from another one (its own entries keep it: SCRIPT_LABELS)
            labels = (entry is not None and not self.stage_form and self.entry_labels and relative != start
                      and (relative, unit) in SCRIPT_LABELS and runs_no_files(self._text(relative)))
            # A declared run plan unit (RUN_PLAN_LABELS) in a module that cannot run a file names scripts only as
            # text, in every key form.
            plans = (relative, unit) in RUN_PLAN_LABELS and runs_no_files(self._text(relative))
            # a list whose files are only hashed (HASHED_LISTS): each counts whole in a stage key, none is a run
            hashed = (self.stage_form and (relative, unit) in HASHED_LISTS
                      and hashes_only(self._text(relative), unit))
            if hashed:
                whole_files |= {text for text, _ in facts['constants'] if text in self.files}
            for text, _ in () if labels else facts['constants']:
                # Scripts named by path (spec_from_file_location, a repository tool run as a subprocess).
                if text.endswith('.py') and '\n' not in text and len(text) < 200 and not plans and not hashed:
                    for base in ('', 'tools/', folder + '/' if folder else ''):
                        candidate = posixpath.normpath(base + text)
                        # A module naming itself ('generator': 'tools/cell_progress.py' in its own output) is a
                        # label, not a run of its command line: following it reached its main() and every file
                        # main() can name (BUILD-CELL-PROGRESS-KEY-BUGS-35: all of docs/, the bug register too).
                        # A unit that starts a Python process (sys.executable) may run itself: followed then.
                        if candidate in self.files and (candidate != relative
                                                        or ('sys', ('executable',)) in facts['attributes']):
                            reach_module(candidate, main=True)
        python = {relative for relative, _ in reached}
        units = {}
        for relative, unit in reached:
            units.setdefault(relative, set()).add(unit)
        if key is not None:
            self._reached[key] = units
            self._keyed[key] = keyed
        paths = [path for relative, unit in reached
                 for path in self._module_symbols(relative)['units'].get(unit, {}).get('paths', ())
                 if not (narrow and relative in C_HEADER_READERS and header_folder(path[0]))]
        data = self._match_data(constants, paths) | whole_files
        if narrowed:
            data |= self.include_closure(path for path in data if path.startswith(tuple(f + '/' for f in narrowed)))
        return python, data, state['uncertain'], constants

    def _binding_is_module(self, relative, binding):
        """True when a 'from' binding names a submodule (a bare use of it counts the whole module)."""
        if binding[0] != 'from':
            return True
        _, module, level, attribute = binding
        base = None
        if level:
            base = relative.rsplit('/', 1)[0] if '/' in relative else ''
            for _ in range(level - 1):
                base = base.rsplit('/', 1)[0] if '/' in base else ''
        return bool(self._exact_module(f'{module}.{attribute}' if module else attribute, base))

    def _maps(self):
        if self._data_maps is None:
            suffixes, folders, names = {}, {}, {}
            for relative in self.files:
                if relative.endswith('.py'):
                    continue
                parts = relative.split('/')
                for index in range(len(parts)):
                    suffixes.setdefault('/'.join(parts[index:]), set()).add(relative)
                names.setdefault(parts[-1], set()).add(relative)
                for end in range(1, len(parts)):
                    for index in range(end):
                        folders.setdefault('/'.join(parts[index:end]), set()).add(relative)
            self._data_maps = suffixes, folders, names
        return self._data_maps

    def include_closure(self, seeds):
        """SEEDS and every repository file their #include "..." lines reach, transitively: resolved next to the
        including file, then in each of C_HEADER_FOLDERS (the engine's -I folders). Every include counts, conditional
        or not; a name found nowhere (a header generated into the build folder, a system header) names nothing."""
        found, pending = set(), [path for path in seeds if path in self.files]
        while pending:
            path = pending.pop()
            if path in found:
                continue
            found.add(path)
            if not path.endswith(C_SOURCE_SUFFIXES):
                continue
            if path not in self._includes:
                text = (self.root / path).read_text(encoding='utf-8', errors='replace')
                folder = path.rsplit('/', 1)[0] if '/' in path else ''
                targets = []
                for name in C_INCLUDE.findall(text):
                    for base in (folder,) + C_HEADER_FOLDERS:
                        candidate = posixpath.normpath(base + '/' + name if base else name)
                        if candidate in self.files:
                            targets.append(candidate)
                            break
                self._includes[path] = targets
            pending.extend(self._includes[path])
        return found

    def _match_data(self, constants, paths, context=()):
        """Non-Python repository files that reached code names.

        A literal path (a string with '/', or the constant parts of ROOT / 'config' /
        'towns.json', Path(...), os.path.join(...)) names one file, or a whole folder
        when it ends at a folder, continues with a computed part or contains a
        wildcard; a bare file name names every file with that name. CONTEXT: data files
        the rest of the reach names, read as registries too (FOLDER / row['KEY'] below),
        when one unit's names are matched alone (entry_table_left).
        """
        suffixes, folders, names = self._maps()
        data = set()
        literals = list(paths)
        for text, _ in constants:
            if len(text) > 400 or '\n' in text:
                continue
            for token in re.findall(r'[A-Za-z0-9_.+-]+', text):
                data |= names.get(token, set())
            if '/' in text or '\\' in text:
                literals.append((text, False))
        keyed = []

        def folder_files(parts, literal):
            if len(parts) > 1:
                return set(folders.get(literal, set()))
            # One name ('src', 'config'): a folder at the top or next to the code
            # (Path(__file__).parent / 'name'), not every nested folder of that name.
            return {path for prefix in ('', 'tools/', 'src/') for path in folders.get(literal, set())
                    if path.startswith(prefix + literal + '/')}

        for text, open_ended in literals:
            if len(text) > 400 or '\n' in text:
                continue
            parts = [part for part in text.replace('\\', '/').split('/') if part not in ('', '.', '..')]
            if isinstance(open_ended, tuple) and open_ended[0] == 'py':
                if parts and self.stage_form:          # stage keys (form 3); the unit caches keep their reach
                    data |= self._python_files(parts, open_ended[1])
                continue
            for index, part in enumerate(parts):
                if any(mark in part for mark in '*?['):
                    parts, open_ended = parts[:index], True
                    break
            if not parts:
                continue
            literal = '/'.join(parts)
            if isinstance(open_ended, tuple):
                keyed.append((parts, literal, open_ended[1]))
                continue
            if not open_ended:
                data |= suffixes.get(literal, set())
            data |= folder_files(parts, literal)
        # FOLDER / row['KEY'] (scope 'units'): the files that rows of a JSON registry in that
        # folder, itself named by the code, give under KEY (config/towns.json rows name
        # config/balmora.json ...). No registry, or no such value: the whole folder.
        for parts, literal, key in keyed:
            candidates = folder_files(parts, literal)
            folders_seen = {path.rsplit('/', 1)[0] for path in candidates}
            registries = sorted(path for path in data | set(context) if path.endswith('.json')
                                and path.rsplit('/', 1)[0] in folders_seen
                                and path.rsplit('/', 1)[0].endswith(literal))
            named = set()
            for registry in registries:
                base = registry.rsplit('/', 1)[0] + '/'
                for value in self._json_values_for(registry, key):
                    named |= {path for path in candidates if path == posixpath.normpath(base + value)}
            data |= named if named else candidates
        return data

    def _python_files(self, parts, recursive=False):
        """The .py files of the folder PARTS names (FOLDER.glob('*.py') in reached code; RECURSIVE: below it too). One
        name ('mwscript') is a folder at the top, in tools/ or in src/, as in _match_data."""
        literal = '/'.join(parts)
        bases = (literal,) if len(parts) > 1 else (literal, 'tools/' + literal, 'src/' + literal)
        found = set()
        for path in self.files:
            if not path.endswith('.py'):
                continue
            folder = path.rsplit('/', 1)[0] if '/' in path else ''
            for base in bases:
                inside = folder == base or (len(parts) > 1 and folder.endswith('/' + base))
                below = recursive and (folder.startswith(base + '/') or (len(parts) > 1 and '/' + base + '/' in folder))
                if inside or below:
                    found.add(path)
                    break
        return found

    def _json_values_for(self, relative, key):
        """Every string value stored under KEY anywhere in a JSON file of the repository."""
        if (relative, key) not in self._json_values:
            found = set()
            try:
                document = json.loads((self.root / relative).read_text(encoding='utf-8'))
            except (OSError, ValueError):
                document = None
            pending = [document]
            while pending:
                value = pending.pop()
                if isinstance(value, dict):
                    for name, item in value.items():
                        if name == key and isinstance(item, str):
                            found.add(item)
                        pending.append(item)
                elif isinstance(value, list):
                    pending.extend(value)
            self._json_values[(relative, key)] = found
        return self._json_values[(relative, key)]

    def unit_hashes(self, relative, units, top_format=None):
        """{unit: SHA-256 of its text} for UNITS of a module (the parts unit_digest hashes), None for a unit the
        module no longer has; None when the module is gone or cannot be read (B7 narrowed reuse)."""
        top_format = top_format or self.top_format
        if relative not in self.files:
            return None
        symbols = self._module_symbols(relative)
        if symbols.get('broken'):
            return None
        texts = self._unit_texts(relative, top_format)
        text = {'<top>': TOP_TEXT[top_format]}
        return {unit: (hashlib.sha256(texts[text.get(unit, unit)].encode('utf-8', 'surrogateescape')).hexdigest()
                       if text.get(unit, unit) in texts else None) for unit in sorted(units)
                if (relative, unit) not in SCHEDULING_UNITS}

    def selection(self, script, top_format=None):
        """({path: digest} a stage's fingerprint covers, uncertain).

        Scope 'units': a reached module counts as its import-time code plus the source of
        each reached function (unit_digest), so an edit to a function the stage never
        reaches keeps the fingerprint; data files and the other scopes: whole files.
        """
        done = self.__dict__.get('_prefetched', {}).get(('selection', str(Path(script).resolve()),
                                                          top_format or self.top_format))
        if done is not None:
            # computed by prefetch_selections in a worker process (BUILD-REUSE-CHECK-ONE-CORE-59)
            return dict(done[0]), done[1]
        if self._selections is None:
            return self._selection(script, top_format)
        key = (str(Path(script).resolve()), top_format or self.top_format)
        done = self._selections.get(key)
        if done is None:
            done = self._selections[key] = self._selection(script, top_format)
        return dict(done[0]), done[1]

    def _selection(self, script, top_format=None):
        """selection() worked out (no memo)."""
        python, data, uncertain = self.closure(script)
        files = self.files
        if uncertain:
            return dict(files), True
        units = self.reached_units(script) if self.scope == 'units' else None
        selected = {}
        for path in python | data:
            if path not in files:
                continue
            fixed = content_keyed_value(path, self.content_keyed)
            if fixed is not None:
                selected[path] = fixed          # keyed by what it hands out (CONTENT_KEYED_READERS)
                continue
            # a module whose bytes the code reads as data (FOLDER.glob('*.py')) counts whole, also when reached
            if units is not None and path in units and path.endswith('.py') and path not in data:
                selected[path] = self.unit_digest(path, units[path], top_format)
            else:
                counts, value = self._keyed_source(path, lambda: self.shows_chim_label(script),
                                                   lambda: self.names_version(script),
                                                   lambda: self.names_chim_label(script))
                if counts:
                    selected[path] = value
        if self.engine_facts and self.narrow_headers:
            import engine_facts
            selected = engine_facts.narrow(self, script, selected, C_HEADER_FOLDERS, C_HEADER_READERS)
        selected.update(self.recorded_tables(self._left_tables(script)))
        selected.update((path, files[path]) for path in self.hashed_files(script))
        return selected, False

    def hashed_files(self, script):
        """The files that a list of HASHED_LISTS in the reach of the stage SCRIPT hashes, byte for byte: each counts in the
        stage's key by its bytes, whatever else the key knows it by (its functions, CONTENT_KEYED_READERS' fixed text)."""
        if not self.stage_form:
            return set()
        python = self.closure(script)[0]
        reached = self.reached_units(script)
        found = set()
        for path, unit in HASHED_LISTS:
            if (unit in reached.get(path, ()) if reached is not None else path in python) \
                    and hashes_only(self._text(path), unit):
                facts = self._module_symbols(path)['units'].get(unit, {})
                found |= {text for text, _ in facts.get('constants', ()) if text in self.files}
        return found

    def previous_selections(self, script):
        """{older top format: selection} of SCRIPT, for reuse sources fingerprinted in an older form (comparable).
        Form 3 reaches other units (classes of their own, keyed scripts, globbed Python files), so forms 1 and 2
        come from a companion index of form 2, which reaches what the stage keys reached before."""
        done = self.__dict__.get('_prefetched', {}).get(('previous', str(Path(script).resolve()), self.top_format))
        if done is not None:
            return {form: dict(value) for form, value in done.items()}
        if self.top_format < 3:
            return {form: self.selection(script, form)[0] for form in TOP_FORMATS if form < self.top_format}
        companion = self.companion()
        # form 3 and later share the stage reach: from this index (form 4 differs from 3 in the import-time text only)
        return {form: (companion if form < 3 else self).selection(script, form)[0]
                for form in TOP_FORMATS if form < self.top_format}

    def companion(self):
        """The form 2 index of the same checkout (previous_selections; None-free: self when this index is older)."""
        if self.top_format < 3:
            return self
        if self._companion is None:
            self._companion = SourceIndex(self.root, scope=self.scope, top_format=2,
                                          chim_label_keys=self.chim_label_keys, narrow_headers=self.narrow_headers,
                                          engine_facts=self.engine_facts, content_keyed=self.content_keyed,
                                          entry_tables=self.entry_tables, nested_keys=self.nested_keys,
                                          entry_engine=self.entry_engine, entry_labels=self.entry_labels,
                                          chim_package_label=self.chim_package_label,
                                          constant_tables=self.constant_tables)
            self._companion._files = self.files       # the same checkout: its file hashes once
            if self._selections is not None:
                self._companion._selections = {}      # the pre-flight's memo for both forms
        return self._companion

    def digest(self, script, exclude=()):
        """(digest, files, uncertain) of SCRIPT's selection; EXCLUDE: repository paths left out (a cache's own
        key code in that cache's keys, pass_cache.PASS_KEY_NEUTRAL)."""
        selected, uncertain = self.selection(script)
        selected = {path: value for path, value in selected.items() if path not in exclude}
        return digest_json(selected), len(selected), uncertain

    def entry_units(self, script, function, stop=(), carried=True):
        """(python files, data files, uncertain, {python file: reached units}) of the code FUNCTION of SCRIPT can
        reach (as entry_digest). STOP: {(repository path, unit)} the reach does not follow, for a caller that keys
        what such a unit returns by its content instead of by its code (chim.collision.stair_code_selection: the
        frame loader, whose output every walk checks against its key). CARRIED (no STOP given): the reach without
        the code its unit inputs carry (INPUT_CARRIED_CODE, input_carried); False: the whole reach."""
        script = Path(script).resolve()
        stop = frozenset(stop)
        if carried and not stop:
            stop = self.input_carried(script, function) | self.nested_key_stop(script, function)
        key = '%s::%s' % (script, function) + (
            '::stop ' + ' '.join(sorted('%s:%s' % unit for unit in stop)) if stop else '')
        if key not in self._closures:
            start = script.relative_to(self.root.resolve()).as_posix()
            if function not in self._module_symbols(start)['units']:
                raise ValueError('No function %s in %s' % (function, start))
            python, data, uncertain, constants = self._closure_symbols(start, key, entry=function, stop=stop)
            self._closures[key] = (python, data, uncertain, environment_names(constants, uncertain))
        python, data, uncertain, _ = self._closures[key]
        return python, data, uncertain, self._reached.get(key) or {}

    def entry_key(self, script, function, carried=True):
        """The closure key entry_units keeps FUNCTION of SCRIPT's reach under (its AMIWIND_* names: _closures[key][3])."""
        script = Path(script).resolve()
        stop = (self.input_carried(script, function) | self.nested_key_stop(script, function)) if carried \
            else frozenset()
        return '%s::%s' % (script, function) + (
            '::stop ' + ' '.join(sorted('%s:%s' % unit for unit in stop)) if stop else '')

    def input_carried(self, script, function):
        """The stop {(module, '*')} of the INPUT_CARRIED_CODE rule for FUNCTION of SCRIPT when it holds for this
        checkout, else empty: the reach with the rule's modules left out is certain, has no broken module, and no
        reached unit outside those modules imports one of them or names one of the rule's tables but its consumers."""
        try:
            relative = Path(script).resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return frozenset()
        memo = self._input_carried
        if (relative, function) in memo:
            return memo[(relative, function)]
        found = frozenset()
        for rule in INPUT_CARRIED_CODE.values():
            if (relative, function) not in rule['entries'] or not all(m in self.files for m in rule['modules']):
                continue
            stop = frozenset((module, '*') for module in rule['modules'])
            python, data, uncertain, units = self.entry_units(script, function, stop=stop)
            holds = not uncertain and not (set(rule['modules']) & set(python))
            for path in sorted(python) if holds else ():
                if not path.endswith('.py'):
                    continue
                symbols = self._module_symbols(path)
                if symbols.get('broken'):
                    holds = False
                    break
                for unit in sorted(units.get(path) or symbols['units']):
                    facts = symbols['units'].get(unit)
                    if facts is None or (path, unit) in rule['consumers']:
                        continue
                    if any(_unit_reads_table(facts, name, module) for module, name in rule['modules'].items()) or \
                            any(_unit_names_file(facts, table) for table in rule['tables']):
                        holds = False
                        break
                if not holds:
                    break
            if holds and not any(table in data for table in rule['tables']):
                found = found | stop
        memo[(relative, function)] = found
        return found

    def nested_key_stop(self, script, function):
        """The stop {(module, unit)} of NESTED_KEY_CODE for FUNCTION of SCRIPT in a unit key (forms 1 and 2, nested_keys)
        when it holds for this checkout, else empty: each listed unit that, in the reach with it left out (and the
        input-carried code left out as usual), no reached unit names but its declared consumers. The reach is then
        certain and has no broken module. A stage key (form 3) never leaves it out."""
        if self.stage_form or not self.nested_keys:
            return frozenset()
        try:
            relative = Path(script).resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return frozenset()
        memo = self._nested_stop
        if (relative, function) in memo:
            return memo[(relative, function)]
        carried = self.input_carried(script, function)
        # the reach as keyed without this rule (the same closure entry_units keeps): a unit it never reaches needs no stop
        _, _, _, reached = self.entry_units(script, function, stop=carried, carried=False)
        found = frozenset()
        for (module, unit), consumers in sorted(NESTED_KEY_CODE.items()):
            if unit not in (reached.get(module) or ()) or (relative, function) == (module, unit):
                continue
            stop = carried | found | {(module, unit)}
            python, data, uncertain, units = self.entry_units(script, function, stop=stop)
            holds = not uncertain
            for path in sorted(python) if holds else ():
                if not path.endswith('.py'):
                    continue
                symbols = self._module_symbols(path)
                if symbols.get('broken'):
                    holds = False
                    break
                for name in sorted(units.get(path) or ()):
                    if (path, name) in consumers:
                        continue
                    facts = symbols['units'].get(name)
                    if facts is not None and _unit_names_unit(symbols, facts, path, module, unit):
                        holds = False
                        break
                if not holds:
                    break
            if holds:
                found = found | {(module, unit)}
        memo[(relative, function)] = found
        return found

    def row_carried(self, script, function, python, data, units):
        """The tables of ROW_CARRIED_TABLES that the reach of FUNCTION of SCRIPT (PYTHON files, DATA files, {python
        file: reached UNITS}, as entry_units gives them) reads only by the rule's consumers: those leave its key. A
        table the reach does not name, a reader unit outside the rule's 'reads', or any other reached unit that imports
        the reader or names the table (a module with no unit list: every unit of it) keeps the table whole."""
        try:
            relative = Path(script).resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return set()
        carried = set()
        for table, rule in (ROW_CARRIED_TABLES.get((relative, function)) or {}).items():
            if 'held' in rule:
                continue                # the form with the readers in the worker's module: counted as recorded
            if table not in data or not set(units.get(rule['reader']) or ()) <= rule['reads']:
                continue
            found = set()
            for path in sorted(python):
                if path == rule['reader'] or not path.endswith('.py'):
                    continue
                symbols = self._module_symbols(path)
                if symbols.get('broken'):
                    found.add((path, '*'))
                    continue
                for unit in sorted(units.get(path) or symbols['units']):
                    facts = symbols['units'].get(unit)
                    if facts is not None and _unit_reads_table(facts, rule['module'], table):
                        found.add((path, unit))
            if found <= rule['consumers']:
                carried.add(table)
        return carried

    def entry_keyed(self, script, function, python, data, units):
        """The tables of ENTRY_KEYED_TABLES that leave the key of SCRIPT (its FUNCTION's reach; None: the script as
        run) whose reach is PYTHON, DATA and {python file: reached UNITS} (entry_table_left); none in the earlier form
        (entry_tables False)."""
        if not self.entry_tables:
            return set()
        try:
            start = Path(script).resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return set()
        return {table for table in ENTRY_KEYED_TABLES if table in data
                and self.entry_table_left(table, start, function, python, data, units)}

    def _unit_names_data(self, path, unit, facts, context=None):
        """The data files the constants and paths of one unit name by themselves (_match_data of that unit alone: a
        file, a folder or a pattern that holds it), once per unit. CONTEXT: the data files of the whole reach, whose
        registries resolve a computed name under a folder as the reach's own match does (FOLDER / row['KEY']: the
        town configs config/towns.json names, not every file of config/)."""
        key = (path, unit)
        if key not in self._unit_data:
            self._unit_data[key] = frozenset(self._match_data(facts.get('constants') or (), facts.get('paths') or ()))
        if not context or not any(isinstance(extra, tuple) for _, extra in facts.get('paths') or ()):
            return self._unit_data[key]
        return frozenset(self._match_data(facts.get('constants') or (), facts.get('paths') or (), context=context))

    def _text(self, relative):
        return (self.root / relative).read_text(encoding='utf-8', errors='replace')

    def entry_table_left(self, table, start, function, python, data, units, why=None):
        """True when TABLE (ENTRY_KEYED_TABLES) leaves the key of START's FUNCTION (None: START run as a script) with
        the reach PYTHON, DATA, UNITS: no reached unit can read it but the rule's carried readers of that entry, each
        reading only its own model's row. Fails closed: anything the text does not show keeps the table whole. WHY (a
        list): gets the reason the table stays, when it does."""
        why = [] if why is None else why

        def keeps(reason):
            why.append(reason)
            return False
        rule = ENTRY_KEYED_TABLES[table]
        reader = rule['reader']
        if table not in data:
            return keeps('the reach does not name the table')
        if reader not in self.files:
            return keeps('no reader module %s' % reader)
        if start == reader:
            return keeps('the reader itself is the script')
        if rule.get('row_flow'):
            reason = self.row_flow(start, function, python, data, units).get(table)
            return True if reason is None else keeps(reason)
        reads = table_readers(self._text(reader), table)
        if not reads:
            return keeps('the reader module looks names up at run time, reads the table at import, or reads none')
        allowed = rule['carried'].get((start, function), frozenset()) if function is not None else frozenset()
        reader_module = reader.rsplit('/', 1)[-1][:-3]
        script_names = {reader, reader.rsplit('/', 1)[-1]}
        modules = sorted(set(python) | {path for path in data if path.endswith('.py')})
        for path in modules:
            if path == reader or path not in self.files:
                continue
            symbols = self._module_symbols(path)
            if symbols.get('broken'):
                return keeps('%s does not parse' % path)
            whole = path in data or not units.get(path)
            folder = path.rsplit('/', 1)[0] if '/' in path else ''
            for unit in sorted(symbols['units'] if whole else units[path]):
                facts = symbols['units'].get(unit)
                if facts is None:
                    continue
                where = '%s %s' % (path, unit)
                if table in self._unit_names_data(path, unit, facts, context=data):
                    return keeps(where + ' names the table, or a folder or pattern that holds it')
                if (path, unit) in allowed:
                    if '.' in unit or not reads_own_entry(self._text(path), unit, reads, rule['entry_args']):
                        return keeps(where + ' reads more than its own row')
                    continue
                for text, _ in facts.get('constants') or ():
                    if isinstance(text, str) and text.endswith('.py') and '\n' not in text and len(text) < 200 \
                            and any(posixpath.normpath(base + text) == reader
                                    for base in ('', 'tools/', folder + '/' if folder else '')) \
                            and not ((path, unit) in rule['labels'] and runs_no_files(self._text(path))):
                        return keeps(where + ' may run the reader as a script')
                for module, level, names in facts.get('imports') or ():
                    base = None
                    if level:
                        base = folder
                        for _ in range(level - 1):
                            base = base.rsplit('/', 1)[0] if '/' in base else ''
                    if reader in self._module_files(module, base) and (not names or '*' in names
                                                                       or set(names) & reads):
                        return keeps(where + ' imports a reader (%s)' % ', '.join(
                            sorted(set(names or ()) & reads) or ['the module whole']))
                    if any(reader in self._exact_module('%s.%s' % (module, n) if module else n, base)
                           for n in names or () if n != '*'):
                        return keeps(where + ' imports the reader module by name')
                if any(reader in self._module_files(module, None) or module.split('.')[-1] == reader_module
                       for module, _ in facts.get('star') or ()):
                    return keeps(where + ' imports every name of the reader module')
                if any(reader in self._module_files(m, None) or m.split('.')[-1] == reader_module
                       for m in facts.get('dynamic_imports') or ()):
                    return keeps(where + ' imports the reader module by a computed name')
                if any(str(text) in script_names for text, _ in facts.get('paths') or ()):
                    return keeps(where + " names the reader's file")
        return True

    def constant_tables_left(self, python, data, units):
        """{table of CONSTANT_NAMED_TABLES: its fixed value} for the tables a unit key of the reach PYTHON, DATA and
        {python file: reached UNITS} (entry_units, certain) counts as that value (constant_table_left); empty in a stage
        key, in the earlier form (constant_tables False) and outside scope 'units'."""
        if not self.constant_tables or self.stage_form or self.scope != 'units':
            return {}
        return {table: rule['recorded'] for table, rule in CONSTANT_NAMED_TABLES.items()
                if table in data and self.constant_table_left(table, python, data, units)}

    def row_tables_recorded(self, script, function, python, data, units):
        """{table: the value its rule recorded} for the tables of ROW_CARRIED_TABLES in the form with readers in the
        worker's module ('held') that the unit key of FUNCTION of SCRIPT, reach PYTHON, DATA and {python file: reached
        UNITS} (entry_units, certain), counts as that value (reader_rows_hold); empty where constant_tables_left is."""
        if not self.constant_tables or self.stage_form or self.scope != 'units':
            return {}
        try:
            relative = Path(script).resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return {}
        return {table: rule['recorded'] for table, rule in (ROW_CARRIED_TABLES.get((relative, function)) or {}).items()
                if 'held' in rule and table in data and self.reader_rows_hold(table, rule, python, data, units)}

    def reader_rows_hold(self, table, rule, python, data, units, why=None):
        """True when the reach PYTHON, DATA, UNITS reads TABLE only as the in-module row RULE says (ROW_CARRIED_TABLES,
        the form with 'held'): its module names it only in its constant, which only builds the path, the readers and
        converters ask it as the rule was written for (reader_problem), and no reached unit but those the rule allows
        for it names a held name (by its own name in the module, a from-import of any alias, module.NAME), names the
        table or a folder or pattern that holds it, reads the module whole (globals() in it, a star import, the module
        used as a value) or imports it by a computed name. Fails closed: anything the text does not show keeps the
        table's bytes. WHY (a list): gets the reason the table keeps them, when it does."""
        why = [] if why is None else why

        def keeps(reason):
            why.append(reason)
            return False
        module, constant = rule['reader'], rule['constant']
        stem = module.rsplit('/', 1)[-1][:-3]
        if table not in data:
            return keeps('the reach does not name the table')
        if module not in self.files or module not in python:
            return keeps('the reach names the table but does not hold %s' % module)
        if self._module_symbols(module).get('broken'):
            return keeps('%s does not parse' % module)
        split = self.constant_split(module, constant)
        if split is None:
            return keeps('%s binds %s otherwise than once, at its top level, as a path it only builds' % (module, constant))
        rest, binding = split
        if table not in self._match_data(binding['constants'], binding['paths']):
            return keeps('%s of %s does not name the table' % (constant, module))
        top = self._module_symbols(module)['units'].get('<top>') or {}
        for kind in ('constants', 'paths'):
            def naming(items, kind=kind):
                return [repr(item) for item in items or () if table in (
                    self._match_data([item], [], context=data) if kind == 'constants'
                    else self._match_data([], [item], context=data))]
            own = naming(binding.get(kind))
            for item in naming(top.get(kind)):
                if item not in own:
                    return keeps('%s <top> names the table outside %s' % (module, constant))
                own.remove(item)
        problem = self.reader_problem(rule)
        if problem:
            return keeps(problem)
        for path in sorted(set(python) | {path for path in data if path.endswith('.py')}):
            if path not in self.files:
                continue
            symbols = self._module_symbols(path)
            if symbols.get('broken'):
                return keeps('%s does not parse' % path)
            whole = path in data or not units.get(path)
            for unit in sorted(symbols['units'] if whole else units[path]):
                facts = symbols['units'].get(unit)
                if facts is None:
                    continue
                where = '%s %s' % (path, unit)
                if path == module and unit == '<top>':
                    facts = rest
                    named = self._match_data(facts.get('constants') or (), facts.get('paths') or (), context=data)
                else:
                    named = self._unit_names_data(path, unit, facts, context=data)
                if table in named:
                    return keeps(where + ' names the table, or a folder or pattern that holds it')
                if path == module and (facts.get('globals') or unit == '<top>' and top.get('globals')):
                    return keeps(where + ' reads its module whole')
                folder = path.rsplit('/', 1)[0] if '/' in path else ''
                for name, allowed in sorted(rule['held'].items()):
                    if (path, unit) in allowed:
                        continue
                    if _unit_names_unit(symbols, facts, path, module, name) or path == module and any(
                            each == name for each, _ in facts.get('attributes') or ()):
                        return keeps(where + ' names %s, or uses %s as a value' % (name, stem))
                    for imported, level, names in facts.get('imports') or ():
                        if name not in (names or ()) and '*' not in (names or ()):
                            continue
                        base = None
                        if level:
                            base = folder
                            for _ in range(level - 1):
                                base = base.rsplit('/', 1)[0] if '/' in base else ''
                        if module in self._module_files(imported, base) or imported.split('.')[-1] == stem:
                            return keeps(where + ' imports %s from %s' % (name, stem))
                both = (facts, top) if path == module and unit == '<top>' else (facts,)
                if any(module in self._module_files(name, None) or name.split('.')[-1] == stem
                       for each in both for name, _ in each.get('star') or ()):
                    return keeps(where + ' imports every name of %s' % stem)
                if any(module in self._module_files(name, None) or name.split('.')[-1] == stem
                       for each in both for name in each.get('dynamic_imports') or ()):
                    return keeps(where + ' imports %s by name' % stem)
        return True

    def reader_problem(self, rule):
        """None when the readers and converters of the in-module row RULE (ROW_CARRIED_TABLES, the form with 'held')
        ask the table as the rule was written for: the loader's code is the recorded code ('code', function_code), the
        asker asks the loader only whether its model is listed (_asks_membership) and each unit allowed to name the
        asker asks it only about the placements it chose from its cell (_asks_placed_models); else why not."""
        memo = self.__dict__.setdefault('_reader_problems', {})
        key = (rule['reader'], rule['loader'], rule['asker'], rule['code'])
        if key in memo:
            return memo[key]

        def functions(path):
            try:
                tree = ast.parse((self.root / path).read_text(encoding='utf-8', errors='replace'))
            except (OSError, SyntaxError):
                return None, {}
            return tree, {node.name: node for node in tree.body
                          if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        module = rule['reader']
        found = None
        if module not in self.files or function_code(
                (self.root / module).read_text(encoding='utf-8', errors='replace'), rule['loader']) != rule['code']:
            found = '%s %s is not the code the rule was written for' % (module, rule['loader'])
        if found is None:
            tree, defined = functions(module)
            asker = defined.get(rule['asker'])
            if asker is None or _bindings_of(tree, rule['asker']) != 1 or not _asks_membership(asker, rule['loader']):
                found = '%s %s asks %s otherwise than whether its model is listed' % (
                    module, rule['asker'], rule['loader'])
        for path, unit in sorted(rule['held'].get(rule['asker']) or ()) if found is None else ():
            tree, defined = functions(path) if path in self.files else (None, {})
            node = defined.get(unit)
            if node is None or _bindings_of(tree, unit) != 1 or not _asks_placed_models(
                    node, rule['asker'], rule['asked'], rule['chosen_by'], rule['module']):
                found = '%s %s asks %s about other models than the placements it chose from its cell' % (
                    path, unit, rule['asker'])
                break
        memo[key] = found
        return found

    def constant_table_left(self, table, python, data, units, why=None):
        """True when nothing in the reach PYTHON, DATA, UNITS can read TABLE (CONSTANT_NAMED_TABLES): its module names it
        only in its constant, which only builds the path, and no reached unit names that constant or the table, reads
        the module whole or imports it by name. Fails closed: anything the text does not show keeps the table's bytes.
        WHY (a list): gets the reason the table keeps them, when it does."""
        why = [] if why is None else why

        def keeps(reason):
            why.append(reason)
            return False
        rule = CONSTANT_NAMED_TABLES[table]
        module, constant = rule['module'], rule['constant']
        stem = module.rsplit('/', 1)[-1][:-3]
        if table not in data:
            return keeps('the reach does not name the table')
        if module not in self.files or module not in python:
            return keeps('the reach names the table but does not hold %s' % module)
        if self._module_symbols(module).get('broken'):
            return keeps('%s does not parse' % module)
        split = self.constant_split(module, constant)
        if split is None:
            return keeps('%s binds %s otherwise than once, at its top level, as a path it only builds' % (module, constant))
        rest, binding = split
        if table not in self._match_data(binding['constants'], binding['paths']):
            return keeps('%s of %s does not name the table' % (constant, module))
        # the module's own import-time unit as the key reads it: every name in it that names the table is one of the
        # constant's statement (so a statement the split leaves out still keeps the bytes)
        top = self._module_symbols(module)['units'].get('<top>') or {}
        for kind in ('constants', 'paths'):
            def naming(items, kind=kind):
                return [repr(item) for item in items or () if table in (
                    self._match_data([item], [], context=data) if kind == 'constants'
                    else self._match_data([], [item], context=data))]
            own = naming(binding.get(kind))
            for item in naming(top.get(kind)):
                if item not in own:
                    return keeps('%s <top> names the table outside %s' % (module, constant))
                own.remove(item)
        for path in sorted(set(python) | {path for path in data if path.endswith('.py')}):
            if path not in self.files:
                continue
            symbols = self._module_symbols(path)
            if symbols.get('broken'):
                return keeps('%s does not parse' % path)
            whole = path in data or not units.get(path)
            for unit in sorted(symbols['units'] if whole else units[path]):
                facts = symbols['units'].get(unit)
                if facts is None:
                    continue
                where = '%s %s' % (path, unit)
                if path == module and unit == '<top>':
                    # the import-time code without the constant's own statement and a reader's bare default
                    facts = rest
                    named = self._match_data(facts.get('constants') or (), facts.get('paths') or (), context=data)
                else:
                    named = self._unit_names_data(path, unit, facts, context=data)
                if table in named:
                    return keeps(where + ' names the table, or a folder or pattern that holds it')
                if path == module and (facts.get('globals') or unit == '<top>' and top.get('globals')):
                    return keeps(where + ' reads its module whole')
                if _unit_names_unit(symbols, facts, path, module, constant) or path == module and any(
                        name == constant for name, _ in facts.get('attributes') or ()):
                    return keeps(where + ' names %s, or uses %s as a value' % (constant, stem))
                folder = path.rsplit('/', 1)[0] if '/' in path else ''
                for name, level, names in facts.get('imports') or ():
                    if constant not in (names or ()) and '*' not in (names or ()):
                        continue
                    base = None
                    if level:
                        base = folder
                        for _ in range(level - 1):
                            base = base.rsplit('/', 1)[0] if '/' in base else ''
                    if module in self._module_files(name, base) or name.split('.')[-1] == stem:
                        return keeps(where + ' imports %s from %s' % (constant, stem))
                both = (facts, top) if path == module and unit == '<top>' else (facts,)
                if any(module in self._module_files(name, None) or name.split('.')[-1] == stem
                       for each in both for name, _ in each.get('star') or ()):
                    return keeps(where + ' imports every name of %s' % stem)
                if any(module in self._module_files(name, None) or name.split('.')[-1] == stem
                       for each in both for name in each.get('dynamic_imports') or ()):
                    return keeps(where + ' imports %s by name' % stem)
        return True

    def constant_split(self, module, constant):
        """(the facts of MODULE's import-time code without the one statement that binds CONSTANT and without CONSTANT
        given bare as a function's default value, that statement's own facts), as module_symbols makes '<top>' in this
        index's form, or None when CONSTANT is not bound exactly once in MODULE, by a top-level `CONSTANT = <path>` that
        only builds a path (_path_only), or MODULE does not parse (CONSTANT_NAMED_TABLES). A reader's bare default
        is read when that function runs: the function's own unit names CONSTANT, so reaching it keeps the table."""
        key = (module, constant)
        if key in self._constant_split:
            return self._constant_split[key]
        found = None
        raw = (self.root / module).read_text(encoding='utf-8', errors='replace')
        text = strip_provenance(raw)
        if len(self.symbol_key(module, raw)) > 3:
            text = strip_switches(module, text)
        try:
            tree = ast.parse(text)
        except SyntaxError:
            tree = None
        if tree is not None and not self.split and _bindings_of(tree, constant) == 1:
            refined = self.scope == 'units'
            docstrings = _docstring_ids(tree)
            constants = module_constants(tree) if refined else {}
            tables = lazy_tables(tree)
            rest, moved, statement = [], set(), None
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.decorator_list:
                    for default in [*node.args.defaults, *(d for d in node.args.kw_defaults if d is not None)]:
                        if isinstance(default, ast.Name) and default.id == constant:
                            continue
                        rest.append(default)
                        if refined and path_value(default):
                            moved.add(id(default))    # read when its function runs (module_symbols path_defaults)
                elif id(node) in tables:
                    continue                          # a literal table: its own unit (lazy_tables)
                elif isinstance(node, ast.If) and _is_main_guard(node.test):
                    rest.extend(node.orelse)
                elif isinstance(node, ast.Assign) and len(node.targets) == 1 \
                        and isinstance(node.targets[0], ast.Name) and node.targets[0].id == constant:
                    statement = node
                else:
                    rest.append(node)
            if statement is not None and _path_only(statement.value):
                facts = _unit_facts(rest, docstrings, constants, refined)
                if moved:
                    kept = _unit_facts([node for node in rest if id(node) not in moved], docstrings, constants, refined)
                    facts['paths'], facts['constants'] = kept['paths'], kept['constants']
                found = (facts, _unit_facts([statement], docstrings, constants, refined))
        self._constant_split[key] = found
        return found

    def row_flow(self, start, function, python, data, units):
        """{table of ROW_TABLES: the reason it stays in the key of START's FUNCTION (None: START run as a script) with
        the reach PYTHON, DATA, UNITS, or None when it leaves} (_RowFlow), once per reach."""
        key = (start, function, frozenset(python), frozenset(data))
        found = self._row_flows.get(key)
        if found is None:
            found = self._row_flows[key] = _RowFlow(self, start, function, python, data, units).check()
        return found

    def entry_digest(self, script, function, exclude=(), carried=True):
        """(digest, files, uncertain) of the code one function of SCRIPT can reach: the module's import-time code,
        the function, and everything they reach (scope 'units' or 'symbols'), not the script's main flow. A per-unit
        cache keyed by its worker function is not rekeyed by an edit elsewhere in the same tool. EXCLUDE: as in
        digest(). CARRIED: without the code the unit's inputs carry (entry_units); False: the whole reach."""
        found = self._entry_digest(script, function, exclude, carried)
        recorded = NESTED_KEY_RECORDED.get(self.nested_keys) if isinstance(self.nested_keys, str) else None
        if recorded and carried and not found[2] and self.scope == 'units':
            try:
                relative = Path(script).resolve().relative_to(self.root.resolve()).as_posix()
            except ValueError:
                return found
            now, then = recorded.get((relative, function)) or (None, None)
            if found[0] == now:
                return then, found[1], found[2]
        return found

    def _entry_digest(self, script, function, exclude, carried):
        if self.scope == 'modules':
            return self.digest(script, exclude)
        selected, uncertain = self.entry_selection(script, function, exclude, carried)
        return digest_json(selected), len(selected), uncertain

    def entry_selection(self, script, function, exclude=(), carried=True):
        """({path: digest} the unit key of FUNCTION of SCRIPT counts, uncertain): what _entry_digest hashes (scope
        'units' or 'symbols'), before the older forms' recorded digests (entry_digest)."""
        python, data, uncertain, units = self.entry_units(script, function, carried=carried)
        files = self.files
        if uncertain:
            return {path: value for path, value in files.items() if path not in exclude}, True
        reached = units
        # a table the unit's inputs carry by rows (ROW_CARRIED_TABLES) leaves the key while the reach reads it only so;
        # so does a table no reached unit reads, or only the rows the unit's inputs carry (ENTRY_KEYED_TABLES)
        left = self.entry_keyed(script, function, python, data, units) if self.scope == 'units' else set()
        carried = (self.row_carried(script, function, python, data, units) | left) if self.scope == 'units' else set()
        # a table its module names in a constant that nothing in the reach can read counts as its fixed value
        # (CONSTANT_NAMED_TABLES), and so does a table the reach reads only as its in-module row rule says, whose rows
        # the unit's inputs carry (ROW_CARRIED_TABLES 'held'; the constant's value first)
        constant = {**self.row_tables_recorded(script, function, python, data, units),
                    **self.constant_tables_left(python, data, units)} if self.scope == 'units' else {}
        units = units if self.scope == 'units' else None
        selected = self.recorded_tables(left)
        for path in python | data:
            if path not in files or path in exclude or path in carried:
                continue
            if path in constant:
                selected[path] = constant[path]
                continue
            fixed = content_keyed_value(path, self.content_keyed)
            if fixed is not None:
                selected[path] = fixed          # keyed by what it hands out (CONTENT_KEYED_READERS)
                continue
            if units is not None and path in units and path.endswith('.py') and path not in data:
                selected[path] = self.unit_digest(path, units[path])
            else:
                counts, value = self._keyed_source(path, lambda: self.shows_chim_label(script, function),
                                                   lambda: self.names_version(script, function),
                                                   lambda: self.names_chim_label(script, function))
                if counts:
                    selected[path] = value
        if self.entry_engine_reach(script, function, carried):
            import engine_facts
            version = engine_facts.VERSION if self.entry_engine is True else int(self.entry_engine)
            selected = engine_facts.narrow(self, script, selected, C_HEADER_FOLDERS, C_HEADER_READERS,
                                           reached=reached, version=version)
        return selected, False

    def entry_engine_reach(self, script, function, carried=True):
        """True when the unit key of FUNCTION of SCRIPT reads its engine files by their use (ENTRY_ENGINE_READ): a
        unit-form index with entry_engine, scope 'units', and a reach whose header readers named an engine folder."""
        if not self.entry_engine or self.stage_form or self.scope != 'units':
            return False
        python, _, uncertain, reached = self.entry_units(script, function, carried=carried)
        if uncertain:
            return False
        for relative in sorted(C_HEADER_READERS & set(python)):
            units = self._module_symbols(relative)['units']
            for unit in reached.get(relative, ()):
                facts = units.get(unit) or {}
                if any(names_header_folder(text) for text, _ in facts.get('constants', ())) \
                        or any(names_header_folder(path[0]) for path in facts.get('paths', ())):
                    return True
        return False


# --------------------------------------------------------------------------
# Static facts of one module (scope 'symbols')

INTROSPECTION_CALLS = {'getattr', 'hasattr', 'setattr', 'delattr', 'vars', 'dir', 'reload'}
DYNAMIC_IMPORT_CALLS = {'import_module', '__import__'}


def environment_names(constants, uncertain=False):
    """AMIWIND_* names in CONSTANTS; {ENV_ANY} when a name is built at run time (a bare prefix)."""
    if uncertain:
        return {ENV_ANY}
    found = set()
    for text, _ in constants:
        if ENV_PREFIX not in text:
            continue
        for match in re.finditer(r'AMIWIND_[A-Za-z0-9_]*', text):
            name = match.group(0)
            if ENV_NAME.fullmatch(name):
                found.add(name)
            else:  # 'AMIWIND_' or 'AMIWIND_X_' + computed rest
                return {ENV_ANY}
    return found


def _docstring_ids(tree):
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                found.add(id(first.value))
    return found


def _flatten_path(node):
    """Operands of a ROOT / 'a' / name chain, left to right."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return _flatten_path(node.left) + _flatten_path(node.right)
    return [node]


# Path expressions with loop names (loop_choices) are read once per combination of the names'
# values; more combinations than this read the expression as before (computed parts).
MAX_PATH_CHOICES = 64


def loop_choices(walked):
    """{name: (text, ...)} for names that a unit binds only as the target of ONE for loop (or
    comprehension) over a written-out sequence, at a position where every element is a string:
    `for name, file, reader in [('Balmora', 'balmora.json', regions), ('Seyda Neen', 'seyda_area.json', seyda)]`
    makes file one of the two names. A path built from it (ROOT / 'config' / file) names those
    files, not the whole folder (BUILD-SURVEY-KEY-CONFIG-35: the world survey's key counted
    every file under config/). A name bound any other way in the unit (assignment, another
    loop, with/except/import/def/match, a parameter, global/nonlocal) has no choices, so a key
    never under-declares. Two refinements (BUILD-OPTION-RECORD-KEYS-STAGES-47): the sequence may be a local
    name bound once to a written-out sequence and read only as loop sequences; and a name a for loop binds
    that is also bound elsewhere has the loop's values at the reads inside that loop's body (keyed by id() of
    the read) when the body never binds it again."""
    stores, other = {}, set()
    for node in walked:
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            stores[node.id] = stores.get(node.id, 0) + 1
        elif isinstance(node, ast.ExceptHandler) and node.name:
            other.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            other.update((alias.asname or alias.name).split('.')[0] for alias in node.names)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            other.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            other.update(node.names)
        elif isinstance(node, ast.arg):
            other.add(node.arg)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            other.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            other.add(node.rest)
    # A local name bound once to a written-out sequence and read only as the sequence of for loops
    # (`files = [('debug-commands.txt', b'AWDC1'), ...]` then `for name, magic in files`) is that sequence
    # (BUILD-OPTION-RECORD-KEYS-STAGES-47: build_aga.py stage_debug_catalogues read three named files of config/,
    # and its key counted the whole folder). Any other read of the name (a call, an attribute such as
    # .append, an index, an argument) keeps it unknown, so a key never under-declares.
    sequences, loads, iters = {}, {}, set()
    for node in walked:
        if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                and isinstance(node.value, (ast.List, ast.Tuple))):
            sequences[node.targets[0].id] = node.value
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            loads[node.id] = loads.get(node.id, 0) + 1
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)) and isinstance(node.iter, ast.Name):
            iters.add(id(node.iter))
    loop_reads = {}
    for node in walked:
        if isinstance(node, ast.Name) and id(node) in iters:
            loop_reads[node.id] = loop_reads.get(node.id, 0) + 1
    sequences = {name: value for name, value in sequences.items()
                 if stores.get(name) == 1 and name not in other and loads.get(name, 0) == loop_reads.get(name, 0)}
    found, by_read = {}, {}
    for node in walked:
        if not isinstance(node, (ast.For, ast.AsyncFor, ast.comprehension)):
            continue
        # The sequence is written out ([...] or (...)), here or in a local name (sequences); only the target's
        # string positions must be literal (`for name, file, reader in [('Balmora', 'balmora.json', regions), ...]`).
        sequence = node.iter
        if isinstance(sequence, ast.Name) and sequence.id in sequences:
            sequence = sequences[sequence.id]
        if not isinstance(sequence, (ast.List, ast.Tuple)) or not sequence.elts:
            continue
        target = node.target
        if isinstance(target, ast.Name):
            positions = [(None, target.id)]
        elif isinstance(target, (ast.Tuple, ast.List)) and all(isinstance(e, ast.Name) for e in target.elts):
            positions = list(enumerate(e.id for e in target.elts))
        else:
            continue
        for index, name in positions:
            options = []
            for element in sequence.elts:
                if index is not None:
                    if not isinstance(element, (ast.Tuple, ast.List)) or len(element.elts) != len(target.elts)                             or any(isinstance(e, ast.Starred) for e in element.elts):
                        options = None
                        break
                    element = element.elts[index]
                if not (isinstance(element, ast.Constant) and isinstance(element.value, str)):
                    options = None
                    break
                options.append(element.value)
            if options is None:
                continue
            options = tuple(dict.fromkeys(options))
            found[name] = options
            if isinstance(node, ast.comprehension) or stores.get(name) == 1 or name in other:
                continue
            # The name is bound elsewhere in the unit too (another loop: `for name, raw in payloads`): its reads
            # inside THIS loop's body still have this loop's values, provided the body never binds it again and
            # the read is not inside a nested function, lambda or class (late binding). Keyed by the read's node.
            body = [item for statement in node.body for item in _walk_same_scope(statement)]
            if any(isinstance(item, ast.Name) and item.id == name and isinstance(item.ctx, (ast.Store, ast.Del))
                   for item in body):
                continue
            for item in body:
                if isinstance(item, ast.Name) and item.id == name and isinstance(item.ctx, ast.Load):
                    by_read[id(item)] = options
    chosen = {name: options for name, options in found.items() if stores.get(name) == 1 and name not in other}
    chosen.update(by_read)
    return chosen


def _walk_same_scope(node):
    """ast.walk without descending into nested functions, lambdas and classes (their names bind late)."""
    pending = [node]
    while pending:
        item = pending.pop()
        yield item
        if item is not node and isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        pending.extend(ast.iter_child_nodes(item))


def _literal_runs(operands, constants=None, refined=True, choices=None):
    if refined and choices:
        # A loop name with known string values (loop_choices): one reading per combination.
        # Keys: a name (one loop binds it in the unit) or id() of one read (its loop's body; loop_choices).
        def known(operand):
            return choices.get(id(operand)) or choices.get(operand.id)
        chosen = [index for index, operand in enumerate(operands)
                  if isinstance(operand, ast.Name) and known(operand) and operand.id not in (constants or {})]
        combinations = 1
        for index in chosen:
            combinations *= len(known(operands[index]))
        if chosen and combinations <= MAX_PATH_CHOICES:
            from itertools import product
            runs = []
            for values in product(*(known(operands[index]) for index in chosen)):
                expanded = list(operands)
                for index, value in zip(chosen, values):
                    expanded[index] = ast.Constant(value)
                runs.extend(_literal_runs(expanded, constants, refined))
            return runs
    """[(path, open_ended)] for each run of string constants in a path expression.

    Constants inside a computed operand ('a' if x else 'b', f'{name}.json') count as
    literals of their own (a file or a folder with that name). A module constant
    (REGISTRY = 'towns.json') counts as its value. A run followed by a lookup with a
    constant key (ROOT / 'config' / row['config']) is open-ended with ('key', 'config'):
    the files that registry rows in that folder name under that key (_match_data); the
    key itself is not a path.
    """
    runs, current = [], []
    constants = (constants or {}) if refined else {}
    for operand in operands:
        if isinstance(operand, ast.Constant) and isinstance(operand.value, str):
            current.append(operand.value)
            continue
        if isinstance(operand, ast.Name) and operand.id in constants:
            current.append(constants[operand.id])
            continue
        keyed = (refined and isinstance(operand, ast.Subscript) and isinstance(operand.slice, ast.Constant)
                 and isinstance(operand.slice.value, str))
        runs.extend((node.value, False) for node in ast.walk(operand)
                    if isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and not (keyed and node is operand.slice))
        if current:
            runs.append(('/'.join(current), ('key', operand.slice.value) if keyed else True))
            current = []
    if current:
        runs.append(('/'.join(current), False))
    return runs


def module_constants(tree):
    """{NAME: 'text'}: upper-case names bound once in a module, at its top level, to a string."""
    if tree is None:
        return {}
    bound = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            for target in (node.targets if isinstance(node, ast.Assign) else [node.target]):
                for name in ast.walk(target):
                    if isinstance(name, ast.Name):
                        bound[name.id] = bound.get(name.id, 0) + 1
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.With, ast.AsyncWith, ast.NamedExpr, ast.Global,
                               ast.Nonlocal, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Import,
                               ast.ImportFrom, ast.ExceptHandler)):
            names = []
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names = [node.name]
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                names = list(node.names)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [(alias.asname or alias.name).split('.')[0] for alias in node.names]
            elif isinstance(node, ast.ExceptHandler) and node.name:
                names = [node.name]
            elif isinstance(node, ast.NamedExpr):
                names = [node.target.id]
            elif isinstance(node, (ast.For, ast.AsyncFor)):
                names = [n.id for n in ast.walk(node.target) if isinstance(n, ast.Name)]
            elif isinstance(node, (ast.With, ast.AsyncWith)):
                names = [n.id for item in node.items if item.optional_vars is not None
                         for n in ast.walk(item.optional_vars) if isinstance(n, ast.Name)]
            for name in names:
                bound[name] = bound.get(name, 0) + 2  # never a constant
    found = {}
    for statement in tree.body:
        if (isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name)
                and isinstance(statement.value, ast.Constant) and isinstance(statement.value.value, str)):
            name = statement.targets[0].id
            if name.isupper() and bound.get(name) == 1:
                found[name] = statement.value.value
    return found


def _is_sys_path(node):
    """sys.path, or a slice/item of it."""
    if isinstance(node, ast.Subscript):
        node = node.value
    return (isinstance(node, ast.Attribute) and node.attr == 'path' and isinstance(node.value, ast.Name)
            and node.value.id == 'sys')


def import_path_nodes(walked):
    """ids of every node inside an import search path entry: sys.path.insert/append/extend(...) arguments
    and values assigned to sys.path (or a slice of it), site.addsitedir(...). Such a folder is where Python
    looks for modules (the imports themselves are followed), not a data file the code reads: counting
    Path(__file__).parents[1] / 'tools' as a read named every non-Python file under tools/, so a new bug
    page (tools/release-files.json) rebuilt interior, census, harvest and chim (BUILD-KEY-OVERBROAD-33)."""
    found = set()
    for node in walked:
        values = []
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr in ('insert', 'append', 'extend') and _is_sys_path(node.func.value):
                values = node.args
            elif node.func.attr == 'addsitedir' and isinstance(node.func.value, ast.Name) and node.func.value.id == 'site':
                values = node.args
        elif isinstance(node, (ast.Assign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(_is_sys_path(target) for target in targets):
                values = [node.value]
        for value in values:
            found.update(id(inner) for inner in ast.walk(value))
    # for p in (ROOT / 'tools', ROOT / 'src'): sys.path.insert(0, str(p)): the loop's folders are search paths
    # when its variable is only ever used as one.
    for node in walked:
        if not (isinstance(node, ast.For) and isinstance(node.target, ast.Name)):
            continue
        name = node.target.id
        uses = [inner for statement in node.body for inner in ast.walk(statement)
                if isinstance(inner, ast.Name) and inner.id == name]
        if uses and all(id(use) in found or _search_path_use(node.body, use) for use in uses):
            found.update(id(inner) for inner in ast.walk(node.iter))
    return found


def _search_path_use(body, use):
    """USE (a Name) is an argument of sys.path.remove/insert/append or of a str() inside one, or the
    subject of an `in sys.path` test."""
    for statement in body:
        for node in ast.walk(statement):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and _is_sys_path(node.func.value)                     and node.func.attr in ('insert', 'append', 'remove', 'index', 'count')                     and any(use is inner for argument in node.args for inner in ast.walk(argument)):
                return True
            if isinstance(node, ast.Compare) and any(_is_sys_path(c) for c in node.comparators)                     and any(use is inner for inner in ast.walk(node.left)):
                return True
    return False


# Calls that key a cache by the code of the modules they are given (tools/pass_cache.py): PassCache.open and
# UnitCache.open take (name, options, *scripts), source_digest and previous_digests take (*scripts). A script is a
# module (__file__, module.__file__), whose whole script reach is read and hashed (SourceIndex.digest), or
# (module, 'function'), whose function's reach is (entry_digest).
KEYED_OPENERS = frozenset({'PassCache', 'UnitCache'})
KEYED_DIGESTS = frozenset({'source_digest', 'previous_digests'})


def keyed_scripts(call):
    """[(module name or None for this module, function or None)] that CALL hands to a cache key (KEYED_OPENERS,
    KEYED_DIGESTS). The key computation reads every file of that reach: the stage that makes the call reads them,
    so its own key must cover them (BUILD-ROOM-BATCHES-KEY-UNDERDECLARED-48: the room stage keyed its resident
    bakes with UnitCache.open(..., __file__) of tools/prepare_area.py, whose script reach it did not have, and
    read 17 files outside its key)."""
    func = call.func
    if isinstance(func, ast.Attribute) and func.attr == 'open' and isinstance(func.value, ast.Name) \
            and func.value.id in KEYED_OPENERS:
        arguments = call.args[2:]
    elif (func.attr if isinstance(func, ast.Attribute) else getattr(func, 'id', '')) in KEYED_DIGESTS:
        arguments = call.args
    else:
        return []

    def module_of(node):
        if isinstance(node, ast.Name) and node.id == '__file__':
            return ''
        if isinstance(node, ast.Attribute) and node.attr == '__file__' and isinstance(node.value, ast.Name):
            return node.value.id
        return None
    found = []
    for argument in arguments:
        if isinstance(argument, ast.Tuple) and len(argument.elts) == 2 and isinstance(argument.elts[1], ast.Constant) \
                and isinstance(argument.elts[1].value, str):
            module = module_of(argument.elts[0])
            if module is not None:
                found.append((module or None, argument.elts[1].value))
            continue
        module = module_of(argument)
        if module is not None:
            found.append((module or None, None))
    return found


def _unit_facts(nodes, docstrings, constants=None, refined=True):
    facts = {'names': set(), 'attributes': set(), 'imports': [], 'bindings': {}, 'star': [], 'constants': [],
             'paths': [], 'whole': set(), 'globals': False, 'dynamic_imports': [], 'uncertain': False, 'keyed': []}
    under_attribute, path_parts, inner = set(), set(), set()
    walked = [node for root in nodes for node in ast.walk(root)]
    search_paths = import_path_nodes(walked) if refined else set()
    choices = loop_choices(walked) if refined else {}
    for node in walked:
        if refined and isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and id(node) in inner:
            continue  # part of a longer ROOT / 'a' / 'b' chain, read whole below (ast.walk is breadth-first)
        if id(node) in search_paths:
            continue  # an import search path entry (import_path_nodes), not a data read
        if isinstance(node, ast.Attribute):
            chain, value = [node.attr], node.value
            while isinstance(value, ast.Attribute):
                chain.append(value.attr)
                value = value.value
            if isinstance(value, ast.Name):
                facts['attributes'].add((value.id, tuple(reversed(chain))))
            if isinstance(node.value, ast.Name):
                under_attribute.add(id(node.value))
                if node.attr == '__dict__':  # module.__dict__[name]: the whole module
                    facts['whole'].add(node.value.id)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            # Only the whole chain counts: ROOT / 'config' / 'towns.json' names one file, while its
            # inner ROOT / 'config' read alone would name the whole folder (BUILD-CACHE-OVERBROAD-33).
            nested = [node.left, node.right]
            while nested:
                part = nested.pop()
                if isinstance(part, ast.BinOp) and isinstance(part.op, ast.Div):
                    inner.add(id(part))
                    nested += [part.left, part.right]
            operands = _flatten_path(node)
            path_parts.update(id(operand) for operand in operands)
            facts['paths'].extend(_literal_runs(operands, constants, refined, choices))
        elif isinstance(node, ast.Call):
            function = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, 'id', '')
            if function in PATH_CALLS:
                path_parts.update(id(argument) for argument in node.args)
                facts['paths'].extend(_literal_runs(node.args, constants, refined, choices))
            if function in ('glob', 'rglob') and isinstance(node.func, ast.Attribute) and node.args \
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str) \
                    and node.args[0].value.endswith('.py'):
                # FOLDER.glob('*.py'): the Python files of that folder are read as data (their bytes hashed, such as
                # prepare_mwscript.compiler_identity), not imported; ('py', recursive) names them (_match_data).
                # Data files of a folder never count .py files, so the mwscript stage read tools/mwscript/measure.py
                # outside its key (BUILD-MWSCRIPT-KEY-UNDERDECLARED-48)
                receiver, pattern = node.func.value, node.args[0].value
                recursive = function == 'rglob' or '**' in pattern or '/' in pattern
                if isinstance(receiver, ast.BinOp) and isinstance(receiver.op, ast.Div):
                    facts['paths'].extend((text, ('py', recursive)) for text, open_ended in
                                          _literal_runs(_flatten_path(receiver), constants, refined, choices)
                                          if open_ended is False)
            facts['keyed'].extend(keyed_scripts(node))
            if function in INTROSPECTION_CALLS:
                if node.args and isinstance(node.args[0], ast.Name):
                    facts['whole'].add(node.args[0].id)
                elif function == 'vars' and not node.args:
                    facts['globals'] = True
            elif function in ('globals', 'locals'):
                facts['globals'] = True
            elif function in DYNAMIC_IMPORT_CALLS:
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    facts['dynamic_imports'].append(node.args[0].value)
                else:
                    facts['uncertain'] = True
            elif (isinstance(node.func, ast.Name) and function in ('eval', 'exec')) or function in ('run_path', 'run_module'):
                facts['uncertain'] = True
        elif isinstance(node, ast.Import):
            for alias in node.names:
                facts['imports'].append((alias.name, 0, None))
                if alias.asname:
                    facts['bindings'][alias.asname] = ('module', alias.name, 0)
                else:
                    first = alias.name.split('.')[0]
                    facts['bindings'][first] = ('module', first, 0)
        elif isinstance(node, ast.ImportFrom):
            names = [alias.name for alias in node.names]
            facts['imports'].append((node.module or '', node.level, names))
            for alias in node.names:
                if alias.name == '*':
                    facts['star'].append((node.module or '', node.level))
                else:
                    facts['bindings'][alias.asname or alias.name] = ('from', node.module or '', node.level, alias.name)
    for node in walked:
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and id(node) not in under_attribute:
            facts['names'].add(node.id)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings:
            facts['constants'].append((node.value, '/' in node.value or id(node) in path_parts))
        elif isinstance(node, (ast.BinOp, ast.JoinedStr)):
            joined = folded_string(node)
            if joined is not None:
                facts['constants'].append((joined, '/' in joined or id(node) in path_parts))
    return facts


def folded_string(node):
    """The text of a string built only from literals ('cell_progress' + '_build.py', f'{"a"}b.py'), else None.

    A name written in parts is still a name: a script started as a subprocess, or a data file, named that
    way is followed like a plain literal (BUILD-CHIM-KEY-UNDERDECLARED-35: the CHIM stage started
    tools/cell_progress_build.py by a name in two parts, so its fingerprint left out the 8 files it ran)."""
    if isinstance(node, ast.Constant):
        return node.value if isinstance(node.value, str) else None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = folded_string(node.left), folded_string(node.right)
        return None if left is None or right is None else left + right
    if isinstance(node, ast.JoinedStr):
        parts = []
        for value in node.values:
            if isinstance(value, ast.FormattedValue):
                if value.format_spec is not None or value.conversion != -1:
                    return None
                value = value.value
            text = folded_string(value)
            if text is None:
                return None
            parts.append(text)
        return ''.join(parts)
    return None


def _is_main_guard(test):
    if not isinstance(test, ast.Compare) or len(test.ops) != 1 or not isinstance(test.ops[0], ast.Eq):
        return False
    sides = [test.left, test.comparators[0]]
    return (any(isinstance(side, ast.Name) and side.id == '__name__' for side in sides)
            and any(isinstance(side, ast.Constant) and side.value == '__main__' for side in sides))


def lazy_tables(tree):
    """{id(statement): name} of top-level literal tables: `NAME = {...}`, [...], (...) or a set whose value is a
    literal (ast.literal_eval) and whose NAME no other top-level statement binds. A table only matters to the code
    that reads it, so it is its own unit like a plain function: a stage whose reached code never names it does
    not hash it (BUILD-SCHEDULER-TABLE-KEY-35: the scheduler's DEPENDENCIES table in tools/build_parallel.py
    was import-time code of every stage). A module read whole (globals(), module.__dict__, `from m import *`)
    still reaches every table."""
    bound = {}
    for statement in tree.body:
        names = set()
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(statement.name)
        for node in ast.walk(statement):
            if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                names.add(node.id)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                names.update((alias.asname or alias.name).split('.')[0] for alias in node.names)
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                names.update(node.names)
        for name in names:
            bound[name] = bound.get(name, 0) + 1
    tables = {}
    for statement in tree.body:
        if not (isinstance(statement, ast.Assign) and len(statement.targets) == 1
                and isinstance(statement.targets[0], ast.Name)
                and isinstance(statement.value, (ast.Dict, ast.List, ast.Tuple, ast.Set))):
            continue
        name = statement.targets[0].id
        if name.startswith('__') or bound.get(name) != 1:
            continue
        try:
            ast.literal_eval(statement.value)
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            continue
        tables[id(statement)] = name
    return tables


METHOD_DECORATORS = frozenset({'staticmethod', 'classmethod', 'property'})
PROPERTY_PARTS = frozenset({'setter', 'getter', 'deleter'})


def split_classes(tree):
    """{id(statement): (name, {method unit: [statements]}, {static methods})} of the plain classes of a module, the
    classes that are units of their own in form 3 (BUILD-STAGE-KEY-WHOLE-CLASS-48: an edit to one method of
    actor_grounding._Fitter, which the CHIM stage reaches only for two static methods, rekeyed the CHIM and room
    stages, because a class was import-time code of its module). Plain: a top-level class bound once, without
    decorators, keywords (metaclass) or bases other than builtin classes (a repository base class could register its
    subclasses on import), whose body holds only a docstring, pass, literal assignments and methods with literal
    default values and no decorators but staticmethod, classmethod and property ones. Defining such a class runs
    nothing but its own text, so it matters only to the code that names it. A method unit is 'Class.method'."""
    import builtins
    bound = {}
    for statement in tree.body:
        names = set()
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(statement.name)
        for node in ast.walk(statement):
            if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                names.add(node.id)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                names.update((alias.asname or alias.name).split('.')[0] for alias in node.names)
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                names.update(node.names)
        for name in names:
            bound[name] = bound.get(name, 0) + 1

    def plain_decorator(node):
        if isinstance(node, ast.Name):
            return node.id in METHOD_DECORATORS
        return isinstance(node, ast.Attribute) and node.attr in PROPERTY_PARTS and isinstance(node.value, ast.Name)

    found = {}
    for statement in tree.body:
        if not isinstance(statement, ast.ClassDef) or statement.decorator_list or statement.keywords \
                or bound.get(statement.name) != 1 or statement.name.startswith('<'):
            continue
        if not all(isinstance(base, ast.Name) and isinstance(getattr(builtins, base.id, None), type)
                   for base in statement.bases):
            continue
        methods, static, plain = {}, set(), True
        for index, item in enumerate(statement.body):
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                defaults = [*item.args.defaults, *(d for d in item.args.kw_defaults if d is not None)]
                if not all(plain_decorator(d) for d in item.decorator_list) or not all(_literal(d) for d in defaults):
                    plain = False
                    break
                methods.setdefault(statement.name + '.' + item.name, []).append(item)
                if [getattr(d, 'id', None) for d in item.decorator_list] == ['staticmethod']:
                    static.add(item.name)
            elif isinstance(item, ast.Pass) or (index == 0 and isinstance(item, ast.Expr)
                                                 and isinstance(item.value, ast.Constant)
                                                 and isinstance(item.value.value, str)):
                continue
            elif isinstance(item, ast.Assign) and all(isinstance(t, ast.Name) for t in item.targets) \
                    and _literal(item.value):
                continue
            elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name) \
                    and (item.value is None or _literal(item.value)):
                continue
            else:
                plain = False
                break
        if plain:
            # a name defined twice (a property and its setter) is one method unit; a static method is partial
            # only when it is the one definition of its name
            static = {name for name in static if len(methods[statement.name + '.' + name]) == 1}
            found[id(statement)] = (statement.name, methods, static)
    return found


PATH_BUILDERS = frozenset({'Path', 'PurePath', 'PurePosixPath', 'PureWindowsPath'})


def path_value(node):
    """True for a default value that only builds a path and reads nothing: ROOT / 'config', Path(ROOT, 'x'),
    PurePath(...) of names, module.attribute and string literals (no keywords, no other call). module_symbols:
    the files such a default names are read only when its function runs (BUILD-OPTION-RECORD-KEYS-STAGES-47)."""
    def part(item):
        if isinstance(item, ast.Constant):
            return isinstance(item.value, str)
        if isinstance(item, ast.Name):
            return True
        if isinstance(item, ast.Attribute):
            return part(item.value)
        return built(item)

    def built(item):
        if isinstance(item, ast.BinOp) and isinstance(item.op, ast.Div):
            return part(item.left) and part(item.right)
        if isinstance(item, ast.Call) and not item.keywords and item.args:
            function = item.func.attr if isinstance(item.func, ast.Attribute) else getattr(item.func, 'id', '')
            return function in PATH_BUILDERS and all(part(argument) for argument in item.args)
        return False
    return built(node)


def _path_only(node):
    """True for an expression that only builds a path and reads nothing (CONSTANT_NAMED_TABLES): string literals and
    names, attributes of them (__file__, ROOT, .parent, .parents), an integer subscript of one (.parents[1]), `/`
    between them, a call of a path builder (PATH_BUILDERS) with such arguments, and resolve() or absolute() with none."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, str)
    if isinstance(node, ast.Name):
        return True
    if isinstance(node, ast.Attribute):
        return _path_only(node.value)
    if isinstance(node, ast.Subscript):
        return isinstance(node.slice, ast.Constant) and type(node.slice.value) is int and _path_only(node.value)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return _path_only(node.left) and _path_only(node.right)
    if isinstance(node, ast.Call) and not node.keywords:
        if isinstance(node.func, ast.Attribute) and node.func.attr in ('resolve', 'absolute'):
            return not node.args and _path_only(node.func.value)
        function = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, 'id', '')
        return function in PATH_BUILDERS and bool(node.args) and all(_path_only(argument) for argument in node.args)
    return False


def _bindings_of(tree, name):
    """How many times the module TREE binds NAME anywhere: assignments and deletions, function and class names and
    parameters, imports, `global` and `nonlocal`, exception names (CONSTANT_NAMED_TABLES needs exactly one)."""
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)) and node.id == name:
            count += 1
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == name:
            count += 1
        elif isinstance(node, ast.arg) and node.arg == name:
            count += 1
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            count += sum(1 for alias in node.names if (alias.asname or alias.name.split('.')[0]) == name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)) and name in node.names:
            count += 1
        elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name == name:
            count += 1
        elif isinstance(node, ast.MatchMapping) and node.rest == name:
            count += 1
    return count


def module_symbols(tree, text=None, refined=False, split=False):
    """{'units': {name: facts}, 'bindings', 'fallback', 'broken', 'texts', 'classes'} for one parsed module.

    SPLIT (form 3, stage keys): every plain class (split_classes) is a unit of its own (its body without the
    methods: name, bases, docstring, literal attributes) with one unit per method ('Class.method'), not '<top>';
    CLASSES: {class: {'methods': [method units], 'static': {static method names}}}. '<top>' and '<top>#2' texts
    keep the classes (the older forms), '<top>#3' leaves them out.

    Units: '<top>' (what runs on import: statements, decorators, default values,
    class bodies), '<main>' (the `if __name__ == '__main__'` block) and one per
    undecorated top-level function. Classes and decorated definitions run with
    '<top>' (a decorator or metaclass may register them).

    TEXTS (with the module TEXT): the source each unit hashes as in scope 'units':
    a function's own lines; '<top>' the rest of the module (the main block, classes,
    decorated definitions, comments between definitions included) plus the default
    values of every function, which run on import. REFINED (scope 'units'): module
    string constants and keyed lookups count in path expressions (_literal_runs).
    """
    if tree is None:
        return {'units': {}, 'bindings': {}, 'fallback': {}, 'broken': True, 'texts': {}, 'classes': {}}
    docstrings = _docstring_ids(tree)
    constants = module_constants(tree) if refined else {}
    top, main, lazy, path_defaults = [], [], {}, []
    tables = lazy_tables(tree)
    classes = split_classes(tree) if split else {}
    class_info = {}
    for statement in tree.body:
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)) and not statement.decorator_list:
            lazy.setdefault(statement.name, []).append(statement)
            defaults = [*statement.args.defaults, *(d for d in statement.args.kw_defaults if d is not None)]
            top.extend(defaults)
            if refined:
                path_defaults.extend(d for d in defaults if path_value(d))
            # A name defined twice (a def and an assignment) runs with the top level too.
        elif id(statement) in tables:
            lazy.setdefault(tables[id(statement)], []).append(statement)
        elif id(statement) in classes:
            name, methods, static = classes[id(statement)]
            lazy[name] = [*statement.bases, *(item for item in statement.body
                                              if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)))]
            lazy.update(methods)
            class_info[name] = {'methods': sorted(methods), 'static': set(static)}
        elif isinstance(statement, ast.If) and _is_main_guard(statement.test):
            main.extend(statement.body)
            top.extend(statement.orelse)
        else:
            top.append(statement)
    units = {'<top>': _unit_facts(top, docstrings, constants, refined),
             '<main>': _unit_facts(main, docstrings, constants, refined)}
    if path_defaults:
        # REFINED: a default value that only builds a path (path_value: ROOT / 'config') reads nothing on import;
        # the files it names are read when its function runs, so they count for that function's unit (its facts
        # walk its own defaults), never for every importer of the module. Origin BUILD-OPTION-RECORD-KEYS-STAGES-47:
        # check_config_budgets(config_dir=ROOT / 'config') in tools/map_engine_limits.py keyed all of config/
        # (config/option-changes.json too) into every stage importing that module, so each new builder option
        # entry rekeyed the CHIM, town and flora stages. Only the data facts move: the default's names, its text
        # in '<top>' and what '<top>' reaches stay as they were.
        moved = {id(node) for node in path_defaults}
        data = _unit_facts([d for d in top if id(d) not in moved], docstrings, constants, refined)
        units['<top>']['paths'], units['<top>']['constants'] = data['paths'], data['constants']
    assigned = {target.id for statement in top for node in ast.walk(statement)
                if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign))
                for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
                if isinstance(target, ast.Name)}
    for name, statements in lazy.items():
        units[name] = _unit_facts(statements, docstrings, constants, refined)
        if name in assigned:  # rebound at import time: keep it with the top level
            units['<top>']['names'].add(name)
    fallback = {}
    for name, facts in units.items():
        if name != '<top>':
            for key, value in facts['bindings'].items():
                fallback.setdefault(key, value)  # `global X; import x as X` inside a function
    return {'units': units, 'bindings': dict(units['<top>']['bindings']), 'fallback': fallback, 'broken': False,
            'texts': unit_texts(tree, text, lazy, classes) if text is not None else {}, 'classes': class_info,
            'tables': sorted(set(tables.values()))}


def unit_texts(tree, text, lazy, classes=None):
    """{unit: source} for scope 'units' (see module_symbols). CLASSES: split_classes of a form 3 index."""
    lines = text.splitlines(keepends=True)
    texts = {}
    classes = classes or {}
    split = {name for name, _, _ in classes.values()}
    for name, statements in lazy.items():
        if name in split:
            continue
        texts[name] = '\n'.join(''.join(lines[min([statement.lineno] + [d.lineno for d in
                                                   getattr(statement, 'decorator_list', ())]) - 1:
                                              statement.end_lineno]).rstrip()
                                for statement in statements)
    for statement in tree.body:
        if id(statement) in classes:
            # a class's own unit: its lines without those of its methods (each method's, decorators included, is
            # the method's unit)
            name, methods, _ = classes[id(statement)]
            skip = {number for items in methods.values() for item in items
                    for number in range(min([item.lineno] + [d.lineno for d in item.decorator_list]),
                                        item.end_lineno + 1)}
            texts[name] = ''.join(line for number, line in enumerate(lines[statement.lineno - 1:statement.end_lineno],
                                                                     statement.lineno)
                                  if number not in skip).rstrip()
    # '<top>': the source of each top-level statement that is not a plain function (decorators included),
    # in order; blank lines and comments between statements do not count (a whitespace-only edit, such as
    # a removed blank line at the end of a module, keeps every fingerprint). A function's default values
    # run on import: they stay with '<top>', in order.
    # Two forms (TOP_FORMATS): format 1 lists every plain function's default values, so adding a function
    # changed the module's import-time code and every key that reached it; format 2 lists only defaults that
    # run code on import (anything but literals). A literal default is part of its function's own text, which
    # only that function's callers reach (BUILD-KEY-FUNCTION-DEFAULTS-TOP-36).
    # Form 3: form 2 without the classes that are units of their own (CLASSES).
    top, top2, top3, top4 = [], [], [], []
    tables = lazy_tables(tree)
    for statement in tree.body:
        if id(statement) in tables:
            continue  # a literal table: its own unit (lazy_tables)
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)) and statement.name in lazy \
                and not statement.decorator_list:
            defaults = [*statement.args.defaults, *(d for d in statement.args.kw_defaults if d is not None)]
            line = f'\0defaults {statement.name}: ' + ' | '.join(ast.dump(d) for d in defaults) + '\n'
            top.append(line)
            if not all(_literal(d) for d in defaults):
                top2.append(line)
                top3.append(line)
            # form 4: only the defaults that run code, by parameter name
            args = statement.args
            named = list(zip([a.arg for a in [*args.posonlyargs, *args.args]][-len(args.defaults):] if args.defaults
                             else [], args.defaults)) + [(a.arg, d) for a, d in zip(args.kwonlyargs, args.kw_defaults)
                                                         if d is not None]
            running = ['%s=%s' % (name, ast.dump(d)) for name, d in named if not _literal(d)]
            if running:
                top4.append(f'\0defaults {statement.name}: ' + ' | '.join(running) + '\n')
            continue
        first = min([statement.lineno] + [d.lineno for d in getattr(statement, 'decorator_list', ())])
        source = ''.join(lines[first - 1:statement.end_lineno]).rstrip() + '\n'
        top.append(source)
        top2.append(source)
        if id(statement) not in classes:
            top3.append(source)
            top4.append(source)
    texts['<top>'] = ''.join(top)
    texts[TOP_TEXT[2]] = ''.join(top2)
    texts[TOP_TEXT[3]] = ''.join(top3)
    texts[TOP_TEXT[4]] = ''.join(top4)
    return texts


def _literal(node):
    """True for a default value that runs no code on import (a literal; also negative numbers, containers)."""
    try:
        ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
        return False
    return True


# --------------------------------------------------------------------------
# Fingerprints

def run_strings(run):
    run = Path(run)
    found = {str(run)}
    try:
        found.add(str(run.resolve()))
    except OSError:
        pass
    return sorted(found, key=len, reverse=True)


def under_run(value, run):
    for prefix in run_strings(run):
        if value == prefix or value.startswith(prefix + os.sep) or value.startswith(prefix + '/'):
            return value[len(prefix):].lstrip('/\\').replace('\\', '/') or '.'
    return None


def locations(run, metadata=None, index=None):
    """[(absolute prefix, token, prefix match)] normalized in fingerprints, longest first.

    Fingerprints hold content, not places: the run, the checkout, the game data, the
    tools, the interpreter and the workspace become tokens, so a moved workspace or
    checkout keeps every fingerprint (BUILD-CACHE-ABSOLUTE-PATHS-33).
    """
    metadata = metadata or {}
    rows = [(value, '{RUN}', True) for value in run_strings(run)]
    root = Path(index.root if index is not None else ROOT)
    rows += [(value, '{REPO}', True) for value in {str(root), str(root.resolve())}]
    if metadata.get('data_files'):
        data = Path(str(metadata['data_files']))
        rows += [(value, '{DATA}', True) for value in {str(data), str(data.resolve())}]
    for tool, path in sorted((metadata.get('tools') or {}).items()):
        rows += [(str(Path(path)), '{TOOL:' + tool + '}', False),
                 (str(Path(path).parent), '{TOOLDIR:' + tool + '}', False)]
    run = Path(run)
    if run.parent.name == 'build':
        workspace = run.parent.parent
        rows += [(value, '{WORKSPACE}', True) for value in {str(workspace), str(workspace.resolve())}]
        # A storage pool named elsewhere (--storage-pool-dir, AMIWIND_STORAGE_POOL) is the same content-addressed
        # store as the default WORKSPACE/cache/asset-pool-v1: the same token, so naming it keeps every key.
        pool = metadata.get('storage_pool_dir')
        if pool:
            rows += [(value, POOL_TOKEN, True) for value in {str(pool), str(Path(pool).resolve())}
                     if Path(value) != workspace / 'cache' / 'asset-pool-v1']
    for value in {sys.executable, str(Path(sys.executable).resolve())}:
        rows.append((value, '{PYTHON}', False))
    return sorted(rows, key=lambda row: len(row[0]), reverse=True)


def storage_pool_roots(run, metadata=None):
    """The shared storage pool folders a build's commands can name (resolved): the configured one
    (metadata storage_pool_dir: --storage-pool-dir, AMIWIND_STORAGE_POOL, the build config) and the default
    WORKSPACE/cache/asset-pool-v1 of a run inside a workspace (tools/storage_pool.resolve_dir)."""
    roots = []
    pool = (metadata or {}).get('storage_pool_dir')
    if pool:
        roots.append(Path(str(pool)))
    run = Path(run)
    if run.parent.name == 'build':
        roots.append(run.parent.parent / 'cache' / 'asset-pool-v1')
    result = []
    for root in roots:
        for value in (root, _resolved(root)):
            if value not in result:
                result.append(value)
    return result


def _resolved(path):
    try:
        return path.resolve()
    except OSError:
        return path


def in_storage_pool(path, run, metadata=None):
    """True when PATH is the shared storage pool or a folder/file inside it (BUILD-POOL-ARG-UNFINGERPRINTED-35)."""
    path = Path(path)
    candidates = {path, _resolved(path)}
    for root in storage_pool_roots(run, metadata):
        for candidate in candidates:
            if candidate == root or root in candidate.parents:
                return True
    return False


def normalize_path(part, rows):
    """PART with its absolute location replaced by a token, or None when it names no known place."""
    for prefix, token, nested in rows:
        if part == prefix:
            return token
        if nested and (part.startswith(prefix + os.sep) or part.startswith(prefix + '/')):
            return token + '/' + part[len(prefix):].lstrip(SEPARATORS).replace(os.sep, '/')
    return None


def normalize_command(command, run, metadata=None, index=None):
    rows = locations(run, metadata, index)
    result = []
    skip_value = False
    for part in map(str, command):
        if skip_value:
            result.append('{JOBS}')
            skip_value = False
            continue
        if part == '--jobs':
            skip_value = True
            result.append(part)
            continue
        normalized = normalize_path(part, rows)
        if normalized is None and os.path.isabs(part) and os.path.exists(part):
            normalized = '{EXTERNAL}'  # counted by content in external_inputs
        result.append(part if normalized is None else normalized)
    return result


def stage_script(command):
    for part in map(str, command[1:3]):
        if part.endswith('.py'):
            return Path(part)
    return None


def external_inputs(name, command, run, metadata, skip_hashing=False, index=None):
    """{option=location: digest} of the paths outside the run named on the command line."""
    data_files = str(metadata.get('data_files') or '') or None
    tools = {str(Path(path)) for path in (metadata.get('tools') or {}).values()}
    tool_dirs = {str(Path(path).parent) for path in tools}
    rows = locations(run, metadata, index)
    result, problems = {}, []
    previous = None
    for position, part in enumerate(map(str, command)):
        option, previous = previous, part
        if position < 2 or part.startswith('-') or under_run(part, run) is not None:
            continue  # Interpreter and stage script (source digest), options, run paths.
        path = Path(part)
        if path.is_absolute() and (name, option) in CONTENT_ADDRESSED_FROM_THE_START:
            # named in the key whether the folder exists yet or not: the stage's first run makes it, and a key that
            # gains this row afterwards is a key that moved (BUILD-MODULE-UNIT-CACHE-IN-KEY-67)
            result[f'{option}={normalize_path(part, rows) or "{EXTERNAL}"}'] = 'not hashed (content-addressed cache)'
            continue
        if not path.is_absolute() or not path.exists():
            continue
        if str(path) in tools or str(path) in tool_dirs or path.resolve() == Path(sys.executable).resolve():
            continue
        if data_files and (str(path) == data_files or str(path).startswith(data_files.rstrip(SEPARATORS) + os.sep)):
            continue
        key = f'{option or "arg"}={normalize_path(part, rows) or "{EXTERNAL}"}'
        while key in result:
            key += '+'
        try:
            inside = path.resolve().relative_to((index.root if index is not None else ROOT).resolve()).as_posix()
        except ValueError:
            inside = None
        if inside is not None and index is not None:
            # A repository file or folder named directly (a font, a config file).
            prefix = '' if inside == '.' else inside + '/'
            result[key] = digest_json({p: h for p, h in index.files.items() if p == inside or p.startswith(prefix)})
            continue
        if (name, option) in CONTENT_ADDRESSED or normalize_path(part, rows) in CONTENT_ADDRESSED_FOLDERS \
                or skip_hashing:
            result[key] = 'not hashed (content-addressed cache)' if not skip_hashing else 'not hashed'
            continue
        if in_storage_pool(path, run, metadata):
            # Checked after the stage table so the media and intro keys stay as they were.
            result[key] = POOL_CONTENT
            continue
        if path.is_file():
            result[key] = sha256_file(path)
            continue
        total, hashes = 0, {}
        for file in sorted(p for p in path.rglob('*') if p.is_file()):
            total += file.stat().st_size
            if total > EXTERNAL_DIRECTORY_LIMIT:
                problems.append(f'{key}: folder larger than {EXTERNAL_DIRECTORY_LIMIT // 1024 ** 2} MiB is not fingerprinted')
                break
            hashes[file.relative_to(path).as_posix()] = sha256_file(file)
        result[key] = digest_json(hashes)
    return result, problems


def stage_environment(script, index):
    """The AMIWIND_* variables a stage's code can read, with their values (None = unset).

    Only names the reached code mentions count (BUILD-ENV-FINGERPRINT-GLOBAL-33): the
    stair rule reaches the converters that read it, not media or music. Code that
    builds names at run time, and commands that are not repository scripts, get every
    AMIWIND_* variable. Worker-count and bookkeeping variables never count.
    """
    names = index.environment_names(script) if script is not None and script.is_file() else {ENV_ANY}
    if ENV_ANY in names:
        environment = {key: value for key, value in sorted(os.environ.items())
                       if key.startswith(ENV_PREFIX) and key not in IGNORED_ENV}
    else:
        environment = {key: os.environ.get(key) for key in sorted(names) if key not in IGNORED_ENV}
    if os.environ.get('PYTHONHASHSEED'):
        environment['PYTHONHASHSEED'] = os.environ['PYTHONHASHSEED']
    return environment


# The game inputs a stage reads (BUILD-GAME-INPUT-KEY-BROAD-64): the masters and archives in the data folder's top
# level that its key covers, plus every loose file in the installed asset folders. The key used to digest EVERY game
# input, so an expansion's files merely being present re-keyed the whole base world. Every stage today reads the base
# game; a stage that reads an expansion layer names its containers here (lower case). The expansions report and the
# known-inputs check keep seeing the full set (metadata input_sha256 is unchanged).
BASE_GAME_INPUTS = ('morrowind.esm', 'morrowind.bsa')
LAYER_GAME_INPUTS = {'bloodmoon': ('bloodmoon.esm', 'bloodmoon.bsa'), 'tribunal': ('tribunal.esm', 'tribunal.bsa')}
STAGE_GAME_INPUTS = {
    # game_map.choose_masters reads every installed game master, independent of the engine layers.
    'game-map': BASE_GAME_INPUTS + LAYER_GAME_INPUTS['tribunal'] + LAYER_GAME_INPUTS['bloodmoon'],
    # the Bloodmoon layer's test stages (tools/build.py --chim-sol-test, TEST BUILDS ONLY): the layered data folder
    # and the Solstheim CHIM frames built from it read the base master and archive plus Bloodmoon's
    'chim-sol-data': BASE_GAME_INPUTS + LAYER_GAME_INPUTS['bloodmoon'],
    'chim-sol': BASE_GAME_INPUTS + LAYER_GAME_INPUTS['bloodmoon'],
    'chim-sol-star': BASE_GAME_INPUTS + LAYER_GAME_INPUTS['bloodmoon'],
    'chim-sol-trees': BASE_GAME_INPUTS + LAYER_GAME_INPUTS['bloodmoon'],   # --chim-sol-tree-copies star
    # --chim-sol-tree-copies rally-switch: one world per rally method (config/tree-copies.json rally 'methods')
    **{'chim-sol-alt%d' % value: BASE_GAME_INPUTS + LAYER_GAME_INPUTS['bloodmoon'] for value in range(2, 16)},
    # the module tribunal-mournhold (tools/build.py "THE EXPANSIONS AS BUILD MODULES"): Mournhold's districts as a
    # world of their own, from the base master and archive plus Tribunal's and from nothing of Bloodmoon's
    'tribunal-mournhold-data': BASE_GAME_INPUTS + LAYER_GAME_INPUTS['tribunal'],
    'tribunal-mournhold': BASE_GAME_INPUTS + LAYER_GAME_INPUTS['tribunal'],
    # the module bloodmoon-solstheim (tools/bloodmoon_solstheim_module.py): Solstheim's outdoor cells as a world of
    # their own, from the base master and archive plus Bloodmoon's and from nothing of Tribunal's
    'bloodmoon-solstheim-data': BASE_GAME_INPUTS + LAYER_GAME_INPUTS['bloodmoon'],
    'bloodmoon-solstheim': BASE_GAME_INPUTS + LAYER_GAME_INPUTS['bloodmoon'],
    # its second world: the recordless open sea of the area Bloodmoon adds to the map's box (SOL-SEA-CROSSING-68)
    'bloodmoon-solstheim-sea': BASE_GAME_INPUTS + LAYER_GAME_INPUTS['bloodmoon'],
}
# A build module's stages read their OWN master list, whatever else the build selects: {stage: its layers in load
# order}. Such a stage is keyed by these layers' files and this master list only (stage_components), so selecting or
# changing another expansion re-keys none of them.
MODULE_STAGE_LAYERS = {
    'tribunal-mournhold-data': ('tribunal',),
    'tribunal-mournhold': ('tribunal',),
    'bloodmoon-solstheim-data': ('bloodmoon',),
    'bloodmoon-solstheim': ('bloodmoon',),
    'bloodmoon-solstheim-sea': ('bloodmoon',),
}
# {(run, stage): digest of every game input}: the key form before the narrowing, for reuse sources fingerprinted with
# it (comparable); kept out of the fingerprint itself. Set by stage_components.
PREVIOUS_GAME_INPUTS = {}

# The SELECTED layers (tools/build.py --dlc / --no-dlc, CHIM-SOL-FLORA-PATH-65) reach a stage as its master list in
# load order, in the environment variable MASTERS_ENV ("Morrowind.esm,Tribunal.esm,Bloodmoon.esm"; the merging reader
# reads it). A stage READS THE LAYERS when its own code names MASTERS_ENV (found by the source index, as for every
# AMIWIND_* name; not the code it hands to cache keys: stage_reads_layers) or it is listed in LAYER_READING_STAGES;
# only such a stage adds the selected layers' masters and
# archives to its game-input key, with the master list. Every other stage keeps the base key, so selecting the layers
# (the default) re-keys no base stage; keys follow the selection, never which files are present. The variable itself
# is in IGNORED_ENV: it is keyed here, through game_inputs, and never re-keys a stage that builds names at run time.
MASTERS_ENV = 'AMIWIND_MASTERS'
BASE_MASTER = 'Morrowind.esm'
LAYER_ORDER = (('tribunal', 'Tribunal.esm'), ('bloodmoon', 'Bloodmoon.esm'))
# a stage that reads the selected layers without its code naming MASTERS_ENV is named here (none today: the
# presented data folder is the module tribunal-mournhold's, keyed by its own layers, MODULE_STAGE_LAYERS)
LAYER_READING_STAGES = set()


def master_list(layers):
    """The master names in load order for the selected LAYERS (names, any case): Morrowind.esm, Tribunal.esm,
    Bloodmoon.esm."""
    chosen = {str(layer).casefold() for layer in layers or ()}
    return [BASE_MASTER] + [master for layer, master in LAYER_ORDER if layer in chosen]


def selected_layers(metadata):
    """The layers the build selected ([] when none, or when the metadata does not say), lower case, in load order."""
    record = (metadata or {}).get('expansion_layers') or {}
    chosen = {str(layer).casefold() for layer in record.get('selected') or ()}
    return [layer for layer, _ in LAYER_ORDER if layer in chosen]


def stage_reads_layers(name, script, index):
    """True when stage NAME reads the selected layers (LAYER_READING_STAGES, or its own code names MASTERS_ENV).

    Its OWN code: the stage's closure, not the code it hands to a cache key (keyed_coverage). That code counts in the
    stage key as code (sources), and the cache it keys holds the selection itself (pass_cache.game_data_digest); its
    reach names MASTERS_ENV through the merging reader's module top level whether or not the stage reads a layer. The
    CHIM source catalogue cache (tools/chim/source_units.py: import_town.collect handed to a unit key) made the base
    chim stage read Tribunal's and Bloodmoon's masters and archives and the master list through that alone
    (BUILD-KEY-CHIM-READS-LAYERS-VIA-UNIT-KEY-68)."""
    if name in LAYER_READING_STAGES:
        return True
    if script is None or not Path(script).is_file() or index is None:
        return False
    try:
        own = getattr(index, 'own_environment_names', None)
        return MASTERS_ENV in (own(script) if own is not None else index.environment_names(script))
    except (OSError, ValueError):
        return False


def stage_game_masters(name, layers=(), reads_layers=False):
    """The game inputs (lower case) stage NAME's key covers: STAGE_GAME_INPUTS (default BASE_GAME_INPUTS), plus the
    selected LAYERS' masters and archives when the stage reads the layers."""
    allowed = tuple(STAGE_GAME_INPUTS.get(name, BASE_GAME_INPUTS))
    if reads_layers:
        for layer in layers:
            allowed += tuple(f for f in LAYER_GAME_INPUTS.get(layer, ()) if f not in allowed)
    return allowed


def declared_game_inputs(name, inputs, allowed=None):
    """{relative path: sha256} of the game inputs stage NAME reads (ALLOWED, default STAGE_GAME_INPUTS or
    BASE_GAME_INPUTS)."""
    allowed = STAGE_GAME_INPUTS.get(name, BASE_GAME_INPUTS) if allowed is None else allowed
    return {path: value for path, value in sorted((inputs or {}).items())
            if len(Path(str(path).replace('\\', '/')).parts) > 1 or str(path).casefold() in allowed}


# Per-mesh tables that hold rows of an expansion layer (CHIM-SOLSTHEIM-HULL-SURFACE-64): {repository path: (JSON
# indent the file is written with, its rows field)}. A layer's rows sit in the rows field like any other (the readers
# are unchanged) and are also named under "layers": {layer: [mesh, ...]}. A stage that does not read the layer's game
# inputs keys the table WITHOUT those rows and that block, as the file bytes were before them, so adding a layer's
# rows re-keys no base stage; a stage that reads the layer keys the whole file.
LAYER_ROW_TABLES = {'config/collision-hull-surface.json': (1, 'meshes'),
                    'config/stair-check-known.json': (2, 'meshes'),
                    # the visual recipes: an expansion's cells in "cell_settings" (named under "layers") and its own
                    # recipes in "recipes" (named under "layer_recipes"): a recipe or a cell row of Mournhold's
                    # districts or of Solstheim re-keys no base stage (BUILD-VISUAL-RECIPES-LAYER-ROWS-KEY-67). The
                    # file is written by hand, so a stage that leaves a layer out keys the remaining document's
                    # canonical text, not the file's bytes
                    'config/visual-recipes.json': (1, 'cell_settings'),
                    # the expansions' grounding id file (tools/actor_grounding_layers.py): the people one layer places
                    # only in its own land are named under "layers" (their rows in "ground_npcs" or "exceptions"), so
                    # a Solstheim person re-keys neither the base world stage nor Mournhold's module, which reach the
                    # file but never meet her (BUILD-KEY-GROUNDING-LAYERS-WHOLE-FILE-68)
                    'config/actor_grounding_layers.json': (1, ('ground_npcs', 'exceptions')),
                    # the meshes whose collision unions are compiled in BSP2 (tools/chim/union_bsp2.py): Solstheim's
                    # icebergs re-key no base stage that reads the list (chim.build frame_input)
                    'config/collision-union-bsp2.json': (1, 'meshes')}
# layer-row tables written by hand, not by a tool as json.dumps writes them: their whole-file key is the file's bytes,
# a view without a layer the canonical text of what is left
HAND_WRITTEN_LAYER_TABLES = ('config/visual-recipes.json',)
# the fields of a layer-row table that hold whole recipe blocks by recipe name (layer_table_view "layer_recipes")
LAYER_RECIPE_FIELDS = ('recipe_meshes', 'recipes')


def layer_table_view(text, layers, indent, field):
    """The text of a layer-row table without the rows of LAYERS (and with the "layers" block gone when every layer it
    names is left out), written as the table is (json.dumps with INDENT, a final new line); TEXT itself when it names
    no layer rows."""
    doc = json.loads(text)
    named = doc.get('layers')
    if not isinstance(named, dict):
        return text
    drop = {str(m).casefold() for layer in layers for m in named.get(layer, ())}
    # FIELD: the rows field, or a tuple of them (a table whose rows sit in more than one field)
    for one in (field if isinstance(field, tuple) else (field,)):
        rows = doc.get(one)
        if isinstance(rows, list):
            doc[one] = [m for m in rows if str(m).casefold() not in drop]
        elif isinstance(rows, dict):
            doc[one] = {m: v for m, v in rows.items() if str(m).casefold() not in drop}
    kept = {layer: ms for layer, ms in named.items() if layer not in layers}
    if kept:
        doc['layers'] = kept
    else:
        del doc['layers']
    # A layer may also own whole recipe blocks of the table ("layer_recipes": {layer: [recipe, ...]}): rows that apply
    # only in the cells of a visual recipe that exists for that layer's places (Mournhold's districts: base game
    # meshes that need the rule there and nowhere on Vvardenfell). Left out with the layer, block and all; a table
    # without "layer_recipes" is written exactly as before.
    recipes = doc.get('layer_recipes')
    if isinstance(recipes, dict):
        gone = {str(r) for layer in layers for r in recipes.get(layer, ())}
        for block_field in LAYER_RECIPE_FIELDS:
            blocks = doc.get(block_field)
            if isinstance(blocks, dict):
                doc[block_field] = {r: ms for r, ms in blocks.items() if r not in gone}
        kept = {layer: rs for layer, rs in recipes.items() if layer not in layers}
        if kept:
            doc['layer_recipes'] = kept
        else:
            del doc['layer_recipes']
    return json.dumps(doc, indent=indent) + '\n'


def stage_layers_left_out(name):
    """The expansion layers whose game inputs stage NAME does not read (STAGE_GAME_INPUTS)."""
    reads = set(STAGE_GAME_INPUTS.get(name, BASE_GAME_INPUTS))
    return {layer for layer, inputs in LAYER_GAME_INPUTS.items() if not reads.intersection(inputs)}


def layer_table_values(selected, name, root):
    """SELECTED ({repository path: value}) with each layer-row table keyed as stage NAME reads it: the SHA-256 of
    layer_table_view for the layers it leaves out (unchanged when the file names none of them)."""
    out = selected
    left_out = stage_layers_left_out(name)
    for path, (indent, field) in LAYER_ROW_TABLES.items():
        if path not in selected or not left_out:
            continue
        try:
            text = (Path(root) / path).read_text(encoding='utf-8')
            view = layer_table_view(text, left_out, indent, field)
        except (OSError, ValueError):
            continue
        if view != text:
            out = dict(out) if out is selected else out
            out[path] = hashlib.sha256(view.encode('utf-8')).hexdigest()
    return out


def stage_components(name, command, run, metadata, index, dependencies, fingerprints):
    command = [str(part) for part in command]
    components = {'stage': name, 'schema': CACHE_SCHEMA, 'command': normalize_command(command, run, metadata, index)}
    problems = []
    script = stage_script(command)
    if script is not None and script.is_file():
        selected, uncertain = index.selection(script)
        selected = layer_table_values(selected, name, index.root)
        scope = 'all files (dynamic code)' if uncertain else {'units': 'reachable functions', 'symbols': 'reachable code',
                                                              'modules': 'import closure'}[index.scope]
        components['sources'] = {'digest': digest_json(selected), 'files': len(selected), 'scope': scope}
        if not uncertain:
            # Per file, so `explain` names the files that changed (BUILD-CACHE-OVERBROAD-33).
            components['sources']['by_file'] = selected
            if index.top_format != 1:
                # The same stage in each older form, for reuse sources fingerprinted with one (comparable); kept out
                # of the fingerprint itself.
                PREVIOUS_SOURCES[(str(run), name)] = {
                    form: layer_table_values(value, name, index.root) if isinstance(value, dict) else value
                    for form, value in index.previous_selections(script).items()}
                if index.companion() is not index:
                    # the AMIWIND_* names the older reach read (form 3 may reach fewer or more)
                    PREVIOUS_SOURCES[(str(run), name)]['environment'] = stage_environment(script, index.companion())
    else:
        components['sources'] = {'digest': digest_json(dict(index.files)), 'files': len(index.files), 'scope': 'all files (not a repository tool)'}
    if index.switch_neutral():
        # a default-off method this stage runs (DEFAULT_OFF_SWITCHES): its modules count whole; only then, so a
        # build with every switch off keeps its fingerprint
        on = switches_on(command)
        if on:
            components['switches'] = {s['id']: {path: index.files[path] if path in index.files else None
                                                   for path in s['modules']} for s in on}
    tools = metadata.get('tools') or {}
    tool_hashes = metadata.get('tool_sha256') or {}
    joined = '\0'.join(command)
    components['tools'] = {tool: tool_hashes.get(tool) for tool, path in sorted(tools.items())
                           if str(path) in joined or str(Path(path).parent) in command}
    if '--data-files' in command:
        inputs = metadata.get('input_sha256') or {}
        module = MODULE_STAGE_LAYERS.get(name)
        reads_layers = module is not None or stage_reads_layers(name, script, index)
        # a module's stage: its own layers, never the build's whole selection
        layers = list(module) if module is not None else (selected_layers(metadata) if reads_layers else [])
        allowed = stage_game_masters(name, layers, reads_layers)
        declared = declared_game_inputs(name, inputs, allowed)
        components['game_inputs'] = {'form': 2, 'masters': sorted(allowed), 'digest': digest_json(declared)}
        if reads_layers:
            # the master list the stage reads (MASTERS_ENV); only for a layer-reading stage, so base keys stay as they were
            components['game_inputs']['load_order'] = master_list(layers)
        PREVIOUS_GAME_INPUTS[(str(run), name)] = digest_json(inputs)
    external, external_problems = external_inputs(name, command, run, metadata, skip_hashing=name in NON_REUSABLE,
                                                  index=index)
    problems += external_problems
    components['external_inputs'] = external
    components['environment'] = stage_environment(script, index)
    components['python'] = {'version': sys.version, 'machine': platform.machine(),
                            'packages': {row['name']: row.get('detected') for row in metadata.get('version_comparison', [])
                                         if row.get('kind') == 'package'}}
    components['dependencies'] = {dep: fingerprints[dep] for dep in sorted(dependencies)}
    # Quick test builds: the exclusion groups that change this stage (tools/build_exclusions.py).
    # Only when there are any, so the fingerprints of complete builds stay as they were.
    from build_exclusions import stage_groups
    excluded = stage_groups(name, (metadata.get('excluded_content') or {}).get('groups') or [])
    if excluded:
        components['excluded_content'] = excluded
    return components, problems


def fingerprint_steps(steps, run, metadata, index=None, dependencies=None):
    """({stage: fingerprint}, {stage: components}, {stage: [problems]}) for every stage."""
    index = index or SourceIndex(top_format=STAGE_TOP_FORMAT)
    scripts = [s for s in (stage_script([str(p) for p in c]) for _, c in steps) if s is not None and s.is_file()]
    if PREFLIGHT_WORKERS is not None or ANALYSIS_STORE is not None:
        # the build's pre-flight (tools/build.py sets both): the stage source analysis on the pool, taken from the
        # analysis of the same source tree when a check or build made it (BUILD-PREFLIGHT-SERIAL-REPEATED-66); log on
        # stderr, never mixed into a command's JSON on stdout
        from fingerprint_prefetch import prepare_index
        prepare_index(index, scripts, log=lambda line: print(line, file=sys.stderr, flush=True))
    elif os.environ.get('AMIWIND_FINGERPRINT_JOBS'):
        # opt-in worker processes for the source selections (tools/fingerprint_prefetch.py, the earlier method); log
        # on stderr, never mixed into a command's JSON on stdout
        from fingerprint_prefetch import prefetch_selections
        prefetch_selections(index, scripts, log=lambda line: print(line, file=sys.stderr, flush=True))
    if dependencies is None:
        try:
            from build_parallel import plan_skipped, stage_dependencies
            dependencies = stage_dependencies(steps, plan_skipped(metadata))
        except (ImportError, ValueError):
            names = [name for name, _ in steps]
            dependencies = {name: tuple(names[i - 1:i]) for i, name in enumerate(names)}
    commands = dict(steps)
    fingerprints, components, problems = {}, {}, {}

    def visit(name, trail=()):
        if name in fingerprints:
            return
        if name in trail:
            raise ValueError('Build dependency cycle at ' + name)
        for dep in dependencies.get(name, ()):
            visit(dep, (*trail, name))
        parts, issues = stage_components(name, commands[name], run, metadata, index, dependencies.get(name, ()), fingerprints)
        components[name], problems[name] = parts, issues
        fingerprints[name] = digest_json(parts)

    for name, _ in steps:
        visit(name)
    return fingerprints, components, problems, {name: list(deps) for name, deps in dependencies.items()}


# {(run, stage): {form: {file: digest}, 'environment': {...}}}: a stage's sources in each older import-time form
# (TOP_FORMATS) and, from form 3 on, the environment its older reach keyed; set by stage_components.
PREVIOUS_SOURCES = {}


def source_format(components):
    """The import-time form (TOP_FORMATS) of a stage fingerprint's per-file sources, or None (no unit digests)."""
    values = [str(value) for value in (((components or {}).get('sources') or {}).get('by_file') or {}).values()]
    for top_format in sorted(UNIT_PREFIX, reverse=True):
        if any(value.startswith(UNIT_PREFIX[top_format]) for value in values):
            return top_format
    return None


def _comparable_game_inputs(old_components, new_components, run, name):
    old = (old_components or {}).get('game_inputs')
    new = (new_components or {}).get('game_inputs')
    previous = PREVIOUS_GAME_INPUTS.get((str(run), name))
    if isinstance(old, str) and isinstance(new, dict) and previous is not None:
        return dict(new_components, game_inputs=previous)
    return new_components


def comparable(old_components, new_components, run, name):
    """NEW_COMPONENTS as OLD_COMPONENTS' import-time form (TOP_FORMATS) sees them: a reuse source fingerprinted
    with format 1 is compared with this checkout's format-1 digests, so a change of form alone rebuilds nothing
    while a real edit still shows (BUILD-KEY-FUNCTION-DEFAULTS-TOP-36). Unchanged when the forms agree.
    A reuse source whose game-input key is the older blanket digest of every game input (a plain string) is compared
    with this run's blanket digest, so the narrowing alone rebuilds nothing on the same data
    (BUILD-GAME-INPUT-KEY-BROAD-64). A reuse source keyed before the content-keyed readers (CONTENT_KEYED_READERS)
    holds their code digests: they are compared as that source holds them (content_keyed_as_recorded), so the change
    of form alone rebuilds nothing (BUILD-UNIT-KEYS-REACH-64). A reuse source keyed before ENTRY_KEYED_TABLES holds
    the whole table where this checkout's reach reads none of it: compared as that source holds it
    (entry_keyed_as_recorded)."""
    return chim_label_as_recorded(old_components, entry_keyed_as_recorded(old_components, content_keyed_as_recorded(
        old_components, _comparable_forms(old_components, new_components, run, name))))


def chim_label_as_recorded(old_components, new_components):
    """NEW_COMPONENTS with the value OLD_COMPONENTS records for the CHIM label when the old record keyed it and this
    checkout's key leaves it out (a reach that reads it only through the chim package's import, CHIM_PACKAGE_READ), so
    a record made before that rule is compared without it (BUILD-SCENE-KEY-CHIM-VERSION-76). Only that file: a reach
    that lost it any other way changed the code that named it, which still differs."""
    old = (((old_components or {}).get('sources') or {}).get('by_file') or {})
    new = (((new_components or {}).get('sources') or {}).get('by_file') or {})
    if CHIM_LABEL_FILE not in old or CHIM_LABEL_FILE in new or not new:
        return new_components
    by_file = dict(new, **{CHIM_LABEL_FILE: old[CHIM_LABEL_FILE]})
    return dict(new_components, sources=dict(new_components['sources'], by_file=by_file, digest=digest_json(by_file),
                                             files=len(by_file)))


def entry_keyed_as_recorded(old_components, new_components):
    """NEW_COMPONENTS with the value OLD_COMPONENTS records for each table of ENTRY_KEYED_TABLES that the old record
    keyed and this checkout's key leaves out (no reached unit reads it, entry_table_left), so a record made before the
    rule is compared without it (UNIT-KEY-WHOLE-FILE-63). Only that table: a reach that lost it any other way changed
    the code that named it, which still differs."""
    old = (((old_components or {}).get('sources') or {}).get('by_file') or {})
    new = (((new_components or {}).get('sources') or {}).get('by_file') or {})
    swap = {path: old[path] for path in ENTRY_KEYED_TABLES if path in old and path not in new and new}
    if not swap:
        return new_components
    by_file = dict(new, **swap)
    return dict(new_components, sources=dict(new_components['sources'], by_file=by_file, digest=digest_json(by_file),
                                             files=len(by_file)))


def content_keyed_as_recorded(old_components, new_components):
    """NEW_COMPONENTS with each content-keyed reader's fixed text replaced by the value OLD_COMPONENTS records for that
    file, when the old record keyed its code (a fingerprint made before CONTENT_KEYED_READERS). Only a file both reach:
    a reach that gained or lost a reader still differs. What the readers hand out is keyed in game_inputs either way."""
    old = (((old_components or {}).get('sources') or {}).get('by_file') or {})
    new = (((new_components or {}).get('sources') or {}).get('by_file') or {})
    swap = {path: old[path] for path, text in CONTENT_KEYED_READERS.items()
            if new.get(path) == text and path in old and old[path] != text}
    if not swap:
        return new_components
    by_file = dict(new, **swap)
    return dict(new_components, sources=dict(new_components['sources'], by_file=by_file, digest=digest_json(by_file)))


def _comparable_forms(old_components, new_components, run, name):
    new_components = _comparable_game_inputs(old_components, new_components, run, name)
    old_form, new_form = source_format(old_components), source_format(new_components)
    if old_form is None or new_form is None or old_form >= new_form:
        return new_components
    previous = (PREVIOUS_SOURCES.get((str(run), name)) or {}).get(old_form)
    if previous is None:
        return new_components
    sources = dict(new_components['sources'], by_file=previous, digest=digest_json(previous), files=len(previous))
    environment = (PREVIOUS_SOURCES.get((str(run), name)) or {}).get('environment')
    # the companion's environment is the older reach's (forms 1 and 2); form 3 has this index's reach
    if environment is not None and 'environment' in new_components and old_form < 3:
        return dict(new_components, sources=sources, environment=environment)
    return dict(new_components, sources=sources)


def comparable_all(components, old_details, run, old_run=None):
    """{stage: comparable components} for every stage (see comparable). OLD_RUN (the reuse source): its records of
    whole engine files are read as C facts when its own source tree proves them (engine_facts.translate)."""
    import engine_facts
    return {name: engine_facts.translate(old_details.get(name), comparable(old_details.get(name), parts, run, name),
                                         old_run, name, parts) for name, parts in components.items()}


def _keyed_environment(environment):
    """A recorded stage environment without the names IGNORED_ENV leaves out of every key."""
    return {k: v for k, v in (environment or {}).items() if k not in IGNORED_ENV}


def explain(old_components, new_components):
    """Which components of a stage fingerprint changed (for reports and refusals)."""
    changed = []
    for key in sorted(set(old_components) | set(new_components)):
        if old_components.get(key) != new_components.get(key):
            if key == 'environment' and _keyed_environment(old_components.get(key)) ==                     _keyed_environment(new_components.get(key)):
                # differs only in names that key no stage (IGNORED_ENV), e.g. a record written before a name
                # joined that list (AMIWIND_LOCAL_UTC_OFFSET): the stage's own inputs are unchanged
                continue
            if key == 'dependencies':
                deps = [d for d in set(old_components.get(key, {})) | set(new_components.get(key, {}))
                        if old_components.get(key, {}).get(d) != new_components.get(key, {}).get(d)]
                changed.append('dependency ' + ', '.join(sorted(deps)))
            elif key == 'sources' and 'by_file' in (old_components.get(key) or {}) \
                    and 'by_file' in (new_components.get(key) or {}):
                old, new = old_components[key]['by_file'], new_components[key]['by_file']
                files = sorted(path for path in set(old) | set(new) if old.get(path) != new.get(path))
                more = f', +{len(files) - 3} more' if len(files) > 3 else ''
                changed.append(f"sources ({', '.join(files[:3])}{more})" if files else key)
            else:
                changed.append(key)
    return changed


# --------------------------------------------------------------------------
# Output manifests (recorded by the profiling session for every stage)

def output_roots(command, run):
    """Run-folder paths named on the command line: what the stage may read or write there."""
    roots = set()
    for part in map(str, command):
        relative = under_run(part, run)
        if relative and relative != '.' and relative.split('/')[0] not in RUN_PRIVATE:
            roots.add(relative)
    ordered = sorted(roots)
    return [root for root in ordered if not any(root.startswith(other + '/') for other in ordered if other != root)]


def snapshot(run, roots):
    """{relative path: (size, mtime_ns, inode, mode, link)} and directories under ROOTS."""
    run = Path(run)
    files, directories = {}, set()

    def visit(path, relative):
        try:
            info = os.lstat(path)
        except FileNotFoundError:
            return
        if stat_module.S_ISLNK(info.st_mode):
            files[relative] = (info.st_size, info.st_mtime_ns, info.st_ino, info.st_mode, os.readlink(path))
        elif stat_module.S_ISDIR(info.st_mode):
            directories.add(relative)
            with os.scandir(path) as entries:
                for entry in entries:
                    visit(entry.path, relative + '/' + entry.name)
        elif stat_module.S_ISREG(info.st_mode):
            files[relative] = (info.st_size, info.st_mtime_ns, info.st_ino, info.st_mode, None)

    for root in roots:
        visit(run / root, root)
    return files, directories


# Many files hashed in worker processes (BUILD-REUSE-VERIFY-UNDER-CORES-72). Threads of one Python process hashing many
# small files (a stage's files are mostly tens of KiB) take turns at the interpreter for every open, read and update:
# the v0.0.72-dev6 reuse of the chim stage (205,966 files, 12.7 GB) ran its checks on about 1.5 of 24 cores for about
# 5 minutes, and more threads did not help. Measured on 30,000 of those files (1.87 GB, in the page cache, read from the
# build volume) in a 24-core build container: one thread 3.6 s, 8 threads 11.2 s, 24 threads 13.7 s (about 1.6 cores
# busy, most of it kernel time), 8 worker processes 0.68 s, 24 processes 0.71 s; the digests are the same. Large sets
# are therefore hashed by worker processes (forked: nothing is imported again, no new interpreter starts). The proof
# is unchanged: every byte of every file is read and its SHA-256 compared, in whichever process.
# AMIWIND_HASH_PROCESSES=N: N processes; 0: the threads of before (hash_files: at most 8; plan_reuse: verify_threads).
HASH_PROCESSES_ENV = 'AMIWIND_HASH_PROCESSES'
HASH_PROCESSES_MAX = 32
HASH_PROCESS_MIN_FILES = 1000    # fewer files are hashed as before (no processes started for a handful)
HASH_CHUNK = 64                  # files per task of a worker process


def _fork_context():
    """The multiprocessing 'fork' context, or None where there is none (Windows)."""
    import multiprocessing
    try:
        return multiprocessing.get_context('fork')
    except ValueError:
        return None


def hash_processes(files):
    """Worker processes that hash FILES files: 0 (the threads of before) for fewer than HASH_PROCESS_MIN_FILES files,
    without fork, or with AMIWIND_HASH_PROCESSES=0; else AMIWIND_HASH_PROCESSES when set, or the cores this process may
    use (its CPU affinity capped by a container's CPU quota) up to HASH_PROCESSES_MAX; at most one per HASH_CHUNK
    files."""
    value = os.environ.get(HASH_PROCESSES_ENV, '').strip()
    try:
        wanted = int(value) if value else None
    except ValueError:
        wanted = None
    if wanted == 0 or files < HASH_PROCESS_MIN_FILES or _fork_context() is None:
        return 0
    if wanted is None:
        from fingerprint_prefetch import usable_cores
        wanted = min(HASH_PROCESSES_MAX, usable_cores())
    return max(1, min(wanted, -(-files // HASH_CHUNK)))


def _digest_chunk(paths):
    """A worker process's task: [the SHA-256 of each of PATHS, or the OSError reading it raised]."""
    out = []
    for path in paths:
        try:
            out.append(sha256_file(path))
        except OSError as exc:
            out.append(exc)
    return out


def _in_processes(function, tasks, processes):
    """[FUNCTION(task)] of TASKS in order, on PROCESSES forked worker processes (FUNCTION returns its own errors as
    values), or None when the worker processes themselves failed (one could not start or died): the caller then does
    the work in this process, as before. The objects of this process are kept out of the collector while the workers
    run (gc.freeze), so the workers copy no page of them."""
    import gc
    from concurrent.futures import ProcessPoolExecutor
    gc.freeze()
    try:
        with ProcessPoolExecutor(max_workers=processes, mp_context=_fork_context()) as pool:
            return list(pool.map(function, tasks))
    except Exception as exc:  # noqa: BLE001 - the pool itself failed, not a task (tasks return their errors)
        print(f'[warning] {processes} worker processes failed ({type(exc).__name__}: {exc}); '
              'doing the work in this process instead.', flush=True)
        return None
    finally:
        gc.unfreeze()


def digest_paths(paths, processes):
    """[SHA-256 hex digest, or the OSError reading it raised] of each of PATHS, in order, on PROCESSES worker processes,
    HASH_CHUNK files per task; None when the worker processes failed (_in_processes). Every file is read whole: the
    digests are sha256_file's."""
    paths = [str(path) for path in paths]
    tasks = [paths[at:at + HASH_CHUNK] for at in range(0, len(paths), HASH_CHUNK)]
    found = _in_processes(_digest_chunk, tasks, processes)
    return None if found is None else [digest for chunk in found for digest in chunk]


def hash_files(run, paths, workers=None):
    """{relative path: SHA-256} of PATHS under RUN; a file that cannot be read raises its OSError. WORKERS: that many
    threads; by default worker processes for a large set (hash_processes), else at most 8 threads."""
    run = Path(run)
    if not paths:
        return {}
    paths = list(paths)
    processes = 0 if workers else hash_processes(len(paths))
    digests = digest_paths([run / relative for relative in paths], processes) if processes else None
    if digests is not None:
        for digest in digests:
            if isinstance(digest, OSError):
                raise digest
        return dict(zip(paths, digests))
    workers = workers or min(8, os.cpu_count() or 1)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(zip(paths, pool.map(lambda relative: sha256_file(run / relative), paths)))


def input_files(command, run):
    """Existing regular files under the run named on the command line (checked before reuse)."""
    found = []
    for part in map(str, command):
        relative = under_run(part, run)
        if relative and relative != '.' and (Path(run) / relative).is_file():
            found.append(relative)
    return sorted(set(found))


# --------------------------------------------------------------------------
# Read trace: every stage run checks that its fingerprint covered what it read

from build_profile import READS_FOLDER, TRACE_ENV, TRACE_HOOK_FOLDER, reads_path, trace_environment  # noqa: E402
# Written into the run (profile/trace-hook/sitecustomize.py) and put first on the stage's
# PYTHONPATH by the stage wrapper. It only observes: every Python process of the stage
# (workers and repository tools it starts included) appends the repository files it opens
# for reading, and Python code it loads from outside the checkout, to one list.
TRACE_HOOK = '''# Stage read trace (tools/build_cache.py). Observes file opens; never changes them.
import os
import sys


def _install():
    target = os.environ.get('AMIWIND_STAGE_TRACE', '')
    if not target or target == 'off':
        return
    root = ROOT.rstrip('/') + '/'
    outside = [path.rstrip('/') + '/' for path in os.environ.get('PYTHONPATH', '').split(os.pathsep)
               if path and os.path.isabs(path) and not (path.rstrip('/') + '/').startswith(root)
               and not path.rstrip('/').endswith('/' + HOOK_FOLDER)]
    try:
        handle = os.open(target, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    except OSError:
        return
    seen = set()
    written = set()
    copying = set()
    run = globals().get('RUN')
    run = run.rstrip('/') + '/' if run else None
    diagnostic_names = globals().get('DIAGNOSTIC') or ()
    neutral = frozenset(globals().get('NEUTRAL') or ())
    # Storage pool reads ('%' lines, BUILD-POOL-ARG-UNFINGERPRINTED-35): the pool is not fingerprinted by
    # content, so every read of it must be a keyed lookup (keys/NAMESPACE/..) or a verified object (objects/..).
    pools = [path.rstrip('/') + '/' for path in globals().get('POOLS') or ()]
    fallback = os.environ.get('AMIWIND_CACHE_FALLBACK', '')
    if fallback and os.path.isabs(fallback):
        pools.append(fallback.rstrip('/') + '/asset-pool-v1/')

    # Trace form 2 (B7, v0.0.42): directory listings of the checkout ('#L' / '#R' recursive lines) and the
    # processes a stage starts ('$' lines) are listed too, so a stage's record can name exactly what it ran
    # and read (Recorder.used_record): a listing can see a new file, a process the trace does not follow can
    # read anything.
    os.write(handle, b'#v2\\n')
    # Run-folder reads ('+' lines, BUILD-CUTOFF-WHOLE-ANCESTOR-51): every run-folder file the stage's Python processes
    # open for reading or take whole by a hard link or a rename (a path through a symbolic link: its target too), and
    # every run folder they list ('+' + folder + '/'). The marker says this trace lists them, so a stage's record can
    # name what it read of the run folder (run_reads_record): an earlier stage whose outputs differ passes it over only
    # when a file it read, listed, wrote or made is among the different ones.
    if run is not None:
        os.write(handle, b'#runreads1\\n')
    hook_folder = os.path.dirname(os.path.abspath(__file__))

    def run_read(path, folder=False):
        try:
            if isinstance(path, bytes):
                path = os.fsdecode(path)
            path = os.path.abspath(path)
            places = [path]
            real = os.path.realpath(path)
            if real != path:
                places.append(real)
            for place in places:
                if (place + '/').startswith(run):
                    line = '+' + (place + '/')[len(run):].rstrip('/') + ('/' if folder else '') + '\\n'
                    if line not in seen:
                        seen.add(line)
                        os.write(handle, line.encode('utf-8', 'surrogateescape'))
        except Exception:  # noqa: BLE001 - tracing must never change the stage; the record is then incomplete
            os.write(handle, b'+?\\n')

    def listed(path, recursive=False):
        if isinstance(path, bytes):
            path = os.fsdecode(path)
        if path is None:
            path = '.'
        if not isinstance(path, str):
            return
        path = os.path.abspath(path)
        if (path.rstrip('/') + '/').startswith(root):
            line = ('#R' if recursive else '#L') + path[len(root):].rstrip('/') + '\\n'
            if line not in seen:
                seen.add(line)
                os.write(handle, line.encode('utf-8', 'surrogateescape'))
        if run is not None and (path.rstrip('/') + '/').startswith(run):
            run_read(path, folder=True)

    def globbed(args):
        pattern = os.fsdecode(args[0]) if isinstance(args[0], bytes) else args[0]
        if not isinstance(pattern, str):
            return
        base = args[2] if len(args) > 2 and isinstance(args[2], (str, bytes)) else None
        if base is not None and not os.path.isabs(pattern):
            pattern = os.path.join(os.fsdecode(base), pattern)
        parts = pattern.split('/')
        fixed = []
        for part in parts:
            if any(ch in part for ch in '*?['):
                break
            fixed.append(part)
        listed('/'.join(fixed) or '/', recursive=('**' in pattern and bool(args[1])) or len(fixed) < len(parts) - 1)

    def compiled_reads(texts, base):
        folders, pending, seen = [], [], set()
        i = 0
        while i < len(texts):
            t = texts[i]
            if t == '-I' and i + 1 < len(texts):
                folders.append(os.path.abspath(os.path.join(base, texts[i + 1])))
                i += 1
            elif t.startswith('-I'):
                folders.append(os.path.abspath(os.path.join(base, t[2:])))
            elif t.endswith(('.c', '.h', '.inc', '.s', '.S')) and not t.startswith('-'):
                path = os.path.abspath(os.path.join(base, t))
                if os.path.isfile(path):
                    pending.append(path)
            i += 1
        while pending and len(seen) < 4000:
            path = pending.pop()
            if path in seen:
                continue
            seen.add(path)
            if (path + '/').startswith(root) or path.startswith(root):
                line = '^' + path[len(root):] + '\\n'
                os.write(handle, line.encode('utf-8', 'surrogateescape'))
            try:
                with open(path, 'rb') as source:
                    lines = source.read().decode('latin-1').split('\\n')
            except OSError:
                continue
            here = os.path.dirname(path)
            for raw in lines:
                text = raw.strip()
                if not text.startswith('#'):
                    continue
                text = text[1:].strip()
                if not text.startswith('include'):
                    continue
                text = text[7:].strip()
                if not text.startswith('"') or '"' not in text[1:]:
                    continue
                name = text[1:text.index('"', 1)]
                for folder in [here] + folders:
                    candidate = os.path.abspath(os.path.join(folder, name))
                    if os.path.isfile(candidate):
                        pending.append(candidate)
                        break

    def spawned(event, args):
        if event == 'os.system':
            command = os.fsdecode(args[0]) if isinstance(args[0], bytes) else str(args[0])
            exe, argv, cwd, env = command.split()[0] if command.split() else '', [command], None, None
        elif event == 'subprocess.Popen':
            executable, argv, cwd, env = args
            argv = [argv] if isinstance(argv, (str, bytes)) else list(argv or ())
            exe = executable or (argv[0] if argv else '')
        else:  # os.posix_spawn, os.exec: (path, argv, env)
            exe, argv, env = args[0], list(args[1] or ()), args[2] if len(args) > 2 else None
            cwd = None
        exe = os.path.basename(os.fsdecode(exe) if isinstance(exe, bytes) else str(exe))
        texts = [os.fsdecode(a) if isinstance(a, bytes) else str(a) for a in argv] + ([os.fsdecode(cwd) if isinstance(cwd, bytes) else str(cwd)] if cwd else [])
        flags = []
        if exe.startswith('python') or exe == os.path.basename(sys.executable):
            flags.append('py')
            if isinstance(env, dict) and (hook_folder not in [os.path.abspath(p) for p in str(
                    env.get('PYTHONPATH', '')).split(os.pathsep) if p] or env.get('AMIWIND_STAGE_TRACE') != target):
                flags.append('untraced')
        if any(t.startswith(root) or (' ' + root) in t for t in texts):
            flags.append('repo')
        compiler = 'py' not in flags and exe in ('cc', 'gcc', 'm68k-amigaos-gcc', 'clang')
        if compiler:
            flags.append('cc')
        os.write(handle, ('$' + exe + '\\t' + ','.join(flags) + '\\n').encode('utf-8', 'surrogateescape'))
        if compiler:
            # (relative paths too: a compiler run in the checkout with relative sources named no checkout path and
            # read headers no record saw)
            # BUILD-CHIM-RECORD-COMPILER-INCOMPLETE-51: what a C compiler reads of the checkout: the sources on its
            # command line and their #include "..." closure through its -I folders ('^' lines), so the record of a
            # stage that compiles is complete
            try:
                compiled_reads(texts, os.fsdecode(cwd) if isinstance(cwd, bytes) else (str(cwd) if cwd else os.getcwd()))
            except Exception:  # noqa: BLE001 - tracing must never change the stage
                os.write(handle, b'$compiler-reads\\tuntraced\\n')
        if run is not None and ('py' not in flags or 'untraced' in flags):
            # A process the trace does not follow (a compiler, ffmpeg) writes only where it is pointed: its working
            # folder and the run paths on its command line. Those run folders are listed ('~' lines), so a file it
            # wrote there is known to be this stage's when another stage running at the same time saw it change
            # too (Recorder.close, BUILD-REUSE-INTRO-CENSUS-REPLACED-48).
            base = os.fsdecode(cwd) if isinstance(cwd, bytes) else (str(cwd) if cwd else os.getcwd())
            base = os.path.abspath(base)
            places = [base]
            for text in texts:
                for part in [text] + ([text.split('=', 1)[1]] if '=' in text else []):
                    if part and ('/' in part or os.path.exists(os.path.join(base, part))):
                        places.append(os.path.abspath(os.path.join(base, part)))
            for place in places:
                if not (place + '/').startswith(run):
                    continue
                folder = place if os.path.isdir(place) or not os.path.splitext(place)[1] else os.path.dirname(place)
                line = '~' + (folder + '/')[len(run):].rstrip('/') + '\\n'
                if line not in seen:
                    seen.add(line)
                    os.write(handle, line.encode('utf-8', 'surrogateescape'))

    def is_diagnostic(path):
        return path.endswith('.log') or os.path.basename(path) in diagnostic_names

    def wrote(path):
        # Writes into the run folder ('>' lines): which of two stages running at the same time wrote a
        # file both saw change (Recorder.close; BUILD-REUSE-ATTRIBUTION-33).
        if isinstance(path, bytes):
            path = os.fsdecode(path)
        if not isinstance(path, str) or run is None:
            return
        if not path.startswith('/'):
            path = os.path.abspath(path)
        if path.startswith(run) and path not in written:
            written.add(path)
            os.write(handle, ('>' + path[len(run):] + '\\n').encode('utf-8', 'surrogateescape'))

    def hook(event, args):
        if not args:
            return
        if event == 'shutil.copyfile':
            # A diagnostic copied byte for byte into another diagnostic (the scene chain's copytree of the
            # previous scene: bsp-scene/light.log -> npc-scene/light.log) is not read: its bytes only reach a
            # diagnostic, which no stage reads and no reuse compares (BUILD-SCENE-DIAGNOSTIC-COPY-35). The
            # copy's own open of the source is not listed; any other read of it still is.
            try:
                source, target = (os.fsdecode(os.fspath(part)) for part in args[:2])  # copytree passes DirEntry objects
                source, target = os.path.abspath(source), os.path.abspath(target)
                if run is not None and source.startswith(run) and is_diagnostic(source) and is_diagnostic(target):
                    copying.add(source)
            except Exception:  # noqa: BLE001 - tracing must never change the stage
                pass
            return
        if event in ('os.listdir', 'os.scandir'):
            try:
                # the import system lists every folder on its search path (FileFinder): not a read of the stage
                frame, depth = sys._getframe(1), 0
                while frame is not None and depth < 4:
                    if frame.f_code.co_filename.startswith('<frozen importlib'):
                        return
                    frame, depth = frame.f_back, depth + 1
                # a listing made by the key code itself (the SourceIndex walk of the checkout behind an in-stage
                # cache key): not a read of the stage, as its calls are not (BUILD-REUSE-KEY-WALK-LISTED-51)
                frame, depth = sys._getframe(1), 0
                while frame is not None and depth < 12:
                    name = frame.f_code.co_filename
                    if name.startswith(root):
                        if name[len(root):] in neutral:
                            return
                        break
                    frame, depth = frame.f_back, depth + 1
                listed(args[0])
            except Exception:  # noqa: BLE001 - tracing must never change the stage
                pass
            return
        if event in ('glob.glob', 'glob.glob/2'):
            try:
                globbed(args)
            except Exception:  # noqa: BLE001
                pass
            return
        if event in ('subprocess.Popen', 'os.posix_spawn', 'os.exec', 'os.system'):
            try:
                spawned(event, args)
            except Exception:  # noqa: BLE001
                pass
            return
        if event != 'open':
            try:
                if event in ('os.rename', 'os.replace', 'os.link', 'os.symlink') and len(args) > 1:
                    wrote(args[1])
                    if event != 'os.symlink' and run is not None and isinstance(args[0], (str, bytes)):
                        # the file a hard link or a rename takes whole is read without an open ('+' line)
                        source = os.path.abspath(os.fsdecode(args[0]) if isinstance(args[0], bytes) else args[0])
                        if (source + '/').startswith(run) and not is_diagnostic(source):
                            run_read(source)
                elif event in ('os.remove', 'os.rmdir'):
                    wrote(args[0])
            except Exception:  # noqa: BLE001 - tracing must never change the stage
                pass
            return
        try:
            path, mode = args[0], args[1] if len(args) > 1 else None
            flags = args[2] if len(args) > 2 else 0
            if isinstance(path, bytes):
                path = os.fsdecode(path)
            if not isinstance(path, str):
                return
            if isinstance(mode, str):
                if 'w' in mode or 'a' in mode or 'x' in mode or '+' in mode:
                    wrote(path)
                    return
            elif isinstance(flags, int) and flags & 3 in (os.O_WRONLY, os.O_RDWR):
                wrote(path)
                if flags & 3 == os.O_WRONLY:
                    return
            if not path.startswith('/'):
                path = os.path.abspath(path)
            if path in copying:
                copying.discard(path)  # the copy's own read (shutil.copyfile event above)
                return
            if path in seen:
                return
            if run is not None and (path + '/').startswith(run) and not is_diagnostic(path):
                run_read(path)     # a run-folder read ('+' line); a diagnostic's is a '<' line below
            if path.startswith(root):
                # an open made by the key code itself (the SourceIndex walk behind an in-stage unit cache key
                # hashes the source text it reaches): not a read of the stage, as its listings are not (the area,
                # room and Balmora room stages "read" check_actor_ground, actor_frames, stair_walk, chim/collision
                # and chim/cut that way and were refused on every reuse: BUILD-STAGE-READS-UNFINGERPRINTED-48).
                # Checked before seen: a real import of the file later in this process is still recorded.
                frame, depth = sys._getframe(1), 0
                while frame is not None and depth < 12:
                    name = frame.f_code.co_filename
                    if name.startswith(root):
                        if name[len(root):] in neutral:
                            return
                        break
                    frame, depth = frame.f_back, depth + 1
            seen.add(path)
            if run is not None and path.startswith(run) and is_diagnostic(path):
                # A run-folder diagnostic read by a stage ('<' lines): not allowed (Recorder.after).
                os.write(handle, ('<' + path[len(run):] + '\\n').encode('utf-8', 'surrogateescape'))
                return
            pool = next((prefix for prefix in pools if path.startswith(prefix)), None)
            if pool is not None:
                os.write(handle, ('%' + path[len(pool):] + '\\n').encode('utf-8', 'surrogateescape'))
                return
            if path.startswith(root):
                line = path[len(root):]
            elif path.endswith(('.py', '.pyc')) and any(path.startswith(prefix) for prefix in outside):
                line = '!' + path
            else:
                return
            os.write(handle, (line + '\\n').encode('utf-8', 'surrogateescape'))
        except Exception:  # noqa: BLE001 - tracing must never change the stage
            pass

    sys.addaudithook(hook)
    # Call trace (scope 'units'): the first run of each repository function is listed as
    # '@file<TAB>name' (its top-level function or class); each code object reports once,
    # then its event is switched off (sys.monitoring, Python 3.12+).
    monitoring = getattr(sys, 'monitoring', None)
    if monitoring is None:
        return
    for tool in (4, 3):
        try:
            monitoring.use_tool_id(tool, 'amiwind-stage-trace')
            break
        except ValueError:
            continue
    else:
        return

    def started(code, offset):
        try:
            path = code.co_filename
            if not path.startswith('/'):
                path = os.path.abspath(path)
            if path.startswith(root) and path.endswith('.py'):
                # the top-level function or class, and a class's method (Class.method: its own unit in form 3)
                parts = code.co_qualname.split('.', 2)
                name = parts[0] if len(parts) < 2 or parts[0].startswith('<') or parts[1].startswith('<') \\
                    else parts[0] + '.' + parts[1]
                os.write(handle, ('@' + path[len(root):] + '\\t' + name + '\\n').encode('utf-8', 'surrogateescape'))
        except Exception:  # noqa: BLE001 - tracing must never change the stage
            pass
        return monitoring.DISABLE

    try:
        monitoring.register_callback(tool, monitoring.events.PY_START, started)
        monitoring.set_events(tool, monitoring.events.PY_START)
    except Exception:  # noqa: BLE001
        pass


def _install_exit_traceback():
    # The traceback of a stage's error (BUILD-FAILURE-NO-DETAILS-66, tools/build_failure.py): the stage's own process
    # (the stage wrapper's child) that ends with an error while it handles an exception, as the stage tools'
    # "Error: ..." exits do (argparse's exit calls sys.exit), prints that exception's traceback under the error line,
    # so the stage log and the build's FAILURE.md say where it came from. Its workers and the tools it starts are left
    # alone, and how the process ends never changes.
    owner = os.environ.get('AMIWIND_STAGE_WRAPPER_PID', '')
    try:
        if not owner or os.getppid() != int(owner):
            return
    except (ValueError, OSError):
        return
    me = os.getpid()
    original = sys.exit

    def exit(status=None):
        try:
            error = sys.exc_info()[1]
            if os.getpid() == me and status not in (None, 0) and isinstance(error, Exception) \\
                    and not getattr(exit, 'printed', False):
                exit.printed = True
                import traceback
                sys.stdout.flush()
                sys.stderr.write('[stage] the traceback of the error above:\\n')
                traceback.print_exception(type(error), error, error.__traceback__, file=sys.stderr)
                sys.stderr.flush()
        except Exception:  # noqa: BLE001 - the traceback never changes how the stage ends
            pass
        return original(status)

    sys.exit = exit


_install()
_install_exit_traceback()
# Keep the interpreter's own sitecustomize (if any) working.
_here = os.path.dirname(os.path.abspath(__file__))
_path = list(sys.path)
try:
    sys.path[:] = [entry for entry in sys.path if os.path.abspath(entry or '.') != _here]
    del sys.modules[__name__]
    import sitecustomize  # noqa: F401
except Exception:  # noqa: BLE001
    pass
finally:
    sys.path[:] = _path
'''


def write_trace_hook(run, root, pools=()):
    """Install the read-trace hook into RUN (profile/trace-hook); False when switched off. POOLS: the storage
    pool folders whose reads are listed as '%' lines (pool_read_problems)."""
    if os.environ.get(TRACE_ENV, '') == 'off' or os.name != 'posix':
        return False
    folder = Path(run) / 'profile' / TRACE_HOOK_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    (Path(run) / 'profile' / READS_FOLDER).mkdir(exist_ok=True)
    text = TRACE_HOOK.replace('import os\n', f'import os\n\nROOT = {str(Path(root).resolve())!r}\n'
                              f'RUN = {str(Path(run).resolve())!r}\n'
                              f'DIAGNOSTIC = {sorted(DIAGNOSTIC_NAMES)!r}\n'
                              f'NEUTRAL = {sorted(OUTPUT_NEUTRAL)!r}\n'
                              f'HOOK_FOLDER = {TRACE_HOOK_FOLDER!r}\n'
                              f'POOLS = {sorted({str(Path(pool)) for pool in pools})!r}\n', 1)
    temporary = folder / 'sitecustomize.tmp'
    temporary.write_text(text)
    temporary.replace(folder / 'sitecustomize.py')
    return True


def stage_closures(steps, index):
    """{stage: sorted repository files its fingerprint covers, or None (all files)}."""
    result = {}
    root = index.root.resolve()
    for name, command in steps:
        command = [str(part) for part in command]
        script = stage_script(command)
        if script is None or not script.is_file():
            result[name] = None
            continue
        python, data, uncertain = index.closure(script)
        if uncertain:
            result[name] = None
            continue
        covered = set(python) | set(data)
        for part in command:
            path = Path(part)
            if path.is_absolute() and path.exists():
                try:
                    inside = path.resolve().relative_to(root).as_posix()
                except ValueError:
                    continue
                prefix = '' if inside == '.' else inside + '/'
                covered |= {p for p in index.files if p == inside or p.startswith(prefix)}
        result[name] = sorted(covered)
    return result


def stage_units(steps, index):
    """({stage: {python file: reached units}}, {python file: its function units}) for scope 'units'.

    Checked against the stage's call trace: a function that ran but whose source the
    fingerprint left out makes the stage's outputs not reusable (check_calls).
    """
    if index.scope != 'units':
        return {}, {}
    stages, modules = {}, {}
    for name, command in steps:
        script = stage_script([str(part) for part in command])
        if script is None or not script.is_file():
            continue
        python, _, uncertain = index.closure(script)
        if uncertain:
            continue
        reached = index.reached_units(script) or {}
        stages[name] = {path: sorted(units) for path, units in sorted(reached.items())}
        for path in reached:
            # a class of its own (form 3) is left out: its body runs on every import of its module (literal
            # attributes only) and is no use of it; each method it has is checked by name ('Class.method')
            symbols = index._module_symbols(path)
            modules.setdefault(path, sorted(unit for unit in symbols['units']
                                            if not unit.startswith('<') and unit not in (symbols.get('classes') or {})))
    return stages, modules


def apply_module(path):
    """True for a repository module of the reuse step (APPLY_STEMS: build_cache.py apply and what it loads)."""
    folder, _, name = path.rpartition('/')
    return folder == 'tools' and name.endswith('.py') and name[:-3] in APPLY_STEMS


def check_calls(lines, reached, modules, run_inside=None):
    """Functions a stage ran ('@file<TAB>name' trace lines) whose source its fingerprint left out."""
    misses = set()
    for line in lines:
        if not line.startswith('@'):
            continue
        path, _, name = line[1:].rstrip('\n').partition('\t')
        if (run_inside and (path == run_inside or path.startswith(run_inside + '/'))) or path in OUTPUT_NEUTRAL:
            continue
        # a pool scheduling function never builds, reads or writes a unit's data (SCHEDULING_UNITS); the idle-worker
        # watcher is started by an instrumentation hook (pool_status), which the reach does not follow, so 24 stages
        # of the v0.0.48-rc1 build were refused for it (BUILD-REUSE-RC1-RECORDS-REFUSED-48)
        if (path, name) in SCHEDULING_UNITS:
            continue
        if path in modules and name not in modules[path] and '.' in name:
            name = name.split('.', 1)[0]   # Class.method of a class that is no unit of its own: the class's name
        if path not in modules or name not in modules[path]:
            continue  # import-time code, a class or a decorated function: counted with the module ('<top>')
        if name not in reached.get(path, ()):
            misses.add(f'{path}:{name}')
    return sorted(misses)


# Trace lines that are not repository reads: '@' code entered, '>' run-folder writes, '<' run-folder diagnostics
# read, '%' storage pool reads, '#' form and directory listings, '$' processes started (B7), '~' run folders a
# process the trace does not follow was pointed at (BUILD-REUSE-INTRO-CENSUS-REPLACED-48), '^' the checkout files a C
# compiler the stage started reads (its sources and their include closure; BUILD-CHIM-RECORD-COMPILER-INCOMPLETE-51),
# '=' a file a cache that gave the stage a result keys whole (pass_cache.covered_lines, BUILD-KEY-UNIT-RESTORED-CODE-52),
# '+' a run-folder file read or folder listed (run_reads_record, BUILD-CUTOFF-WHOLE-ANCESTOR-51).
TRACE_MARKS = ('@', '>', '<', '%', '#', '$', '~', '^', '=', '+')


def check_reads(lines, covered, files, root, run_inside=None):
    """(misses, uncovered, outside) of one stage's read list.

    misses: fingerprinted repository files the stage read but its fingerprint left out;
    uncovered: repository files no fingerprint covers (prose, tests) that it read;
    outside: Python code it loaded from outside the checkout.
    """
    misses, uncovered, outside = set(), set(), set()
    covered = None if covered is None else set(covered)
    for line in lines:
        line = line.strip()
        if not line:
            continue
        if line.startswith('!'):
            # The builder's own instrumentation (the stage wrapper, `build_cache.py apply` of a
            # reused stage) may load from another checkout on PYTHONPATH; it never changes outputs.
            folder, _, name = line[1:].rpartition('/')
            stem = name.split('.')[0]
            if stem not in APPLY_STEMS:  # report the source of a cached .pyc
                outside.add((folder[:-len('/__pycache__')] if folder.endswith('/__pycache__') else folder)
                            + '/' + stem + '.py')
            continue
        parts = line.split('/')
        if '__pycache__' in parts:
            at = parts.index('__pycache__')
            if at + 1 < len(parts) and parts[-1].endswith('.pyc'):
                line = '/'.join(parts[:at] + [parts[-1].split('.')[0] + '.py'])
                parts = line.split('/')
        if (run_inside and (line == run_inside or line.startswith(run_inside + '/'))) or parts[0] in SKIP_DIRECTORIES - {'tests'} \
                or parts[0].startswith('.') or line in OUTPUT_NEUTRAL:
            continue
        if line in files:
            if line == CHIM_COMPAT_TABLE and covered is not None and CHIM_LABEL_FILE in covered:
                continue  # read for the CHIM label's line, which the key holds (BUILD-CHIM-LABEL-IN-KEYS-48)
            if covered is not None and line not in covered:
                misses.add(line)
        elif not any(part.startswith('.') for part in parts) and (Path(root) / line).is_file():
            uncovered.add(line)
    return sorted(misses), sorted(uncovered), sorted(outside)


def pool_read_problems(lines):
    """(problems, summary) of a stage's storage pool reads ('%' trace lines, paths inside the pool).

    The pool is not fingerprinted by content (in_storage_pool): a stage may read it only through a keyed lookup
    (tools/file_cache.py: keys/NAMESPACE/KK/KEY.json, the key a hash of inputs the stage's own fingerprint
    covers) and the verified objects such a key names (objects/KK/SHA256). Any other pool file read is an input
    no fingerprint covers (BUILD-POOL-ARG-UNFINGERPRINTED-35). summary: {'objects': n, 'keys': {namespace: n}}.
    """
    problems, keys, objects = [], {}, 0
    for line in lines:
        if not line.startswith('%'):
            continue
        parts = line[1:].rstrip('\n').split('/')
        if len(parts) == 3 and parts[0] == 'objects' and len(parts[1]) == 2 and parts[2].startswith(parts[1]):
            objects += 1
        elif len(parts) >= 4 and parts[0] == 'keys' and parts[-1].endswith('.json') \
                and len(parts[-2]) == 2 and parts[-1].startswith(parts[-2]):
            namespace = '/'.join(parts[1:-2])
            keys[namespace] = keys.get(namespace, 0) + 1
        else:
            problems.append('/'.join(parts))
    summary = {'objects': objects, 'keys': dict(sorted(keys.items()))} if objects or keys else {}
    return sorted(set(problems)), summary


# --------------------------------------------------------------------------
# What a stage really used (B7, v0.0.42; BUILD-REUSE-KEYS-TOO-BROAD-35)
#
# A stage's key covers everything its code CAN reach (functions, data files named in its code, whole folders
# named with a computed part). A stage that ran records, from its trace (form 2), what it DID use: every
# repository function and module top it ran (by the SHA-256 of its text), every repository file it read (by
# SHA-256) and every repository folder it listed (by the SHA-256 of its names). The stage's outputs are a
# function of its inputs (the other parts of the key) and of exactly this code and these files: with the same
# inputs it runs the same code and reads the same files again. So when a later key differs only in its sources,
# and every unit, file and listing of the record is unchanged, the stage is reused (narrowed reuse); the reuse
# plan says so and names the changed files the stage never used. A record is complete only when the trace saw
# every process of the stage: a Python process started without the trace, or another program given a checkout
# path, leaves it incomplete, and the key is compared whole as before. AMIWIND_REUSE_NARROWING=off: the whole
# key, always (the method before v0.0.42).

USED_SCHEMA = 1
NARROWING_ENV = 'AMIWIND_REUSE_NARROWING'


def narrowing_enabled():
    return os.environ.get(NARROWING_ENV, 'on') != 'off'


def listing_digest(root, relative, recursive=False):
    """SHA-256 of the names in a checkout folder (recursive: every file below it), None when it is gone."""
    folder = Path(root) / relative
    if not folder.is_dir():
        return None
    if recursive:
        names = sorted(p.relative_to(folder).as_posix() for p in folder.rglob('*')
                       if '__pycache__' not in p.parts and not p.name.endswith('.pyc'))
    else:
        names = sorted(n for n in os.listdir(folder) if n != '__pycache__' and not n.endswith('.pyc'))
    return hashlib.sha256('\n'.join(names).encode('utf-8', 'surrogateescape')).hexdigest()


def used_record(lines, index, run_inside=None, reused=False):
    """The record of what a stage used (see above), from its trace lines and its checkout's index."""
    root = Path(index.root)
    record = {'schema': USED_SCHEMA, 'top_format': index.top_format, 'complete': True, 'why': []}
    if '#v2' not in lines:
        record.update(complete=False, why=['trace form 1 (no listings or processes)'])
        return record

    def inside(path):
        return bool(run_inside) and (path == run_inside or path.startswith(run_inside + '/'))
    called, opened, listed, compiled, keyed = {}, set(), {}, set(), set()
    for line in lines:
        if line.startswith('='):
            # a file a cache that gave this stage a result keys whole (pass_cache.covered_lines,
            # BUILD-KEY-UNIT-RESTORED-CODE-52)
            path = line[1:].strip()
            if not (inside(path) or path in OUTPUT_NEUTRAL):
                keyed.add(path)
        elif line.startswith('@'):
            path, _, name = line[1:].partition('\t')
            if inside(path) or path in OUTPUT_NEUTRAL or (reused and apply_module(path)):
                continue
            called.setdefault(path, set()).add(name)
        elif line.startswith(('#L', '#R')):
            listed[line[2:]] = listed.get(line[2:], False) or line[1] == 'R'
        elif line.startswith('$'):
            exe, _, flags = line[1:].partition('\t')
            flags = set(flags.split(',')) if flags else set()
            if 'untraced' in flags:
                record['why'].append('started a Python process without the trace (%s)' % exe)
            elif 'repo' in flags and 'py' not in flags and 'cc' not in flags:
                record['why'].append('started %s with a checkout path' % exe)
        elif line.startswith('^'):
            # what a C compiler read of the checkout (its sources and their include closure, traced by the hook)
            compiled.add(line[1:].strip())
        elif line.startswith('!'):
            name = line[1:].rpartition('/')[2]
            if name.split('.')[0] not in APPLY_STEMS:
                record['why'].append('ran Python code from outside the checkout (%s)' % line[1:])
        elif not line.startswith(TRACE_MARKS) and line.strip():
            if '__pycache__' in line.split('/'):
                continue      # a module's compiled form: the module itself is listed by its '@' lines
            opened.add(line.strip())
    if record['why']:
        record['complete'] = False
        return record
    units = {}
    for path, names in sorted(called.items()):
        if path not in index.files or not path.endswith('.py'):
            continue
        symbols = index._module_symbols(path)
        texts = symbols.get('texts') or {}
        functions = set(symbols.get('units') or ())
        wanted = {'<top>'}
        classes = symbols.get('classes') or {}
        for name in names:
            head = name.split('.', 1)[0]
            if name == '<module>':
                if '<main>' in texts:
                    wanted.add('<main>')
            elif name in functions and not name.startswith('<'):
                wanted.add(name)
                if head in classes:
                    wanted.add(head)                   # a method runs with its class's own unit
            elif head in classes:
                wanted.add(head)                       # its class's body (each method it ran is named: Class.method)
                if name != head:                       # a method this module no longer has: all of them
                    wanted.update(classes[head]['methods'])
            # a class, a decorated function, a comprehension or lambda at module level: part of '<top>'
        units[path] = wanted
    from stage_record import recorded_tables      # the tables that code names (-59)
    for path, extra in recorded_tables(index, units).items():
        units.setdefault(path, {'<top>'}).update(extra)
    for path in sorted(units):
        hashes = index.unit_hashes(path, units[path])
        if hashes is None or any(v is None for v in hashes.values()):
            record.update(complete=False, why=['cannot hash the units of %s' % path])
            return record
        units[path] = hashes
    data = {}
    for path in sorted(opened | compiled):
        parts = path.split('/')
        if inside(path) or path in OUTPUT_NEUTRAL or parts[0] in SKIP_DIRECTORIES \
                or any(part.startswith('.') for part in parts):
            continue
        if path.endswith('.py') and path in called:
            continue          # imported: its code is in units
        if path in index.files:
            data[path] = index.files[path]
    for path in sorted(keyed):
        if path in index.files:
            data[path] = index.files[path]       # whole, also when some of its code ran
    listings = {}
    for path, recursive in sorted(listed.items()):
        if not inside(path):
            listings[('R:' if recursive else 'L:') + path] = listing_digest(root, path, recursive)
    record.update(units=units, data=data, listed=listings)
    return record


def narrowed_unchanged(old_run, name, index, script=None):
    """(True, None) when the stage's record in OLD_RUN (where it last really ran) names only code, files and
    listings that are unchanged in INDEX's checkout; else (False, why). SCRIPT: the stage's (stage_record.py)."""
    if not narrowing_enabled():
        return False, 'narrowing off'
    record = (ran_manifest(old_run, name) or {}).get('used')
    if not record or record.get('schema') != USED_SCHEMA:
        return False, 'no record of what it used'
    if not record.get('complete'):
        return False, 'record incomplete: ' + '; '.join(record.get('why') or ['unknown'])
    from stage_record import whole_read_missing
    why = whole_read_missing(record, index, script)
    if why:
        return False, why
    top_format = record.get('top_format')
    for path, hashes in (record.get('units') or {}).items():
        # scheduling units key no stage, also in records written before SCHEDULING_UNITS existed
        hashes = {u: h for u, h in hashes.items() if (path, u) not in SCHEDULING_UNITS}
        now = index.unit_hashes(path, hashes, top_format)
        if now != hashes:
            changed = sorted(u for u in hashes if (now or {}).get(u) != hashes[u])
            return False, 'it ran changed code: %s %s' % (path, ', '.join(changed[:3]))
    for path, digest in (record.get('data') or {}).items():
        if path not in index.files or index.files[path] != digest:
            return False, 'it read a changed file: ' + path
    for key, digest in (record.get('listed') or {}).items():
        kind, _, path = key.partition(':')
        if listing_digest(index.root, path, kind == 'R') != digest:
            return False, 'a folder it listed changed: ' + path
    return True, None


def only_sources_changed(old_components, new_components):
    """True when, of a stage's own key parts, only its sources differ (its dependencies may differ too)."""
    changed = [part for part in explain(old_components or {}, new_components or {})
               if not part.startswith('dependency ')]
    return bool(changed) and all(part == 'sources' or part.startswith('sources (') for part in changed)


# --------------------------------------------------------------------------
# What a stage took of the run folder (BUILD-CUTOFF-WHOLE-ANCESTOR-51)
#
# An earlier stage whose outputs differ between two runs passed every stage after it over, whatever that stage read
# of them: in the v0.0.76-dev3 build the reading stage wrote two font files of the opening scene anew, and the actor
# method and actor library stages, which take from that scene its palette and its resident records only, were passed
# over and baked again (about an hour). A stage's record now names what it took of the run folder (run_reads): every
# run-folder file its Python processes opened for reading, hard-linked or renamed ('+' trace lines; the target of a
# path through a symbolic link as well), every run folder they listed, and the run-folder files they wrote. An earlier
# stage whose outputs differ only in the content (SHA-256, or mode without the write bits) of files both records hold
# (output_delta) passes the stage over only when the stage read, wrote or made one of those files, listed its folder,
# or opened a folder above it (a listing by descriptor: os.fwalk, shutil.rmtree) (reads_spare). The whole outputs are
# compared as before when the stage's record has no such list (recorded before the trace listed run-folder reads, or
# not traced), when its trace saw a run-folder read it could not list, when the stage pointed a process the trace
# does not follow at the run folder ('~' lines) or started a Python process without the trace, and when the earlier
# stage's outputs differ in which files, links, deletions or folders they hold (a file that appears or goes is seen
# by an existence check, which opens nothing). A stage's run-folder reads are traced as its repository reads are:
# Python opens, hard links, renames and listings; a size or time stat without an open is not seen.

RUN_READS_SCHEMA = 1
RUN_READS_MARK = '#runreads1'
# The scheduler's verified copies of an early reader's dependency files, laid out as the run (build_parallel
# execute_parallel start_early: run / 'profile' / 'early-inputs' / NAME): a read there is a read of the file it copies.
EARLY_INPUTS = 'profile/early-inputs'


def run_reads_record(lines, stage=None, outputs=()):
    """{'schema', 'complete', 'why', 'paths', 'listed', 'written'}: what one run of STAGE took of the run folder, from
    its trace LINES. paths: run-relative files (and folders) opened for reading or taken whole by a link or a rename
    ('' = the run folder itself); listed: folders listed; written: files written, renamed to, linked or removed.
    OUTPUTS: the stage's own recorded files, links and deletions, left out of the lists (always counted as touched,
    run_reads_of). Incomplete ('complete' False, no lists) when the trace is of an older form or saw something it
    cannot follow."""
    record = {'schema': RUN_READS_SCHEMA, 'complete': True, 'why': []}
    if RUN_READS_MARK not in lines:
        record.update(complete=False, why=['its trace lists no run-folder reads (an older trace form)'])
        return record
    early = f'{EARLY_INPUTS}/{stage}/' if stage else None
    paths, listed, written, why = set(), set(), set(), []
    for line in lines:
        if line.startswith('+'):
            path = line[1:]
            if path == '?':
                why.append('a run-folder read could not be listed')
                continue
            folder = path.endswith('/')
            path = path.rstrip('/')
            if early and (path + '/').startswith(early):
                path = path[len(early):]
            (listed if folder else paths).add(path)
        elif line.startswith('>'):
            written.add(line[1:])
        elif line.startswith('~'):
            why.append('pointed a process the trace does not follow at the run folder (%s)' % (line[1:] or '.'))
        elif line.startswith('$'):
            exe, _, flags = line[1:].partition('\t')
            if 'untraced' in flags.split(','):
                why.append('started a Python process without the trace (%s)' % exe)
    if why:
        record.update(complete=False, why=sorted(set(why))[:5])
        return record
    own = set(outputs)
    record.update(paths=sorted(paths - own), listed=sorted(listed), written=sorted(written - own))
    return record


def run_reads_of(record):
    """(paths, listed) of what the stage of RECORD (its output record where it last ran) took of the run folder
    (run_reads_record), its own outputs counted with the paths; or a string saying why its record names none."""
    if not isinstance(record, dict):
        return 'it has no record'
    reads = record.get('run_reads')
    if not isinstance(reads, dict) or reads.get('schema') != RUN_READS_SCHEMA:
        return 'its record names no run-folder reads (recorded before they were traced)'
    if not reads.get('complete'):
        return 'its record of run-folder reads is incomplete: ' + '; '.join(reads.get('why') or ['no reason given'])
    paths = set(reads.get('paths') or ()) | set(reads.get('written') or ())
    for field in ('files', 'links'):
        paths.update(record.get(field) or {})
    paths.update(record.get('deleted') or ())
    return paths, set(reads.get('listed') or ())


def read_by(reads, path):
    """True when READS (run_reads_of) touch the run-relative PATH: read, written or made, its folder listed, or a
    folder above it opened (listed through its descriptor)."""
    paths, listed = reads
    if path in paths:
        return True
    parts = path.split('/')
    folders = ['/'.join(parts[:at]) for at in range(len(parts))]    # '' (the run folder), then each folder above PATH
    return folders[-1] in listed or any(folder in paths for folder in folders)


class Recorder:
    """Snapshots before and diffs after each stage; writes profile/manifests/STAGE.json."""

    def __init__(self, run, steps, metadata):
        self.run = Path(run)
        self.folder = self.run / 'profile' / 'manifests'
        self.folder.mkdir(parents=True, exist_ok=True)
        self.cache = metadata.get('stage_cache') or {}
        self.original = {name: (self.cache.get('reused', {}).get(name) or {}).get('original_command') or command
                         for name, command in steps}
        self.roots = {name: output_roots(command, self.run) for name, command in self.original.items()}
        self.all_roots = {root.split('/')[0] for roots in self.roots.values() for root in roots}
        self.state = {}
        self.manifests = {}
        self.writes = {}  # stage -> run-relative paths its Python processes wrote (read trace '>' lines), or None
        self.native = {}  # stage -> run folders its untraced processes were pointed at (read trace '~' lines), or None
        self.start = time.monotonic()
        plan = PLANS.pop(str(self.run), None)
        if plan is not None:
            (self.run / 'profile' / PLAN_NAME).write_text(json.dumps(plan) + '\n')
        details = DETAILS.pop(str(self.run), None)
        if details is not None:
            (self.run / 'profile' / 'fingerprints.json').write_text(json.dumps(details, indent=1, sort_keys=True) + '\n')
        self.closures = CLOSURES.pop(str(self.run), None) or {}
        # The storage pool folders whose objects a reused stage's files are hard links to (Recorder.unshared)
        self.pools = list(storage_pool_roots(self.run, metadata))
        for row in (plan or {}).values():
            if isinstance(row, dict) and row.get('pool') and Path(str(row['pool'])) not in self.pools:
                self.pools.append(Path(str(row['pool'])))
        self.index = None     # the checkout's SourceIndex for the used records (prepare's, when it made one)
        # The prerendered store (tools/prerendered.py): passed stages are captured as they finish
        # and become store entries only when the whole build passed.
        self.store = None
        if (self.cache.get('prerendered') or {}).get('dir'):
            try:
                import prerendered
                self.store = prerendered.Writer(self.run, metadata, self.cache['prerendered'])
            except Exception as exc:  # noqa: BLE001 - the store is optional; the build goes on without it
                print(f'[warning] Prerendered store disabled: {exc}', flush=True)
        self.traced = False
        if self.closures:
            (self.run / 'profile' / 'closures.json').write_text(json.dumps(self.closures, sort_keys=True) + '\n')
            try:
                self.traced = write_trace_hook(self.run, self.closures['root'],
                                               [str(path) for path in storage_pool_roots(self.run, metadata)])
            except OSError as exc:
                print(f'[warning] Stage read trace disabled: {exc}', flush=True)

    def before(self, name, command):
        roots = self.roots.get(name) or output_roots(command, self.run)
        files, directories = snapshot(self.run, roots)
        inputs = input_files(self.original.get(name, command), self.run)
        self.state[name] = {'roots': roots, 'files': files, 'directories': directories,
                            'inputs': hash_files(self.run, inputs),
                            'top': set(os.listdir(self.run)) if self.run.is_dir() else set(),
                            'window': [round(time.monotonic() - self.start, 3), None]}

    def check_trace(self, name, reads):
        """Reasons the stage's reads were not covered by its fingerprint (and the read summary)."""
        if not self.traced or reads is None or name in NON_REUSABLE or name not in self.closures.get('stages', {}):
            return [], None
        try:
            lines = Path(reads).read_text(encoding='utf-8', errors='surrogateescape').splitlines()
        except OSError:
            return [], {'traced': False}
        root = Path(self.closures['root'])
        try:
            run_inside = self.run.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            run_inside = None
        pool_problems, pool_summary = pool_read_problems(lines)
        # '=' a file a cache that gave the stage a result keys whole: used like a read (pass_cache.covered_lines name
        # only what the stage key counts for the code it hands to that cache, BUILD-STAGE-READS-UNFINGERPRINTED-48)
        misses, uncovered, outside = check_reads([line[1:] if line.startswith('=') else line for line in lines
                                                  if line.startswith('=') or not line.startswith(TRACE_MARKS)],
                                                 self.closures['stages'][name], set(self.closures['files']),
                                                 root, run_inside)
        if (self.cache.get('reused') or {}).get(name):
            # A reused stage ran only the reuse step (`build_cache.py apply`), which loads the storage pool
            # from the checkout to link verified files; that is no input of the stage's outputs
            # (BUILD-POOL-APPLY-READ-MISS-35: every reused stage of a pool-mode build was marked not reusable).
            misses = [path for path in misses if not apply_module(path)]
            lines = [line for line in lines if not (line.startswith('@') and apply_module(line[1:].partition('\t')[0]))]
        calls = None
        if name in self.closures.get('units', {}):
            calls = check_calls(lines, self.closures['units'][name], self.closures.get('module_units', {}), run_inside)
        summary = {'traced': True, 'lines': len(lines), 'misses': misses[:50], 'uncovered': uncovered[:50],
                   'outside': outside[:50]}
        if pool_summary:
            summary['pool_reads'] = pool_summary
        if calls is not None:
            summary['calls'] = sum(line.startswith('@') for line in lines)
            summary['call_misses'] = calls[:50]
        reasons = []
        if misses:
            reasons.append(f'read {len(misses)} repository files its fingerprint left out (first: {misses[0]})')
        if calls:
            reasons.append(f'ran {len(calls)} repository functions its fingerprint left out (first: {calls[0]})')
        if uncovered:
            reasons.append(f'read {len(uncovered)} repository files no fingerprint covers (first: {uncovered[0]})')
        if outside:
            reasons.append(f'ran {len(outside)} Python files from outside the checkout (first: {outside[0]})')
        if pool_problems:
            reasons.append(f'read {len(pool_problems)} storage pool files outside its keyed lookups, which no '
                           f'fingerprint covers (first: {pool_problems[0]})')
        if reasons:
            print(f'[warning] {name}: its outputs will not be reused: ' + '; '.join(reasons) +
                  '. The fingerprint missed an input: register a bug (docs/BUILD_PROFILE.md, read trace).', flush=True)
        return reasons, summary

    def used(self, name, reads):
        """What the stage used (used_record), for a stage that really ran with the trace; else None."""
        if not self.traced or reads is None or name in NON_REUSABLE or name not in self.closures.get('stages', {}):
            return None
        reused = bool((self.cache.get('reused') or {}).get(name))
        if reused and not (self.run / 'profile' / 'reuse-fallback' / f'{name}.txt').is_file():
            return None       # it only copied its old outputs: its record is the one where it ran (manifests-ran)
        try:
            lines = Path(reads).read_text(encoding='utf-8', errors='surrogateescape').splitlines()
        except OSError:
            return None
        root = Path(self.closures['root'])
        try:
            run_inside = self.run.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            run_inside = None
        try:
            if self.index is None:
                self.index = INDEXES.pop(str(self.run), None) or SourceIndex(
                    root, scope=self.closures.get('scope') or DEFAULT_SCOPE, top_format=STAGE_TOP_FORMAT)
            return used_record(lines, self.index, run_inside, reused=reused)
        except Exception as exc:  # noqa: BLE001 - only an optimisation: without it the key is compared whole
            return {'schema': USED_SCHEMA, 'complete': False, 'why': ['record failed: %s' % exc]}

    def run_reads(self, name, reads, outputs):
        """What the stage took of the run folder (run_reads_record), for a stage that really ran with the trace; else
        None (its record is then compared whole, and a reused stage's is the one where it ran: manifests-ran)."""
        if not self.traced or reads is None:
            return None
        reused = bool((self.cache.get('reused') or {}).get(name))
        if reused and not (self.run / 'profile' / 'reuse-fallback' / f'{name}.txt').is_file():
            return None
        try:
            lines = Path(reads).read_text(encoding='utf-8', errors='surrogateescape').splitlines()
        except OSError:
            return None
        record = run_reads_record(lines, name, outputs)
        if record['complete'] and os.path.realpath(self.run) != os.path.abspath(self.run):
            # the hook lists the run folder by its resolved path; a stage given the linked one opens no such path
            record = {'schema': RUN_READS_SCHEMA, 'complete': False,
                      'why': ['the run folder is reached through a symbolic link']}
        return record

    def diagnostic_reads(self, reads):
        """Run-folder diagnostics (logs, timing reports) the stage's Python processes read ('<' lines)."""
        if not self.traced or reads is None:
            return []
        try:
            lines = Path(reads).read_text(encoding='utf-8', errors='surrogateescape').splitlines()
        except OSError:
            return []
        return sorted({line[1:] for line in lines if line.startswith('<')})

    def traced_writes(self, reads):
        """Run-relative paths the stage's Python processes opened for writing, renamed to, linked or removed
        ('>' lines of its read trace), or None when the stage was not traced."""
        if not self.traced or reads is None:
            return None
        try:
            lines = Path(reads).read_text(encoding='utf-8', errors='surrogateescape').splitlines()
        except OSError:
            return None
        return {line[1:] for line in lines if line.startswith('>')}

    def traced_native_folders(self, reads):
        """Run-relative folders the stage pointed a process the trace does not follow at ('~' lines: a compiler's
        working folder, the run paths on its command line; '' = the whole run folder), or None when the stage was
        not traced. Such a process may have written anything under them."""
        if not self.traced or reads is None:
            return None
        try:
            lines = Path(reads).read_text(encoding='utf-8', errors='surrogateescape').splitlines()
        except OSError:
            return None
        return {line[1:].strip('/') for line in lines if line.startswith('~')}

    def unshared(self, before, files, regular, hashes):
        """Paths of REGULAR (changed files) that the stage only made private and writable: before it ran the path was
        a read-only hard link to the storage pool object named by the SHA-256 the file has now (same inode, same
        size), and its mode differs at most in the write bits. A scene stage that edits its inherited tree in place
        does that to every file a reused earlier stage left there (mwad.paths.unshare_tree); recorded as its outputs,
        they made its record list the whole tree, and the next build, whose earlier stages ran and left writable
        files, found its outputs different and refused every stage after it (BUILD-REUSE-OUTPUTS-DIFFER-48: door
        audio in the v0.0.48-dev2 try 4 record held 2,124 files of intro-scene, in try 5 it wrote 18)."""
        found = set()
        if not self.pools:
            return found
        for path in regular:
            old, now, digest = before.get(path), files.get(path), hashes.get(path)
            if old is None or now is None or not digest or old[4] is not None or old[0] != now[0]:
                continue
            old_mode, new_mode = stat_module.S_IMODE(old[3]), stat_module.S_IMODE(now[3])
            if old_mode & 0o222 or (old_mode & ~0o222) != (new_mode & ~0o222):
                continue
            for pool in self.pools:
                try:
                    if os.stat(Path(pool) / 'objects' / digest[:2] / digest).st_ino == old[2]:
                        found.add(path)
                        break
                except OSError:
                    continue
        return found

    def after(self, name, entry, reads=None):
        state = self.state.pop(name, None)
        if state is None:
            return None
        self.writes[name] = self.traced_writes(reads)
        self.native[name] = self.traced_native_folders(reads)
        state['window'][1] = round(time.monotonic() - self.start, 3)
        files, directories = snapshot(self.run, state['roots'])
        # another stage's reuse temporaries under this stage's roots are neither its outputs nor its deletions
        # (BUILD-REUSE-TMP-RECORDED-DELETED-48)
        files = {path: info for path, info in files.items() if not reuse_temporary(path)}
        before = {path: info for path, info in state['files'].items() if not reuse_temporary(path)}
        changed = sorted(path for path, info in files.items() if before.get(path) is None or before[path][:4] != info[:4]
                         or before[path][4] != info[4])
        regular = [path for path in changed if files[path][4] is None]
        hashes = hash_files(self.run, regular)
        # Files an in-place stage only made private and writable (mwad.paths.unshare_tree: the same bytes, a new
        # inode, the write bit added) are not its outputs (BUILD-REUSE-OUTPUTS-DIFFER-48)
        unshared = self.unshared(before, files, regular, hashes)
        if unshared:
            regular = [path for path in regular if path not in unshared]
            changed = [path for path in changed if path not in unshared]
        reasons, trace = self.check_trace(name, reads)
        used = self.used(name, reads)
        # A reused stage copies into the run folder through NAME + TEMPORARY_SUFFIX while other stages run; that
        # temporary of a declared root is not this stage's output (BUILD-REUSE-TMP-UNDECLARED-33).
        undeclared = sorted(entry for entry in set(os.listdir(self.run)) - state['top'] - RUN_PRIVATE - self.all_roots
                            if not (entry.endswith(TEMPORARY_SUFFIX)
                                    and entry[:-len(TEMPORARY_SUFFIX)] in self.all_roots))
        if undeclared:
            reasons.append('created run-folder entries outside every declared stage path: ' + ', '.join(undeclared[:5]))
        # Diagnostics are not compared between runs (same_outputs), so a stage that reads another stage's could take
        # in a difference the reuse planner does not see (BUILD-OUTPUTS-NOT-REPRODUCIBLE-33). Its own, written in
        # this run, it may read back.
        foreign = [path for path in self.diagnostic_reads(reads)
                   if not (path in (self.writes.get(name) or ()) or (path in changed and path in files))]
        if foreign:
            # Such a read is a declared input from here on: its SHA-256 joins the record's inputs, and the
            # reuse step reuses the stage only when the file has those exact bytes again (apply_stage: "its
            # input ... differs"). Unreadable: not reusable, as before (BUILD-DIAGNOSTIC-INPUT-REFUSED-36).
            try:
                state['inputs'] = {**state['inputs'], **hash_files(self.run, foreign)}
            except OSError:
                reasons.append('read build diagnostics written by other stages, which are not stage inputs: '
                               + ', '.join(foreign[:3]))
        held = entry.get('early_held') if isinstance(entry, dict) else None
        if held:
            # an early start (build_parallel.EARLY_READS): not reusable until the scheduler confirms the files it
            # started on (release); a build that stops before that leaves it not reusable
            reasons.append(EARLY_HELD_REASON + ', '.join(held))
        manifest = {'schema': MANIFEST_SCHEMA, 'stage': name, 'status': 'complete',
                    'fingerprint': (self.cache.get('fingerprints') or {}).get(name),
                    'roots': state['roots'], 'window': state['window'], 'inputs': state['inputs'],
                    'files': {path: {'size': files[path][0], 'sha256': hashes[path],
                                     'mode': stat_module.S_IMODE(files[path][3])} for path in regular},
                    'links': {path: files[path][4] for path in changed if files[path][4] is not None},
                    'directories': sorted(directories - state['directories']),
                    'deleted': sorted(set(before) - set(files)),
                    'deleted_directories': sorted(state['directories'] - directories),
                    'reusable': not reasons, 'reasons': reasons, 'reads': trace}
        if used is not None:
            manifest['used'] = used
        run_reads = self.run_reads(name, reads, [*manifest['files'], *manifest['links'], *manifest['deleted']])
        if run_reads is not None:
            manifest['run_reads'] = run_reads
        if unshared:
            manifest['unshared'] = len(unshared)
        manifest['counts'] = {'files': len(regular), 'bytes': sum(files[path][0] for path in regular)}
        # Units -> segments -> stage hash (tools/unit_tree.py): compared in one step, drilled into on a mismatch.
        from unit_tree import of_manifest
        manifest['tree'] = of_manifest(manifest)
        # Who, when and from which version (tools/cache_provenance.py, CACHE-NO-PROVENANCE-36): never compared.
        import cache_provenance
        cache_provenance.attach_stage(manifest, self.run)
        self.manifests[name] = manifest
        # Settled at once with every stage that has finished and ran beside it (the attribution close() does at the
        # build's end, BUILD-REUSE-ATTRIBUTION-33): a later stage's reuse step in this run reads this record from disk
        # (apply_stage: same_outputs, output_delta) and must find only what the stage wrote, as the build keeps it
        # (CHIM-ROOM-BATCHES-CACHED-EXTRA-FILES-76: the v0.0.76 final's chim-room-batches record still held the 1,506
        # files eight reused stages linked into intro-scene beside it, so chim-interiors was refused as "1506 added").
        # A pair no trace can settle is left to close(), which judges it as before.
        self.settle_finished(name)
        self._write(name, manifest)
        self._keep_ran(name)
        if self.store is not None:
            try:
                self.store.capture(name, manifest)
            except Exception as exc:  # noqa: BLE001
                print(f'[warning] {name}: not captured for the prerendered store: {exc}', flush=True)
        return manifest

    def release(self, name):
        """NAME's held record (EARLY_HELD_REASON) once the scheduler has confirmed the files it started on: the reason
        dropped, reusable again when nothing else holds it, written, and captured for the prerendered store."""
        manifest = self.manifests.get(name)
        if not manifest:
            return None
        reasons = [reason for reason in manifest['reasons'] if not str(reason).startswith(EARLY_HELD_REASON)]
        if reasons == manifest['reasons']:
            return manifest
        manifest.update(reasons=reasons, reusable=not reasons)
        self._write(name, manifest)
        if self.store is not None:
            self.store.skipped.pop(name, None)
            try:
                self.store.capture(name, manifest)
            except Exception as exc:  # noqa: BLE001
                print(f'[warning] {name}: not captured for the prerendered store: {exc}', flush=True)
        return manifest

    def forget(self, name, folder):
        """NAME's held record when the stage runs again (its early files differed): moved to FOLDER as manifest.json and
        left out of this run's records."""
        self.manifests.pop(name, None)
        self.writes.pop(name, None)
        self.native.pop(name, None)
        path = self.folder / f'{name}.json'
        if path.is_file():
            os.replace(path, Path(folder) / 'manifest.json')

    def _keep_ran(self, name):
        """A reused stage: keep its original output record in this run (RAN_FOLDER), so early cutoff and the
        reuse audit can compare with it after the run it came from is retired (BUILD-REUSE-RECORD-RETIRED-36)."""
        reused = (self.cache.get('reused') or {}).get(name)
        if not reused or (self.run / 'profile' / 'reuse-fallback' / f'{name}.txt').is_file():
            return
        source = str(reused.get('from') or '')
        original = ran_manifest(source, name) if source and not source.startswith('prerendered ') else None
        if not original:
            return
        folder = self.run / 'profile' / RAN_FOLDER
        folder.mkdir(parents=True, exist_ok=True)
        temporary = folder / f'{name}.tmp'
        temporary.write_text(json.dumps(original, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
        temporary.replace(folder / f'{name}.json')

    def _write(self, name, manifest):
        temporary = self.folder / f'{name}.tmp'
        temporary.write_text(json.dumps(manifest, separators=(',', ':')) + '\n')
        temporary.replace(self.folder / f'{name}.json')

    def _overlapped(self, first, second):
        """True when the recorded runs of FIRST and SECOND overlapped in time (their windows)."""
        a, b = self.manifests[first]['window'], self.manifests[second]['window']
        return a[0] < b[1] and b[0] < a[1]

    def _settle(self, first, second, touched):
        """Attribute the paths FIRST and SECOND both saw change to the one that wrote them; False when they share
        paths no trace can give to either. TOUCHED: {stage: the paths its record holds}, filled here as needed and
        kept current."""
        for name in (first, second):
            if name not in touched:
                record = self.manifests[name]
                touched[name] = set(record['files']) | set(record['links']) | set(record['deleted'])
        shared = sorted(touched[first] & touched[second])
        if not shared:
            return True
        native = getattr(self, 'native', {})
        writer = attribute(shared, self.writes.get(first), self.writes.get(second),
                           native.get(first), native.get(second))
        if writer is None:
            return False
        # Both saw the files change, but only one stage wrote them (its trace): they are its
        # outputs, not the other's (BUILD-REUSE-ATTRIBUTION-33).
        observer = second if writer == 0 else first
        manifest = self.manifests[observer]
        for field in ('files', 'links'):
            manifest[field] = {path: value for path, value in manifest[field].items() if path not in shared}
        manifest['deleted'] = [path for path in manifest['deleted'] if path not in shared]
        owner = self.manifests[first if writer == 0 else second]
        foreign = foreign_directories(manifest['directories'], [*manifest['files'], *manifest['links']],
                                      [*owner['files'], *owner['links']], owner['directories'])
        manifest['directories'] = [path for path in manifest['directories'] if path not in foreign]
        manifest['counts'] = {'files': len(manifest['files']),
                              'bytes': sum(row['size'] for row in manifest['files'].values())}
        from unit_tree import of_manifest
        manifest['tree'] = of_manifest(manifest)
        manifest.setdefault('attributed', []).append(
            {'stage': first if writer == 0 else second, 'paths': len(shared), 'first': shared[0]})
        touched[observer] -= set(shared)
        self._write(observer, manifest)
        return True

    def settle_finished(self, name):
        """NAME's record settled with every finished stage whose run overlapped it (_settle, in name order of each
        pair, as close() takes them); the pairs no trace can settle are left to close()."""
        touched = {}
        for other in sorted(self.manifests):
            if other != name and self._overlapped(name, other):
                self._settle(*sorted((name, other)), touched)

    def close(self, receipt):
        """Stages that ran at the same time and touched the same path are never reused."""
        names = sorted(self.manifests)
        touched = {}

        def settle(first, second):
            return self._settle(first, second, touched)

        # Every pair that can be attributed is settled first, and only then are the rest judged
        # (BUILD-SHARED-WRITES-UNATTRIBUTED-52, v0.0.63-dev1): chim-town-seyda and chim-town-vivec_city both saw
        # the files world-terrain and world-ui wrote beside them; judged in name order, the two towns were
        # compared before the world stages had taken their files back, neither town had written them, and both
        # towns were refused. A path a third stage wrote is that stage's, never a reason to refuse two others.
        pending = []
        for i, first in enumerate(names):
            for second in names[i + 1:]:
                if self._overlapped(first, second) and not settle(first, second):
                    pending.append((first, second))
        for first, second in pending:
            if settle(first, second):
                continue
            shared = sorted(touched[first] & touched[second])
            if shared:
                    for name, other in ((first, second), (second, first)):
                        manifest = self.manifests[name]
                        manifest['reusable'] = False
                        manifest['reasons'].append(f'changed {shared[0]} (and {len(shared) - 1} more) while {other} ran; '
                                                   'outputs cannot be attributed')
                        self._write(name, manifest)
        index = {name: {'fingerprint': m['fingerprint'], 'reusable': m['reusable'], 'reasons': m['reasons'],
                        'window': m['window'], 'files': m['counts']['files'], 'bytes': m['counts']['bytes']}
                 for name, m in self.manifests.items()}
        (self.folder / 'index.json').write_text(json.dumps(index, indent=1, sort_keys=True) + '\n')
        # Files two stages wrote (BUILD-STAGE-WRITES-OTHERS-OUTPUT-63): recorded with the run; one the catalogue
        # (config/shared-writes.json) does not list is printed, and the gate's catalogue test keeps the list closed.
        try:
            found = shared_writes({name: paths for name, paths in self.writes.items() if paths})
            new = new_shared_writes(found, load_shared_writes_catalogue())
            (self.folder / 'shared-writes.json').write_text(
                json.dumps({'found': found, 'new': new}, indent=1, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
            for path, stages in new.items():
                print(f'[shared-writes] NEW: {path} written by {", ".join(stages)} '
                      '(BUILD-STAGE-WRITES-OTHERS-OUTPUT-63)', flush=True)
        except Exception as exc:  # noqa: BLE001
            print(f'[warning] shared writes not recorded: {exc}', flush=True)
        if self.store is not None:
            try:
                self.store.finish(receipt, self.manifests)
            except Exception as exc:  # noqa: BLE001
                print(f'[warning] Prerendered store not updated: {exc}', flush=True)


# --------------------------------------------------------------------------
# Reuse planning (in the builder, before the stages start)

PLANS = {}    # run -> per-stage file plan, written into the run by Recorder
CLOSURES = {}  # run -> {stage: repository files its fingerprint covers}, checked against the stage's trace
INDEXES = {}   # run -> the SourceIndex its fingerprints were made with (Recorder.used)
DETAILS = {}  # run -> fingerprint components, written into the run by Recorder


def attribute(shared, first_writes, second_writes, first_native=(), second_native=()):
    """Which of two stages that ran at the same time and both saw SHARED change wrote them: 0 (the first), 1
    (the second), or None when unknown. Known only when both were traced, one may have written every shared path
    and the other none of them. A stage may have written a path its Python processes wrote ('>' lines) or one
    under a run folder it pointed an untraced process at ('~' lines, FIRST_NATIVE / SECOND_NATIVE: a compiler
    writes beside the map it is given). A process started with no run folder named writes nothing in the run.
    Before the '~' lines (BUILD-REUSE-INTRO-CENSUS-REPLACED-48), a compiler's .prt and logs made a room stage
    unattributable whenever another stage that names the same scene folder ran beside it, and both were refused."""
    if not shared or first_writes is None or second_writes is None:
        return None
    shared = set(shared)
    first_native = None if first_native is None else tuple(first_native)
    second_native = None if second_native is None else tuple(second_native)

    def may_have_written(path, writes, native):
        if path in writes:
            return True
        if native is None:
            return True   # not known: anything
        return any(folder == '' or path.startswith(folder + '/') for folder in native)

    first = {path for path in shared if may_have_written(path, first_writes, first_native)}
    second = {path for path in shared if may_have_written(path, second_writes, second_native)}
    if first == shared and not second:
        return 0
    if second == shared and not first:
        return 1
    return None


SHARED_WRITES_CATALOGUE = 'config/shared-writes.json'


def shared_writes(writes):
    """{run path: sorted stages} of every path two or more stages wrote (their traces' '>' lines; WRITES:
    {stage: set of paths or None when untraced}). BUILD-STAGE-WRITES-OTHERS-OUTPUT-63: no stage may write a
    file another stage writes; the known ones are listed in config/shared-writes.json until each has one owner."""
    found = {}
    for stage, paths in writes.items():
        for path in paths or ():
            found.setdefault(path, set()).add(stage)
    return {path: sorted(stages) for path, stages in sorted(found.items()) if len(stages) > 1}


def load_shared_writes_catalogue(root=None):
    """{path: stages} of the shared writes known and listed (config/shared-writes.json), {} when absent."""
    path = Path(root or Path(__file__).resolve().parents[1]) / SHARED_WRITES_CATALOGUE
    try:
        return {row['path']: sorted(row['stages']) for row in json.loads(path.read_text(encoding='utf-8'))['paths']}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def new_shared_writes(found, known):
    """The FOUND shared writes (shared_writes) the catalogue KNOWN does not list, or lists with fewer stages."""
    return {path: stages for path, stages in found.items() if not set(stages) <= set(known.get(path, ()))}


def run_shared_writes(run):
    """shared_writes of a finished run, from the stage traces it kept (profile/reads/NN-stage.txt)."""
    folder = Path(run) / 'profile' / 'reads'
    writes = {}
    for trace in sorted(folder.glob('*.txt')) if folder.is_dir() else ():
        stage = trace.stem.split('-', 1)[1] if '-' in trace.stem and trace.stem.split('-', 1)[0].isdigit() else trace.stem
        lines = trace.read_text(encoding='utf-8', errors='surrogateescape').splitlines()
        writes.setdefault(stage, set()).update(line[1:] for line in lines if line.startswith('>'))
    return shared_writes(writes)


def holding_folders(paths):
    """Every folder that holds one of PATHS (relative, '/'-separated), at any depth."""
    folders = set()
    for path in paths:
        parts = path.split('/')
        for end in range(1, len(parts)):
            folders.add('/'.join(parts[:end]))
    return folders


def foreign_directories(directories, own_paths, other_paths, other_directories=()):
    """The DIRECTORIES a stage recorded that hold none of its own files or links (OWN_PATHS) and that another stage
    filled (hold one of OTHER_PATHS) or made (OTHER_DIRECTORIES): seen appearing while that stage ran beside it,
    never its outputs. Its reuse would make them empty before the other stage runs (BUILD-REUSE-FOREIGN-DIRS-52:
    chim-room-batches, run beside the area stage, recorded intro-scene/area-work/<room>/...; reusing it made the
    167 empty folders and the area stage's room build stopped on the folder it creates)."""
    own = holding_folders(own_paths)
    other = holding_folders(other_paths) | set(other_directories)
    return {path for path in directories if path not in own and path in other}


def load_manifest(run, name):
    return read_manifest(Path(run) / 'profile' / 'manifests' / f'{name}.json')


# A reused stage's record of what it wrote when it last really ran, copied into the run that reused it, so the
# run stays a complete reuse source after the run it came from is retired (BUILD-REUSE-RECORD-RETIRED-36).
RAN_FOLDER = 'manifests-ran'


def read_manifest(path):
    path = Path(path)
    if not path.is_file():
        return None
    try:
        manifest = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    if manifest.get('schema') != MANIFEST_SCHEMA:
        return None
    return resettle(requalify(manifest), path.parent)


UNATTRIBUTED_REASON = re.compile(r'changed .+ while (?P<other>[A-Za-z0-9_.-]+) ran; outputs cannot be attributed$')


def touched_paths(manifest):
    return set(manifest.get('files') or ()) | set(manifest.get('links') or ()) | set(manifest.get('deleted') or ())


def resettle(manifest, folder):
    """A record refused only because a stage beside it saw the same files change (UNATTRIBUTED_REASON), made before
    Recorder.close settled every attributable pair first (BUILD-SHARED-WRITES-UNATTRIBUTED-52, v0.0.63-dev1): when
    the two records, as written, no longer share a single path (a third stage's trace took them back), the reason
    is gone and the record is reusable. Any other reason, or a missing or still overlapping other record, keeps it
    refused; the fingerprint and same-output checks apply as usual."""
    if manifest.get('reusable') or not manifest.get('reasons'):
        return manifest
    others = []
    for reason in manifest['reasons']:
        match = UNATTRIBUTED_REASON.match(reason)
        if not match:
            return manifest
        others.append(match.group('other'))
    own = touched_paths(manifest)
    for other in others:
        path = Path(folder) / f'{other}.json'
        try:
            record = json.loads(path.read_text()) if path.is_file() else None
        except (OSError, ValueError):
            record = None
        if not record or record.get('schema') != MANIFEST_SCHEMA or own & touched_paths(record):
            return manifest
    return dict(manifest, reusable=True, reasons=[],
                resettled='refused only for files a third stage wrote beside it (BUILD-SHARED-WRITES-UNATTRIBUTED-52)')


UNDECLARED_REASON = 'created run-folder entries outside every declared stage path: '
UNDECLARED_SHOWN = 5        # Recorder.after names at most this many entries in the reason
SCRATCH_ONLY_REASON = UNDECLARED_REASON + 'scratch'


def run_private_only(reasons):
    """The run-private entries (RUN_PRIVATE) REASONS names, when its ONLY reason is undeclared run-folder entries and
    every entry it names is run-private now; None otherwise (another reason, another entry, or a list cut at
    UNDECLARED_SHOWN that may have held more)."""
    if len(reasons or ()) != 1 or not str(reasons[0]).startswith(UNDECLARED_REASON):
        return None
    entries = str(reasons[0])[len(UNDECLARED_REASON):].split(', ')
    if len(entries) >= UNDECLARED_SHOWN or not all(entry in RUN_PRIVATE for entry in entries):
        return None
    return entries


def requalify(manifest):
    """A manifest recorded before an entry became run-private whose ONLY reason not to be reused was such entries is
    reusable: the builder's scratch folder (BUILD-REUSE-SCRATCH-UNDECLARED-33), the outer-hull verdicts and the
    progress display's files (BUILD-PLAYER-VIEW-OUTER-HULL-UNDECLARED-72). Its files, hashes and fingerprint are
    recorded as for any other stage (the snapshot covers only the stage's declared paths, never these entries), and
    those entries never held a stage's outputs. The fingerprint and same-output checks apply as usual. Any other
    reason, alone or with this one, still refuses reuse."""
    if manifest.get('reusable'):
        return manifest
    entries = run_private_only(manifest.get('reasons'))
    if entries == ['scratch']:
        manifest = dict(manifest, reusable=True, reasons=[],
                        requalified='recorded non-reusable only for the scratch folder (BUILD-REUSE-SCRATCH-UNDECLARED-33)')
    elif entries:
        manifest = dict(manifest, reusable=True, reasons=[],
                        requalified='recorded non-reusable only for run-private entries (%s) the builder wrote beside '
                                    'it (BUILD-PLAYER-VIEW-OUTER-HULL-UNDECLARED-72)' % ', '.join(entries))
    return manifest


# The SHA-256 check of every file a build takes from an earlier run (plan_reuse) on every core the build may use
# (BUILD-CHECK-ONE-CORE-66): 116,024 files, 14.6 GiB for a v0.0.66 snapshot, read and hashed on at most 8 threads
# (min(8, os.cpu_count())), so the 24-core build hashed on 8. hashlib lets go of the interpreter lock while it hashes,
# so the threads run side by side; each file's digest is the same on any number of threads. The work waits on the
# disk as much as on the cores (the same check took 93 s on 4 cores and 73 s on 24, 2026-11-16), so a container with
# fewer cores keeps the 8 threads it had (more reads in flight). AMIWIND_VERIFY_THREADS=N: N threads.
VERIFY_THREADS_ENV = 'AMIWIND_VERIFY_THREADS'
VERIFY_THREADS_MIN = 8    # the method before: the floor, never fewer
VERIFY_THREADS_MAX = 32


def verify_threads():
    """Threads for plan_reuse's SHA-256 check: AMIWIND_VERIFY_THREADS when set, else the cores this process may use
    (its CPU affinity capped by a cgroup CPU quota, docker --cpus), at least VERIFY_THREADS_MIN and at most
    VERIFY_THREADS_MAX."""
    value = os.environ.get(VERIFY_THREADS_ENV, '').strip()
    if value:
        try:
            return max(1, int(value))
        except ValueError:
            pass
    from fingerprint_prefetch import usable_cores
    return max(VERIFY_THREADS_MIN, min(VERIFY_THREADS_MAX, usable_cores()))


def map_was_made(run):
    """The auxiliary map stage also exits successfully after a failed conversion."""
    try:
        status = json.loads((Path(run) / 'game-map' / 'game-map-status.json').read_text(encoding='utf-8'))
        return isinstance(status, dict) and status.get('state') == 'made'
    except (OSError, ValueError):
        return False


def plan_reuse(steps, fingerprints, dependencies, components, problems, old_run, forced=(), index=None,
               narrowed=None, skip_verify=(), for_combine=False, proven=None):
    """({stage: plan}, {stage: reason not reused}) against a completed earlier run. INDEX (this checkout's
    SourceIndex): a stage whose key differs only in its sources is reused when what it used is unchanged
    (narrowed_unchanged); NARROWED (a dict) gets {stage: the changed key files it never used}. A stage whose sources
    differ only by edits PROVEN_EQUAL_SOURCES lists for it is reused too; PROVEN (a dict) gets {stage: those files}
    (BUILD-STAGE-KEY-EQUAL-EDITS-66). SKIP_VERIFY: stages a
    newer run already delivers (--reuse-all-available): their files are not hashed here and their plans are marked
    'unverified' (never applied); they still count as reused for the stages around them."""
    old_run = Path(old_run)
    state_path = old_run / 'build-state.json'
    if not state_path.is_file():
        raise ValueError(f'--reuse-from {old_run}: no build-state.json')
    state = json.loads(state_path.read_text())
    old_cache = state.get('stage_cache') or {}
    old_fingerprints = old_cache.get('fingerprints') or {}
    old_status = {step['name']: step.get('status') for step in state.get('steps', [])}
    old_schema = old_cache.get('schema') or 'none'
    try:
        old_details = json.loads((old_run / 'profile' / 'fingerprints.json').read_text())
    except (OSError, ValueError):
        old_details = {}
    names = [name for name, _ in steps]
    reasons, manifests, left_out = {}, {}, {}
    # Conditional reuse (BUILD-CACHE-NO-CUTOFF-33): a stage whose own fingerprint parts are unchanged
    # but which depends on a stage that is rebuilt is reused only if, when it starts, every rebuilt
    # stage before it wrote exactly the files it wrote in the old run (apply_stage checks).
    conditional = set()
    for name in names:
        own_same = name in old_details and not [part for part in explain(old_details[name], components[name])
                                                 if not part.startswith('dependency ')]
        if (not own_same and index is not None and name in old_details and name not in NON_REUSABLE
                and name not in forced and old_status.get(name) == 'passed'
                and only_sources_changed(old_details[name], components[name])):
            same, _ = narrowed_unchanged(old_run, name, index, stage_script(dict(steps)[name]))
            if same:
                own_same = True
                if narrowed is not None:
                    old_files = ((old_details[name].get('sources') or {}).get('by_file') or {})
                    new_files = ((components[name].get('sources') or {}).get('by_file') or {})
                    narrowed[name] = sorted(p for p in set(old_files) | set(new_files)
                                            if old_files.get(p) != new_files.get(p))
        if (not own_same and name in old_details and name not in NON_REUSABLE and name not in forced
                and old_status.get(name) == 'passed'):
            # only edits proven to change none of its outputs (PROVEN_EQUAL_SOURCES, BUILD-STAGE-KEY-EQUAL-EDITS-66)
            files = proven_equal_files(name, old_details[name], components[name])
            if files is not None:
                own_same = True
                if proven is not None:
                    proven[name] = files
        if name in NON_REUSABLE:
            reasons[name] = NON_REUSABLE[name]
        elif name in forced:
            # --rebuild-stage: runs again; the stages after it are reused only if it writes the same outputs.
            reasons[name] = FORCED_REASON
        elif problems.get(name):
            reasons[name] = '; '.join(problems[name])
        elif old_schema != CACHE_SCHEMA:
            reasons[name] = (f'{old_run.name} has {old_schema} fingerprints, this builder makes {CACHE_SCHEMA} '
                             '(per-stage sources and environment, no absolute paths): build once without reuse')
        elif old_status.get(name) != 'passed':
            reasons[name] = f'not passed in {old_run.name} ({old_status.get(name) or "absent"})'
        elif name == 'game-map' and not map_was_made(old_run):
            reasons[name] = f'not passed in {old_run.name} (no successful game map recorded)'
        elif old_fingerprints.get(name) != fingerprints[name] and not own_same:
            changed = explain(old_details.get(name, {}), components[name]) if name in old_details else ['fingerprint']
            reasons[name] = 'changed: ' + ', '.join(changed)
        else:
            manifest = load_manifest(old_run, name)
            if manifest is not None:
                # A stage the old run itself reused recorded only what it copied: files a later reused stage
                # replaced there are left out. They are checked below like replaced files of a stage that ran
                # (BUILD-REUSE-REDUCED-RECORD-36).
                # The full record belongs to the same outputs when every file the short record lists is in it
                # with the same SHA-256 (the stage key may differ between the runs: a key-form change with
                # unchanged outputs, BUILD-KEY-FUNCTION-DEFAULTS-TOP-36).
                ran = ran_manifest(old_run, name)
                ran_files, own_files = (ran or {}).get('files') or {}, manifest.get('files') or {}
                if ran is not None and all(path in ran_files and ran_files[path].get('sha256') == info.get('sha256')
                                           for path, info in own_files.items()):
                    left_out[name] = sorted(set(ran_files) - set(own_files))
            if manifest is None:
                reasons[name] = 'no output manifest in the old run'
            elif manifest.get('status') != 'complete' or manifest.get('fingerprint') != old_fingerprints.get(name):
                reasons[name] = 'old output manifest incomplete or for another fingerprint'
            elif not manifest.get('reusable'):
                reasons[name] = 'old outputs not reusable: ' + '; '.join(manifest.get('reasons') or ['unknown'])
            else:
                manifests[name] = manifest
    candidates = set(manifests)
    # Every manifest of the old run, in completion order, decides who wrote each path last.
    old_manifests = {}
    for name in old_fingerprints:
        manifest = manifests.get(name) or load_manifest(old_run, name)
        if manifest:
            old_manifests[name] = manifest
    order = sorted(old_manifests, key=lambda n: (old_manifests[n]['window'][1] or 0, n))
    writers = {}
    for name in order:
        manifest = old_manifests[name]
        for path in (*manifest['files'], *manifest['links'], *manifest['deleted']):
            writers.setdefault(path, []).append(name)
    # Who touched each left-out file where it really ran (the old run's own record of a reused stage lists only
    # what it copied or changed, so it may not show the stage that replaced the file).
    touched = {}
    if any(left_out.values()):
        for other in old_fingerprints:
            record = ran_manifest(old_run, other)
            for path in (*(record or {}).get('files', {}), *(record or {}).get('links', {}),
                         *(record or {}).get('deleted', [])):
                touched.setdefault(path, set()).add(other)
    skips, verified = {}, {}
    while True:
        changed = True
        while changed:
            changed = False
            for name in sorted(candidates):
                # Conditional: a stage before it is rebuilt, or may be (conditional itself). A fingerprint that
                # differs only through its dependencies' keys, with every one of them reused unconditionally,
                # has the old inputs: the key form changed, not the outputs (BUILD-KEY-FUNCTION-DEFAULTS-TOP-36).
                missing = [dep for dep in dependencies.get(name, []) if dep not in candidates or dep in conditional]
                if missing and name not in conditional:
                    # Reused only if the rebuilt stages' outputs come out unchanged (checked when it starts).
                    conditional.add(name)
                    changed = True
                # Files the old run's own reuse of this stage left out (a later stage replaced them there): the
                # stage is whole only if every stage that replaced them is reused unconditionally in this build;
                # otherwise it runs again, never with those files missing (BUILD-REUSE-REDUCED-RECORD-36).
                gone = next((path for path in left_out.get(name, ())
                             if not touched.get(path, set()) - {name}
                             or any(w not in candidates or w in conditional
                                    for w in touched.get(path, set()) - {name})), None)
                if gone is not None:
                    candidates.discard(name)
                    replaced = sorted(touched.get(gone, set()) - {name})
                    reasons[name] = (f'{old_run.name} reused it without {gone} (replaced there by '
                                     f'{", ".join(replaced) or "a stage no longer recorded"}), which this build '
                                     'runs again')
                    changed = True
                    continue
                # A path a later stage replaced is delivered by that stage, if it is reused too;
                # otherwise this stage's version no longer exists in the old run.
                skip = {}
                for path in (*manifests[name]['files'], *manifests[name]['links']):
                    later = writers[path][writers[path].index(name) + 1:]
                    if not later:
                        continue
                    if later[0] in candidates and later[0] in conditional:
                        # A conditional stage may still be rebuilt, and would then need this stage's
                        # version of the path, which the old run no longer has: rebuild it now.
                        candidates.discard(later[0])
                        conditional.discard(later[0])
                        reasons[later[0]] = (f'reuse would depend on rebuilt stages, and {name} (reused) leaves out '
                                             f'its version of {path}')
                        changed = True
                        break
                    if later[0] in candidates:
                        skip[path] = later[0]
                    else:
                        candidates.discard(name)
                        reasons[name] = (f'its output {path} was replaced later in {old_run.name} by {later[0]}, '
                                         'which is rebuilt')
                        changed = True
                        break
                else:
                    skips[name] = skip
        # Verify every file to copy now (SHA-256), so a damaged old run never starts a mixed build.
        pending = sorted({path for name in candidates if name not in skip_verify for path in manifests[name]['files']
                          if path not in skips[name] and path not in verified})
        def check(path):
            try:
                return sha256_file(old_run / path)
            except OSError:
                return None
        processes = hash_processes(len(pending))
        # many files: worker processes, not threads of this process (BUILD-REUSE-VERIFY-UNDER-CORES-72)
        digests = digest_paths([old_run / path for path in pending], processes) if processes else None
        if digests is not None:
            verified.update(zip(pending, (None if isinstance(digest, OSError) else digest for digest in digests)))
        else:
            with ThreadPoolExecutor(max_workers=verify_threads()) as pool:
                verified.update(zip(pending, pool.map(check, pending)))
        damaged = False
        for name in sorted(candidates):
            if name in skip_verify:
                continue
            for path, info in manifests[name]['files'].items():
                if path not in skips[name] and verified.get(path) != info['sha256']:
                    candidates.discard(name)
                    reasons[name] = f'old output {path} changed or missing since {old_run.name} was built'
                    damaged = True
                    break
        if not damaged:
            break
    hazards, hazard_stages = {}, {}
    for name in candidates:
        for path, writer in skips[name].items():
            hazards.setdefault(writer, []).append(path)
            stages = hazard_stages.setdefault(writer, {})
            stages[name] = stages.get(name, 0) + 1
    ancestors = {}

    def lineage(name):
        if name not in ancestors:
            found = set()
            for dep in dependencies.get(name, []):
                found |= {dep} | lineage(dep)
            ancestors[name] = found
        return ancestors[name]

    plans = {}
    claims = {}   # stage -> the folders its old record fills or makes

    def claimed(name, record):
        if name not in claims:
            claims[name] = holding_folders([*record['files'], *record['links']]) | set(record['directories'])
        return claims[name]

    def foreign_of(name, manifest):
        # records made before BUILD-REUSE-FOREIGN-DIRS-52 may list folders another stage of the old run filled
        own = holding_folders([*manifest['files'], *manifest['links']])
        stray = {path for path in manifest['directories'] if path not in own}
        if not stray:
            return set()
        found = set()
        for other, record in old_manifests.items():
            if other != name:
                found |= stray & claimed(other, record)
        return found

    for name in names:
        if name not in candidates:
            continue
        manifest = manifests[name]
        files = {path: info for path, info in manifest['files'].items() if path not in skips[name]}
        foreign = foreign_of(name, manifest)
        plans[name] = {'from': str(old_run), 'fingerprint': fingerprints[name], 'files': files,
                       'links': {path: target for path, target in manifest['links'].items() if path not in skips[name]},
                       'directories': [path for path in manifest['directories'] if path not in foreign],
                       # records made before BUILD-REUSE-TMP-RECORDED-DELETED-48 may list another stage's reuse
                       # temporaries as deleted: never replayed
                       'deleted': [path for path in manifest['deleted'] if not reuse_temporary(path)],
                       'deleted_directories': manifest['deleted_directories'], 'inputs': manifest.get('inputs', {}),
                       'ancestors': sorted(lineage(name)), 'skipped_later_replaced': len(skips[name]),
                       # Stages before it that this build runs: each must write exactly its old files
                       # (checked when this stage starts), or this stage runs too.
                       'conditional': name in conditional,
                       'rebuilt_ancestors': sorted(a for a in lineage(name) if a not in candidates),
                       # Files earlier reused stages left out because this stage replaces them:
                       # if this stage cannot be reused after all, it cannot be rebuilt either.
                       'rebuild_hazard': sorted(hazards.get(name, []))[:20],
                       'rebuild_hazard_count': len(hazards.get(name, [])),
                       # {reused stage: files it left out}: a stage that ran again in this build after all wrote
                       # its own versions, so its share is no hazard any more (BUILD-RESUME-HAZARD-STATIC-35).
                       'rebuild_hazard_stages': dict(sorted(hazard_stages.get(name, {}).items()))}
        if for_combine:
            # for --reuse-all-available's combine: the later stages that deliver the files this one leaves out
            plans[name]['skipped'] = dict(skips[name])
            if name in skip_verify:
                plans[name]['unverified'] = True
    return plans, reasons


def recorded_sources(state):
    """The reuse source's recorded source tree (build-state.json source_sha256), without the folders and
    suffixes no fingerprint covers (tests, prose), so the preflight's source diff lists only candidate inputs."""
    return {path: digest for path, digest in (state.get('source_sha256') or {}).items()
            if not set(path.split('/')[:-1]) & SKIP_DIRECTORIES and not path.endswith(SKIP_SUFFIXES)
            and not path.startswith(SKIP_PREFIXES)}


def run_preflight(steps, reasons, components, old_run, index, reused=()):
    """The reuse preflight (tools/reuse_report.py preflight) of a plan against OLD_RUN."""
    import reuse_report
    old_run = Path(old_run)
    try:
        state = json.loads((old_run / 'build-state.json').read_text())
    except (OSError, ValueError):
        state = {}
    try:
        old_details = json.loads((old_run / 'profile' / 'fingerprints.json').read_text())
    except (OSError, ValueError):
        old_details = {}
    return reuse_report.preflight([name for name, _ in steps], reasons, components, old_details,
                                  recorded_sources(state), index.files, reused)


def predict_preflight(old_run, scope=DEFAULT_SCOPE, root=ROOT):
    """`build.py --reuse-plan OLD_RUN`: the preflight of OLD_RUN's own stages against this checkout (no build)."""
    old_run = Path(old_run)
    # the check asks twice in one process (developer mode's entry check and the resource plan): the same checkout
    # and run give the same answer, so the second is a copy of the first (BUILD-REUSE-CHECK-ONE-CORE-59)
    # only while build.py --check / --plan holds the answer for one process (PREFLIGHT_ONCE), keyed also by the
    # AMIWIND_* environment the stages are keyed in; the files cannot change between the two asks there
    key = (str(old_run.resolve()), scope, str(Path(root).resolve()),
           tuple(sorted((k, v) for k, v in os.environ.items() if k.startswith('AMIWIND_') and k not in IGNORED_ENV)))
    if not PREFLIGHT_ONCE:
        key = None
    if key in _PREFLIGHT_DONE:
        import copy
        return copy.deepcopy(_PREFLIGHT_DONE[key])
    steps, state = old_run_steps(old_run, root)
    index = SourceIndex(root, scope=scope, top_format=STAGE_TOP_FORMAT)
    reasons, components = predict(old_run, scope, root, index=index, details=True)
    # the resource plan of a --resource-plan run reads which stages' sources changed (BUILD-MEMPLAN-CHIM-5-OF-22-68)
    PREDICTED_COMPONENTS[str(old_run)] = components
    reasons = {name: reason for name, reason in reasons.items() if reason is not None}
    reused = [name for name, _ in steps if name not in reasons]
    result = run_preflight(steps, reasons, components, old_run, index, reused)
    if key is not None:
        import copy
        _PREFLIGHT_DONE[key] = copy.deepcopy(result)
    return result


_PREFLIGHT_DONE = {}
PREDICTED_COMPONENTS = {}   # old run -> this checkout's fingerprint components of its stages (predict_preflight)
PREFLIGHT_ONCE = False   # set by build.py for a --check or --plan run
# The build's pre-flight (BUILD-PREFLIGHT-SERIAL-REPEATED-66), both set by tools/build.py before its first stage key:
# PREFLIGHT_WORKERS, the processes for the stage source analysis (tools/fingerprint_prefetch.py; from --jobs, capped by
# the cores the build may use); ANALYSIS_STORE, the folder where the analysis of a source tree is kept for the next
# check or build of the same tree (WORKSPACE/cache/preflight-analysis-v1). None: this process alone, nothing kept (every
# other caller: tests, the reuse plan, the stages' own unit keys).
PREFLIGHT_WORKERS = None
ANALYSIS_STORE = None
ANALYSIS_READ_ONLY = False   # --plan: the store is read, never written
ANALYSIS_ORIGIN = {}          # {'kind': 'check' | 'build' | ..., 'run': run name}: who made an analysis kept there
# build.py --check's reuse stop (unit_stop_check): prepare plans as a build does but writes no stage index
CHECK_ONLY = False


def advisory_stages(steps, dependencies):
    """Stages whose command says --never-fail and that no other stage depends on: their outputs reach nothing
    else, and they never fail the build (the cell-progress tracker data)."""
    needed = {dep for deps in (dependencies or {}).values() for dep in deps}
    return {name for name, command in steps if '--never-fail' in map(str, command) and name not in needed}


def plan_all(steps, run, fingerprints, components, dependencies, problems, index, reuse_all, preferred=None, forced=()):
    """--reuse-all-available (tools/reuse_all.py): every earlier run of the workspace that holds a stage with its key
    now is planned like --reuse-from (PREFERRED first, then newest first) and the plans are combined stage by stage.
    Returns (plans, reasons, compared, primary run, narrowed, summary); the primary run is the source of most stages
    (the reuse preflight compares against it)."""
    import reuse_all as RA
    workspace = Path(reuse_all['workspace'])
    stage_index = RA.update_index(workspace, write=not CHECK_ONLY)
    sources = RA.candidate_runs(stage_index, fingerprints, exclude={Path(run).name},
                                preferred=Path(preferred).name if preferred else None)
    options, planned, delivered, narrowed_by, proven_by = {}, {}, set(), {}, {}
    for source in sources:
        old = (workspace / 'build' / source).resolve()
        try:
            old_details = json.loads((old / 'profile' / 'fingerprints.json').read_text())
        except (OSError, ValueError):
            old_details = {}
        compared = comparable_all(components, old_details, run, old)
        narrowed, proven = {}, {}
        try:
            plans, reasons = plan_reuse(steps, fingerprints, dependencies, compared, problems, old, forced=set(forced),
                                        index=index, narrowed=narrowed, skip_verify=set(delivered), for_combine=True,
                                        proven=proven)
        except ValueError as exc:
            print(f'Reuse: {source} left out ({exc}).', flush=True)
            continue
        planned[source] = (old, compared, reasons)
        narrowed_by[source] = narrowed
        proven_by[source] = proven
        for name, plan in plans.items():
            if not plan.get('unverified'):
                options.setdefault(name, []).append((str(old), plan))
                delivered.add(name)
    order = [name for name, _ in steps]
    # an earlier stage from another run with other outputs passes a stage over only when the stage took one of the
    # files that differ (reads_spare, BUILD-CUTOFF-WHOLE-ANCESTOR-51)
    equal, spared = RA.outputs_equal_from_records(), RA.spared_by_reads()
    taken, passed_over = RA.combine(order, dependencies, options, equal, spared)
    plans = RA.finish_plans(taken, dependencies)
    kept = RA.spared_ancestors(taken, dependencies, equal, spared)
    for name, found in kept.items():
        plans[name]['spared_ancestors'] = found
    counts = {}
    for name, plan in plans.items():
        counts[Path(plan['from']).name] = counts.get(Path(plan['from']).name, 0) + 1
    primary = max(planned, key=lambda s: (counts.get(s, 0), -sources.index(s))) if planned else None
    reasons, compared, narrowed = {}, components, {}
    if primary is not None:
        _, compared, primary_reasons = planned[primary]
        narrowed = {name: files for name, files in narrowed_by[primary].items() if name in plans
                    and Path(plans[name]['from']).name == primary}
    else:
        primary_reasons = {}
    for name in order:
        if name in plans:
            continue
        why = primary_reasons.get(name) or (NON_REUSABLE.get(name) if name in NON_REUSABLE else None)
        if not why:
            why = (f'no earlier run of the workspace holds it ({len(stage_index["runs"])} runs indexed)'
                   if not passed_over.get(name) else 'its sources were passed over: ' + '; '.join(passed_over[name]))
        reasons[name] = why
    summary = {'workspace': str(workspace), 'candidates': sources, 'sources': counts,
               'primary': primary, 'passed_over': {name: notes[:3] for name, notes in passed_over.items()}}
    if kept:
        summary['spared'] = kept
    # the stages taken through edits proven to change no output, from the run each was taken from
    proven = {name: files for source, found in proven_by.items() for name, files in found.items()
              if name in plans and Path(plans[name]['from']).name == source}
    if proven:
        summary['proven'] = proven
    return plans, reasons, compared, (planned[primary][0] if primary else None), narrowed, summary


def chim_visibility_plan(steps, run, metadata, reasons, rebuilt):
    """(lines, plan field) of the chim stage's visibility units when the stage is made again: how many, whether their
    code key changed and their cost from the last runs (tools/chim_visibility_forecast.py,
    BUILD-CHIM-PVS-FULL-RECOMPUTE-HOURS-76). A forecast, never a stop: ([], None) when the stage is reused."""
    import chim_visibility_forecast as forecast
    commands = dict(steps)
    if forecast.STAGE not in rebuilt or forecast.STAGE not in commands:
        return [], None
    try:
        field = forecast.forecast(run, commands[forecast.STAGE], (reasons or {}).get(forecast.STAGE),
                                  (metadata or {}).get('compiler_jobs'))
    except Exception as exc:  # noqa: BLE001 - a forecast never stops the build
        return ['   chim visibility units: no forecast (%s: %s)' % (type(exc).__name__, str(exc)[:160])], None
    return forecast.lines(field), field


def minute_one(steps, run, metadata, cache, reasons, index, reuse_all):
    """The --reuse-all-available report before any stage runs: one line per stage (reused from RUN, or rebuild: WHY
    with the units its unit caches would give), then the strict stop (tools/reuse_all.py strict_problems)."""
    import pass_cache
    import reuse_all as RA
    plans = PLANS.get(str(run), {})
    rebuilt = {name for name, _ in steps if name not in plans}
    closures = (CLOSURES.get(str(run)) or {}).get('stages') or {}
    units = (CLOSURES.get(str(run)) or {}).get('units') or {}
    unit_rows = RA.unit_report(steps, closures, units, pass_cache.folder(), reuse_all['workspace'], rebuilt,
                               root=index.root,
                               limits=RA.region_limits(steps, plans, rebuilt,
                                                       (metadata or {}).get('exterior_checklist')))
    print('Stage plan (%s), before any stage runs:' % ('--reuse-all-available' if reuse_all.get('strict', True)
                                                       else 'every earlier build of the workspace, the default'),
          flush=True)
    for line in RA.minute_one_lines(steps, plans, reasons, unit_rows):
        print(line, flush=True)
    visibility_lines, visibility = chim_visibility_plan(steps, run, metadata, reasons, rebuilt)
    for line in visibility_lines:
        print(line, flush=True)
    allowed = reuse_all.get('allowed') or {}
    # what each rebuilt stage cost where it last ran in full: the reuse sources' profiles (the most used first)
    sources = sorted({plan['from'] for plan in plans.values() if plan.get('from')},
                     key=lambda s: -sum(p.get('from') == s for p in plans.values()))
    costs = {}
    for name in sorted(rebuilt):
        for source in sources:
            costs[name] = RA.stored_seconds(source, name)
            if costs[name] is not None:
                break
    problems = RA.strict_problems(steps, rebuilt, unit_rows, closures, RA.uncached_bakes(index.root), allowed,
                                  units=units, costs=costs, reasons=reasons)
    # the default of a plain build (BUILD-OFFER-EARLIER-RUNS-67, reuse_all['strict'] False): the same findings are
    # notices, the build goes on and says what it makes again and why; given explicitly, --reuse-all-available stops
    strict = reuse_all.get('strict', True)
    cache['minute_one'] = {'units': {name: [list(row) for row in found] for name, found in unit_rows.items()},
                           'allowed': allowed, 'stops': [list(row) for row in problems] if strict else [],
                           **({} if strict else {'mode': 'default build: notices, no stop',
                                                 'notices': [list(row) for row in problems]}),
                           **({'chim_visibility': visibility} if visibility else {})}
    for stage, reason in sorted(allowed.items()):
        if stage in rebuilt:
            print(f'   allowed to rebuild: {stage}: {reason}', flush=True)
    if problems and not strict:
        for line in RA.notice_problem_lines(problems):
            print(line, flush=True)
    elif problems:
        metadata['stage_cache'] = cache
        for stage, why in problems:
            print(f'STOP {stage}: {why}', flush=True)
        stages = sorted({stage for stage, _ in problems})
        raise ValueError(f"Reuse stop (--reuse-all-available): {len(stages)} stage(s) would redo stored work "
                         f"({', '.join(stages[:6])}); fix it, or pass --allow-rebuild STAGE:REASON for each")


def prepare(steps, run, metadata, reuse_from=None, mode='copy', index=None, scope=DEFAULT_SCOPE, prerendered=None,
            pool=None, forced=(), accept_rebuild=False, reuse_all=None):
    """Fingerprint every stage; with REUSE_FROM, swap reusable stages for verified copies.

    Records metadata['stage_cache'] (part of build-state.json) and returns the steps.
    SCOPE: 'units' (default), 'symbols' or 'modules' (SCOPES; the wider, earlier source closures).
    PRERENDERED: {'dir', 'read', 'write', 'stages'} (tools/prerendered.py): a stage REUSE_FROM does
    not reuse takes the store entry with its fingerprint (same plan, same verified apply);
    captured stages become entries when the whole build passed.
    MODE: 'copy' (default), 'hardlink' (links to the old run's files) or 'pool' (links to the shared
    storage pool's objects, tools/storage_pool.py: the old file is pooled by a hard link, never copied;
    POOL names the pool folder). Linked files are read-only in every run that shares them.
    """
    if mode == 'pool' and not pool:
        raise ValueError('--reuse-mode pool needs the storage pool folder')
    began = time.monotonic()
    index = index or SourceIndex(scope=scope, top_format=STAGE_TOP_FORMAT)
    fingerprints, components, problems, dependencies = fingerprint_steps(steps, run, metadata, index)
    cache = {'schema': CACHE_SCHEMA, 'scope': index.scope, 'fingerprints': fingerprints, 'reuse_from': None,
             'reused': {}, 'not_reused': {}, 'reuse_mode': None}
    units, modules = stage_units(steps, index)
    INDEXES[str(run)] = index
    CLOSURES[str(run)] = {'root': str(index.root), 'scope': index.scope, 'stages': stage_closures(steps, index),
                          'files': sorted(index.files), 'units': units, 'module_units': modules}
    DETAILS[str(run)] = components
    result = list(steps)
    if reuse_from is not None:
        reuse_from = Path(reuse_from).resolve()
        if reuse_from == Path(run).resolve():
            raise ValueError('--reuse-from must name an earlier run, not this one')
    proven = {}
    if reuse_all is not None:
        plans, reasons, compared, reuse_from, narrowed, cache['reuse_all'] = plan_all(
            steps, run, fingerprints, components, dependencies, problems, index, reuse_all, reuse_from, forced)
        proven = cache['reuse_all'].get('proven') or {}
    if reuse_from is not None:
        if reuse_all is None:
            # Compared in the reuse source's own fingerprint form (comparable); recorded in this run's form.
            try:
                old_details = json.loads((reuse_from / 'profile' / 'fingerprints.json').read_text())
            except (OSError, ValueError):
                old_details = {}
            compared = comparable_all(components, old_details, run, reuse_from)
            narrowed = {}
            plans, reasons = plan_reuse(steps, fingerprints, dependencies, compared, problems, reuse_from,
                                        forced=set(forced), index=index, narrowed=narrowed, proven=proven)
        if narrowed:
            cache['narrowed'] = {name: files[:20] for name, files in narrowed.items() if name in plans}
        proven = {name: files for name, files in proven.items() if name in plans}
        if proven:
            cache['proven'] = proven
        if forced:
            cache['forced'] = sorted(forced)
        cache.update(reuse_from=str(reuse_from), not_reused=reasons, reuse_mode=mode)
        PLANS[str(run)] = {name: dict(plan, mode=mode, **({'pool': str(pool)} if mode == 'pool' else {}))
                           for name, plan in plans.items()}
        result = []
        for name, command in steps:
            if name in plans:
                plan = plans[name]
                cache['reused'][name] = {'from': str(plan.get('from') or reuse_from), 'fingerprint': plan['fingerprint'],
                                         'files': len(plan['files']), 'bytes': sum(i['size'] for i in plan['files'].values()),
                                         'original_command': [str(part) for part in command]}
                result.append((name, [sys.executable, str(Path(__file__).resolve()), 'apply', '--run', str(run),
                                      '--stage', name, '--', *map(str, command)]))
            else:
                result.append((name, command))
        if reuse_all is not None:
            print(f"Reuse of every earlier run of the workspace (--reuse-all-available"
                  f"{'' if reuse_all.get('strict', True) else ', the default of this build'}): {len(plans)} of "
                  f"{len(steps)} stages reused ({mode}) from {len(cache['reuse_all']['sources'])} run(s); every other "
                  'stage runs.', flush=True)
            for source, count in sorted(cache['reuse_all']['sources'].items(), key=lambda item: -item[1]):
                print(f'   {count:3d} stage(s) from {source}', flush=True)
        else:
            print(f'Reuse from {reuse_from}: {len(plans)} of {len(steps)} stages reused ({mode}); '
                  f'every other stage runs.', flush=True)
        for name, _ in steps:
            if name in plans:
                after = plans[name]['rebuilt_ancestors']
                origin = f' from {Path(plans[name]["from"]).name}' if reuse_all is not None else ''
                print(f'   reused  {name}{origin} (fingerprint {fingerprints[name][:12]})'
                      + (f" if {', '.join(after)} write the same files again" if after else ''), flush=True)
                if name in narrowed:
                    files = narrowed[name]
                    more = f' (+{len(files) - 4} more)' if len(files) > 4 else ''
                    print(f"           its key changed only in code and files it never ran or read: "
                          f"{', '.join(files[:4])}{more}", flush=True)
                if name in proven:
                    print(f"           its key changed only by edits proven to change none of its outputs "
                          f"(PROVEN_EQUAL_SOURCES): {', '.join(proven[name])}", flush=True)
        # Reuse preflight (BUILD-REUSE-KEYS-TOO-BROAD-35): every rebuild with its reason and the changed files
        # that touch it, before any stage runs; a rebuild the source diff and the inputs do not explain stops here.
        import reuse_report
        check = run_preflight(steps, reasons, compared, reuse_from, index, reused=plans)
        # the default of a plain build (BUILD-OFFER-EARLIER-RUNS-67): a rebuild the diff does not explain only costs
        # the time of that stage, so it is a notice there and the build goes on; an explicit reuse option still stops
        default_build = reuse_all is not None and not reuse_all.get('strict', True)
        reuse_report.print_preflight(check, sys.stdout, accepted=accept_rebuild or default_build,
                                     accepted_by='--accept-rebuild' if accept_rebuild else
                                     'the default build (a notice, no stop): they run again')
        sys.stdout.flush()
        cache['preflight'] = {key: check[key] for key in ('stages', 'reused', 'rebuilt', 'unexpected', 'policy')}
        cache['preflight']['source_diff'] = {key: len(value) if isinstance(value, list) else value
                                             for key, value in check['source_diff'].items()}
        cache['preflight']['unexpected_stages'] = [row['stage'] for row in check['rows'] if row['class'] == 'UNEXPECTED']
        # An advisory stage (--never-fail, no stage depends on it: the tracker data) costs at most a rerun of
        # itself: an over-broad key there is reported, never a stop (BUILD-CELL-PROGRESS-KEY-BUGS-35).
        advisory = advisory_stages(steps, dependencies)
        relaxed = [name for name in check['too_broad'] if name in advisory]
        if relaxed:
            print(f"Reuse preflight: {', '.join(relaxed)} rebuilt for an over-broad key; advisory stage(s) "
                  '(never fail the build, nothing depends on them): runs again, the build goes on.', flush=True)
            check['too_broad'] = [name for name in check['too_broad'] if name not in advisory]
            cache['preflight']['advisory_rebuilt'] = relaxed
        cache['preflight']['too_broad'] = check['too_broad']
        if check['too_broad'] and default_build and not accept_rebuild:
            cache['preflight']['too_broad_noticed'] = 'the default build: a notice, the stages run again'
        if check['too_broad'] and not accept_rebuild and not default_build:
            metadata['stage_cache'] = cache
            raise ValueError(f"Reuse preflight: {len(check['too_broad'])} stage(s) would be rebuilt although neither "
                             f"the source diff nor their inputs explain it ({', '.join(check['too_broad'][:6])}); "
                             'fix the key or pass --accept-rebuild')
    if prerendered:
        import prerendered as store
        hits, cache['prerendered'] = store.plan_hits(steps, fingerprints, problems, dependencies, prerendered,
                                                     taken=set(cache['reused']))
        PLANS.setdefault(str(run), {}).update({name: dict(plan, mode=mode) for name, plan in hits.items()})
        originals = dict(steps)
        for position, (name, command) in enumerate(result):
            if name in hits:
                plan = hits[name]
                cache['reused'][name] = {'from': 'prerendered ' + plan['prerendered'], 'fingerprint': plan['fingerprint'],
                                         'files': len(plan['files']), 'bytes': sum(i['size'] for i in plan['files'].values()),
                                         'original_command': [str(part) for part in originals[name]]}
                result[position] = (name, [sys.executable, str(Path(__file__).resolve()), 'apply', '--run', str(run),
                                           '--stage', name, '--', *map(str, originals[name])])
        cache['reuse_mode'] = cache['reuse_mode'] or (mode if hits else None)
    if reuse_all is not None:
        minute_one(steps, run, metadata, cache, reasons, index, reuse_all)
    cache['fingerprint_seconds'] = round(time.monotonic() - began, 3)
    metadata['stage_cache'] = cache
    return result


# --------------------------------------------------------------------------
# Apply (runs as the stage command of a reused stage)

def _rebuild(run, stage, reason, command):
    marker = Path(run) / 'profile' / 'reuse-fallback'
    marker.mkdir(parents=True, exist_ok=True)
    (marker / f'{stage}.txt').write_text(reason + '\n')
    print(f'Reuse of {stage} refused: {reason}. Running the stage instead.', flush=True)
    if not command:
        print('No stage command to run.', flush=True)
        return 1
    import subprocess
    return subprocess.run(command).returncode


APPLY_THREADS_ENV = 'AMIWIND_APPLY_THREADS'


class _StagingError(ValueError):
    """A file of a reused stage could not be staged; `staged` lists the temporaries already made."""


def apply_threads(files):
    """Threads that stage (link or copy, and verify by SHA-256) a reused stage's files (B8, v0.0.42): a reused
    stage applied its files one at a time on one core (the world terrain, scenery and flora stages 10 s each
    in every reuse build, one after another on the critical path). AMIWIND_APPLY_THREADS=1: the method
    before v0.0.42."""
    try:
        wanted = int(os.environ.get(APPLY_THREADS_ENV, '0'))
    except ValueError:
        wanted = 0
    if wanted < 1:
        wanted = min(8, os.cpu_count() or 1)
    return max(1, min(wanted, files // 64 + 1))


def apply_workers(files):
    """(count, 'process' or 'thread') that stage a reused stage's FILES files (BUILD-REUSE-VERIFY-UNDER-CORES-72):
    worker processes (hash_processes) unless AMIWIND_APPLY_THREADS is set or hash_processes gives none; then
    apply_threads threads, the method before."""
    if not os.environ.get(APPLY_THREADS_ENV, '').strip():
        processes = hash_processes(files)
        if processes:
            return processes, 'process'
    return apply_threads(files), 'thread'


# How a pooled file is checked when it is staged (BUILD-REUSE-VERIFY-UNDER-CORES-72). 'once' (default): the pool
# object is linked and the placed link's bytes are hashed and compared with the recorded SHA-256; only when the object
# is missing or that check fails is it pooled again from the old run's file (storage_pool.ensure) and the new link
# checked again. 'twice' (the method before): storage_pool.ensure hashes the pool object first, then the placed link
# (the same file) is hashed again. Either way no file is placed without its bytes matching the record; 'once' reads
# each intact pooled file one time instead of two (measured on 30,000 chim files: 31.2 s -> 18.9 s on 8 threads).
APPLY_POOL_CHECK_ENV = 'AMIWIND_APPLY_POOL_CHECK'


def _stage_one(relative, info, run, old, pool, link):
    """(temporary, target) of one file of a reused stage, its bytes checked against the record (_copy_verified)."""
    target = run / relative
    source = old / relative
    if pool and link:
        if os.environ.get(APPLY_POOL_CHECK_ENV, '').strip() != 'twice':
            try:
                import storage_pool
                return _copy_verified(storage_pool.object_path(pool, info['sha256']), target, info['sha256'],
                                      info['mode'], link), target
            except (ImportError, OSError, ValueError):
                pass      # missing or damaged: pooled again from the old run's file below, then checked again
        source = _pooled(pool, source, info['sha256'])
    return _copy_verified(source, target, info['sha256'], info['mode'], link), target


def _stage_task(task):
    """A worker process's task in _stage_files: (GROUPS, RUN, OLD, POOL, LINK), GROUPS [[(relative, info)]] staged in
    order. ([(relative, temporary, target)] made, the OSError or ValueError that stopped it or None)."""
    groups, run, old, pool, link = task
    made = []
    try:
        for group in groups:
            for relative, info in group:
                made.append((relative,) + _stage_one(relative, info, run, old, pool, link))
    except (OSError, ValueError) as exc:
        return made, exc
    return made, None


def _stage_files(items, run, old, pool, link):
    """[(temporary, target)] for ITEMS [(relative, info)] in their order. Files with the same SHA-256 are staged
    one after another by the same worker (the storage pool object they share is made once); different contents
    side by side, in worker processes or threads (apply_workers). On any failure every temporary made is listed on
    the raised error (`staged`)."""
    groups = {}
    for relative, info in items:
        groups.setdefault(info['sha256'], []).append((relative, info))
    made, lock = {}, threading.Lock()
    count, kind = apply_workers(len(items))
    failure = None
    if kind == 'process':
        tasks, current, size = [], [], 0
        for group in groups.values():
            current.append(group)
            size += len(group)
            if size >= HASH_CHUNK:
                tasks.append((current, run, old, pool, link))
                current, size = [], 0
        if current:
            tasks.append((current, run, old, pool, link))
        results = _in_processes(_stage_task, tasks, count)
        if results is not None:
            for done, error in results:
                for relative, temporary, target in done:
                    made[relative] = (temporary, target)
                failure = failure or error
            staged = [made[relative] for relative, _ in items if relative in made]
            if failure is not None:
                error = _StagingError(str(failure))
                error.staged = staged
                raise error from failure
            return staged
        # the worker processes failed: every file is staged again by threads (each temporary is made anew)
        count = apply_threads(len(items))

    def stage(group):
        for relative, info in group:
            staged_one = _stage_one(relative, info, run, old, pool, link)
            with lock:
                made[relative] = staged_one
    threads = count
    if threads == 1:
        try:
            for group in groups.values():
                stage(group)
        except (OSError, ValueError) as exc:
            failure = exc
    else:
        with ThreadPoolExecutor(max_workers=threads) as executor:
            for future in [executor.submit(stage, group) for group in groups.values()]:
                try:
                    future.result()
                except (OSError, ValueError) as exc:
                    failure = failure or exc
    staged = [made[relative] for relative, _ in items if relative in made]
    if failure is not None:
        error = _StagingError(str(failure))
        error.staged = staged
        raise error from failure
    return staged


def _copy_verified(source, target, expected, mode, link):
    temporary = target.with_name(target.name + TEMPORARY_SUFFIX)
    if temporary.exists():
        temporary.unlink()
    try:
        if link:
            try:
                os.link(source, temporary)
            except OSError as exc:
                if exc.errno not in (errno.EXDEV, errno.EMLINK):
                    raise
                # another file system (a prerendered store on its own volume), or a pool object at the file system's
                # hard link limit (REUSE-POOL-LINK-LIMIT-68: one shared file linked from every run's work folders
                # refused the reuse of the whole CHIM world and Solstheim stages in two builds in a row): copy
                link = False
        if link:
            actual = sha256_file(temporary)
        else:
            digest = hashlib.sha256()
            with open(source, 'rb') as reader, open(temporary, 'wb') as writer:
                for block in iter(lambda: reader.read(1024 * 1024), b''):
                    digest.update(block)
                    writer.write(block)
            actual = digest.hexdigest()
    except OSError:
        temporary.unlink(missing_ok=True)
        raise
    if actual != expected:
        temporary.unlink()
        raise ValueError(f'{source} has SHA-256 {actual}, recorded {expected}')
    if link:
        os.chmod(temporary, mode & ~0o222)
    else:
        os.chmod(temporary, mode)
    return temporary


def _pooled(pool, source, digest):
    """The storage pool's object for DIGEST, pooling SOURCE by a hard link first if needed; SOURCE on any doubt."""
    try:
        import storage_pool
        return storage_pool.ensure(pool, source, digest)
    except (ImportError, OSError) as exc:
        print(f'[warning] storage pool not used for {source.name} ({exc}); linking the file of the old run.', flush=True)
        return source


OUTPUT_FIELDS = ('files', 'links', 'deleted', 'directories', 'deleted_directories')
# Diagnostic outputs (BUILD-OUTPUTS-NOT-REPRODUCIBLE-33): tool logs and reports that carry wall time, cache hit
# counts or host details, and that no stage reads. A rerun stage whose outputs differ only in these "wrote the
# same outputs" for the stages after it; they are still recorded and copied on reuse. No stage may read one: the
# stage trace lists every run-folder diagnostic a stage opens, and such a stage is not reused (Recorder.after).
DIAGNOSTIC_SUFFIXES = ('.log',)
DIAGNOSTIC_NAMES = frozenset({'chim-stats.json', 'chim-timing.json', 'gallery-cache.json', 'world-terrain-cache.json',
                              # the mesh method set's report and its lines (tools/chim/method_sets.py REPORT,
                              # REPORT_LINES): seconds and the fresh units' figures, read by no stage
                              # (CHIM-REBUILD-NOT-IDENTICAL-68: the only difference of a module world rebuilt from units)
                              'mesh-method-set.json', 'mesh-method-set.jsonl',
                              # the room batch stage's account of its units (tools/chim_room_batches.py UNITS_RECORD):
                              # made or from the unit cache, seconds, workers; read by no stage
                              # (CHIM-ROOM-BATCHES-CACHED-EXTRA-FILES-76)
                              'room-batches-units.json'})


def diagnostic(path):
    """True for a run-folder output that no stage reads (DIAGNOSTIC_SUFFIXES, DIAGNOSTIC_NAMES)."""
    name = path.rsplit('/', 1)[-1]
    return name.endswith(DIAGNOSTIC_SUFFIXES) or name in DIAGNOSTIC_NAMES


# Memo folders (CHIM-REBUILD-NOT-IDENTICAL-68): content-addressed result memos a stage keeps in its own work folders,
# one file per computed result, named by the SHA-256 key of that result's inputs (tools/collision_bsp.py and
# tools/chim/union_bsp2.py: the compiled collision hulls, AREA_WORK/collision-cache/KEY.CHECK.pickle). A stage writes
# one only for the units it computes; a unit taken from a unit cache writes none. So the same inputs leave more or
# fewer of them, by the unit cache's hits: the v0.0.68-dev8 CHIM world rebuilt from its stored units wrote every game
# file byte for byte as its source run, and 110,543 such memos (in 1,149 folders) fewer, and seven stages after it
# were refused as "outputs differ". A memo that is there gives what the compile gives, so nothing a stage writes
# depends on whether it is there. Memos are recorded and copied on reuse like every file; no comparison counts them
# (same_outputs, tools/unit_tree.py). A new memo folder of this kind is added here (tests/test_stage_memo_outputs.py).
MEMO_FOLDERS = frozenset({'collision-cache'})


def memo(path):
    """True for a run-relative path inside a memo folder, or naming one (MEMO_FOLDERS)."""
    return not MEMO_FOLDERS.isdisjoint(path.split('/'))


def uncompared(path):
    """True for an output no reuse comparison counts: a diagnostic or a memo."""
    return diagnostic(path) or memo(path)


def _compared(manifest, field):
    """FIELD of MANIFEST without the outputs no comparison counts (uncompared)."""
    value = manifest.get(field)
    if isinstance(value, dict):
        return {path: row for path, row in value.items() if not uncompared(path)}
    if isinstance(value, list):
        return [path for path in value if not uncompared(path)]
    return value


def ran_manifest(run, stage, depth=0):
    """STAGE's output manifest from the run where it last actually ran (a reused stage's manifest
    lists only what was copied). In order: the copy the reusing run kept (RAN_FOLDER), the source run's
    record, and, when that run is gone, the record rebuilt from the reuse plan (planned_manifest)."""
    run = Path(run)
    try:
        reused = (json.loads((run / 'build-state.json').read_text()).get('stage_cache') or {}).get('reused') or {}
    except (OSError, ValueError):
        reused = {}
    if stage in reused and not (run / 'profile' / 'reuse-fallback' / f'{stage}.txt').is_file() and depth < 16:
        kept = read_manifest(run / 'profile' / RAN_FOLDER / f'{stage}.json')
        if kept:
            return kept
        source = str(reused[stage].get('from') or '')
        found = ran_manifest(source, stage, depth + 1) if source and not source.startswith('prerendered ') else None
        return found or planned_manifest(run, stage)
    return load_manifest(run, stage)


def planned_manifest(run, stage):
    """STAGE's original output record rebuilt from RUN's reuse plan, or None. Exact only when the plan left
    nothing out (no file of it replaced by a later reused stage): then the plan holds every file (SHA-256 and
    mode), link, folder and deletion the stage wrote when it ran (BUILD-REUSE-RECORD-RETIRED-36)."""
    try:
        plan = json.loads((Path(run) / 'profile' / PLAN_NAME).read_text()).get(stage)
    except (OSError, ValueError, AttributeError):
        return None
    if not isinstance(plan, dict) or plan.get('skipped_later_replaced', 1) != 0 or 'files' not in plan:
        return None
    manifest = {'schema': MANIFEST_SCHEMA, 'stage': stage, 'status': 'complete', 'reusable': True, 'reasons': [],
                'fingerprint': plan.get('fingerprint'), 'from_plan': True,
                **{field: plan.get(field) or ({} if field in ('files', 'links') else [])
                   for field in OUTPUT_FIELDS}}
    from unit_tree import of_manifest
    manifest['tree'] = of_manifest(manifest)
    return manifest


# Reasons a record is refused as a REUSE SOURCE that say nothing about the outputs it recorded: the stage read
# something its key left out (repository code or files, outside code, another stage's diagnostics). Its recorded
# files are still exactly what it wrote, so they can be compared (BUILD-RESUME-OUTPUTS-DIFFER-35). Attribution
# problems (concurrent writers, undeclared run-folder entries) make the record itself unreliable.
TRACE_ONLY_REASONS = ('read ', 'ran ')
# A stage the scheduler started early on stored copies of files of dependencies that had not passed yet
# (build_parallel.EARLY_READS): its record is held until they pass with the same files (Recorder.release). Not a trace
# reason: a record still held is no complete record of a stage that may be compared or reused.
EARLY_HELD_REASON = 'held: started early on stored copies of the files of '


def outputs_recorded(manifest):
    """True when MANIFEST is a complete record of what its stage wrote (whether or not it may be reused)."""
    if not manifest or manifest.get('status') != 'complete':
        return False
    return bool(manifest.get('reusable')) or all(str(reason).startswith(TRACE_ONLY_REASONS)
                                                 for reason in manifest.get('reasons') or ())


def output_modes(manifest):
    """{path: mode without the write bits} of a manifest's compared files (no diagnostics, no memos)."""
    return {path: (row.get('mode') & ~0o222 if isinstance(row.get('mode'), int) else row.get('mode'))
            for path, row in _compared(manifest, 'files').items()}


def same_outputs(run, old_run, stage):
    """True when STAGE wrote, in RUN, exactly the files (SHA-256 and mode), links and deletions it wrote
    when it last ran for OLD_RUN (diagnostics and memos left out: uncompared)."""
    new, old = load_manifest(run, stage), ran_manifest(old_run, stage)
    if not outputs_recorded(new) or not outputs_recorded(old):
        return False
    from unit_tree import tree_of
    # The stage hash first (units -> segments -> stage, diagnostics and memos left out): one comparison when nothing
    # changed. A record whose stored tree an older schema made (memos counted) is compared by its files.
    if tree_of(new)['stage_hash'] != tree_of(old)['stage_hash']:
        return False
    # Modes without the write bits: a stage reused by hard link is read-only in the reusing run (link_file), so its
    # recorded mode is 0o444 where the same file written fresh is 0o644 (BUILD-REUSE-CUTOFF-MODE-36: dev3's bsp
    # rerun wrote byte-identical files and 11 stages after it were refused). Read and execute bits still count.
    if output_modes(new) != output_modes(old):
        return False
    return all(_compared(new, field) == _compared(old, field)
               for field in ('deleted', 'directories', 'deleted_directories'))


def output_differences(run, old_run, stage):
    """[(segment, unit, change)] between STAGE's outputs in RUN and in OLD_RUN (tools/unit_tree.py), or None
    when either record is missing."""
    from unit_tree import differences, tree_of
    new, old = load_manifest(run, stage), ran_manifest(old_run, stage)
    if not new or not old:
        return None
    return differences(tree_of(new), tree_of(old))


def output_delta(new, old):
    """(changed, None): the run-relative compared files (no diagnostics, no memos) whose SHA-256 or mode (without the
    write bits) differ between NEW and OLD, two complete records of one stage, when both hold the same files, links,
    deletions and folders; else (None, why). BUILD-CUTOFF-WHOLE-ANCESTOR-51: a later stage that took none of CHANGED
    of the run folder (reads_spare) wrote the same outputs from both."""
    if not outputs_recorded(new) or not outputs_recorded(old):
        return None, 'its outputs have no complete record in both runs'
    first, second = _compared(new, 'files'), _compared(old, 'files')
    if set(first) != set(second):
        added, gone = len(set(first) - set(second)), len(set(second) - set(first))
        return None, f'its outputs differ in which files they hold ({added} added, {gone} gone)'
    for field in ('links', 'deleted', 'directories', 'deleted_directories'):
        a, b = _compared(new, field), _compared(old, field)
        if (sorted(a or ()) if isinstance(a, list) else a or {}) != (sorted(b or ()) if isinstance(b, list) else b or {}):
            return None, f"its outputs differ in their {field.replace('_', ' ')}"
    modes, old_modes = output_modes(new), output_modes(old)
    return sorted(path for path, row in first.items() if row.get('sha256') != second[path].get('sha256')
                  or modes[path] != old_modes[path]), None


def reads_spare(record, changed, why=None, reads=None):
    """(True, note) when the stage of RECORD (its output record where it last ran) read, listed, wrote and made none
    of CHANGED, the files an earlier stage's outputs differ in (output_delta), so it writes the same outputs again;
    else (False, why). WHY: output_delta's reason when CHANGED is None. READS: run_reads_of(RECORD), when known."""
    if changed is None:
        return False, why or 'its outputs cannot be compared file by file'
    differ = f"{len(changed)} file{'' if len(changed) == 1 else 's'} differ{'s' if len(changed) == 1 else ''}"
    reads = run_reads_of(record) if reads is None else reads
    if isinstance(reads, str):
        return False, f'{differ} and {reads}'
    hit = [path for path in changed if read_by(reads, path)]
    if hit:
        return False, f'{differ} and it read {len(hit)} of them (first: {hit[0]})'
    if not changed:
        return True, 'no file it could read differs'
    return True, f'{differ}, none of them read by it (first: {changed[0]})'


def live_hazard(plan, run):
    """{reused stage: files it left out that this stage replaces} still missing when this stage must run after
    all. A stage that ran in this build (its reuse refused: profile/reuse-fallback/STAGE.txt, or planned as rebuilt)
    wrote its own versions of them. A plan without the per-stage split counts whole (older plans)."""
    count = plan.get('rebuild_hazard_count') or 0
    if not count:
        return {}
    stages = plan.get('rebuild_hazard_stages')
    if stages is None:
        return {'earlier reused stages': count}
    fallback = Path(run) / 'profile' / 'reuse-fallback'
    ran = set(plan.get('rebuilt_ancestors', ()))
    return {name: n for name, n in stages.items() if name not in ran and not (fallback / f'{name}.txt').is_file()}


def apply_stage(run, stage, command):
    run = Path(run)
    try:
        plans = json.loads((run / 'profile' / PLAN_NAME).read_text())
        plan = plans[stage]
    except (OSError, ValueError, KeyError):
        return _rebuild(run, stage, 'no reuse plan in this run', command)

    def refuse(reason):
        live = live_hazard(plan, run)
        if live:
            print(f"Reuse of {stage} failed: {reason}. It cannot be rebuilt in this run either: earlier reused "
                  f"stages ({', '.join(live)}) left out {sum(live.values())} files it replaces (first: "
                  f"{', '.join(plan['rebuild_hazard'][:3])}). Start a new build without --reuse-from.", flush=True)
            return 1
        return _rebuild(run, stage, reason, command)

    fallback = run / 'profile' / 'reuse-fallback'
    rebuilt = sorted(set(plan.get('rebuilt_ancestors', ()))
                     | {name for name in plan['ancestors'] if (fallback / f'{name}.txt').is_file()})
    # An earlier stage that ran in this build must have written exactly what it wrote in the old run
    # (BUILD-CACHE-NO-CUTOFF-33); then this stage's inputs are the old ones.
    differs = [name for name in rebuilt if not same_outputs(run, Path(plan['from']), name)]
    # One whose outputs differ only in files this stage took none of (its record's run-folder reads) leaves this
    # stage's outputs as they were (reads_spare, BUILD-CUTOFF-WHOLE-ANCESTOR-51).
    spared, notes = {}, {}
    if differs:
        own = ran_manifest(Path(plan['from']), stage)
        reads = run_reads_of(own)
        for name in differs:
            changed, why = output_delta(load_manifest(run, name), ran_manifest(Path(plan['from']), name))
            fine, note = reads_spare(own, changed, why, reads)
            (spared if fine else notes)[name] = note
        differs = [name for name in differs if name not in spared]
    if differs:
        for name in differs:
            print(f'{stage}: {name} ran again with other outputs: {notes[name]}.', flush=True)
        return refuse('an earlier stage it depends on ran again and its outputs differ from the old run: '
                      + ', '.join(differs))
    for name, note in sorted(spared.items()):
        print(f'{stage}: {name} ran again with other outputs; this stage is reused: {note}.', flush=True)
    same = [name for name in rebuilt if name not in spared]
    if same:
        print(f"{stage}: earlier stages ran again with outputs identical to the old run ({', '.join(same)}).",
              flush=True)
    for relative, expected in sorted(plan.get('inputs', {}).items()):
        path = run / relative
        if not path.is_file() or sha256_file(path) != expected:
            return refuse(f'its input {relative} differs from the old run')
    old = Path(plan['from'])
    link = plan.get('mode') in ('hardlink', 'pool')
    pool = plan.get('pool') if plan.get('mode') == 'pool' else None
    if link and hasattr(os, 'geteuid') and os.geteuid() == 0:
        print('Hard links refused as root (read-only protection does not apply); copying instead.', flush=True)
        link = False
    staged, created = [], []

    def make(folder):
        missing = []
        while not folder.exists():
            missing.append(folder)
            folder = folder.parent
        for path in reversed(missing):
            path.mkdir()
            created.append(path)

    try:
        for relative in sorted(plan['directories']):
            make(run / relative)
        for relative in sorted(plan['files']):
            make((run / relative).parent)
        staged = _stage_files(sorted(plan['files'].items()), run, old, pool, link)
    except (OSError, ValueError) as exc:
        staged = getattr(exc, 'staged', staged)
        # Leave the run exactly as before, so the stage can run on a clean state.
        for temporary, _ in staged:
            temporary.unlink(missing_ok=True)
        for folder in reversed(created):
            try:
                folder.rmdir()
            except OSError:
                pass
        return refuse(f'old output not usable ({exc})')
    for relative in plan['deleted']:
        if reuse_temporary(relative):     # another stage's in-flight copy (BUILD-REUSE-TMP-RECORDED-DELETED-48)
            continue
        path = run / relative
        if path.is_symlink() or path.is_file():
            path.unlink()
    for relative in sorted(plan['deleted_directories'], key=len, reverse=True):
        shutil.rmtree(run / relative, ignore_errors=True)
    for temporary, target in staged:
        os.replace(temporary, target)
    for relative, target in sorted(plan['links'].items()):
        path = run / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_symlink() or path.exists():
            path.unlink()
        os.symlink(target, path)
    size = sum(info['size'] for info in plan['files'].values())
    origin = f"prerendered {plan['prerendered']}" if plan.get('prerendered') else str(old)
    workers, kind = apply_workers(len(plan['files']))
    unit = 'process(es)' if kind == 'process' else 'thread(s)'
    print(f"Reused stage {stage} from {origin} (fingerprint {plan['fingerprint']}): {len(plan['files'])} files, "
          f"{size:,} bytes on {workers} {unit}, every SHA-256 verified "
          f"({'links to the storage pool, read-only' if pool and link else 'hard links, read-only' if link else 'copies'}); "
          f"{plan.get('skipped_later_replaced', 0)} files are replaced by later reused stages.", flush=True)
    return 0


def old_run_steps(old_run, root=ROOT):
    """OLD_RUN's stage commands, pointed at the checkout ROOT and this interpreter."""
    state = json.loads((Path(old_run) / 'build-state.json').read_text())
    reused = (state.get('stage_cache') or {}).get('reused') or {}
    steps = []
    for step in state.get('steps', []):
        command = [str(part) for part in (reused.get(step['name']) or {}).get('original_command') or step['command']]
        script = stage_script(command)
        if script is not None:
            parts = script.as_posix().split('/')
            if 'tools' in parts:
                old_root = '/'.join(parts[:len(parts) - 1 - parts[::-1].index('tools')])
                command = [str(Path(root)) + part[len(old_root):] if old_root and (part == old_root or
                           part.startswith(old_root + '/')) else part for part in command]
        if command and Path(command[0]).name.startswith('python'):
            command[0] = sys.executable
        steps.append((step['name'], command))
    return steps, state


def predict(old_run, scope=DEFAULT_SCOPE, root=ROOT, dependencies=None, index=None, details=False):
    """{stage: None (fingerprint unchanged) or reason}: OLD_RUN's stages fingerprinted against ROOT now.

    A dry run: no outputs are checked, so the real plan can only reuse fewer stages
    (manifests, files replaced by later stages, damaged copies). Same game data and
    tools as OLD_RUN are assumed (its recorded hashes are used).
    """
    old_run = Path(old_run)
    steps, state = old_run_steps(old_run, root)
    old_cache = state.get('stage_cache') or {}
    try:
        old_details = json.loads((old_run / 'profile' / 'fingerprints.json').read_text())
    except (OSError, ValueError):
        old_details = {}
    index = index or SourceIndex(root, scope=scope, top_format=STAGE_TOP_FORMAT)
    fingerprints, components, problems, _ = fingerprint_steps(steps, old_run, state, index, dependencies)
    components = comparable_all(components, old_details, old_run, old_run)
    result = {}
    for name, _ in steps:
        if name in NON_REUSABLE:
            result[name] = NON_REUSABLE[name]
        elif problems.get(name):
            result[name] = '; '.join(problems[name])
        elif old_cache.get('schema') != CACHE_SCHEMA:
            result[name] = f"{old_run.name} has {old_cache.get('schema') or 'no'} fingerprints"
        elif (old_cache.get('fingerprints') or {}).get(name) != fingerprints[name]:
            changed = explain(old_details.get(name, {}), components[name]) if name in old_details else ['fingerprint']
            # Only stages before it changed: the build reuses it if they write the same outputs again
            # (early cutoff, BUILD-CACHE-NO-CUTOFF-33), as plan_reuse does; counted as reused (an upper bound).
            if all(part.startswith('dependency ') for part in changed):
                result[name] = None
            elif (name in old_details and only_sources_changed(old_details[name], components[name])
                  and narrowed_unchanged(old_run, name, index, stage_script(dict(steps)[name]))[0]):
                result[name] = None   # narrowed reuse: what it used is unchanged (B7)
            elif name in old_details and proven_equal_files(name, old_details[name], components[name]) is not None:
                result[name] = None   # only edits proven to change no output (PROVEN_EQUAL_SOURCES)
            else:
                result[name] = 'changed: ' + ', '.join(changed)
        else:
            result[name] = None
        if result[name] is None:
            # A record its own run marked not reusable (it read files its key left out) is refused by the build
            # whatever the key says: the dry run says so too. The v0.0.51-dev2 entry check printed 0 unexpected
            # rebuilds where the build's preflight found 6 (four stages' dev1 records were marked; their
            # dependents followed).
            manifest = load_manifest(old_run, name)
            if manifest is not None and manifest.get('status') == 'complete' and not manifest.get('reusable'):
                result[name] = 'old outputs not reusable: ' + '; '.join(manifest.get('reasons') or ['unknown'])
    return (result, components) if details else result


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    command = []
    if '--' in argv:
        at = argv.index('--')
        argv, command = argv[:at], argv[at + 1:]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='action', required=True)
    apply = sub.add_parser('apply', help='(builder internal) apply a reused stage; the stage command follows --')
    apply.add_argument('--run', type=Path, required=True)
    apply.add_argument('--stage', required=True)
    explain_parser = sub.add_parser('explain', help='Why each stage of RUN would or would not be reused from OLD_RUN')
    explain_parser.add_argument('run', type=Path)
    explain_parser.add_argument('old_run', type=Path)
    predict_parser = sub.add_parser('predict', help='Dry run: which stages of OLD_RUN keep their fingerprint with this '
                                                    'checkout and environment (no build, no game data read)')
    predict_parser.add_argument('old_run', type=Path)
    predict_parser.add_argument('--fingerprint-scope', choices=SCOPES, default=DEFAULT_SCOPE)
    predict_parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)
    if args.action == 'apply':
        return apply_stage(args.run, args.stage, command)
    if args.action == 'predict':
        result = predict(args.old_run, args.fingerprint_scope)
        if args.json:
            print(json.dumps(result, indent=1))
        else:
            for name, reason in result.items():
                print(f'  {"reuse  " if reason is None else "rebuild"} {name}' + ('' if reason is None else ': ' + reason))
            kept = sum(reason is None for reason in result.values())
            print(f'{kept} of {len(result)} stages keep their fingerprint (an upper bound: the build also checks outputs).')
        return 0
    new = json.loads((args.run / 'profile' / 'fingerprints.json').read_text())
    old = json.loads((args.old_run / 'profile' / 'fingerprints.json').read_text())
    for name, components in new.items():
        if name not in old:
            print(f'{name}: not in {args.old_run}')
        else:
            changed = explain(old[name], components)
            print(f"{name}: {'unchanged' if not changed else 'changed: ' + ', '.join(changed)}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
