# Playtest page: start an automated playtest and follow it

_Last updated with AmiWind v0.0.77-dev1 (26 December 2026)._

<!-- contents start -->
## Contents

- [Using the page](#using-the-page)
- [End to end](#end-to-end)
- [The shared folder](#the-shared-folder)
- [A failed run](#a-failed-run)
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
   player can, **assisted** uses debug help on the way (a given item, a jump to a place). The **Type** row directly
   under **What to play** shows the list of one lane, **Honest** or **Assisted**, or **All** of them, each with its
   count. All is chosen at first, and the browser keeps your choice. At the top of each type are the [end-to-end
   runs](#end-to-end): a whole quest line in one session.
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

When a run has failed, the run's box shows **What failed** ([A failed run](#a-failed-run)): the work item, what failed
and where, the clips of the first stall and of the final failure, links to the console log, the notice and the route on
the Toolkit's map page (**Inspect route**), and a **Retry from** button for each saved part a retry can start from.

## End to end

An end-to-end run plays a whole quest line in one session. It starts each rung in the quest's order with the console's
`dbgscript run NAME` once the rung before it has ended, so each rung plays on from the game the one before it left. This
is how `dbg scripts chain` plays the main quest in the game ([The whole main quest in one
session](FS-UAE-DEVELOPMENT.md#the-whole-main-quest-in-one-session)). The run fails at the first part that does not
complete. `tools/playtest_chains.py` makes the rows from the tree the build was made from.

Each quest has two such runs:

| Run | What it plays |
| --- | --- |
| Honest | Only honest parts: an entry whose kind is full gameplay or recorded and that declares no shortcut, the same rule as the lanes of the list. It stops at the first rung that has none and says so: "honest as far as rung N; rung N+1 has no honest segment yet". |
| Assisted | Any part: the main quest as the game's own chain plays it (a rung's entry, or its first played variant, then its bridge). |

The order of the rungs:

| Quest | Its rungs |
| --- | --- |
| Main quest | `tests/macros/main-chain.json`, from rung 0 to the last. |
| Tribunal | The quest ladder's Tribunal chart (`tools/quest_ladder.py`), row by row: each row's rungs, then its played levelling block. Its first rung starts from a save the main quest keeps, so the run first plays the main quest's rungs up to that save, in the same lane. It stops at the first row with no rung. |
| Bloodmoon | No rung order in the quest ladder yet: both runs say so and cannot be started. |

Each run's line says:

- how far it goes;
- how far its parts got at their last tries in the tries ledger (`tests/macros/tries.json`), with the build of the first
  that did not pass;
- its length, when every part has a passing try.

A run with nothing to play yet is listed as "nothing to play yet", Start stays off, and the server refuses it. A failed
end-to-end run has no **Retry from** a saved part yet.

```sh
python3 tools/playtest_chains.py list                    # the six runs: how far each goes, its last tries
python3 tools/playtest_chains.py session main assisted   # the session script of one
```

On 26 December 2026 every main quest rung is waypoint-assisted. So the honest main quest and the honest Tribunal stop
before their first rung. The assisted main quest plays 85 parts for its 84 rungs. The assisted Tribunal goes as far as
Hunt the Dark Brotherhood (2 of 11).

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
      failure-notice.json     after a failure: what failed, where, the clips, the retries
      failure-notice.txt      the same as a short plain text, for a message
      failure-first-stall.mp4 the clip of the failing step's first stall
      failure-final.mp4       the clip of the final failure (one clip when the two are close)
      failure-map.png         the failed run on the map, when the map drawing made one
```

- Every `.json` file is a UTF-8 JSON object with `format` and `schema` (1), written under a temporary name beside it and
  renamed into place. A rename refused because a reader holds the file is tried again.
- An id (a build, a play, a run) is letters, digits and `.` `_` `-`, up to 81 characters, a letter or digit first. It is
  only a name: the starter keeps its own table of what an id stands for, and checks the ids of a request against it.
- No file carries a path, and none says how a machine is reached: no address, user name or key in `choices.json`,
  `state.json`, `why` or the log. How to reach a machine stays with the starter, outside this repository; when a
  connection fails, its `why` says so in its own words, without the connecting program's message.
- The server serves `game.log`, the recording and a failed run's files of a run by these fixed names, never through a
  link, and nothing else of the folder.
- Times are seconds since 1970 (UTC). Nothing is removed by the server; old runs are yours to clear.

`tools/playtest_folder.py` holds the format and the server's checks.

### choices.json

Format `amiwind-playtest-choices`, written when the lists change.

| Field | What it holds |
| --- | --- |
| `builds` | `[{"id", "label"}]`; the first is chosen at first. |
| `plays` | `[{"id", "label", "group", "lane", "minutes", "script", "about"}]`: `lane` is `honest` or `assisted`; `minutes` about how long at the fast pace, or null; `script` the script's name as shown; `about` one line, optional. An [end-to-end run](#end-to-end) also has `e2e`: `{"quest", "reach", "last", "parts", "playable"}`, how far it goes, its last tries, its number of parts, and whether it has anything to play. A row whose `playable` is not `true` is listed and never started. |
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
| `shown` | The labels, the machine's `picture`, the script's name and the lane as they were then, for the list of earlier runs; for a retry also `from`, the saved part's label. |
| `saves_in` | Only in a retry: `{"run", "part"}`, the ended run and the id of the saved part to start from. |

### stop.json

Format `amiwind-playtest-stop`: `{"run": the run's id, "at": time}`. It counts only for the run the starter has, or for
the request it has not taken yet.

## A failed run

A session that fails cuts its own clips and writes a notice ([Failure clips](FAILURE_CLIPS.md)); the starter puts them in
`runs/ID/` beside the log before it writes the end state. `failure-notice.json` has format `aw-failure-notice`, schema 1.
The page takes from it only plain words and numbers:

| Field | What the page shows |
| --- | --- |
| `item` | The work item the macro names (`#% register` or `#% todo`), else the macro's name. |
| `macro`, `leg`, `point`, `what` | The macro's title, the leg and waypoint (n of m) and what failed, in words. |
| `target`, `rise`, `tries` | The point it was walking to, its height over the point before it, and the tries. |
| `last` | The place, from the console's own last position line before the failure: map, Interior or Exterior, cell, local XYZ, facing and tilt. |
| `clips` | The clips that are there: what each covers (`first_stall`, `final`) and how long it is. |
| `map_still` | `failure-map.png` when there is one; else `map_still_why` says why not. |
| `retry` | `[{"id", "label"}]`: the saved parts a retry can start from, only those whose save is there. |

The server serves them as `/playtest/run/RUN/failure-first-stall`, `failure-final`, `failure-map`, `failure-notice` and
`failure-text`. **Inspect route** opens `map.html?run=RUN` (the Map page's run layer).

A retry is `POST /playtest/retry` with `{"run", "part"}`: an ended run and a part its notice lists. The server writes a
request like a start, with the run's own machine, build, play, recording and pace (each checked against `choices.json`
again) and `saves_in`. The starter looks the part up in its own files: what to play and which saves it starts from.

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
7. At the end put the recording and a failed run's files in place first, then write `finished`, `stopped` or `failed`
   with `ended` and `why`.
8. A request with `saves_in`: start the part the earlier run's own retry list names, from its saves; when they are not
   there any more, end the run as `failed` and say why.

## What the server takes from a page

Three requests, `POST /playtest/start`, `POST /playtest/retry` and `POST /playtest/stop`, behind the same guard as the [Faces](AMIWIND_TOOLKIT.md#faces)
page's saves: only as JSON, only addressed to the server by its own address, only from a page of the server itself, at
most 4 KiB. A start is `{"machine", "build", "play", "record", "pace"}` and nothing else; the three ids must be in
`choices.json`, the pause a whole number from 0 to 10000. A retry is `{"run", "part"}` ([A failed run](#a-failed-run)).
A stop is `{"run"}`, the run that is waiting or running. Anything else is refused
with the reason and writes nothing: 400 for a wrong choice or number, 403, 413 or 415 from the guard, 404 for a retry of
a run or a part there is not, 409 while a run is waiting or running (or, for a stop, when that run is not; for a retry,
when its run has not ended), 503 when no starter is there.

Read only (GET): `/playtest/config.json`, `/playtest/status.json` (what the page asks for every second or two),
`/playtest/choices.json`, `/playtest/runs.json` (the earlier runs, newest first), `/playtest/log/RUN?from=N` (whole lines
of the log from byte N), `/playtest/run/RUN/game.log`, `/playtest/run/RUN/recording` and a failed run's files.

`tests/test_toolkit_playtest.py` checks the refusals, a run through every state with a made-up starter, a failed run's
notice and a retry, the end-to-end rows, and the page with its Type row. `tests/test_playtest_chains.py` checks the
end-to-end runs on made-up rungs and on the library itself.

## Later

Not in this version:

- a reading speed in words a minute, and a pause of its own for dialogue choices, up to 15 seconds (both in the game);
- a retry of an end-to-end run from a part it saved, and Bloodmoon's rung order;
- a starter in this repository for your own build;
- a settings file for each machine, this computer or a remote one, with a checker, kept outside the repository; and the
  page's choices saved under a name and loaded again;
- the macro a script is in, by name, once the game says it.
