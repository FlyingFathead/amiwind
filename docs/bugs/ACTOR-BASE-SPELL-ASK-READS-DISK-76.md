# ACTOR-BASE-SPELL-ASK-READS-DISK-76: Each ask about a spell outside an actor's changed list reads the actor's table row and its base spell list from the disk again: the player's about nine times a script frame in a conversation

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 January 2027, in v0.0.79 |
| Last checked | 23 December 2026, in v0.0.76-dev2, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.76-dev2 (3 releases); the last look: first noticed, 23 December 2026. Its last fix step: shipped, v0.0.76 (5f696ee31, build 2026_12_25_v0.0.76_full-v0.0.76-release_5f696ee), 25 December 2026. |
| Filed | By a worker, on 23 December 2026 at 21:09 UTC, in v0.0.76-dev3 |
| Closed | Not closed |
| Where | the engine's actor table (id1/mwscript.awm); seen in Seyda Neen, Arrille's Tradehouse, in a conversation with Arrille (reference 331473); reproduced by the automated run of the macro mechanics/barter/barter_open_cost (tests/macros/mechanics/barter/barter_open_cost.session, the step at line 1; page docs/MACROS.md) |
| Map | `tradehouse` (interior, the base game) |
| Coordinates | local -24 -65 48; facing W 270, tilt P:7; cell Seyda Neen, Arrille's Tradehouse; Bitter Coast Region; from a session report |
| First noticed | 23 December 2026, in v0.0.76-dev2 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.76-dev2 (last seen) |
| Severity | medium: about nine table reads of 1 to 2 ms each a script frame on the emulated target, most of the scripts' 7 to 8 ms a frame in a conversation |
| Family | Loading and disk reads (`disk-loading`) |
| Feature | Speed and memory on the Amiga (`performance`) |
| Playtest version | v0.0.76-dev2 |
| From commit | source 84e7854, engine 84e7854, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine 84e7854, world format unknown |
| Unknown because | the run's report names the image and its source commit only; the world's commit and format were not read from the build's receipt |
| Build note | image 2026_12_23_v0.0.76-dev2_full-v0.0.76-dev2-try2_84e7854; CHIM version from the source commit's CHIM_VERSION |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a worker branch commit | v0.0.76-barterwin (63e477308d) | 2026-12-23 | tests/test_actorstate.py EngineTests.test_an_ask_about_the_same_base_list_reads_nothing_again, which fails on the base | The actor table keeps the player base spell list and the last other short one it read, so a second ask reads nothing; a changed spell list still answers from the change, and another actor reads its own list. Not seen in play: the in-play numbers come with the dev4 run of mechanics/barter/barter_open_cost. |
| shipped | the v0.0.76 release build | v0.0.76 (5f696ee31, build 2026_12_25_v0.0.76_full-v0.0.76-release_5f696ee) | 2026-12-25 06:03 +0200 | the delivered build's commit 5f696ee31 holds the fix commit 63e477308 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-23: reported in v0.0.76-dev2
- 2026-12-23: fixed in source: a worker branch commit, v0.0.76-barterwin (63e477308d); tests/test_actorstate.py EngineTests.test_an_ask_about_the_same_base_list_reads_nothing_again, which fails on the base: The actor table keeps the player base spell list and the last other short one it read, so a second ask reads nothing; a changed spell list still answers from the change, and another actor reads its own list.
- 2026-12-25 06:03 +0200: shipped: the v0.0.76 release build, v0.0.76 (5f696ee31, build 2026_12_25_v0.0.76_full-v0.0.76-release_5f696ee); the delivered build's commit 5f696ee31 holds the fix commit 63e477308 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Possibly related

Entries that are probably the same fault seen another way, or that may share its cause; each keeps its own timeline. One listed here as fixed or closed may have come back: read its history and check its guard before calling this one new.

- Possibly related: [BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75](BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75.md) (open): A barter offer freezes the game for about two seconds while the game's barter lines are read from the data file. Why: Both are disk reads while the Barter window is open at the same merchant; these table reads go on every script frame at the same rate on the first and the second page, so they are not the first page long frame.

## Bugs in the same category

Family: Loading and disk reads (`disk-loading`). Load time follows bytes read and seeks on FFS; measured with read counters, not wall time alone. See [families](README.md#families).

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
- [SEYDA-READ-SLOW-31](SEYDA-READ-SLOW-31.md): dev1 Seyda crossings read slower than the ov700 test image
- [SOUND-READ-FIVE-SECOND-FRAME-73](SOUND-READ-FIVE-SECOND-FRAME-73.md): One frame held for about 5 seconds while a single 47 KB sound file was read, with the inventory open
- [STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68](STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68.md): A script's StartCombat reads the fighter's sheet from disk before it knows that a fight slot is free
- [STREAM-FFS-SEEK-32](STREAM-FFS-SEEK-32.md): Random 16 KiB reads on FFS run at 0.44 MB/s and take most of the CPU

<!-- END GENERATED CATEGORY -->
