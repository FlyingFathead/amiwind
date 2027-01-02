# SESSION-STALL-AFTER-LONG-FRAME-62: the game stops with its clock frozen after a frame of several seconds

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 7 December 2026, in v0.0.72-dev7 |
| Last checked | 7 December 2026, in v0.0.69, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872), 7 December 2026. |
| Filed | By a build check, on 7 November 2026, time not recorded, in v0.0.62-dev1 |
| Closed | By a worker, on 7 December 2026 at 19:00 UTC, in v0.0.72-dev7; the maintainer was not asked; fixed (d70955c) |
| Reopened | &bull; 10 November 2026, time not recorded, version v0.0.64-dev3 |
| Where | scripted FS-UAE sessions, Seyda Neen MiniWind, after a long console frame |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 7 November 2026, in v0.0.62-dev1 |
| Reproduction | sometimes |
| Duplicate of | no |
| Persists in | fixed in v0.0.69 |
| Severity | high: Regressed in v0.0.64-dev3 (was medium): a frozen game in play, or a session that cannot finish its check |
| Family | Loading and disk reads (`disk-loading`) |
| Feature | The Toolkit and the project's tools (`tooling`) |
| Regression guard | No guard recorded: no look book page and no REGRESSION marker names it |
| Regression window | Came back between v0.0.62-dev1 (commit not recorded) and v0.0.64-dev3 (commit not recorded) |
| Playtest version | MiniWind v0.0.62-dev1 seyda-enabledraw2 7bb679e |
| From commit | source 7bb679e, engine 7bb679e, CHIM world 7bb679e |
| CHIM engine version | CHIM 0.2.2, engine 7bb679e, world format 0.11 |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| confirmed in play | twenty scripted play sessions | v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872) | 2026-11-28 | on the release image with its own engine at 32 MB Fast, twenty Seyda Neen sessions: ten with the edict listings, the actor list, the sweep and the script status, and ten more with the dialogue result scripts read from the files as well; all twenty ran to the end, the frame counter never stopped and the game clock kept moving after every listing | the check the entry names (ten sessions with the edict prints and the dialogue result scripts, none stopping) passes; its fix version after the regression is still to be named |
| shipped | the v0.0.69 release build | v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872) | 2026-11-28 | the release image, which carries every change since the stall came back in v0.0.64-dev3, ran the entry's own check twenty times at 32 MB Fast (the edict listings, the actor list, the sweep, the script status and the dialogue result scripts read from the files) and none stopped | v0.0.69 is the first build on which the entry's own check is recorded passing; the change that ended the stall after its return in v0.0.64-dev3 is not named, so the fix version is the build where the check first passed |
| confirmed in play | twenty scripted play sessions | v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872) | 2026-12-07 | closing record: the play confirmation of 2026-11-28 read against the whole entry: 20 Seyda Neen sessions on the release image at 32 MB Fast, 10 with the edict listings and 10 with the dialogue result scripts | the check the entry itself names for its return (ten sessions with the long console and script frames, none stopping) passed twice over, and no stop of this kind has been seen since; nothing of the entry is left open |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-11-07 | v0.0.62-dev1 | filed | - | - | - | - | a build check | - |
| 2026-11-07 | v0.0.62-dev1 | noticed | MiniWind v0.0.62-dev1 seyda-enabledraw2 7bb679e | - | - | - | test | - |
| 2026-11-10 | v0.0.64-dev3 | came back | not recorded | - | - | - | someone not recorded | Came back between v0.0.62-dev1 (commit not recorded) and v0.0.64-dev3 (commit not recorded). |
| 2026-12-07T19:00Z | v0.0.72-dev7 | fixed | d70955c | - | - | - | a worker | fixed; the maintainer was not asked |
| unknown | v0.0.62-dev1 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Reopened, oldest first (each return, with its regression window: the cause lies between the closing's commit and the commit it was seen at):

| n | When | Version | Window | Where | What |
| --- | --- | --- | --- | --- | --- |
| 1 | 10 November 2026, time not recorded | v0.0.64-dev3 | Came back between v0.0.62-dev1 (commit not recorded) and v0.0.64-dev3 (commit not recorded) | not recorded | Seen again once in a scripted Akulakhan Chamber MiniWind session (commit 86c595a5, FS-UAE JIT, 32 MB Fast): after the room load failed and the console teleport back to Balmora, a 1,448 ms frame, then the game stopped at the console picture ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-07: reported in v0.0.62-dev1
- 2026-11-07: The falling mage is drawn after his Enable; SCRIPTED-EVENT-PAST-DRAW-DISTANCE-62 registered: SCRIPT-ENABLED-ACTOR-NOT-DRAWN-62 is closed: it was no fault of the Enable.
- 2026-11-10: came back in v0.0.64-dev3 (fixed in v0.0.62-dev1 before): Seen again once in a scripted Akulakhan Chamber MiniWind session (commit 86c595a5, FS-UAE JIT, 32 MB Fast): after the room load failed and the console teleport back to Balmora, a 1,448 ms frame, then the game stopped at the console picture ...
- 2026-11-16: v0.0.66-dev11: Seen once since the regression (a v0.0.64-dev3 session).
- 2026-11-28: confirmed in play: twenty scripted play sessions, v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872); on the release image with its own engine at 32 MB Fast, twenty Seyda Neen sessions: ten with the edict listings, the actor list, the sweep and the script status, and ten more with the dialogue result scripts read from the files as well; all twenty ran to the end, the frame counter never stopped and the game clock kept moving after every listing: the check the entry names (ten sessions with the edict prints and the dialogue result scripts, none stopping) passes; its fix version after the regression is still to be named
- 2026-11-28: shipped: the v0.0.69 release build, v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872); the release image, which carries every change since the stall came back in v0.0.64-dev3, ran the entry's own check twenty times at 32 MB Fast (the edict listings, the actor list, the sweep, the script status and the dialogue result scripts read from the files) and none stopped: v0.0.69 is the first build on which the entry's own check is recorded passing; the change that ended the stall after its return in v0.0.64-dev3 is not named, so the fix version is the build where the check first passed
- 2026-12-07: confirmed in play: twenty scripted play sessions, v0.0.69 (d70955cf9, build 2026_11_28_v0.0.69_full-v0.0.69-release_494c872); closing record: the play confirmation of 2026-11-28 read against the whole entry: 20 Seyda Neen sessions on the release image at 32 MB Fast, 10 with the edict listings and 10 with the dialogue result scripts: the check the entry itself names for its return (ten sessions with the long console and script frames, none stopping) passed twice over, and no stop of this kind has been seen since; nothing of the entry is left open

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.62-dev1 (7 November 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 7 November 2026](#status-7-november-2026)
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

## Status: 7 November 2026

Fixed in v0.0.62-dev1. Seen on 7 November 2026 in v0.0.62-dev1, Seyda Neen test images at 32 MB Fast RAM with JIT; 10 of 10 sessions with the long prints ran without a stop after the fix.

## Symptom

The game stops, its clock frozen, a few seconds after a frame that spent several seconds on console output or file reads: three of ten scripted Seyda Neen sessions.

## Where

Scripted emulator sessions of a Seyda Neen test image, after a long console frame.

## How it happened

The session tool reported "game stalled" (real time frozen, the program counter in the idle loop, no file call in progress) within a few seconds of a long frame: twice after an entity print while the camera had just been moved into the falling mage's trigger (frames of 3 to 7 seconds in the command buffer), once after a dialogue result script (a 6.8 second frame of dialogue and script file reads). The same steps without the long print ran through in seven other sessions.

## Why it was not caught

It was found with the v0.0.62 work that made the surrounding feature run; nothing exercised it before.

## Reproduction

See the symptom; the status line names the build it was seen in.

## Repair

The game did not hang: each stop was a long frame that the session judged too early. With the remote console on, every
console print was its own open, seek, write and close on the emulator's remote-console folder, and one entity listing
is about 300 prints, which took 1 to 1.2 seconds on a quiet machine and 3 to 7 seconds on a loaded one. The prints are
now collected and written twice a second (see also
[REMOTE-CONSOLE-LOG-COST-32](REMOTE-CONSOLE-LOG-COST-32.md)), and the session probe waits out long frames.

## Verification

10 of 10 scripted sessions with the long prints ran without a stop.

## Prevention

The MWScript tracker, the census pages and the in-game checklist of the release notes list this until it is repaired.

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
- [SEYDA-LOAD-HANG-30](SEYDA-LOAD-HANG-30.md): Rare freeze during a Seyda Neen region load
- [SEYDA-READ-SLOW-31](SEYDA-READ-SLOW-31.md): dev1 Seyda crossings read slower than the ov700 test image
- [SOUND-READ-FIVE-SECOND-FRAME-73](SOUND-READ-FIVE-SECOND-FRAME-73.md): One frame held for about 5 seconds while a single 47 KB sound file was read, with the inventory open
- [STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68](STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68.md): A script's StartCombat reads the fighter's sheet from disk before it knows that a fight slot is free
- [STREAM-FFS-SEEK-32](STREAM-FFS-SEEK-32.md): Random 16 KiB reads on FFS run at 0.44 MB/s and take most of the CPU

Related bugs in other categories:

- [CHIM-SEYDA-BALMORA-LOAD-HANG-43](CHIM-SEYDA-BALMORA-LOAD-HANG-43.md): Travelling from Seyda Neen to Balmora sometimes hangs on the Loading screen (boot smoke, 2 of about 5 runs)
- [REMOTE-CONSOLE-LOG-COST-32](REMOTE-CONSOLE-LOG-COST-32.md): With the remote console on, every console line costs about 7-18 ms in FS-UAE
- [SMOKE-END-CONSOLE-TOGGLE-OUTSIDE-PLAY-64](SMOKE-END-CONSOLE-TOGGLE-OUTSIDE-PLAY-64.md): A scripted session whose last step closes the console is judged as ended outside play while the game is in play

<!-- END GENERATED CATEGORY -->
