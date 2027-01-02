# RAM-REQUIREMENT-32MB-48: 16 MB of Fast RAM no longer holds the whole game; 32 MB is the safe minimum

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 24 October 2026, in v0.0.48 |
| Last checked | 23 October 2026, in v0.0.48-dev2, a report (time not recorded) |
| Status reason | Fixed in v0.0.48-dev2; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the maintainer, on 24 October 2026, time not recorded, in v0.0.48 |
| Closed | By someone not recorded, on 24 October 2026, time not recorded, in v0.0.48; the maintainer's approval not recorded; fixed |
| Where | Fast RAM requirement: boot check, engine start, launcher and emulator presets |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 23 October 2026, in v0.0.48-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.48-dev2 |
| Severity | medium: on 16 MB 14 outdoor frames overflow the model cache: models are evicted and loaded again, slower, not a crash |
| Family | Map heap and memory budget (`heap-memory`) |
| Playtest version | unknown |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | a memory budget measured over the whole world's placements, not one build |
| Platform or emulator | not in game (measured from the placed actors and room sets per frame, 22-23 October 2026) |

<!-- END GENERATED FACTS -->

_Last updated with AmiWind v0.0.48-dev2 (23 October 2026)._

<!-- contents start -->
## Contents

- [Status: 23 October 2026](#status-23-october-2026)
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

## Status: 23 October 2026

Fixed in v0.0.48-dev2 (branch v0.0.48-fast-ram-32). Decided for the project, 23 October 2026: for now the game
requires 32 MB of Fast RAM, the safe minimum, which should be enough for the entire game. More RAM is used
automatically. 16 MB still starts, with a warning, and loads more often.

## Symptom

With every outdoor NPC and creature placed, some outdoor frames need more model cache than a 16 MB machine has
room for. The engine then evicts models and loads them again from the disk: slower, not a crash. Until this change
the start-up check, the documentation and the emulator presets still named 16 MB as enough for the whole game.

## Where

The Fast RAM requirement: the start-up check (`engine/aga/boot/bootcheck.asm`, run by `S:startup-sequence` before
the engine), the engine's start (`engine/aga/src/sys_amiga.c`), the playtest launcher
(`tools/AmiWind-FS-UAE-launcher.py`), the emulator configs written with every build and playtest package
(`tools/emulator_configs.py`) and the play presets in `resources/emulators/`.

## How it happened

Measured 22 and 23 October 2026 with every outdoor NPC and creature placed (781 actors in the 336 CHIM region
frames):

- The 16 MB baseline leaves about 2.1 MB of model cache. 14 region frames need more; the worst, `rcp2_m7`, needs
  2.0 MB more. Actor models per frame are 624 KB at the median and 4.13 MB at most.
- With more RAM (measured with a 24 MiB game heap, about 15.7 MB of cache) every frame fits.
- Interiors share CHIM's room store: the largest Balmora room set is 4.10 MB against a 7.03 MB room zone.

The 16 MB figure dates from the first towns, before the whole island was on CHIM and before the actors outside the
towns were placed.

## Why it was not caught

The memory gates check each map against its heap and zone, not the model cache the actors of a frame need on the
smallest machine; the playtests ran with 128 MB from 21 October 2026.

## Reproduction

Start the game on 16 MB of Fast RAM and travel through the frames with the most actors (for example `rcp2_m7`):
the model cache evicts and reloads.

## Repair

- **Start-up check:** below 32 MB of Fast RAM (Exec's total, with 64 KiB of slack for the bytes Exec keeps) the
  Fast RAM row reads `Fast RAM: 16 MB (32 MB needed) [!] WARN` instead of `[x] OK`, never a failure. Under the
  checklist's closing line it prints

      -----------------------------------------------------
      NOTE: AmiWind has grown since v0.0.48: 32 MB of Fast RAM is now
      the minimum. Only 16 MB Fast RAM found, hence the game will
      start but may load more often.
      Press ENTER to continue anyway.
      Starting in 10 s...

  with the size found (rounded down to whole MB). The countdown never blocks (the maintainer, 23 October 2026:
  "let it run then even with 16MB but at least so that the user/player is warned"): after ten seconds, or at once
  with ENTER, it reads `Starting now.` and the game starts, so unattended runs at 16 MB go on by themselves.
  32 MB and more: the `[x] OK` row and the five-second countdown, as before. No new Amiga programs on the disk;
  the waits are in `engine/aga/boot/boot_wait.asm`.
- **Engine:** the same note, without the ENTER sentence (the start-up check already counted down), on the CLI before the
  heap is taken, on the console after start-up and on the startup logo. Nothing at 32 MB and more.
- **Heap sizing unchanged:** 16 MB keeps the built 11 MiB heap, 32 MB grows it to 13 MiB, 64 MB to 20 MiB and
  128 MB to 24 MiB, as since v0.0.45 ([ENGINE-HEAP-FIXED-SIZE-43](ENGINE-HEAP-FIXED-SIZE-43.md)); CHIM's caches and
  the read-ahead take what is left, as before.
- **Launcher and presets:** the playtest launcher, the emulator configs written with every build and playtest
  package, the play presets and the current version's presets start with 32 MB. 16 MB stays a launcher choice
  (entry 2, `--fast-ram 16`) with a warning; 64 and 128 MB are choices too. The measurement presets keep their
  16 MB on purpose (their figures stay comparable), and the A4000 presets keep the tester's 128 MB.
- The text and the 32 MB figure come from one place (`tools/project_version.py`, generated into the boot check and
  the engine).

## Verification

`tests/test_heap_size.py` (FastRamSafeMinimumTests): the maintainer's text word for word, the size rule at 16, 24,
31, 32, 64 and 128 MB, the generated boot rows, the assembled start-up check, and the engine's note compiled on the
host at 16 MB (shown) and at 32, 64 and 128 MB (nothing), and `boot_wait.asm` run on the host line by line:
nobody pressing a key (ten one-second rows, then the start), ENTER in the fourth second (the wait ends there),
another key (the count goes on), no console input (Delay), and the 32 MB five-second countdown; AutoHeapTests: the heap at 16, 32, 64 and 128 MB.
`tests/test_launcher_fast_ram.py`: the 32 MiB default, the 16 MiB warning, the presets. Not yet seen in the
emulator at 16 and 32 MB (an in-game measurement had the emulator).

## Prevention

A frame whose actors need more model cache than the safe minimum leaves should fail the memory gate: noted for the
gate work.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.48-dev2 (branch v0.0.48-fast-ram-32), decided for the project 23 October 2026: for now the game requires 32 MB of Fast RAM, the safe minimum, which should be enough for the entire game; more RAM is used automatically (heap 13 MiB at 32 MB, 20 at 64, 24 at 128, unchanged). Below 32 MB the boot check shows the Fast RAM row as [!] WARN and, under the checklist's closing line, the note 'NOTE: AmiWind has grown since v0.0.48: 32 MB of Fast RAM is now the minimum. Only N MB Fast RAM found, hence the game will start but may load more often. Press ENTER to continue anyway.' with a ten-second countdown under it (ENTER skips; it never blocks, so unattended 16 MB runs go on); the engine repeats the note without a wait on the CLI, the console and the startup logo. The launcher, the playtest packages' emulator configs and the shipped play presets start with 32 MB; 16 MB stays a choice with a warning. Found 22-23 October 2026 with every outdoor NPC and creature placed (781 actors in 336 CHIM region frames): 14 frames need more model cache than the 16 MB baseline gives (about 2.1 MB; worst rcp2_m7 over by 2.0 MB); actor models per frame 624 KB median, 4.13 MB max; with a 24 MiB heap (about 15.7 MB of cache) every frame fits; interiors: largest Balmora room set 4.10 MB of a 7.03 MB room zone; on 16 MB the engine evicts and reloads models: slower, not a crash.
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

- [CHIM-FRAME-16MB-REFUSAL-48](CHIM-FRAME-16MB-REFUSAL-48.md): Five CHIM region frames are over or within 64 KiB of the 16 MB heap budget: on 16 MB of Fast RAM (or with Extra RAM off) their rings may not fit the zone
- [CHIM-ROOM-16MB-REFUSAL-48](CHIM-ROOM-16MB-REFUSAL-48.md): On 16 MB of Fast RAM (or with Extra RAM off) a CHIM room larger than the zone ended the game with a host error at its door
- [ENGINE-FRAME-REFUSE-PROTOTYPE-48](ENGINE-FRAME-REFUSE-PROTOTYPE-48.md): The engine build stops on a missing prototype: AW_SceneFrameRefuse has no declaration

<!-- END GENERATED CATEGORY -->
