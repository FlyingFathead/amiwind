# CHIM-CROSSING-SYNC-LOAD-43: Every open-world cell crossing re-reads the world index and every earlier frame header in the main loop, then primes the ring with hundreds of small reads: 0.3-1.1 s pauses

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 20 October 2026, in v0.0.46 |
| Last checked | 18 October 2026, in v0.0.43-dev2, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.43-dev2 (36 releases); the last look: first noticed, 18 October 2026. Its last fix step: shipped, v0.0.57 (a6f1fdde62), 31 October 2026. |
| Filed | By the developer, on 20 October 2026, time not recorded, in v0.0.45 |
| Closed | Not closed |
| Where | chim_world.c MapBegin/ReadIndex, chim_chunks.c ChimChunks_Begin and the ring prime, every map change |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 18 October 2026, in v0.0.43-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.43-dev2 (last seen) |
| Severity | high: A pause of 0.3 to 1.1 s at every cell border outdoors (each exterior cell is its own frame map); the cost grows with the number of CHIM frames in the world |
| Family | Loading and disk reads (`disk-loading`) |
| Feature | Vvardenfell exteriors (`exterior-world`) |
| CHIM | Engine streaming and memory ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | 2026_10_18_v0.0.43-dev2_full-batch3_b55a5ce |
| From commit | source b55a5ce, engine b55a5ce, CHIM world b55a5ce |
| CHIM engine version | CHIM 0.2.1, engine b55a5ce, world format 0.7 |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a commit | v0.0.57 (1557f6c857) | 2026-10-19 | commit 1557f6c857 of 2026-10-19, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.57 | the commit that carries the fix of this entry (named in its own status line) |
| shipped | the v0.0.57 release | v0.0.57 (a6f1fdde62) | 2026-10-31 | the pushed v0.0.57 release is the tree of a6f1fdde62, which holds the fix commit 1557f6c857 (git merge-base --is-ancestor) | A pushed release holds the fix; it stays open until a check in play confirms it. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-18: reported in v0.0.43-dev2
- 2026-10-18: CHIM-CROSSING-SYNC-LOAD-43 and ENGINE-HEAP-FIXED-SIZE-43: the open-world pauses measured: CHIM-CROSSING-SYNC-LOAD-43: the open-world "yoinks" in v0.0.43-dev2 are the cell crossings.
- 2026-10-19: fixed in source: a commit, v0.0.57 (1557f6c857); commit 1557f6c857 of 2026-10-19, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.57: the commit that carries the fix of this entry (named in its own status line)
- 2026-10-31: shipped: the v0.0.57 release, v0.0.57 (a6f1fdde62); the pushed v0.0.57 release is the tree of a6f1fdde62, which holds the fix commit 1557f6c857 (git merge-base --is-ancestor): A pushed release holds the fix; it stays open until a check in play confirms it.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.61-dev1 (5 November 2026)._

<!-- contents start -->
## Contents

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

Reported by the maintainer on v0.0.43-dev2 (18 October 2026, 128 MB of Fast RAM): travelling through the open world
gives small load pauses ("yoinks") of about half a second, up to a second, where the game seems to stop while the
music plays on; the same route felt smoother in v0.0.42; towns such as Balmora feel fine
([CHIM-READ-RUNS-33](CHIM-READ-RUNS-33.md), reported twice).

## Where

Outdoors every exterior cell is its own CHIM frame map (1,295 of them in dev2, 1,115 in v0.0.42), so a cell border
is a map change. Each map change runs, inside one frame of the main loop:

1. `chim_world.c` `MapBegin`: `ReadIndex` reads and decodes the whole world index, `chim/world.cwi` (4.3 MB in dev2:
   33,000 file rows, 23,000 model rows), again for every map, although every map of the world reads the same file.
2. `chim_chunks.c` `ChimChunks_Begin`: the frame's first placement id is the sum of the placement counts of every
   earlier frame in the file table, so it opens every earlier frame's file and reads its header, up to about 1,300
   file opens per crossing, and finds each chunk's sector row with a linear search of the whole file table.
3. Two frames later, `ChimChunks_Prime`: the ring around the arrival is loaded before play, 50 to 55 chunks with
   their models and textures, in 300 to 580 separate small reads.

The music does not stop because the loader keeps the music fed between reads (`model.c` `AW_LoadAudioTick`): the
game loop itself is blocked.

## How it happened

The index and the frame walk were written for a world of a few town frames, where a map change was rare. The
regional CHIMport made every exterior cell a frame (v0.0.41-v0.0.43): a crossing every 15-20 s of walking, and the
index and the frame walk grow with the number of frames.

## Why it was not caught

The frame time was measured once a second (dbg rcount `pk`), which shows that a second had a long frame but not
what ran in it, and the map-load lines ("Scene ready: N ms") were not compared between releases on one route.

## Reproduction

FS-UAE, JIT, 128 MiB (or 16 MiB) Fast RAM: start the demo at Seyda Neen, noclip, heading 30 degrees, fly forward
180 s (12 cell crossings) with `chim spikes 100` (from this change): every crossing prints two spike lines, the map
start and the ring prime, with their parts.

Measured on 18 October 2026 (JIT, relative times, "Scene ready" per crossing; the private session tables keep the
lines):

| Build | RAM | Route: crossing median / max ms | seconds with a frame of 300 ms or more (of 178) |
| --- | --- | --- | --- |
| v0.0.42 release | 128 MiB | 357 / 489 | 3 |
| v0.0.43-dev2 | 128 MiB | 452-563 / 724-1,087 | 11-13 |
| v0.0.42 release | 16 MiB | 629 / 921 | 15 |
| v0.0.43-dev2 | 16 MiB | 573-654 / 807-2,051 | 12-19 |

Per crossing in dev2 (spike lines, 128 MiB): map start 280-750 ms, of it the index 92-184 ms and the rest of the
CHIM start 230-510 ms; ring prime 90-530 ms, 240-1,360 KiB in 290-580 reads. The heavier the arriving frame, the
longer its prime (frame 6,-5, 4 MB: 532 ms with 77 model loads; frame 3,-6, 0.3 MB: 112 ms). The legacy maps still
in the route cost 250-770 ms each (their map file 74-208 ms).

Why dev2 is worse than v0.0.42 on the same route: the engine is the same (no engine change between the two
commits); the world is larger (1,295 against 1,115 frames, index 4.3 against 4.0 MB), so the index decode and the
frame walk of every crossing take longer, and more of the route's cells are CHIM frames, whose map start costs more
than a light legacy map.

## Repair

v0.0.43 (branch v0.0.43-prefetch), with extra Fast RAM only (CHIM's cache banks, which survive map changes):

- **The world index stays in spare RAM** across maps and is checked against the file's size and head at each map
  start (`ReadIndex`): no read and no decode on a crossing.
- **Each frame's placement count is kept** the first time it is read, so the first placement id needs no file
  opens; the frame's sector rows come from one pass over the file table (`ChimChunks_Begin`). Same values.
- **Prefetch into spare RAM** (`chim/chim_prefetch.c`): the files of the cells the player is likely to enter are
  read ahead, 32 KiB in a frame where the ring read nothing, into the cache banks; a later read of the same bytes is
  copied from RAM (`Chim_PackRead`). Which cells: the current cell's quadrant names the nearest corner; the 2x2
  block meeting there is read first, the neighbour the heading's ray enters first leading (the largest first when
  the RAM is short for the block), then the current cell, then the rest of the 3x3 ring. The block moves only when
  the player is 1,024 units past the cell's midline. Read-ahead blocks are evicted before anything else when a real
  load needs memory (`chim_zone.c` `Victim`) and dropped on their own only for cells more than half a cell beyond the
  ring. At most 24 MiB and a quarter of the banks.
- **Frame spikes** (`chim spikes MS`, `aw_spike.c`): one console line for every frame of MS ms or more with what ran
  in it, and `chim spikes report`.

`chim prefetch 0` is the first method (every read from the disk, the index read with each map). Without banks
that survive a map change (the 16 MiB machine) nothing of this runs.

## Verification

18 October 2026, FS-UAE (68040 JIT, two sessions in parallel, loaded machine: compare within the table, not with other
days), the dev2 image as built (A) against the dev2 data with this engine, prefetch off (B) and on (C); the same
scripted runs: the open-world route (Seyda Neen, heading 30 degrees, 180 s), a square around the corner of cells 2,-7,
3,-7, 2,-6 and 3,-6 (four laps of 12 s), one heavy crossing (cell 10,0, 5.1 MB of frame files, into 11,0, 4.9 MB) and one
light crossing (0,-17 into 1,-17, 0.1 MB each). "Scene ready" per crossing, median / max ms:

| 128 MiB | Route | Seconds with a frame of 300 ms or more (of 178) | Corner | Heavy | Light |
| --- | --- | --- | --- | --- | --- |
| v0.0.42 release | 473 / 632 | 10 | 348 / 385 | 766 | 138 |
| A: dev2 as built (two runs) | 452-454 / 650-724 | 10-11 | 413-426 / 483-499 | 598-909 | 321-481 |
| B: this engine, prefetch off (24 MiB heap) | 445 / 630 | 8 | 366 / 465 | 676 | 387 |
| C: this engine, prefetch on (three runs) | 209-260 / 477-811 | 2-5 | 146-239 / 168-343 | 214-245 | 137-190 |

| 16 MiB | Route | Seconds with a frame of 300 ms or more | Corner |
| --- | --- | --- | --- |
| v0.0.42 release | 655 / 1,151 | 16 | 564 / 620 |
| A: dev2 as built | 654 / 2,051 | 19 | 610 / 836 |
| this engine (nothing to prefetch into, three runs) | 543-584 / 697-766 | 9-12 | 503-812 |

With the prefetch on, a crossing's map start no longer shows as a long frame (index 4-12 ms, the CHIM start 27-51 ms
instead of 230-510); the ring prime reads from RAM (290-440 reads served per crossing) and takes 60-140 ms on light
and middle cells, 210-480 ms where the arriving cell's models were never loaded (frame 6,-5: 77 model loads). Over one
session 17,000-18,000 reads came from RAM, 66 MB were read ahead in 1,850 slices (about 1 ms each in JIT, 25 ms at
worst), nothing read ahead was evicted for a real load, and circling the corner (16 crossings) read nothing again
from the disk for the four cells' files. The
legacy maps still in dev2's route are not helped (250-450 ms). At 16 MiB the engine runs the first method: no
read-ahead, the index read with every map, the same picture (a still at Seyda Neen is pixel-identical to dev2 as
built). The same poses with the prefetch off and on gave the same picture except one idle NPC's animation frame.

Slow preset (FS-UAE 68040 cycle-exact, standing in cell 2,-7 for 240 s at about 1.2 frames a second, 128 MiB): a
slice took 8 ms on average and 43 ms at worst; slices ran in a third of the frames until the nine cells around were
read (12.5 MB in 359 slices); the median frame was 824 ms with the prefetch on and 826 ms with it off. That run first
found a fault, fixed before this branch was gated: while the player had not moved since the map started the
prefetch planned again every frame and walked the whole file table, 66 ms a frame on the slow preset.

Long trip: five laps of Balmora, the Caldera area, Vivec and Seyda Neen (128 MiB, prefetch off and on): the Hunk use
at each spot was the same every lap and the engine's small zone kept the same free bytes (36,600; 36,800 with the
final engine) and blocks; 300 map
changes between two cells left both unchanged (its largest free run moves between 13 and 26 KB as Quake's allocator
walks the zone, without a trend): no memory accumulates.

Gate 2989 (all six parts, 4,753 tests). Unit tests: tests/test_chim_engine_native.py ChimPrefetchTests (16 MiB
baseline off, the plan and its order, byte-identical reads from RAM, hysteresis on a corner and along an edge,
read-ahead evicted first, the budget), tests/test_heap_size.py AutoHeapTests.

## Prevention

`chim spikes` names the work of every long frame, so a pause is tied to its mechanism in one run; the FS-UAE route
check (open world, town, a four-cell corner, one heavy and one light crossing) compares builds by crossing.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Loading and disk reads (`disk-loading`). Load time follows bytes read and seeks on FFS; measured with read counters, not wall time alone. See [families](README.md#families).

- [ACTOR-BASE-SPELL-ASK-READS-DISK-76](ACTOR-BASE-SPELL-ASK-READS-DISK-76.md): Each ask about a spell outside an actor's changed list reads the actor's table row and its base spell list from the disk again: the player's about nine times a script frame in a conversation
- [AREA-DATA-CHUNKS-59](AREA-DATA-CHUNKS-59.md): Requested: all game data in area chunks loaded with the area, not island-wide files read during play
- [AREA-TABLES-SLOW-READ-ON-LOAD-68](AREA-TABLES-SLOW-READ-ON-LOAD-68.md): Loading a Solstheim frame spent about two and a half seconds reading eight kilobytes of area tables
- [BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75](BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75.md): A barter offer freezes the game for about two seconds while the game's barter lines are read from the data file
- [BOUND-ACTORS-LOOKUP-STALL-72](BOUND-ACTORS-LOOKUP-STALL-72.md): After the Bound effects were given to every actor, the script stage searched the item index for all twelve bound items at every change of any effect, with frames of 12 to 30 seconds after an arrival in Seyda Neen
- [CENSUS-LOAD-SLOW-32](CENSUS-LOAD-SLOW-32.md): The Census and Excise Office takes 8-10 s to load in FS-UAE; other scenes 0.2-1.5 s
- [CHIM-READ-RUNS-33](CHIM-READ-RUNS-33.md): CHIM crossings read little but in many separate runs, so FFS seeks dominate
- [COMBAT-SETTINGS-REREAD-63](COMBAT-SETTINGS-REREAD-63.md): A combat settings file that lacks some keys is read again on every actor spawn
- [CONTAINER-WRITE-EINVAL-69](CONTAINER-WRITE-EINVAL-69.md): A generated docs page write fails once with an invalid-argument error from the container's view of the drive and succeeds on a second try
- [DIALOGUE-HEADER-OVERREAD-58](DIALOGUE-HEADER-OVERREAD-58.md): Dialogue table header check read past a buffer shorter than the header
- [ENGINE-FOPEN-TEXT-MODE-35](ENGINE-FOPEN-TEXT-MODE-35.md): Binary files (paks, maps) were opened in text mode
- [ENGINE-PAK-HEADER-TRUST-35](ENGINE-PAK-HEADER-TRUST-35.md): The pak loader trusted the header: a negative or oversized directory length sized a read into a 128 KiB stack array, and entry offsets were never checked
- [ENGINE-SYNC-IO-MAIN-LOOP-36](ENGINE-SYNC-IO-MAIN-LOOP-36.md): Disk reads and writes on the main loop wait without a bound: one lost reply stops the game
- [FIGHT-CORNERCLUB-LONG-FRAMES-75](FIGHT-CORNERCLUB-LONG-FRAMES-75.md): During a long automated fight in the Black Shalk Cornerclub, a third of the frames take more than half a second, opening about ninety files each
- [FIGHT-FRAMES-REOPEN-MODELS-74](FIGHT-FRAMES-REOPEN-MODELS-74.md): After fighters fall, every frame looks up about a hundred model files again
- [HANG-IDLE-DUSK-35](HANG-IDLE-DUSK-35.md): The game freezes with the music looping after the player is left idle for a few minutes outdoors, seen around sundown
- [HEART-CHAMBER-LOAD-HANG-62](HEART-CHAMBER-LOAD-HANG-62.md): The game stops on the Loading screen when teleporting to the heart chamber, with the music still playing
- [IMAGE-LOADS-SLOWER-66](IMAGE-LOADS-SLOWER-66.md): Area loads on the v0.0.66-dev2 image take 1.3 to 2.2 times as long as on v0.0.66-dev1 with the same file work (Vivec 13.6 s against 29.9 s)
- [LOADER-STALL-32](LOADER-STALL-32.md): One unexplained stall while loading the Mages Guild with the new loader
- [MWSCRIPT-RESULT-LONG-FRAME-62](MWSCRIPT-RESULT-LONG-FRAME-62.md): Running a dialogue result script holds one frame for 4.6 to 8.4 seconds while the script file is read
- [PERF-READAHEAD-29](PERF-READAHEAD-29.md): Outdoor cell/sub-cell crossing pauses and lost read-ahead
- [PI-BENCH-DISK-WORST-FRAME-63](PI-BENCH-DISK-WORST-FRAME-63.md): The worst disk frame of the standard Balmora bench on the Pi rose from 48 ms to 73 ms
- [ROOM-FIRST-LOAD-SLOW-67](ROOM-FIRST-LOAD-SLOW-67.md): The first load of a large room takes about ten seconds on the loading screen
- [ROOM-HLAALO-FATAL-EXIT-57](ROOM-HLAALO-FATAL-EXIT-57.md): Loading Hlaalo Manor from the console (map bmhlaalo, aw_quick_start map bmhlaalo) ends the game with a fatal exit and no message, after its actors spawn
- [ROOM-LOAD-LONG-FRAME-63](ROOM-LOAD-LONG-FRAME-63.md): A room load took one 19-second frame in a test session while a gate ran beside it
- [SESSION-STALL-AFTER-LONG-FRAME-62](SESSION-STALL-AFTER-LONG-FRAME-62.md): The game stops with its clock frozen right after a frame of several seconds spent on console output or file reads, in three of ten scripted Seyda Neen sessions
- [SEYDA-LOAD-HANG-30](SEYDA-LOAD-HANG-30.md): Rare freeze during a Seyda Neen region load
- [SEYDA-READ-SLOW-31](SEYDA-READ-SLOW-31.md): dev1 Seyda crossings read slower than the ov700 test image
- [SOUND-READ-FIVE-SECOND-FRAME-73](SOUND-READ-FIVE-SECOND-FRAME-73.md): One frame held for about 5 seconds while a single 47 KB sound file was read, with the inventory open
- [STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68](STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68.md): A script's StartCombat reads the fighter's sheet from disk before it knows that a fight slot is free
- [STREAM-FFS-SEEK-32](STREAM-FFS-SEEK-32.md): Random 16 KiB reads on FFS run at 0.44 MB/s and take most of the CPU

<!-- END GENERATED CATEGORY -->
