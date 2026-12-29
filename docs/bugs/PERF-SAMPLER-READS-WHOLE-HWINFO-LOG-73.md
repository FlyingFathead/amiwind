# PERF-SAMPLER-READS-WHOLE-HWINFO-LOG-73: The private performance sampler read the whole hardware log every 30 seconds, taking up to 7 GB of memory once the log had grown large

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 24 December 2026, in v0.0.76 |
| Last checked | 11 December 2026, in v0.0.73-dev3, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.73-dev3 (4 releases); the last look: first noticed, 11 December 2026. |
| Filed | By the maintainer, on 11 December 2026 at 03:11 UTC, in v0.0.73-dev3 |
| Closed | Not closed |
| Where | the private performance sampler (container and host load samples) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 11 December 2026, in v0.0.73-dev3 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.73-dev3 (last seen) |
| Severity | high: memory taken from builds and gates running at the same time |
| Family | Emulator measurement method (`benchmark-method`) |
| Feature | The Toolkit and the project's tools (`tooling`) |
| Playtest version | private tooling |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | a private tooling script outside the repository; no build is involved |
| Platform or emulator | not in game (private tooling, not the game) |

<!-- END GENERATED FACTS -->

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
- [EMU-JIT-FAULT-ADDRESS-36](EMU-JIT-FAULT-ADDRESS-36.md): FS-UAE JIT reports fault addresses during the Vivec stage A boot smoke
- [EMU-WARP-STARVES-GAME-CPU-67](EMU-WARP-STARVES-GAME-CPU-67.md): In the emulator's warp mode the game gets far less processor time per second of its own clock, so its frames take seconds of game time
- [PERF-SAMPLER-EXITED-NO-OUTPUT-69](PERF-SAMPLER-EXITED-NO-OUTPUT-69.md): The performance sampler stopped by itself with an error code and no message
- [PI-STICK-SMALL-PUSH-NO-RETRY-75](PI-STICK-SMALL-PUSH-NO-RETRY-75.md): The Pi stick update stops when the push of the image's small checksum file times out once, though the image push itself is retried
- [RCOUNT-TIMEREFRESH-SUMMED-AS-ONE-FRAME-75](RCOUNT-TIMEREFRESH-SUMMED-AS-ONE-FRAME-75.md): The renderer counters count a whole timerefresh turn (128 views) as one frame, and go on showing their last line after they are turned off
- [TEST-GHOSTGATE-ARRIVAL-FACES-ROCK-67](TEST-GHOSTGATE-ARRIVAL-FACES-ROCK-67.md): The in-game check's still of Ghostgate shows a slope of rock: the test stood at the place label's point and looked away from the fortress

Related bugs in other categories:

- [CONTAINER-READ-ENOMEM-66](CONTAINER-READ-ENOMEM-66.md): In the development container, reads of the repository files sometimes fail with "Cannot allocate memory"; a retry works, so a check that hits it can report an unrelated failure

<!-- END GENERATED CATEGORY -->
