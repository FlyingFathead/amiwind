# FIGHT-FRAMES-REOPEN-MODELS-74: After fighters fall, every frame looks up about a hundred model files again

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 3 times; something has to be done

- Reported with v0.0.75-dev2 at 2026-12-18 18:10 +0200: Seen again with no fight on the v0.0.75-dev2 image: after entering Arrille's Tradehouse in Seyda Neen through its back door, every frame looked up about 140 model files again (the same few models, the trader's among them) and the room ran at about 2 frames a second for over a minute; entered by its front door in another run, it settled within 3 seconds.
- Reported with v0.0.75-dev2 at 2026-12-18 19:18 +0200: Also seen without any fight: arriving in Arrille's Tradehouse by its back door, every frame read the room's people and item models from disk again for over a minute, at about 2 frames a second, while the player's first-person arms were kept in memory beside the body; arriving by the front door, with only the body kept, it settled at once.
- Reported with v0.0.75-dev3 at 2026-12-19 03:08 +0200: Seen again on the v0.0.75-dev3 build when entering Arrille's Tradehouse by its back door: the frame stays busy reading models again; the fix for this case is in the next development snapshot.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 31 December 2026, in v0.0.78 |
| Last checked | 19 December 2026 01:08 UTC, in v0.0.75-dev3, a report |
| Status reason | Not seen or checked since v0.0.75-dev3 (4 releases); the last look: a return, 19 December 2026. Its last fix step: shipped, v0.0.76 (5f696ee31, build 2026_12_25_v0.0.76_full-v0.0.76-release_5f696ee), 25 December 2026. Came back 1 time; last between v0.0.75-dev3 and v0.0.75-dev3. |
| Filed | By the developer, on 16 December 2026 at 03:16 UTC, in v0.0.74-dev7 |
| Closed | Not closed |
| Reopened | &bull; 19 December 2026, 01:08 UTC, version v0.0.75-dev3 |
| Where | The Black Shalk Cornerclub in Vivec (map vqi005, Interior, base game), after two of the three attackers died in the fight at about local 184 -101 -16, and on the walk to the door (reference 217865) at local -6 -6 0 facing S 192, tilt P:0; reproduced by the automated run of the macro quests/main/from_mehra_milo_to_huleeya (tests/macros/quests/main/from_mehra_milo_to_huleeya.awdbg, the step at line 37; page docs/macros/quest-main.md) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 16 December 2026, in v0.0.74-dev7 |
| Reproduction | once |
| Duplicate of | no |
| Persists in | v0.0.75-dev3 (last seen) |
| Severity | high: Regressed in v0.0.75-dev3 (was medium): the room ran at about one frame a second for over thirty frames during and after the fight |
| Family | Loading and disk reads (`disk-loading`) |
| Feature | Speed and memory on the Amiga (`performance`) |
| Regression guard | No guard recorded: no look book page and no REGRESSION marker names it |
| Regression window | Came back between v0.0.75-dev3 (f5d89c5) and v0.0.75-dev3 (02c1afe) |
| Playtest version | v0.0.74-dev7 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a worker branch commit | v0.0.76-dbgplay (020e2ef39) | 2026-12-24 | tests/test_fight_frames_cache.py and tests/aga_fight_frames_cache_test.c on the real model cache: a frame after the deaths performs no model file lookup at the default setting (0 lookups in frames 2-40; the old engine 858), seventeen models in room for sixteen read two a frame instead of seventeen, and the Classic setting keeps the same cache byte for byte | The fight posed every fighter's held set each frame, the fallen ones' too, and each pose loaded the fighter's model to read its animation table, making unseen models the newest in the cache and reading them from disk again once evicted; with the view's models this exceeded the cache at 32 MB and every model was read again each frame. The pose now reads the table of a model in memory without promoting it, else the table it was posed on last, and the cache keeps each frame's models apart from the previous frame's so only the overflow is read again. Not yet seen in play. |
| shipped | the v0.0.76 release build | v0.0.76 (5f696ee31, build 2026_12_25_v0.0.76_full-v0.0.76-release_5f696ee) | 2026-12-25 06:03 +0200 | the delivered build's commit 5f696ee31 holds the fix commit 020e2ef39 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-12-16 | v0.0.74-dev7 | noticed | v0.0.74-dev7 | - | - | - | test | - |
| 2026-12-16T03:16Z | v0.0.74-dev7 | filed | - | - | - | - | the developer | - |
| 2026-12-18 18:10 +0200 | v0.0.75-dev2 | seen again | 2026_12_18_v0.0.75-dev2_full-v0.0.75-dev2_e1f5daf | `tradehouse` (interior, the base game; map file `maps/tradehouse.chim`) | local -89 -1415 -85; facing N 000, tilt P:0; cell Seyda Neen, Arrille's Tradehouse; Bitter Coast Region; from a picture's debug HUD | - | journey | Seen again with no fight on the v0.0.75-dev2 image: after entering Arrille's Tradehouse in Seyda Neen through its back door, every frame looked up about 140 model files again (the same few models, the trader's among them) and the room ran ... |
| 2026-12-18 19:18 +0200 | v0.0.75-dev2 | seen again | 2026_12_18_v0.0.75-dev2_full-v0.0.75-dev2_e1f5daf | `tradehouse` (interior, the base game; map file `maps/tradehouse.chim`) | local -89 -1415 -84; facing N 000, tilt P:0; cell Seyda Neen, Arrille's Tradehouse; Bitter Coast Region; from the console | - | journey | Also seen without any fight: arriving in Arrille's Tradehouse by its back door, every frame read the room's people and item models from disk again for over a minute, at about 2 frames a second, while the player's first-person arms were ... |
| 2026-12-19 03:08 +0200 | v0.0.75-dev3 | seen again | - | - | - | - | - | Seen again on the v0.0.75-dev3 build when entering Arrille's Tradehouse by its back door: the frame stays busy reading models again; the fix for this case is in the next development snapshot. |
| 2026-12-19T01:08Z | v0.0.75-dev3 | came back | 2026_12_18_v0.0.75-dev3_full-v0.0.75-dev3_02c1afe | - | - | - | the developer | Came back between v0.0.75-dev3 (f5d89c5) and v0.0.75-dev3 (02c1afe). |

Reopened, oldest first (each return, with its regression window: the cause lies between the closing's commit and the commit it was seen at):

| n | When | Version | Window | Where | What |
| --- | --- | --- | --- | --- | --- |
| 1 | 19 December 2026, 01:08 UTC | v0.0.75-dev3 | Came back between v0.0.75-dev3 (f5d89c5) and v0.0.75-dev3 (02c1afe) | not recorded | Seen again on the v0.0.75-dev3 build when entering Arrille's Tradehouse by its back door: the frame stays busy reading models again; the fix for this case is in the next development snapshot. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-16: reported in v0.0.74-dev7
- 2026-12-18: Before the regression: fixed in source, v0.0.75-dev3 line (f5d89c5, branch v0.0.75-framefiles) (a worker commit; tests/aga_cache_pinned_top_test.c (tests.test_aga_native_source test_pinned_blocks_leave_the_area_models_one_room); engine ...
- 2026-12-18 18:10 +0200: seen again in v0.0.75-dev2: Seen again with no fight on the v0.0.75-dev2 image: after entering Arrille's Tradehouse in Seyda Neen through its back door, every frame looked up about 140 model files again (the same few models, the trader's among them) and the room ran ...
- 2026-12-18 19:18 +0200: seen again in v0.0.75-dev2: Also seen without any fight: arriving in Arrille's Tradehouse by its back door, every frame read the room's people and item models from disk again for over a minute, at about 2 frames a second, while the player's first-person arms were ...
- 2026-12-19 01:43 +0200: Before the regression: shipped, v0.0.75-dev3 (02c1afe7b, build 2026_12_18_v0.0.75-dev3_full-v0.0.75-dev3_02c1afe) (the v0.0.75-dev3 snapshot build; the delivered build's commit 02c1afe7b holds the fix commit f5d89c5 (in its git history) ...
- 2026-12-19 03:08 +0200: seen again in v0.0.75-dev3: Seen again on the v0.0.75-dev3 build when entering Arrille's Tradehouse by its back door: the frame stays busy reading models again; the fix for this case is in the next development snapshot.
- 2026-12-19 03:08 +0200: v0.0.75-dev3: Came back in v0.0.75-dev3 after its fix (v0.0.75-dev3, closed internally) did not hold: Seen again on the v0.0.75-dev3 build when entering Arrille's Tradehouse by its back door: the frame stays busy reading models again; the fix for this ...
- 2026-12-19T01:08Z: came back in v0.0.75-dev3 (closed internally in v0.0.75-dev3 before): Seen again on the v0.0.75-dev3 build when entering Arrille's Tradehouse by its back door: the frame stays busy reading models again; the fix for this case is in the next development snapshot.
- 2026-12-24: fixed in source: a worker branch commit, v0.0.76-dbgplay (020e2ef39); tests/test_fight_frames_cache.py and tests/aga_fight_frames_cache_test.c on the real model cache: a frame after the deaths performs no model file lookup at the default setting (0 lookups in frames 2-40; the old engine 858), seventeen models in room for sixteen read two a frame instead of seventeen, and the Classic setting keeps the same cache byte for byte: The fight posed every fighter's held set each frame, the fallen ones' too, and each pose loaded the fighter's model to read its animation table, making unseen models the newest in the cache and reading them from disk again once evicted ...
- 2026-12-25 06:03 +0200: shipped: the v0.0.76 release build, v0.0.76 (5f696ee31, build 2026_12_25_v0.0.76_full-v0.0.76-release_5f696ee); the delivered build's commit 5f696ee31 holds the fix commit 020e2ef39 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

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
- [CONTAINER-WRITE-EINVAL-69](CONTAINER-WRITE-EINVAL-69.md): A generated docs page write fails once with an invalid-argument error from the container's view of the drive and succeeds on a second try
- [DIALOGUE-HEADER-OVERREAD-58](DIALOGUE-HEADER-OVERREAD-58.md): Dialogue table header check read past a buffer shorter than the header
- [ENGINE-FOPEN-TEXT-MODE-35](ENGINE-FOPEN-TEXT-MODE-35.md): Binary files (paks, maps) were opened in text mode
- [ENGINE-PAK-HEADER-TRUST-35](ENGINE-PAK-HEADER-TRUST-35.md): The pak loader trusted the header: a negative or oversized directory length sized a read into a 128 KiB stack array, and entry offsets were never checked
- [ENGINE-SYNC-IO-MAIN-LOOP-36](ENGINE-SYNC-IO-MAIN-LOOP-36.md): Disk reads and writes on the main loop wait without a bound: one lost reply stops the game
- [FIGHT-CORNERCLUB-LONG-FRAMES-75](FIGHT-CORNERCLUB-LONG-FRAMES-75.md): During a long automated fight in the Black Shalk Cornerclub, a third of the frames take more than half a second, opening about ninety files each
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
