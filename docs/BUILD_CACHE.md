# Build cache: resuming and reusing work safely

_Last updated with AmiWind v0.0.77-dev6 (28 December 2026)._

<!-- contents start -->
## Contents

- [The rule](#the-rule)
- [Units](#units)
- [Why reuse is safe](#why-reuse-is-safe)
- [Early cutoff](#early-cutoff)
  - [An earlier stage with other outputs: what the stage read (v0.0.76-dev4)](#an-earlier-stage-with-other-outputs-what-the-stage-read-v0076-dev4)
  - [A reader started on the stored files (v0.0.72-dev7)](#a-reader-started-on-the-stored-files-v0072-dev7)
- [Code keys and early cutoff in the unit caches](#code-keys-and-early-cutoff-in-the-unit-caches)
  - [The table units and the actor ground fit (v0.0.63-dev4)](#the-table-units-and-the-actor-ground-fit-v0063-dev4)
  - [Expansion rows in the measured tables (v0.0.64-dev3)](#expansion-rows-in-the-measured-tables-v0064-dev3)
  - [World flora and world scenery regions (v0.0.64-dev4)](#world-flora-and-world-scenery-regions-v0064-dev4)
  - [The merging reader and the expansion layers (v0.0.66-dev1)](#the-merging-reader-and-the-expansion-layers-v0066-dev1)
  - [The room actor fits read the room records only (v0.0.67-dev3)](#the-room-actor-fits-read-the-room-records-only-v0067-dev3)
  - [The CHIM areas' source catalogues across runs (v0.0.68 line)](#the-chim-areas-source-catalogues-across-runs-v0068-line)
  - [The gallery quality profiles in the unit keys (v0.0.72 line)](#the-gallery-quality-profiles-in-the-unit-keys-v0072-line)
  - [The per-model face, seam and head floor tables in the unit keys (v0.0.72 line)](#the-per-model-face-seam-and-head-floor-tables-in-the-unit-keys-v0072-line)
  - [Room residents stored as they finish (v0.0.68 line)](#room-residents-stored-as-they-finish-v0068-line)
  - [Nested key code and the NPC scene's actors (v0.0.76 line)](#nested-key-code-and-the-npc-scenes-actors-v0076-line)
  - [Visibility units keyed by what their sight lines read (v0.0.76 line)](#visibility-units-keyed-by-what-their-sight-lines-read-v0076-line)
  - [Collision defaults of v0.0.48-dev2: what rebuilds once](#collision-defaults-of-v0048-dev2-what-rebuilds-once)
- [Narrowed reuse: what a stage really used](#narrowed-reuse-what-a-stage-really-used)
  - [Edits proven to change no output (v0.0.66-dev3)](#edits-proven-to-change-no-output-v0066-dev3)
- [Reuse preflight](#reuse-preflight)
- [Reuse every earlier run](#reuse-every-earlier-run)
- [Reuse earlier builds by default](#reuse-earlier-builds-by-default)
- [The pre-flight on every core, once per source tree](#the-pre-flight-on-every-core-once-per-source-tree)
- [Run names](#run-names)
- [Entry check](#entry-check)
- [Developer mode](#developer-mode)
- [Fail fast](#fail-fast)
- [Hierarchical output hashes](#hierarchical-output-hashes)
- [Selective rebuilds](#selective-rebuilds)
- [Clean builds and public defaults](#clean-builds-and-public-defaults)
  - [Before a release](#before-a-release)
- [Stage hashes and reference checksums](#stage-hashes-and-reference-checksums)
- [End summary](#end-summary)
- [Largest unit](#largest-unit)
- [Planned (v0.0.35 line)](#planned-v0035-line)
- [Shared storage pool: store once](#shared-storage-pool-store-once)
- [One pool for several workspaces and the CHIMporter](#one-pool-for-several-workspaces-and-the-chimporter)
- [Garbage collector: one retention policy](#garbage-collector-one-retention-policy)
  - [Unit cache ageing](#unit-cache-ageing)
  - [What the plan also reports](#what-the-plan-also-reports)
- [Pruning the cache to the kept runs](#pruning-the-cache-to-the-kept-runs)
- [Free disk space](#free-disk-space)
- [Work pool: leased workspaces](#work-pool-leased-workspaces)

<!-- contents end -->

How the builder avoids doing work twice: after a failure it continues from the last
finished unit, and after a small change it rebuilds only what the change reaches.
This page states the rules every stage follows and why reuse is safe. The stage
profiler and the stage cache commands are in [BUILD_PROFILE.md](BUILD_PROFILE.md).
Storing every output once (the shared storage pool), the retention policy (the
garbage collector) and leased workspaces (the work pool) are further down this page.

Status: the rules below are in force. Items marked *planned* are the next steps
(v0.0.35 line).

## The rule

A failure forces the builder to rebuild only the minimum, within safe limits:

- every unit of work (a stage, a map, a region, a cell, a partition) has a **key**:
  the content hash of all its inputs (input files, the outputs of the units it
  reads, the code that makes it, its options and the `AMIWIND_*` settings that
  code reads);
- a unit is rebuilt only when its key changed, or when its stored output is
  missing or damaged (every reused output is checked against its recorded
  SHA-256);
- a key never leaves an input out. A missed input would let a wrong result be
  reused, so keys err on the side of more inputs; an input that no output
  depends on only costs time, and is a bug to fix;
- outputs are byte-reproducible: the same inputs give the same bytes. Wall time,
  worker counts, cache hit counts and folder paths go to logs and the build
  profile, never into an output another unit reads.

## Units

| Level | Unit | Key | Where |
| --- | --- | --- | --- |
| Stage | one builder stage | stage fingerprint (code it can run, data files it names, game inputs, tools, settings, the stages it depends on) | `tools/build_cache.py`, `--reuse-from` |
| Image step | one map in one per-map pass (sky, hidden-surface cull, BSP optimizer, stair walk) | the map's bytes, the pass options, the pass's sources | `tools/pass_cache.py` `PassCache` |
| Stage units | one region of world scenery or world flora | the region record, its input bytes, every shared input by content, the sources, the settings | `tools/pass_cache.py` `UnitCache` |
| Stage units | one interior room (Balmora interiors, the area rooms, town interiors), one town region (Balmora and the other towns), one character head preview | the room or region record, the game data (the build's input lock), the palette, the map compilers by content, the shared town inputs by content, the sources, the settings | `prepare_area.build_room_cached`, `import_town`, `prepare_character` |
| Stage units | one batch room (stage `chim-room-batches`, `--room-batches`): its scenery export, kept placements, plant sprites and shell room map, no compiled visual world | the room record (map name, cell, room policy, recentring), the game data (the build's input lock), the palette and colormap, the plant mode, the hand timings, the sources | `tools/chim_room_batches.py` (`interior-room-chim`) |
| Image step units | one guard torch model; one player view model (body, torch body, water body or inventory poses of one race and sex, 80 in all) | the game data (the build's input lock), the palette, the unit's record (for the player view: race, sex and the body fields a torch or water body reads), the sources, the settings | `prepare_guard_torches`, `player_view_schedule.run_view` (`player-view`; also the fitting try that fitted each body, as a `fit` entry) |
| Stage units | one idle actor model of the NPC scene (stage `npcs`: Fargoth and the Imperial Guard placed in the Seyda Neen scene) | the appearance the stage resolved, the palette, the root rule and the idle frame count, the game data (the build's input lock and the selected layers), the code `bake_actor` runs and the settings it reads; not the rest of the scene | `tools/npc_scene_bake.py` (`npc-scene-actor`) |
| Stage units | one NPC appearance of the actor library (one standing model for every record that looks the same); one creature or corpse model of the actor library | the game data (the build's input lock), the palette, the unit's record (for an appearance: the appearance as the bake reads it, its library key and animation profile; for a creature: method, creature, mesh, scale), the code the bake runs (`bake_standing`, `_unit`) and the settings that code reads; never which records the CHIM towns place | `tools/actor_units.py` (`npc-appearance`, `creature-model`); `tools/actor_units_seed.py` imports a finished stage folder once, only for unchanged bake code |
| Image step units | one CHIM room resident's ground fit (2,342 placements in 761 rooms) | the room map as installed (before the fit writes origins), the store models the room places, the actor's model and layout, the placement (entity, authored origin, angles), the fit code (`_fit_head`, `_fit_search`, `finish`) and its settings | `tools/actor_units.py` (`room-actor`), called by `room_actor_bake._bake`; each placement kept the moment its search settles |
| Image step units | one actor ground fit of the map bake (every ground-mode actor of the staged maps, one unit per placement) | the bytes of the map that holds the placement, the placement (entity, authored origin, angles), the actor's model and layout, for a town map its directory of core maps and which maps it names exist, the fit code (`_fit_head`, `_fit_search`, `finish`) and the settings it reads (the search mode) | `tools/actor_grounding.py` (`actor-ground`), called by `bake_ground`; each placement kept the moment its search settles; `--rebuild-unit actor-ground:MAP:REF` fits one again |
| Image step units | the NPC voice table (`npc-voices.lut`) and the dialogue table (`dialogue.lut`), one unit each | the masters' SHA-256 (the voice table also the sound sources and the media stage's converted lengths) and the code the bake runs (voice: `build_master`, `sound_resolver`; dialogue: `build_master`) | `tools/greeting_lut.py` (`npc-voice-table`), `tools/dialogue_lut.py` (`dialogue-table`) |
| Image step units | one guard torch skip verdict (a guard whose base model the source bake does not reproduce) | the guard cache's own inputs and the code `_convert_guard` and `_try_candidate` run (since v0.0.72-dev7 each candidate bake of a guard, one reducer and one face budget, is a work unit of its own on the section's workers; the verdicts are judged in the candidate order of the serial loop, so a guard's result is the one that loop gave) | `tools/actor_units.py` (`guard-torch-skip`), called by `prepare_guard_torches.prepare` |
| Image step units | one arena fighter (its own fight frame groups, carried weapon and shield) | the game data (the build's input lock), the palette, the record id and stance, the code `bake_fighter` runs and the settings it reads | `tools/actor_units.py` (`arena-fighter`), called by `prepare_combat` |
| Stage units | one room resident (stages `area`, `balmora-interiors`, the town rooms, `chim-room-batches`: its model, layouts, item models, voice and level files) | the appearance and greeting the stage resolved, the game data (the build's input lock, with the selected layers' view of what it reads), the palette, the level settings, ffmpeg by content, the code `build_resident` and `publish_resident` reach and the settings it reads | `prepare_area.populate` (`resident-bake`); each resident stored the moment its worker hands it back, all installed in identifier order |
| Stage units | one CHIM area's source catalogue (stages `chim`, `chim-town-*`: the audit of its source cells, its scenery export, its reference catalogue, emitters, lava pools, fixed visibility and coverage) | the area's source receipt (geometry, the game files by SHA-256, the conversion's mode and code), the area's settings, the game data (the build's input lock, with the selected expansion layers), the code `import_town.collect` reaches and the settings it reads | `tools/chim/source_units.py` (`chim-area-source`), called by `chim.build.source_stage` |
| Stage units | one world terrain map, one NPC gallery model, one CHIM unit, one sound or movie | each stage's own content-addressed cache (a gallery model: its appearance record, the bytes of its meshes and textures, the palette, and the code its converter can reach) | `world-terrain-v1`, `npc-gallery-v1`, `chim-units`, `asset-pool-v1` |

A store is read back (`unit_store.stored`): a unit the cache did not keep prints a `STORE FAILED` line at once,
the stage prints how many failed and stops, and the build's first minute stops on any cache folder its user cannot
write. A store never raises on its own, so a folder made by another user lost every unit without a word before.

Why the actor library and the arena fighters do not use the NPC gallery cache (`gallery_cache.py`) or the parts
library (`npc_parts.py`, `--parts-cache`): those hold the gallery's model of an appearance, one static pose made by
`prepare_gallery.convert_model` (a verified single MDL, checked against the gallery's face budget) and, for the parts
method, each body part at a triangle quota in that one pose. The actor library bakes another output from the same
records: an animated standing model on the animation kit's frames with its `.anm` layout and footstep sounds, or a
skeletal model on a shared animation table (`npc_library.bake_standing`); the arena fighter is a third, with the
fight groups and the carried weapon. Their keys differ too (the gallery's converter reach and quality settings against
the standing bake's reach, profile and body settings). A part baked in one pose cannot stand in for a part posed on
every animation frame, so the parts library cannot be shared without moving the standing bake onto per-part,
per-frame units, which would re-key every appearance; the three stores stay separate, one per kind of model.

Every build uses every cache, release candidates and finals included (since
v0.0.49): the caches are keyed by content, so the release kind never changes a
key or switches a verified cache off, and a final built from its passing
candidate reruns only what shows the version (the engine and the image). The
from-scratch reproducibility check is its own gate: `--release-from-scratch`
builds a release version with no `--reuse-from` and no per-file caches, and
every `--clean` build does the same. `--allow-release-reuse` is still accepted
(older launchers); it is the default.

## Why reuse is safe

1. **Keys cover every input.** The stage fingerprint follows the code a stage can
   reach and the data files that code names; the read trace (a hook in every
   stage's Python processes) lists the repository files the stage really opened,
   and a file the fingerprint left out makes the stage not reusable. Folders put on
   the import path (`sys.path.insert(0, str(ROOT / 'tools'))`) are where Python
   looks for modules, not reads; the modules themselves are followed.
2. **Outputs are checked on reuse.** Every reused file is compared with the
   SHA-256 recorded when it was made, before the build starts and again while it
   is copied; a damaged or partial entry is rebuilt, never used.
3. **Outputs are credited to their writer.** A stage's outputs are the files that
   changed under its run-folder paths while it ran. When two stages run at the
   same time and both saw a file change, the write trace decides: a file only one
   of them wrote is that stage's output; with an unknown writer or two writers,
   neither stage is reused. A program the trace does not follow (a map compiler,
   ffmpeg) writes only where it is pointed, so the trace lists its working folder
   and the run paths on its command line: a file under one of them may be that
   stage's, a file under none of a stage's folders is not. A room stage's compiler
   output (`room.prt`, `standing-collision.bsp`, its logs) is then credited to the
   room stage, not left unknown, when a town stage that names the same scene folder
   runs beside it (BUILD-REUSE-INTRO-CENSUS-REPLACED-48: both were refused, and
   with them intro, census, actor-library, door-audio, character, reading and
   opening-references). A stage's record is credited this way the moment it
   finishes, against every stage that has finished and ran beside it, and again at
   the build's end; a later stage's reuse step in the same run reads the credited
   record (CHIM-ROOM-BATCHES-CACHED-EXTRA-FILES-76: the room stage's record still
   held the 1,506 files eight reused stages linked into the scene folder beside it,
   and the CHIM interiors stage after it was refused as "1506 added").
4. **Diagnostics are not compared; a read of one is a hashed input.** Tool logs
   (`*.log`) and the reports `chim-stats.json`, `chim-timing.json`,
   `gallery-cache.json`, `world-terrain-cache.json` and the room stage's
   `room-batches-units.json` (which rooms were made, which came from the unit
   cache, the seconds) carry timings; a rerun stage
   whose outputs differ only in these still "wrote the same outputs" for the stages
   after it. A stage that reads another stage's diagnostic (the tracker data reads
   `chim-stats.json`) records the file's SHA-256 as an input and is reused only when
   the file has exactly those bytes again (BUILD-DIAGNOSTIC-INPUT-REFUSED-36); a file
   it could not read makes the stage not reusable.
5. **Memos are not compared either.** A stage keeps some results it computes as
   content-addressed memos in its own work folders, each file named by the SHA-256 key
   of its inputs: the compiled collision hulls of the CHIM areas, rooms and modules
   (`collision-cache/KEY.CHECK.pickle`, `build_cache.MEMO_FOLDERS`). A stage writes one
   only for the units it computes; a unit taken from a unit cache writes none. So two
   runs of a stage with the same inputs leave more or fewer memos, depending on how many
   of their units the cache held, while every other file comes out byte for byte the
   same; a memo that is there gives what the compile gives. Memos are recorded and copied
   on reuse like any file, but no comparison counts them: early cutoff, the unit tree,
   the reuse audit and the stage hashes leave them out (CHIM-REBUILD-NOT-IDENTICAL-68:
   the v0.0.68-dev8 CHIM world, rebuilt from its stored units, wrote every game file as
   its source run did and 110,543 memos fewer, and seven stages after it ran again).
6. **The from-scratch build is the final check.** A release image is reproduced by
   a build without any reuse and compared file by file; any difference blocks the
   release.
7. **Every refusal is reported.** `tools/build.py --reuse-report RUN` lists each
   stage a `--reuse-from` run did not reuse, with the recorded reason, as EXPECTED
   (a real input change, the image step, a stage that never reuses) or UNEXPECTED
   (an over-broad key, a refused record, outputs that differ although the inputs
   did not). It exits 1 on any UNEXPECTED rebuild.

## Early cutoff

A stage whose own inputs are unchanged, but which follows a stage that runs again, is
planned as reused "if the stages before it write the same files again". When it starts,
every stage before it that ran in this build must have written exactly the files (SHA-256
and mode), links and deletions it wrote in the reuse source; then it is reused, otherwise
it runs. A code change that leaves a stage's outputs byte-identical therefore costs that
stage's run, not the rest of the build. A stage whose own key changed (its reached code,
the game inputs it reads, the settings its code reads) always runs: whether its outputs
would come out the same cannot be known without running it.

A reused stage's record in a run lists only the files the reuse step copied; the
comparison needs what the stage wrote when it last really ran. Every run that reuses
a stage keeps that original record in `profile/manifests-ran/STAGE.json`, so a run
stays a complete reuse source after older runs are retired. For runs made before
this, the record is rebuilt from the run's reuse plan when the plan left nothing out
(BUILD-REUSE-RECORD-RETIRED-36).

Stage keys count a module's import-time code in key form 2: only the default values
that run code on import (anything but a literal). Adding or changing a function no
stage reaches changes no stage key. A reuse source recorded in form 1 is compared in
form 1, so the change of form costs no rebuild (BUILD-KEY-FUNCTION-DEFAULTS-TOP-36).

Form 4 (since 27 October 2026, BUILD-KEY-TOP-DEFAULTS-NAME-54): of a function's default values the import-time code
lists only those that run code, each by its parameter's name. In form 3 a function whose defaults named a module
constant (`report=COVERAGE_REPORT`) put all of its defaults there, so adding `partial_area=False` to
`tools/harvest_build.py` re-keyed every stage that reaches the module, the CHIM world among them. A reuse source
recorded in an earlier form or by an earlier engine file reading is read through its own source tree (the checkout
its stage ran from, `tools/engine_facts.py translate`): when that tree gives exactly the recorded sources, its
sources in today's form are compared with this checkout's, so a change of form rebuilds nothing and a real edit still
shows.

The data files a stage's key counts are those its reached code names. A function default that only builds a path
(`config_dir=ROOT / 'config'`) names its files for that function alone: a stage that imports the module but never
calls the function is not keyed on them. A loop over a written-out list names only the listed files, also when the
list is held in a local name and the loop name is bound by another loop too. Until 21 October 2026 both counted the
whole `config/` folder, so every new entry in `config/option-changes.json` rebuilt the CHIM, town, flora, engine and
image stages (BUILD-OPTION-RECORD-KEYS-STAGES-47). A default that runs code, or a list that is changed or passed on,
still counts as before.

Engine C files count by their use in a stage key (`tools/engine_facts.py`, BUILD-STAGE-KEY-ENGINE-HEADERS-54). A file
the stage's code reads as text (parsed, hashed, compiled by name) counts whole. A header named only in `define()`
calls or the `DEFINES` table, or reached only through the `#include` closure of a named file or of the target ABI
probe, counts as its C facts: the macros and declarations whose names the stage can reach (the names in its Python
string constants, in the engine files it counts whole, and in what those facts use, `#if` conditions included). The
files `check_world_map_heap.compile_target_sizes` hashes only for its receipt count only where the receipt is written
(the map heap audit). So a new prototype in `quakedef.h` or `sound.h`, a field of a structure no check sizes, or a new
header of engine-only declarations re-keys no CHIM world stage, while a limit, a probed structure or a macro the world
reads still does. A `.c` file read only for single definitions (its `#define` lines through `define()`, its cvar
defaults through `cvar_default`: `chim/chim_world.c`, `chim/chim_statics.c`) counts by those definitions alone, never
by its function bodies, so a status print added to `chim_world.c` re-keys no CHIM world either
(BUILD-STAGE-KEY-ENGINE-C-WHOLE-54; the reading's version 2, key values `cfacts2:`). The frame timing header
`aw_spike.h` (engine_facts `TIMING_HEADERS`; it also holds the disk wait wrappers quakedef.h maps fopen, fread and
fseek to) counts only by what can carry a layout: its functions, prototypes, extern counters, function-like timing
macros, `#undef` lines and slot enums stay out of the key unless a struct, typedef, variable or object-like macro
names them, so a timing edit re-keys no CHIM world stage (BUILD-ENGINE-SOURCE-KEY-BROAD-36; version 3, `cfacts3:`).
An engine file named only in `define()`-style reads (`define`, `_define`, `_mib_define`, `cvar_default`, the `DEFINES`
table) and included by nothing else the key counts now counts as the values those reads return: for each name read,
the first match of that reader's own pattern (engine_facts `DEFINE_PATTERNS`), and nothing else of the file; its own
`#include` lines leave the key (version 4, `cfacts4:defs:`; BUILD-ENGINE-SOURCE-KEY-BROAD-36 seen again 9 November
2026). `tools/map_engine_limits.py` reads one define of `aw_combat.c` (`SLOTS`); as C facts, every declaration whose
name is also a common word in a string of the builder code stayed in the key, so combat edits re-keyed the CHIM world,
the three CHIM towns and the world flora. Now only a change of `SLOTS` does. The same applies to `chim/chim_world.c`
and `chim/chim_statics.c` (BUILD-CHIM-KEY-ENGINE-FILE-WHOLE-54) and to the headers the town and flora stages read only
for limits. Records made by version 3 are compared through their own source tree, as below: when that tree, read
with version 3, gives exactly the recorded sources, every file whose version 4 value is the same on both trees takes
the record's value; otherwise the stage is compared as before (nothing is accepted on less). The engine files these
stages still key whole are a reviewed list (tests/test_stage_key_engine_defines.py); a new one fails the gate.
The CHIM pool's per-unit code keys (`tools/chim/units.py`) reach no engine file. Anything the reading cannot explain (an engine folder named whole, a token-pasting macro in the
facts) keeps the stage's engine files whole. A reuse source keyed with whole engine files is compared by its C facts
when its own source tree (the checkout its stage ran from) gives exactly its recorded sources; otherwise as before.
Until 27 October 2026 the actor record's and the magic effects' header edits planned a full CHIM world rebuild for
v0.0.54 builds.

`engine/aga/src/model.c` counts as its loader policy (`tools/engine_loader_policy.py`, `policy2:`,
BUILD-CHIM-HEAP-KEY-LOADER-63) when only the heap audits name it (engine_facts `POLICY_MODULES`): the sprite, BSP slice,
alias stream and packed-edge policies they extract, each policy's refusal text when it does not recognise the loader,
and the digest of the brush and edge-cache loaders. A `#define` or declaration (a limit, a table, a static buffer, a
type) counts only when those loaders reach it, directly or through other counted items, and an item that names
nothing always counts; since `policy2:` a define that only the alias or sprite readers use re-keys nothing. The
packed-edge pin (`tools/edge_cache_heap.py`) compares that digest instead of the whole file (`AMIWIND_EDGE_PIN=whole`
keeps the whole-file pin selectable). An alias or sprite reader edit, or a console message, re-keys no CHIM world
stage; a loader limit or a brush loader edit does (tests/test_engine_loader_policy.py). Until 9 November 2026 every
model.c edit re-keyed the CHIM world and its interiors.

The image-pass and unit caches (`tools/pass_cache.py`) use form 2 as well. Their keys
also leave out `tools/pass_cache.py` itself: that is the cache's own key and storage
code, and a change in what a stored result means changes its `FORMAT`. On a miss, a
pass looks the input up once under the form-1 key, verifies the entry by SHA-256, and
records it under the new key, so the change of form recomputes nothing
(BUILD-PASS-KEY-OVERBROAD-36: Vivec stage A try3 recomputed all 275 head previews after
a new function was added to `tools/build_parallel.py`).

### An earlier stage with other outputs: what the stage read (v0.0.76-dev4)

An earlier stage that ran again, or that this build takes from another run, with other outputs no longer passes over
every stage after it (BUILD-CUTOFF-WHOLE-ANCESTOR-51). Each stage's output record names what it took of the run folder
(`run_reads` in `profile/manifests/STAGE.json`, from the read trace's `+` lines, [build profile](BUILD_PROFILE.md)):
the run-folder files its Python processes opened for reading, hard-linked or renamed (through a symbolic link, its
target too), the run folders they listed, and the run-folder files they wrote. When the earlier stage's outputs differ
only in the content (SHA-256, or mode without the write bits) of files both records hold, the stage is reused unless it
read, wrote or made one of those files, listed the folder holding one, or opened a folder above one (a listing through
a folder's descriptor). Origin: in the v0.0.76-dev3 build the reading stage wrote two font files of the opening scene
anew, and the actor library and actor method stages, which take from that scene its palette and its resident records,
were passed over and baked again (about an hour). With this rule they are reused; a palette or resident record that
changes still rebuilds them.

The whole outputs are compared, as before, when:

- the stage's record names no such reads: it was written before v0.0.76-dev4, or the stage ran without the read
  trace. The first build after this change therefore still makes such a stage again once when an earlier stage's
  outputs differ; its new record then names its reads;
- the stage pointed a program the trace does not follow (a compiler, ffmpeg) at the run folder, started a Python
  process without the trace, or the trace could not list one of its reads;
- the earlier stage's outputs differ in which files, links, deletions or folders they hold: an existence check opens
  nothing, so a file that appears or goes counts for every stage after it.

The trace sees what Python code opens, links, renames and lists, as the repository read trace does; a size or time
read without an open is not seen. The rule is the same in the plan and in the run. In the plan
(`--reuse-all-available`, below) a stage taken although an earlier stage comes from another run with other outputs
gets a line `taken although STAGE comes from RUN: N files differ, none of them read by it (first: PATH)` under its
row, and `stage_cache.reuse_all.spared` in `build-state.json` lists them; a stage passed over says which file it read
(`... with other outputs (N files differ and it read M of them (first: PATH))`). In the run, the reused stage's log
says `STAGE ran again with other outputs; this stage is reused: N files differ, none of them read by it (first:
PATH)`, or, when it runs after all, `STAGE ran again with other outputs: N files differ and it read M of them (...)`. `tests/test_reuse_run_reads.py` covers the trace lines, the records, the plan and the run.

### A reader started on the stored files (v0.0.72-dev7)

A stage planned as reused "if the stages before it write the same files again" is copied only when those stages have
run, so every stage after it waits for them too. In the v0.0.72-dev7 build the three CHIM towns were reused on that
condition, and the actor library, which reads only their `residents.json` (which NPC records the towns place) and the
census palette, started 26.6 minutes after the census had passed: it waited for the CHIM world and then the towns
(BUILD-ACTOR-LIBRARY-WAITS-REUSED-TOWNS-72).

A stage listed in `build_parallel.EARLY_READS` now starts as soon as its other dependencies have passed, on copies of
the files it reads from the stages it still waits for. The copies come from their reuse plan
(`profile/reuse-plan.json`: the earlier run's file, its SHA-256 checked against the record) and are laid out as the run
in `profile/early-inputs/STAGE/`; the stage finds them through `AMIWIND_EARLY_INPUTS`, which is in no stage key. The
stages it reads from are reused, or refused and run, exactly as before: their reuse condition is unchanged. Until each
of them has passed in this build, the early stage's result is held: its status in `build-state.json` is `held`, no
stage after it starts, and its output record is not reusable. Then:

- each of them wrote the same bytes as the copy (or no such file, both times): the result is released, the stages after
  it start and its output record becomes reusable;
- one of them wrote other bytes (its reuse was refused and its new output differs): the early run is ended or its result
  dropped, its output, log, read trace and output record move to `profile/early-superseded/STAGE-N/` (one folder per
  attempt, never deleted), the reason is kept under `early_superseded` in `build-state.json`, and the stage runs again
  after that stage, on its files; the checks after it judge the new output;
- a copy cannot be made (the stored file is missing or does not match its record), one of those stages has no reuse plan
  in this build, or its reuse was already refused: the stage waits for them as before.

The checks registered to run right after the stage (`tools/build_preflight.py` `EARLY_CHECKS`, phase `after:STAGE`) run
on the held result at once. A problem that the files it started on cannot change stops the build at once; any other
problem stops it when those files are confirmed, or is judged again on the new output if they differ. No check is left
out and none becomes a warning. For the actor library the creature models come from the game data alone
(`tools/actor_library.py` `plan()`: the towns' files choose only which NPC records it bakes), so the whole-model and
outdoor-creature checks, and an outer-hull stop that names a creature model, stop the build at once; a stop on an NPC
model waits for the towns (`tests/test_build_early_reads.py`). A stage started this way must write only under its own
folder: if it has to run again after writing elsewhere, the build stops and asks for a new build.

Planned on the v0.0.72-dev7 build's own records (nothing built): the actor library starts at 125 s, when the census
passes, instead of 1,724 s; the outer-hull stop that ended that build (a creature model) comes at about 476 s instead
of 2,075 s; all three towns wrote the same `residents.json` as their stored copies, so the result would have been
released at 1,723 s. The library is a memory-heavy stage: the stages the resource plan runs alone (the CHIM world and the
Balmora interiors) wait for it as for any other, up to about 40 s in that build's timeline. The CHIM world, town and
other world stage keys are unchanged by this; the actor library and the image take a new key once.

## Code keys and early cutoff in the unit caches

The CHIM units and the NPC gallery models are keyed on the code their worker can reach,
not on whole source files (`tools/code_key.py`):

- **What counts.** A unit kind names its worker function (`chim.units.CODE_ENTRIES`,
  `gallery_cache.CODE_ENTRIES`), and, for a module whose classes run on objects the worker
  is handed, that module's import-time code. The key holds every function and module the
  entries can reach, plus the data files the kind names. Each piece is hashed as its
  tokens: a comment, a blank line or spacing changes no key; any other edit does.
  Measured on the v0.0.46-dev1 rebuild (the walkable-surface hull fix in
  `tools/mesh_geometry.py`, commits f5a1404a to e86b1704): with whole files, the mesh,
  collision surface gate, variant, terrain, tile, cut and ocean keys all changed (3,551
  gallery models too); with code keys only the mesh and collision surface gate keys
  change, the units that run the changed code.
- **Never narrower than what runs.** Every unit that is built is traced
  (`sys.monitoring`): if a worker runs a repository function outside its key, the units of
  that call are not stored, nor any later unit of that kind in the process, and the build
  prints the function. A missing entry costs reuse, never a stale unit.
- **Early cutoff between units.** The variants and the collision surface gate are keyed
  on the prepared mesh's content (its record and profile) and the SHA-256 of the prepared
  mesh itself, not on the mesh unit's key. A mesh unit that runs again for a code change
  and comes out byte-identical keeps the keys of every variant after it.
- **No rebuild for the change of form.** Each key also carries its whole-file form; a unit
  not found under its key is looked up under that form, and a gallery model under its
  previous identity, so the first build with code keys reuses everything stored before.
  `AMIWIND_UNIT_CODE_KEYS=off` keeps the whole-file keys (A/B).

### The table units and the actor ground fit (v0.0.63-dev4)

Before v0.0.63-dev4 the voice and dialogue tables keyed their one unit on whole files, and through them on the script
compiler's game data and function table (`tools/mwscript/gamedata.py`, `functions.py`), which change in most builds
while the tables' bytes do not: every v0.0.63 dev build baked both again (about 15 s each), and the dialogue key named
a module the build's minute-one check could not resolve, so it reported the key as unreadable. Both now key on their
bake's reach; the two rules they read of the script compiler (a sound's hearing distances, a script's local slots) live
in small modules of their own (`mwscript/hearing.py`, `mwscript/lexer.py`), unchanged. Their units stored by the
v0.0.62 and v0.0.63 dev builds are found again (`unit_store.LEGACY_SOURCES`). The map bake's actor ground fit
(`bake_ground`, about 41 s) had no cache; it keeps one unit per placement (`actor-ground`). Tests:
`tests/test_table_unit_keys.py`.

### Expansion rows in the measured tables (v0.0.64-dev3)

A unit cache entry records the measured-table decisions it read (`tools/mesh_tables.py`); some, among them every NPC
appearance and creature model, record `config/collision-hull-surface.json` read whole. In v0.0.64-dev2 the Bloodmoon
rows were added to that table under its `layers` block, which changed the whole-table decision: the build baked all 418
NPC appearances and every creature model again, though none of those bakes reads a Bloodmoon row. A whole-table record
now also matches the table without its expansion layers' rows (`build_cache.LAYER_ROW_TABLES`, the same view the stage
keys use): an entry recorded before a layer's rows were added is still taken; a base row added or changed, a layer row
changed after the entry was recorded with that layer, or a single mesh row still re-keys it. Tests:
`tests/test_mesh_table_layer_rows.py`.

Since v0.0.67 the same holds layer by layer (an entry recorded with the Bloodmoon rows is taken after the Tribunal
rows), and a layer may own whole recipe blocks of the collision surface table: `"layer_recipes": {layer: [recipe]}`
names the `recipe_meshes` blocks that exist for that layer's places. Mournhold's districts are presented as exterior
cells with their own visual recipe, `mournhold-v1` (`config/visual-recipes.json`, no model rows: it only scopes
measured rows); three base game models (`furn_bannerpost_02`, `terrain_rock_bc_08`, `terrain_rock_bc_09`) need the
collision surface rule there and are listed under that recipe only, so their collision in every other cell that
places them is unchanged. Such a block is left out of the base view with its layer, and an entry that read one of
those meshes' rows before still matches while the mesh's row differs by that layer's recipe rows only.

A layer's list is append-only: new rows go at its end, in the order they were measured, never sorted in. An entry
recorded when a layer was shorter read none of the rows appended since, so a whole-table record also matches the
table with any first part of each layer's list (`mesh_tables._shorter_layer_decisions`). Without this, Solstheim's
rows after the Bloodmoon layer's first 25 would have missed every NPC appearance and creature model recorded with
those 25. The same holds for a recipe block a layer is given after its first rows: four base game models placed in
four Solstheim cells (a Dwemer lift, a bellows, a basket, an ebony rock) are listed under the recipe `solstheim-v1`
of those cells, which the Bloodmoon layer owns. A layer row changed, removed or put anywhere but the end still re-keys, and so does the row of a mesh for
the units that looked that mesh up (the cells that place it).

### World flora and world scenery regions (v0.0.64-dev4)

The two region caches (`world-flora-region`, `world-scenery-region`) keyed every region on the whole of their tool
files and everything those reach, so an edit to a stage's main flow or to the cache code left no stored region usable;
in v0.0.64-dev3 the measured-table change counted all 1931 flora regions as baking again. Both now key on
`convert_region` and its reach (`unit_store.bake_keyed_cache`, as the resident and room caches): an edit to code no
region runs keeps every region key, an edit to code a region runs changes it. The reach still counts the engine files
that `tools/map_engine_limits.py` reads whole. Every region is a CHIM cell today, so neither stage makes a region and the
one rebuild for the new key form takes seconds. Tests: `tests/test_flora_unit_key.py`.

### The merging reader and the expansion layers (v0.0.66-dev1)

The merging reader (`src/mwad/masters.py`: the base game file plus the selected expansion masters, merged as the game
merges them) and the layered archive reader (`src/mwad/archives.py`) are read by nearly every stage and unit cache, so
their code was in every key that reaches them: about 20 unit caches, the CHIM mesh units and most stages. The
v0.0.66-dev1 build, for the base game alone, baked all 1,769 room residents again (about 7 h) for a reader change,
although the reader hands the base game file itself to every unit when only the base game is selected.

Both readers are now **content-keyed** (`build_cache.CONTENT_KEYED_READERS`): they stay in the reach (the settings they
read, the coverage and trace checks), but in every stage key, unit cache key and CHIM unit code key they count as a
fixed text naming their output form, never as their code. What they hand out is keyed as content instead: the game
input files and the load order in the stage keys, and in the unit keys the game data identity
(`pass_cache.game_data_digest`). A reader edit with the same output re-keys nothing; a change of what they hand out for
the same inputs needs a new form text (as the merged master's `FORMAT`). Keys made before (the readers as code) are
looked up as an older form, so the change itself bakes nothing again: the unit caches through
`pass_cache.previous_digests`, the CHIM units through `UnitKey.reader_code`, the stage reuse through
`build_cache.content_keyed_as_recorded`. Tests: `tests/test_content_keyed_readers.py`.

The game data identity was the input lock alone, which lists the expansion files whether or not the build selects them,
so a build with the expansions on would have taken every unit baked for the base game (BUILD-UNIT-KEYS-LAYER-BLIND-66).
With expansion layers selected the identity now holds the selected masters and the readers' form; with the base game
alone it is the lock digest as before, so base-game keys do not move.

A unit cache whose inputs hold the records the stage resolved for the unit keys the rest of what it reads as a **layer
view** (`tools/layer_view.py`): the records the layers add, replace or delete that it names, and the archive files the
layers replace with other bytes that its assets name (the file itself, or a texture whose name is in a model's bytes).
An empty view keeps the base-game key, so a unit the expansions do not touch is reused. The room residents
(`resident-bake`) are keyed this way: their appearance (parts, items, foot, voices) and greeting were already in the
key; the view adds their NPC record, the lights they carry, the original torch and the footstep sounds
(`prepare_area.resident_reads`; their models and textures come from the base archive and the loose files whichever
layers are selected). A bake that reads a layer's archive file its view leaves out is not stored
(`layer_view.gaps`): a gap costs reuse, never a stale resident. `tests/test_layer_view.py` lists every master read of
the resident bake, so a new one fails the gate until its records are named. The NPC library's appearances
(`npc-appearance`) key the footstep sounds the same way (their appearance is in their inputs), and the player view keys
its body as the layers resolve it (`prepare_player_view.layer_body`). Other unit caches keep the selection in their key
until they name what they read.

Measured against the v0.0.66-dev1 build's units (base game): with both expansions selected 55 of the 1,769 room
residents change (53 wear armour the expansions change, 3 have a changed record), 4 of the 80 player view units (one
body), and about 3 % of the NPC library's appearances; the 935 batched rooms bake again (they read 47 textures the
expansion archives replace).

### The room actor fits read the room records only (v0.0.67-dev3)

The room actor fits (`room-actor`, 2,342 placements) read a room through three functions of the room conversion,
`tools/chim/interior.py`: the room record an installed room map names, its records and the store models it places. Their
key counted the conversion's whole import-time code (the store writer class and every module constant), the writers that
code reaches, and `config/chim-rooms.json`, which a default value of a settings helper there names. The v0.0.67-dev3
line added one setting to the rooms (the everywhere recipe in every room: one new module line and two new keys in the
settings file), and every fit would have run again, though no fit reads either. The readers and the record format now
live in `tools/chim/room_records.py` (moved unchanged; `interior.py` imports them), and the fits, the room collision
(`chim/room_scene.py`) and the fits' inputs (`actor_units.room_actor_inputs`) read them there. The key holds 66 files
instead of 71; a room conversion or room settings edit keeps it, an edit of the readers, the room collision or the fit
moves it (`tests/test_actor_units.py` `RoomActorUnits`). The fits stored under the two earlier keys are found again
through `unit_store.LEGACY_SOURCES`: every unit both keys reach has the same text but the two import lines, and the fits
of 40 rooms (247 placements) of the dev2 image are byte-identical with the dev2 tree, the dev3 line and this one. That
row moves the world scenery and world flora stage keys, which hold the table whole (BUILD-STAGE-KEY-UNIT-STORE-63);
pairs in `build_cache.PROVEN_EQUAL_SOURCES` keep both while the row is their only change. A room whose store models
change (the rooms the everywhere recipe reaches) still fits its residents again: the inputs hold those models by
content. The inputs do not hold the room record's placements themselves (BUILD-ROOM-ACTOR-INPUT-RECORD-67).

### The CHIM areas' source catalogues across runs (v0.0.68 line)

Every CHIM area starts with its source stage (`chim.build.source_stage`, which runs `import_town.collect`): the audit of
its source cells, its scenery export (models, textures and collision of every placement), its reference catalogue,
emitters, lava pools, fixed visibility and coverage. Up to v0.0.67 the stage reused that catalogue only from the run's own
work folder (`RUN/chim-world/work/AREA/source-receipt.json`), so a CHIM stage that ran in a new run folder made every
area's catalogue again: 210 of the 294 CPU minutes of a CHIM stage whose other units all came from the unit cache, 421
CPU minutes from scratch. A build stopped for memory and started again in a new folder lost the same
(BUILD-TESTER-32GB-OOM-67).

Each area's catalogue is now one unit of the unit cache `chim-area-source` (`tools/chim/source_units.py`): its inputs
are the area's source receipt, its settings and the game data identity, each by SHA-256; its code key is what `collect`
reaches. A new work folder takes the files back byte for byte; the receipt file is written again from the key's receipt
instead of being stored. Measured on the v0.0.66 from-scratch build's 1,351 areas: the catalogues hold 3.9 GiB in the
unit cache, stored once by SHA-256 (the work folders held 5.6 GiB of them, 1.7 GiB of which were the receipts). The
receipt hashes `tools/import_town.py` and `tools/lava.py` whole, as the source stage's own reuse always did, so an edit
of either file makes every catalogue again; so does an edit of a data file `collect` reads whole. A cache that is off,
a build without an input lock and `--rebuild-unit chim-area-source:AREA` run `collect` as before. The CHIM stages
re-key once for this change. Tests: `tests/test_source_stage_units.py`.

The visual recipes (`config/visual-recipes.json`) are read by `collect` only row by row: the fixed visibility state of
the cells in the area's source radius (`import_town.fixed_visibility_cells`, written into the receipt) and the area's
own cell row (in its settings). Counted whole in the code key, the three changed lines of one cell row (10,1, v0.0.72)
made all 2,496 stored areas again. The code key now leaves such a row-carried table out
(`build_cache.ROW_CARRIED_TABLES`), so a changed row re-makes only the areas whose inputs hold it: for cell 10,1 the
nine frames of cells 9..11, 0..2. The rule holds only while it is true: when the reader module reaches more than the
listed functions, or any other code in the reach imports the reader or names the file, the table counts whole again
(BUILD-VISUAL-RECIPES-LAYER-ROWS-KEY-67). The areas stored under the whole-table key of v0.0.72-dev1 are found through
`unit_store.LEGACY_SOURCES`. Tests: `tests/test_row_carried_tables.py`.

The actor reduction methods (`tools/seam_methods.py`, `tools/outer_reduce.py` and `config/actor-reduction-methods.json`,
MESH-SEAM-METHOD-62) run in an NPC appearance, a creature model or a room resident only when the model's method is not
method 1, today's reduction and the default: the skeletal bake runs their code only in its branches for the other
methods, and otherwise only asks which method a model takes. Counted in the code keys of the three unit caches
(`npc-appearance`, `creature-model`, `resident-bake`), the merge of the numbered methods re-keyed all 530 appearances,
95 of the 96 creature models and all 2,324 residents in the v0.0.72-dev3 build check, although the default bake writes the same bytes with the code
before the methods and after (measured: three appearances, three creature models on both creature routes and two
residents of two room stages, every file and record identical). Such input-carried code now leaves the unit keys of a
method-1 model (`build_cache.INPUT_CARRIED_CODE`): the unit's inputs carry the choice whenever it is not method 1
(`seam_methods.unit_inputs`: the method, the digest of the whole reach with the method code counted, and the settings
that reach reads), so an edit of a method other than 1 or a method row re-makes only the models of that method, and an
edit of the method-1 bake still re-makes them all. The rule holds only while it is true: any other unit of the reach
that imports the method code or names the method file, a module that cannot be read or an uncertain reach keeps the
whole reach in the key. Stage keys keep counting the method code. The units of v0.0.72-dev2, stored before the
methods were merged, are found through `unit_store.LEGACY_SOURCES`. Tests: `tests/test_input_carried_code.py`.

### The gallery quality profiles in the unit keys (v0.0.72 line)

The gallery quality profiles (`config/gallery_model_quality.json`, one row per creature model) are read by
`tools/prepare_gallery.py` (`quality_profiles`, `model_quality`), and of the unit caches only the bake of the creature a
row names reads it, for that creature's own mesh. Every key whose reach imported the reader module for anything (its
catalogue, the gallery cache's label) counted the table whole: one changed value in one row (the cliff racer's) re-keyed
all 530 NPC appearances, all 2,324 room residents, the 587 first-person parts, the 100 player view units, the 4 arena
fighters, the 1,056 item models and 95 of the 96 creature models stored by the v0.0.72-dev7 build (the remaining one
is baked whole, by a route that does not read the table).

The table is now an **entry-keyed table** (`build_cache.ENTRY_KEYED_TABLES`): it leaves every unit key and stage key
whose reach holds no reader of it, and a creature model unit carries its own row in its inputs
(`actor_units.profile_inputs`), so a changed row re-makes only that creature's model. Who reads it is decided from the
code, never from a list of callers: the reader functions are found in the reader module (any function that reaches the
table's file or another reader), and the table stays in a key whose reach calls one of them, imports the reader module
whole, by `*` or by a computed name, names the table or a file pattern that can match it, names the reader's file as a
script, or reaches a reader module that reads the table when it is imported or looks names up at run time. The labels
(the gallery cache's converter entry) count only while their module runs no file. The creature bakes that read a row
(`creature_library.bake_kf`, `creature_residents.bake_task`, `creature_tables.library_unit`) count as row readers only
while each reads the row of the mesh it bakes and nothing else of the table; any other use keeps the table whole. A new
reader anywhere in a reach therefore puts the table back into that key: a missed reader would take a stale model from
the cache. Stage keys whose reach runs a creature bake or the gallery budget audit (the actor library and actor method
stages, the room stages, the engine and the image) keep the table. The town stages and the script stage read a town's
configuration file by a computed name (`import_town.return_point`, `town_config.town_interiors`); that name is now
matched through the registry the code names (`config/towns.json`), as the whole reach's match already did, so those
stages leave the table out too (v0.0.72-dev8 line).

The keys of the units stored before the change counted the table whole. They are looked up as older forms
(`build_cache.OLDER_UNIT_KEY_FORMS`, through `pass_cache.previous_digests`): the table as it is now, and the table's
value when the v0.0.72-dev7 run stored them (the rule's `recorded` digest), which finds them whatever the table holds
later. That is safe because no unit those keys reach reads the table, except the creature models, whose inputs carry
the row whenever it differs from the row that run baked with (the rule's `recorded_rows`). Stage keys recorded with the
table are compared without it where the new key leaves it out (`build_cache.entry_keyed_as_recorded`), and the edits of
the lookup code itself are pairs of `build_cache.PROVEN_EQUAL_SOURCES`. Measured against the v0.0.72-dev7 run without a
build: on the fixed code every unit that run stored is found again, and with the cliff racer's row changed only the
racer's creature model is keyed anew. The town region cache keys the whole of `tools/import_town.py`, whose reach runs
the creature residents' bake, so it keeps the table. Tests: `tests/test_entry_keyed_tables.py`.

### The per-model face, seam and head floor tables in the unit keys (v0.0.72 line)

Three more per-model tables are read through one module, `tools/model_face_overrides.py`: the face entries
(`config/model-face-overrides.json`, the faces a named NPC or creature may add), the seam baseline
(`config/mesh-seam-baseline.json`, the known seam failures the bake's stop compares with) and the head floors
(`config/model-head-floors.json`, a lower head trim floor per head and hair). The module names each file in a
module-level path constant, so every key whose reach held the module counted all three files whole: one changed row
re-keyed every creature model, NPC appearance, room resident, arena fighter, guard torch model, player view part and
town region unit, and 18 stage keys. A bake reads only the rows of the model it bakes, and most bakes none: a bake
called without a model name and a body key (the skeletal route of the NPC appearances, the arena fighters, the guards,
the player view and the first-person parts) reads no row.

The three tables are now **row-keyed tables** (`build_cache.ROW_TABLES`, an entry-keyed table each, decided by
`build_cache.row_flow`). Each row key is followed through the code: from the reader functions (a load of a table whose
result is only looked up by a key built from the function's own parameters) through every call that hands that
parameter on (the model name, the body key, the kind), keyword spreads, `*args`/`**kwargs` forwarding and a copy of the
call's own arguments included. A call that leaves a row key out reads no row only where the callee reads it behind a
test of that key. Where a row key is computed, it must be one of the declared expressions of a declared consumer
(`build_cache.ROW_CARRIED`: the NPC appearance and the room resident read the rows of their own appearance, a creature
model those of its own mesh), and that unit's inputs carry those rows (`build_cache.row_inputs`, through
`actor_units.npc_inputs`, `actor_units.creature_inputs` and `prepare_area.resident_unit`). Anything the text does not
show keeps the tables whole in that key: a row key computed anywhere else or taken from the task, a reader or its
module handed on as a value, a table read whole, a dictionary of keywords whose keys the text cannot list, positional
arguments by a `*` the text cannot count, a module of the reader imported by `*` or by a computed name, names looked up
at run time, a table named outside a message, the reader module reading a table when imported. The resident asset
pool's own key (`npc_lod.code_identity`) reads two tables whole only to key that pool, and only the pool may use it.

The unit inputs carry a row only when it differs from the row the v0.0.72-dev7 run baked with
(`build_cache.ROW_RECORDED`), and the units stored then are looked up with each table counted as its value then (the
`recorded` form of `build_cache.OLDER_UNIT_KEY_FORMS`): every unit that run stored is found while its rows are
unchanged, and a changed row re-makes only the units of its own model. Stage keys whose own reach bakes named actors
(the intro, the area and room stages, the town stages, the actor library, the engine and the image) still count the
three tables: such a stage runs again on a changed row and finds every unit but those of that model in the cache. The
other stage keys leave them out. The town region cache keys the whole of `tools/import_town.py`, whose reach runs the
resident bake, so it keeps the tables. Tests: `tests/test_row_keyed_tables.py` (each way of breaking the flow keeps the
tables in the key).

### Room residents stored as they finish (v0.0.68 line)

The room stages bake their residents on the stage's pool (`prepare_area.populate`). Up to v0.0.67 the results came
back in input order (`build_parallel.ordered_map`): a resident that finished behind a slower one waited for it,
unstored, so a stage stopped at that moment (out of memory, a lost worker) made it again on the next run, up to about
four times the workers' worth of residents (the room batches bake 2,280 residents, 528 minutes from scratch). The bakes
now go through `unit_store.completed_units`: each resident is published into its own folder and stored the moment its
worker hands it back, and a pool that loses a worker sends the residents not handed back out again at half the width
(`build_parallel.completed_map`). Every resident is then installed in identifier order, as before, so the stage's
output does not change with the order they finish in. No resident's unit key moves (`populate` is outside the bake's
reach); the stages that run `populate` (the room batches, the area, the Balmora interiors, the town rooms) re-key once.
Tests: `tests/test_resident_completed_order.py`.

### Nested key code and the NPC scene's actors (v0.0.76 line)

**The residents' asset pool.** A room resident's bake (`prepare_area.build_resident`) opens the resident asset pool,
whose key is `npc_lod.code_identity`: the source of sixteen whole modules and two tables. Through that function the
reach walk took those sixteen modules whole into every resident's unit key, so in the v0.0.76-dev2 build an edit of
`prepare_scenery.export_refs` alone gave every resident a new key, although a resident bake does not run it: none of
the build's 2,324 resident bakes came from the cache, and every one of the 318 re-made residents compared with the
stored ones came out byte for byte the same. A unit key now leaves out code that only makes the key of a cache nested
in the unit (`build_cache.NESTED_KEY_CODE`, an explicit list: the pool's `_pool` hands `code_identity` to the pool as
its key and does nothing else with it). The pool's own key still holds that code whole, so a pool hit is what the same
code makes. The rule holds only while the walk is certain, no reached module is broken and no other reached code names
the function; stage keys keep it. The residents stored under the earlier keys are still found: the earlier form is one
of `build_cache.OLDER_UNIT_KEY_FORMS`, and the keys the v0.0.76-dev1 and v0.0.76-dev2 runs used are recorded pairs
(`build_cache.NESTED_KEY_RECORDED`), so the first build after the change takes the residents stored by the v0.0.76-dev2
build and the older ones the v0.0.76-dev1 build used, and stores each again under its new key. Tests:
`tests/test_nested_key_code.py`, which also fails when any unit key takes a repository module whole other than the
known cases it lists.

**The NPC scene's actors.** The npcs stage (`tools/prepare_npcs.py`) baked its two actors one after the other on one
core, about 160 s each on the build's critical path, and baked them again whenever the scene it copies changed: in the
v0.0.76-dev2 build it ran 325 s after the BSP stage's outputs changed, and made both models byte for byte as the build
before. Each actor is now a unit on the stage's worker pool (`tools/npc_scene_bake.py`; the stage takes `--jobs`),
stored in the unit cache `npc-scene-actor` by what its bake reads: the appearance, the palette's bytes, the root rule,
the idle frame count, the game data, the code `bake_actor` runs and the settings it reads. The rest of the scene keys
nothing there: a changed scene with the same palette takes both models from the cache, and a changed palette byte bakes
both again. The stage itself re-keys once for the change. Tests: `tests/test_npc_scene_bake.py`.

### Visibility units keyed by what their sight lines read (v0.0.76 line)

The CHIM stage works out each frame's visibility rows in 64 units (`chim.world.chunk_visibility`, `PVS_BLOCKS` 32):
32 units of chunk pairs (`chim.visibility.pvs_unit`) and 32 of placement rows (`pvl_unit`). Up to v0.0.76-dev3 every
unit's key held the whole frame: every ground tile, the whole occluder grid and every chunk's top. A block also took
every 32nd chunk of the pack order, so its sight lines crossed the whole frame anyway. A ground change anywhere in a
frame therefore made all 64 units of that frame again. After the land fit of the v0.0.76-dev3 build, which lays the
frame ground again where the original land is walkable, that build made all 64 units of 1,010 of its 1,893 frames
(64,620 units, 6.9 s each on one worker; the frames with the most placements come first) and reused the other 883
whole. Its visibility rows had run 5 h 25 min on 24 workers when the last of its region frames was done. The build
before it reused all 121,152 units and spent 11 minutes on the visibility rows.

**What a unit reads, and what its key holds** (`tools/chim/pvs_reach.py`, which names the reader lines):

- a chunk-pair unit tests every pair of one of its chunks and a chunk of the ring around it (the draw distance and
  hysteresis) that lies in the frame, is not one of the eight neighbours and comes later in the pack order. Every
  point a sight line samples lies in the plan rectangle of the two chunks' sample points, where it reads the ground
  (the corner heights, or the triangles, of the tile under the point) and the occluder grid (the 16-unit cell under
  the point). Its key holds the frame's chunk counts, grain and corner, the ground's form, step, corner and size, the
  occluder grid's corner and size, the ring, the unit's own chunks, the tops of its chunks and of every chunk it
  tests, and the bytes of exactly the tiles and cells of those rectangles, with their positions;
- a placement unit reads the ground at its viewer chunks' eye points and, for every candidate placement outside a
  viewer's near set, the ground and occluder cells in the rectangle of the viewer's eye points and the placement's
  drawn box. Its key holds the same frame values, those tiles and cells, and, as before, its viewers, their
  candidates and near sets and those candidates' boxes in the frame's own numbering.

Not in either key, because no sight line reads them: the ground triangles' materials, the tiles and cells outside the
rectangles, and the tops of the chunks the unit does not test. The blocks are now runs of the pack order (the sectors
and their chunks in Hilbert order), so each block is a compact patch of the frame and its rectangles stay near it.
There are still 32 of each kind, so the results never depend on the worker count.

**What a ground change makes again**, measured on 200 frames of the v0.0.76-dev3 build drawn at random (199 region
frames of 225 chunks and the Seyda Neen frame of 1,638 chunks). One ground tile changed in the middle of a region
frame re-keys 28 % of the frame's units, and one changed at a random place 21 %; in the Seyda Neen frame 11 %. Under
the whole-frame key both are 100 %. A unit's rectangles cover 21 % of a region frame's tiles on average: the ring
reaches about two and a half chunks around each chunk, so no block of a region frame reads much less than a fifth of
it. A change spread over the frame therefore still reaches most units. The land fit itself is such a change: of the
90 sampled frames whose ground is laid in triangles, it changed the ground of 89 (a median of 203 of the 900 tiles,
up to 649), and the reach key re-keys 4,994 of their 5,760 units (87 %), the whole-frame key 5,696 (99 %). The other
110 sampled frames have a height-grid ground, which the land fit does not lay: in 95 of them it is the same in both
builds (15 could not be compared), so a reach key moves there only for an occluder or a top its sight lines read.
The comparison is of the ground tiles and the chunk tops (the tops worked out from the ground triangles, which match
the frame's own tops in 68 % of the chunks); the land fit lays no occluder, and the earlier build's occluder grids are
not kept, so they were not compared.

**The first build with this key** makes no unit of a frame whose inputs are unchanged: a unit not found under its new
key is put together from the units of the whole-frame form when every one of the frame's earlier units is in the
cache. A chunk pair is tested in exactly one unit, the one that holds its earlier chunk, and a placement row belongs
to its viewer, so a new block's rows are the earlier units' rows of its chunks. Its counts are worked out by the same
rule and checked against the earlier units' sums; any difference makes the unit. These units are counted as reused
(`reused_earlier_key` in the stage's timing record) and stored under the new keys. A frame whose inputs changed since
its units were stored is made once in full, as under the earlier key, and from then on only the units its change
reaches. The same holds for a frame the earlier build left half done: without all of its earlier units it is made
in full. A later change of what the key holds (`pvs_reach.REACH_FORM`) makes every unit once.

`AMIWIND_CHIM_PVS_KEY=frame` keeps the earlier method (the whole-frame key over strided blocks) for a comparison; the
rows are the same under both. Tests: `tests/test_chim_pvs_reach_key.py`, which follows every ground and occluder read
of every unit on a small frame and fails when one lies outside its key, and checks that a change outside a unit's
rectangles keeps its key, one inside moves it, an occluder or a top it can see moves it, the grain or the frame corner
moves every key, and a key without the tops is stale (its rows differ from fresh ones). The start-up plan names the
units the CHIM stage may make again and their cost ([BUILD_ETA.md](BUILD_ETA.md#the-first-estimate)).

### Collision defaults of v0.0.48-dev2: what rebuilds once

The collision-source rule (`--collision-source`, `tools/collision_source.py`) and stair
collision method 1 (`--stair-collision-method`) became the defaults in v0.0.48-dev2. The first
build after them rebuilds this, by design, and no more:

- **Every CHIM source stage, once.** The stage's receipt (`import_town.source_receipt`) names
  the rule (`conversion.collision_source`: its mode and the SHA-256 of the rule's two modules),
  so every frame's source stage exports again under it (the earlier stage is kept as
  `.stale-*`). The scenery indexes come out the same for every model except the 48 `NCC`
  models (now nonsolid); CHIM models already read their RootCollisionNode.
- **CHIM mesh units: only the changed meshes and the flight meshes.** A mesh unit is keyed by
  the mesh's content, so only meshes whose exported record changed (`NCC` placements) and the
  meshes holding a flight of stairs (97 of 1,380 on the v0.0.47 build: kind `mesh-stair`,
  profile `stair_collision` `mesh`) rebuild; every other mesh keeps its unit, worker, profile
  and key, and the variants, tiles and cuts after it keep theirs by early cutoff. A new unit
  kind, `stair-flights` (`stair_mesh.flight_unit`), counts each distinct mesh's flights once
  and is cached by content.
- **Rooms, census, prison ship, Seyda Neen scenery, harvest and door exports.** Their export
  (`prepare_scenery.export_refs`, `_read_model`) changed and their output changes (every
  non-`meshes/i/` model now collides with its RootCollisionNode): each such stage and each
  room unit (`interior-room`) runs again.
- **Unchanged keys.** The default mesh worker's code (`mesh_unit`, `prepare_mesh_bsp`,
  `mesh_geometry`) and `prepare_scenery`'s import-time code are untouched, so the gallery
  models, terrain, ocean and texture units keep their keys
  (`tests/test_stair_mesh_keys.py`).

A setting the builder passes only for its logs (the host's UTC offset of the progress
lines, `AMIWIND_LOCAL_UTC_OFFSET`) is no stage input. When a name joins that list, runs
that recorded it are still reused: the comparison leaves the listed names out.

## Narrowed reuse: what a stage really used

A stage key counts everything the stage's code *can* reach: every function a static scan
follows, every data file named in that code, a whole folder when a path continues with a
computed part. Most of it never runs in a given stage: a change to the HUD code reran the
whole CHIM stage (24 minutes) because the stage's code names the engine source folder, and
a change to a model reader reran every stage that can reach it, the NPC gallery included
(BUILD-REUSE-KEYS-TOO-BROAD-35).

From v0.0.42, every stage that runs keeps a record of what it really used, beside its output
record (`used` in `profile/manifests/STAGE.json`), made from its read trace:

- every repository function and module top it ran, by the SHA-256 of its text (the same
  pieces the key hashes);
- every repository file it opened for reading, by SHA-256;
- every repository folder it listed (`os.listdir`, `os.scandir`, `glob`; recursive listings
  marked), by the SHA-256 of the names in it, so a new file in a folder it lists is seen.

The stage's outputs depend on its inputs (game data, tools, settings, the stages before it:
the other parts of its key) and on exactly this code and these files: with the same inputs it
runs the same code and reads the same files again. So when a later key differs **only in its
sources**, the builder compares the record with the checkout; when every function, file and
listing of the record is unchanged, the stage is reused, and the plan says
`its key changed only in code and files it never ran or read: FILES` (`narrowed` in the
build state). A change to anything the record names reruns the stage as before, and the early
cutoff then keeps the stages after it when its outputs come out the same.

A record is complete only when the trace saw every process of the stage (trace form 2 lists
the processes a stage starts): a Python process started without the trace, a program given a
path in the checkout (a compiler, `make`) or Python code loaded from outside the checkout
leave it incomplete, and the key is then compared whole. The import system's own folder
listings are not reads. Records exist only for stages that ran with this builder: a run
made before it has none, so the first build after it compares whole keys.
`AMIWIND_REUSE_NARROWING=off` compares whole keys always (the method before v0.0.42);
`--reuse-plan` says the same as the build.

Measured on the read traces of the v0.0.39-rc1 build (every stage ran there, 40 traced):
an edit to the HUD source `engine/aga/src/aw_ui.c` keys 8 stages, of which only the engine
opened it; an edit to `config/debug-commands.txt` keys 2 (engine, image), and no Python
stage opened it (the engine's compiler does: its record is incomplete, so it reruns); an
edit to the model reader `prepare_scenery._read_model` keys 18 stages, 11 ran it (the NPC
gallery, the CHIM towns and the image did not); an edit to `mwad.audit.audit` keys 5, 2 ran
it. An edit to the collision code `mesh_geometry.collision_pieces` keys 12 stages and 9 ran
it, the Balmora interiors among them: that rerun is real, its outputs decide whether the
stages after it follow (early cutoff).

A reused stage stages its recorded files (link or copy, each checked by SHA-256) on up to
eight threads, files with the same content one after another (`AMIWIND_APPLY_THREADS=1`: one
at a time, the method before v0.0.42). Measured on the v0.0.41 final run's records with the
files not in the page cache: world terrain (5,875 files, 1.7 GB) 9.9 s -> 2.4 s, world scenery
(3,413 files, 1.8 GB) 12.1 s -> 4.5 s; with the files cached both take about 2 s. These stages
are applied one after another at the start of every reuse build.

Since v0.0.72-dev7 a stage of 1,000 files or more is staged in worker processes instead
(BUILD-REUSE-VERIFY-UNDER-CORES-72): threads of one Python process take turns at the
interpreter for every open, read and hash update, so with many small files they kept about
1.5 cores busy whatever their number (the v0.0.72-dev6 reuse of the CHIM world stage, 205,966
files, 12.7 GB). The worker processes are forked (nothing is imported again), one per core the
build may use, at most 32, 64 files per task; files with the same content still go one after
another to the same worker. The proof is the same: every placed file's bytes are hashed and
compared with the recorded SHA-256 before it is renamed into place, and one wrong file refuses
the stage (rebuilt, or the build stops) with every temporary made listed for the clean-up. In
pool mode the pool object is linked and the placed link checked once; only a missing or
damaged object is pooled again from the earlier run's file and checked again
(`AMIWIND_APPLY_POOL_CHECK=twice`: the pool object hashed first, then the link, the method
before). Measured on a sample of 30,000 of those files (1.87 GB, read from the build volume,
other work on the machine at the same time): 13.5-36.5 s on 8 threads, 2.7-4.4 s in worker
processes; the build's own time is measured by the next build. `AMIWIND_APPLY_THREADS=N` keeps
the threads (N of them); `AMIWIND_HASH_PROCESSES=N` sets the number of processes, `0` none.

The builder's own files in the run folder (its logs, profile, state and summary files, the
progress display and its temporary, the scratch folder, and the outer-hull verdicts its checks
write right after a stage while other stages run) are no stage's output: a stage running
beside them is still recorded as reusable (BUILD-PLAYER-VIEW-OUTER-HULL-UNDECLARED-72). A stage
recorded before an entry joined that list, whose only reason not to be reused was such
entries, is taken as reusable; its files, hashes and fingerprint are checked as for any other.

### Edits proven to change no output (v0.0.66-dev3)

Narrowed reuse cannot take a stage that ran the edited code, even when the edit changes nothing it makes. The
v0.0.66-dev3 line had three: the CHIM world stage (about 31 min) keyed a module imported under another local name in
`tools/chim/world.py` and new fields of the item state structures in `engine/aga/src/aw_state.h`, which it reaches only
through the target size probe of `tools/check_world_map_heap.py` (the probe names that structure behind a pointer); the
world scenery and world flora stages keyed two new rows of `unit_store.LEGACY_SOURCES` for other unit caches. For such
an edit the stage-key twin of `LEGACY_SOURCES` is `build_cache.PROVEN_EQUAL_SOURCES`: per stage, per file, the pairs
(recorded value, this checkout's value) of edits compared with what the stage makes of the file and shown to change
none of its outputs, with the proof written beside the entry (for the CHIM stage: the probe compiled for the target in
both trees gives the same 68 sizes, and the one value it reads of the header is the same). A stage whose key differs
only in its sources, and there only by such pairs, is reused; the plan says `its key changed only by edits proven to
change none of its outputs (PROVEN_EQUAL_SOURCES): FILES` (`proven` in the build state), and `--reuse-plan` says the
same. A pair holds only while both values are exactly these, so any further edit of the file keys the stage as before,
and the table counts in no key, so an entry re-keys nothing. A pair is added only with its proof, never to get past a
rebuild whose output may change. Tests: `tests/test_build_cache.py` `ProvenEqualSourcesTests`.

The same round found the creature models keyed on the whole interior creature list (`config/interior_creatures.json`):
a reworded reason text of one row re-keyed all 97 models, though a bake reads a row only for its method and for whether
it gives a reason and a source. The models stored before the edit are found again through `unit_store.LEGACY_SOURCES`
(`tests/test_creature_residents.py`).

## Reuse preflight

With `--reuse-from`, the builder checks the reuse plan before any stage runs:

- it compares the reuse source's recorded source tree (`source_sha256` in its
  `build-state.json`) with the checkout;
- it prints every stage that will not be reused, with its reason (the changed parts of
  its key) and the changed files that touch it, and one line on how many stages are
  reused; a plan that reuses nothing, or less than half of the reusable stages, prints a
  "check" line;
- a stage rebuilt for a source key change that no changed file explains, or only for
  files no output can depend on (the release file list, prose, tests), is a key that is
  too broad: the build stops before the first stage. `--accept-rebuild` builds anyway and
  says so.
- a stage rebuilt only because the pool scheduling modules (`tools/build_parallel.py`,
  `tools/stair_parallel.py`), `VERSION` or prose changed stops the build the same way
  (cause "scheduling or version only"). Their scheduling functions and pool sizing constants
  key no stage, so a key that still changes through them is either a real edit there (read
  the diff, then `--accept-rebuild` with the reason) or a key bug. A stage that writes the
  version into its outputs (the chim stage) is rebuilt for a `VERSION` change as before.
  Origin: the v0.0.45 release build redid about 30 minutes of work for a scheduling edit
  in `tools/build_parallel.py` (BUILD-REUSE-SCHEDULER-TOP-45).

`tools/build.py --reuse-plan OLD_RUN [--json FILE]` runs the same preflight alone, read
only, against OLD_RUN's own commands and game inputs: no game data read, about 10
seconds. The build itself also checks outputs, so it can only reuse fewer stages than the
plan says. Example: the first v0.0.35 development build against the v0.0.34 build printed
0 of 35 stages reused, 2 by policy, every other one explained by changed sources, game
inputs or settings.

The plan keys the stages in the environment the build would set (BUILD-REUSE-PLAN-ENV-36):
`tools/build.py --reuse-plan OLD_RUN [--json FILE] [-- BUILD OPTIONS]` takes the build
options after `--` when given, else the options OLD_RUN recorded (`build_argv` in its
`build-state.json`, recorded by every build from 20 October 2026), else the build defaults,
and prints which (`Stage environment: ...`). The build and the plan set that environment
through the same functions (`export_option_environment`, `export_converter_environment`).

## Reuse every earlier run

`--reuse-from RUN` reuses stages of exactly one earlier run. `--reuse-all-available`
looks every stage up in every earlier run of the workspace and takes it from the newest
run that can deliver it. The rule is the same: the checksum of exactly what a stage
reads; equal means reuse, different means run. Origin: the stopped v0.0.63-dev1 run had
26 passed stages, and they could not be combined with the stages of the v0.0.62 release
run (BUILD-UNIT-PREFLIGHT-63).

- **The stage index.** `WORKSPACE/cache/stage-index-v1.json` holds one row per passed
  stage of every run (run, stage, fingerprint, start time), read from the runs'
  `build-state.json`. A run whose state changed since is read again (one file status per
  run), so the lookup takes seconds. Every build writes it when it ends, passed or not:
  the stages a stopped run passed count too. `python3 tools/reuse_all.py index WORKSPACE`
  prints it.
- **The sources.** The runs holding at least one stage with its fingerprint now, newest
  first, and the two newest runs that passed any of the same stages (for narrowed reuse),
  at most eight; a `--reuse-from RUN` given with it is looked at first. Each is planned
  exactly as `--reuse-from` plans it: fingerprint, complete output record, every file's
  SHA-256, the files later stages replace there. A stage a newer run already delivers is
  not hashed again in an older one. Newest means the latest recorded start; a start is
  recorded to the second, and runs that started within the same second come in run name
  order, the later name first. Until v0.0.76-dev4 such runs came oldest name first, so
  the two newest runs could be two older ones and the newest run was not looked at
  (TEST-REUSE-RUN-READS-PASSED-OVER-ORDER-76).
- **Combining.** Each stage takes the newest run that delivers it, unless
  - an earlier stage it depends on comes from another run whose recorded outputs of that
    stage differ in a file the stage read (or differ in which files they hold, or the stage's
    record names no reads: [what the stage read](#an-earlier-stage-with-other-outputs-what-the-stage-read-v0076-dev4));
    the stage then takes the run its dependency comes from, or runs; or
  - a file it leaves to a later stage (replaced there in its own run) is not delivered by
    that later stage as this build takes it.
  The checks of a single source stay: a stage whose earlier stages ran again in this build
  is reused only if they wrote the same files again.
- **Minute one.** Before any stage runs, one line per stage: `reused from RUN`, or
  `rebuild: WHY`, and for a stage that bakes into a unit cache
  `CACHE: N of T units from the cache` (N: units stored under this build's key for that
  cache or an older key form it still looks up; T: the units one build looks up there, as the cache's entries show:
  its largest group of units under one key, bounded by the most units one build stored under one key, since every
  entry names the build that stored it. A table a build looks up once, such as the voice table, keeps one unit for each
  set of game files its key saw, each stored by another build; those are not units this build would bake again).
- **The stop.** The build stops in its first minute when a stage it rebuilds would bake
  again more than 5 % of the units its unit caches hold, or reaches a per-item bake with no
  cache (every item made again). `--allow-rebuild STAGE:REASON` (repeatable) lets that
  stage run; the reason goes into `build-state.json` (`stage_cache.minute_one`). The
  per-item bakes with no cache are listed in `tools/reuse_all.py` (`KNOWN_UNCACHED_BAKES`):
  the NPC standing models, the creature library and the arena fighters (moving onto the
  gallery and parts caches), and the actors' ground heights. `tests/test_reuse_all.py`
  fails on any new one.
- **A stage with no cache stops as a whole.** A stage that has no unit cache, whose key changed and whose earlier run
  took 10 minutes or more (`WHOLE_STAGE_LIMIT_SECONDS`, from the run's `build-profile.json`) would redo stored work, so
  the build stops. A stage whose unit caches give back at least 95 % of the units they hold (all but `REBAKE_LIMIT`,
  5 %) does not stop as a whole: its stored minutes were its unit bakes, which the caches deliver now. The 5 % rule on
  each unit cache still applies to it.
- **The check sees it too.** `tools/build.py --check` with `--reuse-from` or `--reuse-all-available` plans the stages
  as the build does in its first minute (every stage key, the reuse plan, the reuse preflight and, with
  `--reuse-all-available`, the unit-cache report) and fails with the same `STOP` lines when the build would stop
  there (`build.py unit_stop_check`, exit code 6; it prints `Check FAILED: the build would stop before its first
  stage` and, when it passes, `Reuse check (--check): passed (no reuse stop)`). It writes no run folder and no stage index. Before v0.0.66-dev2 the
  check only predicted the stages of the reuse run's own command, so it said "0 unexpected" while the build stopped
  on 16 stages of unit-cache stops. Tests: `tests/test_check_unit_stops.py`.

`python3 tools/reuse_all.py predict RUN --workspace WORKSPACE` is the read-only dry run:
RUN's stages keyed with this checkout and looked up in the index (an upper bound, no outputs
checked). Example: the v0.0.63-dev1 head's own stage keys, looked up in the 123 runs of the
development workspace, found 25 of 47 stages in earlier runs (all 25 in the stopped dev1
run, the newest); `--reuse-from` the v0.0.62 release run alone holds 24 of them.

The build server's development and release chains build with `--reuse-all-available`; the
`--reuse-from` run the request names is looked at first (docs/AW.md). A plain build does the
same by default when its workspace holds earlier builds, with these stops as notices (next section).

## Reuse earlier builds by default

A player who built AmiWind once can update the source (`git pull`) and build again in the same
build folder: only what changed is made again. A plain build (`./build.sh`, `build.cmd`, or
`tools/build.py` with no reuse option) in a workspace whose stage index holds earlier builds plans
its stages as `--reuse-all-available` does (above). Every rule of this page holds: a stage is taken
only when the checksum of exactly what it reads is unchanged, and every file it takes is checked
against its recorded SHA-256 (BUILD-OFFER-EARLIER-RUNS-67, since v0.0.67-dev3).

- **When.** None of `--reuse-from`, `--reuse-all-available`, `--no-reuse`, `--clean`,
  `--release-from-scratch`, `--no-profile`, `--dry-run` or `--recover-image-from` is given, and the
  stage index holds at least one earlier build that passed a stage. Release candidates and finals take
  it like development builds: the release kind changes no key. The start line says which:
  `Reuse of earlier builds: on (the default: N earlier builds in this workspace)`, or `off` with the
  reason. The modes that build nothing (`--plan`, `--versions`, the setup modes) are not affected.
- **Minute one.** The stage plan prints one line per stage as above: `reused from RUN`, or
  `rebuild: WHY` with the units its unit caches give back. For this build the stops (more than 5 % of
  a unit cache baked again, a per-item bake with no cache, a whole stage with no cache), and a rebuild
  the reuse preflight finds unexplained (a key too broad), are notices: `NOTICE STAGE: WHY; this build
  makes that again and goes on`. The build says what it makes again and why, and goes on; such a stage
  only costs its own time. Given explicitly, `--reuse-all-available` and `--reuse-from` still stop
  there, as the build server's chains need.
- **The question.** After the plan, in a terminal, the build asks once:
  `Found N earlier builds in this build folder: M of T stages can be reused unchanged. Reuse them? [Y/n]`.
  Enter or yes takes them; no plans the build again with no stage from an earlier build (every stage
  runs, their units still come from the workspace cache). With no terminal the answer is yes, printed
  after the question. With nothing to reuse there is no question. The answer and how it was given are
  recorded in `build-state.json` (`reuse_default`).
- **The notice.** When stages come from earlier builds, the build prints, at its start and again in
  its end summary and its build report: how many stages came from earlier builds and from which (each
  run with its version and date), how many units the stages it runs again take from the workspace
  cache, and the advice to build once from scratch in a new build folder if something in the game
  looks wrong or unstable: `./build.sh --clean --workspace ../amiwind-clean` (Windows:
  `.\build.cmd --clean --workspace ..\amiwind-clean`), with how long the last build of the workspace
  that ran every stage took (from its `build-profile.json`; "not known" when the workspace has none).
  The from-scratch build needs a new folder: `--clean` refuses a filled cache and never empties one.
  The same note is in `build-state.json` and `build-summary.json` (`reuse_default`).
- **Off for one build.** `--no-reuse` takes no stage from an earlier build: every stage runs, and
  their units still come from the workspace cache. `--clean` in a new workspace takes nothing from
  earlier builds at all.
- **The check.** `tools/build.py --check` plans the default build the same way, read only, and prints
  its notices, what the build would ask and the notice. Tests: `tests/test_reuse_default.py`.

## The pre-flight on every core, once per source tree

Before its first stage a build checks the workspace cache (every entry owned by the build's
user) and works out every stage key. Most of a key's cost is the stage source analysis: for
each stage script, the code it can reach, the data files that code names, the engine C files
by their use, the same in the older key forms, and the `AMIWIND_*` names the code reads. Both
ran on one core, and every build start ran them three times: the check before the request,
the build server's own check of the request, and the build itself
(BUILD-PREFLIGHT-SERIAL-REPEATED-66).

- **Every core.** The cache walk (`tools/build_preflight.py` `cache_problems`) hands each
  folder's own entries and each subtree three folders down to a process pool and joins the
  results in the walk's own order: the same counts and the same first entries as the serial
  walk. The stage source analysis (`tools/fingerprint_prefetch.py` `prepare_index`) first
  reads every Python module of the checkout once, spread over the pool, then works out each
  stage script in forked workers that inherit those modules, so no worker reads a shared
  module again. The pool has `--jobs` workers, capped by the cores the build may use;
  `AMIWIND_PREFLIGHT_JOBS=1` runs both in the build's own process (the serial method, kept).
- **Once per source tree.** The analysis is kept in `WORKSPACE/cache/preflight-analysis-v1/`,
  one file per source tree, and the next check or build of the same tree takes it. Its key is
  the SHA-256 of every file the analysis covers, the checkout folder, the key form, the
  analysing code and the Python version; any difference, and it is worked out again. Build
  options and environment switches are no part of it: they count in each stage key itself,
  which is always computed. The log says which it did:
  `Pre-flight: stage source analysis computed: ...` or
  `Pre-flight: stage source analysis taken from the check of <time> (<run>): ...`. A check
  writes this store; a `--plan` only reads it. The analysis of an earlier run's checkout (to
  compare a reuse source keyed by an earlier method) is kept the same way. The store keeps
  the 24 most recently used source trees and removes the rest itself; a damaged file is
  worked out again, and a store problem never stops a build.
- **The same keys.** The pool, the serial path and a stored analysis give the same answers,
  and an environment switch still changes the keys of the stages that read it
  (`tests/test_build_cache_prefetch.py`, `tests/test_build_preflight.py`).
- **The reuse plan's own work on every core** (BUILD-CHECK-ONE-CORE-66). The SHA-256 check of
  every file a build takes from an earlier run (116,024 files, 14.6 GiB for a v0.0.66 snapshot)
  runs on as many threads as the cores the build may use (its CPU affinity, capped by a
  container's CPU quota; at least 8, the method before, and at most 32), no longer on at most 8;
  the check waits on the disk as much as on the cores, so a container with fewer cores keeps its
  8 reads in flight. `AMIWIND_VERIFY_THREADS=N` sets the number. Since v0.0.72-dev7 a check of
  1,000 files or more runs in forked worker processes instead, as the staging of a reused stage
  does (BUILD-REUSE-VERIFY-UNDER-CORES-72): every file is still read whole and its SHA-256
  compared; on the 30,000-file sample above the check took 13.75 s on threads and 0.89 s in
  processes, with the same plan (`AMIWIND_HASH_PROCESSES=0`: the threads). The unit-cache report's
  key digests (one per unit cache a rebuilt stage reaches, each the code that cache's key
  hashes in this and the older key forms) are worked out on the pre-flight's worker processes,
  one cache key per task, no longer one after another; `AMIWIND_PREFLIGHT_JOBS=1` keeps them
  in the build's own process. Either way the answers are the serial ones
  (`tests/test_build_cache.py`, `tests/test_reuse_all.py`).

## Run names

A build's options can also come from a recipe file (`--recipe FILE`, schema `build-recipe-1`): the
options as named fields, the input files by SHA-256 and the build that checked it; `--save-recipe FILE`
writes the recipe of the build being run. The recipe record is in `build-state.json`,
`build-summary.json` and `image/build.json` and is never part of a stage key. See
[Build recipes](BUILD_RECIPES.md).


A build run folder is named

    YYYY_MM_DD_vX.Y.Z[-suffix]_<purpose>[-tryN]_<gitshort>

for example `2026_10_10_v0.0.35-dev1_full_901f8e9`: the host's date, the source's
VERSION (with its `-devN` or `-rcN` suffix), the purpose (`full`, `miniwind-<town>` with
`-debug` and `-quick` where they apply, `dry-run`, or the stage of a partial build), `-tryN`
when a run of that name already exists, and the source commit. The commit is read from
the checkout's git files, else from `--source-commit` or `AMIWIND_SOURCE_COMMIT` (an
exported source tree), else it is `nogit`. An explicit `--name` must contain the source
version; `--any-run-name` allows any name with a warning. The parts are recorded in
`build-state.json` (`run_name`). `tools/run_name.py` implements the scheme.

## Entry check

Every build first checks that it runs the code it was asked to build. A builder module
(from `tools/` or `src/`) loaded from outside the source tree being built, or any module
loaded from another AmiWind builder tree, stops the build with the module's name and file
(BUILD-IMAGE-STALE-PYTHONPATH-35: older container images put an old builder copy on
`PYTHONPATH`). Entries of `PYTHONPATH` that point into another builder tree are dropped
before any stage starts, so stage processes cannot load old code either; the build prints
which entries it dropped. Nothing else changes for a build without `--developer-mode`.

    python3 tools/build.py --check-entry [--working-version FILE] [--workspace WS] [--name RUN] [--json]

is the same check as a read-only command for anyone starting work on a checkout (seconds,
no game data): (a) the working version, (b) the source of every loaded builder module,
(c) the integration head, (d) the storage pool (exists, writable; hard links are not
probed by this read-only command), and with `--name` (e) the run name. Exit status 0 =
ok, 1 = refused. `tools/chimport.py run|cell|world` run the same check before any cell
(`--working-version`, `--accept-version-mismatch`); `run` prints it and passes the record
to its cells.

The working-version record is a JSON file such as
`{"working_version": "0.0.35-dev1", "integration_head": "6dcb10e"}`. It is looked up in
this order, the first that exists wins:

1. `--working-version FILE`;
2. the environment variable `AMIWIND_WORKING_VERSION` (a file path);
3. `WORKSPACE/../WORKING_VERSION.json` (the top folder of a shared build volume whose
   workspaces sit side by side);
4. `WORKING_VERSION.json` in the storage pool folder, then in its parent
   (`WORKSPACE/cache`).

No record found is a warning, not a refusal.

## Developer mode

`tools/build.py --developer-mode` (alias `--devmode`) runs the entry check before any stage
of a build and prints one block:

- (a) working version: the source `VERSION` must equal the record's `working_version`;
  a mismatch refuses the build unless `--accept-version-mismatch REASON` says why;
- (b) source: every loaded builder module comes from the source tree (refused otherwise);
- (c) integration head: when the record names one, the source must contain it
  (`git merge-base --is-ancestor`); not containing it refuses. Without a git program the
  checkout's HEAD read from its `.git` files proves the equal case, and an exported tree
  matches it against `--source-commit`; anything that cannot be checked is a warning;
- (d) storage pool: exists, writable by the build's user, and hard links work (a tiny
  probe file is linked and removed); otherwise a loud warning: outputs then stay in the
  run instead of being linked (a cache problem never fails a build);
- (e) the run name follows the naming rule above (a warning otherwise);
- (f) with `--reuse-from`, the reuse preflight summary (stages reusable, rebuilt,
  unexpected, keys too broad).

The result is recorded in `build-state.json` as `developer_mode`. `--working-version` and
`--accept-version-mismatch` need `--developer-mode`. `tools/entry_check.py` implements both.

## Fail fast

The image step runs its payload preflight as soon as the payload is staged (in
its first minute): every read-only payload check, in parallel, all errors listed
together, including the harvest catalogues the step will write later, planned
from the harvest source. `tools/build.py --check-payload RUN` runs it alone on a
failed run, so a fix can be checked in seconds without rebuilding.

## Hierarchical output hashes

Every stage's outputs form a tree (`tools/unit_tree.py`): **units** (one map, region,
room, head preview or catalogue file), grouped into **segments** (a town's maps, a
block of 100 open-world regions, the rooms, the character heads), and one **stage
hash** over the segment hashes. Each level's hash covers the level below, so two runs
compare a stage in one step and drill down only on a mismatch, to the segments and
units that differ. Logs, timing reports and memos (above) are left out. Since tree
schema 2 (v0.0.68 line) the memos are left out; a record whose stored tree schema 1
made is compared by a tree made again from its files (`unit_tree.tree_of`), so the
change rebuilds nothing. The tree is stored in every
stage's output record, used by the "wrote the same outputs" check, named by the reuse
audit ("census: 1 units differ (scene/census.txt changed)"), and recorded per segment
in the release reference checksums, so a build that differs from a release is told
which stage and which segments first differ. Measured on the v0.0.33 rc1 records:
world terrain (12,664 files, 5,067 units, 54 segments) builds its tree in 0.04 s and
compares in 0.1 ms.

The image step's packing is not split by segment. Each partition is one unit of the partition cache
(`tools/partition_cache.py`, BUILD-IMAGE-LAYOUT-WRITE-SLOWER-66): its key is every folder and file it holds in write order (each
file's size and SHA-256), its size, volume name and boot block, the writer's code and the settings it reads; a
partition with the key of a stored one is copied from it with its SHA-256 checked, and its check, readback and layout
gate receipts are the stored ones. The CHIM world volume is the one this serves: its files were the same in the
v0.0.66-dev9, dev10 and dev11 builds, while the boot partition holds the engine and the version-named icon, which
change with every build. Measured on the v0.0.66-dev11 inputs: the CHIM world volume 29.6 s written and stored, 4.5 s
taken from the cache; the boot partition 13.9 s written and stored, 6.8 s taken (not yet measured on a build of
v0.0.66-dev12). A partition is up to 2 GiB, so the
cache keeps the two most recently used entries of each partition name (about 7 GB for the boot partition and the CHIM
world volume) and removes older ones when it stores a new one. It is in the image pass cache folder and follows its
rule: development builds, and release builds only with `--allow-release-reuse`. There is no update of a stored
partition in place: the boot partition is written in sorted order, its first files are the engine binaries, and a
file whose size changes moves every block after it, so an update in place would be the whole write again (see
[Storage](STORAGE.md#how-the-partitions-are-written)).

## Selective rebuilds

`--rebuild-stage NAME[,NAME]` (with `--reuse-from`) runs the named stages again
although they could be reused. Nothing stale passes: every stage after them is
still decided by its key, and is reused only if the forced stages wrote the same
outputs as before; otherwise exactly the affected stages run. Forced stages are
recorded in the build state and listed by the reuse audit. Release candidates and
finals follow the same rules (`--release-from-scratch` turns reuse off).

`--rebuild-unit UNIT:NAME[,UNIT:NAME]` builds single stage units again although they
are cached (`interior-room:bmtemple`, `interior-room-chim:riac1a439e70`, `town-region:bm003`, `world-scenery-region:vf0123`,
or `UNIT:*` for every unit of that kind); the new result replaces the stored one.
`python tools/pass_cache.py list WORKSPACE/cache/image-passes [UNIT]` lists the stored
units with their names, keys, file counts and sizes. Units that read game data are
cached only when the build has an input lock (the game data identity); a unit whose
receipt does not survive a JSON round trip unchanged is never cached, so a cached unit
returns exactly what a built one would.

## Clean builds and public defaults

Reuse makes our own rebuilds fast, but it can also hide a problem that a first-time
user meets: a stage that passes only because an earlier build stored its result, or a
build that passes only with an input that is not in the source tree. Two switches,
both off by default, build the way a public user does. Neither changes a stage command
or a stage key; when given, the build receipt (`build-state.json`) records them.

`--clean` builds with nothing from an earlier build:

- `--reuse-from`, `--rebuild-stage`, `--rebuild-unit`, `--prerendered`,
  `--allow-release-reuse`, and caches or pools outside the workspace
  (`--storage-pool-dir`, the build config's `storage_pool_dir`, `--gallery-cache`,
  `--parts-cache`, `--gallery-seed-run`) are refused;
- the workspace cache (`WORKSPACE/cache`: the world terrain, CHIM unit, media,
  image-pass, stair-walk, NPC gallery and parts caches and the storage pool) must be
  empty or absent. A filled one is refused and never emptied: give a new
  `--workspace`. The caches fill during the build, as they do for a first-time user,
  so a clean build that stops is started again in a new workspace;
- environment variables that point the builder at another cache, pool or record
  folder (`AMIWIND_PASS_CACHE`, `AMIWIND_CACHE_FALLBACK`, `AMIWIND_STORAGE_POOL`,
  `AMIWIND_COST_HISTORY`, `AMIWIND_STAIR_RECORDS`) are ignored and listed;
- the start line says `CLEAN BUILD (--clean)`, and the receipt carries `"clean": true`
  with what the build started without (`clean_build`);
- the default reuse of earlier builds ([above](#reuse-earlier-builds-by-default)) is off.

`--public-defaults` refuses, before any stage, what a public user would not have, and
lists every refused option with its reason:

- `--override` and the retired flags ([experimental flags](EXPERIMENTAL_FLAGS.md#retired-flags));
- every `--allow-*` and `--accept-*` waiver;
- `--chim-regions @FILE` and `--chim-regions-status FILE` outside the source tree (the
  shipped sets, region names and files in the source tree, such as
  `docs/chim/cell-progress-reference.json`, are fine);
- every switch of [experimental flags](EXPERIMENTAL_FLAGS.md) at a value other than
  the builder's default.

The receipt carries `"public_defaults": true` with what was checked
(`public_defaults_check`).

### Before a release

Build once with `--clean --public-defaults` in a new workspace, on the release
commit: this is the from-scratch check. It shows that the release builds from the
source tree and the user's own game data alone. A stage that fails there and passes in
our cached builds is a release blocker, registered like any other bug.

## Stage hashes and reference checksums

Every build records, per stage, the hash of its outputs (the top of its unit tree,
without diagnostics and memos) in `build-summary.json`, so two
builds can be compared stage by stage even when the disk image wrapper differs.
A release's reference file, `checksums/v<VERSION>.json`, holds per game edition
those stage hashes, the per-file payload hashes and the drive hashes; the release
tooling writes it from the release build (`python tools/build_reference.py write
RUN`). At the end of a build the builder compares itself with the reference of
its VERSION and prints one line: no reference yet, a match with the official
release image, or how many stages match and which stage first differs. This is a
report only: it never stops or changes a build. The file holds hashes and the
build's own output names only, no game content and no local paths.

## End summary

The build's last section, "Reuse and reference", lists the stages reused and
rebuilt with their causes (a warning for any unexpected rebuild), the time reuse
saved, the cached-build note of a build that reused earlier builds by default
([above](#reuse-earlier-builds-by-default)), the stage hashes recorded, the reference
check and the payload preflight's result; the same figures are in `build-summary.json`.

## Largest unit

Target: no single unit takes more than **5 minutes** to rebuild at the release
worker budget. A unit over it is split into smaller keyed units. Steps that cannot
be split (the final disk layout and drive assembly, which depend on every file)
are kept as cheap as possible: they only copy and verify finished parts.

## Planned (v0.0.35 line)

- **One content store for every cache.** Two tables shared by every build and
  worktree: unit key to output hashes, and output hash to bytes, stored once,
  written atomically, never changed in place, with a size cap and least-recently
  used clean-up. The present caches (stage cache, pass cache, unit caches, asset
  pool, prerendered store) converge into it; each stays selectable until then.
  The same key giving different outputs in two builds is reported as a
  determinism or key bug.
- **Input check against the reference**: the game data hashes per edition, so a
  build can say before it starts whether the data files match a known edition.
- **Whole-image reproducibility**: FFS dates and volume stamps from the source
  (a fixed epoch), so the disk image itself can match byte for byte.

## Shared storage pool: store once

Disk images, stage outputs and packages used to be kept as full copies in
every run folder, every reused run, every prerendered entry and every package
folder. The shared storage pool keeps each file once, by its SHA-256, and puts
read-only hard links in those places instead.

* **One store.** The pool is the asset pool's object store,
  `WORKSPACE/cache/asset-pool-v1/objects/SHA[:2]/SHA` (`tools/file_cache.py`
  converter outputs, `tools/storage_pool.py` everything else). One content,
  one file, whatever stage, build or version made it.
* **No first copy either.** A file is stored by a hard link to its own inode,
  so pooling a run writes no bytes; the next file with the same content is
  replaced by a link and its own copy is freed.
* **Read-only.** Pooled files are made read-only; the builder's writers
  replace files (temporary name and rename), they never edit them in place,
  so a later build can never change bytes another run shares.
* **Verified.** A file is checked against its SHA-256 when it is pooled and
  whenever it is placed in a run; a damaged object is never linked and is
  replaced from a good copy.
* **Never across file systems, never as root, not on Windows.** There the
  pool cannot protect a shared file (or would add a copy), so nothing is
  pooled and builds behave exactly as before.

What uses it:

| Where | What happens |
| --- | --- |
| A passed development build | `tools/build.py --storage-pool auto` (default): when the build passed, its outputs, and the prerendered entries it stored, are pooled and linked back read-only; `profile/storage-pool.json` records files, links and bytes freed. `on` does the same for every build; `off` is for debugging only. Logs, profile and scratch are not pooled; an image the emulator was launched on is never shared. |
| `--reuse-from RUN --reuse-mode pool` | Reused stage outputs are linked from the pool (the old run's file is pooled by a link first), never copied. `copy` (default) and `hardlink` stay selectable. Linked files are read-only in every run sharing them. |
| Packages, extracted deliveries, older runs | `python tools/storage_pool.py adopt POOL FOLDER... --apply` pools any folder on the same volume (dry run without `--apply`). |

Played disk copies are never links: a copy the emulator writes to is an
ordinary copy (`storage_pool.place(..., link=False)`), made and removed by the
job that plays it.

Release candidates and finals are still built from scratch: the pool only
saves space, it never decides what is rebuilt.

```
python tools/storage_pool.py scan ROOT...            # duplicate bytes by content, by kind (read-only)
python tools/storage_pool.py adopt POOL FOLDER...    # what pooling would free (add --apply to link)
python tools/storage_pool.py stats POOL              # objects, and how many no run links any more
```

## One pool for several workspaces and the CHIMporter

The pool folder can be named, so several build workspaces and the CHIMporter
(`tools/chimport.py`, `docs/chim/CHIMPORT.md`) share ONE pool: a file any of
them stored is stored once for all of them. The folder is chosen in this order:

1. `--storage-pool-dir DIR` (`tools/build.py` and `tools/chimport.py`);
2. the build config key `storage_pool_dir` (`--build-config FILE`; a relative
   path is relative to the config file);
3. the environment variable `AMIWIND_STORAGE_POOL`;
4. the default, `WORKSPACE/cache/asset-pool-v1` (unchanged when nothing is set).

Naming a pool changes no stage key: the pool is a content-addressed store, so a
named pool gets the same location token in the stage fingerprints as the
default one, and `AMIWIND_STORAGE_POOL` is not a stage input.

The CHIM unit cache (`WORKSPACE/cache/chim-units`) counts the same way for every stage that
names it (`build_cache.CONTENT_ADDRESSED_FOLDERS`): the chim stage and the CHIM rooms stage
(chim-interiors) share it, and each of its units is keyed by its own fingerprint and code key
(CHIM-INTERIORS-REUSE-MISS-48).

Hard links need the pool on the same file system AND the same mount as the
run (two container mounts of one disk are still two mounts). The builder checks
this once per build by linking a probe file. When it cannot link, it prints one
loud warning, records it in the build state (`storage_pool`) and in
`profile/storage-pool.json`, and copies instead: reused files are copied
(`--reuse-mode pool` and `hardlink` fall back to `copy`) and outputs are not
pooled (pooling would add a copy). The build never fails because of the pool.

```
python tools/build.py --storage-pool-dir /pool/shared ...          # this build
AMIWIND_STORAGE_POOL=/pool/shared python tools/build.py ...        # every build of this shell
python tools/chimport.py run ... --storage-pool on --reuse-mode pool --storage-pool-dir /pool/shared
python tools/build_gc.py plan VOLUME --pool /pool/shared           # the collector sees a named pool too
```

## Garbage collector: one retention policy

`tools/build_gc.py` is the one collector for build workspaces, the pool and
job scratch. It applies the same rules everywhere:

| Decision | Items |
| --- | --- |
| kept: pinned | release and release-candidate references, maintainer pins (`WORKSPACE/cache/pins.json`, edited with `build_gc.py pin` / `unpin`) |
| kept: reuse source | the newest passed run of every build line (version, builder type and recipe) |
| expires: age | a run of a release series older than the newest three (`--keep-series`, default 3: the line being built and the last two releases with their dev builds), whatever its line, unless it is pinned or still building; `--keep-series 0` turns the rule off |
| kept: active | runs still building; items whose owning job is still active; build caches whose use is not recorded per entry |
| kept: in use | unit cache entries and reuse keys used or written within the grace period (`--grace-days`, default 14), or used or written by a named run (below) |
| expires: unused | unit cache entries and reuse keys used and written only before the grace period and by no named run, with their sidecar files and the shared files no kept entry names |
| expires | run folders, played or smoke copies, package and extraction scratch and test workspaces whose owning job is done; scratch left in a finished run; pooled objects that no kept reuse key (or CHIMport cell manifest key) names and that nothing outside this plan's expiring items links; pool temporaries older than a day |
| unregistered | anything without an owner: reported with its size, never deleted |

### Unit cache ageing

Every read of an entry of the CHIM unit cache (`cache/chim-units`), the image
pass and unit cache (`cache/image-passes`) and the world terrain cache
(`cache/world-terrain-v1`) writes one line to that cache's use log
(`.provenance/reuse.jsonl`: when, which key, which run), and every entry
records the run that wrote it (`tools/cache_provenance.py`). The collector
reads those records:

- **Named runs** are the kept runs and, for each stage a kept run carries, the
  run where that stage last really ran (the stage record copied into
  `profile/manifests-ran/`). A reused stage's outputs came from the units that
  run used, so those units stay as long as the kept run does.
- An entry is **kept** when it was used or written within the grace period, or
  when a named run used it (its line in the use log) or wrote it (its
  provenance). Otherwise it **expires**, with its sidecar file; the shared
  files of a unit cache (`NAME/files/`) go only when no kept entry names them.
- Entries a named run may have written but whose writer is not recorded are
  kept.
- **Kept whole**, because their use is not recorded per entry or they are
  records rather than a cache: the frame heap results (`chim-units/heap`,
  `image-passes/chim-frame-heap`), the stair walk records
  (`image-passes/stair-walk*`), the partition cache (it keeps its own most
  recently used), the NPC gallery cache, and the reuse keys read without a use
  line (`chim-unit`, `chimport-cell`, `chim-ocean`). A cache without a use log,
  or a sub-cache holding a file outside its usual form, is kept whole too.
- The pool's reuse keys of `sound`, `video`, `mwscript` and `npc-resident-v2`
  age the same way; a pooled object only expired keys name expires in the same
  plan.

A sub-cache in which nothing was used or written within the grace period is
marked **dormant** in the plan. That happens when the builds take a stage by
stage reuse rather than from its unit cache. `--grace-days 0` turns the
ageing off.

### What the plan also reports

- **Each pool:** its objects and bytes, the bytes the kept set alone needs
  (the objects that kept runs, kept caches or kept reuse keys link or name),
  what expires in this plan, and what only items that are not kept hold.
- **The retire order:** the runs that are not kept (expired and unregistered
  ones), in the order that frees the most when each run goes together with
  every run before it, pooled objects included.
- **The use-log trim:** for each use log, the lines older than the grace
  period and of no named run, with their bytes. The cutoff and the named runs
  are in the JSON, so the lines can be moved to an archive. The collector
  never edits a log.

With `--json FILE`, every expired path, one per line, is written to
`FILE.expired-paths.txt` beside the plan, and the plan names that file. A
unit cache row gives its entry count and a sample rather than every path.
The plan, its JSON and that list are reports of one moment: they authorise no
deletion, by the collector or by hand, and `--delete` is closed in this release
(see below).

Owners come from a registry file (`--registry FILE`):
`{"items": [{"path": ..., "owner": ..., "purpose": ..., "state": "active"|"done"}]}`.

Sizes are what deletion really frees: a file shared by hard links counts only
when every one of its links is in the deletion set, so deleting an old run
whose files the pool and a newer run still link frees almost nothing, and the
plan says so.

The collector is a dry run, and in this release only a dry run: `--delete`,
with or without `--item PATH` or `--items-file FILE`, is refused before
anything is planned or changed (exit 2, nothing deleted), and so is a call of
its deletion from another tool. A review found the deletion unsafe: it removed
each path by its path after the plan, so a run folder replaced at that path in
the meantime (a new run, building) was deleted in place of the one planned. The
deletion comes back once it removes only what the plan checked. Until then
nothing is deleted, and a plan or its list is no ground for a deletion by hand
either: a path they name can hold something else by the time it is read.
The review planned a superseded passed run of a finished job, moved that run
aside and started a new run at the same path; the old list still named the
path, a fresh plan kept it (still building), and a deletion by hand from the
old list would have removed the new run.

```
python tools/build_gc.py plan VOLUME_OR_WORKSPACE... [--registry FILE] [--grace-days 14] [--jobs N] [--json plan.json]
python tools/build_gc.py pin WORKSPACE build/RUN --kind rc --reason "release candidate reference"
```

## Pruning the cache to the kept runs

The caches only grow: a build adds entries and nothing takes the old ones
away, so removing old run folders frees only part of the space they held.
`tools/cache_prune.py` keeps exactly the cache entries the run folders still on
disk use and lists everything else. It uses the collector's use-log ageing
(above) with every run folder kept and a short grace period, writes the list to
a file, and proves that nothing a kept run uses is on it. Removing what it lists
is closed in this release (see `--apply` below), and the list is a report that
authorises no removal by hand either: what is at a listed path can change after
the list is made. Run folders are never touched, so every stage a kept run can hand
to a later build stays as it is.

- **Kept runs** are every run folder under `WORKSPACE/build` (`--keep-runs`
  names fewer). **Named runs** are the kept runs and, for every stage a kept run
  carries, the run where that stage last really ran.
- An entry of the CHIM unit cache, of an expansion module's unit cache, of the
  image pass cache or of the world terrain cache is **kept** when a named run
  used it (its line in the use log) or wrote it (its provenance), or when it was
  used or written within `--grace-days` (default 2). An entry written while a
  named run ran, whose writer is not recorded, cannot be attributed: it is kept
  and counted.
- **Listed**: every other entry of those caches with its sidecar files; a shared
  file of a unit cache that no kept entry names; the pool's reuse keys of
  `sound`, `video`, `mwscript` and `npc-resident-v2` that no named run used or
  wrote; pool objects that no remaining reuse key names and that only the pool
  links; pool temporaries older than a day.
- **Kept whole**, counted with their bytes: caches without a use log (the NPC
  gallery), the frame heap results, the stair walk records, the partition cache,
  the reuse keys read without a use line, and the files at the top of the cache
  folder.

| Run | What it does |
| --- | --- |
| dry run (the default) | Prints, per cache, the entries kept and listed and the bytes the list frees (a hard-linked file counts only when every one of its links goes). Writes the list (`--list FILE.list.gz`: one header line, then one path per line, relative to the cache folder) and `FILE.summary.json`, then verifies the list. Removes nothing. |
| `--apply LIST` | Closed in this release: refused before anything is read or changed (exit 2, nothing removed or moved), with or without `--move-to DIR`, and so is a call of the apply from another tool. A review found the removal and the move unsafe: a path was removed by its path after its last look, and a move replaced a file already at its target and then removed the path. The apply comes back once both remove or move only what was checked. The dry run and `--verify` are unchanged. |
| `--verify LIST` | Reads the use logs again and checks that no entry a named run used is on the list, nor a shared file or pool object such an entry names, nor (in a sample) an entry a named run wrote; that every one of them resolves on disk; and that none that resolved at the dry run is missing now. It reports the same for the newest kept run and the runs its stages came from: the units its stages would read again if they ran. Exit 1 on any conflict. |

```
python tools/cache_prune.py out --list prune.list.gz       # dry run and verify; nothing removed
python tools/cache_prune.py --verify prune.list.gz
```

## Free disk space

A workspace grows with every build: each run keeps its folder, and the caches
keep every entry they ever stored. Nothing is removed on its own, so a builder
who builds every release fills the disk over a few weeks (BUILD-CACHE-NO-RETENTION-55).

* **The warning.** When the disk the workspace is on is 80 % full or more, the
  build prints a `[disk] WARNING` line before the first stage, with the
  collector command for that workspace (`AMIWIND_FILL_WARN_PERCENT` sets the
  percent). It never stops a build; too little room for the build itself is the
  separate free-space refusal of the preflight.
* **What to run.** `python tools/build_gc.py plan WORKSPACE` lists every item
  with its decision and the bytes deleting it would really free. Runs of the
  release series older than the newest three expire (the line you build and the
  last two releases with their dev builds), so their pool objects are freed with
  them; pin a run you want to keep (`build_gc.py pin`).
* **Deleting.** Closed in this release: `--delete` is refused (exit 2, nothing
  deleted; see [the collector](#garbage-collector-one-retention-policy) above),
  and the plan is a report that authorises no deletion by hand either. Pinned, running and
  unregistered items are never listed as expired. A run's files are mostly links
  into the shared pool: deleting old runs frees little until the next plan
  expires the pool objects only they used.
* **The cache alone.** `python tools/cache_prune.py WORKSPACE` keeps exactly the
  entries the run folders still on disk use and lists the rest (see
  [Pruning the cache to the kept runs](#pruning-the-cache-to-the-kept-runs)).

```
python tools/build_gc.py plan out                         # what has expired: a report, nothing deleted
python tools/build_gc.py plan out --json gc-plan.json     # the same list as JSON
python tools/build_gc.py pin out build/RUN --kind owner --reason "keep this one"
```

## Work pool: leased workspaces

Instead of each job keeping its own volume or folder, jobs lease a workspace
from ONE shared work pool (`tools/work_pool.py`):

* **A lease names its owner, purpose, quota and expiry.** It is granted only
  while the quotas of all live leases plus the new one fit the pool's
  capacity minus its reserve: a job that does not fit waits for a lease, it
  cannot fill the machine.
* **Inputs and outputs come by hard link from the content pool**
  (`work_pool.py link`, `storage_pool.place`). Bytes shared with the pool or
  another workspace do not count against the quota; only bytes the
  workspace alone holds do.
* **Over quota pauses the job, not the machine.** `work_pool.py enforce`
  marks a lease over quota and runs `--on-over-quota CMD` once for that lease
  (for example a command that pauses the job's container, with `{container}`,
  `{owner}`, `{id}`, `{path}`, `{used}`, `{quota}` filled in); a lease back
  under quota is active again.
* **Returned and expired leases are listed as expired.** The job returns its
  lease when it ends (`work_pool.py return`); `build_gc.py plan --work-pool ROOT`
  treats live leases as active owners and returned or expired ones as done,
  so their workspaces are listed as expired under the same rules. The plan is a
  report: it authorises no deletion, and the collector's deletion is closed in
  this release.

```
python tools/work_pool.py init ROOT --capacity 400 --reserve 40      # GB
python tools/work_pool.py lease ROOT --owner JOB --purpose TEXT --quota 60 --hours 12 [--container NAME]
python tools/work_pool.py usage ROOT
python tools/work_pool.py enforce ROOT --on-over-quota "CMD {container}"
python tools/work_pool.py return ROOT LEASE
python tools/build_gc.py plan --work-pool ROOT
```

Tests: `tests/test_storage_pool.py` (store once, read-only links, verified
placement, played copies, dry run, duplicate scan),
`tests/test_build_gc.py` (retention keys, pins, owners, dry run, hard-link
aware sizes, the deletion refused), `tests/test_work_pool.py`
(leases, admission, quota from unique bytes, per-job pause, collection) and the pool reuse mode in
`tests/test_build_cache.py`.
