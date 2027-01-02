# ENGINE-SYNC-IO-MAIN-LOOP-36: Disk reads and writes on the main loop wait without a bound: one lost reply stops the game

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 14 October 2026, in v0.0.39 |
| Last checked | 10 October 2026, in v0.0.36-dev, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.36-dev (43 releases); the last look: first noticed, 10 October 2026. |
| Filed | By someone not recorded, on 11 October 2026, time not recorded, in v0.0.36 |
| Closed | Not closed |
| Where | engine: CHIM streaming, sound and voice loads, model reloads, autosave, lamps |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 10 October 2026, in v0.0.36-dev |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.36-dev (last seen) |
| Severity | high: Any DOS request whose reply never comes freezes the game, as the music read did |
| Family | Loading and disk reads (`disk-loading`) |
| Feature | Speed and memory on the Amiga (`performance`) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source c8bf614, engine c8bf614, CHIM world c8bf614 |
| CHIM engine version | CHIM 0.1.0, engine c8bf614, world format 0.7 |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-10: reported in v0.0.36-dev
- 2026-10-10: HANG-IDLE-DUSK-35 game side repaired in source, ENGINE-SYNC-IO-MAIN-LOOP-36: HANG-IDLE-DUSK-35: the music stream reads through asynchronous DOS packets (`aw_aread.c`); a read that is late or never answered is logged once, the music goes ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 10 October 2026](#status-10-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Post-pin RC2 package observation, 14 October 2026](#post-pin-rc2-package-observation-14-october-2026)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 10 October 2026

Open. Found by the sweep that followed [HANG-IDLE-DUSK-35](HANG-IDLE-DUSK-35.md): the music stream no longer waits
for its reads, but other parts of the game still read or write files from the main loop and wait for each request
to come back. None of them has been seen to hang; each would hang the same way if a request were lost.

## Symptom

None observed yet. Expected symptom: the game stops on one frame while the audio hardware repeats its last buffer,
as in HANG-IDLE-DUSK-35, whenever a file system request made by one of the sites below never gets its reply.

## Where

The engine's file layer is the C library's stdio (`sys_file_amiga.c`), so every `fopen`, `fread`, `fseek`, `fwrite`
and `remove` is a dos.library call that waits for the file system's reply with no time limit. Sites that run during
play (not only behind a loading screen or on an explicit command), riskiest first:

| Site | What | When |
| --- | --- | --- |
| `chim/chim_world.c` `Chim_PackRead` via `ChimChunks_Tick`, `chim_models.c`, `chim_statics.c` | CHIM chunk catalogues, terrain, models and statics | every frame while the player moves (about 32 KiB per frame, more for urgent chunks) |
| `snd_mem.c` `S_LoadSound` (also from inside the mixer, `snd_mix.c`) | sound effects | first use and after the sound cache entry was evicted |
| `aw_anim.c` voice barks, `aw_speech.c` lip files | NPC combat and idle lines, lip timing | combat events, idle barks, every NPC voice line |
| `model.c` `Mod_Extradata` from `r_alias.c`, `aw_npc_lod.c` | alias models evicted from the cache, NPC level-of-detail models | while rendering, when a model has to be reloaded |
| `aw_save.c` `AW_SaveWrite` | autosave (reads of the save slots, the write, a read-back, deletes) | every 5 minutes and after each scene arrival |
| `aw_lamps.c`, `aw_world.c` `AW_RegionNameAt` | night lamp table, region names | crossing a cell at night; region names with the compass or debug HUD |
| `aw_movie.c` | video frames and movie audio (the audio inside the mixer) | movie mode only (opening) |
| `aw_remote.c`, `console.c` debug log, `aw_log.c` live logs, `aw_testbox.c` | remote console, logs, test harness | only when switched on (off by default); the remote console writes to a host folder twice a second |

Rare and small (acceptable for now): door sounds, combat actor lookups, torch and hand models, intro lines and
the quick character's voices, once-per-map tables on the first frame after a load. Loading screens, startup,
menus, manual save and load, and console commands are acceptable: the player is not playing while they read.

## How it happened

Quake reads files synchronously; on the PC a file read is quick and does not get lost. On the Amiga each read is a
message to the file system task and back, and the soak run of HANG-IDLE-DUSK-35 showed that a reply can be lost
(cause still open). Every synchronous call then waits forever.

## Why it was not caught

No test makes a file system request go unanswered; the soak run that found the music case was the first.

## Reproduction

Not reproduced for these sites. The HANG-IDLE-DUSK-35 soak harness (a debugger stop followed by heavy host-file
traffic) is the candidate trigger.

## Repair

To do, by site class, reusing the asynchronous reader of the music stream (`aw_aread.c`: ACTION_READ packets sent
with `SendPkt()` and collected with `GetMsg()`, never waited for):

1. CHIM streaming: its per-frame budgeted reads become asynchronous requests (the chunk is used when its data has
   arrived; the frame never waits).
2. Sound and voice loads during play: load through the same reader and play the sound once it has arrived, or
   preload voice lines with the scene.
3. Autosave: write in the background or slice it over frames with a bound per frame.
4. Model reloads during rendering: keep the cache from evicting models in view, or load them asynchronously.

## Verification

To do: a fault-injection test per site (the request never answered: the game loop goes on), and the soak run.

## Prevention

A source check that lists file calls reachable from the main loop, so a new synchronous read in play is noticed.

## Post-pin RC2 package observation, 14 October 2026

Exact RC2 package native inspection repeats zone-full chunks 100/107 retries after water and land return. Scoped gameplay and successful AmigaDOS exit do not clear blocking streaming, heavy loading, memory/performance or all-cell traversal issues.

These observations were recorded after source pin b6d759052f908f134ad2eaee1abb85c3aba7ca2d. This documentation continuation does not rewrite the sealed source archive, Linux update kit or inspection package. Maintainer acceptance and final v0.0.39 clearance remain pending.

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
