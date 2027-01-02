# CONTAINER-WRITE-EINVAL-69: A generated docs page write fails once with an invalid-argument error from the container's view of the drive and succeeds on a second try

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 5 times; something has to be done

- Reported with v0.0.69-dev7 at 2026-11-27 12:57 +0200: Seen again while copying the bug register into the next snapshot: page writes failed with an invalid-argument error and succeeded on later tries; the copy now retries and the register check runs after it.
- Reported with v0.0.72-dev2 at 2026-12-04 11:40 +0200: Seen again on the v0.0.72-dev2 line: the MWScript features page render failed once with the invalid-argument error when writing its JSON file and succeeded on the second try.
- Reported with v0.0.74-dev2 at 2026-12-14 19:45 +0200: Seen again on 14 December 2026: the generated roadmap page write failed twice with the invalid-argument error from the container's view of the drive and succeeded on the third try.
- Reported with v0.0.74-dev3 at 2026-12-15 04:20 +0200: Seen again: the register's feature page sync inside the shell container failed twice with an invalid-argument error when writing a page, and worked when run again.
- Reported with v0.0.74 at 2026-12-18 03:31 +0200: Seen again: a generated page write in the container was refused with the invalid-argument error four times in one evening, twice right after a merge left the page in conflict and twice in the feature table's refresh after a register change; each succeeded when run again.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 29 December 2026, in v0.0.77 |
| Last checked | 18 December 2026 01:31 UTC, in v0.0.74, a report |
| Status reason | Not seen or checked since v0.0.74 (5 releases); the last look: a sighting, 18 December 2026. |
| Filed | By a build check, on 26 November 2026, time not recorded, in v0.0.69-dev6 |
| Closed | Not closed |
| Where | the build container's mounted source tree, tools/docs_index.py write |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 26 November 2026, in v0.0.69-dev5 |
| Reproduction | once |
| Duplicate of | no |
| Persists in | v0.0.69-dev5 (last seen) |
| Severity | low: a release step stops once and has to be run again |
| Family | Loading and disk reads (`disk-loading`) |
| Feature | Containers (`containers`) |
| Playtest version | v0.0.69-dev6 line |
| From commit | source fd2014f, engine fd2014f, CHIM world fd2014f |
| CHIM engine version | CHIM 0.2.2, engine fd2014f, world format unknown |
| Unknown because | a docs step in the source tree, not a build |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-26 | v0.0.69-dev6 | filed | - | - | - | - | a build check | - |
| 2026-11-26 | v0.0.69-dev5 | noticed | v0.0.69-dev6 line | - | - | - | build | - |
| 2026-11-27 12:57 +0200 | v0.0.69-dev7 | seen again | - | - | - | - | - | Seen again while copying the bug register into the next snapshot: page writes failed with an invalid-argument error and succeeded on later tries; the copy now retries and the register check runs after it. |
| 2026-12-04 11:40 +0200 | v0.0.72-dev2 | seen again | - | - | - | - | - | Seen again on the v0.0.72-dev2 line: the MWScript features page render failed once with the invalid-argument error when writing its JSON file and succeeded on the second try. |
| 2026-12-14 19:45 +0200 | v0.0.74-dev2 | seen again | - | - | - | - | - | Seen again on 14 December 2026: the generated roadmap page write failed twice with the invalid-argument error from the container's view of the drive and succeeded on the third try. |
| 2026-12-15 04:20 +0200 | v0.0.74-dev3 | seen again | - | - | - | - | developer | Seen again: the register's feature page sync inside the shell container failed twice with an invalid-argument error when writing a page, and worked when run again. |
| 2026-12-18 03:31 +0200 | v0.0.74 | seen again | - | - | - | - | - | Seen again: a generated page write in the container was refused with the invalid-argument error four times in one evening, twice right after a merge left the page in conflict and twice in the feature table's refresh after a register ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-26: reported in v0.0.69-dev5
- 2026-11-27 12:57 +0200: seen again in v0.0.69-dev7: Seen again while copying the bug register into the next snapshot: page writes failed with an invalid-argument error and succeeded on later tries; the copy now retries and the register check runs after it.
- 2026-12-04 11:40 +0200: seen again in v0.0.72-dev2: Seen again on the v0.0.72-dev2 line: the MWScript features page render failed once with the invalid-argument error when writing its JSON file and succeeded on the second try.
- 2026-12-14 19:45 +0200: seen again in v0.0.74-dev2: Seen again on 14 December 2026: the generated roadmap page write failed twice with the invalid-argument error from the container's view of the drive and succeeded on the third try.
- 2026-12-15 04:20 +0200: seen again in v0.0.74-dev3: Seen again: the register's feature page sync inside the shell container failed twice with an invalid-argument error when writing a page, and worked when run again.
- 2026-12-18 03:31 +0200: seen again in v0.0.74: Seen again: a generated page write in the container was refused with the invalid-argument error four times in one evening, twice right after a merge left the page in conflict and twice in the feature table's refresh after a register ...

<!-- END GENERATED TIMELINE -->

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
