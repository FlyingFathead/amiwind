# CHIM-STRIDER-RING-33: The closed-hull strider (MESH-LOD-OPEN-SEAMS-33, variant E) puts CHIM Balmora's active ring over the heap budget

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 9 October 2026, in v0.0.33-dev, a report (time not recorded) |
| Status reason | Fixed in v0.0.34; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 9 October 2026, time not recorded, in v0.0.33 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | CHIM Balmora heap gate (tools/chim/heap.py) with the strider profile of MESH-LOD-OPEN-SEAMS-33 |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 9 October 2026, in v0.0.33-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.34 |
| Severity | high: The strict CHIM heap gate would fail the Balmora build once the fix and the CHIM builder are merged together |
| Family | Map heap and memory budget (`heap-memory`) |
| CHIM | Performance ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source 3dbaf00, engine 3dbaf00, CHIM world unknown |
| CHIM engine version | CHIM 0.1.0, engine 3dbaf00, world format 0.5 |
| Unknown because | found in source on a CHIM branch; no CHIM world build recorded with the finding |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-09: reported in v0.0.33-dev
- 2026-10-09: v0.0.33: MESH-LOD-OPEN-SEAMS-33 and CHIM-STRIDER-RING-33 in v0.0.33: MESH-LOD-OPEN-SEAMS-33 and CHIM-STRIDER-RING-33: the closed-hull strider fix stays on its branch for v0.0.33 by the maintainer decision (on CHIM it puts Balmora's active ring ...
- 2026-10-10: v0.0.34: MESH-LOD-OPEN-SEAMS-33 and CHIM-STRIDER-RING-33 for v0.0.34: MESH-LOD-OPEN-SEAMS-33: the maintainer saw the strider's open hull again in v0.0.33; it shipped as a known issue (the repair was held), not a regression.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.43 (19 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 10 October 2026](#status-10-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [E-lite candidates (measured 9 October 2026)](#e-lite-candidates-measured-9-october-2026)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 10 October 2026

Fixed in source for v0.0.34, not shipped yet. The strider profile is now boundary-locked 0.45
(variant D at 0.45, [MESH-LOD-OPEN-SEAMS-33](MESH-LOD-OPEN-SEAMS-33.md)): seams closed, CHIM block
464,336 B, Balmora's active ring peak 6,226,544 B of 6,242,304 B (15,760 B headroom; the v0.0.33
build left 2,528 B). E stays selectable and still does not fit.

## Symptom

On CHIM the strider is one model block in the zone. Variant E keeps the shell, arms and legs
unreduced, so the block grows, and Balmora's largest active ring no longer fits the zone budget at
the engine's default memory.

## Where

CHIM Balmora (frame -3,-2) and Seyda Neen, built with the CHIM builder of v0.0.33-chim-chunkload plus
the strider fix (v0.0.33-strider 9582693), with the v0.0.32 release run as the legacy input (harvest,
town flora). Block sizes are the target ABI's (`chim.heap.image_bytes`, `chim.zone_sim.block_sizes`).
Variants: B = the shipped profile (ratio 0.5), D = boundary-locked 0.5, E = the fix.

| | B | D | E |
| --- | ---: | ---: | ---: |
| Strider block (Balmora / Seyda Neen) | 477,616 / 477,680 | 489,632 / 489,776 | 754,576 / 754,704 |
| Largest block of the world | the strider (Balmora); a 506,000 B model (Seyda Neen) | same | the strider in both |
| Balmora ring at 636 units (budget 6,242,304) | 6,074,016 (ok, +168,288) | 6,086,032 (ok) | 6,350,976 (over by 108,672, 1 position) |
| Balmora ring at 892 units | 7,391,456 (476 positions over) | 7,403,472 (480) | 7,668,416 (546) |
| Seyda Neen ring at 636 | 5,683,920 (ok) | 5,696,016 (ok) | 5,960,944 (ok, +281,360) |
| Seyda Neen ring at 892 | 6,417,728 (29 over) | 6,429,824 (31) | 6,694,752 (181) |
| Zone walk, Balmora lawnmower (6,111 steps): holes / loads without room / partial | 0 / 30 / 25 | 0 / 29 / 24 | 0 / 51 / 39 |
| Zone walk, maintainer's route twice (1,192 steps) | 0 / 26 / 19 | 0 / 31 / 22 | 0 / 37 / 27 |
| Zone walk, Seyda Neen lawnmower (4,674 steps) | 0 / 14 / 10 | 0 / 13 / 9 | 0 / 14 / 10 |

The load-radius ring (892) is over the budget for every variant already
([CHIM-CHUNK-LOAD-FAIL-33](CHIM-CHUNK-LOAD-FAIL-33.md)); the strict heap gate counts the active
ring (636), and that is what E breaks for Balmora.

## How it happened

E adds about 277 KB to the strider's block (5,385 faces instead of 3,266); Balmora had 168,288 B of
ring headroom.

## Why it was not caught

The fix was measured on the legacy maps (heap gate per map) only; the CHIM heap gate runs in the
CHIM builder, which is on a separate branch.

## Reproduction

Build CHIM Balmora with the strider profile of v0.0.33-strider and run the CHIM heap gate
(`chim.heap.ring_peak`) and the zone walk (`chim.zone_sim`).

## E-lite candidates (measured 9 October 2026)

Shell kept unreduced in every candidate; boundary-locked reduction elsewhere; sky-through over the
16 one-sided views; torn seam length 0 % in every candidate.

| Candidate | Faces | Sky-through | Strider block | Balmora ring at 636 | at 892 | Seyda ring at 636 | Zone walk Balmora: lawnmower / route (loads without room; 0 holes) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| E (shell, arms, legs kept; claws 0.5) | 5,385 | 0 % | 754,576 | over by 108,672 | 546 over | +281,360 | 51 / 37 |
| L0 (claws only, 0.2) | 5,139 | 0 % | 721,184 | over by 75,280 | 537 over | +314,736 | 38 / 39 |
| L1 (shell, arms kept; legs and claws 0.75) | 4,977 | 0.26 % (legs thinner) | 699,536 | over by 53,632 | 534 over | +336,368 | 35 / 34 |
| L2 (shell, arms kept; legs and claws 0.6) | 4,482 | 1.4 % (legs thinner) | 631,856 | fits, +14,048 | 522 over | +403,984 | 31 / 38 |
| D (all locked 0.5) | 3,403 | 1.8 % | 489,632 | fits, +156,272 | 480 over | +546,288 | 29 / 31 |
| B (shipped) | 3,266 | 8.8 % (open seams) | 477,616 | fits, +168,288 | 476 over | +558,384 | 30 / 26 |

Every leg reduction thins the legs (any ratio below 1 on the leg shapes gave sky-through above 0 %:
0.08 % at 0.9), so no candidate with 0 % sky-through fits Balmora's ring at the default zone; the
smallest that fits is L2.

## Repair

v0.0.34: variant D at ratio 0.45 (boundary-locked, every part reduced). Measured on CHIM worlds built
from the v0.0.33 release run's inputs with the v0.0.34 builder (control: the v0.0.33 profile gives the
released peak, 6,239,776 B, exactly):

| | v0.0.33 profile (B) | D 0.5 | D 0.45 (v0.0.34) |
| --- | ---: | ---: | ---: |
| Strider block, Balmora | 477,568 | 489,584 | 464,336 |
| Balmora active ring peak (budget 6,242,304) | 6,239,776 | 6,251,792 (over, 1 position) | 6,226,544 |
| Seyda Neen active ring peak | 5,683,920 | 5,696,016 | 5,670,768 |

The other options (a larger zone, CHIM-ZONE-BUDGET-33; a split strider block) stay open for variant E.

## Verification

Numbers above (private receipt of the measurement).

## Prevention

The CHIM heap gate fails the build; this entry exists so the merge of the fix with the CHIM builder
is not a surprise.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.34 (3e7b751): strider profile boundary-locked 0.45; Balmora ring peak 6,226,544 of 6,242,304 B; variant E stays selectable.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Map heap and memory budget (`heap-memory`). The heap model must match what the loader actually allocates; strict heap gate, hard ceiling always fatal. See [families](README.md#families).

- [AKULAKHAN-CHAMBER-32MB-STALL-53](AKULAKHAN-CHAMBER-32MB-STALL-53.md): Akulakhan's Chamber does not fit in 32 MB of Fast RAM: its room models need more memory than is free
- [AW-20260929-06](AW-20260929-06.md): Expanded scene exhausts 9 MiB heap
- [BALMORA-LF5-CACHE-32MB-73](BALMORA-LF5-CACHE-32MB-73.md): At 32 MB Fast, a third trip to Balmora in one session can stop with "Not enough memory to load balmora" (code LF5): the model cache is about 16 KiB short for one resident's model
- [BUILD-CHIM-HULL-RING-33](BUILD-CHIM-HULL-RING-33.md): Routed and compiled CHIM model hulls grew Balmora's ring past the zone
- [BUILD-EDGE-PIN-SHARED-SHAPES-63](BUILD-EDGE-PIN-SHARED-SHAPES-63.md): The shared actor shapes changed the model loader without re-pinning its packed-edge heap policy
- [CENSUS-COURTYARD-REENTRY-CRASH-68](CENSUS-COURTYARD-REENTRY-CRASH-68.md): Going back into the census office from its courtyard after a played session stops the game with a model cache error
- [CHIM-ARENA-HUNK-GAP-36](CHIM-ARENA-HUNK-GAP-36.md): The Vivec Arena frame leaves less than 2 MiB of hunk gap (memory review before Vivec stage B)
- [CHIM-AUTO-BANK-CLIFF-51](CHIM-AUTO-BANK-CLIFF-51.md): 32 MB of Fast RAM got no automatic CHIM cache bank: 13 MiB free gave a 7 MiB budget and the first bank needed 8 MiB
- [CHIM-BALMORA-RING-GROWTH-36](CHIM-BALMORA-RING-GROWTH-36.md): Balmora's CHIM ring grew past the zone after v0.0.36-dev3 with the converter mesh method
- [CHIM-BALMORA-RING-OVER-33](CHIM-BALMORA-RING-OVER-33.md): CHIM heap gate fails on Balmora in the first full v0.0.33 build: the south-west active ring needs 136,160 bytes more than the zone holds
- [CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43](CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43.md): Two Bitter Coast CHIM frames over the heap zone after the trunk shape guard
- [CHIM-CACHE-SURFCACHE-SQUEEZE-57](CHIM-CACHE-SURFCACHE-SQUEEZE-57.md): The larger surface cache took its memory from the CHIM cache: 7 MiB to 5 MiB at 32 MB Fast, and two gate smokes saw the CHIM zone full
- [CHIM-COLLISION-UNION-FALLBACK-41](CHIM-COLLISION-UNION-FALLBACK-41.md): Daedric ruin collision falls back to raw piece chains and puts Hla Oad's frames over the CHIM memory budget
- [CHIM-HEAP-CHECK-33](CHIM-HEAP-CHECK-33.md): The heap check does not account for a CHIM map's zone bank
- [CHIM-HEAP-GATE-NONRING-16MB-54](CHIM-HEAP-GATE-NONRING-16MB-54.md): At 16 MB the CHIM zone is 6,591 of 6,596 KiB locked: the heap gate predicts only the active ring and misses the chunk index, loading buffer, frame world and streamed statics
- [CHIM-HEAP-SPLIT-HULL-PLANES-DRAWN-68](CHIM-HEAP-SPLIT-HULL-PLANES-DRAWN-68.md): The CHIM memory report counts the planes used only by a model's standing hull as drawn bytes, so collision-heavy models look like drawn geometry
- [CHIM-HULL-SURFACE-HEAP-46](CHIM-HULL-SURFACE-HEAP-46.md): The walkway collision fix put six CHIM frames over the zone: every point of a convex piece kept, sides included
- [CHIM-LAVA-HUNK-GAP-38](CHIM-LAVA-HUNK-GAP-38.md): Lava MiniWind first presentation falls below the 2 MiB hunk-gap safety
- [CHIM-ROOM-HEART-CHAMBER-LOAD-50](CHIM-ROOM-HEART-CHAMBER-LOAD-50.md): Entering Akulakhan's Chamber when it cannot load stops the game with an error at the console instead of refusing at the door
- [CHIM-SEYDA-HUNK-GAP-33](CHIM-SEYDA-HUNK-GAP-33.md): Seyda Neen's CHIM map leaves less than the 2 MiB Hunk-gap safety at the default zone
- [CHIM-SEYDA-MEMORY-33](CHIM-SEYDA-MEMORY-33.md): Seyda Neen's CHIM ring was modelled larger than Balmora's: the irregular ground's routed standing hull
- [CHIM-ZONE-BUDGET-33](CHIM-ZONE-BUDGET-33.md): The engine's default CHIM zone does not hold the active ring of Seyda Neen or of Balmora's south-west corner
- [CHIM-ZONE-RESERVE-EARLY-33](CHIM-ZONE-RESERVE-EARLY-33.md): chim_reserve_kib is checked before the map's actors and precaches load, so it cannot keep the Hunk gap
- [CHIMPORT-HEAP-NOT-BUILD-FRAMES-68](CHIMPORT-HEAP-NOT-BUILD-FRAMES-68.md): Each cell of a CHIM import is built with older terrain storage settings than a build uses and without its neighbouring cells in the memory ring, so the memory use recorded for the cell differs from what a build measures for it
- [CRASH-01](CRASH-01.md): Heap exhaustion on sn012 after Hors travel from Jiub name entry
- [ENGINE-HEAP-FIXED-SIZE-43](ENGINE-HEAP-FIXED-SIZE-43.md): The game heap is a fixed 11 MiB from the build: with 128 MB of RAM Vivec still runs under the 2 MiB safety gap and loads pause
- [ESTIMATE-HEAP-STALE-32](ESTIMATE-HEAP-STALE-32.md): World estimate heap coefficients were fitted to the old loader model
- [FAST-RAM-FALLS-ON-REPEATED-VISITS-75](FAST-RAM-FALLS-ON-REPEATED-VISITS-75.md): Free Fast RAM falls with every repeated visit of the same place, on the Raspberry Pi 4B more than in the emulator
- [FAST-RAM-MODEL-STALE-32MB-69](FAST-RAM-MODEL-STALE-32MB-69.md): The 32 MB memory checks assume 13 MiB of Fast RAM free after the game heap and a 7 MiB cache bank; the game reports 11 MiB and 5 MiB
- [HEAP-12MB-FAST-ROOM-33](HEAP-12MB-FAST-ROOM-33.md): A 12 MiB game heap leaves 342 KB of Fast RAM in one block: the guard torch's 1 MiB probe can never pass
- [HEAP-MODEL-SUM-32](HEAP-MODEL-SUM-32.md): Summing per-object costs overestimates a map's heap (11 % median, 39 % worst)
- [HELD-ITEM-NAME-HUNK-GROWS-68](HELD-ITEM-NAME-HUNK-GROWS-68.md): Every held weapon, shield or torch shown takes 32 bytes of level memory that are not given back until the map changes
- [HOLLOW-COLLISION-PLATE-PER-TRIANGLE-64](HOLLOW-COLLISION-PLATE-PER-TRIANGLE-64.md): A hollow model gets one exact-bevel collision plate per authored collision triangle, and a visual recipe ratio reduces only the drawn mesh
- [HUNK-RESERVE-SN012-29](HUNK-RESERVE-SN012-29.md): Dev4 first-presented sn012 reserve below 2 MiB target
- [LF5-BOX-DESTINATION-MAP-NAME-68](LF5-BOX-DESTINATION-MAP-NAME-68.md): When a load runs out of memory, the box writes the target as an internal file label instead of its in-game place
- [LOADER-STAGING-PEAK-32](LOADER-STAGING-PEAK-32.md): Map loading stages most lumps in temporary memory before decoding, raising the heap peak
- [MAP-UNUSED-HULL2-32](MAP-UNUSED-HULL2-32.md): Shipped maps carry about 1.1 MB of collision data for a hull the engine never uses
- [MEM-EXTRA-HDF-27](MEM-EXTRA-HDF-27.md): Map loads bypassed the engine's file search paths: a map on an extra world disk image fell back to a whole-file read
- [MEM-GEOMETRY-01](MEM-GEOMETRY-01.md): Light-range sharing could copy a too-short byte span
- [MEM-TOWN-02](MEM-TOWN-02.md): Bounded Balmora maps exceeded the modeled map heap limit
- [MEMCENSUS-OWNERS-START-STALL-64](MEMCENSUS-OWNERS-START-STALL-64.md): An engine with the first per-asker block count stalled at the start: every free searched the whole count table once its removal markers filled it
- [NPC-ANIM-MEMORY-33](NPC-ANIM-MEMORY-33.md): Full animation kit models are 2.2 times the idle models; four Balmora residents exceed the 512 KiB alias staging buffer
- [RAM-REQUIREMENT-32MB-48](RAM-REQUIREMENT-32MB-48.md): 16 MB of Fast RAM no longer holds the whole game: 32 MB is the safe minimum, 16 MB starts with a warning
- [ROOM-AKULAKHAN-HEAP-52](ROOM-AKULAKHAN-HEAP-52.md): Akulakhan s Chamber needs 18.8 MB for its models and textures with its activators kept: more than the 14.3 MB the 32 MB minimum gives a room, so the image step stops
- [ROOM-LOAD-FAIL-LEAKS-FAST-RAM-64](ROOM-LOAD-FAIL-LEAKS-FAST-RAM-64.md): A room load that fails and returns to the town leaves about 1.4 MB less Fast RAM free than before
- [ROOM-LOAD-KEEPS-EXTERIOR-CACHE-64](ROOM-LOAD-KEEPS-EXTERIOR-CACHE-64.md): Entering a large room from a town keeps the town's CHIM model cache, so the room can run out of Fast RAM at 32 MB although it fits on its own
- [ROOM-NO-FIT-LOAD-ERROR-NOT-MEMORY-68](ROOM-NO-FIT-LOAD-ERROR-NOT-MEMORY-68.md): A room whose models do not fit is reported as a general load error, without the memory it needs and has
- [SDK-MALLOC-TRAPS-52](SDK-MALLOC-TRAPS-52.md): The toolchain's malloc never returns NULL: a failed allocation stops the game with Software Failure #80000027 (TRAP #7); 45 engine malloc sites test for a NULL that cannot come
- [SKEL-HEAP-ACCOUNTING-52](SKEL-HEAP-ACCOUNTING-52.md): Audit: every heap and size estimate of actor models must count a skeletal model s block (16 bytes a vertex) and its shared table
- [SKEL-TABLE-SHARED-FEMALE-52](SKEL-TABLE-SHARED-FEMALE-52.md): The female animation table repeats the common table whole for its three own groups: 561 KB of Fast RAM, kept all session
- [SKEL-TABLE-SIZE-52](SKEL-TABLE-SIZE-52.md): The shared humanoid animation table is 4.3 MB held in RAM: all 61 skeleton nodes at 15 frames a second, too much beside the game on 16 MB
- [SMOKE-16MB-MAPLOAD-54](SMOKE-16MB-MAPLOAD-54.md): Below the 32 MB requirement: at 16 MB Fast RAM the boot smoke loads no map (dbg tp to Seyda Neen)
- [SOL-ICE-CELLS-RING-OVER-68](SOL-ICE-CELLS-RING-OVER-68.md): Two Solstheim ice coast cells convert but their memory ring is far above the budget: every tilted iceberg shard is stored as a model of its own
- [STORE-MODELS-VIS-PLANES-BLOAT-64](STORE-MODELS-VIS-PLANES-BLOAT-64.md): Placed CHIM store models carry visibility data the engine may not read, and over-budget models stored as tiles repeat planes and visibility per tile
- [SURFACE-CACHE-CHAIN-BROKEN-79](SURFACE-CACHE-CHAIN-BROKEN-79.md): The game can end in a dungeon with the message "D_SCAlloc: hit the end of memory" while plenty of memory is free
- [VIVEC-HEAP-31](VIVEC-HEAP-31.md): Dense Vivec maps exceed the loader heap budget once mappings and extents no longer stop them
- [WORLD-FLORA-HEAP-010](WORLD-FLORA-HEAP-010.md): Seyda sprite payload exceeds the final map heap headroom
- [ZONE-FREE-SHRINK-63](ZONE-FREE-SHRINK-63.md): The largest free block of the small memory zone shrinks about 140 bytes with every load

Related bugs in other categories:

- [CHIM-STRIDER-SCALED-SEAMS-36](CHIM-STRIDER-SCALED-SEAMS-36.md): Seyda Neen's silt strider (scale 0.89 variant) still shows open seams; Balmora's (scale 1.0) is closed
- [MESH-LOD-OPEN-SEAMS-33](MESH-LOD-OPEN-SEAMS-33.md): Static mesh reduction pulls open parts apart: the Silt Strider's hull shows the sky through its shell seams

<!-- END GENERATED CATEGORY -->
