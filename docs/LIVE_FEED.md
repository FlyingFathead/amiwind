# Live Feed: scripted test sessions as they run

_Last updated with AmiWind v0.0.75 (18 December 2026)._

<!-- contents start -->
## Contents

- [The parts](#the-parts)
- [Show a live folder in the Toolkit](#show-a-live-folder-in-the-toolkit)
- [Start a session with the Live Feed](#start-a-session-with-the-live-feed)
- [The live folder](#the-live-folder)
- [The status file](#the-status-file)
- [The picture](#the-picture)
- [Writing from a script](#writing-from-a-script)
- [Stalled](#stalled)
- [The end of a run](#the-end-of-a-run)
- [Looking at it without the page](#looking-at-it-without-the-page)

<!-- contents end -->

The [AmiWind Toolkit](AMIWIND_TOOLKIT.md#live-feed)'s Live Feed page shows every scripted test session that is running
now, one tile each: the newest picture of its screen, the macro or script it plays, the step it is at, its last result,
where it is in the game, its state (running, stalled, passed, failed) and how long ago it last moved. A run that ends links
to its recording and result in your [gallery](GALLERY_INDEX.md).

Any test harness can feed it: a session writes a small status file and a picture into a folder of its own, and the
Toolkit server reads that folder. The writer is `tools/live_feed.py` (Python standard library only, one file, so it can be
copied next to a session that runs somewhere without the rest of the repository); the format is
`config/schemas/amiwind-live-1.json`.

Nothing of this runs inside the game: the picture is taken from the emulator's screen, outside it, and the status comes
from the harness. A game with the Live Feed on and one without it are the same game.

## The parts

| Part | What it is |
| --- | --- |
| The live folder | A folder you choose. Each running session has a folder in it, named by its session id. |
| `status.json` | The session's status (format `amiwind-live`, schema 1), written whole on every update. |
| `frame.png` or `frame.jpg` | The newest picture of the session's screen. |
| `tools/live_feed.py` | The writer (a command line and a Python class), the reader the server uses, and the settings command. |
| `tools/toolkit_serve.py --live DIR` | The Toolkit server: lists the sessions and serves their pictures, read only. |
| `amiwind-toolkit/live.html` | The page: asks the server every 3 seconds and updates the tiles in place. |

## Show a live folder in the Toolkit

Start the Toolkit server with the folder your sessions write into:

```sh
python3 tools/toolkit_serve.py --live /path/to/live --port 8031
```

and open `amiwind-toolkit/live.html` (or the Live Feed tab of the main page). `--live-keep-hours H` sets how long a session
whose status has not moved stays listed (12 hours by default); older ones are only hidden, never removed.

A server that is already running without `--live` shows the folder its settings file names. Set it with:

```sh
python3 tools/live_feed.py settings --live /full/path/to/live
```

This keeps the folder in the Toolkit's settings file (`~/.amiwind-toolkit/settings.json`, the same file that keeps the
gallery's place; `--settings FILE` for another one). The server looks at the file again every few seconds and shows the
folder without a restart; the page shows the command when no folder is set. The server itself never writes the file.

## Start a session with the Live Feed

The emulator sessions of `tools/engine_smoke.py` feed it when they are given the live folder:

```sh
python3 tools/engine_smoke.py --engine AmiWind --volume VOLUME --image-dir DIR --scratch DIR --roms ROMS \
  --out /path/to/runs/run-42 --macro quests/main/seg_box_ok --live /path/to/live
```

- `--live DIR` copies the writer beside the session, mounts the folder into the emulator's container (as `/live`) and
  names the session: its id is the `--out` folder's name (`--live-id ID` for another; a retry after an emulator disk
  stall is a session of its own, `ID-retry`), its macro the `--macro` name or the `--script` file's name, who runs it
  `--name` (`--live-who NAME` for another), its version the one the image folder's name carries.
- Every step of the session's script is a step on the tile ("step 3 of 12" and its line), and after it the step's
  result line and the place: the map id, the local and global position, and the facing and tilt as the debug HUD shows
  them (`dbg hud on`: the facing a compass heading, 0 north and clockwise; the tilt down positive). A library script,
  one step that can run for a long time, writes its place every 10 seconds while it runs. A step that stops
  the run as a stall turns the tile amber with the examination's line; the end writes the last screenshot and passed or
  failed with the result line.
- A still of the screen every 2 seconds (`--live-every S`), scaled to 512 wide. A session that has not moved on for 300
  seconds (`--live-stall S`) is shown as stalled: give a script's longest wait plus a margin.
- Without `--live` the session runs exactly as before. Every write is best effort: one that fails is said in the run's
  `logs/live-errors.txt` and never fails the run. The gallery hand-off at the end (`finish --gallery`) is not part of
  the session; it is called where the gallery is.

`--watch` is the profile for a session a person follows: `dbg watchpace on` (the automated walk, aim and fight turn the
view at a player's rate, and scripted presses wait a reading pause for the text they answer; see [A watchable
pace](FS-UAE-DEVELOPMENT.md#a-watchable-pace)) and `dbg menudelay 300` (`--watch-menudelay MS` for another) are sent at
the session's start and again whenever a load or New Game set them off; the emulator runs at its own speed, never in
warp; and the session's library scripts get three times their timeout. It needs a scripted session (`--script` or
`--macro`) with the remote console on. With `--live` as well, the session is on the Live Feed:

```sh
python3 tools/engine_smoke.py ... --macro quests/main/seg_box_ok --watch --live /path/to/live
```

## The live folder

```text
live/
  run-42/
    status.json
    frame.jpg
  journey-seyda-neen-7/
    status.json
    frame.png
```

- A session id is letters, digits and `.` `_` `-`, up to 81 characters, starting with a letter or digit (the gallery's id
  rule). Other names in the folder are passed over.
- Every file is written into a temporary file beside it (its name starts with a dot) and renamed into place, so a reader
  never sees half a file. Names starting with a dot are never listed or served.
- Links are not followed.
- A session folder whose status is missing, is not whole JSON or does not follow the format is listed as an error row
  that says why; the other sessions are shown as usual.

## The status file

One JSON object (`config/schemas/amiwind-live-1.json`). Times are seconds since 1970 (UTC).

| Field | What it holds |
| --- | --- |
| `format`, `schema` | `"amiwind-live"`, `1` |
| `session` | The session id: the name of its folder. |
| `run` | The run id its recording and stills go into the gallery under (by default the session id). |
| `macro` | The macro or script it plays. |
| `who`, `title` | Who runs it (a person, a job, a test runner); what it tests, one line. Optional. |
| `state` | `running`, `passed`, `failed` or `stalled`. |
| `step` | `{"n": number, "of": how many or null, "text": the step}`. |
| `result` | The last result line (what the last check found; at the end, the run's last line). |
| `where` | Where the session is, when known: the gallery's place fields (`map`, `space`, `cell`, `region`, `clicked`, `local` and `global` as three numbers, `facing` and `tilt` in degrees, ...). |
| `why` | `{"todo": [task IDs], "register": [bug IDs], "note": text}`. Optional. |
| `recent` | The last 12 updates, each `{"at": time, "text": line}`: the start, every step, result and stall, and the end. |
| `version`, `commit`, `build` | What it plays. Optional. |
| `started`, `updated`, `ended` | When it started, when this file was last written, when it ended (null while it runs). |
| `stall_after_s` | Seconds without an update after which the page shows a running session as stalled (60 by default). |
| `seq` | Counts the writes of this file. |
| `gallery` | Written at the end: `{"run": run id, "ids": [entry ids]}`, or `{"run": ..., "error": why they are not in the gallery}`. |

Text fields are kept on one line and cut to a few hundred characters.

## The picture

The newest picture is `frame.png` or `frame.jpg` (when both are there, the newer one is shown). The server serves a
picture only when it is whole: a PNG from its signature to its end chunk, or a JPEG from its start marker to its end
marker. A picture another program writes in place and the server catches half way is not served; the page keeps showing
the one before.

Pictures can come from three places:

- `live_feed.py frame --file PICTURE` copies a still the harness already took (the harness's own file is left as it is).
- `live_feed.py grab --input :99` takes one still of an X display through ffmpeg (`--every S` for one every S seconds
  until the session ends, `--width W` to scale it down).
- The ffmpeg that records the session's clip can write the picture too, as a second output of the same capture, so the
  screen is read once:

```sh
ffmpeg -f x11grab -framerate 15 -video_size 1024x768 -i :99 \
  -map 0:v -c:v libx264 -preset veryfast -crf 30 -pix_fmt yuv420p run.mp4 \
  -map 0:v -vf fps=1/2,scale=512:-2 -q:v 5 -update 1 -atomic_writing 1 "$LIVE/$SESSION/frame.jpg"
```

`-update 1` keeps writing the same file; `-atomic_writing 1` writes it under a temporary name and renames it into place.

## Writing from a script

From a shell script, one command per update:

```sh
L="python3 tools/live_feed.py"
$L start  --live "$LIVE" --session run-42 --macro open-every-door --steps 12 --who my-test-runner --version "$VERSION"
$L step   --live "$LIVE" --session run-42 --n 3 --text "walk to the north door"
$L result --live "$LIVE" --session run-42 --text "door 1 opened"
$L where  --live "$LIVE" --session run-42 --map seyda-neen --space exterior --local "1 2 3" --facing 90 --tilt -5
$L frame  --live "$LIVE" --session run-42 --file shots/step-3.png
$L finish --live "$LIVE" --session run-42 --state passed --text "every door opened" \
  --clip "$SHOTS/run-42/run.mp4" --still "$SHOTS/run-42/end.png" --gallery "$GALLERY" --media-root "$SHOTS"
```

From Python:

```python
import live_feed
s = live_feed.LiveSession(live_folder, 'run-42')
s.start('open-every-door', steps=12, who='my-test-runner')
s.step(3, 'walk to the north door')
s.result('door 1 opened')
s.where(map='seyda-neen', space='exterior', local=(1, 2, 3), facing=90, tilt=-5)
s.frame(data=png_bytes)
s.finish('passed', 'every door opened', clip=clip, stills=[still], gallery=index, media_root=shots)
```

Writes are best effort: a status or picture that cannot be written (a full disk, a missing folder) is said once on
stderr and the run goes on; `--strict` (or `strict=True`) makes it an error instead. A wrong argument (a session id with a
slash, a session that was never started, a picture that is not whole with `--strict`) is refused with exit 2.

`update` writes the step, the result and the place at once, one command per step:

```sh
$L update --live "$LIVE" --session run-42 --n 4 --text "open the north door" --result "door 1 opened" \
  --map seyda-neen --local "$XYZ" --facing "$YAW" --tilt "$PITCH"
```

An empty place option (a value the harness could not read) is passed over.

`start` writes over an earlier status of the same session. `step` on a stalled session sets it running again.
`tools/live_feed.py` is one file that needs nothing else for all of this: a harness that runs where there is no copy of
the repository can carry it alone (only the gallery hand-off of `finish` needs the repository's `tools/` beside it).

## Stalled

A running session whose status has not moved for `stall_after_s` seconds (`start --stall-after S`, 60 by default) is
shown as stalled: its tile turns amber and its age counts on. A harness that knows it is stuck says so itself with
`live_feed.py stalled --text "why"`; its next step sets it running again.

## The end of a run

`finish --state passed|failed` writes the end into the status first, so the page shows it at once. With `--gallery INDEX`
and `--media-root DIR`, the run's recording (`--clip`) and stills (`--still`, repeatable; files inside the media folder)
then go into the gallery as entries of the run: `run`, `macro`, `result` (`passed: ...` or `failed: ...`), the session id,
the place and the reasons, each file with its own time (see [Automated runs](GALLERY_INDEX.md#automated-runs)). The status
names the entries, and the tile links to `gallery.html?who=RUN`, which shows them. When the files cannot be added, the
status says why and `finish` exits 3; the end itself is still written.

A run can be finished twice: once where it ran, as soon as it ends (no gallery there), and once more where the gallery
is, with the final verdict and the files. The first end time stays; without `--text` the second takes the end line the
first one wrote.

## Looking at it without the page

```sh
python3 tools/live_feed.py list --live /path/to/live          # one line per session
python3 tools/live_feed.py list --live /path/to/live --json   # what the page reads
python3 tools/live_feed.py self-test
```

The server's read-only endpoints: `/live/config.json` (the folder shown, or the command that sets it),
`/live/sessions.json` (the listing: running and stalled sessions in the order they started, then the ended ones, newest
first) and `/live/frame/SESSION` (the newest whole picture). Nothing outside the live folder is served, and nothing can be
written through them.
