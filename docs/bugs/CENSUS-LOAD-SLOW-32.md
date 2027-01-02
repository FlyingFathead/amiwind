# CENSUS-LOAD-SLOW-32: The Census and Excise Office takes 8-10 s to load in FS-UAE; other scenes 0.2-1.5 s

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 8 October 2026, in v0.0.32-dev3, a report (time not recorded) |
| Status reason | Fixed in v0.0.33; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the developer, on 8 October 2026, time not recorded, in v0.0.32 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | Census and Excise Office scene load |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev3 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.33 |
| Severity | medium: Census office loads in 8-10 s against 0.2-1.5 s elsewhere in the emulator. |
| Family | Loading and disk reads (`disk-loading`) |
| Playtest version | v0.0.32-dev3 |
| From commit | source and engine 91a7eeb |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev3
- 2026-10-08: QC-AW-FLAME-SPAWN-32 and CENSUS-LOAD-SLOW-32: repaired in source, A/B/C/D: QC-AW-FLAME-SPAWN-32: the game logic now declares `aw_flame_size`, `aw_flame_shape` and the worldspawn `wad` key and spawns `aw_flame` by removing it, as id's ...
- 2026-10-08: CENSUS-LOAD-SLOW-32 cause; REMOTE-CONSOLE-LOG-COST-32 and DEBUG-TP-SHIP-FREEZE-32: CENSUS-LOAD-SLOW-32: cause confirmed in one FS-UAE container (loaded machine, relative numbers): dev3 Census 8.8-20.9 s with the remote console on ...
- 2026-10-08: v0.0.32-dev3: v0.0.32-dev3 smoke test findings: One FS-UAE session of the dev3 image (built from source 91a7eeb).

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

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

Open: cause confirmed, repaired in source with [QC-AW-FLAME-SPAWN-32](QC-AW-FLAME-SPAWN-32.md),
not yet in a built image. Tagged performance. Cause confirmed (8 October 2026, A/B/C/D in FS-UAE): the
slow load occurs only with the remote debugging console on (`aw_remote 1`, used by test sessions). With
it off, as in normal play, the dev3 image loads the Census office in 0.13-0.16 s; with it on, 8.8-20.9 s,
because each of the about 1,170 flame error lines per load is appended to the remote console log
([REMOTE-CONSOLE-LOG-COST-32](REMOTE-CONSOLE-LOG-COST-32.md)). Found in the v0.0.32-dev3 smoke test
(FS-UAE, build from source 91a7eeb, boot image f6e0d057..., world image 8c14d525...).

## Symptom

"Scene ready" times from one FS-UAE session (A1200 with 68040, JIT on, CPU speed max, remote
console on; emulator numbers are relative):

| Scene (map) | Scene ready | `aw_flame` entities |
| --- | --- | --- |
| census (`census.bsp`) | 7,816 ms, then 10,320 ms | 51 |
| prison (`prison.bsp`) | 1,530 ms | 8 |
| seyda (`sn029.bsp`, `intro_docks.bsp`) | 816, 296, 309, 364 ms | 0 |
| balmora (`bm019.bsp`) | 493 ms | 0 |
| vivec_arena | 239, 214 ms | 0 |

Every Census load also prints 51 blocks of entity errors
([QC-AW-FLAME-SPAWN-32](QC-AW-FLAME-SPAWN-32.md)).

## Where

Scene loading of maps with placed flames; the Census office is the map with the most flames.
The time goes into `Con_DebugLog` (`engine/aga/src/console.c`), which the remote console
(`aw_remote.c`) uses to append every console call to `AWCTL:console.log`.

## How it happened

Each flame makes 23 console calls ([QC-AW-FLAME-SPAWN-32](QC-AW-FLAME-SPAWN-32.md)): about 1,170
per Census load, 180 per prison ship load. With the remote console on, every call opens the session
log on the emulator's host-folder volume, seeks to its end, writes and closes it (Quake's
`-condebug` method). In FS-UAE that costs about 7-18 ms per call, so the flame errors alone take
8-21 s. With the remote console off the same lines still go to the engine's debug log file and the
console buffer, which costs almost nothing (B below). Normal play never had the slow load; test
sessions, which always run with the remote console on, did.

Measured 8 October 2026, A/B/C/D in one container (fresh copies of the dev3 image on a Docker
volume; one emulator per game logic, booted one after the other; `dbg tp` to each scene, three
rounds; host busy: other containers at 14-23 of 24 threads, so the absolute numbers are inflated and
only the ratios count). C and D use the dev3 image with only `progs.dat` replaced by the
QC-AW-FLAME-SPAWN-32 repair.

| Variant | Game logic | Remote console | census (51 flames), ms | prison (8), ms | balmora (0), ms |
| --- | --- | --- | --- | --- | --- |
| A | dev3 | on | 8,780 / 16,052 / 18,014 | 3,041 / 2,104 / 3,505 | 1,148 / 378 / 847 |
| B | dev3 | off | 129 / 130 / 161 | 169 / 200 / 174 | 222 / 261 / 291 |
| C | repaired | on | 215 / 200 / 414 | 559 / 246 / 258 | 765 / 343 / 466 |
| D | repaired | off | 131 / 216 / 115 | 209 / 137 / 186 | 245 / 211 / 399 |
| A again (drift control) | dev3 | on | 20,878 / 13,525 / 17,357 | 4,001 / 1,967 / 3,818 | 651 / 433 / 343 |

Other dev3 loads with the remote console on in the same container: Census 5,531, 7,625, 9,245,
20,358 and 21,668 ms. Census with the repaired game logic is within the range of the other scenes,
remote console on or off. The remaining spread of the remote-console runs (and the slower first
loads) is the per-call log cost, registered as
[REMOTE-CONSOLE-LOG-COST-32](REMOTE-CONSOLE-LOG-COST-32.md).

## Why it was not caught

Load times are read per scene by hand; no benchmark compares scene load times with each other, and
the remote console is on in every test session, so its cost is in every measurement.

## Reproduction

FS-UAE, the dev3 image, `aw_remote 1`: `dbg tp census` and read the "Scene ready: census, <ms>"
line; then the same command after `aw_remote 0` (read the line in the console).

## Repair

The Census office's console output comes from the flame entity errors; the repair of
[QC-AW-FLAME-SPAWN-32](QC-AW-FLAME-SPAWN-32.md) (game logic accepts `aw_flame`) removes it. No
engine change. The per-call cost of the remote console log itself stays open as
[REMOTE-CONSOLE-LOG-COST-32](REMOTE-CONSOLE-LOG-COST-32.md).

## Verification

Census "Scene ready" 200-414 ms with the remote console on and 115-216 ms with it off (variants C
and D above), against 8.8-20.9 s for the dev3 game logic with the remote console on. Pending: the
same check on the next image built from source.

## Prevention

`tests/test_entity_spawn_contract.py` keeps converter entities from printing load errors. Proposed:
the smoke test records every "Scene ready" time and fails on a scene far above the others or above
its previous build; load-time measurements state whether the remote console was on.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.33 (7d9049b, with QC-AW-FLAME-SPAWN-32): game logic accepts aw_flame; FS-UAE Census load 115-414 ms with the repaired logic, against 8.8-20.9 s.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Loading and disk reads (`disk-loading`). Load time follows bytes read and seeks on FFS; measured with read counters, not wall time alone. See [families](README.md#families).

- [ACTOR-BASE-SPELL-ASK-READS-DISK-76](ACTOR-BASE-SPELL-ASK-READS-DISK-76.md): Each ask about a spell outside an actor's changed list reads the actor's table row and its base spell list from the disk again: the player's about nine times a script frame in a conversation
- [AREA-DATA-CHUNKS-59](AREA-DATA-CHUNKS-59.md): Requested: all game data in area chunks loaded with the area, not island-wide files read during play
- [AREA-TABLES-SLOW-READ-ON-LOAD-68](AREA-TABLES-SLOW-READ-ON-LOAD-68.md): Loading a Solstheim frame spent about two and a half seconds reading eight kilobytes of area tables
- [BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75](BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75.md): A barter offer freezes the game for about two seconds while the game's barter lines are read from the data file
- [BOUND-ACTORS-LOOKUP-STALL-72](BOUND-ACTORS-LOOKUP-STALL-72.md): After the Bound effects were given to every actor, the script stage searched the item index for all twelve bound items at every change of any effect, with frames of 12 to 30 seconds after an arrival in Seyda Neen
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
- [SEYDA-READ-SLOW-31](SEYDA-READ-SLOW-31.md): dev1 Seyda crossings read slower than the ov700 test image
- [SOUND-READ-FIVE-SECOND-FRAME-73](SOUND-READ-FIVE-SECOND-FRAME-73.md): One frame held for about 5 seconds while a single 47 KB sound file was read, with the inventory open
- [STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68](STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68.md): A script's StartCombat reads the fighter's sheet from disk before it knows that a fight slot is free
- [STREAM-FFS-SEEK-32](STREAM-FFS-SEEK-32.md): Random 16 KiB reads on FFS run at 0.44 MB/s and take most of the CPU

Related bugs in other categories:

- [QC-AW-FLAME-SPAWN-32](QC-AW-FLAME-SPAWN-32.md): Every aw_flame entity prints load errors: the game logic has no aw_flame spawn function or aw_flame_size/aw_flame_shape fields
- [REMOTE-CONSOLE-LOG-COST-32](REMOTE-CONSOLE-LOG-COST-32.md): With the remote console on, every console line costs about 7-18 ms in FS-UAE

<!-- END GENERATED CATEGORY -->
