# CHIM-READ-RUNS-33: CHIM crossings read little but in many separate runs, so FFS seeks dominate

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 3 times; something has to be done

- Reported with v0.0.43-dev2 at 2026-10-18 16:46 +0300: maintainer, 128 MB: small load pauses ('yoinks') when crossing the world now that most cells are CHIM
- Reported with v0.0.43-dev2 at 2026-10-18 16:48 +0300: maintainer: the same route was smoother in v0.0.42, so the crossing pauses got worse (regression); prefetch into spare RAM proposed
- Reported with v0.0.43-dev2 at 2026-10-18 16:59 +0300: maintainer: the pause matches 'maps/vf0866.chim first-presented' (frame map load) at cell -2,1, also entering Caldera

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 20 October 2026, in v0.0.46 |
| Last checked | 18 October 2026 13:59 UTC, in v0.0.43-dev2, a report |
| Status reason | Not seen or checked since v0.0.43-dev2 (36 releases); the last look: a sighting, 18 October 2026. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | CHIM model pack order and world format |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.33-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.33-dev (last seen) |
| Severity | medium: Crossings read little but in many runs, so FFS seeks dominate load time. |
| Family | Loading and disk reads (`disk-loading`) |
| Feature | Speed and memory on the Amiga (`performance`) |
| CHIM | World format ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.1.0, engine unknown, world format unknown |
| Unknown because | registered before found-in-build records existed; found on a CHIM development branch, the finding commit and world format were not recorded |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-08 | v0.0.32-dev1 | filed | - | - | - | - | someone not recorded | - |
| 2026-10-08 | v0.0.33-dev | noticed | source | - | - | - | audit | - |
| 2026-10-18 16:46 +0300 | v0.0.43-dev2 | seen again | - | - | - | - | - | maintainer, 128 MB: small load pauses ('yoinks') when crossing the world now that most cells are CHIM |
| 2026-10-18 16:48 +0300 | v0.0.43-dev2 | seen again | - | - | - | - | - | maintainer: the same route was smoother in v0.0.42, so the crossing pauses got worse (regression); prefetch into spare RAM proposed |
| 2026-10-18 16:59 +0300 | v0.0.43-dev2 | seen again | - | - | - | - | - | maintainer: the pause matches 'maps/vf0866.chim first-presented' (frame map load) at cell -2,1, also entering Caldera |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.33-dev
- 2026-10-08: CHIM world-format follow-up findings: FFS sweep, walk replay and per-placement visibility (branch v0.0.33-chim-format).
- 2026-10-08: First CHIM world-format build of Balmora: Balmora in CHIM format 0.1: 17.4 MB instead of 162 MB, crossings read 277 KB instead of 4.4 MB, but in many separate runs; visibility culls little; model faces still dominate.
- 2026-10-18: CHIM-CROSSING-SYNC-LOAD-43 and ENGINE-HEAP-FIXED-SIZE-43: the open-world pauses measured: CHIM-CROSSING-SYNC-LOAD-43: the open-world "yoinks" in v0.0.43-dev2 are the cell crossings.
- 2026-10-18 16:46 +0300: seen again in v0.0.43-dev2: maintainer, 128 MB: small load pauses ('yoinks') when crossing the world now that most cells are CHIM
- 2026-10-18 16:48 +0300: seen again in v0.0.43-dev2: maintainer: the same route was smoother in v0.0.42, so the crossing pauses got worse (regression); prefetch into spare RAM proposed
- 2026-10-18 16:59 +0300: seen again in v0.0.43-dev2: maintainer: the pause matches 'maps/vf0866.chim first-presented' (frame map load) at cell -2,1, also entering Caldera

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 3 times; something has to be done](#persisting-reported-3-times-something-has-to-be-done)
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

Open. Found by the first CHIM world-format build of Balmora (branch v0.0.33-chim-format, format 0.1).

Note (8 October 2026): the 36 ms per random seek quoted below came from a hard file in a Windows
folder shared into the container; on container-native storage it is about 18-21 ms
([BENCH-HOST-STORAGE-32](BENCH-HOST-STORAGE-32.md)). The emulator also cannot price the bytes read
([BENCH-DISK-BYTES-32](BENCH-DISK-BYTES-32.md)), so CHIM against the legacy layout over a whole
walk needs a hardware `awbench replay`.

## Symptom

A Balmora street crossing reads a median 277 KB (max 1.81 MB) instead of 4.43 MB, but in 24 separate
runs (median; up to 63) because newly needed models are scattered through the model pack. At the
measured 36 ms per random FFS seek (STREAM-FFS-SEEK-32) that is about 0.9 s per crossing, worse than
today's single 4.4 MB read (about 0.26 s at 17 MB/s).

## Where

CHIM model pack order (`tools/chim/`), `docs/chim/WORLD_FORMAT.md`.

## How it happened

Models are stored once, in mesh order, not in the order a walk needs them.

## Why it was not caught

First measurement of the format.

## Reproduction

The CHIM builder's crossing walk report for Balmora.

World format 0.2 (8 October 2026, branch v0.0.33-chim-format): one file per 3x3-chunk sector, each
model and texture stored once in the first sector that needs it. Balmora walk (70 doors, 83
crossings), estimated with a cost model fitted to FS-UAE FFS measurements (cycle-approximate 68040,
relative): median 4 / 3 / 3 read runs per crossing with 0 / 1 / 2 MiB extra cache (format 0.1: 11 /
9 / 6.5; today 1), median 32 / 16 / 11 ms per crossing (today 287 ms), largest 220 / 204 / 204 ms,
whole walk 4.2 / 3.3 / 2.7 s (today 4.8 s). Cost: about 1.2 MB more resident at peak and about 1.8x
the bytes read; entering the town cold reads 3.5 MB (about 247 ms). The cost model is not yet
checked against real reads (an `awbench` replay of the walk is next).

## Repair

Not yet: measure short forward seeks on FFS (emulator and hardware), then store models per frame in
first-need order (still once), read through small gaps, and prefetch ahead of the player.

## Verification

Pending.

## Prevention

Read runs per crossing in the validator report, with a limit.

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

Related bugs in other categories:

- [BENCH-DISK-BYTES-32](BENCH-DISK-BYTES-32.md): FS-UAE moves disk bytes at about 90 MB/s, so it cannot price what a walk reads
- [BENCH-HOST-STORAGE-32](BENCH-HOST-STORAGE-32.md): Emulator disk timings with the hard file in a Windows folder measure the PC, not FFS

<!-- END GENERATED CATEGORY -->
