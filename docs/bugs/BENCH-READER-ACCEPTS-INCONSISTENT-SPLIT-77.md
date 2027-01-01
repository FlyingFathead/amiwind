# BENCH-READER-ACCEPTS-INCONSISTENT-SPLIT-77: The benchmark result reader accepts a result whose drawing and disk frame counts were changed, and then a wrong drawing average; it also accepts a non-number and records the same result twice

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 31 December 2026, in v0.0.79-dev1 |
| Last checked | 1 January 2027, in v0.0.79-dev1, a test, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed by a test, v0.0.79-dev1 (e0a672bc98), 1 January 2027. |
| Filed | By the developer, on 29 December 2026 at 01:04 UTC, in v0.0.77-dev6 |
| Closed | By the developer, on 31 December 2026 at 22:39 UTC, in v0.0.79-dev1; the maintainer was not asked; fixed (e0a672b) |
| Where | tools/bench_result.py (the benchmark result reader), check() and append() |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 29 December 2026, in v0.0.77-dev6 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.77 |
| Severity | low: A damaged or mistyped result file can put a wrong frame rate into the performance history; the game itself is not affected. |
| Family | Emulator measurement method (`benchmark-method`) |
| Feature | Speed and memory on the Amiga (`performance`) |
| Playtest version | v0.0.77-dev6 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |
| Platform or emulator | not in game (Found in the result reader with synthetic files outside the game; it is the same on every platform.) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.77 (7d968d0c) | 2026-12-29 | gate 18541 | The benchmark result reader refuses a result whose frame split, disk total or values disagree with its own samples, an empty run and repeated names (b449eb41d0); shipped in v0.0.77. |
| shipped | the v0.0.77 release build | v0.0.77 (7d968d0c1) | 2026-12-29 16:48 +0200 | the delivered build's commit 7d968d0c1 holds the fix commit 7d968d0c (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |
| confirmed by a test | a test module | v0.0.79-dev1 (e0a672bc98) | 2027-01-01 | 1 run of tests/test_bench_result.py SamplesDecide and MalformedIsRefused on the current development line in an isolated container: 17 cases, all passed | a split that does not agree with its samples is refused; no report is newer than the shipped build |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-29: reported in v0.0.77-dev6
- 2026-12-29: fixed in source: a gated commit, v0.0.77 (7d968d0c); gate 18541: The benchmark result reader refuses a result whose frame split, disk total or values disagree with its own samples, an empty run and repeated names (b449eb41d0); shipped in v0.0.77.
- 2026-12-29 16:48 +0200: shipped: the v0.0.77 release build, v0.0.77 (7d968d0c1); the delivered build's commit 7d968d0c1 holds the fix commit 7d968d0c (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it
- 2027-01-01: confirmed by a test: a test module, v0.0.79-dev1 (e0a672bc98); 1 run of tests/test_bench_result.py SamplesDecide and MalformedIsRefused on the current development line in an isolated container: 17 cases, all passed: a split that does not agree with its samples is refused; no report is newer than the shipped build

<!-- END GENERATED TIMELINE -->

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
