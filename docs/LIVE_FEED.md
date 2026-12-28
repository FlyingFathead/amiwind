# Live Feed: scripted test sessions as they run

_Last updated with AmiWind v0.0.77-dev6 (28 December 2026)._

<!-- contents start -->
## Contents

- [The parts](#the-parts)
- [Show a live folder in the Toolkit](#show-a-live-folder-in-the-toolkit)
- [Start a session with the Live Feed](#start-a-session-with-the-live-feed)
- [The live folder](#the-live-folder)
- [The status file](#the-status-file)
- [The picture](#the-picture)
- [Watching a session live](#watching-a-session-live)
- [Writing from a script](#writing-from-a-script)
- [Stalled](#stalled)
- [The end of a run](#the-end-of-a-run)
- [Late writers](#late-writers)
- [Looking at it without the page](#looking-at-it-without-the-page)

<!-- contents end -->

The [AmiWind Toolkit](AMIWIND_TOOLKIT.md#live-feed)'s Live Feed page shows every scripted test session that is running
now, one tile each: the newest picture of its screen, the macro or script it plays, the step it is at, its last result,
where it is in the game, its state (running, stalled, passed, failed) and how long ago it last moved. A run that ends links
to its recording and result in your [gallery](GALLERY_INDEX.md). A running session can also be watched as a video with
its sound, made only while someone watches ([Watching a session live](#watching-a-session-live)).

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
| `tools/live_feed.py` | The writer (a command line and a Python class), the reader the server uses, the settings command, the live video's encoder (`video`) and its relay (`relay`). |
| `tools/toolkit_serve.py --live DIR` | The Toolkit server: lists the sessions and serves their pictures, read only, and passes a watched session's live video from the relay to the players, in memory. |
| `amiwind-toolkit/live.html` | The page: asks the server every 3 seconds and updates the tiles in place; the player for the live video. |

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
  `logs/live-errors.txt` and never fails the run. The session's stall report and its end name its run, by the run id
  and start time its start printed ([Late writers](#late-writers)); a session whose start was not written (its folder
  could not be made or locked) sends nothing more to the live folder and says so once there. The gallery hand-off at
  the end (`finish --gallery`) is not part of the session; it is called where the gallery is, and names the run too.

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
| `start_id` | The start's own id, 16 hexadecimal digits drawn at random by each start: with `run` and `started`, the run's identity, which a stall report or an end from another writer names. |
| `stall_after_s` | Seconds without an update after which the page shows a running session as stalled (60 by default; a finite number above 0, else the start is refused). |
| `seq` | Counts the writes of this file. |
| `gallery` | Written at the end: `{"run": run id, "ids": [entry ids]}`, or `{"run": ..., "error": why they are not in the gallery}`. |
| `video` | Written by the start, optional: how the session can be watched live (`display`, `size`, `audio`, `home`, `runtime`, `container`, `tool`, `live`), or `{"off": why}` ([Watching a session live](#watching-a-session-live)). |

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

## Watching a session live

The stills are the overview: every tile, every session. To look at one session closely, open its player: a video of its
screen with its sound, which can be made full screen. Nothing is encoded until a player is open, and nothing of the video
is ever written to disk; the stills go on as before.

**Watching.** A running session that can be watched is marked **live** on its tile (with how many players are open).
Click its picture: the player shows the newest still until the video starts (about a second), then the video.

- **Sound on**: browsers start a video without sound; this button turns it on (and off again).
- **Full screen**: the picture full screen with the step, the last result and the three newest events over it. The
  video's own full-screen control shows the video alone.
- **Back to live**: shown when the player has fallen more than 3 seconds behind what the session shows now (paused, or a
  slow moment); it starts the video again from the newest picture.
- When the video cannot start or stops, the player goes back to the newest still and says why; when the session ends,
  the video ends with it.
- Closing the player (Close, Esc, a click beside the picture) closes the connection; when nobody has watched the session
  for 8 seconds, its encoder stops.

`live.html?session=ID` shows one session's player alone, filling the page; the [Playtest page](PLAYTEST_PAGE.md) shows
its run in it.

**What it takes from the session.** The session records how its screen and sound can be captured when it starts:

```sh
python3 tools/live_feed.py start --live "$LIVE" --session run-42 --macro open-every-door \
  --video --video-size 1024x768 --video-audio aw.monitor
```

`--video` reads the session's X display (`DISPLAY`), its sound server's place (`HOME`, `XDG_RUNTIME_DIR`) and where it
runs (`LIVE_CONTAINER`, else the host name; in a container that is the container's id) from the environment, and
records them with the writer's own path (`tools/live_feed.py` as the session has it) and the live folder's path in the
status's `video`. A warp run
(`WARP=1`) records no video: its picture and sound are not the game's pace. `--video-off WHY` says a session cannot be
watched (a timing run); the player then shows the still and the reason. Without either, the session has no live video,
as before.

A scripted session (`tools/engine_smoke.py`'s live lines, with `LIVE_ID` set and the live folder mounted) records video
when it is started with `LIVE_VIDEO=1` in its environment, and `LIVE_CONTAINER` names its container for the relay. It is
picture only: a scripted session's sound goes to SDL's dummy driver, so there is no sound server to capture.

**The encoder.** `live_feed.py video --live DIR --session ID` captures the display and the sound with ffmpeg and writes
a live WebM to its standard output: VP8 video at 25 frames a second and 1 Mbit/s, a keyframe every second, the sound at
64 kbit/s, a cluster every quarter second. It runs at the lowest priority (`nice` 19) with two encoder threads, so the
emulator keeps the processor whenever they compete, and it stops when the session ends, when its standard input ends
(`--lease stdin`), when it is told to stop, or after `--for S` seconds. It refuses a session that has ended, was started
without video, or has its video off. `--test-pattern` encodes ffmpeg's test picture and a tone instead (a dry run without
a display).

**The relay.** The Toolkit server never starts a program; something that can reach the sessions does. `live_feed.py
relay` asks the server every second which sessions someone watches and, for each one nobody feeds yet, runs the encoder
where the session runs and sends its output to the server:

```sh
python3 tools/live_feed.py relay --server http://127.0.0.1:8090            # sessions in containers: docker exec -i
python3 tools/live_feed.py relay --server http://127.0.0.1:8090 --local    # sessions on this machine
```

In a container it runs `docker exec -i CONTAINER python3 TOOL video --live LIVE --session ID --lease stdin`, the
names taken from the session's status and checked (a container name, absolute paths, a session id), never a command the
server sends. A session container on `--network none` stays so: the video leaves it through `docker exec`. Another
harness can be its own relay; the protocol:

1. `GET /live/wanted.json` every second: `{"ok": true, "sessions": [{"session", "viewers", "feeding", "container",
   "tool", "live"}], "linger_s": 8}`. The server counts this as the relay being there (the player says when no relay has
   asked for a while).
2. For a session with `"feeding": false`: run the encoder where it runs and `POST /live/feed/SESSION` its output, with
   `Content-Type: video/webm` and `Transfer-Encoding: chunked` (or a `Content-Length`), to the server's own address. A
   request with an `Origin` or `Sec-Fetch-Site` header (a web page) is refused, as is a feed for a session that nobody
   watches, that has ended or that another relay feeds.
3. When nobody has watched the session for `linger_s` seconds, the server answers the POST (`{"ok": true, "ended":
   "nobody watches"}`) and stops reading. The relay then closes the encoder's standard input and output, and the encoder
   stops. A session that ends stops its encoder too.

**In the server.** `/live/video/SESSION` answers a player with the stream's header and then the stream from the newest
keyframe on, as it comes (`video/webm`, no length); a player that joins later starts at the newest keyframe, at most a
second back. The stream lives in memory only: per session the header and the stream since its last keyframe. A player more
than about 4 MB behind is cut off (its page offers to go back to live); at most 16 players and 8 streams at once. A
player waits up to 20 seconds for the stream to start, then gets a 503 saying so. `/live/sessions.json` gives each
watchable session's `video` (`on`, `audio`, `viewers`, `feeding`) and `video_relay` (`seen_s`, `there`).

**What it costs.** Measured with ffmpeg 6.1 on its test picture at 1024x768 with a tone, 30 seconds each, two encoder
threads:

| Format | Processor | Data | Delay to the server |
| --- | --- | --- | --- |
| VP8 1 Mbit/s with sound, 25 frames a second (the one used) | 0.19 of one core | 8.5 MB a minute | 0.29 s |
| VP8 800 kbit/s with sound, 15 frames a second | 0.13 of one core | 7.0 MB a minute | |
| H.264 1 Mbit/s + AAC as fragmented MP4, 25 frames a second | 0.16 of one core | 8.3 MB a minute | 1.0 s |

The delay is from the moment a frame reaches the encoder to the moment its cluster is whole on the pipe (median; 0.30 s
for nine in ten). The browser's own buffer comes on top. The capture of a real display adds a little processor time; the
data only crosses the machine's own loopback while someone watches. WebM is used because browsers play a live WebM in a
plain video element; fragmented MP4 would need Media Source code in the page and arrived a second later.

## Writing from a script

From a shell script, one command per update:

```sh
L="python3 tools/live_feed.py"
RUN=$($L start --live "$LIVE" --session run-42 --macro open-every-door --steps 12 --who my-test-runner \
  --version "$VERSION" --print-run)                  # "RUN STARTED START_ID": the run's id, start time and start id
RS=${RUN% *}
NAMED="--expect-run ${RS% *} --expect-started ${RS##* } --expect-start-id ${RUN##* }"
$L step   --live "$LIVE" --session run-42 --n 3 --text "walk to the north door"
$L result --live "$LIVE" --session run-42 --text "door 1 opened"
$L where  --live "$LIVE" --session run-42 --map seyda-neen --space exterior --local "1 2 3" --facing 90 --tilt -5
$L frame  --live "$LIVE" --session run-42 --file shots/step-3.png
$L finish --live "$LIVE" --session run-42 $NAMED --state passed --text "every door opened" \
  --clip "$SHOTS/run-42/run.mp4" --still "$SHOTS/run-42/end.png" --gallery "$GALLERY" --media-root "$SHOTS"
```

The stall report and the end name the run they are for ([Late writers](#late-writers)): each command is a writer of
its own, so `stalled` and `finish` take the run id, start time and start id that `start --print-run` printed (or the
status's `run`, `started` and `start_id`). When the start is not written, it prints nothing, and the script sends
nothing more.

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

The writer that started the run ends it. Another writer (the gallery's second finish, an end from outside) is told which
run it is for: `live_feed.LiveSession(live_folder, 'run-42', expect=(run_id, started, start_id))`, what `s.bound()`
gives. While the start of `s` was not written, or after a start of it that was refused, `s.bound()` is `None` and
names no run: a writer given it is bound to no run, and its end is refused as one by the session alone.

Writes are best effort: a status or picture that cannot be written (a full disk, a missing folder, a session folder
that cannot be locked) is said once on stderr and the run goes on; `--strict` (or `strict=True`) makes it an error
instead (exit 1). A wrong argument (a session id with a slash, a session that was never started, a picture that is not
whole with `--strict`, a stall report or an end that does not name its run, a stall time that is no finite number
above 0, a step number or step count that is no whole number a float holds) is refused with exit 2 before anything is
written. An end is never best
effort: `finish` exits 0 only when the end is written, 1 when it is not (NOT RECORDED: the session holds another run,
the run has ended otherwise, the folder cannot be locked or the write failed) and 3 when the end is written but its
files could not go into the gallery.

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
`live_feed.py stalled --text "why" --expect-run RUN --expect-started T --expect-start-id ID`, naming the run it
started; its next step sets
it running again. A stall report by the session id alone is refused (exit 2) and changes nothing.

## The end of a run

`finish --state passed|failed` writes the end into the status first, so the page shows it at once. With `--gallery INDEX`
and `--media-root DIR`, the run's recording (`--clip`) and stills (`--still`, repeatable; files inside the media folder)
then go into the gallery as entries of the run: `run`, `macro`, `result` (`passed: ...` or `failed: ...`), the session id,
the place and the reasons, each file with its own time (see [Automated runs](GALLERY_INDEX.md#automated-runs)). The status
names the entries, and the tile links to `gallery.html?who=RUN`, which shows them. When the files cannot be added, the
status says why and `finish` exits 3; the end itself is still written.

A run can be finished twice: once where it ran, as soon as it ends (no gallery there), and once more where the gallery
is, with the files. The first end time stays; without `--text` the second takes the end line the first one wrote. The
second finish names the run like any end from a writer that did not start it (`--expect-run`, `--expect-started`,
`--expect-start-id`), and
has the same end as the first: an end other than the one the run recorded is refused (exit 1) and the status stays as
it is.

## Late writers

A session's status can have more than one writer: its harness, the gallery's second finish, and a coordinator that ends
a run whose harness can no longer end it (a stopped container). Every change reads the latest status first and writes
from it, under a lock on the session folder (an exclusive `flock`, so no file is added beside the status), so no writer
undoes another's change.

Every writer of the status takes that lock, or writes nothing: a lock keeps writers apart only when they all take it.
Where the session folder cannot be locked (a system without `flock`, such as Windows, or a `flock` the system refuses on
that folder), a start, step, result, place, stall report or end writes nothing there, says why on standard error like a
failed write, and the run goes on (`--strict`: exit 1; `finish`: not recorded, exit 1). A start of the next run that
comes while an end of the run before it holds the lock waits for it.

- After a run has ended (passed or failed), a late step, result, place or stall report is refused and the status stays
  as it is: an ended run is never shown running or stalled again.
- A writer is bound to the run it names (`--expect-run`, `--expect-started` and `--expect-start-id`;
  `expect=(RUN, STARTED, START_ID)` from Python), else to the run its own start wrote, else to the run it first read, and
  stays bound to it whatever it reads later. Once the session was started again (a reused slot), that writer's late
  calls, its finish included, are refused, so they never change the new run. A new start never shares its start time
  with the run before it.
- Every start draws a start id of its own (`start_id`, 64 random bits), part of the run's identity with its run id and
  start time. Where the slot's status went away (removed, or lost) and the next start comes in the same millisecond with
  the same run id, there is no start time to follow, and the new run has the run id and start time of the one before
  it; its start id still tells it apart, so an end or stall report that names the earlier run, from a token given out
  before the status went away, is refused.
- A start binds its writer only once it is written. A start that is not written (no lock, a failed write), or that is
  refused (no macro, a stall time that is no finite number above 0), binds it to no
  run, also when an earlier start of the same writer was written: `bound()` is empty, and that writer reads and writes
  no status (its video lookup included) until a start of it is written, so it never writes to the run the session
  holds, nor names it for another writer. A start that finds a status file it cannot read (a failed read, or a file
  that is no status of the session, a start time that is no number a float holds among them) is refused and writes
  nothing: the run there could not be told apart from the new one. So is a start whose start time, as it is written,
  cannot come after the start time of the run there.
- **A stall report and an end name their run.** They come from the writer that started the run, or from one that names
  it by its run id, start time and start id, as `start --print-run` printed them (or the status's `run`, `started` and
  `start_id`). By the
  session id alone they are refused (exit 2) and change nothing, whichever run the session holds: by the session alone,
  a late end of one run cannot be told apart from an end of the run started in the slot since. A named end of a run the
  session no longer holds is not recorded (exit 1), and the run that holds it now keeps its tile as it was.
- A second finish of the same run with the same end (the gallery's, above) is still taken, and the first end time
  stays; an end other than the one the run recorded is refused.
- A writer bound to a run that cannot read the status (the read fails, or the file is gone or is no status) refuses its
  change and leaves the status as it is: what it read before may be stale, so it is never written back.

A refused late write is said on standard error like a write that fails, and the harness goes on (exit 0; with
`--strict`, exit 2; a `finish` that is not recorded exits 1). A step, result, place or picture names only its session:
one command-line call is one writer, bound to the run the session holds when the call starts, so a step or a picture
from an older run's harness that arrives after the slot was started again is not told apart from the new run's own,
and such a late step also sets a stalled run running again. These progress writes are not bound to a run, so the feed
does not keep overlapping harnesses in one slot apart: give each harness a session id of its own. An
end from outside is taken only when it names the run; nothing here ends a run whose tile nobody can name, and such a
tile stays as it is (shown stalled once its status stops moving) until the session is started again.

## Looking at it without the page

```sh
python3 tools/live_feed.py list --live /path/to/live          # one line per session
python3 tools/live_feed.py list --live /path/to/live --json   # what the page reads
python3 tools/live_feed.py self-test
```

The server's read-only endpoints: `/live/config.json` (the folder shown, or the command that sets it),
`/live/sessions.json` (the listing: running and stalled sessions in the order they started, then the ended ones, newest
first), `/live/frame/SESSION` (the newest whole picture), `/live/video/SESSION` (the live video) and `/live/wanted.json`
(for the relay). Nothing outside the live folder is served, and nothing is written through them; the relay's `POST
/live/feed/SESSION` is kept in memory only.
