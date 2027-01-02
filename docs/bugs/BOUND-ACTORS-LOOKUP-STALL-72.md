# BOUND-ACTORS-LOOKUP-STALL-72: After the Bound effects were given to every actor, the script stage searched the item index for all twelve bound items at every change of any effect, with frames of 12 to 30 seconds after an arrival in Seyda Neen

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 21 December 2026, in v0.0.75 |
| Last checked | 8 December 2026, in v0.0.72-dev8, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.72-dev8 (7 releases); the last look: first noticed, 8 December 2026. Its last fix step: shipped, v0.0.72-dev9 (31b8eb483, build 2026_12_08_v0.0.72-dev9_full-v0.0.72-dev9_31b8eb4), 8 December 2026. |
| Filed | By a worker, on 8 December 2026 at 07:25 UTC, in v0.0.72-dev8 |
| Closed | Not closed |
| Where | the engine's script stage (the bound items of actors other than the player), at a New Game, a load or any effect's start or end |
| Map | `seyda-chim` (exterior, the base game) |
| Coordinates | local 0 0 74; cell Seyda Neen; from a session report |
| First noticed | 8 December 2026, in v0.0.72-dev8 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.72-dev8 (last seen) |
| Severity | high: a frame of up to 30 seconds after an arrival; the boot smoke's autosave check failed on it |
| Family | Loading and disk reads (`disk-loading`) |
| Feature | Spell effects (`spell-effects`) |
| Playtest version | gate 17107 boot smoke, engine 885c6428f |
| From commit | source 885c642, engine 885c642, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine 885c642, world format unknown |
| Unknown because | a gate's boot smoke runs a fixed older image with the branch's engine; its world is not the branch's |
| Platform or emulator | FS-UAE, JIT, 32 MB Fast (a gate's boot smoke) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.72-dev9 (0f23e363a, gated with the branch head 798464881) | 2026-12-08 | tests/test_magic_parity.py BoundItemTests test_the_bound_rows_are_looked_up_once_and_only_for_an_effect (failed on the code before the fix, gate 17108); gate 17112 passed on 798464881 (suite 10,775 tests); the boot smokes of gates 17110 and 17112 have no script stage over 1,000 ms | The pass that gives other actors their bound items looks each bound item up in the item index once, the first time an actor has an active entry of its effect, and never searches the index itself; before, it searched for all twelve at every change of any effect. Known limit, in the code: a carrier from a saved game whose effect ended before the first look after the load keeps the item. Not seen in play yet. |
| shipped | the v0.0.72-dev9 snapshot build | v0.0.72-dev9 (31b8eb483, build 2026_12_08_v0.0.72-dev9_full-v0.0.72-dev9_31b8eb4) | 2026-12-08 13:37 +0200 | the delivered build's commit 31b8eb483 holds the fix commit 0f23e363a (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-08: reported in v0.0.72-dev8
- 2026-12-08: fixed in source: a gated commit, v0.0.72-dev9 (0f23e363a, gated with the branch head 798464881); tests/test_magic_parity.py BoundItemTests test_the_bound_rows_are_looked_up_once_and_only_for_an_effect (failed on the code before the fix, gate 17108); gate 17112 passed on 798464881 (suite 10,775 tests); the boot smokes of gates 17110 and 17112 have no script stage over 1,000 ms: The pass that gives other actors their bound items looks each bound item up in the item index once, the first time an actor has an active entry of its effect, and never searches the index itself; before, it searched for all twelve at every ...
- 2026-12-08 13:37 +0200: shipped: the v0.0.72-dev9 snapshot build, v0.0.72-dev9 (31b8eb483, build 2026_12_08_v0.0.72-dev9_full-v0.0.72-dev9_31b8eb4); the delivered build's commit 31b8eb483 holds the fix commit 0f23e363a (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Loading and disk reads (`disk-loading`). Load time follows bytes read and seeks on FFS; measured with read counters, not wall time alone. See [families](README.md#families).

- [ACTOR-BASE-SPELL-ASK-READS-DISK-76](ACTOR-BASE-SPELL-ASK-READS-DISK-76.md): Each ask about a spell outside an actor's changed list reads the actor's table row and its base spell list from the disk again: the player's about nine times a script frame in a conversation
- [AREA-DATA-CHUNKS-59](AREA-DATA-CHUNKS-59.md): Requested: all game data in area chunks loaded with the area, not island-wide files read during play
- [AREA-TABLES-SLOW-READ-ON-LOAD-68](AREA-TABLES-SLOW-READ-ON-LOAD-68.md): Loading a Solstheim frame spent about two and a half seconds reading eight kilobytes of area tables
- [BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75](BARTER-OFFER-SETTINGS-READ-LONG-FRAME-75.md): A barter offer freezes the game for about two seconds while the game's barter lines are read from the data file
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

Related bugs in other categories:

- [MAGIC-BOUND-ITEMS-NOT-GIVEN-72](MAGIC-BOUND-ITEMS-NOT-GIVEN-72.md): The Bound spells give no weapon or armour

<!-- END GENERATED CATEGORY -->
