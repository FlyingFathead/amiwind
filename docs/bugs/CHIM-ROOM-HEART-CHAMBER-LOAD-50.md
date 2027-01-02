# CHIM-ROOM-HEART-CHAMBER-LOAD-50: entering Akulakhan's Chamber ends the game

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 4 times; something has to be done

- Reported with v0.0.50 at 2026-10-24 19:03 +0300
- Reported with v0.0.52-dev3 at 2026-10-26 14:10 +0200: Confirmed in the dev3 image: from Balmora at 32 MB the skeletal tables gave back 1589 KiB, the room loaded whole on try 3; the refuse-at-the-door part stays open
- Reported with v0.0.61 at 2026-11-07 (time not recorded): Seen again on the v0.0.61 release image in FS-UAE on Linux: the debug teleport to heartchamber stops on the Loading screen with the music playing; the console says the room record or models cannot be loaded; afterwards the teleport command says no game is running and the scene command says a scene is still loading, and nothing recovers the session (HEART-CHAMBER-LOAD-HANG-62).
- Reported with v0.0.66-dev10 at 2026-11-16 09:47 +0200: the endgame session ENDGAME-HEART-SESSION-66, run1 on the v0.0.66-dev10 image, FS-UAE JIT, 32 MB Fast, IDE: dbg tp heartchamber from Seyda Neen loaded the room in play after 41 s (one frame of 41,930 ms, 40,917 ms of it disk); the Heart (197602) and Dagoth Ur (262014) listed; inside, 1,943 KiB of Fast RAM free, largest block 1,402 KiB. The room models needed about 12,976 KiB against 12,597 KiB of zone and banks before growing (579 KiB of session memory given back first).

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 January 2027, in v0.0.79 |
| Last checked | 24 December 2026, in v0.0.76-dev4, a test, the fault not seen (time not recorded) |
| Status reason | Not seen or checked since v0.0.76-dev4 (3 releases); the last look: a confirmation (confirmed by a test), 24 December 2026. |
| Filed | By a build check, on 24 October 2026, time not recorded, in v0.0.50 |
| Closed | Not closed |
| Where | engine/aga/src/chim room load (room rifa4ef181ed); the CHIM chunk zone |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 24 October 2026, in v0.0.50 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.50 (last seen) |
| Severity | critical: the room cannot be loaded and the session is stranded afterwards; seen again on the v0.0.61 release image |
| Family | Map heap and memory budget (`heap-memory`) |
| Feature | The fight in the chamber of the Heart (`quest-main-ending-chamber-fight`) |
| CHIM | Engine streaming and memory ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_24_v0.0.50_final_ffb87463 |
| From commit | source ffb8746, engine ffb8746, CHIM world ffb8746 |
| CHIM engine version | CHIM 0.2.2, engine ffb8746, world format 0.12 |
| Platform or emulator | FS-UAE |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| confirmed by a test | a test module | v0.0.76-dev4 (2803911c30) | 2026-12-24 | test_aga_native_source scene test (room rifa4ef181ed short of memory: purge, retry, way back, LF5 box), test_chim_engine_native roomgrow and roomhandles, test_chim_room_fast_ram, test_load_fallbacks, test_recover_in_play, test_chim_room_heap, test_endgame_heart, test_heart_chamber_floor: 68 OK | Checked on the current source: a machine with less Fast RAM than the chamber's build mark (32 MB) is refused at the door with nothing loaded, and a load that still runs short of memory frees what it can, tries once more and then returns the player to where they came in with a message, instead of stopping the game. |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-24 | v0.0.50 | filed | - | - | - | - | a build check | - |
| 2026-10-24 | v0.0.50 | noticed | 2026_10_24_v0.0.50_final_ffb87463 | - | - | - | test | - |
| 2026-10-24 19:03 +0300 | v0.0.50 | seen again | - | - | - | - | - | - |
| 2026-10-26 14:10 +0200 | v0.0.52-dev3 | seen again | - | - | - | - | - | Confirmed in the dev3 image: from Balmora at 32 MB the skeletal tables gave back 1589 KiB, the room loaded whole on try 3; the refuse-at-the-door part stays open |
| 2026-11-07 | v0.0.61 | seen again | - | - | - | - | - | Seen again on the v0.0.61 release image in FS-UAE on Linux: the debug teleport to heartchamber stops on the Loading screen with the music playing; the console says the room record or models cannot be loaded; afterwards the teleport command ... |
| 2026-11-16 09:47 +0200 | v0.0.66-dev10 | seen again | - | - | - | - | - | the endgame session ENDGAME-HEART-SESSION-66, run1 on the v0.0.66-dev10 image, FS-UAE JIT, 32 MB Fast, IDE: dbg tp heartchamber from Seyda Neen loaded the room in play after 41 s (one frame of 41,930 ms, 40,917 ms of it disk); the Heart ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-24: reported in v0.0.50
- 2026-10-24 19:03 +0300: seen again in v0.0.50
- 2026-10-26 14:10 +0200: seen again in v0.0.52-dev3: Confirmed in the dev3 image: from Balmora at 32 MB the skeletal tables gave back 1589 KiB, the room loaded whole on try 3; the refuse-at-the-door part stays open
- 2026-11-07: seen again in v0.0.61: Seen again on the v0.0.61 release image in FS-UAE on Linux: the debug teleport to heartchamber stops on the Loading screen with the music playing; the console says the room record or models cannot be loaded; afterwards the teleport command ...
- 2026-11-16 09:47 +0200: seen again in v0.0.66-dev10: the endgame session ENDGAME-HEART-SESSION-66, run1 on the v0.0.66-dev10 image, FS-UAE JIT, 32 MB Fast, IDE: dbg tp heartchamber from Seyda Neen loaded the room in play after 41 s (one frame of 41,930 ms, 40,917 ms of it disk); the Heart ...
- 2026-12-24: confirmed by a test: a test module, v0.0.76-dev4 (2803911c30); test_aga_native_source scene test (room rifa4ef181ed short of memory: purge, retry, way back, LF5 box), test_chim_engine_native roomgrow and roomhandles, test_chim_room_fast_ram, test_load_fallbacks, test_recover_in_play, test_chim_room_heap, test_endgame_heart, test_heart_chamber_floor: 68 OK: Checked on the current source: a machine with less Fast RAM than the chamber's build mark (32 MB) is refused at the door with nothing loaded, and a load that still runs short of memory frees what it can, tries once more and then returns ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.50 (24 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 4 times; something has to be done](#persisting-reported-4-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 24 October 2026](#status-24-october-2026)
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

## Status: 24 October 2026

Open. Known in v0.0.50. The cause is found (below, corrected) and fixed in source on v0.0.51-dev, not shipped at the
time of writing: with the repaired engine, `dbg tp heartchamber` at 32 MB loads the room in play (365 placements, 135
models of 10,014 KiB, 5.0 seconds). Still open: a room that cannot load during play stops at the console instead of
refusing at the door.

## Symptom

Entering Akulakhan's Chamber (the Heart Chamber, the game's final room) shows the loading screen, then the game stops
to the console:

```
CHIM: room rifa4ef181ed: a model of the store could not be loaded
Host_Error: CHIM room map maps/rifa4ef181ed.chim (room rifa4ef181ed): its room record or models cannot be loaded
```

Seen with 32 MB of Fast RAM, FS-UAE with JIT, on the v0.0.50 final image (`2026_10_24_v0.0.50_final_ffb87463`),
entered with `dbg tp heartchamber` from Seyda Neen.

## Where

The CHIM room load (room `rifa4ef181ed`) and the CHIM model zone (`chim_zone.c`, sized by `chim_zone_kib`).

## How it happened

Corrected on 24 October 2026; the first reading below the line was wrong.

The chamber's models take 10.1 MiB ([CHIM-ROOM-CLIPNODE-BUDGET-48](CHIM-ROOM-CLIPNODE-BUDGET-48.md)), the CHIM zone of
a room about 6.9 MiB. The room fits the 32 MB minimum only with the automatic CHIM cache bank, and the builder marked
it for 32 MB on that assumption (an 8 MiB bank). The start of this run said `Memory: 13 MiB Fast RAM free of 32 MiB;
CHIM cache off (not enough extra Fast RAM, standard memory)`: the margin left to the system is 6 MiB at 32 MB, so the
budget was 7 MiB, and the first bank needed at least 8 MiB. No bank was made, the models did not fit, and the room load
ended the game. On 23 October the same profile had 14 MiB free and an 8 MiB bank: one MiB less free memory took the
whole bank away ([CHIM-AUTO-BANK-CLIFF-51](CHIM-AUTO-BANK-CLIFF-51.md)).

First reading, wrong: "the zone's largest free block was 26,336 bytes". That figure in the `Heap` lines is the largest
free block of Quake's small memory zone (`Z_Malloc`), the same at start-up before any map; it says nothing about the
CHIM zone.

## Why it was not caught

The room has been a CHIM room since v0.0.48 ([CHIM-ROOM-CLIPNODE-BUDGET-48](CHIM-ROOM-CLIPNODE-BUDGET-48.md)), and no
check entered it: the boot smokes load Seyda Neen and Balmora only. v0.0.50's named place `dbg tp heartchamber` was the
first thing that went in.

## Reproduction

Always: start a game with 32 MB of Fast RAM, `dbg tp heartchamber`.

## Repair

1. In source on v0.0.51-dev: the first automatic bank needs 4 MiB instead of 8 (`chim_zone.h CHIM_AUTO_FIRST`), so
   32 MB gets a 7 MiB bank and the chamber's 10.1 MiB fit the zone and the bank; the builder's model of a 32 MB start
   (`tools/engine_limits.py MEASURED_FAST`) has the v0.0.50 measurement, so its room marks and the engine agree.
2. Still to do: a room that cannot load during play is refused at the door with a message, never a stop to the
   console ([CHIM-ROOM-16MB-REFUSAL-48](CHIM-ROOM-16MB-REFUSAL-48.md) refuses by the build's mark only).

## Verification

A smoke that enters the heart chamber with `dbg tp heartchamber` at 32 MB and stays in play.

## Prevention

The release smokes enter the game's largest rooms, not only the two towns.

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

- [CHIM-ROOM-CLIPNODE-BUDGET-48](CHIM-ROOM-CLIPNODE-BUDGET-48.md): Akulakhan's Chamber cannot be made as a CHIM room: a model's collision exceeds the clipnode budget
- [LOAD-FATAL-ERRORS-67](LOAD-FATAL-ERRORS-67.md): Memory that runs out or a damaged map file while a place loads ends the game instead of going back where the player was

<!-- END GENERATED CATEGORY -->
