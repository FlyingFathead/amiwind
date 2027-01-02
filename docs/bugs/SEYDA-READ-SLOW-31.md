# SEYDA-READ-SLOW-31: dev1 Seyda crossings read slower than the ov700 test image

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 8 October 2026, in v0.0.31 |
| Last checked | 7 October 2026, in v0.0.31-dev1, a report (time not recorded) |
| Status reason | Fixed in v0.0.31-dev2; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.31 |
| Closed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.31; the maintainer's approval not recorded; fixed |
| Where | map loader file reads (Seyda Neen sub-cell crossings) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 7 October 2026, in v0.0.31-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.31-dev2 |
| Severity | medium: Crossings 0.10-0.21 s slower than the test image; a measured load slowdown. |
| Family | Loading and disk reads (`disk-loading`) |
| Playtest version | v0.0.31-dev1 |
| From commit | source and engine unknown |
| CHIM engine version | none: legacy engine |
| Unknown because | the build receipt records no source commit (builds before v0.0.32-dev1 were assembled from earlier images, not by the repository builder) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-07: reported in v0.0.31-dev1
- 2026-10-07: SEYDA-READ-SLOW-31: the maintainer playtest of dev2: The maintainer, playing v0.0.31-dev2: Seyda Neen is fast now.
- 2026-10-07: SEYDA-READ-SLOW-31: 16 KiB file buffer repairs and beats it
- 2026-10-08: CHIM world-format follow-up findings: FFS sweep, walk replay and per-placement visibility (branch v0.0.33-chim-format).

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 7 October 2026](#status-7-october-2026)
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

## Status: 7 October 2026

Open; tagged performance. Narrowed to the engine build that added ember
particles; not caused by what the embers do. Found before v0.0.31-dev1 was
shared. dev1 is still faster than v0.0.30 on every measured crossing.

Note (8 October 2026): the crossing timings below were taken with the hard files in a Windows folder
shared into the container. Such timings include host I/O and are likely inflated
([BENCH-HOST-STORAGE-32](BENCH-HOST-STORAGE-32.md)); compare them only within their batch. New disk
timings are taken with the hard files on container-native storage.

## Symptom

On the FS-UAE crossing route `seyda-east-y-300` (3 runs each), the dev1 disks
take 0.10-0.21 s longer per Seyda Neen sub-cell crossing than the earlier test
image with the same maps (ov700 layout on the v0.0.30 disks):

| Map | v0.0.30 | ov700 test | dev1 |
| --- | --- | --- | --- |
| sn017 | 0.59 s | 0.46 s | 0.56 s |
| sn019 | 0.89 s | 0.57 s | 0.73 s |
| sn014 | 0.81 s | 0.45 s | 0.66 s |

The whole difference is time spent inside the map loader's `fread` calls: the
same bytes in the same number of calls, with the rest of the load unchanged
(0.14-0.17 s).

## Where

The engine, at the step that added ember particles (`r_part.c` particle type
and spawner, `d_iface.h`, `quakedef.h`, `aw_guard_torch.c`). The exact
mechanism is still being measured.

## How it happened

Measured so far (all on the same ov700 test disk unless noted; runs compared
only within one batch, because parallel emulators slow every run by up to
25 %):

1. Host load is not the cause: a dev1 rerun with nothing else running was as
   slow.
2. The disk layout is not the cause: every Seyda map is one contiguous block
   run on both disks, and the dev1 disk with the v0.0.30 engine is fast.
3. The engine is the cause: the ov700 test disk with only the dev1 engine is
   slow (sn019 read 0.42 s -> 0.61 s).
4. Every engine build between v0.0.30 and dev1, one batch: equal up to the
   build before the embers, slow from the ember build on (sn019 read 0.52 s ->
   0.62 s, all six maps).
5. Behaviour against layout, one batch (sn019 read): v0.0.30 engine 0.47 s;
   dev1 engine 0.61 s; dev1 rebuilt 0.61 s (identical binary apart from the
   build-time string); dev1 with ember spawning switched off 0.60 s; v0.0.30
   plus 24 bytes of unused data 0.47 s; v0.0.30 plus a small unused function
   0.47 s.

So the slowdown follows the ember build even when no ember code runs, and
small layout changes to v0.0.30 do not reproduce it. Leading hypothesis: the
build changes the alignment of a buffer the C library reads through (its
stdio buffer is 1 KiB), and the 68040 copies unaligned memory more slowly.
Diagnostic builds that log those addresses are being measured.

## Why it was not caught

The ov700 layout was measured on the v0.0.30 engine; the dev1 engine and disk
were first measured together in the dev1 boot check. The crossing benchmark
was not part of the engine gates.

## Reproduction

`bench.py <disk> <label> seyda-east-y-300 N` with the engine overlaid per run
(`BENCH_ENGINE`), comparing per-map `read_s` within one batch.

6. Fix candidates, one batch, each on both engines (sn019 read / whole
   crossing): C library default 1 KiB buffer 0.51 / 0.71 s (v0.0.30 engine)
   and 0.63 / 0.82 s (dev1 engine); unbuffered 0.37 / 0.58 s and 0.36 /
   0.57 s (the engines become equal, so the slowdown lives in the library's
   buffered path); 16 KiB buffer 0.23 / 0.44 s and 0.26 / 0.47 s; 64 KiB
   buffer 0.17 / 0.40 s and 0.21 / 0.47 s. Diagnostic builds showed the
   library buffer has the same alignment in both engines, so alignment is
   not the mechanism.

## Repair

In source (not shipped at the time of writing): loose game files opened by `COM_FOpenFile` get a
16 KiB stdio buffer (`setvbuf`) instead of the C library's 1 KiB default. Map
loading needs far fewer AmigaDOS calls; on the dev1 engine whole Seyda
crossings drop from 0.70-0.91 s to 0.39-0.48 s (v0.0.30 was 0.54-0.71 s).
64 KiB was not taken: no net gain on the whole crossing, and longer single
reads delay music streaming on real hardware. A 10-15 % gap between the
engines remains with buffering; its cause is still unknown and stays open
here (next experiment: large direct reads into the game's own memory).

## Verification

Same-batch FS-UAE measurements above (2 valid runs per variant, all six
Seyda maps). `tests/test_file_read_buffer.py` guards the buffer setup. The
packaged build and a maintainer playtest are pending.

## Prevention

The crossing benchmark against the previous engine for every engine change
that ships, compared within one batch. Lessons:
[performance lessons learned](../performance/LESSONS_LEARNED.md).

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Repair shipped in v0.0.31-dev2 (16 KiB stdio buffer for loose files); same-batch FS-UAE: dev1 Seyda crossings 0.70-0.91 s -> 0.39-0.48 s (v0.0.30 0.54-0.71 s). Maintainer playtest of dev2, 7 October 2026: Seyda Neen is fast now, and Balmora too. Cause of the remaining 10-15 % gap between engines with buffering is unknown (unbuffered makes them equal). Owner acceptance pending. Timings taken with hard files in a shared Windows folder: likely inflated, compare within batch only (BENCH-HOST-STORAGE-32).
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Loading and disk reads (`disk-loading`). Load time follows bytes read and seeks on FFS; measured with read counters, not wall time alone. See [families](README.md#families).

- [ACTOR-BASE-SPELL-ASK-READS-DISK-76](ACTOR-BASE-SPELL-ASK-READS-DISK-76.md): Each ask about a spell outside an actor's changed list reads the actor's table row and its base spell list from the disk again: the player's about nine times a script frame in a conversation
- [AREA-DATA-CHUNKS-59](AREA-DATA-CHUNKS-59.md): Requested: all game data in area chunks loaded with the area, not island-wide files read during play
- [AREA-TABLES-SLOW-READ-ON-LOAD-68](AREA-TABLES-SLOW-READ-ON-LOAD-68.md): Loading a Solstheim frame spent about two and a half seconds reading eight kilobytes of area tables
- [BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75](BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75.md): A barter offer freezes the game for about two seconds while the game's barter lines are read from the data file
- [BOUND-ACTORS-LOOKUP-STALL-72](BOUND-ACTORS-LOOKUP-STALL-72.md): After the Bound effects were given to every actor, the script stage searched the item index for all twelve bound items at every change of any effect, with frames of 12 to 30 seconds after an arrival in Seyda Neen
- [CENSUS-LOAD-SLOW-32](CENSUS-LOAD-SLOW-32.md): The Census and Excise Office takes 8-10 s to load in FS-UAE; other scenes 0.2-1.5 s
- [CHIM-CROSSING-SYNC-LOAD-43](CHIM-CROSSING-SYNC-LOAD-43.md): Every open-world cell crossing re-reads the world index and every earlier frame header in the main loop, then primes the ring with hundreds of small reads: 0.3-1.1 s pauses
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
- [SOUND-READ-FIVE-SECOND-FRAME-73](SOUND-READ-FIVE-SECOND-FRAME-73.md): One frame held for about 5 seconds while a single 47 KB sound file was read, with the inventory open
- [STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68](STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68.md): A script's StartCombat reads the fighter's sheet from disk before it knows that a fight slot is free
- [STREAM-FFS-SEEK-32](STREAM-FFS-SEEK-32.md): Random 16 KiB reads on FFS run at 0.44 MB/s and take most of the CPU

Related bugs in other categories:

- [AW-20260928-01](AW-20260928-01.md): Prison ship to deck transition is intermittently very slow or freezes (FS-UAE)
- [BENCH-HOST-STORAGE-32](BENCH-HOST-STORAGE-32.md): Emulator disk timings with the hard file in a Windows folder measure the PC, not FFS

<!-- END GENERATED CATEGORY -->
