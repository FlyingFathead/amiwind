# EMU-JIT-FAULT-ADDRESS-36: FS-UAE JIT reports fault addresses during the Vivec stage A boot smoke

<!-- BEGIN GENERATED PERSISTING: edit the reports list in docs/bugs/bugs.json (bug_register.py report), then run tools/bug_register.py render -->

## PERSISTING: reported 3 times; something has to be done

- Reported with v0.0.36-dev4 at 2026-10-11 07:48 +0300: PERSISTING: whole-city Vivec, JIT only: game clock stops after a noclip move to x 0, y beyond 3600; interpreter runs, no engine unmapped access
- Reported with v0.0.54-dev1 at 2026-10-27 17:33 +0200: PERSISTING (27 October 2026): the lines JIT: Fault address is 0x80f10000 at two program counters were seen again at 128 MiB Fast in Akulakhan's Chamber (v0.0.53 final) and in the combat playground (155a523, 17:17 +0200, group of four). Both runs freeze with the JIT on (see DAGOTH-CHAMBER-JIT-FAULT-53 and COMBAT-PLAYGROUND-JIT-FREEZE-54); the fault line is not claimed as their cause.
- Reported with v0.0.54-dev1 at 2026-10-27 23:25 +0200: JIT only (27 October 2026): the game clock stopped once at 128 MB after a mode chain in the combat playground (155a523), JIT on, none with the JIT off. Not reproduced at 32 MB on the JIT (groups of 2, 3 and 4 pass over 137 s); the interpreter run with illegal-memory logging showed 0 unmapped engine accesses. Folded in from COMBAT-PLAYGROUND-JIT-FREEZE-54.

<!-- END GENERATED PERSISTING -->

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 31 October 2026, in v0.0.57 |
| Last checked | 27 October 2026 21:25 UTC, in v0.0.54-dev1, a report |
| Status reason | Not seen or checked since v0.0.54-dev1 (24 releases); the last look: a sighting, 27 October 2026. |
| Filed | By a build check, on 11 October 2026, time not recorded, in v0.0.36 |
| Closed | Not closed |
| Where | FS-UAE 3.1.66 JIT, Vivec stage A MiniWind boot smoke |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 11 October 2026, in v0.0.36-dev3 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.36-dev3 (last seen) |
| Severity | low: two JIT fault-address lines per run, the game runs on; benign or not is unknown |
| Family | Emulator measurement method (`benchmark-method`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |
| Playtest version | MiniWind v0.0.36-dev3 |
| From commit | source 61a1ea0, engine 61a1ea0, CHIM world 61a1ea0 |
| CHIM engine version | CHIM 0.1.0, engine 61a1ea0, world format 0.5 |
| Build note | run 2026_10_11_v0.0.36-dev3_miniwind-vivec-arena-chim-vivec-stage-a-try4_61a1ea0, boot smoke |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-11 | v0.0.36 | filed | - | - | - | - | a build check | - |
| 2026-10-11 | v0.0.36-dev3 | noticed | MiniWind v0.0.36-dev3 | - | - | - | test | - |
| 2026-10-11 07:48 +0300 | v0.0.36-dev4 | seen again | - | - | - | - | - | PERSISTING: whole-city Vivec, JIT only: game clock stops after a noclip move to x 0, y beyond 3600; interpreter runs, no engine unmapped access |
| 2026-10-27 17:33 +0200 | v0.0.54-dev1 | seen again | - | - | - | - | - | PERSISTING (27 October 2026): the lines JIT: Fault address is 0x80f10000 at two program counters were seen again at 128 MiB Fast in Akulakhan's Chamber (v0.0.53 final) and in the combat playground (155a523, 17:17 +0200, group of four). |
| 2026-10-27 23:25 +0200 | v0.0.54-dev1 | seen again | - | - | - | - | - | JIT only (27 October 2026): the game clock stopped once at 128 MB after a mode chain in the combat playground (155a523), JIT on, none with the JIT off. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-11: reported in v0.0.36-dev3
- 2026-10-11: CHIM-ARENA-HUNK-GAP-36 and EMU-JIT-FAULT-ADDRESS-36; version 0.0.36-dev4: The Vivec stage A MiniWind passed its boot smoke (Arena loaded, 10 s in the scene).
- 2026-10-11 07:48 +0300: seen again in v0.0.36-dev4: PERSISTING: whole-city Vivec, JIT only: game clock stops after a noclip move to x 0, y beyond 3600; interpreter runs, no engine unmapped access
- 2026-10-27 17:33 +0200: seen again in v0.0.54-dev1: PERSISTING (27 October 2026): the lines JIT: Fault address is 0x80f10000 at two program counters were seen again at 128 MiB Fast in Akulakhan's Chamber (v0.0.53 final) and in the combat playground (155a523, 17:17 +0200, group of four).
- 2026-10-27 23:25 +0200: seen again in v0.0.54-dev1: JIT only (27 October 2026): the game clock stopped once at 128 MB after a mode chain in the combat playground (155a523), JIT on, none with the JIT off.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.36 (11 October 2026)._

## Status: 11 October 2026

Open: to check whether these are benign JIT traps or engine accesses to unmapped memory.

## Symptom

Each boot smoke run of the Vivec stage A MiniWind logged two lines in fs-uae.log:
`JIT: Fault address is 0x80f10000 at PC=0x41e01b57` and `... at PC=0x41e049d7` (host PCs differ per run).
The game kept running (Arena loaded, 10 s in the scene, clock running). The dev3 crash probes logged other
fault addresses (0x2bababab, 0x2bababb9).

## Where

FS-UAE 3.1.66 with the JIT on; the 68k PC is not in the log (the PCs are JIT host addresses).

## How it happened

Unknown.

## Why it was not caught

The smoke judges alive/map/clock, not JIT fault lines.

## Reproduction

The boot smoke of that image with `jit_compiler = 1`.

## Repair

Not yet. Run the same image with the JIT off and `uae_log_illegal_mem = 1` to get the 68k PCs and map them
with the engine link map.

## Verification

Pending.

## Prevention

The smoke records JIT fault lines; any new fault address is reported with the result.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Emulator measurement method (`benchmark-method`). Emulator numbers are relative until a hardware number exists; same-session runs with a drift control. See [families](README.md#families).

- [BENCH-AWBENCH-BUFFERS-32](BENCH-AWBENCH-BUFFERS-32.md): awbench reported the stale buffer count after AddBuffers
- [BENCH-DISK-BYTES-32](BENCH-DISK-BYTES-32.md): FS-UAE moves disk bytes at about 90 MB/s, so it cannot price what a walk reads
- [BENCH-FSUAE-FREQ-32](BENCH-FSUAE-FREQ-32.md): FS-UAE ignores uae_cpu_frequency in cycle-exact mode
- [BENCH-FSUAE-JIT-HANG-32](BENCH-FSUAE-JIT-HANG-32.md): An FS-UAE JIT session hung with a Windows-folder hard file mounted
- [BENCH-HOST-STORAGE-32](BENCH-HOST-STORAGE-32.md): Emulator disk timings with the hard file in a Windows folder measure the PC, not FFS
- [BENCH-JIT-PROFILE-32](BENCH-JIT-PROFILE-32.md): Every frame-rate and load-time figure was measured with the emulator at host speed
- [BENCH-NO-STANDARD-DEMO-48](BENCH-NO-STANDARD-DEMO-48.md): Testers on real hardware have no standard benchmark: no shipped timedemo, and the hardware page did not say how to show the frame rate
- [BENCH-READER-ACCEPTS-INCONSISTENT-SPLIT-77](BENCH-READER-ACCEPTS-INCONSISTENT-SPLIT-77.md): The benchmark result reader accepts a result whose drawing and disk frame counts were changed, and then a wrong drawing average; it also accepts a non-number and records the same result twice
- [BENCH-SESSION-DRIFT-32](BENCH-SESSION-DRIFT-32.md): Emulated disk time drifts about 1.6x between FS-UAE sessions
- [CLIP-AUDIO-UNDERRUN-BUSY-HOST-70](CLIP-AUDIO-UNDERRUN-BUSY-HOST-70.md): Clips recorded with sound while builds and gates run have crackling music: the emulator's audio buffer runs dry
- [EMU-WARP-STARVES-GAME-CPU-67](EMU-WARP-STARVES-GAME-CPU-67.md): In the emulator's warp mode the game gets far less processor time per second of its own clock, so its frames take seconds of game time
- [PERF-SAMPLER-EXITED-NO-OUTPUT-69](PERF-SAMPLER-EXITED-NO-OUTPUT-69.md): The performance sampler stopped by itself with an error code and no message
- [PERF-SAMPLER-READS-WHOLE-HWINFO-LOG-73](PERF-SAMPLER-READS-WHOLE-HWINFO-LOG-73.md): The private performance sampler read the whole hardware log every 30 seconds, taking up to 7 GB of memory once the log had grown large
- [PI-STICK-SMALL-PUSH-NO-RETRY-75](PI-STICK-SMALL-PUSH-NO-RETRY-75.md): The Pi stick update stops when the push of the image's small checksum file times out once, though the image push itself is retried
- [RCOUNT-TIMEREFRESH-SUMMED-AS-ONE-FRAME-75](RCOUNT-TIMEREFRESH-SUMMED-AS-ONE-FRAME-75.md): The renderer counters count a whole timerefresh turn (128 views) as one frame, and go on showing their last line after they are turned off
- [TEST-GHOSTGATE-ARRIVAL-FACES-ROCK-67](TEST-GHOSTGATE-ARRIVAL-FACES-ROCK-67.md): The in-game check's still of Ghostgate shows a slope of rock: the test stood at the place label's point and looked away from the fortress

<!-- END GENERATED CATEGORY -->
