# SEYDA-LOAD-HANG-30: rare freeze while loading in Seyda Neen

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 4 times; something has to be done

- Reported with v0.0.59-dev4 at 2026-11-02 (time not recorded): Gate boot smoke 5665 at 2026-11-02 12:57 +0200 / 2026-11-02 10:57 UTC (worker branch v0.0.59-cellchanges2, FS-UAE, 32 MB Fast): the second Seyda Neen load after Balmora stopped after the title line and the smoke timed out; the same commit passed the next gate (5666).
- Reported with v0.0.59-dev5 at 2026-11-02 (time not recorded): Gate 5863 (v0.0.59-preview 28cea448) boot smoke: the third seyda load stopped at signon 3; the suite passed and gate 5864 on the same commit passed unchanged.
- Reported with v0.0.59-dev5 at 2026-11-02 (time not recorded)
- Reported with v0.0.59-dev4 at 2026-11-02 15:23 +0200: Gate 5735 boot smoke on integ 80a1aed8 (a register-only commit): seyda was not in play (screen game, signon 0, world leaves 0, map none); the other five gate parts passed; rerun as gate 5736.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 8 November 2026, in v0.0.62 |
| Last checked | 2 November 2026 13:23 UTC, in v0.0.59-dev4, a report |
| Status reason | Not seen or checked since v0.0.59-dev4 (20 releases); the last look: a sighting, 2 November 2026. Its last fix step: shipped, v0.0.59 (c07f0a7a92), 3 November 2026. |
| Filed | By a build check, on a date not recorded, in a version not recorded |
| Closed | Not closed |
| Where | Seyda Neen region load, music stream read (aw_music refill) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 7 October 2026, in v0.0.30-dev4 |
| Reproduction | sometimes |
| Duplicate of | no |
| Persists in | v0.0.30-dev4, v0.0.30-dev5 (last seen) |
| Severity | critical: The game froze during a region load in about 5 of 70 automated runs. |
| Family | Loading and disk reads (`disk-loading`) |
| Feature | Speed and memory on the Amiga (`performance`) |
| Playtest version | v0.0.30-dev4 |
| From commit | source and engine unknown |
| CHIM engine version | none: legacy engine |
| Unknown because | the build receipt records no source commit (builds before v0.0.32-dev1 were assembled from earlier images, not by the repository builder) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a commit | v0.0.59 (94773a6e1f) | 2026-11-02 | commit 94773a6e1f of 2026-11-02, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.59 | the commit that carries the fix of this entry (its message names the entry) |
| shipped | the v0.0.59 release | v0.0.59 (c07f0a7a92) | 2026-11-03 | the pushed v0.0.59 release is the tree of c07f0a7a92, which holds the fix commit 94773a6e1f (git merge-base --is-ancestor) | A pushed release holds the fix; it stays open until a check in play confirms it. |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-07 | v0.0.30-dev4 | noticed | v0.0.30-dev4 | - | - | - | test | - |
| 2026-11-02 | v0.0.59-dev4 | seen again | - | - | - | - | - | Gate boot smoke 5665 at 2026-11-02 12:57 +0200 / 2026-11-02 10:57 UTC (worker branch v0.0.59-cellchanges2, FS-UAE, 32 MB Fast): the second Seyda Neen load after Balmora stopped after the title line and the smoke timed out; the same commit ... |
| 2026-11-02 | v0.0.59-dev5 | seen again | - | - | - | - | - | Gate 5863 (v0.0.59-preview 28cea448) boot smoke: the third seyda load stopped at signon 3; the suite passed and gate 5864 on the same commit passed unchanged. |
| 2026-11-02 | v0.0.59-dev5 | seen again | - | - | - | - | - | - |
| 2026-11-02 15:23 +0200 | v0.0.59-dev4 | seen again | - | - | - | - | - | Gate 5735 boot smoke on integ 80a1aed8 (a register-only commit): seyda was not in play (screen game, signon 0, world leaves 0, map none); the other five gate parts passed; rerun as gate 5736. |
| unknown | unknown | filed | - | - | - | - | a build check | - |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-07: reported in v0.0.30-dev4
- 2026-10-07: SEYDA-LOAD-HANG-30: rare freeze during a Seyda Neen region load: Evidence: every CPU sample was the idle loop.
- 2026-10-10: HANG-IDLE-DUSK-35: cause found: HANG-IDLE-DUSK-35: the idle freeze is a music stream read that never returns while the main loop waits for it, the same call chain as SEYDA-LOAD-HANG-30 (v0.0.30).
- 2026-10-18: CHIM-HULL-ROUTE-NO-CUT-43 and CHIM-STAIR-STEPS-SOLID-43: CHIM-SEYDA-BALMORA-LOAD-HANG-43: 18 October 2026, v0.0.43-dev1: reproduced with a repeat loop under host load (5 hangs; none in 100 loads on a quiet machine, at 16 and at 128 MiB ...
- 2026-11-02: seen again in v0.0.59-dev4: Gate boot smoke 5665 at 2026-11-02 12:57 +0200 / 2026-11-02 10:57 UTC (worker branch v0.0.59-cellchanges2, FS-UAE, 32 MB Fast): the second Seyda Neen load after Balmora stopped after the title line and the smoke timed out; the same commit ...
- 2026-11-02: seen again in v0.0.59-dev5: Gate 5863 (v0.0.59-preview 28cea448) boot smoke: the third seyda load stopped at signon 3; the suite passed and gate 5864 on the same commit passed unchanged.
- 2026-11-02: seen again in v0.0.59-dev5
- 2026-11-02: fixed in source: a commit, v0.0.59 (94773a6e1f); commit 94773a6e1f of 2026-11-02, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.59: the commit that carries the fix of this entry (its message names the entry)
- 2026-11-02 15:23 +0200: seen again in v0.0.59-dev4: Gate 5735 boot smoke on integ 80a1aed8 (a register-only commit): seyda was not in play (screen game, signon 0, world leaves 0, map none); the other five gate parts passed; rerun as gate 5736.
- 2026-11-03: shipped: the v0.0.59 release, v0.0.59 (c07f0a7a92); the pushed v0.0.59 release is the tree of c07f0a7a92, which holds the fix commit 94773a6e1f (git merge-base --is-ancestor): A pushed release holds the fix; it stays open until a check in play confirms it.
- 2026-11-07: Register and work list synchronised: three entries fixed, the rest linked to open work: An audit of the register against the work list found entries that disagreed with it.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.45 (19 October 2026)._

<!-- contents start -->
## Contents

- [PERSISTING: reported 4 times; something has to be done](#persisting-reported-4-times-something-has-to-be-done)
- [Timeline](#timeline)
- [Status: 7 October 2026](#status-7-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [What the debugger shows](#what-the-debugger-shows)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Related](#related)
- [Related freezes](#related-freezes)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 7 October 2026

Open. Seen only in automated FS-UAE runs; not reported in manual play.

## Symptom

In about 5 of 70 automated runs of the Seyda Neen crossing route, the game
stopped during a region load: the picture froze and the quit command was
ignored. The emulator itself kept running.

## Where

FS-UAE 3.1.66 (A1200, AGA, 68040), v0.0.30-dev4 and dev5 engines, during
Seyda Neen sub-cell loads. WinUAE and real hardware are not yet checked.

## What the debugger shows

Captured with the FS-UAE console debugger at the moment of the freeze:

- Every CPU sample is the AmigaOS idle loop: nothing is spinning.
- The game task waits for the DOS signal inside a file read. Its reply port
  is empty, and the file-system handlers are idle.
- Call chain, verified by disassembly of the matching unstripped build: exec
  `Wait` <- dos.library `Read` <- C library `read` <- `fread` <- `refill`
  (the music stream reader in `aw_music.c`, return address directly after its
  `fread` call) <- `CDAudio_Update` <- `Host_Frame` <- `main`.

So the read that never completes is a **soundtrack stream read**, issued while
a region is loading, not the map load itself. An earlier reading of the same
capture named a different function; that came from a symbol lookup that
missed static functions and is withdrawn.

## How it happened

Unknown. The read request or its reply is lost below the engine (file-system
handler or emulator disk layer), or the music stream's file handle is in a
state the handler does not answer. 12 runs with heavy host disk load produced
no freeze, so host disk contention alone is not the trigger.

## Why it was not caught

Single runs rarely show it; it needs many repeated automated runs.

## Reproduction

The scripted route `seyda-east-y-300` under FS-UAE with the console debugger
enabled, repeated until a run freezes (about 1 in 14).

## Repair

None yet. Next steps: a breakpoint or watch on the music refill read to record
the file position and size of the read that hangs; check whether the music
file and the map are on the same partition at that moment; test whether
pausing music streaming during region loads prevents the freeze.

## Related

The WinUAE music crackles at transitions (AUDIO-LOAD-29 and related) come from
the same streaming path being starved during loads.

## Related freezes

10 October 2026: the same freeze came back in v0.0.35 with a different trigger (the player idle outdoors) and was captured again with the same call chain: [HANG-IDLE-DUSK-35](HANG-IDLE-DUSK-35.md) (full analysis and repair: a music stream read that never returns while the main loop waits for it). This bug is fixed by that repair; it stays open until the crossing route here passes 70 runs without a freeze. Suspected same mechanism: [AW-20260928-02](AW-20260928-02.md), [DEBUG-TP-SHIP-FREEZE-32](DEBUG-TP-SHIP-FREEZE-32.md).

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
- [SEYDA-READ-SLOW-31](SEYDA-READ-SLOW-31.md): dev1 Seyda crossings read slower than the ov700 test image
- [SOUND-READ-FIVE-SECOND-FRAME-73](SOUND-READ-FIVE-SECOND-FRAME-73.md): One frame held for about 5 seconds while a single 47 KB sound file was read, with the inventory open
- [STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68](STARTCOMBAT-SHEET-READ-BEFORE-SLOT-68.md): A script's StartCombat reads the fighter's sheet from disk before it knows that a fight slot is free
- [STREAM-FFS-SEEK-32](STREAM-FFS-SEEK-32.md): Random 16 KiB reads on FFS run at 0.44 MB/s and take most of the CPU

Related bugs in other categories:

- [AUDIO-LOAD-29](AUDIO-LOAD-29.md): OST crackles under heavy loading
- [AW-20260928-02](AW-20260928-02.md): Dock/menu freeze and looping audio
- [CHIM-SEYDA-BALMORA-LOAD-HANG-43](CHIM-SEYDA-BALMORA-LOAD-HANG-43.md): Travelling from Seyda Neen to Balmora sometimes hangs on the Loading screen (boot smoke, 2 of about 5 runs)
- [DEBUG-TP-SHIP-FREEZE-32](DEBUG-TP-SHIP-FREEZE-32.md): The game froze once on dbg tp balmora issued 6 s after dbg tp prisonship

<!-- END GENERATED CATEGORY -->
