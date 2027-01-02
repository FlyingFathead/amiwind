# AKULAKHAN-CHAMBER-32MB-STALL-53: Akulakhan's Chamber loads three times at 32 MB Fast RAM

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 6 times; something has to be done

- Reported with v0.0.64-dev2 at 2026-11-10 11:48 +0200: MiniWind akulakhan-chamber (2026_11_10_v0.0.64-dev2_miniwind-akulakhan-chamber-try3_8b67157), FS-UAE 32 MB Fast: dbg tp heartchamber from Balmora fails: the room's models need about 18,130 KiB, the zone and banks give 14,787 KiB after growing, a store model cannot be loaded, the load returns to Balmora (twice). The heart and Dagoth Ur are therefore not seen.
- Reported with v0.0.64-dev2 at 2026-11-10 12:13 +0200: Byte measurement of the room's 148 store models (18,579,456 bytes): planes 42.4 %, visibility 17.9 %, clipnodes 13.8 %, surfaces 9.3 %, texinfo 7.4 %, vertices and edges 3.2 %; textures 210,688 bytes. Cutting triangles moves little; the shortfall in the sandbox is the town cache held across the map change (ROOM-LOAD-KEEPS-EXTERIOR-CACHE-64).
- Reported with v0.0.66-dev10 at 2026-11-16 09:47 +0200: Checked in play (the endgame session ENDGAME-HEART-SESSION-66, run1 on the v0.0.66-dev10 image): the default room type loads at 32 MB Fast from Seyda Neen, 41 s, 1,943 KiB free inside (largest block 1,402 KiB).
- Reported with v0.0.67-dev1 at 2026-11-17 16:38 +0200: the chamber's room record (type 3) draws 45,562 faces; about 5,700 of them come from models converted heavier than their source (in_dagoth_scaffold00 three times at 1,599 faces from 360 triangles, the three in_dagoth_plate pieces at 661-796 faces from 52): CONVERT-HEAVIER-THAN-ORIGINAL-67
- Reported with v0.0.74 at 2026-12-18 02:31 +0200: At 32 MB of Fast RAM, Akulakhan's Chamber entered from the Facility Cavern leaves 2,091,072 bytes of the game heap free after its load, 6,080 bytes under the engine's 2 MiB safety line, and the free space falls to 1,875,840 bytes during the end fight; the engine prints its memory warning nine times over two entries in one run. The room loads in 12 to 16 seconds and the ending plays through; the automated run fails on the warning.
- Reported with v0.0.76-dev2 at 2026-12-24 09:25 +0200: Measured on the v0.0.76-dev2 build: the chamber's room models need 11,414,688 bytes against 19,700,096 available at 32 MB of Fast RAM. A run with the play share keeps 2,353,216 bytes of the game heap free after the load, above the 2 MiB line, with no memory warning. The end fight's lowest point is computed at about 2,137,984 bytes (the largest file the fight reads is a 215 KB voice line) and is to be confirmed in play.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 January 2027, in v0.0.79 |
| Last checked | 24 December 2026 07:25 UTC, in v0.0.76-dev2, a report |
| Status reason | Not seen or checked since v0.0.76-dev2 (3 releases); the last look: a sighting, 24 December 2026. |
| Filed | By a build check, on 28 October 2026, time not recorded, in v0.0.54 |
| Closed | Not closed |
| Where | Akulakhan's Chamber (the Heart Chamber), entered at 32 MB of Fast RAM |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 27 October 2026, in v0.0.53 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.53 (last seen) |
| Severity | medium: A slow room load at the required memory size; the room does load. |
| Family | Map heap and memory budget (`heap-memory`) |
| Feature | The fight in the chamber of the Heart (`quest-main-ending-chamber-fight`) |
| Playtest version | 2026_10_27_v0.0.53_final_45f4c426 |
| From commit | source 45f4c42, engine 45f4c42, CHIM world 45f4c42 |
| CHIM engine version | CHIM 0.2.2, engine 45f4c42, world format 0.13 |
| Platform or emulator | FS-UAE, 32 MB Fast, JIT off |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-27 | v0.0.53 | noticed | 2026_10_27_v0.0.53_final_45f4c426 | - | - | - | test | - |
| 2026-10-28 | v0.0.54 | filed | - | - | - | - | a build check | - |
| 2026-11-10 11:48 +0200 | v0.0.64-dev2 | seen again | - | - | - | - | - | MiniWind akulakhan-chamber (2026_11_10_v0.0.64-dev2_miniwind-akulakhan-chamber-try3_8b67157), FS-UAE 32 MB Fast: dbg tp heartchamber from Balmora fails: the room's models need about 18,130 KiB, the zone and banks give 14,787 KiB after ... |
| 2026-11-10 12:13 +0200 | v0.0.64-dev2 | seen again | - | - | - | - | - | Byte measurement of the room's 148 store models (18,579,456 bytes): planes 42.4 %, visibility 17.9 %, clipnodes 13.8 %, surfaces 9.3 %, texinfo 7.4 %, vertices and edges 3.2 %; textures 210,688 bytes. |
| 2026-11-16 09:47 +0200 | v0.0.66-dev10 | seen again | - | - | - | - | - | Checked in play (the endgame session ENDGAME-HEART-SESSION-66, run1 on the v0.0.66-dev10 image): the default room type loads at 32 MB Fast from Seyda Neen, 41 s, 1,943 KiB free inside (largest block 1,402 KiB). |
| 2026-11-17 16:38 +0200 | v0.0.67-dev1 | seen again | - | - | - | - | - | the chamber's room record (type 3) draws 45,562 faces; about 5,700 of them come from models converted heavier than their source (in_dagoth_scaffold00 three times at 1,599 faces from 360 triangles, the three in_dagoth_plate pieces at ... |
| 2026-12-18 02:31 +0200 | v0.0.74 | seen again | 2026_12_17_v0.0.74_full-v0.0.74-release_b4c5ce1 | `rifa4ef181ed` (interior, the base game; map file `Morrowind.esm`) | local -24 320 449; facing N 002, tilt P:-12; cell Akulakhan's Chamber, the arrival ledge (Interior spawn -24 320 449 on entry 1, -16 320 449 on entry 2; the HUD of still c1-ledge-far; global XYZ N/A, interior); Red Mountain; from a session report | - | journey | At 32 MB of Fast RAM, Akulakhan's Chamber entered from the Facility Cavern leaves 2,091,072 bytes of the game heap free after its load, 6,080 bytes under the engine's 2 MiB safety line, and the free space falls to 1,875,840 bytes during ... |
| 2026-12-24 09:25 +0200 | v0.0.76-dev2 | seen again | - | - | - | - | test | Measured on the v0.0.76-dev2 build: the chamber's room models need 11,414,688 bytes against 19,700,096 available at 32 MB of Fast RAM. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-27: reported in v0.0.53
- 2026-11-10 11:48 +0200: seen again in v0.0.64-dev2: MiniWind akulakhan-chamber (2026_11_10_v0.0.64-dev2_miniwind-akulakhan-chamber-try3_8b67157), FS-UAE 32 MB Fast: dbg tp heartchamber from Balmora fails: the room's models need about 18,130 KiB, the zone and banks give 14,787 KiB after ...
- 2026-11-10 12:13 +0200: seen again in v0.0.64-dev2: Byte measurement of the room's 148 store models (18,579,456 bytes): planes 42.4 %, visibility 17.9 %, clipnodes 13.8 %, surfaces 9.3 %, texinfo 7.4 %, vertices and edges 3.2 %; textures 210,688 bytes.
- 2026-11-16 09:47 +0200: seen again in v0.0.66-dev10: Checked in play (the endgame session ENDGAME-HEART-SESSION-66, run1 on the v0.0.66-dev10 image): the default room type loads at 32 MB Fast from Seyda Neen, 41 s, 1,943 KiB free inside (largest block 1,402 KiB).
- 2026-11-17 16:38 +0200: seen again in v0.0.67-dev1: the chamber's room record (type 3) draws 45,562 faces; about 5,700 of them come from models converted heavier than their source (in_dagoth_scaffold00 three times at 1,599 faces from 360 triangles, the three in_dagoth_plate pieces at ...
- 2026-12-18 02:31 +0200: seen again in v0.0.74: At 32 MB of Fast RAM, Akulakhan's Chamber entered from the Facility Cavern leaves 2,091,072 bytes of the game heap free after its load, 6,080 bytes under the engine's 2 MiB safety line, and the free space falls to 1,875,840 bytes during ...
- 2026-12-24 09:25 +0200: seen again in v0.0.76-dev2: Measured on the v0.0.76-dev2 build: the chamber's room models need 11,414,688 bytes against 19,700,096 available at 32 MB of Fast RAM.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.64-dev2 (10 November 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 6 times; something has to be done](#persisting-reported-6-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 10 November 2026](#status-10-november-2026)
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

## Status: 10 November 2026

Open and persisting. In the akulakhan-chamber MiniWind of the v0.0.64-dev2 line (FS-UAE, 32 MB Fast RAM) the chamber
did not load at all when it was entered from Balmora: its models need about 18,130 KiB, the memory zone and its banks
gave 14,787 KiB after growing, one store model could not be loaded and the game returned to Balmora, twice. The cause
of the shortfall is filed as ROOM-LOAD-KEEPS-EXTERIOR-CACHE-64: the town's model cache (3,888,880 bytes) is still held
when the room loads.

## Symptom

At 32 MB Fast RAM the chamber loaded three times before it was drawn (fill, grow by the free Fast RAM, grow by the
rest of the Hunk), which looked like a stall on the slow emulator preset. On the v0.0.64-dev2 line, entered from a
town, it does not load.

## Where

Akulakhan's Chamber (the Heart Chamber), the room's model store and the engine's room load.

## How it happened

The chamber is the largest room of the game: 148 store models of 18,579,456 bytes. Measured per model on
10 November 2026: planes 42.4 %, visibility 17.9 %, collision nodes 13.8 %, surfaces 9.3 %, texture info 7.4 %,
vertices and edges 3.2 %; the room's 62 textures take 210,688 bytes. The room needs more than half of the memory the
32 MB requirement leaves, so anything still held from the place before it decides whether it fits.

## Why it was not caught

The room heap check of the build measures each room on its own, with nothing loaded before it; it passed the chamber at
32 MB with 896 KB to spare.

## Reproduction

Build the akulakhan-chamber MiniWind, start it at 32 MB Fast RAM and type `dbg tp heartchamber` in Balmora.

## Repair

First the room load gives back the town's model cache before it grows its banks (ROOM-LOAD-KEEPS-EXTERIOR-CACHE-64).
The chamber's own bytes are mostly planes, visibility and collision nodes, not triangles, so a triangle cut alone would
move little; what the engine reads of those parts for a placed model is measured before any builder change.

## Verification

The chamber loads at 32 MB Fast RAM from Balmora in the MiniWind, the heart and Dagoth Ur are listed and drawn, and the
same on the Raspberry Pi 4B.

## Prevention

A room heap check that also counts what the largest town keeps across a map change.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Map heap and memory budget (`heap-memory`). The heap model must match what the loader actually allocates; strict heap gate, hard ceiling always fatal. See [families](README.md#families).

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

- [CONVERT-HEAVIER-THAN-ORIGINAL-67](CONVERT-HEAVIER-THAN-ORIGINAL-67.md): Some models convert to many more faces than their source triangles: surfaces whose texture repeats hundreds of times are split again and again at the texture extent limit

<!-- END GENERATED CATEGORY -->
