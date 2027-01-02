# CHIM-ZONE-BUDGET-33: The engine's default CHIM zone does not hold the active ring of Seyda Neen or of Balmora's south-west corner

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## Reported 2 times before the fix

- Reported with v0.0.50 at 2026-10-24 (time not recorded): 32 MB door and town checks: 567 zone-full retries over Seyda Neen, Balmora and Vivec with no automatic bank (CHIM-AUTO-BANK-CLIFF-51); 0 with the 7 MiB bank
- Reported with v0.0.51 at 2026-10-25 13:31 +0200: v0.0.51 final, 16 MB boot smoke: 480 zone-full lines, 345 in Seyda Neen at the start; the zone is locked by the active ring (6,714,272 of 6,720,256)

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 28 October 2026, in v0.0.54 |
| Last checked | 25 October 2026 11:31 UTC, in v0.0.51, a report |
| Status reason | Fixed in v0.0.51; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, in `docs/bugs/bugs.json`. |
| Filed | By the developer, on 9 October 2026, time not recorded, in v0.0.33 |
| Closed | By someone not recorded, on 28 October 2026, time not recorded, in v0.0.54; the maintainer's approval not recorded; fixed |
| Where | CHIM engine zone default (chim_world.c chim_zone_kib) and builder heap gate (chim/heap.py) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.33-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.51 |
| Severity | medium: The active ring of Seyda Neen and Balmora's south-west corner exceeds the default CHIM zone. |
| Family | Map heap and memory budget (`heap-memory`) |
| Feature | The builder, its caches and the gates (`builder`) |
| CHIM | Performance ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source fca02e9, engine fca02e9, CHIM world unknown |
| CHIM engine version | CHIM 0.1.0, engine fca02e9, world format 0.5 |
| Unknown because | found in source on the CHIM branch; no CHIM world build |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-08 | v0.0.33-dev | noticed | source | - | - | - | developer | - |
| 2026-10-09 | v0.0.33 | filed | - | - | - | - | the developer | - |
| 2026-10-24 | v0.0.50 | seen again | - | - | - | - | - | 32 MB door and town checks: 567 zone-full retries over Seyda Neen, Balmora and Vivec with no automatic bank (CHIM-AUTO-BANK-CLIFF-51); 0 with the 7 MiB bank |
| 2026-10-25 13:31 +0200 | v0.0.51 | seen again | - | - | - | - | - | v0.0.51 final, 16 MB boot smoke: 480 zone-full lines, 345 in Seyda Neen at the start; the zone is locked by the active ring (6,714,272 of 6,720,256) |
| 2026-10-28 | v0.0.54 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.33-dev
- 2026-10-08: v0.0.33-dev1: BUILD-ENV-FINGERPRINT-GLOBAL-33, merges for v0.0.33-dev1: BUILD-ENV-FINGERPRINT-GLOBAL-33: the v0.0.33-dev1 build reused 0 of 34 stages from the v0.0.32 release run, because the stair rule setting is an environment variable that goes into ...
- 2026-10-09: CHIM-CHUNK-LOAD-FAIL-33: Balmora chunks without room on the CHIM preview: CHIM-CHUNK-LOAD-FAIL-33: in the maintainer's playtest of the private CHIM preview, Balmora chunks failed to load ("zone full or bad data"), never recovered, left ...
- 2026-10-10: CHIM-PREDICT-VIVEC-LOW-36 and CHIM-DETAIL-BUDGET-SEAM-UNAUDITED-36; CHIM-FRAME-COORD-RANGE-33 measured: Found by the Vivec on CHIM preflight (milestone M3, phase 1: read-only, no build).
- 2026-10-24: seen again in v0.0.50: 32 MB door and town checks: 567 zone-full retries over Seyda Neen, Balmora and Vivec with no automatic bank (CHIM-AUTO-BANK-CLIFF-51); 0 with the 7 MiB bank
- 2026-10-25 13:31 +0200: seen again in v0.0.51: v0.0.51 final, 16 MB boot smoke: 480 zone-full lines, 345 in Seyda Neen at the start; the zone is locked by the active ring (6,714,272 of 6,720,256)

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.43 (19 October 2026)._

<!-- contents start -->
## Contents

- [Reported 2 times before the fix](#reported-2-times-before-the-fix)
- [Timeline](#timeline)
- [Status: 8 October 2026](#status-8-october-2026)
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

## Status: 8 October 2026

Open; performance. Found by the strict CHIM heap gate (`tools/chim/heap.py`) on the first Seyda Neen
world (milestone M2) and on Balmora's format 0.5 world, both built from the maintainer's own data.

## Symptom

The gate computes, at player positions every 64 units, what the engine's active ring needs at
once. The ring is the chunks whose box lies within the view distance plus hysteresis of the
player (`chim_chunks.c`: `Distance`, `ChimChunks_ActiveRadius`); the gate adds their terrain
blocks, the models they place, those models' textures and the chunk catalogues. Blocks are sized
as `AW_BrushBound` sizes them, with the target ABI. The decoded size is 1.31 times the disk
bytes, as the engine's own "CHIM: bound" log lines show (1.25-1.31). With the engine default
`chim_zone_kib` 6,656 KiB minus two 512 KiB frame-world slots (5,767,168 bytes):

| World | Peak | Where | Positions over budget | Benchmark cameras |
| --- | ---: | --- | ---: | --- |
| Seyda Neen | 6,536,720 B | town centre (224, -32) | 187 of 7,056 | 1, 2, 5 over (6.1-6.4 MB); 3, 4 under |
| Balmora | 6,239,776 B | south-west corner (-672, -672) | 36 of 9,216 | all 5 under (3.3-4.8 MB) |

FS-UAE runs of Balmora (the cameras and the street loop) showed no shortage, which fits: none of
them visits the south-west corner.

## Where

Engine `chim/chim_world.c` (`chim_zone_kib`), builder `tools/chim/heap.py` (`ZONE_KIB`).

## How it happened

The zone size was tuned on Balmora's walk (CHIM-ZONE-RING-THRASH-33) before a gate looked at
every position. Seyda Neen packs the ship, the silt strider and most of its 91 models into the
ring at the town centre.

## Why it was not caught

No heap gate covered CHIM worlds before format 0.5.

## Reproduction

`tools/chim_build.py --area seyda ... --validate --sdk SDK` with `ZONE_KIB` 6656: the heap gate
fails and names the position.

## Repair

Proposed, project decision pending:
- Interim (option A): a 7,680 KiB zone. The builder's `ZONE_KIB` is 7,680 and the engine cvar
  default must follow; a test checks that they agree. Seyda Neen then has 279,024 bytes of
  headroom, Balmora 575,968.
- Design (option B): the builder writes each world's required bank into `world.cwi`, the
  engine allocates that bank, and the gate checks it against the Hunk the map leaves.

## Verification

Pending: the engine default changed and FS-UAE runs at the peak positions.

### Measured: the Hunk room around the zone, 9 October 2026

FS-UAE (A1200 profile, 2 MiB Chip + 16 MiB Fast, 11 MiB Hunk), the verified v0.0.32 release
images with the CHIM engine of v0.0.33-chim-engine and B's CHIM worlds (Balmora `balmora-008`,
Seyda Neen `seyda-009`; frame maps built by `tools/chim/frame_map.py` from the release image's
own region maps), engine defaults `chim_zone_kib` 6,864 and `chim_pool_kib` 384. The engine's
heap audit after loading (peak = the load peak; the gap is what the Hunk has left):

| Map | Hunk low after the BSP | after actors | load peak | peak gap | Fast RAM free (largest) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Balmora CHIM (`balmora-chim.bsp`) | 793,504 | 7,826,848 | 9,431,840 | 2,102,496 | 1,432,320 (1,400,176) |
| Seyda Neen CHIM (`seyda-chim.bsp`) | 825,744 | 8,832,768 | 10,434,880 | **1,099,456** | 1,432,320 (1,399,168) |
| Seyda Neen legacy region (`sn029`) | 5,144,832 | 5,497,696 | 7,109,616 | 4,424,720 | 1,533,432 |
| Prison ship (`prison`, no zone) | 4,583,232 | 4,590,560 | 6,336,464 | 5,197,872 | 1,531,336 |
| Census and Excise Office (no zone) | 3,223,984 | 3,235,024 | 4,824,368 | 6,709,968 | 1,531,336 |
| Caius Cosades' house (no zone) | 1,845,968 | 1,848,448 | 3,448,832 | 8,085,504 | 1,531,336 |

The zone (7,028,736 bytes) is taken from the Hunk when a CHIM map starts and goes back at the next
map change; maps without a frame take none, so the ship and interiors do not limit it. Apart from
the zone, Balmora's CHIM map uses 2,403,104 Hunk bytes at its peak and Seyda Neen's 3,406,144:
Seyda's frame map carries all of the town's statics (229 flora sprites) and actors at once, where
a legacy region map carried its own part (`sn029`: 352,864 bytes for actors and statics, against
978,288 for the whole frame map). So the largest zone that keeps the engine's 2 MiB Hunk-gap
safety (11,534,336 - 2,097,152 - the map's other Hunk use, rounded down to 16 KiB):

- Balmora CHIM: 6,864 KiB (the default; 5,344 bytes to spare);
- Seyda Neen CHIM: 5,888 KiB. With the default 6,864 KiB the gap ends at 1,099,456 bytes, under
  the safety by 997,696, and the heap audit warns ("hunk-gap safety below 2 MiB") on every load;
- the ship and the interiors: not limited by the zone (no zone on those maps).

A zone of about 7.7 MB keeps the safety on neither town. `chim_reserve_kib` (2,048) does not
prevent this: it is checked when the zone is taken, before the frame map's actors, sprites and
precaches load. Fast RAM left about 1.40 MB in one piece on both towns, so one more MiB of Hunk
(`AMIWIND_HEAP_MB` 12) would fit with about 350 KB of Fast RAM to spare; untried.

### Measured: sharing texture mappings saves almost nothing, 9 October 2026

Faces' texture mappings (texinfo, 40 bytes on disk, 44 decoded) are about 38 of a face's bytes in
the ring. The builder already stores each mapping once per model (`tools/chim/models.py`
`texinfo_index`); what remains is distinct because Morrowind's UVs give almost every triangle its
own mapping. Over the worlds above and the Vivec Arena (`arena-001`):

| World | Texinfo per face | Distinct if shared per sector | Distinct if shared world-wide |
| --- | ---: | ---: | ---: |
| Balmora | 0.86 (86,395 records) | 98.6 % | 97.2 % |
| Seyda Neen | 0.63 (23,884 records) | 96.6 % | 95.4 % |
| Vivec Arena | 0.88 (31,811 records) | 97.2 % | 89.5 % |

An exact shared table saves 1.4-4.6 % of the texinfo of Balmora and Seyda Neen (under 1 % of
the ring's bytes) and 10.5 % in the Arena: not worth a format change. Rounding the mappings
changes the pixels and saves little (axes to 1/64 and offsets to 1 texel: about 7 % fewer; even a
visibly wrong 1/8 and 4 texels: 27 % in Balmora, 11 % in Seyda Neen). Unmeasured option: drop the
decoded `mipadjust` (44 to 40 bytes, about 9 % of texinfo; computed when needed, same pixels).
The levers that remain are fewer faces (distance detail) and the Hunk itself.

## Prevention

The strict heap gate runs on every CHIM build (`--builder chim`).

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

- [CHIM-CHUNK-LOAD-FAIL-33](CHIM-CHUNK-LOAD-FAIL-33.md): Balmora chunks fail to load on CHIM, never recover, and leave holes without ground
- [CHIM-ZONE-RING-THRASH-33](CHIM-ZONE-RING-THRASH-33.md): Balmora's chunk ring does not fit the default 6 MiB CHIM zone, so the cache thrashes

<!-- END GENERATED CATEGORY -->
