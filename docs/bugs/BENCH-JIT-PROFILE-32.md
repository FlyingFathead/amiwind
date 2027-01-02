# BENCH-JIT-PROFILE-32: Every frame-rate and load-time figure was measured with the emulator at host speed

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 9 December 2026, in v0.0.72 |
| Last checked | 26 November 2026 21:39 UTC, in v0.0.69-dev5, a report |
| Status reason | Not seen or checked since v0.0.69-dev5 (10 releases); the last look: a sighting, 26 November 2026. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | FS-UAE benchmark profile (JIT, unlimited CPU speed) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.32-dev (last seen) |
| Severity | low: Measurement-method issue: figures are relative to a host-speed emulator. |
| Family | Emulator measurement method (`benchmark-method`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-08 | v0.0.32-dev1 | filed | - | - | - | - | someone not recorded | - |
| 2026-10-08 | v0.0.32-dev | noticed | - | - | - | - | review | - |
| 2026-11-26 23:39 +0200 | v0.0.69-dev5 | seen again | - | - | - | - | - | Seen again in v0.0.69-dev5: two emulator sessions run at the same time share the processor, and the frame rate of one followed the processor share it received (frame times up to 1.7 times longer at the same spot), while the same comparison ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev
- 2026-10-08: Independent review of the open-world plan: All performance figures were taken with the emulator at host speed; flat directories are slow on real FFS; brush models may fragment down the terrain BSP; the loader stages lumps before decoding.
- 2026-11-26 23:39 +0200: seen again in v0.0.69-dev5: Seen again in v0.0.69-dev5: two emulator sessions run at the same time share the processor, and the frame rate of one followed the processor share it received (frame times up to 1.7 times longer at the same spot), while the same comparison ...

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.36 (11 October 2026)._

## Status: 8 October 2026

Open. Found by an independent review of the open-world plan.

## Symptom

The playtest and benchmark profile runs FS-UAE with the JIT compiler and unlimited CPU
speed (`jit_compiler = 1`, `uae_cpu_speed = max`) on a host disk. Frame rates, crossing
times and "file reading is 80 % of a load" are therefore relative figures for that profile,
not what a 68040 at 25-40 MHz with an A1200 IDE port does; real hardware is likely far slower.

## Where

`docs/FS-UAE-PLAYTESTING.md` and every benchmark that uses that profile.

## How it happened

The fast profile made playtesting practical.

## Why it was not caught

No cycle-approximate profile or hardware number existed to compare with.

## Reproduction

Read the FS-UAE configuration used by the benchmarks.

## Repair

Not yet: a cycle-approximate (no JIT, fixed 68040 speed) benchmark profile as the relative
reference; counts (faces, fragments, spans, cache rebuilds, bytes read) as the main currency;
one disk and frame-time measurement on a real accelerated A1200.

## Verification

Pending.

## Prevention

Every performance report states its emulator profile.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Emulator measurement method (`benchmark-method`). Emulator numbers are relative until a hardware number exists; same-session runs with a drift control. See [families](README.md#families).

- [BENCH-AWBENCH-BUFFERS-32](BENCH-AWBENCH-BUFFERS-32.md): awbench reported the stale buffer count after AddBuffers
- [BENCH-DISK-BYTES-32](BENCH-DISK-BYTES-32.md): FS-UAE moves disk bytes at about 90 MB/s, so it cannot price what a walk reads
- [BENCH-FSUAE-FREQ-32](BENCH-FSUAE-FREQ-32.md): FS-UAE ignores uae_cpu_frequency in cycle-exact mode
- [BENCH-FSUAE-JIT-HANG-32](BENCH-FSUAE-JIT-HANG-32.md): An FS-UAE JIT session hung with a Windows-folder hard file mounted
- [BENCH-HOST-STORAGE-32](BENCH-HOST-STORAGE-32.md): Emulator disk timings with the hard file in a Windows folder measure the PC, not FFS
- [BENCH-NO-STANDARD-DEMO-48](BENCH-NO-STANDARD-DEMO-48.md): Testers on real hardware have no standard benchmark: no shipped timedemo, and the hardware page did not say how to show the frame rate
- [BENCH-READER-ACCEPTS-INCONSISTENT-SPLIT-77](BENCH-READER-ACCEPTS-INCONSISTENT-SPLIT-77.md): The benchmark result reader accepts a result whose drawing and disk frame counts were changed, and then a wrong drawing average; it also accepts a non-number and records the same result twice
- [BENCH-SESSION-DRIFT-32](BENCH-SESSION-DRIFT-32.md): Emulated disk time drifts about 1.6x between FS-UAE sessions
- [CLIP-AUDIO-UNDERRUN-BUSY-HOST-70](CLIP-AUDIO-UNDERRUN-BUSY-HOST-70.md): Clips recorded with sound while builds and gates run have crackling music: the emulator's audio buffer runs dry
- [EMU-JIT-FAULT-ADDRESS-36](EMU-JIT-FAULT-ADDRESS-36.md): FS-UAE JIT reports fault addresses during the Vivec stage A boot smoke
- [EMU-WARP-STARVES-GAME-CPU-67](EMU-WARP-STARVES-GAME-CPU-67.md): In the emulator's warp mode the game gets far less processor time per second of its own clock, so its frames take seconds of game time
- [PERF-SAMPLER-EXITED-NO-OUTPUT-69](PERF-SAMPLER-EXITED-NO-OUTPUT-69.md): The performance sampler stopped by itself with an error code and no message
- [PERF-SAMPLER-READS-WHOLE-HWINFO-LOG-73](PERF-SAMPLER-READS-WHOLE-HWINFO-LOG-73.md): The private performance sampler read the whole hardware log every 30 seconds, taking up to 7 GB of memory once the log had grown large
- [PI-STICK-SMALL-PUSH-NO-RETRY-75](PI-STICK-SMALL-PUSH-NO-RETRY-75.md): The Pi stick update stops when the push of the image's small checksum file times out once, though the image push itself is retried
- [RCOUNT-TIMEREFRESH-SUMMED-AS-ONE-FRAME-75](RCOUNT-TIMEREFRESH-SUMMED-AS-ONE-FRAME-75.md): The renderer counters count a whole timerefresh turn (128 views) as one frame, and go on showing their last line after they are turned off
- [TEST-GHOSTGATE-ARRIVAL-FACES-ROCK-67](TEST-GHOSTGATE-ARRIVAL-FACES-ROCK-67.md): The in-game check's still of Ghostgate shows a slope of rock: the test stood at the place label's point and looked away from the fortress

Related bugs in other categories:

- [AUDIO-HOST-LOAD-33](AUDIO-HOST-LOAD-33.md): Music and sound crackle when the emulator shares a fully loaded CPU

<!-- END GENERATED CATEGORY -->
