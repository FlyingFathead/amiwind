# CHIM-SEYDA-HUNK-GAP-33: Seyda Neen's CHIM map leaves less than the 2 MiB Hunk-gap safety at the default zone

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 17 October 2026, in v0.0.42 |
| Last checked | 13 October 2026, in v0.0.39-rc2, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.39-rc2 (40 releases); the last look: a sighting, 13 October 2026. |
| Filed | By the developer, on 9 October 2026, time not recorded, in v0.0.33 |
| Closed | Not closed |
| Where | CHIM frame map of Seyda Neen (tools/chim/frame_map.py) and the engine's CHIM zone (chim_world.c) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 9 October 2026, in v0.0.33-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.33-dev, v0.0.39-rc1 (last seen) |
| Severity | high: Below the 2 MiB Hunk-gap safety, a larger load or a later allocation can run the Hunk out on Seyda Neen. |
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

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-09 | v0.0.33 | filed | - | - | - | - | the developer | - |
| 2026-10-09 | v0.0.33-dev | noticed | source | - | - | - | developer | - |
| 2026-10-13 | v0.0.39-rc2 | seen again | - | - | - | - | - | Scoped corrected-engine diagnostic repeats existing gap warnings: initial gap2091392B; post-reload stable2113264B but first-presented peak1586032B. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-09: reported in v0.0.33-dev
- 2026-10-13: seen again in v0.0.39-rc2: Scoped corrected-engine diagnostic repeats existing gap warnings: initial gap2091392B; post-reload stable2113264B but first-presented peak1586032B.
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
- [Scoped corrected-engine repeat, 13 October 2026](#scoped-corrected-engine-repeat-13-october-2026)
- [Post-pin RC2 package observation, 14 October 2026](#post-pin-rc2-package-observation-14-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 9 October 2026

Open; measured. CHIM area: memory (zone and Hunk). Build: a test image, not a playtest: the verified
v0.0.32 release images with the CHIM engine of v0.0.33-chim-engine (7e61215 and later), the Seyda
Neen CHIM world `seyda-009` (format 0.5) and its frame map made by `tools/chim/frame_map.py` from the
release image's own region maps; engine defaults `chim_zone_kib` 6,864, `chim_pool_kib` 384.

## Symptom

The engine's heap audit after loading Seyda Neen on CHIM, on the A1200 profile (2 MiB Chip, 16 MiB
Fast, 11 MiB Hunk), every load:

| Map | Hunk low after the BSP | after actors | load peak | peak gap |
| --- | ---: | ---: | ---: | ---: |
| Seyda Neen CHIM (`seyda-chim.bsp`) | 825,744 | 8,832,768 | 10,434,880 | 1,099,456 |
| Balmora CHIM (`balmora-chim.bsp`) | 793,504 | 7,826,848 | 9,431,840 | 2,102,496 |
| Seyda Neen legacy region (`sn029`) | 5,144,832 | 5,497,696 | 7,109,616 | 4,424,720 |

The peak gap ends 997,696 bytes under the engine's 2 MiB safety, and the audit says so ("hunk-gap
safety below 2 MiB") on every load. Balmora on CHIM keeps the safety by 5,344 bytes.

## Where

The frame map `maps/seyda-chim.bsp` (`tools/chim/frame_map.py`) and the engine's CHIM zone
(`engine/aga/src/chim/chim_world.c`, `chim_zone_kib`).

## How it happened

Apart from the zone (7,028,736 bytes), Seyda Neen's CHIM map uses 3,406,144 Hunk bytes at its
peak, Balmora's 2,403,104. The difference is the frame map: it carries all of the town's statics
(229 flora sprites) and its actors at once, 978,288 bytes, where a legacy region map loaded its own
part (`sn029`: 352,864 bytes). The zone default was set on Balmora (CHIM-ZONE-BUDGET-33).

## Why it was not caught

The CHIM heap gate (`tools/chim/heap.py`) checks the ring against the zone only, not the whole
map's Hunk; the engine's own reserve check runs too early (CHIM-ZONE-RESERVE-EARLY-33); no FS-UAE
run had loaded Seyda Neen on CHIM before.

## Reproduction

Load `maps/seyda-chim.bsp` with the default zone and read the heap audit's "peak gap".

## Repair

Builder side, in source on v0.0.33-chim-format (9 October 2026), not shipped and not yet run in
the engine: the frame map's `aw_static` and `aw_flora` entities are tagged to stream with their
chunks (`"_chim_chunk"`, `"_chim_box"`, worldspawn `"_chim_streamed_statics"`), and the worldspawn
states `"_chim_hunk_rest"` without their models. The engine side (skip them at load, build them with
their chunk) is the engine job's. Modelled on `seyda-009` (`chim.heap.frame_map_heap`, the image
step's new frame-map heap gate):
- 229 statics stream in the town map (954,414 bytes of models); the Hunk after the zone drops from
  2,580,400 (measured) to 1,589,344 bytes, so the whole-map rule leaves the full 6,864 KiB zone;
- the models now sit in the ring's chunks, one copy per ring as the engine holds them: the active
  ring grows from 5,683,920 to 5,905,568 bytes, 303,968 bytes of headroom in the 6,209,536-byte
  chunk room (6,130,912 with a copy per chunk); the load ring (6,672,816 bytes) is best-effort
  cache, never locked.
- The engine job measured the two halves together: without streaming the whole-map rule shrinks
  Seyda Neen's zone to 5,889 KiB and chunks fail for room; streaming and the engine's support must
  ship together.

Earlier analysis: the largest zone the rule allows on Seyda Neen is 5,888 KiB (11,534,336 - 2,097,152 -
3,406,144 bytes, rounded down to 16 KiB). Levers, any of them:
- the town's sprite statics streamed with their chunks (the builder's deferred 0.5 static records)
  instead of all in the frame map;
- fewer faces in the ring (distance detail);
- a 12 MiB Hunk, if the whole game keeps enough Fast RAM (to be measured);
- the zone sized from what the map still loads (CHIM-ZONE-RESERVE-EARLY-33), which keeps the safety
  but makes the ring's room smaller.

### Measured with the whole-map rule, 9 October 2026

With the engine's whole-map rule (CHIM-ZONE-RESERVE-EARLY-33) and the 11 MiB heap, the first load of
Seyda Neen in a session takes the full zone (the frame map states no figure yet); the next load leaves
room for the measured 2,580,384 bytes and takes 5,889 KiB. The ring then no longer fits: chunks fail
for room ("model 60, 386,912 bytes; largest free 217,344") and are activated without the model
(`chim_partial 1`, the ground stays). With the town's sprite statics streamed by their chunks the
frame map states 1,589,344 bytes and the rule allows the full 6,864 KiB again, so the engine rule and
the builder's streamed statics have to ship together.

## Verification

Pending.

## Prevention

The builder's heap gate checks the whole map's Hunk against the 2 MiB safety, not only the zone
(stated through `tools/engine_limits.py`), and an FS-UAE load of every CHIM town reads the audit.

## Exact RC1 evidence, 13 October 2026

13 October 2026, v0.0.39-rc1: exact-package FS-UAE inspection still reports a
Seyda Hunk gap of 2,091,392 bytes, 5,760 bytes below the 2 MiB safety. The
reported post-zone map use exceeds its stated figure by 5,808 bytes. Load and
scoped gameplay completed, but reserve safety remains open; no universal
memory/performance or maintainer acceptance is established.

## Scoped corrected-engine repeat, 13 October 2026

The two isolated diagnostics at corrected source4b968c2 use unchanged RC1 assets. Initial Seyda first presentation reports current gap2,091,392 bytes and peak gap2,090,672, both under the2,097,152-byte safety target. After the same-map development restart, current gap2,113,264 is above the target, while first-presented peak gap1,586,032 is below it and the safety warning remains. Distinguish stable and peak values; gameplay and observed AmigaDOS exit do not establish reserve safety or normal-speed performance. Record this under the existing issue without claiming a new regression, new world coverage or maintainer acceptance.

## Post-pin RC2 package observation, 14 October 2026

Exact RC2 package native inspection repeats startup hunk-reserve warnings and zone-full chunks 100/107 retries after water and land return. A playable scene and successful guest exit do not prove complete chunk recovery, memory headroom or performance acceptance. This remains an existing open finding.

These observations were recorded after source pin b6d759052f908f134ad2eaee1abb85c3aba7ca2d. This documentation continuation does not rewrite the sealed source archive, Linux update kit or inspection package. Maintainer acceptance and final v0.0.39 clearance remain pending.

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

<!-- END GENERATED CATEGORY -->
