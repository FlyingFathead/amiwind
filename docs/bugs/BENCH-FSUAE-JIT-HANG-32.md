# BENCH-FSUAE-JIT-HANG-32: An FS-UAE JIT session hung with a Windows-folder hard file mounted

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), in v0.0.36 (date not recorded) |
| Last checked | 8 October 2026, in v0.0.33-dev, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.33-dev (45 releases); the last look: first noticed, 8 October 2026. |
| Filed | By the developer, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | FS-UAE JIT session with a host-folder hard file |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.33-dev |
| Reproduction | once |
| Duplicate of | no |
| Persists in | v0.0.33-dev, v0.0.65-rc3 (last seen) |
| Severity | low: Seen once in a benchmark sweep; cause unknown. |
| Family | Emulator measurement method (`benchmark-method`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.33-dev
- 2026-10-08: CHIM world-format follow-up findings: FFS sweep, walk replay and per-placement visibility (branch v0.0.33-chim-format).

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.36 (11 October 2026)._

## Status: 8 October 2026

Open. Cause unknown. Found by the CHIM world-format follow-up (FFS sweep, branch
v0.0.33-chim-format).

## Symptom

One FS-UAE session with the JIT profile stopped making progress for at least 10 minutes while a
hard file in a Windows folder shared into the container was mounted; one row of the JIT table was
left incomplete.

## Where

FS-UAE with the JIT profile; hard file on host storage shared from Windows.

## How it happened

Unknown. Seen once.

## Why it was not caught

First JIT run of the sweep with that hard file.

## Reproduction

Not yet reproduced: rerun the JIT seek sweep with the hard file in a Windows folder, then on a
Docker volume.

## Repair

Not yet. Disk timings use container-native storage anyway
([BENCH-HOST-STORAGE-32](BENCH-HOST-STORAGE-32.md)).

## Verification

Pending.

## Prevention

Benchmark sessions have a time limit and report a stalled session instead of waiting.

## Related freezes

10 October 2026: possible link to [HANG-IDLE-DUSK-35](HANG-IDLE-DUSK-35.md) (full analysis and repair: a music stream read that never returns while the main loop waits for it): there a disk read reply is lost below the game (file system handler, hard file device or the emulator host disk thread), and this session hung with a hard file on host storage. Not confirmed.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Emulator measurement method (`benchmark-method`). Emulator numbers are relative until a hardware number exists; same-session runs with a drift control. See [families](README.md#families).

- [BENCH-AWBENCH-BUFFERS-32](BENCH-AWBENCH-BUFFERS-32.md): awbench reported the stale buffer count after AddBuffers
- [BENCH-DISK-BYTES-32](BENCH-DISK-BYTES-32.md): FS-UAE moves disk bytes at about 90 MB/s, so it cannot price what a walk reads
- [BENCH-FSUAE-FREQ-32](BENCH-FSUAE-FREQ-32.md): FS-UAE ignores uae_cpu_frequency in cycle-exact mode
- [BENCH-HOST-STORAGE-32](BENCH-HOST-STORAGE-32.md): Emulator disk timings with the hard file in a Windows folder measure the PC, not FFS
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

- [HANG-IDLE-DUSK-35](HANG-IDLE-DUSK-35.md): The game freezes with the music looping after the player is left idle for a few minutes outdoors, seen around sundown

<!-- END GENERATED CATEGORY -->
