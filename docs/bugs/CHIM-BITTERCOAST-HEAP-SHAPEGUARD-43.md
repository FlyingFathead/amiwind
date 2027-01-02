# CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43: two Bitter Coast CHIM frames over the heap zone after the trunk shape guard

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 20 October 2026, in v0.0.46 |
| Last checked | 19 October 2026, in v0.0.43-dev4, a report (time not recorded) |
| Status reason | Fixed in v0.0.44; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 19 October 2026, time not recorded, in v0.0.44 |
| Closed | By someone not recorded, on 20 October 2026, time not recorded, in v0.0.46; the maintainer's approval not recorded; fixed |
| Where | Bitter Coast frames x-07/y-04 and x-08/y-04 (CHIM heap gate, dev4 try 6) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 19 October 2026, in v0.0.43-dev4 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.44 |
| Severity | high: the build stops at the CHIM heap gate; no image |
| Family | Map heap and memory budget (`heap-memory`) |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_19_v0.0.43-dev4_full-batch5-try6_b668b759 |
| From commit | source b668b75, engine b668b75, CHIM world b668b75 |
| CHIM engine version | CHIM 0.2.1, engine b668b75, world format 0.7 |
| Platform or emulator | build (CHIM heap gate) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-19: reported in v0.0.43-dev4
- 2026-10-19: CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43: two Bitter Coast frames over the heap zone: CHIM-BITTERCOAST-HEAP-SHAPEGUARD-43: the v0.0.43-dev4 build stopped at the CHIM heap gate: frames x-07/y-04 and x-08/y-04 were 113 and 110 KiB (1.9 %) over ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.43-dev4 (19 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 19 October 2026](#status-19-october-2026)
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

## Status: 19 October 2026

Cause found; fixed in source on the v0.0.43 line, not yet in a build. The next dev4 build checks it at the CHIM
heap gate.

## Symptom

The v0.0.43-dev4 full build stopped at the CHIM heap gate, about 41 minutes in:

```text
CHIM heap gate failed: 2 frame(s) over the zone of 6242304 bytes (6864 KiB zone minus 2 x 384 KiB
frame-world slots): frames/x-07/y-04/frame.ccf needs 6357856 bytes ... over by 115552 bytes (113 KiB, 1.9 %);
frames/x-08/y-04/frame.ccf needs 6355024 bytes ... over by 112720 bytes (110 KiB, 1.8 %)
```

## Where

Two Bitter Coast CHIM frames, x-07/y-04 and x-08/y-04, at their peak ring positions (-928, -672) and
(1120, -672). In v0.0.43-dev3 the same frames passed with 72 KiB and 75 KiB to spare.

## How it happened

Only one part of the peak grew: the drawn models, by 187,296 bytes in both frames. The terrain, collision,
placement records and textures are the same as in dev3, and the ring holds the same 165 models. Comparing
the two builds' frames model by model, the changed models are the Bitter Coast trees (`flora_bc_tree_01` to
`_05`, at every placement scale). Each grew by about 60 %: for example, `flora_bc_tree_04` went from 13,900 to
18,720 bytes in its first lump, with more faces and edges.

The growth comes from the fix for
[CHIM-AZURA-FLOATING-FLORA-43](CHIM-AZURA-FLOATING-FLORA-43.md). That fix guards the height of every large
part of a flora mesh: when the reduced copy of a trunk keeps less than 90 % of its height, the part is reduced
again with the boundary-locked reducer, or kept as in the source when that fails too. The guard applies to
every `flora_` mesh, not only Azura's Coast trees. The Bitter Coast tree trunks fail the first check, so they
took the boundary-locked copy, which keeps every rim edge and is much heavier.

## Why it was not caught

The guard was measured over the v0.0.43-dev2 world's reduced meshes (+5.3 % triangles per model), but not
against the heap of the frames that hold the most of the changed meshes. The two Bitter Coast frames were
already within 75 KiB of their zone.

## Reproduction

Always: a full build with the v0.0.43-dev4 cell list and the dev3 shape guard stops at the CHIM heap gate on
both frames.

## Repair

The guard now tries the same reducer again before it falls back to the boundary-locked one. A part that loses
its height is reduced again at 1.5, 2, 3 and 4 times its target, smallest first, and the first copy that keeps
90 % of its height is used. Only when none does, the boundary-locked retry and then the source copy follow as
before (`tools/static_lod.py`, `SHAPE_GUARD_STEPS`; the flora profile in `tools/town_regions.py` sets it).
The previous guard stays selectable: a profile without `lod_shape_guard_steps` goes straight to the locked
retry.

Measured on the original meshes, triangles after reduction, old guard and new guard:

| Mesh | Source | Old guard | New guard | Change | Bark height kept |
| --- | ---: | ---: | ---: | ---: | --- |
| `flora_bc_tree_01` | 1,743 | 730 | 542 | -26 % | 93 % |
| `flora_bc_tree_02` | 1,688 | 716 | 553 | -23 % | 93 % |
| `flora_bc_tree_03` | 1,316 | 366 | 252 | -31 % | 93 % |
| `flora_bc_tree_04` | 1,376 | 381 | 222 | -42 % | 93 % |
| `flora_bc_tree_05` | 1,461 | 549 | 434 | -21 % | 97 % |
| `flora_bc_tree_06` | 1,339 | 201 | 169 | -16 % | 97 % |
| `flora_bc_tree_07` | 1,453 | 509 | 365 | -28 % | 93 % |
| `flora_tree_ac_01` | 1,672 | 161 | 161 | 0 % | 100 % |
| `flora_tree_ac_02` | 1,018 | 123 | 128 | +4 % | 100 % |

The other Bitter Coast trees (`_08` to `_12`) do not change. Over these 14 trees: 4,376 triangles with the old
guard, 3,466 with the new one (-21 %). The Azura's Coast trees, the reason for the guard, keep their full trunk
height.

## Verification

- `tests/test_static_lod.py`: the stepped retry is used before the locked one and stops at the first copy that
  fits; a profile without steps is the previous guard; the flora profile sets the steps. With the tester's own
  Morrowind data, `flora_tree_ac_01` still keeps over 90 % of its trunk height.
- To do: the next v0.0.43-dev4 full build passes the CHIM heap gate on both frames, and an in-game look at the
  Bitter Coast trees and at Azura's Coast (cells 16,7 and 16,9).

## Prevention

A change to a shared reducer profile is checked against the CHIM heap gate's tightest frames, not only against
the total triangle count, before it is merged.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

2026-10-20 audit: Stepped retry fb198af6/5a06dab5 in HEAD; v0.0.45 heap gate chim-heap.json ok:true over 1,351 frames incl. x-07/y-04 and x-08/y-04.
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
- [CHIM-STRIDER-RING-33](CHIM-STRIDER-RING-33.md): The closed-hull strider (MESH-LOD-OPEN-SEAMS-33, variant E) puts CHIM Balmora's active ring over the heap budget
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

- [CHIM-AZURA-FLOATING-FLORA-43](CHIM-AZURA-FLOATING-FLORA-43.md): Plant or tree pieces hang in the air at Azura's Coast (cell 16,7)
- [CHIM-BC-TREE-PYRAMID-BOX-47](CHIM-BC-TREE-PYRAMID-BOX-47.md): Bitter Coast trees (flora_bc_tree family) look like a pyramid trunk with a flat box floating above it

<!-- END GENERATED CATEGORY -->
