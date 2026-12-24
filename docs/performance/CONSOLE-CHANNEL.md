# The test channel into the game's console

How fast a test session gets console commands into the running game and their results back. The remote console is
off in a player's game (`aw_remote 0`, not saved to the configuration); everything here is the test channel, switched
on by the test harness. Every number below is a debug intervention (console commands and teleports sent by the
harness), never a measurement of gameplay.

Setup for every session: the v0.0.73-dev2 image, an engine of the batch executor's branch, FS-UAE at 32 MB Fast RAM,
68040, no warp. Two scenes: Seyda Neen (an exterior with people and creatures) and the census room (a plain interior).
The numbers are kept in the perf database (`tools/perf_db.py`, the runs named below).

## Before: one command a file

`tools/console_step_gaps.py before`, over the 60 newest test sessions before the batch executor (3,283 console
commands, the host's whole seconds in each session's steps.log): 2,277 commands came straight after another one; the
gap between them was **1.63 s on average, median 1 s, 90th percentile 3 s, longest 110 s**. The harness wrote one
command a file and waited for the game, which looks for the file twice a second, to take it.
Perf database run: `2026_12_10_v0.0.73-dev2_console-step-gaps-before`.

## After: batches on the game's frames

A batch is one file of up to 64 steps, run by the game one step after another on its frames, with one trace line a
step (docs/FS-UAE-DEVELOPMENT.md "Batches"). `tools/console_step_gaps.py after`, over the five batches of one session
(131 command steps straight after another one, the game's clock in milliseconds from the trace): **0.083 s on
average, median 0.049 s, 90th percentile 0.151 s, longest 0.319 s**.
Perf database run: `2026_12_11_v0.0.73-dev2_console-step-gaps-after`.

## The channel's three numbers

`tools/console_step_gaps.py channel`, the harness's own clock (nanoseconds, looked at every 20 ms). Round trip: 20
commands sent one at a time, each timed from its file being in place to its acknowledgement (folder: its echo in
console.log; batch: the batch's done line). Bulk: 60 commands in one submission, timed to the last acknowledgement.
Idle cost: 20 s with the channel on and 20 s off, the frame-spike report around each (no spike of 100 ms or more in
either, both scenes).

| scene | round trip, folder | round trip, batch | bulk 60, folder | bulk 60, batch (one step a frame) |
|---|---|---|---|---|
| Seyda Neen | median 501 ms, p90 581, worst 829 | median 505.5 ms, p90 606, worst 791 | 365 ms | 5,962 ms |
| census room | median 505 ms, p90 564, worst 753 | median 504 ms, p90 540, worst 732 | 209 ms | 4,700 ms |

Perf database run: `2026_12_11_v0.0.73-dev2_console-channel-acc6`.

What the numbers say:

- The round trip is the game's half-second look for the command file, whether the file holds a plain command or a
  batch. A faster look, or a transport without a file (the serial port), is what shortens it.
- A bulk batch ran one step a frame: 60 steps were 60 frames, 82 ms a step in Seyda Neen and 77 ms in the census room.
  Before the trace file was held open for the batch (one open, seek, write and close for each of a step's two lines),
  a step cost 160 ms in Seyda Neen.
- The same 60 commands in one plain command file all run in one frame, but without a result line each.

## Several command steps a frame

A batch may now ask for up to eight command steps a frame (`frame N` in its first line). The harness's bulk batch
uses `frame 8`. Its measurement: (pending, the next session).

## A faster look

The game looks for the command file every half second by default. The console setting `aw_remote_period S` (0.05 to
5 seconds, in whole milliseconds) makes that look more or less often while the remote console is on; the state file's
`poll_ms` line names the period in effect, and `tools/engine_smoke.py --remote-period S` sets it for a session
([FS-UAE development](../FS-UAE-DEVELOPMENT.md#batches)). Each look is an attempt to open the command
file, one rewrite of the state file and one append of the console lines, all on the remote folder, so a period of
0.05 is ten times the file calls of the default. Its measurement: (pending: the round trip, bulk and idle cost of the
table above with periods of 0.05, 0.1 and 0.5 in both scenes, and the load repeat sessions of
`tests/sessions/load_repeat_hops.txt` with the shortest period, against the stops they had at the half second).
