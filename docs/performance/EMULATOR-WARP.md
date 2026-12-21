# Emulator warp mode, measured

_Last updated with AmiWind v0.0.75-dev12 (20 December 2026)._

These numbers measure FS-UAE's warp mode itself, to decide whether it can run the automated test sessions (the
gameplay journeys of [GAME_RECORDER.md](../GAME_RECORDER.md)) faster. They are not a measurement of the game's speed,
and warp is never used for one ([FS-UAE-DEVELOPMENT.md](../FS-UAE-DEVELOPMENT.md#engine-boot-and-map-load-smoke)).
Register: [EMU-WARP-STARVES-GAME-CPU-67](../bugs/EMU-WARP-STARVES-GAME-CPU-67.md).

## Decision: closed and deferred, not used

**Warp and the other emulator speed switches are not used for test sessions.** The question is closed and deferred,
because it is not worth the time or effort. Two rounds of measurement found no setting that made a session faster
without breaking it:
- November 2026, the opening journey: plain warp stalled at the first load. Warp at a limit of 100 frames a second made
  the first load more than ten times slower in host time.
- December 2026, a short speed session: each candidate either never finished a map load, never let the map settle, or
  changed the game's own pace.

Sessions run at the emulator's normal speed. They are made faster by the means in
[What speeds a test session up instead](#what-speeds-a-test-session-up-instead). A run made with a speed switch anyway
is marked as no timing and is never compared with other runs.

## Second round, December 2026

- **Image:** the v0.0.75-dev10 build (commit fb462cf67), its own engine. The emulator was as in the first round, plus
  the deterministic option in every run.
- **Session:** a short speed probe, the same script in every run, one run at a time. The steps:
  - a new game started at Seyda Neen's centre, waiting until the map is in play and settled;
  - the jump key held for 40 s of the game's clock, the jumps the game's rules made counted before and after;
  - a teleport to Vivec;
  - one minute of the game's clock standing in Vivec, Arena.
- **What decides:** a candidate must beat the normal speed on all of the following:
  - the game's minutes in fewer host seconds;
  - loads no slower;
  - the same jumps per second of the game's clock, within 5 %;
  - frames under the engine's 100 ms cap.

| Run | Result | Loads (Seyda Neen, Vivec) | 40 s of jumping | The Vivec minute |
| --- | --- | --- | --- | --- |
| normal speed | PASS, 189 s | 10 s, 17 s | 42 jumps in 42.4 s of game clock, 44 host s | 61 host s |
| doubled clock, no warp (a display rate of 100 frames a second, locked) | ran, 156 s; fails | 13 s, 22 s (slower) | 32 jumps in 42.8 s of game clock (8 frames per game second against 31), 27 host s | 33 host s |
| warp, limit 100 | FAIL | the first map (Balmora) never finished loading in 2 minutes: the game waited on a file read | — | — |
| warp, the processor at the real-speed setting, throttle 5000 | FAIL | Seyda Neen in play, but never settled in 600 s | — | — |

- **The doubled clock** ran the game's clock about 1.8 times as fast per host second. But the emulator's own work per
  host second doubled with it, so the game drew fewer frames per host second. Its loads took 30 to 50 % longer. Each
  frame covered more of the game's clock, and the game's own pace changed: 32 jumps where the normal speed made 42.
- **Warp with the processor at the real-speed setting** ran the game's clock about seven times as fast as the host's.
  But every frame stayed at the engine's 100 ms cap (805 ms frames were seen). The game's logic no longer kept pace
  with its clock, and the map never counted as settled.
- Two more candidates (a higher processor throttle and a display rate of 150) were planned and not run: the question
  was closed first.

## What was run

- **Image:** the v0.0.66 release build (commit ad5e9a0a), its own engine.
- **Emulator:** FS-UAE 3.1.66, an A1200 with a 68040 and its FPU, JIT, the processor at its fastest setting, 32 MB of
  Fast RAM, the disks on the IDE port.
- **Session:** the opening journey, `tests/sessions/journey_opening.txt` (nine steps in two parts), the same script in
  every run, on 17 November 2026, one run at a time.
- **Clocks:** the game's state file read every 5 seconds through the session: the engine's clock (`realtime`, the
  emulated machine's timer), its frame time (`frame_ms`: at most 100 ms are counted for one frame, and the engine
  runs at most 72 frames a second, 13.9 ms), and the in-game clock, each against the host's seconds.
- **Runs:**
  1. without warp;
  2. with `warp_mode = 1`;
  3. with `warp_mode = 1`, a warp limit of 100 emulated frames a second (twice a PAL machine's pace) and the
     deterministic option (against the test console folder's stall that ended run 2);
  4. without warp, with the deterministic option (run 3's baseline).

## Results

| Run | Journey | Engine clock per host second | First load (Seyda Neen) | Frame time |
| --- | --- | --- | --- | --- |
| 1. no warp | PASS 42/42 checks; part A 1,012 s, part B 148 s | 1.00 (956.5 s in 956.6 s) | in play 8 s after the command; the load frame 5.6 s, 5.3 s of it file work | median 16.9 ms in play (13.9 to 38.6 ms by place) |
| 2. warp | stopped at the first load | 31 at the start (467.6 s in the first 15 s) | never finished: the test console folder's stall | 100 ms (the cap); the menu's frames 5.6 to 6.6 s of engine clock each |
| 3. warp, limit 100, deterministic | stopped at the first load | 1.8 at the menu | the load frame 151.0 s of engine clock, 135.8 s of it file work (the same 470 file calls and 282 KB of reads as run 1), about 75 host s; stopped by the session's in-play limit | 13.9 ms at the menu (the 72-a-second cap), 100 ms during the load |
| 4. no warp, deterministic | PASS 42/42 checks; part A 947 s, part B 154 s | 0.95 (849.8 s in 891.1 s) | in play 9 s after the command | median 21.6 ms in play (13.9 to 30.2 ms by place) |

In run 1 the in-game clock moved 0.42 game minutes per host second in play (321 game minutes in 760 host seconds), in
run 4 0.38. The last minutes of run 4 had a test suite running beside them, so its host load was not the same as run
1's.
The start to the main menu took 17 s in runs 1 and 4, 15 s in run 2 and 46 s in run 3.

## What it means

- **Warp only shortens the time the emulated machine is idle.** Where the game works (a load, a busy frame), warp takes
  host time away from the 68040: without a limit nearly all of it, with a limit of twice the machine's pace enough to
  make the start nearly three times and the first load more than ten times slower in host time (the load's work took
  151 s of the engine's clock instead of 5.6 s).
- **The session's own waits are host seconds.** Part A of the opening journey holds 83 fixed waits, about 545 of its
  1,012 seconds; warp cannot shorten them.
- **Plain warp brings the test console folder's stall at once.** Without warp it comes about once in 100 loads
  ([CHIM-SEYDA-BALMORA-LOAD-HANG-43](../bugs/CHIM-SEYDA-BALMORA-LOAD-HANG-43.md)); with warp it came at the first load,
  since the emulator then runs thousands of frames a second and each one touches the interrupt word that the folder's
  host thread also writes.
- So warp is not used to speed up the test sessions.

## Why warp behaves so

In FS-UAE 3.1.66 (the release tag's source), `custom.cpp` `compute_vsynctime` (lines 3853-3861): with warp on, the
host time of one emulated frame is the host's time base divided by the limit, or one unit without a limit.
`hsync_handler_post` (lines 8260-8294) gives the processor extra time on every display line. With warp it is switched
off (line 8266, `!currprefs.turbo_emulation`), and the processor keeps only the time left at the frame's last line.
The emulator's own work for each frame (the chip set, the display) is paid for every frame, so the more frames a
second warp runs, the less of each second is left for the 68040. The front end paces warp at 10,000 frames a second
(`od-fs/video.cpp` lines 240-245, `fs-uae/video.c` lines 648 and 687-697). The engine itself counts at most 100 ms for
one frame, so frames longer than that do not move the game's logic any faster either. (The first round's page cited
lines of a later source tree, 1399-1407 of `custom.cpp`; the lines above are those of the 3.1.66 tag.)

## What speeds a test session up instead

In the order of their measured share of the opening journey's time:

1. **Waits by condition.** A step waits until the game says it is done (the map is loaded, the journal stage is
   reached), with a limit, instead of a fixed number of host seconds.
2. **Fewer walks where the walk is not what is tested.** Teleports and the console's quest state reach a quest's next
   step directly; walks stay where a follower or the route itself is checked.
3. **Sessions side by side**, within what the machine and the emulator slots allow.
