# BUILD-ACTOR-MODEL-UNSUPPORTED-48: a Balmora build-speed measurement stopped on "Unsupported actor model"

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 31 October 2026, in v0.0.57 |
| Last checked | 27 October 2026 23:48 UTC, in v0.0.54-dev1, a report |
| Status reason | Fixed in v0.0.57; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 24 October 2026, time not recorded, in v0.0.48 |
| Closed | By someone not recorded, on 31 October 2026, time not recorded, in v0.0.57; the maintainer's approval not recorded; fixed |
| Reopened | &bull; 27 October 2026, 23:48 UTC, version v0.0.54-dev1 |
| Where | tools/check_actor_ground.py model_frames and the actor stages that call it |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 23 October 2026, in v0.0.48-dev2 |
| Reproduction | once |
| Duplicate of | no |
| Persists in | fixed in v0.0.57 |
| Severity | high: Regressed in v0.0.54-dev1 (was medium): a builder stop; not reproducible on the release line |
| Family | Builder breaks and reproducibility (`builder-from-scratch`) |
| Regression guard | No guard recorded: no look book page and no REGRESSION marker names it |
| Regression window | Came back between a version not recorded (commit not recorded) and v0.0.54-dev1 (commit not recorded) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source and engine 408ed09 |
| CHIM engine version | none: legacy engine |
| Platform or emulator | not in game (a builder measurement on the build-speed branch) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-23 | v0.0.48-dev2 | noticed | source | - | - | - | build | - |
| 2026-10-24 | v0.0.48 | filed | - | - | - | - | a build check | - |
| 2026-10-27T23:48Z | v0.0.54-dev1 | came back | not recorded | - | - | - | someone not recorded | Came back between a version not recorded (commit not recorded) and v0.0.54-dev1 (commit not recorded). |
| 2026-10-31 | v0.0.57 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |
| unknown | unknown | closed | - | - | - | - | someone not recorded | explanation not recorded; the maintainer's approval not recorded |

Reopened, oldest first (each return, with its regression window: the cause lies between the closing's commit and the commit it was seen at):

| n | When | Version | Window | Where | What |
| --- | --- | --- | --- | --- | --- |
| 1 | 27 October 2026, 23:48 UTC | v0.0.54-dev1 | Came back between a version not recorded (commit not recorded) and v0.0.54-dev1 (commit not recorded) | not recorded | tools/check_actor_ground.py model_frames refused actor models over 1,999 vertices once whole-hair skeletal residents went up to 3,072. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-23: reported in v0.0.48-dev2
- 2026-10-23: CHIM-32MB-SAVE-ENTRY-48 fixed; BUILD-ACTOR-MODEL-UNSUPPORTED-48 closed, ACTOR-MODEL-ERROR-UNNAMED-48 registered: CHIM-32MB-SAVE-ENTRY-48: on 16 MB of Fast RAM (or Extra RAM off) a save, a start or a console jump into a room or frame marked ...
- 2026-10-27T23:48Z: came back in v0.0.54-dev1 (closed before): tools/check_actor_ground.py model_frames refused actor models over 1,999 vertices once whole-hair skeletal residents went up to 3,072.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.48 (23 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 23 October 2026](#status-23-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it no longer happens (evidence)](#why-it-no-longer-happens-evidence)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 23 October 2026

Closed: not reproducible on the v0.0.48 release line (7f5d043e). The run's logs are gone, so the cause is not
known; what was checked is below.

## Symptom

The build-speed fix work (branch v0.0.48-fix-build-speed, work-in-progress commits 408ed09b..bb1a17c4) measured
Balmora stages on its own scratch run on the build volume (amiwind-dev1-build-001, ws8). One of those measurements
stopped with `Unsupported actor model`, as relayed in the hand-back. The message names neither the model nor
which header field was refused.

## Where

`tools/check_actor_ground.py` model_frames, the one alias decoder of the actor checks: the image step's actor
ground check, the actor ground bake (`tools/actor_grounding.py`), the CHIM town frame actor contact
(`tools/chim/frame_map.py` actor_contact) and the region actors (`tools/chim/region_actors.py` soles). It raises
this message when the header is not IDPO version 6, or a model has more than 1,999 vertices, more than 256 frames
(actor_frames.MAX_FRAMES) or more than 32 skins.

## How it happened

Not known. The worker deleted its scratch measurement folder after measuring (12:15 +0300), and no log on the build
volume carries the message: every 22 and 23 October v0.0.48 run folder on ws8 (dev2 tries 2-9, the Balmora rooms
and grounding measurements, the resident budget and Akulakhan measurements) was searched read only.

## Why it no longer happens (evidence)

- Every model the head's writers make is inside the decoder's limits: actor kits are fitted to at most 666 faces
  (1,998 vertices) and 256 frames (`tools/npc_anim.py` fit, ACTOR_BYTE_BUDGET 768 KiB, ALIAS-BUDGET-32MB-48).
- Decoding every model with the head's decoder (read only, in a container, 23 October 2026 13:15 +0300):
  - the dev2 try9 build (9ad40fdf), its actor library: 5,173 models, all decode;
  - the Balmora rooms CHIM image (2026_10_23 miniwind-balmora-rooms-chim, aa411f39): 1,525 models, 1,337 decode;
    the other 188 are resident models (`progs/a_<id>.mdl`) whose image copy refers to a shared skin (an `AWSK`
    record after the header), which the decoder reads as a grouped skin ("Grouped skin needs a support decoder",
    a different message). That build passed its actor checks, so no check met those copies.
  - none of the 6,698 models raises "Unsupported actor model".
- The dev2 try9 build ran its Balmora town stage (chim-town-balmora) with no such stop, and the build-speed branch
  as merged (d061a282) changes how the town stage reads its frame, not the models.

The most likely cause is a model read from the work-in-progress measurement's own partly assembled id1 (for
example a file still being written, whose header is not yet IDPO); it cannot be shown without the log.

## Reproduction

None on the head. To check again: decode every `*.mdl` of a run's `actor-library/id1` and `image/boot/id1` with
`check_actor_ground.model_frames`.

## Repair

None needed on the head. The message naming no model is registered on its own:
[ACTOR-MODEL-ERROR-UNNAMED-48](ACTOR-MODEL-ERROR-UNNAMED-48.md).

## Prevention

A measurement that stops on a build error keeps its log until the finding is registered.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

REGRESSED in v0.0.54-dev1 (closed before): tools/check_actor_ground.py model_frames refused actor models over 1,999 vertices once whole-hair skeletal residents went up to 3,072. Every Balmora MiniWind on integration ebd4ef2 failed at chim-town-balmora (run 9c24f7f) and every Vivec one at chim-town-vivec_city. Fixed in 059c0871 (gate 4316): the limit is the stream vertex limit; test in tests/test_actor_ground.py. Merged in merge round 4.. Before: Closed 23 October 2026, not reproducible on the v0.0.48 release line (7f5d043e). The measurement's scratch run was deleted and no log on the build volume carries the message (every 22-23 October v0.0.48 run on ws8 searched read only). With the head's decoder, 6,698 models decode or refuse for another reason: the dev2 try9 actor library (5,173, all decode) and the Balmora rooms CHIM image (1,525: 1,337 decode, 188 resident copies with a shared-skin record refuse as grouped skin); none is refused as unsupported. The head's writers stay inside the decoder's limits (at most 666 faces = 1,998 vertices and 256 frames, ALIAS-BUDGET-32MB-48). Most likely a model read from the work-in-progress run's partly assembled id1; not provable without the log. The unnamed message is ACTOR-MODEL-ERROR-UNNAMED-48. Fixed in v0.0.57 (2026-10-31): the v0.0.54-dev1 return was fixed by 059c0871 (gate 4316, the decoder's vertex limit is the stream limit 3,072), which is in the v0.0.57 release line (4330ea79). Checked read only on the v0.0.57-dev5 full build (2026_10_30_v0.0.57-dev5_full-v0.0.57-dev5-snapshot-for-the-forge_095612e): every actor model of its actor library and image, 3,128, decoded with the release line's decoder: 3,111 decode, 17 shared-skin image copies refuse as grouped skin (ACTOR-MODEL-ERROR-UNNAMED-48, harmless in builds), none as unsupported.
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

- [ACTOR-MODEL-ERROR-UNNAMED-48](ACTOR-MODEL-ERROR-UNNAMED-48.md): The actor model decoder's stops name neither the model nor the refused field
- [ALIAS-BUDGET-32MB-48](ALIAS-BUDGET-32MB-48.md): The alias model budget is still the 16 MB era's 512 KiB: two NPCs fall back to standing-only animations

<!-- END GENERATED CATEGORY -->
