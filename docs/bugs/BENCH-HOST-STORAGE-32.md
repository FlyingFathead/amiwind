# BENCH-HOST-STORAGE-32: Emulator disk timings with the hard file in a Windows folder measure the PC, not FFS

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.36 (date not recorded) |
| Last checked | 8 October 2026, in v0.0.33-dev, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.33-dev (44 releases); the last look: first noticed, 8 October 2026. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | Emulator disk timings with hard files in a Windows folder |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.33-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.33-dev (last seen) |
| Severity | low: Measurement-method issue: earlier disk timings inflated and relative only. |
| Family | Emulator measurement method (`benchmark-method`) |
| Feature | Speed and memory on the Amiga (`performance`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.33-dev
- 2026-10-08: CHIM world-format follow-up findings: FFS sweep, walk replay and per-placement visibility (branch v0.0.33-chim-format).

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.36 (11 October 2026)._

## Status: 8 October 2026

Open (benchmark method). Found by the CHIM world-format follow-up (FFS sweep, branch
v0.0.33-chim-format, commit 66d316b; table in `docs/HARDWARE-BENCHMARK.md` on that branch).

## Symptom

The same 64 MiB hard file, same FS-UAE profile (cycle-approximate 68040), `awbench seek`, random
16 KiB requests in an 8 MB file: 18.3-21.2 ms per request with the hard file on the PC's Linux side
(a Docker volume), 33.2-35.3 ms with the same file in a Windows folder shared into the container. A
real world disk of a test build read from a Windows folder took 122-146 ms per random request.
Straight 16 KiB requests: 0.41-0.88 ms against 2.9-3.7 ms (JIT profile: 0.07 ms against 1.09 ms).

## Where

Every FS-UAE disk or crossing timing taken with the hard files in a Windows folder shared into the
container. Known to include:

- [STREAM-FFS-SEEK-32](STREAM-FFS-SEEK-32.md): the first measurement (36 ms per random 16 KiB read),
  from the renderer counters work;
- [SEYDA-READ-SLOW-31](SEYDA-READ-SLOW-31.md): the crossing benches (`read_s` per map);
- [CHIM-READ-RUNS-33](CHIM-READ-RUNS-33.md): the 36 ms per seek it quotes as its starting point.

Relative results inside one batch on the same storage keep their direction, but absolute
milliseconds and the share of time spent reading are likely inflated by host I/O.

## How it happened

The emulated machine waits for every block the PC reads. A Windows folder shared into a Linux
container is far slower per request than container-native storage (the same effect as
[BUILD-WINDOWS-DOCKER-SLOW-31](BUILD-WINDOWS-DOCKER-SLOW-31.md) for builds), and FS-UAE passes that
latency on to the emulated FFS.

## Why it was not caught

No benchmark had compared the same hard file on two kinds of host storage; the hard file's place on
the PC was not part of the benchmark record.

## Reproduction

Copy one hard file to a Docker volume and to a shared Windows folder; run `awbench seek` on both in
the same FS-UAE profile and compare the random-position column.

## Repair

Not yet: rule for every emulator disk timing: the hard files sit on container-native storage (a
Docker volume or the container's own file system), never in a shared Windows folder. Earlier
timings are relative only; the ones that matter are to be repeated on container-native storage.

## Verification

Pending: repeat the Seyda crossing bench and the seek bench with the hard files on a Docker volume.

## Prevention

Every disk benchmark report records where the hard files sit on the PC; benchmark scripts refuse a
hard file in a shared Windows folder for disk timings.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Emulator measurement method (`benchmark-method`). Emulator numbers are relative until a hardware number exists; same-session runs with a drift control. See [families](README.md#families).

- [BENCH-AWBENCH-BUFFERS-32](BENCH-AWBENCH-BUFFERS-32.md): awbench reported the stale buffer count after AddBuffers
- [BENCH-DISK-BYTES-32](BENCH-DISK-BYTES-32.md): FS-UAE moves disk bytes at about 90 MB/s, so it cannot price what a walk reads
- [BENCH-FSUAE-FREQ-32](BENCH-FSUAE-FREQ-32.md): FS-UAE ignores uae_cpu_frequency in cycle-exact mode
- [BENCH-FSUAE-JIT-HANG-32](BENCH-FSUAE-JIT-HANG-32.md): An FS-UAE JIT session hung with a Windows-folder hard file mounted
- [BENCH-JIT-PROFILE-32](BENCH-JIT-PROFILE-32.md): Every frame-rate and load-time figure was measured with the emulator at host speed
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

- [CHIM-READ-RUNS-33](CHIM-READ-RUNS-33.md): CHIM crossings read little but in many separate runs, so FFS seeks dominate
- [SEYDA-READ-SLOW-31](SEYDA-READ-SLOW-31.md): dev1 Seyda crossings read slower than the ov700 test image
- [STREAM-FFS-SEEK-32](STREAM-FFS-SEEK-32.md): Random 16 KiB reads on FFS run at 0.44 MB/s and take most of the CPU

<!-- END GENERATED CATEGORY -->
