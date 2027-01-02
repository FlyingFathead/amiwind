# BENCH-NO-STANDARD-DEMO-48: real Amigas have no standard benchmark

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 25 October 2026, in v0.0.51 |
| Last checked | 24 October 2026, in v0.0.48, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.48 (31 releases); the last look: first noticed, 24 October 2026. |
| Filed | By a build check, on 24 October 2026, time not recorded, in v0.0.49 |
| Closed | Not closed |
| Where | docs/REAL_HARDWARE.md, docs/HARDWARE-BENCHMARK.md; the image ships no demo |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 24 October 2026, in v0.0.48 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.48 (last seen) |
| Severity | medium: Real-machine figures (A4000 0.2 fps, A3000 RTG 0.6 to 0.7 fps) cannot be compared: each tester records their own walk |
| Family | Emulator measurement method (`benchmark-method`) |
| Feature | Speed and memory on the Amiga (`performance`) |
| Playtest version | none: found in source (development branch, tests or gates), not in a playtest build |
| From commit | source and engine 334d2f6 |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

_Last updated with AmiWind v0.0.49 (24 October 2026)._

## Status: 24 October 2026

Open. The hardware page now names `dbg fps` and the timedemo steps ([AmiWind on real hardware](../REAL_HARDWARE.md)).
The repair is planned for v0.0.50 ([roadmap](../ROADMAP.md#one-standard-timedemo-for-real-amigas-v0049)).

## Symptom

Two real machines have reported a frame rate: an A4000 with a 68060 at 100 MHz (AGA, an earlier build, about 0.2
frames per second) and an A3000 with a 68060 at 80 MHz through RTG on the tester's own modified build (about 0.6 to
0.7 on a short timedemo). The two cannot be compared: each tester recorded their own walk with their own settings. A
tester asked how to show the frame rate and how to measure; the hardware page did not say. The same tester found no
`awbench` in the build: the builder makes it (the build run's `engine/awbench`) but the image does not carry it,
while the hardware page tells testers to run it first.

## Repair

1. `awbench` on the image, beside the game, so a tester has it without building anything.
2. One standard demo in every image: a fixed walk in Balmora and one outdoors, recorded once on the shipped CHIM
   world.
3. One command that plays them with `timedemo` and writes the machine, the settings that change the frame, the frame
   rate and the renderer counters to one file to send back.
4. A results table on the hardware page, machine by machine, and the same demos in the emulator on every development
   build.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Emulator measurement method (`benchmark-method`). Emulator numbers are relative until a hardware number exists; same-session runs with a drift control. See [families](README.md#families).

- [BENCH-AWBENCH-BUFFERS-32](BENCH-AWBENCH-BUFFERS-32.md): awbench reported the stale buffer count after AddBuffers
- [BENCH-DISK-BYTES-32](BENCH-DISK-BYTES-32.md): FS-UAE moves disk bytes at about 90 MB/s, so it cannot price what a walk reads
- [BENCH-FSUAE-FREQ-32](BENCH-FSUAE-FREQ-32.md): FS-UAE ignores uae_cpu_frequency in cycle-exact mode
- [BENCH-FSUAE-JIT-HANG-32](BENCH-FSUAE-JIT-HANG-32.md): An FS-UAE JIT session hung with a Windows-folder hard file mounted
- [BENCH-HOST-STORAGE-32](BENCH-HOST-STORAGE-32.md): Emulator disk timings with the hard file in a Windows folder measure the PC, not FFS
- [BENCH-JIT-PROFILE-32](BENCH-JIT-PROFILE-32.md): Every frame-rate and load-time figure was measured with the emulator at host speed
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

<!-- END GENERATED CATEGORY -->
