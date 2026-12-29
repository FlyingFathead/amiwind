# BENCH-SESSION-DRIFT-32: Emulated disk time drifts about 1.6x between FS-UAE sessions

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.36 (date not recorded) |
| Last checked | 8 October 2026, in v0.0.33-dev, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.33-dev (44 releases); the last look: first noticed, 8 October 2026. |
| Filed | By someone not recorded, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | FS-UAE disk timing across sessions |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.33-dev |
| Reproduction | sometimes |
| Duplicate of | no |
| Persists in | v0.0.33-dev (last seen) |
| Severity | low: Identical read lists take up to 1.6x longer between emulator sessions; a measurement-method issue. |
| Family | Emulator measurement method (`benchmark-method`) |
| Feature | Speed and memory on the Amiga (`performance`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.33-dev
- 2026-10-08: Image-parallel follow-ups merged: Fixed in source on the v0.0.32 development line, not yet shipped (state stays open): BUILD-LIGHT-THREADS-32 (one light thread for every map through one helper; maps lit with several threads before now ...
- 2026-10-08: CHIM world-format follow-up findings: FFS sweep, walk replay and per-placement visibility (branch v0.0.33-chim-format).

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.61-dev1 (5 November 2026)._

## Status: 8 October 2026

Open (benchmark method). Found by the CHIM world-format follow-up (branch v0.0.33-chim-format).

## Symptom

The same read lists on the same hard file took up to about 1.6 times as long in one FS-UAE session
as in another, even with the cycle-approximate 68040 profile. Even the FFS sweep's drift-control
rerun of its first variant moved random reads from 19.7 to 21.8 ms and 1 MiB skips from 5.3 to
8.6 ms.

## Where

Every FS-UAE disk timing compared across sessions.

## How it happened

Cause not measured. The host was heavily loaded by concurrent builds during these sessions (a dev1
image pass and a 16-job profiling build on the 24-thread host); host load is a likely contributor
but is unmeasured. Host storage also matters ([BENCH-HOST-STORAGE-32](BENCH-HOST-STORAGE-32.md)).

## Why it was not caught

Earlier comparisons were serial A/Bs in separate sessions without a drift-control rerun.

## Reproduction

Run the same `awbench replay` list in two FS-UAE sessions on the same hard file and compare the
totals.

Builds now record host load (8 October 2026, 1776e16): the build profiler stores, per stage, how
busy the whole machine was and marks stages run while other work used more than 25 % of it as
`host_busy` ([BUILD_PROFILE.md](../BUILD_PROFILE.md)). Emulator benchmark sessions do not record it
yet.

## Repair

Not yet: only same-session runs with a drift-control rerun (A, variants, A again) are compared.

## Verification

Pending: repeat on a quiet machine to separate host load from emulator drift.

## Prevention

Timing runs record the concurrent host load (other containers and their CPU use) and are repeated
on a quiet machine before any conclusion is drawn; every sweep includes a drift-control rerun.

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
- [CLIP-AUDIO-UNDERRUN-BUSY-HOST-70](CLIP-AUDIO-UNDERRUN-BUSY-HOST-70.md): Clips recorded with sound while builds and gates run have crackling music: the emulator's audio buffer runs dry
- [EMU-JIT-FAULT-ADDRESS-36](EMU-JIT-FAULT-ADDRESS-36.md): FS-UAE JIT reports fault addresses during the Vivec stage A boot smoke
- [EMU-WARP-STARVES-GAME-CPU-67](EMU-WARP-STARVES-GAME-CPU-67.md): In the emulator's warp mode the game gets far less processor time per second of its own clock, so its frames take seconds of game time
- [PERF-SAMPLER-EXITED-NO-OUTPUT-69](PERF-SAMPLER-EXITED-NO-OUTPUT-69.md): The performance sampler stopped by itself with an error code and no message
- [PERF-SAMPLER-READS-WHOLE-HWINFO-LOG-73](PERF-SAMPLER-READS-WHOLE-HWINFO-LOG-73.md): The private performance sampler read the whole hardware log every 30 seconds, taking up to 7 GB of memory once the log had grown large
- [PI-STICK-SMALL-PUSH-NO-RETRY-75](PI-STICK-SMALL-PUSH-NO-RETRY-75.md): The Pi stick update stops when the push of the image's small checksum file times out once, though the image push itself is retried
- [RCOUNT-TIMEREFRESH-SUMMED-AS-ONE-FRAME-75](RCOUNT-TIMEREFRESH-SUMMED-AS-ONE-FRAME-75.md): The renderer counters count a whole timerefresh turn (128 views) as one frame, and go on showing their last line after they are turned off
- [TEST-GHOSTGATE-ARRIVAL-FACES-ROCK-67](TEST-GHOSTGATE-ARRIVAL-FACES-ROCK-67.md): The in-game check's still of Ghostgate shows a slope of rock: the test stood at the place label's point and looked away from the fortress

Related bugs in other categories:

- [STREAM-FFS-SEEK-32](STREAM-FFS-SEEK-32.md): Random 16 KiB reads on FFS run at 0.44 MB/s and take most of the CPU

<!-- END GENERATED CATEGORY -->
