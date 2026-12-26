# Failure clips: what a failed test session leaves behind

_Last updated with AmiWind v0.0.77-dev1 (26 December 2026)._

When an automated test session fails, it cuts two short clips of its own screen, one of the first stall of the step
that failed and one of the final failure, and writes a notice that says what failed and where. The Toolkit's
[Playtest page](PLAYTEST_PAGE.md#a-failed-run) shows them, links the console log and the route on the map, and offers a
retry from each saved part of the run. A run that records no whole-run video keeps the last minute of its screen in a
rolling buffer, so the clips can still be made. `tools/failure_clip.py` does all of it, with ffmpeg and ffprobe.

## What a failed run leaves

In the session's output folder (`--out` of `tools/engine_smoke.py`):

```text
OUT/
  failure-notice.json     what failed, where, the clips, the retries (format aw-failure-notice)
  failure-notice.txt      the same as a short plain text, for a message
  failure-first-stall.mp4 the first stall of the failing step, from 30 s before it to 5 s after
  failure-final.mp4       the final failure, from 30 s before it to 5 s after
  failure-map.png         the run on the map: the intended route, the walked one, the failure (when it can be drawn)
  failclip/
    moments.json          the times the watcher saw: each step's first stall, the failing step, the end
    keep.json, keep-a/, keep-b/  the first stall's window, kept apart from the ring
    ring/, list.csv       the rolling buffer's segments
    watch.log, cut.log    what the watcher and the cut said
```

A run that passes writes no notice and no clips. Nothing here ever fails a run: a clip that cannot be made is named in
the notice with the reason, and the run's own result stands.

## Turning it on

```sh
python3 tools/engine_smoke.py ... --failure-clips          # clips from the whole-run video (--rec)
python3 tools/engine_smoke.py ... --failure-clips --ring   # and a rolling buffer of the screen
```

With `--failure-clips` the session's probe starts the watcher beside the game and, when the run fails, the cut. The
probe passes `FAILCLIP_RUN_ID`, the run's id for the Toolkit's links (the `--live-id`, else the output folder's name).
`RINGFPS` and `RINGCRF` (10 and 30) set the buffer's frame rate and quality.

## The clips

- Each clip runs from 30 seconds before its moment to 5 seconds after it, H.264 in MP4, and is checked with ffprobe
  before the notice names it: its length, its frames and that it plays.
- **The first stall** is the first "no nearer" (or a wedged or blocked line) of the step that failed. **The final
  failure** is the step's end with its failed result.
- When the two windows overlap, one clip covers both: `failure-final.mp4`, and the notice says so.
- A clip is cut from what has the moment: the window kept apart at the first stall, the rolling buffer, or the whole-run
  video, in that order. Each clip says which one, and how good its times are: the watcher's own clock, or the times of
  the step records and the clock samples around the console line for a run made without the watcher.
- When a source starts later or ends sooner than the window, the clip is shorter and says so (`short`).

## The rolling buffer

For a run without a whole-run video (`--ring`), the watcher records the screen into 12 segments of 5 seconds, written
over in turn: the last 60 seconds, never more. The window around the first stall of each step (30 s before to 5 s after)
is copied apart into one of two fixed slots, so the final failure's minute cannot write over it. The buffer is closed 5
seconds after the failure, or at once when the game is gone. It records whether or not anyone watches the run.

Its cost, measured on a session's own 1024 x 768 picture at 10 frames a second, quality 30, two encoder threads: the
encoder used 4 to 7 % of one core, and a minute of the screen took 1.6 to 2.1 MB (one 5-second segment 118 to 197 KB).
With the two kept windows, a run's buffer holds at most about 5 MB. The cost of reading the screen itself was not
measured here.

A run that passed keeps its buffer in `failclip/`, a fixed set of files that the next run in the same folder writes
over. A harness that keeps many runs moves it out of the run's folder into a folder of passed buffers (never removing
it), with a `clearable.json` beside it (format `aw-clearable`) that says from when it may be cleared, unless the run asks
to keep it.

## The notice

`failure-notice.json`, format `aw-failure-notice`, schema 1:

| Field | What it holds |
| --- | --- |
| `item` | `{"id", "register", "todo"}`: the work items the macro names in its header (`#% register:` or `#% todo:`); without them the id is the macro's name. |
| `macro` | The macro's name, title, the failing line and its location. |
| `leg`, `point` | The leg (n of m) and the waypoint (n of m) of the failing step, when the macro walks a route. |
| `step` | The failing step of the batch: n of m, its state, its text and its console line. |
| `what` | What failed, in words: the stall and what was in the way, the step's end. |
| `target`, `previous`, `rise` | The point it walked to, the point before it (global XYZ) and the height between them. |
| `last`, `height_to_target` | The place, from the console's own last position line before the failure: map id, Interior or Exterior, cell, region, local and global XYZ, facing and tilt, and the line it came from; and the height from there to the target. |
| `tries` | The tries of the failing step (n of m). |
| `moments` | The time of the first stall and of the final failure, how good each is and where it came from. |
| `clips` | Each clip: file, what it covers (`first_stall`, `final`), its times, seconds, source, how good its times are (`times_good_to_s`), the ffprobe check, `short` and a note. |
| `clips_why` | Why there is no clip, when there is none. |
| `map_still`, `map_still_why` | `failure-map.png` when it was drawn, else why not. |
| `console_log` | The console log in the run's folder (`awctl/console.log`). |
| `inspect` | The route on the Toolkit's map page: `http://localhost:8090/amiwind-toolkit/map.html?run=RUN`. |
| `retry`, `retry_why` | The saved parts a retry can start from ([below](#retrying-from-a-saved-part)), or why there is none. |

`failure-notice.txt` is the same in a few plain lines, for example:

```text
FAILED  WALK-WEDGED-BALMORA-CAIUS-77
Seyda Neen to Balmora, leg 9 of 9, waypoint 6 of 12: movement stalled
Target -15888 -16304 754, previous Z 1129, rise -375; tries 4 of 4
Map balmora, Exterior, cell -2,-2, local 1071 -989 139, facing 105
[clip: first stall and final failure] [map still: intended blue, walked yellow, failed red]
Inspect route: http://localhost:8090/amiwind-toolkit/map.html?run=RUN
Console log: the run folder's awctl/console.log
Retry from the start of Seyda Neen to Balmora: the Toolkit run page's button
```

## Retrying from a saved part

A macro library entry ([tests/macros](../tests/macros/README.md)) can start from a save another entry makes
(`start: save NAME from ENTRY`, or `start: save file NAME from ENTRY`). Before a session, the harness asks the tool for
the run's retry options and writes them into the run's folder as `retry-options.json` (format `aw-retry-options`):

- the entry again from its own start, always;
- every entry that starts from a save this entry makes, with the save it needs.

After the run the notice lists only the options whose save is there. On the [Playtest page](PLAYTEST_PAGE.md#a-failed-run)
each one is a **Retry from** button: the same build, play and pace, started from that save.

## The tool

```sh
python3 tools/failure_clip.py watch --run DIR [--ring (--display :N | --testsrc SPEC)]   # beside the game
python3 tools/failure_clip.py cut --run DIR [--result TEXT] [--run-id ID]                 # after a failed run
python3 tools/failure_clip.py text DIR/failure-notice.json                                # the text again
python3 tools/failure_clip.py options ENTRY [--again-saves DIR]                           # the retry options
```

`cut` can also be run on an older run's folder by hand: without the watcher's times it takes them from the run's step
records and clock samples, and cuts from its whole-run video. `tests/test_failure_clip.py` checks it on a made-up
console and a test pattern video.

## Later

Not in this version:

- the Toolkit clearing the folder of passed buffers by itself;
- the Live Feed page showing a failed session's clips;
- batches of several sessions on the Playtest page.
