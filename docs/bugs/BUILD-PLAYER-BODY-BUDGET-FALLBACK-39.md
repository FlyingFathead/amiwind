# BUILD-PLAYER-BODY-BUDGET-FALLBACK-39: Player body fitting stops before trying smaller meshes

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 4 times; something has to be done

- Reported with v0.0.39-rc2 at 2026-10-13 (time not recorded): RC2 all-body run fails Breton female:480 exceeds alias budget;384/320/256 trip leg guard. Two controls plus Argonian male/female and Breton male read back; remaining set incomplete.
- Reported with v0.0.39-rc2 at 2026-10-13 (time not recorded): RC2 body checks pass 20/20: 16 prior pairs reused, four female models newly baked below 512 KiB. Tail excluded from leg guard; 33 checks pass. Native/package acceptance pending.
- Reported with v0.0.40-dev2 at 2026-10-15 (time not recorded): Fresh Argonian fit stopped at105frames. A later guarded320 mesh fits122frames in511392B with head/hair intact. Fitter now searches for full sampling; production/native pending.
- Reported with v0.0.76-dev4 at 2026-12-24 09:57 +0200: Still true on the v0.0.76-dev4 line: a player body over its face budget is fitted by trying older methods one after another (`tools/prepare_player_view.py` 250-300), and the log shows only a fallback line instead of a budget conflict with numbers.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 January 2027, in v0.0.79 |
| Last checked | 24 December 2026 07:57 UTC, in v0.0.76-dev4, a report |
| Status reason | Not seen or checked since v0.0.76-dev4 (3 releases); the last look: a sighting, 24 December 2026. |
| Filed | By someone not recorded, on 14 October 2026, time not recorded, in v0.0.39 |
| Closed | Not closed |
| Where | Player-body converter mesh and animation byte-budget selection |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 13 October 2026, in v0.0.39-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.39-dev1, v0.0.40-dev1, v0.0.40-dev2 (last seen) |
| Severity | medium: A recoverable model-budget overflow can abort conversion instead of using an existing smaller mesh budget. |
| Family | Builder breaks and reproducibility (`builder-from-scratch`) |
| Feature | The builder, its caches and the gates (`builder`) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source and engine ec8c27d |
| CHIM engine version | none: legacy engine |
| Platform or emulator | not in game (Offline converter review and actual body-bake/readback checks; native acceptance remains pending.) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-13 | v0.0.39-dev1 | noticed | source | - | - | - | review | - |
| 2026-10-13 | v0.0.39-rc2 | seen again | - | - | - | - | - | RC2 all-body run fails Breton female:480 exceeds alias budget;384/320/256 trip leg guard. |
| 2026-10-13 | v0.0.39-rc2 | seen again | - | - | - | - | - | RC2 body checks pass 20/20: 16 prior pairs reused, four female models newly baked below 512 KiB. |
| 2026-10-14 | v0.0.39 | filed | - | - | - | - | someone not recorded | - |
| 2026-10-15 | v0.0.40-dev2 | seen again | - | - | - | - | - | Fresh Argonian fit stopped at105frames. |
| 2026-12-24 09:57 +0200 | v0.0.76-dev4 | seen again | - | - | - | - | test | Still true on the v0.0.76-dev4 line: a player body over its face budget is fitted by trying older methods one after another (`tools/prepare_player_view.py` 250-300), and the log shows only a fallback line instead of a budget conflict with ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-13: reported in v0.0.39-dev1
- 2026-10-13: seen again in v0.0.39-rc2: RC2 all-body run fails Breton female:480 exceeds alias budget;384/320/256 trip leg guard.
- 2026-10-13: seen again in v0.0.39-rc2: RC2 body checks pass 20/20: 16 prior pairs reused, four female models newly baked below 512 KiB.
- 2026-10-14: UI-INVENTORY-INTEGRATION-40: scoped native equipment: UI-INVENTORY-INTEGRATION-40/INVENTORY-CATALOG-LOOKUP-40: actual names/icons, equip, modal pause and Russula persistence scoped; missing resources separate.
- 2026-10-14: Renewed RC2 gameplay reports: PLAYER-JUMP-THIRDPERSON-38, PLAYER-READY-THIRDPERSON-38 and BUILD-PLAYER-BODY-BUDGET-FALLBACK-39: 13 October 2026: twenty actual model/layout readbacks pass; 1,751 non-body assets unchanged.
- 2026-10-15: seen again in v0.0.40-dev2: Fresh Argonian fit stopped at105frames.
- 2026-10-15: CHIM-CELL-FEATURE-LIST-INCOMPLETE-38: ocean source and town scope: BUILD-PLAYER-BODY-BUDGET-FALLBACK-39 — 15 October 2026, v0.0.40-dev2: continue past reduced animation fits to seek full action sampling under unchanged geometry and memory ...
- 2026-12-24 09:57 +0200: seen again in v0.0.76-dev4: Still true on the v0.0.76-dev4 line: a player body over its face budget is fitted by trying older methods one after another (`tools/prepare_player_view.py` 250-300), and the log shows only a fallback line instead of a budget conflict with ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 4 times; something has to be done](#persisting-reported-4-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Exact RC1 evidence, 13 October 2026](#exact-rc1-evidence-13-october-2026)
- [Earlier RC2 all-appearance bake failure, 13 October 2026](#earlier-rc2-all-appearance-bake-failure-13-october-2026)
- [Corrected RC2 all-body binary result, 13 October 2026](#corrected-rc2-all-body-binary-result-13-october-2026)
- [Post-pin RC2 package observation, 14 October 2026](#post-pin-rc2-package-observation-14-october-2026)
- [Selected legacy Argonian male payload, 14 October 2026](#selected-legacy-argonian-male-payload-14-october-2026)
- [Selected legacy native scope, 14 October 2026](#selected-legacy-native-scope-14-october-2026)
- [Full action sampling search, 15 October 2026](#full-action-sampling-search-15-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Symptom

Source inspection found two failures in the player-body budget loop. A model
whose minimum animation frames exceed 512 KiB at the first mesh budget aborts
conversion before the smaller mesh budgets are tried. A later vertex-budget
failure can also discard a valid model already fitted at an earlier budget.
At initial source review no failing race or sex had been demonstrated in an actual body bake. Subsequent candidate failures and the corrected all-body result are recorded below.

## Where

`tools/prepare_player_view.py`, player-body conversion, and `tools/npc_anim.py`,
alias byte-budget fitting. This affects offline model preparation.

## How it happened

The loop catches one geometry-budget exception but calls the animation fitter
outside that handler. Its byte-budget exception escapes the loop. The vertex
handler also raises on the last attempt even when an earlier candidate fits.

## Why it was not caught

Existing player-view checks covered settings, appearance selection and builder
wiring. They did not follow a failed fit into the next geometry budget, or
check that a later failure preserves an earlier valid result.

## Reproduction

Use synthetic geometry where the largest mesh exceeds the alias byte limit
even at minimum frame counts, while a smaller mesh fits. The old loop stops
at the first byte-budget error. Separately, retain a valid reduced-frame fit
and make every later geometry attempt exceed its vertex budget: the old loop
raises on the last attempt instead of returning the retained fit.

## Repair

The source correction retries the existing mesh budgets after typed geometry
or animation-budget failures. It preserves the last valid fit, and fails with
the appearance and attempted budgets when none fit. Unrelated conversion
errors still abort immediately. The byte limit is unchanged.

The AmiQuake alias loader in `engine/aga/src/model.c` keeps its existing
`Mod_LoadAliasModel` staging and `Cache_Alloc` path. This repair changes the
offline selection only; no additional runtime buffer or heap is introduced.

## Verification

The initial correction has five boundary regressions covering minimum-frame byte overflow followed by a successful
smaller mesh, geometry overflow, retention of a valid reduced-frame result,
all-budget failure, and an unrelated malformed-input error after a valid fit.
Synthetic geometry uses the real byte fitter at controlled test limits.

The corrected candidate now has the focused and all-body binary evidence below. Native inspection of changed geometry/frame counts, complete image/package checks and maintainer acceptance remain required; source and bake checks alone do not establish visual repair.

## Prevention

Exercise the real byte fitter across failed and successful geometry attempts.
Keep the first full-frame fit, otherwise the last valid reduced-frame fit.
Retain tests for all-budget failure and unrelated conversion errors so retry
never hides bad input or permits an oversized model.

## Exact RC1 evidence, 13 October 2026

The exact RC1 package was independently extracted and read back. All 20 body
models and layouts passed their actual-format checks; 1,751 existing non-body
model/animation assets remained byte-identical. A Nord male session exercised
third-person ready/lower, movement, jump and camera changes. This is one
appearance and scene; matched original-game views, all-appearance motion,
loaded memory and performance acceptance remain separate.

## Earlier RC2 all-appearance bake failure, 13 October 2026

The earlier isolated all-body run at source 4b968c2 failed on Breton female. The 480 attempt could not fit the alias budget while retaining full normal/ready gait and action layers (1380 vertices, 460 triangles); the 384, 320 and 256 retries were refused by the visible leg-section guard. Preserve those refusals: weakening the budgets or silently dropping promised gait is not a successful result. Nord/Khajiit male controls were reused and Argonian male/female plus Breton male were newly baked/read back before the failure; other appearances were not established for that snapshot.

This candidate failure is separate from the historical RC1 package readback of20 bodies. The two-body source-candidate success does not establish all-appearance completion. Further bounded diagnosis and corrected bakes are required, followed by exact target/native/package and maintainer checks. No fix or acceptance promotion is claimed.

## Corrected RC2 all-body binary result, 13 October 2026

The corrected isolated candidate now passes actual-format model/layout checks for all 20 race/sex body pairs under the unchanged 512 KiB limit. Sixteen exact prior pairs were reused with provenance checks; High Elf, Nord, Orc and Redguard female models were newly baked/read back at 523,464, 522,164, 520,864 and 520,864 bytes respectively, with 104 frames each. Full normal/ready walk 8/run 6 and authored punch declarations are retained. These are body-file checks, not a complete RC2 image or package.

The anatomical leg-section guard now uses labelled leg parts 17–22 in both compared meshes, excluding Khajiit tail part 26 from the width test. Its 75% threshold and the actual model/alias budgets remain unchanged. Thirty-three focused automated checks pass against the exact corrected source snapshot, including the tail/narrow-leg regression. The earlier 83 affected body/animation checks remain separate evidence, not a rerun of the latest full suite.

Read-only section audits still identify possible knee/calf gaps in five fallback bodies. Part extrema extend up to 0.415 units beyond authored bounds; knee/calf 2D section Hausdorff distance increases from about 0.45–0.58 to 1.17–1.83 units. Plain 384 simplification causes most of that increase; contour adjustment adds 0–0.13 units. These are geometry metrics, not proof of a visible hole or an accepted repair. Native silhouette/seam inspection, matched v0.0.38 gait and RC1 ready controls, original-game comparison, memory/performance, exact package and maintainer acceptance remain pending. The earlier failure and historical RC1 twenty-body readback remain evidence for their own snapshots. The latest bake completion replaces the earlier incomplete-set limit without closing this issue.

## Post-pin RC2 package observation, 14 October 2026

Full RC2 disk readback and independent package extraction verify all 20 declared base bodies and140 torch/held/swim companion files within the unchanged 512 KiB model cap. Exact played readback preserves186 engine/metadata/body files. Binary coverage does not certify all 20 visual appearances, native memory, leg seams or maintainer acceptance.

These observations were recorded after source pin b6d759052f908f134ad2eaee1abb85c3aba7ca2d. This documentation continuation does not rewrite the sealed source archive, Linux update kit or inspection package. Maintainer acceptance and final v0.0.39 clearance remain pending.

## Selected legacy Argonian male payload, 14 October 2026

The selected v0.0.40-dev1 payload consists of nineteen current normal bodies
and the previously packaged Argonian male body/layout with its matching
122-row equipment tags. This is an explicit retained-asset choice, not a new
bake, anatomy repair or proof of twenty newly generated exact-hit bodies.

The retained Argonian model is 515,488 bytes with 122 frames; its animation
layout is 639 bytes. Retaining hit 3, death 5 and jump 4 samples avoids the
fresh fit's reductions to 1, 2 and 2. Normal and ready gait counts/timing stay
preserved. Never pair this model with a fresh 105-row tag table.

Its legacy block group has five uniformly spaced samples. The current hold
chooses frame 31, sampled about 66.7 milliseconds before the authored hit.
This is a known exact-hit fidelity limit, although start and held geometry and
shield tags differ. The retained mesh also fails the unchanged current anatomy
guard in the historical control. No guard bypass or fresh producer pass is
claimed. Current Khajiit quality and other appearance checks stay separately
scoped.

The exact selected-payload Amiga target passes. Native verification of this
legacy selection is active/pending; no positive Nord result from the preceding
diagnostic establishes Argonian acceptance. Texture, jump/death, matched original
pose, full payload readback, packaging and maintainer acceptance remain pending.

## Selected legacy native scope, 14 October 2026

The exact later target/FPU and nonroot 4,079-check full suite pass, with no
unexpected failure/error, three Windows skips and three tracked expected
failures. The actual character menu confirms male Argonian. The selected legacy
122-frame body with matching attachment tags shows a raised shield while held
and a separate release pose; ordinary fists-readied WALK3 movement changes
position. This is selected-body diagnostic evidence.

Closer punch/pose review, texture quality, death/jump, complete anatomy and
matched original gait remain pending. The known approximately 66.7 ms early
legacy block sample and unchanged anatomy-guard failure are not repaired.
Earlier Nord evidence is not used as Argonian acceptance, and retained clips
must not be described as a newly baked all-appearance exact-hit result.

## Full action sampling search, 15 October 2026

The new candidate exposed a second early exit: the fitter returned the first
valid reduced-frame mesh before considering a smaller guarded mesh with all
requested animation samples. A focused test reproduces this using the real
animation byte fitter.

The corrected selection returns the first full-frame fit. If none exists, it
retains the valid candidate with the most animation samples; ties preserve
the earlier mesh. Typed budget refusals continue the search, while malformed
input still aborts. The 512 KiB cap, frame staging bound and 75 percent leg
section guard remain unchanged. AmiQuake's alias loader and runtime allocation
are unchanged; this correction is offline selection only.

A canonical male Argonian diagnostic, including its original first head and
hair, fits all122 samples at511392 bytes using the existing320 mesh budget.
This retains hit3, death5, block5, jump4 and the full ordinary/ready gait loops.
It is a bounded diagnostic, not yet a production bake or gameplay acceptance.
A preliminary diagnostic with a differently cased race ID omitted head/hair;
that result is excluded. The corrected source must reproduce the complete
model and matching attachment rows before package selection.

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

<!-- END GENERATED CATEGORY -->
