# CHIM-ZONE-RESERVE-EARLY-33: chim_reserve_kib is checked before the map's actors and precaches load, so it cannot keep the Hunk gap

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.36 (date not recorded) |
| Last checked | 9 October 2026, in v0.0.33-dev, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.33-dev (46 releases); the last look: first noticed, 9 October 2026. |
| Filed | By the developer, on 9 October 2026, time not recorded, in v0.0.33 |
| Closed | Not closed |
| Where | CHIM engine zone allocation (chim_world.c MapBegin) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 9 October 2026, in v0.0.33-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.33-dev, v0.0.39-rc1 (last seen) |
| Severity | medium: The engine's own Hunk safety margin is not enforced on CHIM maps; the heap audit only warns afterwards. |
| Family | Map heap and memory budget (`heap-memory`) |
| Feature | Speed and memory on the Amiga (`performance`) |
| CHIM | Performance ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source edd200f, engine edd200f, CHIM world unknown |
| CHIM engine version | CHIM 0.1.0, engine edd200f, world format 0.5 |
| Unknown because | found in source on a CHIM branch; no CHIM world build recorded with the finding |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-09: reported in v0.0.33-dev
- 2026-10-09: CHIM-ZONE-RESERVE-EARLY-33: reloads of frame maps without a stated figure: CHIM-ZONE-RESERVE-EARLY-33: the MiniWind build mw2-033c (from c4e14ab) ends 6.8 KB under the 2 MiB Hunk gap after a reload or `dbg tp` into CHIM Balmora (2,090,368 ...
- 2026-10-09: CHIM-SEYDA-HUNK-GAP-33 and CHIM-ZONE-RESERVE-EARLY-33: CHIM-SEYDA-HUNK-GAP-33: Seyda Neen's CHIM map ends its load with a Hunk gap of 1,099,456 bytes at the default zone (6,864 KiB), under the engine's 2 MiB safety: its frame map carries ...
- 2026-10-14: Renewed RC2 gameplay reports: CHIM-SEYDA-HUNK-GAP-33 and CHIM-ZONE-RESERVE-EARLY-33: 13 October 2026: exact RC1 native logs retain sub-2-MiB gaps, Seyda 2,091,392 bytes and Balmora 2,063,344.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.43 (19 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 9 October 2026](#status-9-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Exact RC1 evidence, 13 October 2026](#exact-rc1-evidence-13-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 9 October 2026

Open; cause measured. CHIM area: memory (zone and Hunk). Build: the test image of
CHIM-SEYDA-HUNK-GAP-33 (v0.0.32 release images, CHIM engine of v0.0.33-chim-engine, Seyda Neen
world `seyda-009`).

## Symptom

`chim_reserve_kib` (2,048 KiB) is meant to keep that much of the Hunk free beside the CHIM zone. On
Seyda Neen's CHIM map the Hunk gap still ends at 1,099,456 bytes:

| Map | Hunk low after the BSP | after actors | load peak | peak gap |
| --- | ---: | ---: | ---: | ---: |
| Seyda Neen CHIM (`seyda-chim.bsp`) | 825,744 | 8,832,768 | 10,434,880 | 1,099,456 |
| Balmora CHIM (`balmora-chim.bsp`) | 793,504 | 7,826,848 | 9,431,840 | 2,102,496 |
| Seyda Neen legacy region (`sn029`) | 5,144,832 | 5,497,696 | 7,109,616 | 4,424,720 |

## Where

`engine/aga/src/chim/chim_world.c`, `MapBegin`.

## How it happened

The zone is taken when the frame map starts, from `AW_SceneryBegin` inside `SV_SpawnServer`,
before `ED_LoadFromFile` spawns the map's entities and before the client's per-map allocations. Its
size is limited to what the Hunk has left at that moment less `chim_reserve_kib`. What loads after
it is not counted: on Seyda Neen 978,288 bytes of actors and sprites, then 1,589,344 bytes of
per-map client allocations (the same on every map: 1,589,344 on Balmora and on the prison ship).

## Why it was not caught

Balmora, the only CHIM town run in FS-UAE before, loads little after the zone, and the reserve
check gave no line when it could not hold.

## Reproduction

As CHIM-SEYDA-HUNK-GAP-33.

## Repair

Proposed: the zone is sized so the safety holds after the map has loaded: the frame map states what
the map loads beyond the zone (a worldspawn figure the builder writes from its heap model), the engine
leaves room for it and says when the measured load turned out larger. The builder's heap gate checks
the same whole-map rule, read from `tools/engine_limits.py`.

Builder side, in source on v0.0.33-chim-format (9 October 2026), not shipped: every frame map states
`"_chim_hunk_rest"` (`chim.frame_map.hunk_rest`): the client's per-map Hunk, each sprite that is not
streamed plus 512 bytes, and a 24 KiB margin. The margin comes from the engine's measurements: after
the zone, Balmora loads 20,256 bytes and Seyda Neen 26,432 bytes beyond the client and the sprites,
including a 12,768-byte temporary block. Balmora's frame map has no sprites, so it states 1,613,920
bytes against the 1,609,600 measured. The first load then leaves the 2 MiB gap without having to
learn it (the gap warning seen on MiniWind #3), and Balmora keeps its full 6,864 KiB zone: one 16 KiB
step less and its active ring (6,239,776 bytes) would no longer fit, which a margin above about
26 KB would cause. Seyda Neen's figure is 1,856 bytes higher than its statement; the engine measures it
and keeps it after the first load. Tests: `tests/test_chim_frame_map.py`.

## Verification

Pending.

## Prevention

A host test that the zone leaves the stated room, and the FS-UAE heap audit on every CHIM town.

## Exact RC1 evidence, 13 October 2026

13 October 2026, v0.0.39-rc1: exact-package inspection logs Balmora's post-load
Hunk gap at 2,063,344 bytes, below the 2 MiB safety by 33,808. The map's stated
post-zone use is 1,613,920 bytes and observed use is 1,647,776. A smaller next-
load zone is proposed by the running engine. First-load reserve safety remains
open; the scoped successful load is not a general memory or performance pass.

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
- [CHIM-STRIDER-RING-33](CHIM-STRIDER-RING-33.md): The closed-hull strider (MESH-LOD-OPEN-SEAMS-33, variant E) puts CHIM Balmora's active ring over the heap budget
- [CHIM-ZONE-BUDGET-33](CHIM-ZONE-BUDGET-33.md): The engine's default CHIM zone does not hold the active ring of Seyda Neen or of Balmora's south-west corner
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

<!-- END GENERATED CATEGORY -->
