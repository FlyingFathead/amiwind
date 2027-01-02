# BUILD-RELEASE-READINESS-HIDDEN-41: A development build did not say what a final would refuse: dev5 passed with a waiver, an accepted plant loss and no NPC gallery

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 19 October 2026, in v0.0.44 |
| Last checked | 16 October 2026, in v0.0.41-dev5, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.41-dev5 (38 releases); the last look: first noticed, 16 October 2026. Its last fix step: shipped, v0.0.43 (179365daf6), 19 October 2026. |
| Filed | By the maintainer, on 17 October 2026, time not recorded, in v0.0.42-dev1 |
| Closed | Not closed |
| Where | tools/build.py: private-test refusals checked only for release candidates and finals |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 16 October 2026, in v0.0.41-dev5 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.41-dev5 (last seen) |
| Severity | medium: The three items were found only when the final was prepared; about 2.5 hours of release-day fixes |
| Family | Builder breaks and reproducibility (`builder-from-scratch`) |
| Feature | The builder, its caches and the gates (`builder`) |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | v0.0.41-dev5 |
| From commit | source 74ae87b, engine 74ae87b, CHIM world 74ae87b |
| CHIM engine version | CHIM 0.2.0, engine 74ae87b, world format 0.7 |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a commit | v0.0.43 (2660b62a14) | 2026-10-16 | commit 2660b62a14 of 2026-10-16, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.43 | the commit that carries the fix of this entry (named in its own status line) |
| shipped | the v0.0.43 release | v0.0.43 (179365daf6) | 2026-10-19 | the pushed v0.0.43 release is the tree of 179365daf6, which holds the fix commit 2660b62a14 (git merge-base --is-ancestor) | A pushed release holds the fix; it stays open until a test or a build confirms it. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-16: reported in v0.0.41-dev5
- 2026-10-16: fixed in source: a commit, v0.0.43 (2660b62a14); commit 2660b62a14 of 2026-10-16, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.43: the commit that carries the fix of this entry (named in its own status line)
- 2026-10-19: shipped: the v0.0.43 release, v0.0.43 (179365daf6); the pushed v0.0.43 release is the tree of 179365daf6, which holds the fix commit 2660b62a14 (git merge-base --is-ancestor): A pushed release holds the fix; it stays open until a test or a build confirms it.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 16 October 2026](#status-16-october-2026)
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

## Status: 16 October 2026

Open; repaired in source on v0.0.42-eta-ready, not shipped at the time of writing.

## Symptom

v0.0.41-dev5 passed every gate. Preparing the final showed three things the dev builds had been allowed and a
final refuses: the `--allow-known-actor-ground-findings` waiver for three Vivec frame-edge residents (since
dev2), harvestable plants lost on six CHIM cells let through with `--accept-entity-loss` and a free-text
reason (since dev3, [HARVEST-CHIM-REGION-LOSS-41](HARVEST-CHIM-REGION-LOSS-41.md)), and `--no-npc-gallery`.

## Where

`tools/build.py` and `tools/build_aga.py`: every private-test option goes through
`project_version.require_private_test_version`, which refuses it for a release candidate or final and says
nothing for a development build. `--accept-entity-loss` takes any text.

## How it happened

The waivers were carried from one development build to the next. Nothing printed "a final would refuse
this", so the refusal appeared only on the final's first run. The accepted plant loss had no tracker entry
at all.

## Why it was not caught

The builder's refusal ran only for release versions; no check asked a development build to name the
tracker entry behind each waiver.

## Reproduction

Any full development build with `--allow-known-actor-ground-findings FILE`, `--no-npc-gallery` or
`--accept-entity-loss REASON`: the build ran without listing them.

## Repair

- `tools/release_readiness.py`: before the first stage every AGA build prints a release readiness block
  and saves it in `build-state.json` (`release_readiness`). The private-test options come from
  `require_private_test_version` itself (it records every option it sees), so the list is the builder's own
  refusal list; added to it are an accepted entity loss, retired flags used with `--override` and the
  debugging opt-outs of shipped features.
- Every item names a tracker ID registered in `docs/bugs/bugs.json`: the IDs of
  `--accept-known-stair-findings`, IDs written in the `--accept-entity-loss` reason, or
  `--readiness-id KEY=ID`. A full build with an item without a registered ID stops before any stage;
  MiniWind area tests and `--plan`, `--check` and `--dry-run` list the items without that requirement.
- Documented in [BUILD_OUTPUT.md](../BUILD_OUTPUT.md#release-readiness).

## Verification

`tests/test_release_readiness.py`: an empty block on a clean build; the refusal check records what it saw
(also for a final it refuses); items with IDs from the option value, the reason text and `--readiness-id`
(an exclusion group by its older switch); an item without an ID and an unregistered ID stop the build;
MiniWind and previews list without refusing; malformed `--readiness-id`; the builder step prints, records
and refuses.

## Prevention

A new private-test option goes through `require_private_test_version` and appears in the block without
further work. The release plan reads the block: a release commit needs it empty, or every item
maintainer-accepted for the release with its tracker link.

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
- [BUILD-ROOM-SHELL-WRITER-UNPINNED-48](BUILD-ROOM-SHELL-WRITER-UNPINNED-48.md): The room shell form writes its conversion report without pinned encoding and line ends
- [BUILD-SEYDA-HULL2-32](BUILD-SEYDA-HULL2-32.md): From-scratch builds stop at the Seyda Neen full-town map (hull 2 clipnodes over the limit) since v0.0.28
- [BUILD-SEYDA-REPORT-HOST-PATHS-35](BUILD-SEYDA-REPORT-HOST-PATHS-35.md): The converted Seyda Neen region table report (seyda-regions.json) shipped absolute build paths
- [BUILD-STAGE-KEY-NPC-MODULE-53](BUILD-STAGE-KEY-NPC-MODULE-53.md): The CHIM and town stages are keyed on the whole of src/mwad/npc.py, so a change to four NPCs in outfit() re-keys the CHIM world (22 of 43 stages, about 7 hours)
- [BUILD-TESTS-UNLISTED-48](BUILD-TESTS-UNLISTED-48.md): Seven test files of the v0.0.48 fix branches were not on the release list, so no gate ever ran them
- [BUILD-TMP-SCRATCH-33](BUILD-TMP-SCRATCH-33.md): Builder stages build, load or store files in the system temp directory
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

- [BUILD-PROGRESS-ETA-BASIS-36](BUILD-PROGRESS-ETA-BASIS-36.md): The live build progress took a stage's expected time from earlier runs of any size: dev3's chim stage was expected at 154 s and ran 1 h 48 min
- [HARVEST-CHIM-REGION-LOSS-41](HARVEST-CHIM-REGION-LOSS-41.md): Harvestable plants lost on CHIM region cells: six cells place fewer or different plants than the baseline

<!-- END GENERATED CATEGORY -->
