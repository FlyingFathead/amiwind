# BUILD-TMP-SCRATCH-33: Builder stages build, load or store files in the system temp directory

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 9 October 2026, in v0.0.33-dev, a report (time not recorded) |
| Status reason | Fixed in v0.0.33; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the maintainer, on 9 October 2026, time not recorded, in v0.0.33 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | builder stages calling tempfile with no directory (zone_sim, prepare_video, import_town) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 9 October 2026, in v0.0.33-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.33 |
| Severity | high: /tmp in the build container is a noexec, RAM-backed tmpfs: code loaded from it fails and gigabytes stored there exhaust memory. |
| Family | Builder breaks and reproducibility (`builder-from-scratch`) |

<!-- END GENERATED FACTS -->

_Last updated with AmiWind v0.0.56 (30 October 2026)._

<!-- contents start -->
## Contents

- [Status: 9 October 2026](#status-9-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 9 October 2026

Fixed in source on v0.0.33-tmp-audit, not shipped at the time of writing.

Provenance: raised by the maintainer after CHIM-ZONE-TMP-NOEXEC-33 (a question whether /tmp is a sound place for scratch); audit of
tools/, src/, the build scripts and the CI workflow at the v0.0.33-dev1-build head.

## Symptom

None of its own beyond [CHIM-ZONE-TMP-NOEXEC-33](CHIM-ZONE-TMP-NOEXEC-33.md): a stage that loads code from
`/tmp` stops in the build container. The same habit would also put large files in memory.

## Where

Builder stages that called `tempfile` without a directory (the system temp directory). Audit table:

| Use | Class | Result |
| --- | --- | --- |
| tools/chim/zone_sim.py: host shared object built and loaded | (a) executes code | scratch folder (already moved by CHIM-ZONE-TMP-NOEXEC-33; now the shared helper); the unused `library_in_temp` removed |
| tools/prepare_video.py: raw RGB frames and PCM of a movie (up to about 3 GB) | (b) large | scratch folder |
| tools/prepare_world_ui.py: terrain survey arrays and map image | (b) large | scratch folder |
| tools/import_town.py: pickled town context for the region pool | (b) large | scratch folder |
| tools/build_parallel.py `captured`: stdout of each pool item | (b) unbounded log text | scratch file |
| tools/build_aga.py, build_versions.py, check_world_map_heap.py, collision_bsp.py, prepare_area.py, prepare_intro.py, prepare_media_assets.py, prepare_npcs.py | (c) small, nothing executed from them | unchanged, audited by name and count in the test |
| tools/run_tests.py: test worker plan, event and log files | (c) small | unchanged |
| tools/fsuae_headless_probe.py: fixed `/tmp` paths in its own throwaway worker container | (c) diagnostic | unchanged |
| .github/workflows/source-check.yml: tools installed under `$RUNNER_TEMP` | (c) hosted CI runner, not the build container | unchanged |
| tools/compare_bsp_trials.py, gallery_cache.py, music_catalogue.py, optimize_world_maps.py, package_opening.py, fetch_*.py, release.py, setup_windows.py and others | next to their destination (`dir=`) | already correct |

## How it happened

Python's `tempfile` defaults to the system temp directory, and nothing in the builder named a better place.
In the build container `/tmp` is a size-limited, RAM-backed tmpfs that Docker mounts noexec.

## Why it was not caught

Developer machines and the hosted CI have an ordinary, executable, disk-backed temp directory. The video
stage was only fast enough on short movies to stay under any limit.

## Reproduction

Start the build container with `--tmpfs /tmp` and run any stage from the table's classes (a) or (b).

## Repair

`tools/build_scratch.py`: one scratch folder per use under `AMIWIND_SCRATCH` (the builder sets it to
`RUN/scratch` for every stage it starts, serial and parallel; a value set by the caller wins), else a
`.scratch` folder next to a caller-given path, else `out/scratch` in the checkout. The folder is removed after
success and kept after a failure for inspection. The class (a) and (b) uses above call it.

## Verification

`tests/test_build_scratch.py`: unit tests of the helper (root order, cleanup, keep on failure, a program written
there can run, both stage launchers pass the environment) and a static test over `tools/` and `src/` that fails
on any `tempfile` call without `dir=` or a `/tmp` string outside the audited list, on a stale audited list, and
on `/tmp`, `mktemp` or `TMPDIR` in the build scripts. `test_gate_builds_its_library_under_the_output_folder_not_tmp`
and `test_gate_follows_the_run_scratch_folder` (tests/test_chim_zone_sim.py).

## Prevention

Builder code never uses the system temp directory for anything it executes or that can grow: it asks
`build_scratch`. The static test is the guard; a new small use must be argued for in its audited list.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.33 (3ad3264): tools/build_scratch.py replaces the system temp directory; static test fails on new unaudited uses; tests/test_build_scratch.py.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Builder breaks and reproducibility (`builder-from-scratch`). The repository builder builds the whole game from the user's own data with no private step, byte for byte the same each time. See [families](README.md#families).

- [ACTOR-AUDIT-APPENDED-TABLES-66](ACTOR-AUDIT-APPENDED-TABLES-66.md): The actor record audit read a creature's animation table appended to the humanoid table as a plain one, so the skeletons, goblins, dremora and others counted as playing no animation
- [ACTOR-AUDIT-ORDER-32](ACTOR-AUDIT-ORDER-32.md): The actor audit lists Canonical owner omits errors in set order
- [ACTOR-VERDICT-RING-CACHE-GROWS-72](ACTOR-VERDICT-RING-CACHE-GROWS-72.md): The actor verdict keeps the original's cut sections for every candidate it judges, so a run that judges many candidates of one model grows by about 0.9 GiB per judgement until it runs out of memory
- [AW25-08](AW25-08.md): Area build aborted on exterior window assets reused indoors
- [AW25-09](AW25-09.md): Image stage rejected the world/journal receipt after terrain
- [BUILD-ACTOR-CONTACT-CALL-32](BUILD-ACTOR-CONTACT-CALL-32.md): Builder actor-contact stage calls convert() with the wrong arguments since v0.0.27
- [BUILD-ACTOR-CONTACT-REGRESSION-38](BUILD-ACTOR-CONTACT-REGRESSION-38.md): Full dev3 rebuild rejects116 previously grounded actors
- [BUILD-ACTOR-MODEL-UNSUPPORTED-48](BUILD-ACTOR-MODEL-UNSUPPORTED-48.md): A Balmora build-speed measurement stopped on Unsupported actor model
- [BUILD-CACHE-NO-RETENTION-55](BUILD-CACHE-NO-RETENTION-55.md): The build cache keeps every entry forever: about 603 GB nothing recent uses
- [BUILD-CHIM-CELLS-PRIVATE-LIST-47](BUILD-CHIM-CELLS-PRIVATE-LIST-47.md): The releases' CHIM cell list was not in the source tree; public builds had no CHIM exterior cells
- [BUILD-CHIM-EARLY-CHECK-POOL-55](BUILD-CHIM-EARLY-CHECK-POOL-55.md): The chim stage's early frame checks forked a worker pool of their own outside the stage's memory allowance
- [BUILD-CHIM-VIS-VARIANT-SORT-42](BUILD-CHIM-VIS-VARIANT-SORT-42.md): CHIM world visibility step stops on mixed variant keys (model numbers beside terrain tile variants)
- [BUILD-COMBAT-TEXT-SHADOW-61](BUILD-COMBAT-TEXT-SHADOW-61.md): The image step stops in its combat data part: a new local variable shadowed the stage's text helper
- [BUILD-DIAGNOSTIC-PALETTE-38](BUILD-DIAGNOSTIC-PALETTE-38.md): Lava diagnostic mixes conversion and runtime palettes
- [BUILD-DIRECT-START-CELL-CHIM-64](BUILD-DIRECT-START-CELL-CHIM-64.md): A MiniWind direct start by cell stops the image step on a CHIM image
- [BUILD-DISK-NEED-UNKNOWN-52](BUILD-DISK-NEED-UNKNOWN-52.md): A public build can die halfway when the disk fills: the only space check runs once at the start, against a fixed 20 GiB, not what the release really takes
- [BUILD-FINALIZE-SCENE-31](BUILD-FINALIZE-SCENE-31.md): Image finalisation stops on an undefined name before media staging
- [BUILD-FINALIZE-TORCHTEST-32](BUILD-FINALIZE-TORCHTEST-32.md): The image step fails at its very end: finalize_image uses an undefined torch test report
- [BUILD-FLAGS-MARK-SILENT-REFUSAL-66](BUILD-FLAGS-MARK-SILENT-REFUSAL-66.md): A build start is refused without a reason when the build options come from a file that begins with a byte-order mark
- [BUILD-FLORA-BSP-BYTES-38](BUILD-FLORA-BSP-BYTES-38.md): Exterior flora BSPs exceed the storage budget during the full build
- [BUILD-GUARD-BLIND-NO-CGROUP-55](BUILD-GUARD-BLIND-NO-CGROUP-55.md): Without a container memory limit the build's memory guard, its alarm and every pool's memory governor saw no memory at all
- [BUILD-HEAP-RECEIPT-TUPLES-32](BUILD-HEAP-RECEIPT-TUPLES-32.md): The image step refuses its own final heap receipt (tuples against lists)
- [BUILD-INVENTORY-PALETTE-41](BUILD-INVENTORY-PALETTE-41.md): Inventory icons and metadata stop the sky palette image pass
- [BUILD-LAVA-TERRAIN-BUDGET-38](BUILD-LAVA-TERRAIN-BUDGET-38.md): Detailed lava terrain exceeds region storage budget
- [BUILD-LAYER-DATA-MWAD-SHADOWED-64](BUILD-LAYER-DATA-MWAD-SHADOWED-64.md): The Bloodmoon layer data stage stops with mwad is not a package in a MiniWind build
- [BUILD-LIGHT-THREADS-32](BUILD-LIGHT-THREADS-32.md): ericw light is not byte-reproducible with more than one thread
- [BUILD-MEMNEED-STALE-HISTORY-72](BUILD-MEMNEED-STALE-HISTORY-72.md): The first-minute memory check takes the largest figure a build folder ever measured, so after the outdoor world stage's memory fix it still reports about 25 GiB for it and a low-memory mode
- [BUILD-MERGED-MASTER-IN-CHECKOUT-66](BUILD-MERGED-MASTER-IN-CHECKOUT-66.md): The merged master of the selected game files is written into the source checkout's out folder also when --workspace names another folder; with a read-only checkout the build stops at its room grounding check before the first stage
- [BUILD-MINIWIND-SEYDA-COMPILE-42](BUILD-MINIWIND-SEYDA-COMPILE-42.md): A CHIM MiniWind of another town stops at its bsp stage: it compiles the whole Seyda Neen town, which exceeds the BSP29 node limit
- [BUILD-MINIWIND-SEYDA-KELP-INDEX-54](BUILD-MINIWIND-SEYDA-KELP-INDEX-54.md): A Seyda Neen MiniWind can never pass: the chim-town-seyda stage stops because the kelp additions need the original scenery index, which a MiniWind plan does not build
- [BUILD-MODULE-STORE-CHECK-RACE-69](BUILD-MODULE-STORE-CHECK-RACE-69.md): The check after one expansion world stage read another expansion stage that was still being written and stopped the build
- [BUILD-NO-OVERLAY-32](BUILD-NO-OVERLAY-32.md): The builder has no engine-overlay command; dev measurements used a private script
- [BUILD-NOT-FROM-SCRATCH-32](BUILD-NOT-FROM-SCRATCH-32.md): Five releases shipped without the public builder being able to build them from scratch
- [BUILD-NPC-GALLERY-SKIPPED-DEV-42](BUILD-NPC-GALLERY-SKIPPED-DEV-42.md): Development and playtest builds leave out the NPC gallery to save build time
- [BUILD-NPC-RECIPES-COLLIDE-59](BUILD-NPC-RECIPES-COLLIDE-59.md): Image step refuses the residents' recipe file written by several stages
- [BUILD-NPC-RECIPES-PER-CELL-59](BUILD-NPC-RECIPES-PER-CELL-59.md): Residents' recipe table held for the whole island instead of per cell and room
- [BUILD-OOM-DEGRADE-NOT-DIE-54](BUILD-OOM-DEGRADE-NOT-DIE-54.md): A worker killed for memory broke its stage's pool and failed the whole build
- [BUILD-PALETTE-RACE-32](BUILD-PALETTE-RACE-32.md): Census and world flora assets can run together on the same palette file
- [BUILD-PALETTE-RAMP-PILLOW-VERSION-75](BUILD-PALETTE-RAMP-PILLOW-VERSION-75.md): A full build with a newer Pillow stops in the image stage after many hours: the scene palette lacks the ice ramp
- [BUILD-PATH-IN-PAYLOAD-32](BUILD-PATH-IN-PAYLOAD-32.md): A shipped sky file contains the folder the build ran in
- [BUILD-PLAYER-BODY-BUDGET-FALLBACK-39](BUILD-PLAYER-BODY-BUDGET-FALLBACK-39.md): Player body fitting stops before trying smaller meshes
- [BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75](BUILD-PREFLIGHT-BEFORE-AUTOINSTALL-PYFFI-75.md): A first build with --autoinstall stops at once: the early checks read model files with a package the setup has not installed yet
- [BUILD-PRESENTED-DATA-NO-WAIT-67](BUILD-PRESENTED-DATA-NO-WAIT-67.md): With the presented data folder on, the CHIM world stage did not wait for the stage that makes the folder it reads
- [BUILD-QCC-PATH-008](BUILD-QCC-PATH-008.md): Image assembly was given the QCC source directory as its compiler
- [BUILD-READINESS-MISSES-PLAN-WAIVERS-68](BUILD-READINESS-MISSES-PLAN-WAIVERS-68.md): The release readiness block does not list the Solstheim test route's options
- [BUILD-REGION-NO-LAND-PRESENTED-67](BUILD-REGION-NO-LAND-PRESENTED-67.md): The CHIM region land checks refused every cell without a LAND record, which Mournhold's presented districts are by design
- [BUILD-RELEASE-READINESS-HIDDEN-41](BUILD-RELEASE-READINESS-HIDDEN-41.md): A development build did not say what a final would refuse: dev5 passed with a waiver, an accepted plant loss and no NPC gallery
- [BUILD-ROOM-SHELL-WRITER-UNPINNED-48](BUILD-ROOM-SHELL-WRITER-UNPINNED-48.md): The room shell form writes its conversion report without pinned encoding and line ends
- [BUILD-SEYDA-HULL2-32](BUILD-SEYDA-HULL2-32.md): From-scratch builds stop at the Seyda Neen full-town map (hull 2 clipnodes over the limit) since v0.0.28
- [BUILD-SEYDA-REPORT-HOST-PATHS-35](BUILD-SEYDA-REPORT-HOST-PATHS-35.md): The converted Seyda Neen region table report (seyda-regions.json) shipped absolute build paths
- [BUILD-STAGE-KEY-NPC-MODULE-53](BUILD-STAGE-KEY-NPC-MODULE-53.md): The CHIM and town stages are keyed on the whole of src/mwad/npc.py, so a change to four NPCs in outfit() re-keys the CHIM world (22 of 43 stages, about 7 hours)
- [BUILD-TESTS-UNLISTED-48](BUILD-TESTS-UNLISTED-48.md): Seven test files of the v0.0.48 fix branches were not on the release list, so no gate ever ran them
- [BUILD-TORCH-CREATURE-RESIDENT-42](BUILD-TORCH-CREATURE-RESIDENT-42.md): Image step stops in the torch guard on Vivec, an interior creature resident placed as an NPC entity
- [BUILD-VERSION-HEADER-RACE-61](BUILD-VERSION-HEADER-RACE-61.md): An engine build can stop on the warning that the generated CHIM version header is shorter than expected
- [BUILD-WORLD-LAYOUT-DRIFT-32](BUILD-WORLD-LAYOUT-DRIFT-32.md): The world region layout depends on the town maps, so a from-scratch build lays out a different world
- [BUILD-XDFTOOL-ARGMAX-32](BUILD-XDFTOOL-ARGMAX-32.md): The image step fails at the end: xdftool argument list too long
- [CHIM-FRAME-ALONE-FLAMES-48](CHIM-FRAME-ALONE-FLAMES-48.md): A town frame map read alone stops in its flames step: the frame-alone world holds its frames by index, the flames lookup walked them as a list
- [CHIM-IMAGE-OPTIMIZER-RECEIPT-33](CHIM-IMAGE-OPTIMIZER-RECEIPT-33.md): A pure CHIM image stops at the final heap gate: frame maps and removed legacy maps differ from the optimizer receipt
- [CHIM-LAVA-DUPLICATE-VERTEX-40](CHIM-LAVA-DUPLICATE-VERTEX-40.md): Float32 duplicate vertices falsely fail lava surface coverage
- [CHIM-OCEAN-ROUTING-UNNAMED-41](CHIM-OCEAN-ROUTING-UNNAMED-41.md): The world-terrain stage refused ocean routing cells without naming a cell or which rule failed
- [CHIM-ROOM-SHELL-ACTORS-EARLY-48](CHIM-ROOM-SHELL-ACTORS-EARLY-48.md): The scene stage actor check measured residents of shell rooms, which have no collision until the image: 110 refused
- [CHIM-SOL-TEST-MASTERS-NOT-IN-FOLDER-68](CHIM-SOL-TEST-MASTERS-NOT-IN-FOLDER-68.md): The Solstheim test frames stop at once: the stage reads the build's whole master list, which its own test data folder does not hold
- [CHIM-SOL-TEST-TWO-CHIMSOL-STORES-68](CHIM-SOL-TEST-TWO-CHIMSOL-STORES-68.md): A Solstheim test image stops in its image step: the test frames and the Solstheim build module both make the same store
- [CHIM-VISIBILITY-APRON-SCOPE-41](CHIM-VISIBILITY-APRON-SCOPE-41.md): Fixed stronghold visibility rejects regional aprons
- [CHIM-VIVEC-FRAME-WIDE-41](CHIM-VIVEC-FRAME-WIDE-41.md): Vivec's CHIM frame owns a 7x7 block of whole cells: Ebonheart and Seyda-side land sit in the city frame, three residents unsupported
- [CHIM-WINDOW-TOWER-SUPPORT-41](CHIM-WINDOW-TOWER-SUPPORT-41.md): Thatched tower omitted from decorative window facade support
- [DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76](DBG-GOTO-REF-ONLY-TP-IDS-PLACEMENTS-76.md): The debug goto command reaches only objects listed in the teleport table
- [DELIVER-SRC-HARDCODED-SERIES-78](DELIVER-SRC-HARDCODED-SERIES-78.md): The delivery step looked for the previous version's source export after the version number changed
- [ENGINE-BUILD-REPRO-31](ENGINE-BUILD-REPRO-31.md): Engine builds from identical source give different binaries
- [ENGINE-FRAME-REFUSE-PROTOTYPE-48](ENGINE-FRAME-REFUSE-PROTOTYPE-48.md): The engine build stops on a missing prototype: AW_SceneFrameRefuse has no declaration
- [EXPANSION-ARCHIVE-READERS-66](EXPANSION-ARCHIVE-READERS-66.md): With the expansions selected, 24 builder stages that read the merged game data opened the base game archive alone, so a model or texture only an expansion archive holds was missing
- [EXPANSION-BASE-ONLY-TABLES-66](EXPANSION-BASE-ONLY-TABLES-66.md): With the expansions selected the build stopped at the focus table: activators and containers of Tribunal and Bloodmoon had no measured box, and their rooms had no rows
- [FRAME-HEAP-PEAK-MODELS-NUMBERING-67](FRAME-HEAP-PEAK-MODELS-NUMBERING-67.md): The frame memory report numbers its peak model lists differently in a build from scratch than in a build that reuses earlier work
- [GOTO-NO-DROP-TO-LOWER-FLOOR-76](GOTO-NO-DROP-TO-LOWER-FLOOR-76.md): The automated walk cannot drop from an upper floor to a target on the floor below
- [GOTO-ROAD-POINT-UNDERFOOT-NOT-REACHED-76](GOTO-ROAD-POINT-UNDERFOOT-NOT-REACHED-76.md): The automated walk stands over a road point and never counts it reached
- [INTERACT-CENTRIFUGE-HALL-DOOR-BLOCKED-76](INTERACT-CENTRIFUGE-HALL-DOOR-BLOCKED-76.md): The automated walk out of Arkngthand stops in the Hall of Centrifuge
- [INTERACT-WAISTWORKS-DOOR-NO-WAY-76](INTERACT-WAISTWORKS-DOOR-NO-WAY-76.md): The automated walk stops short of the Lower Waistworks door of Vivec's Foreign Quarter
- [LOCALROUTE-FOLLOW-HELD-AT-SHARP-TURN-76](LOCALROUTE-FOLLOW-HELD-AT-SHARP-TURN-76.md): The room route walk is held at a turn sharper than a right angle until it gives up
- [LOCALROUTE-LIP-BETWEEN-POINTS-76](LOCALROUTE-LIP-BETWEEN-POINTS-76.md): The local route planner plans across a ledge between two lattice points that the walk cannot step up
- [LOCALROUTE-SLOPE-THEN-LIP-76](LOCALROUTE-SLOPE-THEN-LIP-76.md): The room route planner refuses a walkable slope ending in a climbable step
- [MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76](MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76.md): The macro checker does not class the debug console's kill command in its documented form as a shortcut
- [MINIWIND-EXTERIOR-DIRECT-START-CELL-57](MINIWIND-EXTERIOR-DIRECT-START-CELL-57.md): An exterior MiniWind direct start at cell 0,-7 (the Ascadian Isles creatures recipe) fails in the image step: no map of the build holds the point
- [PREFLIGHT-GUARD-UNSTAMPED-NPCS-48](PREFLIGHT-GUARD-UNSTAMPED-NPCS-48.md): The payload preflight guard count refused census.bsp: its three NPCs get their source identity later in the image step
- [QUEST-VERDICT-RING-STAGE-MESSAGE-BOX-76](QUEST-VERDICT-RING-STAGE-MESSAGE-BOX-76.md): The main quest verdict fails the opening's ring stage although the ring is given
- [REGISTER-STALE-COUNT-UNDATED-NOTES-76](REGISTER-STALE-COUNT-UNDATED-NOTES-76.md): The stale count leaves out releases whose notes carry no date
- [RELEASE-FINAL-LINE-STALE-RC-48](RELEASE-FINAL-LINE-STALE-RC-48.md): The v0.0.48 final line was cut from an older rc1 head than the image: it lacked the two layout fixes the shipped image was built with
- [RELEASE-GUARD-NO-FROMSCRATCH-RULE-54](RELEASE-GUARD-NO-FROMSCRATCH-RULE-54.md): No release guard rule requires a from-scratch build: v0.0.52 and v0.0.53 shipped without one
- [RELEASE-PREVIOUS-FIXES-MISSING-33](RELEASE-PREVIOUS-FIXES-MISSING-33.md): The next release line did not contain the previous release's last fixes, and no gate checked it
- [ROOM-WALL40-CONVEX-SINKS-RAMP-TOP-76](ROOM-WALL40-CONVEX-SINKS-RAMP-TOP-76.md): The Dwemer ramp's room collision sits below its drawn top and makes the step onto the bridge too high
- [SMOKE-INPLAY-WINDOW-SLOW-SIGNON-76](SMOKE-INPLAY-WINDOW-SLOW-SIGNON-76.md): A scripted session is failed while its first map is still loading
- [TOOLCHAIN-PARITY-NOT-CHECKED-AT-START-76](TOOLCHAIN-PARITY-NOT-CHECKED-AT-START-76.md): The builder does not check its tools and libraries against the reference versions when it starts
- [TREES-BUILD-001](TREES-BUILD-001.md): First v0.0.28-rc1 test run lacked presets and optional inputs
- [TRIES-QUEUE-HOLDS-RUNS-NEVER-RUN-76](TRIES-QUEUE-HOLDS-RUNS-NEVER-RUN-76.md): The tries queue holds runs that never ran: the later rungs of chains that stopped early
- [VIVEC-ROOM-PRECACHE-LIMIT-42](VIVEC-ROOM-PRECACHE-LIMIT-42.md): Telvanni Tower was listed again although its map needs 257 model precaches; the engine holds 256
- [WIN-01](WIN-01.md): Native Windows Python geometry-worker queue failure
- [WIN-03](WIN-03.md): Windows image-packing command exceeds process limit
- [WIN-04](WIN-04.md): Gallery allowance receipt mismatched after Windows CRLF staging
- [WORKING-RECORD-LINE-STALE-78](WORKING-RECORD-LINE-STALE-78.md): The builder's working-version record kept an older development line and checkout after later publishes

Related bugs in other categories:

- [CHIM-ZONE-TMP-NOEXEC-33](CHIM-ZONE-TMP-NOEXEC-33.md): The CHIM zone walk gate cannot load its host library when /tmp is mounted noexec

<!-- END GENERATED CATEGORY -->
