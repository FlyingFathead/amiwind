# Playtest page: start an automated playtest and follow it

_Last updated with AmiWind v0.0.75 (21 December 2026)._

<!-- contents start -->
## Contents

- [Using the page](#using-the-page)
- [The shared folder](#the-shared-folder)
- [What a starter does](#what-a-starter-does)
- [What the server takes from a page](#what-the-server-takes-from-a-page)
- [Later](#later)

<!-- contents end -->

The [AmiWind Toolkit](AMIWIND_TOOLKIT.md#playtest)'s Playtest page starts one automated playtest at a time and shows it
while it plays: the picture with its sound, the script that is running by name, its current step, and the game's own log
line by line. The result, the log and the recording stay linked on the page afterwards.

The Toolkit server starts no program. It hands what the page asks for to a **starter**: a small program of your own, on
the machine that can run the emulator. The two share one folder. This version of the repository has the page and the
server's part; a ready-made starter for your own build is not in it yet ([Later](#later)). Without a starter the page
says so and starts nothing.

## Using the page

```sh
python3 tools/toolkit_serve.py --playtest DIR --live LIVE --port 8031
```

`DIR` is the folder shared with the starter, `LIVE` the [live folder](LIVE_FEED.md#the-live-folder) its sessions write
into (the picture and sound come from there). Open the **Playtest** tab of the main page, or
`amiwind-toolkit/playtest.html`.

1. **Run on**, when the starter knows more than one machine: this computer, or another one it can reach. What the page
   shows depends on the machine: the live video, its newest still, or the game log only. A recording is offered only
   where there is video.
2. **Build** and **What to play**, from the starter's own lists. Every entry says its lane: **honest** plays only as a
   player can, **assisted** uses debug help on the way (a given item, a jump to a place).
3. **Record it**: the recording is linked when the run has ended.
4. **Pace**:

| Pace | What it does |
| --- | --- |
| Fast | The scripts' own speed, as an automated test plays them. |
| Human view (chosen at first) | `dbg watchpace on`: turns and aims at a player's rate and waits while a text can be read; and a pause of 3 seconds before each choice (`dbg menudelay 3000`). |
| Human view, with a pause of your own | The same with the pause set on a slider, 0 to 10 seconds. |

In both human views the time to read a text comes on top of the pause, by the length of the text ([A watchable
pace](FS-UAE-DEVELOPMENT.md#a-watchable-pace)).

One playtest runs at a time. While one waits or runs the form is closed, the page names the run, and the server refuses a
second start. **Stop** asks once and ends only the run shown.

While it runs, the picture is the Live Feed's own player ([Watching a session live](LIVE_FEED.md#watching-a-session-live)).
**Follow** keeps the newest log line in view; it lets go when you scroll up and holds again when you are back at the
bottom. The page keeps the last 5,000 lines; **Whole log** opens the file.

## The shared folder

```text
DIR/
  choices.json      the starter's: what can be played
  state.json        the starter's: its beat and what it is doing
  request.json      the server's: one playtest asked for
  stop.json         the server's: the run to stop
  runs/
    pt-20261221-101500-3fa2/
      request.json  what was asked for (moved here by the starter)
      state.json    the run's state; its last write is the result
      game.log      the game's log, UTF-8, only ever added to
      recording.mp4 when one was asked for (or recording.webm, recording.mkv)
```

- Every `.json` file is a UTF-8 JSON object with `format` and `schema` (1), written under a temporary name beside it and
  renamed into place. A rename refused because a reader holds the file is tried again.
- An id (a build, a play, a run) is letters, digits and `.` `_` `-`, up to 81 characters, a letter or digit first. It is
  only a name: the starter keeps its own table of what an id stands for, and checks the ids of a request against it.
- No file carries a path, and none says how a machine is reached: no address, user name or key in `choices.json`,
  `state.json`, `why` or the log. How to reach a machine stays with the starter, outside this repository; when a
  connection fails, its `why` says so in its own words, without the connecting program's message.
- The server serves `game.log` and the recording of a run by these fixed names, never through a
  link, and nothing else of the folder.
- Times are seconds since 1970 (UTC). Nothing is removed by the server; old runs are yours to clear.

`tools/playtest_folder.py` holds the format and the server's checks.

### choices.json

Format `amiwind-playtest-choices`, written when the lists change.

| Field | What it holds |
| --- | --- |
| `builds` | `[{"id", "label"}]`; the first is chosen at first. |
| `plays` | `[{"id", "label", "group", "lane", "minutes", "script", "about"}]`: `lane` is `honest` or `assisted`; `minutes` about how long at the fast pace, or null; `script` the script's name as shown; `about` one line, optional. |

| `machines` | `[{"id", "label", "picture"}]`; the first is chosen at first. `picture` is `video` (the live video), `stills` (the newest still of the run's live session) or `none` (the log only). Left out or empty: one entry, `local`, "This computer", `video`. |

A row without an id of its own, a label, a lane or a picture is left out, and the page says so. So is a machine's row with
any other field, or with an address, a `user@` or a path in its id or label; the page names the row and the field, never
what it says. When every machine's row is wrong nothing can be started: a run meant for another machine never starts on
this one.

### state.json

Format `amiwind-playtest-state`, written every 2 seconds or so, also when nothing runs. A `beat` older than 15 seconds
means that no starter is there: the page says so and a start is refused.

| Field | What it holds |
| --- | --- |
| `beat` | The time of this write. |
| `state` | `idle`, `waiting` (for a free emulator), `starting`, `running`, `finished`, `stopped` or `failed`. |
| `run` | The run's id, or null. After a run it may stay with its result until the next one. |
| `machine` | The id of the machine the run is on. |
| `session` | The [live session](LIVE_FEED.md#the-status-file) of the run, once there is one. |
| `script` | `{"n", "of", "text"}`: the script that is running, by name, and which of how many when a play has several. |
| `macro` | The macro the script is in, when it is known. |
| `step` | `{"n", "of", "text"}`: the current step. |
| `why` | In words: what it waits for, or how the run ended. |
| `started`, `ended` | When the run started and ended, or null. |

With `session` set, `script` and `step` may stay null: the server takes them, and the last result, from the session's
live status.

### request.json

Format `amiwind-playtest-request`, written by the server for one start.

| Field | What it holds |
| --- | --- |
| `id` | The run's id, made by the server: `pt-`, the UTC date and time, four hexadecimal digits. |
| `at`, `good_for_s` | When it was asked for, and for how many seconds it holds (600). |
| `machine`, `build`, `play` | Ids out of `choices.json`. |
| `record` | `true` or `false`; `true` only for a machine with `video`. |
| `pace` | `{"mode": "fast" or "human", "choice_pause_ms": 0 to 10000}`; 0 with `fast`. |
| `shown` | The labels, the machine's `picture`, the script's name and the lane as they were then, for the list of earlier runs. |

### stop.json

Format `amiwind-playtest-stop`: `{"run": the run's id, "at": time}`. It counts only for the run the starter has, or for
the request it has not taken yet.

## What a starter does

1. Write `choices.json`, and `state.json` with `idle` every 2 seconds.
2. When `request.json` is there: make `runs/ID/`, write `state.json` with `waiting` and the run's id (in the folder and in
   `runs/ID/`), and only then move `request.json` into `runs/ID/`. In this order the server sees a request or a busy
   starter at every moment, so a second start never slips in between.
3. A request older than `good_for_s` (the starter was not running) is not started: the run ends as `failed`, with the
   reason in `why`.
4. Start the session on the machine, with the build and the script the ids stand for: `--live`, `--live-video`, and for the human pace
   `--watch --watch-menudelay` with the pause ([Start a session with the Live
   Feed](LIVE_FEED.md#start-a-session-with-the-live-feed)). Write the same state to both `state.json` files as it goes on.
5. Add the game's log to `runs/ID/game.log` as it grows. The live folder holds the session's newest picture and its last
   12 update lines, not the log; a session of `tools/engine_smoke.py` writes the game's console to `awctl/console.log` in
   its `--out` folder while it runs (Latin-1: write it on as UTF-8).
6. When `stop.json` names the run, end that session only, and move `stop.json` into `runs/ID/`.
7. At the end put the recording in place first, then write `finished`, `stopped` or `failed` with `ended` and `why`.

## What the server takes from a page

Two requests, `POST /playtest/start` and `POST /playtest/stop`, behind the same guard as the [Faces](AMIWIND_TOOLKIT.md#faces)
page's saves: only as JSON, only addressed to the server by its own address, only from a page of the server itself, at
most 4 KiB. A start is `{"machine", "build", "play", "record", "pace"}` and nothing else; the three ids must be in
`choices.json`, the pause a whole number from 0 to 10000. A stop is `{"run"}`, the run that is waiting or running. Anything else is refused
with the reason and writes nothing: 400 for a wrong choice or number, 403, 413 or 415 from the guard, 409 while a run is
waiting or running (or, for a stop, when that run is not), 503 when no starter is there.

Read only (GET): `/playtest/config.json`, `/playtest/status.json` (what the page asks for every second or two),
`/playtest/choices.json`, `/playtest/runs.json` (the earlier runs, newest first), `/playtest/log/RUN?from=N` (whole lines
of the log from byte N), `/playtest/run/RUN/game.log` and `/playtest/run/RUN/recording`.

`tests/test_toolkit_playtest.py` checks the refusals, a run through every state with a made-up starter, and the page.

## Later

Not in this version:

- a reading speed in words a minute, and a pause of its own for dialogue choices, up to 15 seconds (both in the game);
- the steps of the main quest as plays, one after the other;
- a starter in this repository for your own build;
- a settings file for each machine, this computer or a remote one, with a checker, kept outside the repository; and the
  page's choices saved under a name and loaded again;
- the macro a script is in, by name, once the game says it.
