# CHIM-COLLISION-UNION-FALLBACK-41: Daedric ruin collision falls back to raw piece chains and puts Hla Oad's frames over the CHIM memory budget

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 2 times; something has to be done

- Reported with v0.0.68-dev1 at 2026-11-20 22:26 +0200: On Solstheim, 27 of 57 stored copies of an iceberg shard keep their raw collision piece chain because the collision compiler standard format cannot number the more than 32,767 nodes their union needs; compiled in its larger format they pass the standing check and take about half the memory.
- Reported with v0.0.68-dev1 at 2026-11-20 23:43 +0200: Two base-game meshes, a Vivec canton piece and the Mournhold temple, also keep their raw collision piece chain because the compiler refuses their union, most likely on the same format limit; a parasol tree keeps it for a small standing-check difference instead.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 December 2026, in v0.0.71 |
| Last checked | 20 November 2026 21:43 UTC, in v0.0.68-dev1, a report |
| Status reason | Not seen or checked since v0.0.68-dev1 (11 releases); the last look: a sighting, 20 November 2026. Its last fix step: shipped, v0.0.68-dev3 (9a91382c3, build 2026_11_21_v0.0.68-dev3_full-dev3_9a91382), 21 November 2026. |
| Filed | By the maintainer, on 16 October 2026, time not recorded, in v0.0.41 |
| Closed | Not closed |
| Where | CHIM region frames near Hla Oad: (-8,-5) (-8,-4) (-7,-5) (-7,-4) (-6,-4) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 16 October 2026, in v0.0.41-dev3 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.48-rc1 (last seen) |
| Severity | high: five ring-3 cells stay out of CHIM; any cell with large irregular ruins can hit it |
| Family | Map heap and memory budget (`heap-memory`) |
| Feature | Player movement (`movement`) |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_16_v0.0.41-dev3_full-rings0123-r3_b00e9c4 |
| From commit | source b00e9c4, engine b00e9c4, CHIM world b00e9c4 |
| CHIM engine version | CHIM 0.2.0, engine b00e9c4, world format 0.7 |
| Platform or emulator | not in game (the CHIM heap gate refuses the frames at build time) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.68-dev3 (cdc1d3da5) | 2026-11-21 | gate 12055 | Daedric ruin collision falls back to raw piece chains and puts Hla Oad's frames over the CHIM memory budget |
| shipped | the v0.0.68-dev3 snapshot build | v0.0.68-dev3 (9a91382c3, build 2026_11_21_v0.0.68-dev3_full-dev3_9a91382) | 2026-11-21 | the delivered build holds the commit (gate 12300) | Daedric ruin collision falls back to raw piece chains and puts Hla Oad's frames over the CHIM memory budget |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-16 | v0.0.41 | filed | - | - | - | - | the maintainer | - |
| 2026-10-16 | v0.0.41-dev3 | noticed | 2026_10_16_v0.0.41-dev3_full-rings0123-r3_b00e9c4 | - | - | - | maintainer | - |
| 2026-11-20 22:26 +0200 | v0.0.68-dev1 | seen again | - | - | - | - | - | On Solstheim, 27 of 57 stored copies of an iceberg shard keep their raw collision piece chain because the collision compiler standard format cannot number the more than 32,767 nodes their union needs; compiled in its larger format they ... |
| 2026-11-20 23:43 +0200 | v0.0.68-dev1 | seen again | - | - | - | - | - | Two base-game meshes, a Vivec canton piece and the Mournhold temple, also keep their raw collision piece chain because the compiler refuses their union, most likely on the same format limit; a parasol tree keeps it for a small ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-16: reported in v0.0.41-dev3
- 2026-11-20 22:26 +0200: seen again in v0.0.68-dev1: On Solstheim, 27 of 57 stored copies of an iceberg shard keep their raw collision piece chain because the collision compiler standard format cannot number the more than 32,767 nodes their union needs; compiled in its larger format they ...
- 2026-11-20 23:43 +0200: seen again in v0.0.68-dev1: Two base-game meshes, a Vivec canton piece and the Mournhold temple, also keep their raw collision piece chain because the compiler refuses their union, most likely on the same format limit; a parasol tree keeps it for a small ...
- 2026-11-21: fixed in source: a gated commit, v0.0.68-dev3 (cdc1d3da5); gate 12055: Daedric ruin collision falls back to raw piece chains and puts Hla Oad's frames over the CHIM memory budget
- 2026-11-21: shipped: the v0.0.68-dev3 snapshot build, v0.0.68-dev3 (9a91382c3, build 2026_11_21_v0.0.68-dev3_full-dev3_9a91382); the delivered build holds the commit (gate 12300): Daedric ruin collision falls back to raw piece chains and puts Hla Oad's frames over the CHIM memory budget

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.43 (19 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 2 times; something has to be done](#persisting-reported-2-times-something-has-to-be-done)
- [Timeline](#timeline)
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

## Symptom
The v0.0.41-dev3 build refused three ring-3 cells at the CHIM heap gate: frames (-8,-5),
(-8,-4) and (-7,-5) need 7,048,640 to 7,298,624 bytes against a 6,242,304-byte zone. They
stayed in the classic world, and so did their neighbours (-7,-4) and (-6,-4), left out so that no
classic cell is enclosed by CHIM cells. A five-cell rebuild (16 October 2026) peaks at 7,079,104
to 7,320,256 bytes.

## Where
The Daedric ruin of Ashurnibibi, Bitter Coast near Hla Oad. Five `ex_dae_ruin_*` meshes hold
67 % of the worst frame's peak. Their bytes are mostly collision, not drawn geometry:

| Model | Image bytes | Planes | Hull clipnodes | Nodes | Faces lump |
| --- | --- | --- | --- | --- | --- |
| `ex_dae_ruin_03` | 1,100,088 | 632,020 | 200,048 | 118,704 | 35,000 |
| `ex_dae_ruin_01` | 1,003,968 | 552,920 | 179,216 | 109,896 | 36,980 |
| `flora_bc_tree_02` (for scale) | 51,300 | 13,880 | none | 2,472 | 9,720 |

About 31,000 planes for about 1,750 drawn faces.

## How it happened
A large model's standing hull is compiled into one compact tree from its convex collision pieces
(`collision_bsp.compile_standing_checked`, the model's collision optimizer). For `ex_dae_ruin_01`,
`ex_dae_ruin_03` and `ex_dae_ruin_04_skew_02` that compile failed, and the converter kept the raw
chain of convex pieces (`collision_union_fallbacks` in the CHIM receipt). The irregular ruin surfaces
split into thousands of small pieces (`mesh_geometry.collision_parts`, 2-unit tolerance), each with its
own planes. The heap fallback then kept six ruin meshes as chains (`hull_fallback.kept_as_chain`).
The compile fails because qbsp refuses the brushes: `CheckFace: Found a non-convex face` (error size
0.01 to 28 units). A piece's hull comes from `ConvexHull`, which triangulates every flat side; the
triangles' normals differ by rounding, so one side was written as several almost identical planes and
qbsp made sliver faces of them. The receipt recorded only the mesh, and the stored error text was the
last 200 characters of qbsp's output, which were warning lines.

## Why it was not caught
- The heap report counts planes and nodes as "models_drawn"; only clipnodes count as collision, so the
  report pointed at drawn geometry and the mesh optimizer.
- A union fallback is listed in the receipt but is not an audit finding, and its error text is not
  recorded (it should name the mesh, its input hash and the check that failed).
- The tracker's memory-fit audit passed these cells while the build's heap gate refused them.

## Reproduction
`tools/chim_build.py --chim-regions-cells "-8,-5:l -8,-4:l -7,-5:l -7,-4:l -6,-4:l"` with
`--validate --sdk` at 87f6534: the CHIM heap gate fails on frame x-08/y-05 with 7,079,104 bytes.

## Repair
- Every fallback is logged and recorded with its reason (`collision_union_fallback_reasons` in the CHIM
  receipt: mesh, variant, packet SHA-256, error); a compile error leads with qbsp's exit code and error lines.
- `collision_bsp.compile_standing_checked`: a hull refused with a non-convex face is compiled once more with
  near-coplanar facets merged (qhull `C-0.01`). Hulls that compiled before are unchanged (same brushes, same
  cache key); the retry passes the same standing check (exactness against the pieces, hole patch).

Measured on the five cells (16 October 2026): no fallbacks left; frame peaks 5,878,528 / 5,882,688 /
6,119,680 / 6,116,944 / 2,258,560 bytes, all under the 6,242,304-byte zone; 10 compiled hulls checked,
0 inexact; validation passed; stair gate 8,202 steps and ramps, 0 failed. The dev4 world had 24 meshes
with this fallback (Dwemer ruins, Holamayan, a stronghold pylon, Telvanni and Vivec pieces); all take the
retry in the next build.

The mesh optimizer on every mesh does not help: it leaves the ruins as they are and makes merged
flora larger (frame x-07/y-04 peak 7,320,256 to 9,052,640 bytes).

## Verification
Builder side done (above). Pending: the five cells in a playtest build, and the ruin walked in game.

## Prevention
CHIMport cells report every collision union fallback as a finding with its reason, and the heap report
splits collision planes and nodes from drawn geometry. Guide: [CHIMport, when a cell does not fit](../chim/CHIMPORT.md#when-a-cell-does-not-fit-the-memory-budget).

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

- [CHIM-CAVE21-NONCONVEX-FACE-48](CHIM-CAVE21-NONCONVEX-FACE-48.md): The cave piece shared by in_moldcave_21, in_mudcave_21, in_pycave_21 and in_lavacave_21 has a non-convex face, so its collision falls back to the piece chain in every room that uses it
- [COLLISION-DISPARITY-WORLDWIDE-64](COLLISION-DISPARITY-WORLDWIDE-64.md): Collision data is far larger and deeper than the drawn meshes across the game

<!-- END GENERATED CATEGORY -->
