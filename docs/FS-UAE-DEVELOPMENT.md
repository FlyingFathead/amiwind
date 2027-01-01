# FS-UAE development access

_Last updated with AmiWind v0.0.79-dev2 (1 January 2027)._

<!-- contents start -->
## Contents

- [Engine boot and map-load smoke](#engine-boot-and-map-load-smoke)
  - [Batches](#batches)
  - [Scripts](#scripts)
  - [The script browser](#the-script-browser)
  - [Shots and console logs](#shots-and-console-logs)
  - [Saves from the console](#saves-from-the-console)
  - [Printing the character and the inventory](#printing-the-character-and-the-inventory)
  - [Go to and use](#go-to-and-use)
  - [Routes that worked](#routes-that-worked)
  - [Waypoint files](#waypoint-files)
  - [The trail of a run](#the-trail-of-a-run)
  - [Talking by script](#talking-by-script)
  - [Persuading by script](#persuading-by-script)
  - [Training, spells and repairs by script](#training-spells-and-repairs-by-script)
  - [Travelling by script](#travelling-by-script)
  - [Buying by script](#buying-by-script)
  - [Selling by script](#selling-by-script)
  - [The player's gold and its transactions](#the-players-gold-and-its-transactions)
  - [Using, equipping and selecting by script](#using-equipping-and-selecting-by-script)
  - [Repairing by script](#repairing-by-script)
  - [Scripted input at a set pace](#scripted-input-at-a-set-pace)
  - [A watchable pace](#a-watchable-pace)
  - [Am I stuck?](#am-i-stuck)
  - [Landing check](#landing-check)
  - [What the use key would take](#what-the-use-key-would-take)
  - [Character creation by script](#character-creation-by-script)
  - [The menus by script](#the-menus-by-script)
  - [The macro library](#the-macro-library)
- [Which interface does what?](#which-interface-does-what)
- [Start with an isolated development configuration](#start-with-an-isolated-development-configuration)
- [Inspect guest state before automating mutations](#inspect-guest-state-before-automating-mutations)
- [Catching a bad write: next diagnostic acceptance](#catching-a-bad-write-next-diagnostic-acceptance)
- [Symbols and loaded segments](#symbols-and-loaded-segments)
- [A terminal route through the guest serial port](#a-terminal-route-through-the-guest-serial-port)
- [Repeated scenes, snapshots and frame capture](#repeated-scenes-snapshots-and-frame-capture)
- [Optional remote interfaces](#optional-remote-interfaces)
- [Proposed AmiWind development loop](#proposed-amiwind-development-loop)

<!-- contents end -->

For the persistent headless Linux setup, see [FS-UAE in Docker](history/superseded/FS-UAE-DOCKER.md).
A ROM-only Ubuntu 24.04 / FS-UAE 3.1.66 session produced fresh full/cropped
frames, a visibly booted Kickstart screen, prompt-synchronized PTY replies for
registers, memory map and disassembly, and one bounded guest-memory read. A
synthetic audio route also passed; that does not verify Amiga game audio. This
is emulator-level evidence. Later separate headless runs have booted the
AmiWind development package, reached gameplay, observed a restored building
and quit cleanly. Those scene checks do not add stepping/watchpoint or complete
game-audio acceptance to the original debugger probe.

FS-UAE can expose the emulated Amiga through its UAE console debugger and its
serial interface. These are useful starting points for inspecting state and
driving repeatable development sessions with fewer desktop interactions.

This guide records documentation and source findings checked on 5 October 2026.
The debugger command reference below is anchored to upstream **v3.1.66**, an
earlier AmiWind validation baseline; it does not claim that version is latest.
Upstream's current main branch describes an in-development FS-UAE 5, so treat
the versioned commands as a compatibility baseline rather than a universal API.
See the [current upstream README](https://github.com/FrodeSolheim/fs-uae/blob/main/od-fs/README.md).
The existing automated probe has been exercised against the equivalent Ubuntu
24.04 / FS-UAE 3.1.66 runtime stack. The clean Dockerfile recipe remains
unverified as a build. The PTY smoke verified `r`, `dm`, `d`, fresh display
captures and one bounded memory-read command. It did not exercise stepping,
breakpoints, a watchpoint hit, memory writes, game progress or game audio.
See [playtesting](FS-UAE-PLAYTESTING.md) for the complete machine/disk setup.

## Engine boot and map-load smoke

`tools/engine_smoke.py` checks one engine binary in a finished image, in FS-UAE with the accelerated (JIT) preset:
the engine goes into a fresh copy of the image's boot disk (the image itself is not touched, the world disk is
mounted read-only), the game boots to the console, loads a map with the music playing and runs for 10 s, the music
must keep reading, `dbg music off` must stop the reads while the game goes on, a second map loads (`dbg tp` into
Balmora), and `dbg music on` must start the reads again. If the emulator exits, the game clock stops or a step is
missing, the smoke fails (exit 1). The emulator side is the shell script `PROBE` in the same tool.

Every map load, the first map of a scripted session included, waits until the map is in play: the game's state file
shows the client's world (`signon 4` and its world leaves) and the game screen, not a menu. Since v0.0.76 that wait
follows the load instead of ending a fixed 30 s after the server has the map:

- it goes on while the load moves: the state file's `signon` or `world_leafs` changes, or its `ticks` while the
  client's load is not finished (inside a load's long frame the engine's heartbeat moves the ticks; once the world is
  in, the ticks are only the game's frames, so a map loaded under a menu still stops at 30 s);
- it stops when nothing of the load has moved for 30 s, as the fixed window stopped a load that stood still, and at
  150 s in any case, the smoke's own load limit (the server's map is given 150 s too). With `--prof interp` both are
  three times as long, as the smoke's other waits are;
- a wait that went past 30 s is logged with how long it took and what moved, and the stop's line says whether the
  load stood still or the wait reached its limit;
- the stop is examined like any other. When the state read after the examination has the map in play, the load ended
  just as the wait ran out: an `in play at the examination` line says so and the run goes on. An emulator disk stall
  is never passed this way.

Before, a client signon of 37 s (one session of four run side by side, 33 s of it a single frame of disk reads) failed
as not in play although the stop's own reading was in play
([SMOKE-INPLAY-WINDOW-SLOW-SIGNON-76](BUGS.md)).

On that plain route (the first map Seyda Neen, the gate's and the delivery's smoke) the creatures of Seyda Neen must
be alive once its first load has joined them. The count (`chim actors creatures`, with `chim actors table` and
`dbg sweep actors` logged beside it) is asked again every 5 s for up to 60 s, since an arrival's actors join a few at a
time. Then the smoke plays as a released test character, so that the game may save (`dbg aw hors 0`: the opening is
over for it). Then:

- every map change of the route must write the game's autosave (a `Saved Autosave` line) within 30 s of the map
  being in play;
- the creatures must be alive in Seyda Neen again after the preset's reload of it: since v0.0.67-dev2 the engine joins
  a map spawned again under its own name, so that count fails the smoke as the others do
  ([ACTOR-TABLE-SAME-MAP-RELOAD-67](BUGS.md), before the fix counted as a known gap);
- the wild stops (since v0.0.71): `dbg tp` to the Bitter Coast (cell -4,-9) and to the Ascadian Isles (cell -2,-6),
  each of which must load an open-world region map, not a town's. At each, and again after a walk of one cell north
  from the first, at least one creature must be alive within one cell of the player, have reached the client in the
  last frame message and be in its draw list (`dbg creatures near`, which prints those counts and the nearest
  creature). The single stop before lay inside the Seyda Neen town map and counted every creature of that whole map,
  so a build with no creature near the player in the wild passed ([SMOKE-WILD-STOP-IN-TOWN-71](BUGS.md));
- a wild stop counts its creatures first and then waits for its autosave. Creatures there may attack on sight, and
  the game holds the autosave while a fight is on. So where no autosave comes, the smoke reads `dbg save status`. A
  fight is calmed (`notarget` on, so the creatures do not start it again at once, then `aw_combat_cmd calm`) and the
  autosave is waited for again, with `notarget` off once it is written. Any other hold fails the smoke as before
  ([SMOKE-WILD-STOP-FIGHT-HOLDS-AUTOSAVE-71](BUGS.md));
- each stop takes a `dbg netstat` reading;
- at the end `dbg save status` must say that nothing holds the autosave back (a fight the last stop's creatures
  started is calmed first, as at the stops).

A scripted session, a one-area image or another route leaves these steps out.

Anywhere in a run's console, the engine's known failure lines fail a run that would pass: an entity update that
overflowed the message (`packet overflow`, `Message overflow`, `SZ_GetSpace`), a frame update dropped or unreadable (`Frame update
dropped`, `Illegible server message`) and any `Host_Error`. So does a `dbg netstat` reading whose fullest frame since
the map started was larger than the game's receive buffer, or that counts a frame message not sent (read from the
engine's own lines since v0.0.71; before, the smoke looked for lines the engine had stopped printing in v0.0.67-dev3,
[SMOKE-NETSTAT-READING-NEVER-READ-71](BUGS.md)).
`--allow-engine-errors` only counts them, for a run that shows one on purpose.

`--script FILE` replaces the music and second-load steps with a scripted session after the first map, for evidence
shots and replays. It takes one step per line:

- `cmd TEXT`: a console command.
- `key NAME`: a key press.
- `wait S`: S seconds of game time; the game clock must keep moving.
- `shot NAME`: a screenshot, saved as `shots/NAME.png`.
- `state KEY`: logs that value of the game's state file.
- `examine NAME`: logs the stall examination of the running game (the processor samples, what every task and
  file-system handler waits on, the game's pending file request, the load trace ring) without failing the run: a
  baseline that a later stop's line is read against.
- `until map NAME SECS`, `until screen NAME SECS`, `until server NAME SECS`: wait until that value of the game's state
  holds NAME, at most SECS seconds.
- `until loaded SECS`: after a map change, wait until the map is in play (its world loaded, the game or a message box
  on the screen) and has settled: the game's clock has moved 2 seconds since, and the last frame took under 100 ms. A
  map that does not get there in SECS seconds is examined like any other stop.
- `until journal QUEST N SECS`: wait until the quest's journal index is N or more (the game is asked about once a
  second).
- `batch ID [onerror stop|continue] [timeout S] [hang S] [expect K=STATE ...]`, then the steps one a line, then
  `end`: one batch of steps that the game runs itself on its own frames ([Batches](#batches) below).
- `rtt folder|batch N TAG` and `bulk folder|batch N TAG`: the console channel's benchmark ([Batches](#batches)
  below).
- `awdbg NAME N`, then N lines: those lines, as they stand, become the script file `awdbg/NAME.awdbg` of the remote
  folder, where `dbgscript` looks first ([Scripts](#scripts) below).
- `script NAME [timeout S] [continue]`: runs that script file as the console does (`dbgscript run NAME`, with
  `--continue` for `continue`). A refusal, an end other than `done: completed`, or no end within S seconds (600) and a
  minute fails the run; the script's result file is kept as `logs/script-NAME.result` (a `/` written as `-`).
- `emu KEY=VALUE`: an extra line for the emulator's configuration, as `--emu-option` gives one (below), so that a
  session script asks for the emulator setting it needs itself. It is read before the emulator starts, checked in
  the emulator's start-up log, and refused for a key the smoke sets itself (warp among them, below).

Any other line is a comment. The run passes if the game survives the whole script. When the examination of a stop
fails, its error is kept in `logs/stall-errors.txt` and the emulator is resumed all the same. The `until` steps wait
only as long as the game needs: a fixed `wait` counts the host's seconds, which are too many on a quiet machine and too
few on a loaded one.

`--macro NAME` takes the session from the macro library instead of a file: the entry NAME of `tests/macros/`, as
`tools/macro_library.py session NAME` writes it ([The macro library](#the-macro-library) below). Its start map is the
first map unless `--map` is given.

### Batches

Since v0.0.73 the steps of a `batch` go to the game once, as one command file, and the game runs them itself, one
after the other on its own frames. Before, the probe sent each command alone and waited for the game to take it: on
the test sessions of 1 to 10 December 2026 the gap between two commands sent back to back was 1.63 s on average. A
step is a console line as typed, or one of two words of the game's own:

- `sleep S`: a timed wait of S seconds of the game's clock. Quake's `wait` keeps its meaning of one frame.
- `waitfor loaded`, `waitfor map NAME`, `waitfor screen NAME`, `waitfor line TEXT` and `waitfor clock HH:MM`, each
  with an optional `timeout S` at the end (60 s when none):
  - `loaded` holds once the map is in play (its world loaded, the game or a message box on the screen, no load and no
    saved game waiting) for a second and five frames.
  - `map NAME` is the same, on a map or scene whose name holds NAME.
  - `screen NAME` reads the same screen names as the state file. After a death, `death` names the death box while it
    asks (load the most recent save, the menu, or the fight again); the map is not in play then, so `loaded` waits for
    the load a choice starts ([the death box](DEBUG_SCREEN_REPORT.md#the-other-windows-targets)).
  - `line TEXT` finds TEXT in the console's lines printed while the step before it and this one ran, so the reply of
    the command just before it counts, however much that command printed after it (a map load prints dozens of lines
    after the reply of the command that started it). A line two steps back is not seen, except
    through steps that were true at once (a `waitfor` already true, an `assert`): several looks in a row all see the
    same reply, until the next command, `sleep` or real wait. TEXT is found within one line,
    also when the game printed that line in parts, never across two lines. Every line the console prints counts,
    whatever the console stream's level (`dbgscript --quiet` and `--silent` included). The lines are matched as they
    are printed, against the texts the batch's line conditions name; no copy of the console is kept.
  - `clock HH:MM` holds once the game's clock has reached that time.
  - The game's state, only what a player can see or learn in the game: `health OP N`, `magicka OP N` and `fatigue OP N`
    (the character's current bars; with `N%`, as in `health >= 100%`, in percent of the character's own maximum at that
    moment, 100 exactly when the bar is full), `bounty OP N`, `item ID OP N` (how many the player carries), `journal QUEST OP N`
    (the quest's stage), `skill NAME OP N` and `attribute NAME OP N` (the character's, by the stats window's name, its
    words as written, letter case, spaces, `-` and `_` not counted: `skill light armor >= 30`, `attribute strength > 50`),
    with OP one of `<`, `<=`, `=`, `!=`, `>=`, `>`; `dead ID` and `alive ID` (an actor by its
    record id), `hostile` (someone fights the player), `target NAME` (the actor under the crosshair, whose name
    holds NAME) and, since v0.0.75, `focus ID` or `focus ref N`: the use key would take that record's copy, or that one
    placement, now, in its own order, and nothing holds the key back (the same reading as `dbg focus`, [What the use
    key would take](#what-the-use-key-would-take)). An id with spaces is written in quotes. The step's line names the value it saw (`health 40 of 100`).
    A state the game cannot read at that moment (no character yet, no such actor) fails an `if`, `assert` or `until`
    step and names it; it is never taken as false. A `waitfor` keeps waiting on it until its time runs out.

A step is one command. `|` and `>>` are refused in a step (they are kept for a one-line form of a batch typed in the
game), and so is `;` outside quotes. In the command file, the first line is `awbatch begin ID steps N`, with the
optional settings `onerror stop|continue` (stop by default), `timeout S` (600), `hang S` (120) and `frame N` (1).
Then come the N steps (blank lines and lines starting with `//` are left out), then `awbatch end ID`. A batch holds up
to 64 steps of up to 255 characters, 4096 bytes in all. A larger or incomplete file is refused whole, and nothing of
it runs.

`frame N` (2 to 8) lets one frame run up to N command steps in a row: when a command step ends, the next one starts
at once if it is a command too. The run stops for that frame when the command left text of its own in the command
buffer, when the game is not in play on the game screen, or when the map or scene changed since the frame's first
step; the next step then starts in the next frame. A `sleep`, `waitfor`, `if`, `assert`, a repeat's next try and the
batch's end always start in the next frame. Each step keeps its own lines. With the default of 1, steps run one a
frame. The test session's `bulk ... batch` measurement sends its steps with `frame 8`
([the measurements](performance/CONSOLE-CHANNEL.md)).

Each step ends in one state:

- `completed`.
- `failed`: an unknown command, or a `Host_Error` while it ran. A command that runs and prints its own refusal
  completes; a `waitfor line` after it can check its reply.
- `timed-out`: a `waitfor` that did not hold within its time while frames went on, or the step running when the
  batch's own time ran out.
- `hang`: no frame for the hang limit, or a command whose end did not come within it while frames went on. Both count
  the game's own time, so a warp run does not trip it.
- `cancelled` (`dbg batch cancel`), or `not-run` (after the batch stopped).

A batch is `accepted` or `refused`. One batch runs at a time, and a batch whose name already ran is refused, so nothing
runs twice. A failed, timed-out or hung step stops the batch unless it was sent with `onerror continue`, and the batch
ends in the worst state of its steps.

The game writes a console line when it takes the batch, one per step with its state, time and detail, and
`batch ID done: STATE (counts) in T s`. The state file's `batch` line reads `ID STATE K N` (K of N steps ended). In the
remote folder, `exec-trace.txt` gets one line when a step starts and one when it ends, each written at once, so after
a crash it shows the last step that started and the last that ended. The game keeps the file open while the batch
runs (opened when it takes the batch, closed at its end) and writes each line unbuffered; opening and closing it for
every line made a 60-step batch about three times slower per frame. In a build with the screen report, each screen
change while a batch runs is one more line with the word `screen` in place of a state, under the step running then
(`0/N` between steps) and the report's one-line summary as its text; it is never a step's result:

```
awx1 ID K/N STATE t=SECONDS f=FRAME took=SECONDS | STEP | DETAIL | SOUNDS
```

K is the step (0 for the batch's own lines). `t` is the game's clock in seconds and `f` its frame count at that moment,
and `took` is the step's length. DETAIL is the reason, or what a `waitfor` saw (`-` when none). SOUNDS lists the
sounds the game started during the step, each once (`-` when none). The probe copies a batch's lines to
`logs/batch-ID.trace`. It fails the run when the batch is refused, a step ends in a state other than `completed` (or
the one an `expect K=STATE` names), a step ran twice, or the batch has no end within its timeout and a minute.

The trace follows the batch: it is written for a batch taken while `aw_remote` was on, to its end, even after one of
its steps switched `aw_remote` off. A batch run with the remote console off writes no file at all.

A fight in a batch: `dbg npcattack`, `dbg npcloot`, `dbg fightallhostiles` and `dbg autoheal` play it through the
player's own controls on the game's frames ([Automated fights](COMBAT.md#automated-fights-v0073)), and the command
step itself ends at once; a `waitfor line` on the result line holds the batch until the fight is over, and an `assert`
reads what it left. For example, a mudcrab near Seyda Neen, fought with a potion at half health and its body emptied:

```
awbatch begin crab1 steps 7 timeout 300
dbg tp id mudcrab
waitfor loaded
dbg autoheal 50
dbg npcattack mudcrab limit 120
waitfor line "dbg npcattack: OK" timeout 200
dbg autoheal off
assert dead mudcrab
awbatch end crab1
```

A run that fails prints `FAILED` and its reason in place of `OK`, so the `waitfor` times out and the batch stops on it,
with the reason in the console's lines and the trace. A body's search (`dbg npcloot`, and npcattack's after its kill)
that fails writes one more line before it, starting `dbg npcloot: NAME (reference N): `, with the place: the
player's map, local position and facing, the aim point on the body, its distance and the use key's reach, and what
stood in the way or held the use key's focus (by entity, reference and record id, the companion marked). That line is
the one to read when a body's `waitfor` timed out: it says whether the body was not reached, the use key's focus was on
someone else, or its window did not open ([The body's search](COMBAT.md#automated-fights-v0073)).

Every way of sending commands to the game is measured the same way, with two steps of the probe:

- `rtt folder|batch N TAG` sends N harmless commands one at a time, each once the game took the one before, and
  times each from the moment its file is in place to its acknowledgement. The host's clock is read in milliseconds
  and the acknowledgement looked for every 20 ms. For `folder` (a plain command file) the acknowledgement is the
  command's echo in `console.log`, which the game appends at its next poll; for `batch` (a one-step batch each) it is
  the step's end line in the trace, appended as the step ends.
- `bulk folder|batch N TAG` sends N commands in one submission and times it to the last acknowledgement: a plain file
  runs its lines in one frame, a batch runs one step a frame.

The times go to `logs/rtt-TAG.txt` and `logs/bulk-TAG.txt`. `tools/console_step_gaps.py channel` turns them into the
median, 90th percentile and worst round trip and the commands a second, and writes them for the performance database.
The game looks for the command file twice a second, so a single command waits a quarter of a second on average before
the game sees it, whatever the transport; a batch gains by running several commands from one look.

**Warp mode is never a measurement** (decided for the project, 17 November 2026). FS-UAE's warp mode runs the
emulated machine without frame pacing and without sound. Checks that read the game's state (the inventory, the
journal, who is alive) hold in a warp run; its times do not. Frame times, load times, durations, frame rates, audio and
music from a warp run say nothing about the game, so every performance check and benchmark runs without warp:

- No `--emu-option` and no `emu` line can switch warp on: `warp_mode` and FS-UAE's own warp keys (`uae_warp...`)
  are keys the smoke sets itself.
- A session runner asks for warp with the environment variable `WARP=1`. The probe then writes `warp_mode = 1` as the
  configuration's last line, so no other line can take it back.
- The run's result line then ends with `[warp run: no timing verdict]`, so a reader of the line sees it was a warp
  run.

Warp does not make the test sessions faster either: it shortens only the time the emulated machine is idle, and takes
host time from the processor wherever the game works (measured on 17 November 2026 with the opening journey:
[performance/EMULATOR-WARP.md](performance/EMULATOR-WARP.md)).

The console setting `aw_remote_log 0` keeps the remote console's copy of the console output off the remote folder
(the lines stay on the in-game console; the command and state files are written as before). It was made for
comparing test sessions with and without that append, once the candidate trigger of the load stall
([CHIM-SEYDA-BALMORA-LOAD-HANG-43](bugs/CHIM-SEYDA-BALMORA-LOAD-HANG-43.md)): `tests/sessions/load_repeat_hops.txt` against its twin
`tests/sessions/load_repeat_hops_nolog.txt`. The comparison of 15 and 16 November 2026 showed the stall with the
append off as well, so the append was not the trigger; the cause is below.

The console setting `aw_remote_period S` sets how often the remote console looks for the command file while it is on:
every S seconds, 0.5 by default (the period it always had). Each look also rewrites the state file (whose `poll_ms`
line names the period in effect) and appends the collected console lines. A test session may ask for a shorter period,
down to 0.05 (one frame at 20 frames a second), so a command or a batch is taken sooner: the round trip of one command
was that half second ([the test channel](performance/CONSOLE-CHANNEL.md#a-faster-look)). A value is kept in whole
milliseconds; below 0.05 or above 5 the nearest end is used, and 0, a negative number or a word give the default. A new
period counts from the last look at once. The heartbeat that rewrites the state file during long work inside one frame
(a load) keeps its half second. The setting is not saved. `tools/engine_smoke.py --remote-period S` puts it in the play
copy's start-up commands; a session script can set it with `cmd aw_remote_period S`. Every look is file calls on the
remote folder, the folder the test sessions' stops were traced to, so a shorter period is measured against those
sessions before a harness relies on it.

**The load stall of the test sessions and `deterministic = 1`.** The remote-console folder is a host folder that
FS-UAE mounts as a drive. In FS-UAE 3.1.66 such a drive is served by a host thread, and the completion of each file
request is announced to the emulated machine through one shared interrupt-request word that is written without
atomic operations: the host thread sets its bit with a plain read-modify-write, and the emulator thread clears another
device's bit in the same word with a plain read-modify-write on every change of the interrupt requests, whether or
not that device is configured. When the two overlap and the emulator thread's write lands last, the announcement is
lost: the request is finished and its results are in the packet, but the handler process is never told to reply, so
the game waits for ever. That is the stop the sessions saw about once in a hundred loads, and it needs the host
folder: a player's game has no such drive (the hard files complete on the emulator thread). The setting
`deterministic = 1` makes FS-UAE 3.1.66 start no host thread for host folders and complete their requests on the
emulator thread, so the word is never written from two threads at once; the stall examination also reports the
handler's word for the stuck command (`-1` = finished by the host side, the handler never told), which names a stop
of this kind directly. `tests/sessions/load_repeat_hops_det.txt` is `load_repeat_hops.txt` with the line
`emu deterministic=1`; N sessions of each on the same image, stops per load, show whether the stall is gone. The
setting also fixes the emulated machine's clock at a constant date and completes a host folder's slow file calls on
the emulator thread, so it is for test sessions that drive the game through the remote console, not for timing
measurements.

**A note for anyone who mounts a host folder as a drive in FS-UAE.** FS-UAE 3.1.66 and the newest stable release,
3.2.35, serve a host folder mounted as a drive on a second thread. When that thread finishes a request it sets its flag
in the shared interrupt word, and the emulator thread updates the same word for its own devices; neither update is
atomic, so when the two meet the completion can be lost, and a program waiting on that drive then waits for ever.
FS-UAE's development line has the fix (the interrupt status made atomic in 2016), but no release carries it yet. In
AmiWind's test sessions, which use such a folder for the remote console, it was seen about once in 100 area loads
([CHIM-SEYDA-BALMORA-LOAD-HANG-43](bugs/CHIM-SEYDA-BALMORA-LOAD-HANG-43.md)); the game itself runs from hard file
images, which are not affected. The way out: the FS-UAE option `deterministic = 1`, which serves host-folder requests on
the emulator thread (side effects: the Amiga clock starts at a fixed date and folder access makes short pauses, so it is
not for speed measurements), or no host-folder drives.

Every engine gate runs it on the engine it has just built. It would have stopped the v0.0.36-dev3 playtest, whose
engine corrupted memory on every music read and made the emulator exit a few seconds after a map load
([CHIM-DEV3-MAPLOAD-CRASH-36](bugs/CHIM-DEV3-MAPLOAD-CRASH-36.md)).

Two options separate the causes of the intermittent load stop
([CHIM-SEYDA-BALMORA-LOAD-HANG-43](bugs/CHIM-SEYDA-BALMORA-LOAD-HANG-43.md)). `--remote off` runs the smoke without
the remote-console folder, as in a player's game: the play copy's autoexec turns the debug HUD on and drives the
route itself (`map seyda`, then `dbg tp` into Balmora and back, a fixed number of frames apart), and the run is judged
by a screenshot every 10 s. The HUD clock and frame counter change every few seconds in play, so the same picture for
150 s is a stop; it is examined with the emulator's monitor like any other stop. `--emu-option KEY=VALUE` (for example
`deterministic=1`, which runs the emulated file systems in step with the emulated machine) adds a line to the
emulator's configuration; the run fails if the emulator's start-up log does not show that it took the option. Keys the
smoke sets itself (memory, disks, Kickstart, processor, JIT) are refused. `--alternate remote` or `--alternate emu`
with `--runs N` runs N rounds of the two variants in turn (remote console on, then off; or without, then with the
extra lines) and writes the counts of passes, stops and other failures to `counts.tsv`. All runs use 32 MB of Fast
RAM and the IDE port, as the plain smoke does.

### Scripts

Since v0.0.73 the steps of a batch can also be typed in the game or kept in a file, with the console command
`dbgscript` (also `dbg script`). It hands them to the same step executor as a batch: the same steps, states, console
lines and trace, never a second interpreter.

- `dbgscript STEP | STEP | ...` runs the steps of one line at once. `|` goes between them, never `;`, which ends a
  console command.
- `dbgscript` alone opens the script entry: each line typed in the console then becomes a step (shown with its number,
  or refused with the reason), `run` runs them and `cancel` drops them.
- `dbgscript loadfile NAME` (or `dbgscript run NAME`) runs the file NAME, with `.awdbg` added when the name has no dot:
  one step a line, blank lines and lines starting with `#` or `//` left out. `--quiet` and `--silent` set the console's
  level (`aw_consolestream` 1 or 0) while it runs, and `--continue` goes on after a step that did not complete.
  `--loaded` (since v0.0.76) puts one step before the file's: `waitfor loaded timeout 300`, so a script started in the
  same line of commands as a map change or a load waits for the game in play, as a harness session's `until loaded`
  does; the script browser starts its runs this way.
- `dbgscript status` and `dbgscript stop` (or `cancel`).
- `dbgscript list` names the script files at the top of both folders, each with its title (the `#% title:` row of its
  header, or else its name made readable), then counts the library's scripts the image ships; `dbgscript list WORDS`
  also lists every one of those whose title, name or rung number holds WORDS, as the list box's search finds them.
- `dbgscript menu [WORDS]` opens the script browser, as `dbg scriptmenu` (below).

**AmiWind Script Editor**

Open `dbgscript editor` for a blank document or `dbgscript editor load route` to edit an existing file.
The world waits while the editor is open. Music keeps its own state and closing the editor leaves any previous
pause in place. Loading and saving never run a step.

Type one command per numbered line. Move with the arrows. An Amiga keyboard has no Home, End or Page keys, so the
editor uses the Amiga editors' keys: **Shift-Left** and **Shift-Right** go to the start and end of the line,
**Shift-Up** and **Shift-Down** move a page, and **Ctrl-Up** and **Ctrl-Down** go to the start and end of the
document. Ctrl-A and Ctrl-E also go to the start and end of the line, as in the console. In the name field of Load
and Save As, Shift-Left and Shift-Right (or Ctrl-A and Ctrl-E) go to the ends of the name. Where a keyboard sends
them, Home, End, Page Up, Page Down, Ctrl-Home and Ctrl-End work as well. Tab and Shift-Tab move between the text
and the buttons. Enter presses the selected button. Ctrl-N starts a document, Ctrl-O loads, Ctrl-S saves and
Ctrl-Shift-S saves a copy. Escape (or F10) cancels a prompt or closes the editor. Confirm before discarding
changes. An asterisk marks a changed draft.

The **Help** key or **F1** (shown as `Help/F1` at the bottom right) lists all of these keys in the window. Any key
or a click closes the list and does nothing else; Shift, Ctrl and Alt alone keep it open. In FS-UAE without the
AmiWind preset, a PC keyboard's End key arrives as the Amiga Help key and opens the list, and its Home and Page Up
keys type `(` and `)`: use the Amiga keys above, or the AmiWind FS-UAE preset, which sends Home, End, Page Up and
Page Down as those keys.

Load, Save and Save As work on the game drive and any mounted AmigaDOS filesystem. Type a device or
volume name and a colon to browse it. Pick folders with the arrow keys and Enter or click a row.
Shift-Up and Shift-Down page through longer listings, as do Page Up and Page Down; on the first
page they go to its first row and on the last page to its last row. Shift, Ctrl or Alt pressed alone
keeps the highlighted row, so Enter opens that row rather than a name typed earlier. From the name
field, Page Down and Shift-Down still move into the list: to the first row of the next page, or to
the last row when there is no next page. Ctrl-Up and
Ctrl-Down move to the start and end of the filename without opening the selected row. F3 moves up one folder.
F2 switches from the game folder to DF0: or from a qualified path back to the game folder. F5 reads
the directory again after a floppy change. Wait for writes to finish before ejecting a floppy. Keep hard drives mounted.

| Name in Load or Save As | Location |
| --- | --- |
| `route` | `awdbg/route.awdbg` on the game drive |
| `DF0:route` or `DF1:route` | First or second floppy, at the root |
| `DH2:awdbg/route` | Existing awdbg folder on a mounted hard drive |
| `Work Disk:routes/route.txt` | Existing routes folder on the volume named Work Disk |

The editor adds `.awdbg` unless you supply `.awdbg` or `.txt`. Keep the final filename within 30 characters,
including its suffix. A whole path holds at most 127 characters: a key past that is refused with
"Name too long", and Load and Save As then do nothing until you edit the name or choose a row again.
Use Save As with a fresh name to copy a script to another drive. Save replaces the
loaded file only if the original bytes still match. A save works on the disk that was in the drive when it
began. If another disk is put in the drive during a save, the editor moves and removes nothing more on either
disk. The draft stays open and the save's files stay on the first disk: `aw-edit.old` (the previous file) and
`aw-edit.new` (the draft). The message line names the disk to put back (`Disk changed: put back NAME`).
Saving that script again is refused (`Put back NAME first`) until that disk is back in the drive. The next
Save or Load then finishes the interrupted save there. The previous file gets its name back and the draft
file is removed, each only when it is the very file the editor wrote or moved and still holds those bytes. If
the disk is changed just after the new file is in place, the save is complete. `aw-edit.old` stays on the first
disk until the next Save or Load there (`Saved; aw-edit.old kept on NAME`). It is removed then only when the
saved script is still the file the editor wrote, with the same bytes. If that script is missing or changed, or
`aw-edit.old` is not the file the editor moved, both are left as they are and the message line says
`Recover aw-edit.old on NAME`: it may be the only copy of the previous file. Save that script again only after
moving or renaming `aw-edit.old`. The same check runs at once after every Save that replaces a script, before
`aw-edit.old` is removed: the editor reads the saved script back from the disk the save began on, and it must
be the file the editor wrote, holding the whole text and nothing after it. If the script is missing or changed
there, `aw-edit.old` stays, the text stays unsaved (the `*` mark, and the question before Close, New or Load)
and the message line says `Recover aw-edit.old on NAME` instead of `Saved and validated`. Saving the script
again is refused until `aw-edit.old` is moved or renamed; then save the text with Save As under a new name.
A disk with the same name but another creation date counts as another disk.
A disk copied block by block has the same name and creation date, and its files look like the first disk's:
only their bytes tell them apart. A file on it whose bytes are not the save's is never moved or removed, and
the message line names the file to recover (`Recover aw-edit.new on NAME` or `Recover aw-edit.old on NAME`).
A copy whose files hold the very same bytes as well cannot be told from the first disk.
Any other interrupted save can leave `aw-edit.old` or `aw-edit.new` next to the file. Recover those files
before retrying.

For a bare name the editor checks the game folder first and warns when Run would choose a remote
copy. If the script is found only through the remote fallback, use Save As to save a separate copy.
To open a specific disk file directly, use `dbgscript editor load "Work Disk:routes/route.txt"`.
To execute it from a floppy use `dbgscript run DF0:route.awdbg`. A file can use `call DH1:awdbg/helper`
to call a macro on another drive. Quote paths containing spaces. Keep all source disks inserted while
a script runs. The executor reads the file again for each batch and resolves calls again as needed.

Save reads back the staged bytes and checks the script with the file loader, including blocks, macro expansion
and event handlers. A failure keeps the draft. The cursor goes to the reported line. A file may hold 64 KiB,
with up to 255 characters on a line. Split long debug commands across steps of at most 20 words each, including
the command. The editor checks script structure and debug word counts. Game state and command effects are
checked only at run time. Text saves use LF line endings.

For headless use, `dbgscript editor status` and `dbg screen` give the file, cursor, dirty bit, error line and
column, mode, focus and whether the key list is open (`help=1`). The window is `editor`. Targets are
`editor:text`, `editor:new`, `editor:load`, `editor:save`, `editor:save as`, `editor:close` and `editor:help`
(the hint, when it fits beside the line and column). Prompts report `editor:filename` when applicable,
`editor:accept` and `editor:cancel`. A discard prompt starts on Cancel. While the key list is open, the screen
reports its lines as `help` texts and no targets under it.
Load and Save As also report `editor:drive`, `editor:refresh`, `editor:parent` and visible `editor:entry N` rows.

**Taking logs out on floppy**

Close the recording with `dbg logtofile off`. For a segment named `trip`, use `dbg logtofile export trip`
for `DF0:trip.log`, `dbg logtofile export trip frames` for `DF0:trip-f.csv` or
`dbg logtofile export trip combat` for `DF0:trip-c.csv`. An optional last word gives a fresh output
stem, for example `dbg logtofile export trip log trip2`. Use at most 26 letters, digits, underscores or
hyphens for a log stem and 24 for a table. Leave room for the whole file. Export checks the copy byte for byte
before giving it the final name, refuses existing destinations and leaves the source in place. The copy
stays with the disk it was written on. If another disk is put in DF0: during an export, nothing on either
disk is moved or removed, and the console names the disk to put back. The next export to that disk removes the
`aw-export.tmp` left there only if it is still the same file with the same bytes. Anything else under that name
is left as it is and the console says to check it. After any other disk interruption check for
`aw-export.tmp` before retrying.


A step can also be `assert CONDITION`, with the conditions of `waitfor`. It looks once, as the step starts, and fails
with what it saw (`assert failed: ...`) when the condition does not hold; `loaded` and `map` hold as soon as the map is
in play, without the second of settling that `waitfor` waits. A script inside a script is refused.

Steps can branch: `if CONDITION` (the conditions of `waitfor`, looked at once like `assert`), then the steps for a true
condition, optionally `else` and the steps for a false one, then `end` (or `endif`, needed inside a session script's
`batch` block, which itself ends at a bare `end`). The if step's line says which branch was taken and what was seen,
for example `if map seyda (true, then: map seyda, scene seyda, screen game, in play)`. The steps of the branch not
taken are not run: each gets its own line with the state `skipped`, which is not a failure, and the batch's counts end
with `, N skipped` when there are any. Blocks nest up to eight deep and must close inside their batch; an open block
refuses the batch, naming the step. A script file is sent in parts of up to 64 steps, and a part never cuts a block:
it ends before the block's first step, and a block longer than one part is refused by its line. Nor does a part end
between a console command and a `waitfor` right after it (since v0.0.77; register:
DBGSCRIPT-PART-CUTS-COMMAND-FROM-WAIT-77): the wait reads the lines its command printed, which the next part's batch
would not see, so the part ends before the command and the next one starts with both. A recorded macro whose part
names its next part (`dbg recorder next NAME NEXT`, [GAME_RECORDER.md](GAME_RECORDER.md#a-long-recording-in-parts))
goes on with that part's script in the same run, once its own file ends.

Steps can repeat. `retry N STEP` runs one step up to N times in all (2 to 99) until it completes: a try that does not
complete writes its own line ending `, again`, and the step starts again in the next frame. `until CONDITION [tries N]`
... `end` runs the steps between, then looks at the condition at its end: true ends the block (`true after T of N
tries: ...`), false runs the steps again (`false after try T of N, again: ...`), and after the last try the end step
fails, naming the condition and what was seen; N is 10 when not given. From the second try on, a step's lines read
`try T/N: TEXT`; every try stays in the trace, and a step's last line is its result. One repeat at a time: no until
inside an until and no retry inside an until, and retry takes one plain step. A session script's `batch` step lets a
repeated step run more than once only when it is a `retry` line or inside an `until` block; any other step that runs
twice fails the run.

A script file can call macros. `call NAME [WORD ...]` puts the script file NAME (from the same folders, `.awdbg` added
when the name has no dot) in its place: its lines become steps there, with each `$1` to `$9` replaced by the call's
words (a word in quotes keeps its spaces). A macro can call other macros with its own words, up to four deep, but never
one already in its chain or the script itself. A macro closes the blocks it opens and cannot end its caller's. Its
steps report the line of the call in the script, and a part never cuts a call: a call that does not fit starts the next
part, and one longer than a part is refused. Macros are read when the file is checked, so a missing macro or a word
the call does not give refuses the script before anything runs. `call` works in script files only.

Since v0.0.76 the console names the macros as they run. With the console's level on (`dbg verbose on`, the
default), each called macro gives one line as its steps begin, `dbgscript NAME: macro M begins (call M WORDS, at line L)`
(a nested one also names the macro that called it: `(call M WORDS in P, at line L)`), and one as they end,
`dbgscript NAME: macro M ends`, or `stops with its part: STATE` when its part ended inside it (a step that did not
complete). The result file gets the same lines. At a lower level (`--quiet`, `--silent`, `dbg verbose off`) only the
script's own start and end lines are shown. `dbgscript status` names the macros running, outermost first, at every
level: `..., in macro M > N (the call at line L)`. These lines are printed as the executor's own, so no `waitfor
line` or other line condition ever sees them, and a handler's macro is named by its own event line. Their table is
held only while a script runs.

A script file can answer events. `on EVENT call NAME [WORD ...]` names a macro to run when EVENT comes: `messagebox`,
`levelup` or `dialogue` (that box or window opens), `death` (the player dies) or `arrest` (a guard reaches the player
and opens the arrest talk). It is not a step: it holds for the whole script wherever it is written, one handler an
event, and the check before the run reads each handler's macro once (a missing one refuses the script). Events are
looked for each frame while a `waitfor` or `sleep` step runs; a command, `assert`, `if` or `end` is never interrupted,
and an event that came during one is seen at the next `waitfor` or `sleep`. So a step that may open a box or a
conversation is followed by a `waitfor` or `sleep`, where its handler answers it. When one comes and has a handler, the
waiting step is suspended with its clock stopped, the handler's steps run as their own batch (named `ID.on-EVENT-R`,
within what is left of the batch's time), and then the step resumes where it stopped, its timeout going on from there
and judged by its own condition again: a handler that passed never makes the step pass. A line the game prints while
the handler runs (a fight's result, a command's later reply) counts for the waiting step's line condition as if it
came while that step waited; the replies of the handler's own command steps count only for the handler's own steps.
A handler step that does not complete fails the waiting step, naming the handler and its step, and stops the batch and
the script, even with `--continue`. One handler runs at a time: an event that comes while one runs is written to the
trace as ignored, never queued, and an event without a handler is written to the trace as such, with the step going on
as before. Death is looked at first, then an arrest (when the arrest has a handler, the dialogue it opened is not a
second event), then the screens. The console and the trace show `event EVENT: handler NAME` and
`resume step K/N: TEXT` under the waiting step; the trace's word for these lines is `event`, which is never a step's
result.

A device or volume path in `run`, `loadfile` or `call` selects that exact file. A relative name uses letters, digits, `_`, `-`, `.` and `/` between folder names,
with no leading slash and no `..`. A relative name is looked for first in `awdbg/` of the remote folder (only while the
remote console is on, since a player's game has no such folder), then in the game folder's own `awdbg/` (since v0.0.76
the image ships the macro library's listed scripts and every file they call there, with the browser's catalogue
`menu.idx`). A file holds at most 64 KiB and a line at most 255 characters. The whole file is checked before
anything of it runs, and a bad line refuses it, named by its line number. It then runs in parts of up to 64 steps (the
batch limit), each part read from where the last one stopped, and the console line of each step ends with
`at NAME:LINE`. One script or batch runs at a time. A step that does not complete stops the script unless `--continue`
was given, and nothing is ever sent again.

With the remote console on, `NAME.result` in the remote folder (a `/` in the name written as `-`) gets the script's
start line, the line of every step whatever the console's level, the end line of each part, the script's end line
`dbgscript NAME done: STATE (K of N steps ended, M not completed) in T s`, and `end`. It is appended once a part, as the
part ends. For a device path the remote result filename is `disk-XXXXXXXX.result`, with eight hex digits
derived from the full path. For paths longer than 63 characters step lines show the leaf name.
The console's level from before the script is put back when the script ends, fails or is stopped.

With no script running the command costs nothing: no work on the frames, one test in the console's Enter key.

### The script browser

`dbg scriptmenu` (also `dbg scripts` and `dbg script menu`; since v0.0.76) lists the scripts of this copy of the game
by their titles in the console-font list box that `dbg tp` and `dbg give` use, wider, so a title and its main quest
rung fit on a row. Typing finds a script by its title, its file name or its rung number (letters and digits anywhere,
case ignored), and the category buttons narrow the list: All, MSQ (the main quest, by rung), Quests, Tests, Gym and
User (the files at the top of the script folders: the player's own and the recorder's macros saved without a folder).
The line under the list says where the selected script starts and what it leaves (`From save sharn_errand >
llevule_skull`), with `Assisted,` first when it takes a shortcut (a teleport, a forced target or a debug command).

- `dbg scriptmenu msq` opens on a category (`all`, `msq`, `quests`, `tests`, `gym`, `user`); `dbg scriptmenu 29`
  selects rung 29 of the main quest; other words open with them in the search; `dbg scriptmenu last` selects the script
  the browser ran last.
- Enter (or a click) on a script opens its confirmation, with four choices:
  - Load checkpoint and run: the map it starts on (`map ID`) or its named save file (`dbg loadgame file NAME`), then
    `dbgscript run NAME --loaded`. It is dim, and does nothing, when this copy cannot get there itself: a start from a
    character's quick save another run keeps (the line under it names that run: `Run first: TITLE`), or a save file
    that is not on the disk.
  - Run from the current game: `dbgscript run NAME` as the game is now (dim with no game in play).
  - View the script's information: its file, its kind, where it starts, what it leaves, its rung and category.
  - Back to the list, with its search, category and selection as they were. Esc is Back too.
- It opens in play and at the title (typed in the title's console), over the title's background; at the title its
  close gives the keys back to the console. One list box at a time, as for every other picker.

Its rows are `awdbg/menu.idx`, which the image step writes from the macro library (`tools/macro_library.py
catalogue`; the rows are described in `tests/macros/README.md`, "The script browser"), and the files at the top of the
script folders, each with its title row. Nothing of it is held while it is closed: it costs nothing then. Opening it
reads `menu.idx` (23,094 bytes on 23 December 2026), one row record a script (22 bytes each on the Amiga), the
chain's steps (8 bytes each), 95 bytes for each script of the folders' own (its name and title) and the box's list
of shown rows (one int a row); in play the box also keeps its copy of
the view behind it, one byte a pixel, as every list box does. The opening's console line says what it holds:
`Scripts: N (L of the library, U of your own), B bytes held while open (...); freed on close`. Everything is freed when
the browser closes, after a run is started or with Esc.

#### The whole main quest in one session

The browser's first main quest row, "The whole main quest" (`rungs 0 to 83`), and `dbg scripts chain FROM TO` (also
`dbg scriptmenu chain`) play the main quest's rungs in order in one session, from rung FROM to rung TO: the scripts of
`menu.idx`'s chain rows, each started by the console's own `dbgscript run NAME` once the one before it has ended, so
each rung plays on from the game the rung before it left (the save a rung starts from is the one the rung before it
keeps). A rung whose save another entry keeps plays its bridge after it, the part that goes on to the save the next
rung starts from (`tests/macros/README.md`, "The script browser"). Every script it plays on 23 December 2026 is a
played one: 85 scripts for 84 rungs, none with a shortcut.

- `dbg scripts chain FROM TO` plays the rungs FROM to TO, `dbg scripts chain FROM` from FROM to the last, `dbg scripts
  chain all` all of them; `dbg scripts chain` alone says where a running chain is, and `dbg scripts chain stop` stops
  the running script and the chain. From the browser, Load checkpoint and run starts at rung 0's map (a new game at
  Seyda Neen) and Run from the current game plays the rungs from the game as it is. A typed chain starts from its first
  rung's checkpoint when this copy can get there itself (a map or a named save file), else from the game in play; at
  the title, one whose first rung starts from a character's quick save is refused (its line says why). A chain does
  not start while a script or batch runs, and the browser does not open while a chain runs.
- One line a rung, to the console and so to the log (`DEBUG.TXT`, and the remote console's `console.log` while it is
  on), such as `Chain rung 2 of 0 to 83: PASS: Puzzle box to Hasphat's notes
  (quests/main/from_puzzle_box_to_hasphat_notes), N s` with N the rung's seconds. A rung whose script completes after
  a shortcut (a teleport-assisted, forced-target or debug-intervention kind) is `INTERVENED: ...; a shortcut taken:
  not counted as a pass`, never a PASS.
- It stops at the first rung that does not complete: `Chain rung R of F to T: FAILED (STATE): TITLE (NAME), at
  SCRIPT, after N s`, then `Chain stops at rung R: P PASS, I INTERVENED before it, in N s (dbg scripts chain R T: that
  rung again, from its start)`; a stop is `STOPPED`. At the end: `Chain done: rungs F to T: P PASS, I INTERVENED, in N
  s`. Each script's own lines, and its `.result` file with the remote console on, are as for a script run alone.
- While it runs, `dbg watchpace` and `dbg menudelay` stay as they were set over New Game and loads (only a turn or an
  input still waiting is dropped), so a run a person follows keeps its pace from the new game to the end. Once the
  chain ends, New Game and a load set them off again, as before.
- Cost: nothing while no chain runs (no frame work; a script's end makes one test). While one runs it holds `menu.idx`
  and the browser's row records (about 28 KB on 23 December 2026; its start line says the bytes) and frees them when it
  ends.

### Shots and console logs

Since v0.0.74 a run can take its own pictures and keep its own console log, each with the place it was taken. Both
are console commands, so a script step or a macro line runs them as typed: a `dbg screenshot NAME` line after the
`waitfor` that marks the point takes the picture there.

- `dbg screenshot [NAME]` writes the last frame drawn as a PCX picture, with the screenshot command's writer, into
  `shots/` of the game folder, or into `shots/SEGMENT/` while `dbg logtofile SEGMENT` is open. With a NAME the file is
  `NAME.pcx` (one of that name is replaced, and the line says `(replaced)`); without one it is `shotNNNN.pcx`, the first
  number from 0001 not taken in that folder, so an automatic name never writes over a file. One console line names the
  file and where it was taken, in the debug HUD's terms: the map id, interior or exterior, the base game, Tribunal or
  Bloodmoon, the cell (an exterior's `CELL x,y` and region, a room's `INT` number and id), the global XYZ (`none` in a
  room), the local XYZ, the facing (compass word and degrees) and tilt, the game time, and the clicked object's pinned
  lines from `dbg hud on` (or `clicked: none`). For example:
  `Shot: shots/run1/arrival.pcx; map bitter; exterior; base game; cell CELL -2,-9; region Bitter Coast Region; global
  XYZ -11766 -71567 94; local XYZ 1234 -567 89; facing E 090; tilt -12; game day 16.8.427 09:05; clicked: none`.
  Typed at the open console the picture shows the console, as the screenshot command's does; a script's step shows the
  view. Since v0.0.76-dev3 the picture carries the palette the screen is shown in: a film's while one plays, else a
  window's own (a book's, a scroll's or the journal's paper and inks, the dialogue window's, a menu's, the loading
  screen's), else the game's, before the colour shifts of damage and the gamma, so a reading screen comes out in its
  paper's colours. Before, every shot carried the game's palette and a reading screen's paper came out in the status
  bar's colours. `aw_test_shot` writes its pictures the same way.
- `tools/pcx_to_png.py PATH ... [--out DIR]` turns these pictures into PNG files (Pillow). PATH is a `.pcx` file or a
  folder, searched with its subfolders, so `shots/` gives every segment's shots. Without `--out` each PNG goes next to
  its PCX; with `--out DIR` into DIR, keeping a folder's subfolders. An 8-bit picture stays an 8-bit PNG with the same
  colour numbers and palette. A PNG already there is replaced, and its line says so; a picture that cannot be read is
  named and the others are still written (exit status 1; 2 when no picture was found).
- `dbg logtofile NAME` writes the console's lines, at the level the console prints them (`dbg consolestream`), also
  into `logs/NAME.log` of the game folder, appended to what is there. A second `dbg logtofile NAME2` closes the first
  (its lines written) and opens the next, so one run gives one log and one shot folder a segment. Each segment starts
  with `=== Console log NAME opened (AmiWind vX[; after OLD]): PLACE` and ends with `=== Console log NAME closed (WHY;
  N lines): PLACE`, the place as in the shot's line with the game time. `dbg logtofile off` closes it, `dbg logtofile`
  alone says which segment is open. Quitting closes it, and a fatal error writes what was collected and the error.
- Each segment also writes two tables in its own folder, `logs/NAME/` (the name with `.log` already takes the 30
  characters a file name may have): `frames.csv`, a row a second of real time (the second since the segment opened, the
  game time, the map, the cell, the local XYZ, the facing and tilt, the frames drawn in that second, the FPS, the mean
  and the worst frame time in milliseconds, the Hunk in use and the free Fast RAM), and `combat.csv`, a row a blow as the
  combat readout resolves it, with the readout's lines on or off (the second, the game time, the map and local XYZ, the
  attacker, the target, the attack, the outcome, critical and knockdown, the damage and whether it took health or
  fatigue, the chance and the roll, and the target's fatigue and health after the blow where the readout knows them).
  A file that was not there starts with its header row; a segment of the same name later appends to it. When the
  folder or the files cannot be written the log goes on without them and says so. `tools/playthrough_report.py` reads
  them from each run (the session brings the game folder's `logs/` out as `RUN/game-logs/`) into its frame and combat
  columns.
- NAME: letters, digits, `-` and `_`, at most 26, so that `NAME.pcx` and `NAME.log` keep to the 30 characters a name may
  have on the Amiga's own file system; any other name is refused with the reason. The folders `shots/`, `logs/` and
  `shots/NAME/` are made when missing (dos.library's CreateDir on the Amiga, `mkdir` in a host build).
- The log is off by default and never saved; a load or New Game leaves it as it is. Off it costs one pointer test a
  console print, one flag test a frame and one pointer test a blow. On, it holds an 8 KiB buffer for the log and two
  2 KiB buffers for the tables and writes them in one append each about twice a second, when one is full, at a
  segment's close and at quit, so no print waits on the disk
  ([the debug cost page](performance/DEBUG_COST.md)).

A script that walks a route and keeps its own record:

```
dbg logtofile seyda-walk
waitfor loaded
dbg screenshot start
dbg goto fargoth walk path
waitfor line "goto: done" timeout 600
dbg screenshot at-fargoth
dbg logtofile seyda-talk
dbg interact fargoth
waitfor screen dialogue timeout 30
dbg screenshot
dbg logtofile off
```

The pictures land in `shots/seyda-walk/start.pcx`, `shots/seyda-walk/at-fargoth.pcx` and
`shots/seyda-talk/shot0001.pcx`, the lines in `logs/seyda-walk.log` and `logs/seyda-talk.log`.
`python3 tools/pcx_to_png.py GAME/shots` then writes `start.png`, `at-fargoth.png` and `shot0001.png` beside them.

### Saves from the console

Since v0.0.75 a script saves and loads with console commands that answer with one fixed line, so a playthrough runs on
from save to save without the menus. The saves are the game's own: the same writer, refusal rule and lines as the quick
save key and the save menu, the same load as the Load game window.

- `dbg quicksave` saves into the quicksave (slot 0) under the quick save key's rule: a character whose save folder
  exists, alive, walking, no window holding the game (the console the command is typed in does not count; a fight or
  the air does not refuse a save the player asks for, as in the original). One line answers, naming the file this save
  wrote (a slot keeps two generations, `a` and `b`, and the newer one loads), the character, the game time, the map, the
  cell and region as the debug HUD shows them, and the local position: `dbg quicksave: saved slot 0 (Quicksave) file
  saves/p0000abcd/m00b.aws; character Hors, level 3; game 18 Last Seed 9 a.m. (09:12, day 3); map seyda (Seyda Neen);
  cell CELL -2,-9; region Bitter Coast Region; local XYZ 1234 -567 89`. A save the game may not take now prints the
  game's own line and `dbg quicksave: refused: WHY` (for example `noclip is on`).
- `dbg savegame [SLOT]` saves into a manual slot, 1 to 4 or its label `Manual 1` to `Manual 4`; without SLOT into the
  first free one. With all four used and none named, the four are listed (`dbg savegame: used slot N (Manual N) file
  ...`) and nothing is written: a manual save is only written over when its slot is named. Its line ends with the manual
  slots left: `dbg savegame: saved slot 2 (Manual 2) file saves/p0000abcd/m02a.aws; ...; manual slots left 1`.
- `dbg quickload [SLOT]` loads this character's save in SLOT (0 to 20, or its label: `Quicksave`, `Manual 1` to `Manual
  4`, `Autosave 1` to `Autosave 16`; none: the quicksave), as the Load game window does, without the folder number
  `aw_quickload` takes: `dbg quickload: loading slot 0 (Quicksave) file saves/p0000abcd/m00b.aws; character Hors, level
  3; game ...; map seyda (Seyda Neen); local XYZ ...`, then the game's `Game restored: Hors.` once the map is in play.
  An empty slot, or one whose save this build cannot read, is refused with that reason and the game goes on.
- `dbg loadgame [SLOT]` is the same load. Without SLOT it lists the character's saves on the console, one line each
  (`dbg loadgame: has slot N (LABEL) file ...; game ...; map ...`), and in the console-font list box of `dbg tp`: the
  slot, label, game time and place on each row, the selected save's file, character and position under the list;
  Enter or a click loads it, Escape closes the box.
- `dbg savegame file NAME` writes the same save, under the same rule, into a file of the game folder,
  `saves/files/NAME.aws` (beside the characters' `pXXXXXXXX` folders), to copy out of the emulator's disk and inspect;
  a file of that name is written over. NAME is 1 to 24 letters, digits, `-` and `_`: no dot, slash, colon or space, so
  it never names a path or a place outside that folder. The line names the file and ends with its full path:
  `dbg savegame: saved file saves/files/run-12.aws; character Hors, level 3; game ...; map seyda (Seyda Neen); cell
  ...; local XYZ ...; path DH0:AmiWind/id1/saves/files/run-12.aws` (the game folder as this machine names it). It is
  never queued: inside a running script step it is refused (a slot's save waits for the step's end).
  `dbg loadgame file NAME` loads it back as a slot's save loads, as the character the file holds (`dbg loadgame:
  loading file saves/files/run-12.aws; ...; path ...`), or says why not (no such file, another game's data). The word
  `file` keeps the two apart from the slots: a bare name would read as a label (`manual2`) and a label as a name.
- `dbg save status` ends with `Console saves: dbg quicksave, dbg quickload, dbg savegame, dbg loadgame; manual slots
  used N of 4`. An image from before these commands has no such line, so a script that must run on it too asks for the
  line first and takes the older commands otherwise:

```
dbg save status
if line "Console saves:"
dbg quicksave
waitfor line "dbg quicksave: saved slot 0" timeout 120
else
aw_quicksave
waitfor line "Saved Quicksave" timeout 120
end
```

The library's macros do this through `call mechanics/saves/console_quicksave` and `call
mechanics/saves/console_quickload`.

`dbg savecheck` shows that a save and its load keep the game whole. It prints one line per part of the game the save
holds, `dbg savecheck: PART HASH (what it holds)`, then a verdict against the mark it compares with:

- the parts: `place` (the map, the position to 4 units, the facing to the degree), `bars` (health, magicka, fatigue and
  their maxima), `character` (race, class, birthsign, level, attributes, skills, their changes, the level-up progress,
  the skill books read), `inventory` (every kind carried with its count, condition and charge, the single copies, what
  each slot wears, the selected magic item), `journal` (the quest stages, the entries, the dated journal, the scripts'
  quest indices), `globals` (the global variables and named facts, the clock's own left out; the known topics, the
  changed dispositions and ranks), `objects` (every changed object of the world, the stolen marks, the containers'
  changes, the scripts' locals, the harvested plants), `actors` (every changed actor row the save writes into the world
  change list: dead, moved, fighting, following, its place to 4 units, its health; not the actors alive without a row,
  whose places the save keeps as entries and play moves on, nor a load's scene rows of them; and every place's saved
  actor rows: position, facing, health, greetings), `levelled` (the levelled creature points that give a creature at
  the place now, each point and the creature it gave, whether it stands there or still waits for its spawn: a load
  gives back the save's, never a new roll), `packages` (the actors' AI packages a save keeps: each travel, follow,
  escort and script Wander, its actor and the actor it follows or escorts, in the window or waiting for its actor; the
  line also says how many the last save left out), `spells`, `effects` (the player's active effects, never the time left),
  `standing` (the bounty, the reputation, the factions) and `clock` (the game time, never hashed);
- the mark: each console save (`dbg quicksave`, `dbg savegame`, `dbg savegame file NAME`) takes one right after it is
  written; the console load of that slot or file compares with it (a slot written again since by the menu has none);
  `dbg savecheck mark` takes one now. Marks last for the session;
- the verdict: `dbg savecheck: all 14 parts equal to the save of slot 1 (Manual 1); the clock 3 game minutes on`, or
  `dbg savecheck: 2 of 14 parts differ from the save of slot 1 (Manual 1): inventory, journal; ...`, which names each
  part that differs. The clock differs when it is earlier than the mark or more than 120 game minutes later. What moves
  on by itself after a load (fatigue coming back, an effect over time) shows as a difference, so the check runs right
  after the load.

`mechanics/saves/save_load_all_parts` saves, loads and waits for all 14 parts equal; `save_load_all_parts_map_change`
does it across a change of map, after the check has named the place as changed.

A load of a save the script did not write itself is the `checkpoint` shortcut, as with `aw_quickload`. Cost: five
console commands; the list's rows (about 6 KB) are held only while its box is open, and the marks (about 3 KB) for the
session.

`dbg savecheck list LABEL [PART ...]` prints the same parts entry by entry, so a difference names its part and its
entry: the quest, the item, the actor's reference, the script and variable. The lines are

```
dbg savecheck list at: begin
sc|journal|index:A1_1_FindSpymaster|v=18
sc|inventory|item:bk_a1_1_caiuspackage|count=1 flags=0 cond=0 charge=0
sc|actors|here:REFERENCE|x=X y=Y z=Z yaw=DEGREES health=PERCENT dead=0 fight=0 follow=0
sc|locals|REFERENCE:SCRIPT:SLOT|b=BITS var=NAMEHASH
dbg savecheck list at: end, N entries
```

one `sc|PART|KEY|FIELDS` line an entry between a begin and an end line that counts them. LABEL (1 to 24 letters,
digits, `-` and `_`) names the snapshot; the PARTs after it list only those (the 14 above and `locals`; none: all).
It reads the game as it is now, where `dbg savecheck`'s parts hash what a save keeps:

- the scripts' globals (`global:NAME`), quest indices (`index:QUEST`), known topics (`topic:NAME`) and every object's
  and global script's local variables (`locals`, `REFERENCE:SCRIPT:SLOT`, and `running:SCRIPT` for a global script
  running against its start) come from the script interpreter itself. The world change list holds copies of them that
  only a save fills and a load reads, so between two saves only the live values tell;
- the actors of the place as they stand (`here:REFERENCE`: place, facing, health as a share of the maximum, dead,
  fighting, following), every changed actor record (`record:REFERENCE`: level, health, magicka and fatigue, the four behaviour
  ratings, the disposition, whom it fights, its items and spells changed as `recitem:` and `recspell:` entries), and
  every owner's active effects with the time left (`fx:OWNER:EFFECT:ARG:SOURCE`);
- an entry at its start value is not printed (a global at its start, a local at 0, a quest index at 0): a missing
  entry is that value.

It keeps and changes nothing: no capture of an actor, no record made, no mark. A late game prints a few thousand
lines. `tools/save_equivalence.py` compares two runs' snapshots part by part (tests/macros/README.md, "Save and load
equivalence"). Cost: none while it is not typed; typed, one console line an entry and, for the scripts' parts, the
names read from the compiled script file as the console's other reads take them.

### Printing the character and the inventory

Since v0.0.77 two console commands print the whole character and the whole inventory as the game keeps them, so a run
can say exactly what the player has at a point and compare it after a save and its load. Neither changes the game.

- `dbg printstats` prints the character in sections, each under its own rule line with its heading in capitals:
  CHARACTER (name, sex, race, birthsign, class, level and the progress to the next), ATTRIBUTES (base and current),
  SKILLS (major, minor and misc, each with base, current and progress), HEALTH MAGICKA FATIGUE (current and maximum),
  STANCE (weapon, fists or none, the magic readied or put away, what each hand holds, a light in hand with its time
  left, sneaking, levitating, swimming, under water, the breath left), ACTIVE EFFECTS (each effect on the player with
  its attribute or skill, its magnitude and its source: the spell, disease or power by name and id, the worn item, a
  potion, a script, `dbg levitate`; its duration, the time it has run and the time left, or constant), DISEASES AND
  CURSES, KNOWN SPELLS (id, name, kind, cost, the chance to cast it now, and each effect's range, magnitude, duration and
  area; the selected spell marked `SELECTED`; the spells made at a spellmaker by their place among them), POWERS (used
  today or ready, and the hours until it is ready again), ABILITIES, FACTIONS (the reputation; each faction's rank and
  its name, the reputation with it, expelled), CRIME (the bounty, each stolen item carried and whose it was), MARK (where
  Mark was cast: the map, a room or outdoors, the place, the facing and tilt) and WEREWOLF AND VAMPIRE.
- `dbg printinventory` prints WORN (each slot's item and its condition), IN HAND (the right hand's weapon and whether it
  is readied, the left hand's shield or light with its time left, the ammunition; then the stance and the selected magic
  item), CARRIED (by record: the count, the kind, value and weight, the enchantment and its kind; under it the plain
  copies with their condition and charge, each copy with a state of its own by its number, where it is worn or held,
  whether it is readied or selected, each filled soul gem's soul and value, and the stolen marks with their owners), GOLD
  and TOTALS (the load against the capacity, the items' own weight, the value, the kinds and the copies).
- Both open with a header: the command and the build version, the player's name, race, class and level, the game date
  and hour, the place (the cell or room, the map id, interior or exterior, the local XYZ and, outdoors, the original's
  XYZ, the facing and tilt) and the save the game was last loaded from or written to (none in a game not loaded or saved
  yet). Rule lines of `=` open the print, end the header and close it; each section starts with `-- HEADING ---`. The
  rules are the console's own characters, as wide as the console. The game's own names come first on a line, the record
  ids beside them.
- Beside the readable lines every fact goes as one key line into the debug log (DEBUG.TXT), in a fixed form a diff
  reads line by line: the print, the section, the record, the field and the value, for example
  `stats.skills.alchemy.base=21`, `stats.spells.fireball.selected=SELECTED`,
  `inv.carried.iron_dagger.copy7.condition=160/400`. A record's key is its name or id in lower case with `_` for
  anything else. The log keeps its last 8 KB in memory until Exit game or `dbg savelogs` writes it, so a long print's
  first lines are gone by then; `dbg logs live on` first writes every key line to the disk as it is printed.
  `dbg printstats keys` and `dbg printinventory keys` print the key lines on the console instead of the readable ones.
- `mark` keeps the key lines in memory (the print shows as usual). `compare` prints again, quietly, and compares each
  key line with the mark's: `dbg printstats compare: equal (N lines the same, M of them within the save's tolerance; K
  left out by design: the hour, the save, dbg levitate; E lines of effects that ran out)`, or each line that differs
  (` differs: KEY: was X, now Y`, ` gone: KEY=X`, ` new: KEY=X`, the first 60) and `dbg printstats compare: N of M lines
  differ`. What a save and its load change by themselves passes, as in the save and load equivalence check: the hour
  and the save's name are left out; the place within 4 units (16 of the original's), the facing and tilt within 2
  degrees, fatigue within 5, an effect's times within 5 seconds (and an effect that had 5 seconds or less left may have
  run out), a spell's chance within 2, a power's wait within a quarter of an hour, the breath within 5 seconds, a lit
  light's time within 10 seconds. `dbg levitate`'s own effect is never saved, so it is left out too. `clear` gives the
  mark back. The marks are debug snapshots, not game state: a load and a New Game keep them, and a save never holds
  them.
- What the game does not keep cannot be printed: its list of active effects holds each effect's magnitude, time left
  and source, so a potion's or an ingredient's effect names no record (they stack under one source), and there is no
  caster and no range of the rolled magnitude to show.

`mechanics/saves/print_round_trip` gives a spell and selects it, gives a dagger at 40 % condition, marks both prints,
saves with the quick save, loads it and waits for both compares to say equal. Cost: nothing while no command runs; a
command takes about 10 KB for its work and gives it back, a mark keeps its key lines (about 11 KB for a character with a
few spells and effects, at most 256 KB) until `clear` ([the debug cost page](performance/DEBUG_COST.md)).

### Go to and use

Since v0.0.73 two console commands take the player to one placed person, creature or object and use it the way a
player does, for a test script or a quest macro: `dbg goto` and `dbg interact`. They read the same id table as
`dbg tp id`.

- `dbg goto ID [N] [walk|run|tp|auto|fly] [path]`: the record id's placement. With several placements, N picks one (`dbg
  tp id ID` lists them); without N, the one in the scene in play nearest the player, and none there ends the run.
- `dbg goto ref REFERENCE [walk|run|tp|auto|fly] [path]`: the placed reference itself, by the number the debug HUD shows
  as its source reference (its stable number, or the merged master's number of a Tribunal or Bloodmoon placement).
  Since v0.0.76 a reference the id table does not hold is looked for among the map in play's own placements: the id
  table leaves out statics (trees, rocks, walls, scenery), so up to v0.0.76-dev1 a tree of Solstheim ended
  `failed: not found: reference 2098595 is no placement of tp-ids.lut`. Now a person or creature of the scene with that
  reference, else the placement the loaded world itself holds (in a room, the room's own; outdoors, every chunk of the
  loaded frames, read from the disk only while the command runs) is the target, and the console says so first:
  `goto: reference 2098595 is no placement of tp-ids.lut: the map in play's own placement P, model
  f/flora_tree_bm_07@s1 (its frames read: N chunks, M reads)`. Its id in the lines is the model's name
  (`flora_tree_bm_07`), its kind `thing`, its game part by its reference; `tp` and `auto` teleport by
  `dbg tp id ref REFERENCE`, and the face measures it by its placement's drawn box when no other box does
  (`its map placement's drawn box`). A reference of another map is reached only through the table: one that neither
  holds ends `not found: reference R is no placement of tp-ids.lut, nor of the map in play, MAP (N chunks of its frames
  read)`. `dbg interact ref` takes the same placements.
- `dbg goto point X Y Z [walk|run] [path]` (since v0.0.75): a place on the way, no object, as a player picks a point
  along a road. Outdoors X Y Z are the original's global units (the debug HUD's `global`), in a room the room's own
  (its `local`); the numbers as the HUD or the master writes them (a sign, at most 7 digits, at most 3 after the
  point). The walk is the one to a target (the forward key, `path` over the path grid, over the map borders
  outdoors), and the point is reached when the player stands within a route point's reach of it on the level (1.2
  times his half width plus two frames of his step, a frame counted at most a tenth of a second, at least 8 units)
  and the checks of a grid point below pass, its height, his state and its floor (since v0.0.75; up to
  v0.0.75-dev12 the level alone): `goto: done: reached: point X Y Z (walked N units in S s; D from it on the level,
  within a route point's reach R, H below|above it, STATE)`. A point more than the player's height above or below
  him there (and what the slope between gives) is on another floor and not reached: with `path` the local route
  plans the way to its floor, then the run ends `not reached` and says so; without `path` the walk goes on to it and,
  stalled there, ends `not reached` the same way (up to v0.0.75-dev12 it ended `reached`, the height only in its
  line). While the player is in the air (a walk off a bridge or down a shaft) no stall is counted, and over the point
  the forward key is let go until he lands; then he is judged where he stands. The walk
  starts where the player stands, wherever that is. A point is never faced and never used:
  `tp`, `auto`, `fly` and `noorbit` are refused with it and `dbg interact` refuses a point, so a run to a point is
  always a real walk, never a teleport (but in the assisted lane, `dbg lane`, above). A stall is met as on the way to
  a target: a hinged door opened, with `path` once round and a wait for a person or creature in the way, then
  `blocked` and what is in the way. A macro walks a
  road by its points where the original's cells have no path grid: up to v0.0.75-dev8 the straight walk from Seyda
  Neen to the Balmora signpost east of it (cell -1,-9, no path grid) went into the rocks north of the road and ended
  `blocked`, where the road bends south round them.
  A road's points are planned offline (in the game a `path` run plans only a little way round what is in its way,
  the local route below, so a long walk off the road still wants the road's points):
  `tools/walk_route.py --data-files DIR --world BUILD/chim-world --from-ref REF --to-ref REF --macro`, run where the
  game's data and a build are, walks a lattice of 32 units over the build's standing hull (the collision the engine
  traces the player's box through: each chunk's terrain and every placed model's hull, as the builder made them),
  each place stood on no steeper than the walk takes (46.4 degrees), a stair and a bridge or a dock walked, the water
  itself swum only with `--swim` and only when no dry way exists (as little as it can, and every swim named on the
  screen and as a comment line in the macro: its length in the water and the creatures the master places within
  2048 units of it), each step at most the step height or the walkable slope, the box clear between, the path grids
  where a cell has them, and keeps the points where the way turns (a straightened stretch no steeper than 40 degrees,
  unless the way it replaces is). It prints the macro's `#% place:` and `seg_road_point` lines;
  `--compare X Y ...` judges a hand-written way by the same measures (on v0.0.75-dev8 the first hand-written points
  of that leg crossed a railing and a rock). Its box is the stretch and `--margin` round it (1024 units): a way round
  a hill or out of a walled town may need a wider one. A floor above the ground (a ramp round a tower, a deck or a
  balcony over the land, with the ground still walked under it) is walked with `--levels`, or when an end is given
  with its height (`--from X Y Z`, `--to X Y Z`): each lattice column then holds every floor found by dropping the
  box from high over the land, a step leads between floors of neighbouring columns by the same rule, a floor's edge
  counts as a wall, and the ends are taken at the floors nearest their heights. `--descend UNITS` also lets the way go
  DOWN what the walk does not go up: off a ledge, or down ground too steep to stand on, each such stretch at most
  UNITS high and under the 400 units the game's fall damage starts at, every one named on the screen and as a
  comment line in the macro (`DESCENT`), and one way only: the same points walked back do not climb it. A slide
  stops where the ground rises across it. Whether the engine's walk goes down such a stretch as planned is shown
  only by a run in the game. On v0.0.75-dev11 the valley from the Ghostgate Shrine meets the valley of Citadel
  Vemynal only over such a band (cell -1,9).
  `tools/road_point_check.py --world BUILD` (since v0.0.76) reads every `seg_road_point` line of the macros
  against a build's standing hull and judges each point as the engine judges a player standing on it: the
  floors of its column (the land, a deck or a bridge over it, a passage under it), its height within the
  player's height of his box's middle, and the floor the engine's surface probe finds there the one he
  stands on. It lists the points that would not count when stood on, the ones more than a step from their
  floor (and whether the height given is the box's middle, a place copied off the debug HUD, rather than the
  floor), the ones in the water (a swim, not judged by it) and the ones counted on a floor other than the
  nearest to their height, one line per macro line; it exits 1 when a point would not count.
  `tests/test_road_point_world.py` holds its rules and, given a build (`AW_LOCALROUTE_WORLD`), the main
  quest's first rung, leg 6, at its fourth point (cell -1,-6): there the v0.0.76-dev2 image stood on the
  point and stopped `blocked ... 0 from it, in the way: nothing (it is overhead or underfoot)`, four times.
  The point lay in the frame the streamed crossing had brought into the CHIM window, past the running map's
  terrain, and that image counted a place in play by the map's terrain alone, so the walk to it had no
  arrival. Since v0.0.76-dev3 a place in play is the map's terrain or a cell whose frame the window holds,
  and on the build's ground the test counts the point from each of the four places that run stopped at;
  that the walk there ends `reached` in the game is shown only by a run of the rung on such an image.
  Its first sweep, on the v0.0.76-dev2 build, found one point that would not count: the last point of the
  walk through Ghostgate, out north of the gate (cell 2,5, rungs 76 and 80), typed off the master's land
  and so 40 units under the build's ground there, which on a slope often stands over the land record's
  height (the floor the player's box rests on); since v0.0.76-dev3 it is on that ground, and the test's
  `GatepassLegFour` judges it on a build: counted, and the old height not.
- `dbg goto route [walk|run] [path] X Y Z [X Y Z ...]` (since v0.0.75): up to 16 points walked one after the other,
  each from where the walk to the one before it ended (the first from where the player stands), each as `dbg goto
  point` walks it; never a teleport (but in the assisted lane, above). Each point reached gives `goto: route: point K
  of N reached: point X Y Z (route point K of N) ...; on to point K+1`, and the run has one `done` line: the last
  point's, or the first one
  not reached, by its number and numbers (`goto: done: failed: blocked: point X Y Z (route point 3 of 5) ...`). The
  points are on one line, not a block of lines: a batch runs each of its lines as one command (255 characters, about
  11 points at the widest numbers), so a longer way is several route lines, each waited for (`waitfor line "goto:
  done: "`). `dbg goto stop` ends the route with the point walked to.
- `dbg interact ...`: the same words, then the use.
- `noorbit`, after the target among those words: no orbit round an object (below), for a test of one spot.
- `usable`, after the target among those words, `dbg goto` and `dbg interact` (since v0.0.76): the walk asks the use
  key's focus as it goes and ends the moment it is the target, as a player stops where the crosshair first takes
  it. The ask is the one a walk stopped short already makes (from where the player stands, the view turned and tilted
  to the aim point, then to the face's aim points over its box, in the use key's own order), made only within the
  use key's reach for the target and at most once every 4 frames, on the straight walk, the path grid's route and
  the local route. Where it is the target the run says `reached ...: (usable: the use key's focus was it D from the
  eye, within its reach R, after L units walked in T s, asked N times on the way)` and the face takes it from there:
  `dbg interact` uses it, `dbg goto` ends faced. The done line's route then ends `usable: the use key's focus was it
  D from the eye after L units walked (N asks on the way)`, or, when the walk ended by its own rules first, `usable:
  the use key's focus asked N times on the way, never it before the walk's own end`. Refused at a point (no target to
  focus) and with `tp` (a teleport walks nothing). A flight (`fly`) does not ask. Without the word nothing is asked
  during a walk.
- `jump`, after the target among those words, `dbg interact` only (since v0.0.75): when nothing else puts the use key's
  focus on a target above the eye, the player's own jump, twice at most (below). `dbg goto` refuses it, for a goto uses
  nothing at its end.
- `magic active`, `magic any` or `magic NAME`, after the target among those words, `dbg interact` only (since v0.0.75):
  which of the player's own magic a run may use when nothing else reaches the target (below). Without the word it is
  `magic active`: nothing is used up, only what already runs on him counts. `magic NAME` may be given three times.
- `dbg goto stop` and `dbg goto status` (and the same with `interact`).

The target must be in the game now: a person or creature alive in its scene (one that has not joined the scene within
3 seconds counts as gone), an object that was not taken or disabled. Otherwise the run ends with `missing reference`.
A person or creature that a script moved to another place (PositionCell, as Caius Cosades' orders move Mehra Milo
into the Ministry of Truth's Holding Cells) is looked for where it stands now, never at its placement: in the scene in
play it is the target where it stands; moved to any other place, the run ends with `not reached`, whatever the way,
and nothing teleports.

A walk that holds its move keys and stays where it is gets the stuck test ([Am I stuck?](#am-i-stuck), `dbg
stucktest`, on by default as `auto`): after 3 s without 8 units gained, the player's own keys try a walk, a run and a
hop in 8 directions. The first try that moves him lets the walk go on from there; when none does, the run ends
`failed: stuck` with the test's place and body (`goto: done: failed: stuck: ID STUCK: no try moved him more than 8
units; at PLACE; body STATE`), and the script step waiting for it fails (in the assisted lane, below, the teleport
instead).

The lane (`dbg lane honest|assisted`, since v0.0.75) sets how every run ends when its walk stops. `honest`, the
default, is what this section describes: `walk`, `run`, a point and `fly` end by name, a STUCK is a failure, `auto`
takes its teleport. `assisted` is a second, quick check of what comes after such a walk while it is being fixed: a
`walk` or `run` that stops, a point's walk that stops (a road's point), a flight that stops (no open route, blocked,
too long, or the Levitate ending in the air) and a walk the stuck test finds STUCK take the teleport from there: to a
record exactly as `auto` does (the same lines, the same `dbg tp id`), to a point by `dbg tp X Y Z` to its own numbers
(a point has no record), where the point's four checks then judge where he landed (`reached` only standing there, else
`not reached` by name; a `dbg goto route` whose point took it ends `teleport-assisted` too, with how many of its
points did, whatever its last point did). The STUCK line with his place is printed first either way, the run's lines
say `stuck (...); teleport-assisted from here`, its done line says `after a STUCK (dbg stucktest)` and carries the
STUCK's place in its route, and the batch goes on. So each such done line says `teleport-assisted`: the quest ladder
holds the step only as an intervention, or fails a road's leg it plays as a walk, never a played pass. `tp` is the
teleport already, and a point in a room's own units keeps its walk (`dbg tp X Y Z` takes the original's global units
only). A flight that never began (he is not levitating, or the target is in another scene) and a STUCK with no walk
under way end as in the honest lane. While the lane is `assisted` every start and done line ends with it, after the
route so the run's kind is read as before (`, in the assisted lane (dbg lane: the teleport where the walk or flight
stops)`; `tp is the teleport` or `no fallback for a room's point` where none follows), `status` names it, and the
debug HUD shows `LANE: ASSISTED` (or `ASSISTED` where the whole mark does not fit) beside the cheat marks. A run keeps
the lane it started in; `dbg lane` alone says the lane now. Nothing saves it: the game always starts in the honest
lane, and New Game keeps the one set.

How the player gets there is the last word:

- `walk` (the default) and `run` hold the player's own forward key, with Shift for `run`, and turn the view toward the
  target, in a straight line, as the keys and the mouse would. Collision, the controls a script locks and every window
  stop the run as they stop a player. A walk never goes through a door into another scene. Outdoors it walks over the
  map borders (since v0.0.75, below).
- `tp` is the teleport of `dbg tp id`: in reach of the target, facing it.
- `auto` walks where the walk gets there, over the map borders outdoors too, and teleports from where the walk
  stopped, or at once when the target is in a room the player is not in, or the player is in a room and the target
  outdoors.
- `path`, beside `walk`, `run` or `auto` (before or after it; refused with `tp`), walks along the scene's path grid,
  the network of waypoints the original game gives the cells and most rooms for its people: from the grid point
  nearest the player to the point it reaches nearest the target, by the shortest way over the grid's links, and
  then on to the target (since v0.0.75 by the local route, below). Outdoors the route covers the cells from the player's to the target's (at most 4 by
  4) and crosses a cell border where the two cells' grid points meet (within 256 units of the original's measure,
  and 128 in height). When the target is nearer than the grid point at either end, the original rules walk straight
  (since v0.0.75 that way is planned by the local route first, below); when the player already stands past the first point toward the second and the way to the
  second is clear, the first is left out. A load door is planned to by the middle of its use box, the box the use key
  tests for it (`path: planned to its use box's middle, D from its placed point: the door the use key takes`), not by
  its placed point: up to v0.0.75-dev5 the walk to an Ashlander yurt's door, placed at the yurt's middle with its flap
  on the yurt's side, ended at the grid point on the far side and met the yurt's hide. A cell or room without a path
  grid is never walked through by a guess.
  Outdoors such a cell is passed over, the player's and the target's as the cells between (since v0.0.75: the
  original leaves most of its wild cells without one, among them the road cells between Seyda Neen and Balmora):
  the route runs over the grids of the cells that have one, and when none of the cells from the player's to the
  target's has one, the walk goes toward the target by the local route, straight on only where the ground ahead is
  not loaded yet (`path: no route in MAP toward it (none of the cells ... has a path grid); a local route toward it
  (straight toward it where the ground ahead is not loaded)`). A room without one ends the run with `no route` and names it (`auto`
  teleports instead).
  The grids are the base game's: an expansion's cell or room has none yet. A target more than 4 cells away is walked
  to one window of 4 by 4 cells at a time: the route goes to where the line to the target leaves the window, and the
  next one is planned from there.
- `fly` (since v0.0.75) is a levitating player's own flight: he must already be levitating by the game's own means (a
  Levitate spell cast, a potion of Rising Force drunk with `aw_inventory use`, a scroll read, an enchanted item used or
  the blessing of the Shrine to Stop the Moon), and the run checks it the way the move itself does: a Levitate effect
  on him, levitation not disabled by a script (`DisableLevitation`) and nothing paralysing him. Otherwise it ends at
  once with `refused` and why (`the player is not levitating: no Levitate effect on him; ...`). Never a fly cheat and
  never a teleport (but where it stops in the assisted lane, above): the flight is the game's own (a levitating
  player flies along the view, turned and tilted, at the fly speed his Speed and the effect's magnitude give him),
  and the run only turns and tilts the view toward the way
  and holds the forward key. The way is straight to the target when that line is open for the player's box and no
  steeper than 84 degrees up or down (the view's own 89, less a margin of 5, so a leg is never flown at the
  view's limit past its point; 65 up and 75 down until v0.0.76-dev4); otherwise up and across by one point beside the target, 2, 4 or 8 stop distances out,
  first on the way back toward the player and then 45 degrees either side and round, level with the target and then
  one stop distance above it, the first whose two legs are open and within that tilt (a few are traced each frame; a
  person or creature moving does not count as in the way). When none of those 49 is open, the flight rises first
  (since v0.0.75): up by one point beside the player himself, 2, 4 or 8 stop distances out, first toward the target
  and then 45 degrees either side and round, 1, 2 and then 4 stop distances above his eye, and from there down to the
  target, the first of these 72 whose two legs are open and within the tilt. That is the way off a floor walled by a
  rim he cannot step over, such as the walkway before Tel Naga's Upper Tower in Sadrith Mora, to a place below it: a
  levitating player rises before he crosses the rim, where every route before it starts down into the floor or
  crosses the rim below its top. The routes are tried in that order, so a flight that one of the first 49 can fly
  keeps its route; the route line then reads `route rise first by local X Y Z, R out from the start, H above it`.
  Last of all (since v0.0.75), straight up or down first: from where he is to an eighth of a stop distance above
  the target's height, then a quarter, a half and one stop above it, then its own height (the lowest first: the
  hall at a shaft's top may be little higher than the player), and from there across to the target. A leg that
  plumb is flown with the view at its limit (89 up, 89 down) and turned toward the line every frame, so he rises
  or sinks along it and swings round it by a step at most, as a player in a shaft looks up and flies against its
  wall; it counts as flown only once his eye is at its height, never the frame or two short of it that ends
  another leg, so the way across never starts under the rim it was planned over. That is the way up a shaft no
  wider than the player, such as the shafts up to Therana's Chamber in Tel Branora's Upper Tower, where every
  route before it leaves the shaft below its top; the route line then reads
  `route straight up first to local X Y Z, H above the start`.
  A leg's point counts as reached within two frames of his flight of it, a frame counted at most a tenth of a second
  (since v0.0.75: a long frame or a hitch never widens it past that), at least 8 units, or when that frame's own flight
  passed within 8 units of it.
  The flight's end is the target's aim point, raised to a
  standing player's eye over the target's feet, so that he arrives beside a person standing on a ledge rather than
  under it. Every two seconds a line gives the leg, the distance to its point, the height above the start, the way
  flown and the time, each Levitate effect with its magnitude and the seconds it has left, the speed and the place
  (`goto: flying: leg 1 of 2, ...`). A wall, a rock or a ceiling stops him as it stops a player (`blocked`, and what is
  in the way); the Levitate ending in the air ends the run with `interrupted` (`the Levitate ended in the air ...: he
  falls`); none of the routes open ends it with `no route`, and a flight longer than 300 seconds with `not reached`.
  A flight does not go through doors (the target must be in the scene in play). `path` is refused with `fly`. A flight
  on the Levitate of `dbg levitate` (a debug effect, not the game's) is marked `debug-assisted (dbg levitate)` in its
  done line in place of `full gameplay`.

Over the map borders (since v0.0.75): the open world is several maps, and the game hands the player from one to the
next as he walks past a map's edge, keeping his place, his view and his speed. A `walk`, `run` or `auto` run to a
target placed outdoors on another map, with the player outdoors, walks toward it the same way: with `path` along the
path grid of the map he is on (the grid points of that map only; the cell of a way point past the map or the window
without a grid is passed over, never walked through), otherwise straight, and when the game's handoff loads the next
map the run waits for it, checks that it was the handoff, and plans on from there (`goto: map border: A to B by the
engine's handoff, the player's place kept (D from where he stood); the walk goes on from PLACE`). A run to a target
on the same map crosses the same way when its walk takes it over an edge. A scene change that is not the handoff ends
the run with `interrupted` and names it: a room (a door or a script), or the player more than 1024 units of the
original's measure from where he stood (a teleport or a load), or his place not measured (then the handoff cannot be
told from a teleport, and the line says which place was missing); a handoff that did not happen (the next map refused)
ends it with `not reached`. Where he stood is kept from the run's first frame on, so a run that starts at a map's edge
and crosses at once is measured too. A plan after a window's or a border's is made only when the last one brought the player
at least 256 units nearer, and at most 64 times in a run; otherwise he walks straight toward the target. Such a walk
can take minutes: it is never too long while it still gets nearer, and it ends when it stops getting nearer (gone round
once on a `path` run first). Only `tp` and `auto` ever teleport (and `walk`, `run`, an outdoor point and `fly` in
the assisted lane, `dbg lane`, above).
Not every map edge is a handoff: a streamed crossing (CHIM's window, type 1) brings the next frame in while the
running map keeps its name and its units, so the scene in play is the map's own terrain and every frame the window
holds. Since v0.0.76 a frame the window holds is in play: a target placed there is a target of this scene, walked to
as any other, and the path grid's points there are used. Up to v0.0.76-dev1 only the map's terrain counted, so a point
in the next frame was walked to as one on another map, a walk that ends only at a handoff that never came: leg 6 of
the main quest's first rung stood on its point and stopped `0 from it, in the way: nothing (it is overhead or
underfoot)`, four tries (map vf0930, its terrain ending 44 units short of the point, in cell -1,-6 of the frame vf0931
the window held). A walk toward another map that stands at its point (`dbg goto point`) still ends there, judged by
the point's four checks below, with `no map border crossed, MAP in play` in its done line; one on another floor plans
the way to that floor first (the local route, its height counted), then ends `not reached` by name.

A walk ends at a good place to use the target from, with a clear line to it: the eye within the use reach less 8 units
(the talk reach of 72 for a person or creature; 56 for a door, as the use key reaches a door, up to v0.0.75-dev5 taken
as 48; an object's own use reach, 48 for most), on the level at most 48 units
from a person's or creature's box and 16 less than the use reach from an object's (32 for most, at most 56), and the
view to the aim point tilted at most 89 degrees down or 89 up, the player's own range (80 down and 70 up until
v0.0.76-dev4; up to v0.0.74-dev5 the walk
kept to 70 down and 60 up, and stepped back from a shelf over the head that a player looks up at). A target low on the
floor is thus used from beside it, never from on top of
it: the eye stands some 32 units over the floor, as far as such an object's stop. When the player already stands at
such a place with a clear line, nothing is walked (`reached ...: (in reach where the player stands: no walk)`). Nor is
anything walked or searched, since v0.0.79, when `dbg interact` starts within the use reach and the use key's focus is
the target from there, asked once as the stall below asks it, whatever stands in the line to its aim point (a doorway's
frame before a load door): `reached ...: (in reach where the player stands, D from it, and the use key's focus is it from
here: no walk)`. A person or creature, who may walk on, is still walked to when farther than the walk's own stop. Over
the target or right under it, where the view would tilt further, he takes a step back with the back key until the
place is good (`a step back from ...`; a wall behind ends the run with `blocked`). When no place on the player's level
is within the reach (the target more than about the reach below or above the eye), the run ends with `out of reach`
once the view would tilt past its limit, before he walks onto it (`auto` teleports instead); since v0.0.76 its line
ends with why, `(the stand band on this floor is empty: its aim point 78 above the eye is past the use reach 56 less
its margin 8)`, or the tilt and the reach that close it. A `path` run first walks its route there: the path grid may
climb to a floor the target is used from (below). Stopped against something
within the use reach less 8 with a clear line, the walk has also arrived. It has stalled when it gets no 8 units nearer
for 1.5 seconds, and it ends after 90 seconds. Stalled with something in the line to the aim point (a doorway's frame,
a counter's edge) but within the use reach, the run asks the use key's own focus from where the player stands, the
view turned to the aim point and then to the aim points over its box that the face tries: when that focus is the
target, a player would press the use key there, and so the target is faced and used from there; the done line's route
then says `the walk stopped D from it (in the way: ...) within the use key's reach R, its focus on it from there`.
Otherwise, and beyond the reach, the stall goes on as before, and one line says why the use key was not taken there:
`no use from where the walk stopped: D from it, beyond the use key's reach R for it, so its focus is not asked`, or
`no use from where the walk stopped: D from it within the use key's reach R, the use key's focus from here is not it
(from its aim point: KIND (reference N); from its ...: ...); the line to its aim point meets WHAT S short of it`, each
with the place. The focus is asked in the use key's own order: the opening's own object first (the courtyard barrel
outside the Census and Excise Office in Seyda Neen, whose ring the opening hands out), then the focus of the scene; the
face asks the same, and its use line then says `the focus is it (the opening's own object, which the use key asks
first)`. A line to an object that ends in the object's own collision box (or in the map within that box) meets the
object itself, never something in the way: up to v0.0.75-dev5 the walk to that barrel called the barrel's own box
`func_wall` in its way, 12 units short of the barrel's middle, stopped 32 units from it and ended with `blocked`.
Stalled beside a load door whose use box has a face (a door's slab, at least four times as wide as it is deep) and
whose focus is not the door from there, the walk first goes to the door's front, straight out from the middle of its
face on the player's side (the player's own distance from the face plus 8, at least 24 and at most 40), as a player
lines up with a doorway, once a run, before it goes round: `beside the door, its focus not the door from here: to the
door's front first, N straight out from its use box's middle at local X Y, as a player lines up with a doorway`, then
`at the door's front; on to the door from there` (or `no nearer to the door's front ...`), and the done line's route
says `by the door's front after a stall at its side`. Up to v0.0.75-dev5 such a stop ended with `blocked`: the walk to
the Hall of Wisdom's north canton door in Vivec stopped 36 units from its use box against the east side of the
entrance round it, which stood 23 to 31 units in front of the box in every line from the eye. While the player is
down (knocked down or out in a fight, or
paralysed), the walk, the face and the orbit hold, nothing judged and no aim point tried from the eye near the floor,
and judge afresh once he is up (`the player is down ...: the run waits till he is up`, then `the player is up again
after T s: ...`); down for 60 seconds, the run ends with `interrupted`. A script's message box over the walk (a
tutorial box of the opening, a quest's notice with buttons) holds it the same way, the keys let go, until the box is
answered, as a player reads it and presses its button (a macro's `on messagebox` handler presses it): `a message box
is up while ...: the run waits till it is answered`, then `the message box was answered after T s: ... goes on`, every
clock of the run moved on by the time held, and the done line counts `N message boxes waited for`; a box up for 60
seconds ends the run with `interrupted`. Any other window, the console, another scene or the player's death still ends
the walk with `interrupted`. Attacked on the way (since v0.0.77: an actor fighting the player within the actors
processing range), the walk holds and the player fights back as `dbg fightallhostiles once` fights, then, with `dbg
autorest on`, the walk holds for the rest until healed, then goes on from where he stands, every clock of the run moved
on by the time held and the batch's held while it holds; never on hurt after a rest that cannot heal him (refused,
given up, no health back, or not come in 360 s: `failed: interrupted` with the reason, no leg after it)
(`attacked while ...`, `the fight back is over ...`, `walk resumed after T s
held ...`; [Attacked on the way](WAYPOINT_PATHS.md#attacked-on-the-way-v0077)). While he walks the view stays level: turned
to the point he walks to, never tilted. Then the target is faced, turned and tilted, by the one aim rule of the automated aims (the automated
fight and `dbg aim actor` aim the same way, `engine/aga/src/aw_aimpoint.h`): a person at three quarters of its drawn
height above its feet (33.25 units times its race and sex's height times its own scale: the upper chest, with the
head in the frame; a male wood elf 22.4 units up, a high elf 27.4), a creature at the middle of its drawn body (a
mudcrab low, a cliff racer in flight high), an object at the point of its box nearest the eye, kept 12 units in from
its faces, so a small object at its middle, a tall stone at the eye's height and a stump
sunk in the ground at its rim. The box is measured as `dbg tp id` measures it, indoors and outdoors alike: a hinged
door first by its leaf as it stands now (`its leaf as it stands now`: its model's own bounds turned by its present
pose, the shape the use key's trace meets; since v0.0.76), then the box the use key's focus itself tests (a named
activator's, such as a sign board, a shrine or a bar's hinged flap, and an outdoor container's), then a load door's use
box (its door bank row's box, the one the use key tests for it), then the room's own placement, then the model the
placed list draws for an item. A room's placement box of a hinged door is the square the room keeps round the hinge for
every pose, on both sides of the doorway: up to v0.0.76-dev2 the door was measured by it, so in Andrano Ancestral Tomb
(map `ri8c361151ce`) the wooden door to the skull's room (reference 332329, its leaf x 624..656, y 1215..1217 round
its hinge at local 656 1217 3312) was judged 0 from the eye from beside the doorway, at local 678 1243 3328, inside
that square, and aimed at over the square instead of the leaf (`DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74`). Only an
object with none of these is
aimed at its placed point, and the line says so and why. Aimed at its placed point, a load door set deep in its
doorway could not be reached: outside Andrano Ancestral Tomb the doorway held the walk 42 units from the door's middle
while the use key took the door from 50, so `auto` teleported (`INTERACT-AIMS-UNMEASURED-PLACED-POINT-74`). The reach
is measured where the line from the eye enters that box, as the focus measures it: the walk, the face and `dbg tp id`
give the same number, whichever crosshair point the face tries (up to v0.0.74-dev5 the face measured to the point it
tried last, so a door 16 units from the eye was called 49 away, out of reach). The view rests there for at least three
frames and a quarter of a second, so that the game's focus is worked out from it. When the focus is not the target,
the crosshair is moved over what shows of
a measured object, as a player does, each point resting the same time: the middle of the side facing the player, the
near corner, the other near side and the top; the run fails only when none of them gives it the focus, and says how
many points were tried. A hinged door that is the target itself and has no box of its own (aimed at its placed point,
the foot of its hinge) gets the crosshair positions a door in the walk's way is tried at: from the level view toward
that point, turned up to 45 degrees either way and tilted up to 20 degrees down or 10 up, twelve in all, each resting
the same time, and it is used only once the focus is that door (`the crosshair on the door at position N of 12` in the
use line; a failure says `its placed point and N crosshair positions on the door tried`). Its distance stays the one
to its placed point. Up to v0.0.75-dev5 the face looked 62 degrees down at the hinge's foot of the census office's
hall door in Seyda Neen, the focus there was nothing and the use was refused. People, creatures, load doors and every
other object keep their own aim points.

While the player's own Telekinesis runs, the use reach in all of this is the longer one the use key has then: his own
reach plus the effect's feet (22 game units a foot, a quarter of that in map units), for objects, hinged doors and locked
or trapped load doors, never for a person, a creature or an open way, as the game's own focus gives it. The walk still
goes as near as without the effect; what changes is that a target he cannot come nearer to is asked for and used from
where he stands. The run says so once: `the player's Telekinesis is running: the use reach 75 is his own 48 and 27
through it`. The effect is only read, never cast. Up to v0.0.75-dev12 the reach left it out, so a book 60 above the eye
ended with `out of reach` where the use key could take it (`DBG-INTERACT-REACH-IGNORES-TELEKINESIS-75`).

When the focus is still not an object's after those points, `interact` (and `goto ... auto`, which then reads the
focus too before it ends) goes round it, as a player steps round a shelf or a table to find the angle the crosshair
needs: the orbit, on unless the word `noorbit` is given, for an object the use key's focus can hold (not a person,
creature or door). Round the object's middle it takes rings within the good places of the rule above: the first where
the face stood, then further out, where the view to it is shallower, then nearer in, never closer than the player's
box beside the object's. On a ring it stops at a stand every 30 degrees: first where it is, then one stand to the side
whose first stand gives the focus or the clearer line to the object's middle (the right on a tie), then round the
other way, until it has been once round or the strafe is stopped both ways. It moves from stand to stand by the
player's own forward and strafe keys, the view held on the object's middle, turned and tilted, up as well as down, and
reads the focus on the way. At each stand it rests the crosshair, as the face does, on the object's middle, on the
four points over its box, and two degrees above, below, left and right of its middle. Where the object lies lower
than the standing eye it then presses the player's sneak key and does the same crouched: the view is drawn from a
lower eye while the player sneaks, and since v0.0.74 the use key's focus looks from that eye too (before, it always
looked from the standing eye, so crouching changed nothing it saw). It stands up again before the next strafe. Each
crosshair position tried is a line (`orbit stand ...`): the stand and its ring, standing or crouched, where the
crosshair was, the facing and tilt, and what the focus was (and what the line to the object meets). Where the focus
is the object, the face holds the view there and uses it; the done line's route then names the stand. The orbit ends
after 180 seconds at most; a run that never finds the focus fails with the face's reason and how far the orbit went.
The stance the player had is put back at every end. A macro that may need the orbit waits longer than the 120 seconds
below, `timeout 300`.

Since v0.0.75 the face says once a run, when it first reads the focus, where the target is from the eye: its aim
point above or below the eye by how much (level within 8 units), its distance from the eye against the use key's reach
for it, and whether it is in view, that is whether the view tilts to it within its range (89 degrees up, 89 down) and
the line from the eye is clear, or what that line meets and how far short of it (`interact: at ID: its aim point 41
above the eye, 60 from the eye, within the use reach 72; in view (...); at PLACE`). When none of the ways above gives
the use key's focus on the target, the run prints one more line just before its done line: `interact: UNREACHABLE:
ID (KIND, reference R): ` the same height words, then every way tried in their order (the crosshair points over its
box or its placed point, a person's heights, a hinged door's positions, the view's tilt, the step back, the focus asked where the walk
stopped short, the orbit with its rings, stands, crosshair positions and stances, or why there was none, the half round
of a person or a door, the jump or why there was none, the player's own magic with what became of each effect that
serves) and the place, ending `never a pass`. A target that no place on the player's level reaches has the line too,
`tried: no place on this level within the use reach`, and so has one the straight walk stopped short of, `tried: the
walk, which stopped 96 from it`. The done line's own words (`out of reach`, `blocked`, `refused`) stay as before. Up to v0.0.75-dev12 a failed run named only what the focus was and the aim points; whether the tilt, a
step back or the orbit had been tried was in earlier lines or nowhere.

A person's other heights (`dbg npcaim on|off|status`, since v0.0.75). `dbg interact` looks at a person at 0.75 of the
drawn height above the feet, the one aim point of every automated aim. When the use key's focus is not that person from
there (a counter, a table or someone else before the chest), it looks at 0.83 of the same height, then 0.90, then 0.70,
and reads the focus at each; the height is worked out again every frame, so it follows a person who walks. The half
round below does the same at each of its stands. The line of the use names the height that gave the focus. `on` is the
default and `off` keeps the one aim point; `true` and `1`, `false` and `0` are the same words, and `status` or nothing
says the setting now. A run already going keeps the setting it started with, and nothing saves it. A creature is looked
at in the middle of its drawn body alone, and the automated fights and `aw_aim` keep the one aim point.

The half round (since v0.0.75) is what a person or a door has in place of the orbit, which goes round objects only: when
someone or something stands between, `dbg interact` strafes round the target at the distance it stood at, the view held
on it, to three stands 30 degrees apart on the right and then three on the left, and reads the use key's focus on the
way and at each stand (over a door the crosshair takes the face's positions there). Where the focus is the target, the
player stops, the face reads it again and uses it; when it did not hold, the round goes on. A side ends where something
stops the strafe, named in its line, and never counts as a stand. It ends after 60 seconds at most. It is not made with
`noorbit`, past the use reach (going round brings nothing nearer) or right over or under the target. Up to
v0.0.75-dev12 such a run was refused from the one spot it stood on.

The jump (`dbg interact ... jump`, since v0.0.75) comes last of the player's keys, after the orbit, and only for a
target above the eye: a book on a high shelf, a person on the floor above. The run presses the player's own jump key
where it stands, holds the view on the aim point and reads the use key's focus every frame in the air; on the target,
it uses it there and then (the send check below reads the focus once more). Landed without it, a line tells the
jump: how far the feet rose, the fatigue before and after, and what the focus was at the top. Two jumps at most, never
a velocity of the debug tool's own: the game's jump rules make it. No jump is made, and the UNREACHABLE line says why,
when the target is not above the eye, when the player is not on the ground, is crouched, or carries over his limit,
when less than 16 units above his head are clear, or while superspeed or noclip is on (a jump then is no player's). A
jump costs fatigue and trains Acrobatics, as a player's does, so it is asked for by its word, never assumed.

The player's own magic (`dbg interact ... magic WORD`, since v0.0.75) comes last of all, before a teleport of `auto` or
of the assisted lane, and only where an effect serves the target. Telekinesis, for an object, a hinged door or a locked
load door in plain sight past the use reach (a cup across a gap, where the walk stops). Levitate, for a target above
the eye that is out of reach or behind the edge it stands on, and for one the walk to it stops short of: the run then
flies to it as `fly` does, and the face looks from there. With `jump`, Feather when his
load is what kept him from jumping, and Jump when his two jumps were too low: two more, higher ones. Each is tried
once a run. Which one it may use is the word's:

| Word | What the run may use |
|---|---|
| `magic active` (the default) | Only an effect that already runs on him, whoever cast it. A run takes the longer reach of his Telekinesis as before, and flies to a target above that it cannot reach when he levitates; it casts, drinks and spends nothing |
| `magic NAME` (up to three times) | Only the spells, magic items, scrolls and potions named, by name or record id (quoted when it has spaces), in that order; the last one of a kind too |
| `magic any` | Whatever he has: a known or made spell he has the magicka for, a power not used today, a carried item with the charge, a scroll, a potion. Kept back: a quarter of his full magicka, the last scroll or potion of a kind, and everything while he is under a quarter of his health |

What he has is read from the sheet and the things he carries at that moment, and it is used as a player uses it: the
spell, item or scroll is selected in the Magic window, the hands are raised for magic, the attack key is pressed once,
and the game's own rules roll the chance and take the magicka, the charge or the scroll; a potion is drunk from the
Inventory. Nothing is given to him and no effect is added by the debug tool. A cast that fails is tried up to three
times, and for one effect a run uses five things at most in 45 seconds; it counts only when the effect is on him, and more of it than
before. Then the spell or item that was selected and the hands are put back as they were. Something that also recalls
or marks a place is never used. Each use is a line with what it cost (`own magic: the spell Levitate (cost 15 of 60
magicka) cast, try 1 of it, magicka 60 -> 45`), a refusal is a line with its reason, and the done line's route names
it. The use itself is still the face's: without the use key's focus on the target nothing is used.

With `fly`, only Levitate is used, at the start, when the player does not levitate yet. When a target above is far off
and he has something for it, the run first walks nearer on the level, so that the effect is not spent on the way. A
flight ends at the target, so he stays in the air until the Levitate ends or he goes down; a macro that goes on from a
ledge should walk him onto it first. Fortify Acrobatics is not used, though it raises a jump: the game's Scroll of
Icarian Flight gives 1000 points of it for 7 seconds, and the landing after them kills. Up to v0.0.75-dev12 a target on
a ledge above ended with `out of reach` whatever magic the player had.

The use key's command the face sends runs at the start of the next frame, after the world has moved once more. Since
v0.0.75 the use key's own handler then reads the run's scene, the game's keys and the focus again before it takes
anything: when the scene changed (a load, or the Debug Gym visit ended), a window or the console has the keys, or the
focus is no longer the target (someone stepped in front), the key is dropped and the run ends `failed: refused: ID the
use key was not sent: WHY; the use key's focus then: FOCUS`. Before, a load that came between was watched as the
use's outcome and could be told as `door used`. A player's own key is read the same way only in that one frame.

A `path` walk goes to each grid point by the same keys with the view turned to the point, and counts it by four
checks (since v0.0.75). In reach: within 1.2 times the player's half width and two frames of his step on the level (a
frame counted at most a tenth of a second, at least 8 units), or the frame's move passed within 1.2 half widths of
it, and within the box's height of it (and what a walkable slope rises over the distance). His state fits what the
point expects: on the ground, on a slope or wading for a point on land; swimming, in the air, walking on the water,
held by a load or an arrival, or stuck in a wall never counts there. His floor is the point's: probed from the point
down and walked to from where he stands by his own movement, only once everything else passed, the answer kept until
he moves 8 units. And progress: short of the point itself (more than 8 units from it), it counts only
when the player's box can go straight on to the next point from where he stands; otherwise he walks on to the
point (the original's points stand round counters, tables and corners, and from a slow frame's reach the straight
line on can cross them). A stall, a time held there or being near it is never by itself a point reached: up to
v0.0.75-dev12 a point within reach counted after a second with no nearer step, and in the water under Wolverine
Hall's dock in Sadrith Mora the dock's grid point was counted from below. A point not counted where the player stands
is said once, with the evidence (`goto: sanity: warning: ...`, below), and the stall that follows goes to the
recovery below; when that is spent the run ends naming why that place did not count (a swimmer under a dock: no way
out of the water here). A point with no floor at its own height, while the player's floor reaches its place,
counts with a warning: the grid's heights are not always the floor's. A plan whose first point the player cannot
start from as planned says so first (he swims, or the point is higher over his feet than a step and the slope give);
its first point is left out only while he walks, never from the water or the air, and is never counted as walked.
The cost: the flags and two content looks each frame, no trace; the way on is one box sweep, in reach only, as
before; the probe is at most 2 box traces down and 3 for each 8 units of the walk onto it, once a point (kept until
he moves 8 units); a warning line adds two traces, once a point and reason; nothing is allocated. Not yet measured
on the Amiga. A person or creature that is not fighting the player and would meet
him within 2 seconds (looked for within 50 units, the full turn within 25; the original game's rule for its own
people) is passed by turning the move aside with the strafe key, never backward, at the same speed; a body is
passed with half the turn, and the target itself is never stepped round. A stretch that gets no 8 units nearer for
1.5 seconds is walked round by a local route to its point (below; up to v0.0.75-dev12 it was gone round once,
forward and to the side the player's box could move to, judged by one level sweep, the right first even when both
were shut); when it stalls again, the route is planned again without that link, that way only (a wall can be met from one
side alone), from the link's first grid point, as a player takes another way (four such links in a run at most). When
no other way is left, when the new plan no longer reaches the grid point nearest the target (which the plan before it
reached: the left-out link was the only way there), or the stall is on the way to the route's first point, the run ends with `blocked`, naming the
link (its two grid points), what is in the way and the place (`auto` teleports from there). When what stands in the way is a person or creature that is not
fighting the player (a wanderer whose spot lies on the only link on, as in the Hall of Wisdom in Vivec), the sides
are judged past it, by the walls and fixed shapes, away from it first, and a stall after going round is waited out
as a player would: a step back with the back key for half a second, then no key, until it is off the way or has
moved 8 units, for 8 seconds at most; then the walk goes on and may go round it again. Three such waits at one
point at most, then `blocked` by name as before. Each stretch ends after 90 seconds.
What a stall names (WHAT in its lines): a hinged door by its name, reference, pose and lock; a person or creature by
its id; the map (`the map (a wall or a fixed shape)`) or an entity the player's box meets 24 units on. When that box
sweeps ahead clear, the ground ahead is judged by the player's own step rule, the local route's (since v0.0.76, each
of 3 steps of 8 units a floor probe and up to two sweeps), and named: `a slope too steep to walk (its floor steeper
than the walkable 46.4 degrees)`, `a step too high (a rise past the step's 8.5 units and the walkable slope)`, `a drop
(no floor ahead within a step and the walkable slope)`, `water ahead (the box's middle under its surface there)`, `the
ground ahead, not loaded yet`, or the map or a shape met a step up (`the map, met a step up on the ground ahead`); only
a way that rule walks reads `nothing in the box's way, and the ground ahead walkable by the player's step rule (the
controls held, or someone moving)`. Up to v0.0.76-dev1 every such stall read `nothing in the box's way (a step too
high, a slope, or the controls held)`, whichever it was. The target straight over or under the player reads `nothing
(it is overhead or underfoot)`.

The local route (since v0.0.75) is how a `path` run walks every way the grid's links do not cover: to the grid
route's first point, from its last point to the target, toward a target nearer than the grid's points, toward one
with no grid on the way, and round a stall. Before it is walked, the way is searched on a lattice of points round
the player (48 by 48 points 8 units apart, 376 units a side; with no way there 72 by 72, then 64 by 64 points 16
apart, 1,008 units a side; since v0.0.77 the 72 by 72 one only when the 48 by 48 plan met its edge or its target
lay past it, since inside the edge it expands the same points again, else straight to the 64 by 64 one, and the
line says `the 72 by 72 lattice skipped`), each step between two points judged by the player's own movement: the box dropped at
the next point to find its floor, a rise within the move's step height (8.5) or the steepest floor it walks (46.4
degrees), that floor no steeper, not under water, the box carried level from the one point to the other without
meeting anything (the map's ground and walls, rocks, tree trunks, posts and their ropes, a placed model's hull);
a diagonal step needs both its side steps open. Since v0.0.76 a rise past the step height between two points is taken
only as the step move takes it: the box is dropped between them, each half judged again down to a quarter of a
unit, and a rise past the step height within that is a lip the walk does not climb, so the step is refused; a step
that rises more than the walkable slope over its run (a slope, then a lip within the step height) is taken only where
every floor between is walkable. Up to v0.0.76-dev3 a step was judged by its two ends alone: in Arkngthand's Hall of
Centrifuge the plan led from the ramp onto the Dwemer bridge over a lip of 8.52 to 10.89 units that the walk then
refused, and missed the way up the ramp's slope where the lip lies within the step height. The land comes before an object's top (since v0.0.76): in the
open world a step onto a rock's, a roof's or a platform's top instead of the land costs twice its run more, and a
plan that finds only part of the way ends on the land rather than on an object's top (128 units' worth). Off the
path grid the way keeps to the land and goes round the rocks in it; it crosses an object where the land offers no
way (a dock, a bridge) or the target is on it. Up to v0.0.76-dev3 the search took a walkable rock side like the
land: from Seyda Neen to the crossroads signpost east of it, the walk without road points went up the big rock east
of the town and ended its plans on its top, with no way on toward the signpost; now it goes round the rock's west
foot and on south of it, as the road does. The way found may lead away from the target first (out of a U of
rocks, round a fence's end). When the target lies beyond the lattice, the plan walks the part of the way it
found, and the next plan is searched from its end while the player walks. The search takes at most 16 probes a
frame (the player stands still while the first plan of a stretch is searched) and 3,000 a plan on the lattices 8
apart; on the 64 by 64 one, since v0.0.77, 8 for each of its points (32,768, 2,048 frames), enough to search all of
it (up to v0.0.77-dev2 every plan stopped at 3,000, about 300 of its 4,096 points looked at, and said `no way`: beside
Balmora's strider port, a drawn point 32 units away on the port's top, its way up the ramp round the port about 1,000
units long, ended a walk so; searched to its end, it is found in 19,480 probes). A step's rise is not swept again
where the box was already dropped through that height at the lower point. A plan cut at its limit says `search
budget spent` in its line and in the run's end (`the local route's search budget spent: no way to TARGET found in T
probes on its widest lattice (..., E of its 4096 points expanded)`), apart from a lattice searched to its end with no
way (`... searched to its end`). The route is
walked with the forward key, the view on a point 12 units on along it, judged by the way made along the route
(a way round counts as progress); at a turn sharper than a right angle the walk takes the next stretch once the
player is nearer it than the one he is on (since v0.0.76; before, the view point lay on the next stretch short of
the corner, and he walked to it and was held there until the stall); 24 units off its line, it is planned again from where the player stands. A
stall on it (no way made along it for 1.5 seconds) is remembered as a failed approach, the place and the way the
player faced (a person's or creature's for 8 seconds, the map's while the scene lasts): no later plan takes that
step in that heading again, while the same place from another side stays open; then the way is planned again
from where he stands, 8 times at most. What stopped an earlier walk may be gone when the next one starts: a walk that
finds no way to its goal forgets the stops of the walks before it, its own not, and plans once more (since v0.0.79; a
route of points or a waypoint file is one walk, with its FIND and USE lines;
before, one stop in a narrow doorway closed it for the rest of the visit; the line says `an earlier walk here stopped
at N places: no longer left out, planned again`). A grid route is weighed against the local route over the whole way left:
the grid's length with the ways to its first point and from its last one, against the length the local route
checked and its estimate of the rest; never against the straight line. A local route to a person or creature that
ends where a floor or a wall hides it gives way to the grid route when that one ends better: in its sight, or on its
floor when the local route does not (since v0.0.78). A person or creature that walks on while the
way to it is walked is planned to again where it stands now, once it is more than the walk's stop (48) from where
the way was planned to, its height counted, 8 times a run at most (since v0.0.78; the line says `has walked on`):
the last piece and a plan after a stall no longer go to where it stood before. The local route plans on the player's own
floor and ends on the level within the walk's stop of a person, a creature or a target without a measured box, and
within the use reach less its margin of a measured object's box (since v0.0.76: at the height of the box's point
nearest the eye, never nearer than the walk's stop; a stall's way round keeps the stop); from there the walk goes
on as every walk does and ends where the target is in reach. A load door's use box can lie behind its doorway,
further than the walk's stop from every place the player can stand: the Lower Waistworks door of Vivec's Foreign
Quarter, 35 behind the canton's entrance piece, had no way on any lattice from v0.0.75-dev12 to v0.0.76-dev2, and
the walk ended `blocked` in front of it. The route's height is not counted; so when no place on his
floor can use the target (its stand band there empty: the aim point past the use reach above or below the eye, or the
view's 89 degrees up and 89 down meeting the reach nowhere) and a place on the floor of the grid route's last point
can, the grid route is kept and no local route is weighed against it (since v0.0.76:
`path: the stand band on this floor is empty: ...; from the grid route's last point (POINT), F above this floor, its
aim point is H above the eye there and a place on that floor is within the use reach R of it with the view tilted at
most 89 down or 89 up: the grid route to that floor, never a local route on this one`). The prison
ship's hatch at the opening is that case: it is opened from the landing at the top of the stairs, the view turned and
tilted up onto it as a player looks up at it; from v0.0.75-dev12 to v0.0.76-dev1 a local route under it on the hold's
floor, 78 below it with the deck between, was weighed shorter and taken, and the run ended `out of reach`. A plan with no way on its widest lattice
first backs the player out of the pocket he is in along his own trail (since v0.0.77, below), then goes back to the
grid route when there is one, else the run ends `blocked`, naming the lattice, the area searched
and what closed its steps (`steep`, `solid`, `drop`, `rise`, `water`, `not loaded`, `failed before`, `corner`, `too
deep to fall`, `outside the corridor`) and what it met. A hinged door is not seen by the search: it is met when the walk stops at it (above). A room without a
path grid still ends the run with `no route` (`auto` teleports). A plan's route, and a back-out's way back (below),
is walked to its end: on its last stretch, within 4 units of its last point on the level or past it by at most 8 (a
long frame's move that passes within 4 of it counts too), never anywhere within a route point's reach of it (since
v0.0.77; up to v0.0.77-dev2 that reach, about 51 at a run, was wider than many routes, and back-outs of 26 to 46 units
and a plan of 85 round a fort's wall were counted walked a few units from where they began). The way to a drop's top
keeps its own end. A route lost before its end ends the run `blocked`. After a map border's handoff nothing of the
old map's local route is carried over (its goal, the grid route to fall back on, a plan searched ahead, a back-out:
since v0.0.77; up to v0.0.77-dev2 a stall after the handoff could plan to the old map's local place of the target,
thousands of units off). Each plan gives a line; its middle (`round local X Y Z`) is the lattice point it starts from
(since v0.0.77; before, a point half a step south-west of it). A plan with no way, or one stopped at its probe limit
(3,000 on the lattices 8 apart, 32,768 on the widest), says why it stopped (`at the probe limit`, or `with its queue empty`: no point left to expand), how near the goal the
nearest point it reached is, and whether a step was tried off the lattice's edge; a second line gives that point and
its eight steps from east round to south-east: `+` open, `?` not tried, `-` closed from the other side, a digit the
kind that closed it from there (1 solid, 2 steep, 3 drop, 4 rise, 5 water, 6 not loaded, 7 failed before, 8 corner, 9
too deep to fall, `a` outside the corridor). These two are words only: no plan is decided by them.

```
goto: path: local plan N (WHY), lattice S by S points P apart round local X Y Z, toward TARGET at local X Y Z, D away within R: found, K route points, L units of it checked; T probes in N frames, E points expanded, F stood on; steps closed: steep A solid B; met: the map, NAME
goto: path: local plan N (WHY), lattice 48 by 48 points 8 apart ...: search budget spent, no way found, 0 route points, 0 units of it checked, stopped at the probe limit, nearest 24, edge no; 3000 probes in 182 frames (the plan's limit of 3000), 491 of the lattice's 2304 points expanded, S stood on; steps closed: solid A corner B; met: NAME
goto: path: local plan N stopped at the probe limit after T probes over F frames, the lattice's edge not reached; the popped point nearest the goal at local X Y Z, 24.0 from it (32.0 at the start, within 16.0 ends it), its steps E NE N NW W SW S SE CCCCCCCC
goto: path: the 72 by 72 lattice skipped, it would search the same points again (this plan met no edge of its lattice, the goal inside it); next the 64 by 64 one, points 16 apart
goto: path: local plan N (WHY), lattice 64 by 64 points 16 apart ...: no way, 0 route points, 0 units of it checked, stopped with its queue empty, nearest 32, edge yes; T probes in F frames, E points expanded, S stood on; steps closed: solid A; met: NAME
goto: path: the grid route, G by estimate (to its first point, along it, on to the target), against the checked way: the local route
goto: no nearer for a second and a half, in the way: WHAT; this approach (heading NE 045) remembered as failed; a local route round it (stall 1 of 8); at PLACE
goto: path: local route walked toward ID; at PLACE
goto: done: reached: ...; route grid, K of N points walked, ..., local route: P plans (T probes, F frames with the keys let go), R re-plans, A failed approaches remembered
```

Backing out of a pocket (since v0.0.77). A walk can end up where no step from the player's place is open: between a
house wall and a hillside too steep to walk, every lattice step meets one or the other, and no plan on any lattice
finds a way (the main quest's first rung ended so in Balmora in v0.0.76: one point expanded, none stood on). While a
run walks, the places he stands on are kept as his trail, one each 16 units on the level, the newest 32, for the
scene in play (over the runs of a road's points; a new scene or New Game starts it again, and a place more than 128
from the newest starts a new one). With no way on the widest lattice the walk backs out along it: the trail walked
back newest point first, each step judged by the same rule as the plans' (on the straight line to the point, the box
dropped and swept), and at each point at least 24 from where he was held the other ways looked at, 32 along each of
the eight headings that are not the trail's own way in or on back (more than 50 degrees off it). The first point with
another way open is where the back-out ends. When the probes find his box inside something where he is held (the walk
can leave it a few units into a rock or the ground at a slope's foot), the way back starts from the first place clear
of it in the order the player's own unstick tries them (up to 17 units higher, a unit to either side), one probe each;
up to v0.0.77-dev3 it was judged from inside, and its first step closed 0 units back. The way back is found with the keys let go (16 probes a frame, 1,500 at
most), then walked by the forward key with the view on a point 12 ahead along it, never a teleport; there the way into
the pocket is remembered as failed (up to three approaches: at that point and at the trail points next to it on the
way in), the trail is cut there, and the next plan to the same goal is made from where he stands. Three back-outs a
run at most. A back-out that cannot get him out says why, and the run goes on as before (the grid route, else
`blocked`, its line ending with that reason): the way back is closed (he came in down a slope too steep to climb or
off a ledge), the trail was walked back to its end with no other way open from any of its points, its probes ran
out, or there is no trail in this scene (or none to walk: a trail whose points all lie within a step of where he is
held is said as no trail to back out along, since v0.0.77; up to v0.0.77-dev2 it read as walked back over all of
it, 0 units). The lines:

```
goto: path: no way on from here: backing out of a pocket along his own trail, D units back over K of its points to local X Y Z, where another way is open (heading NW 135); back-out 1 of at most 3 a run; at PLACE
goto: path: backed out of a pocket: from local X Y Z, now D from there on the level; the way into it remembered as failed (3 approaches); back-out 1 of at most 3 a run; at PLACE; planned again from here
goto: path: no way out of the pocket along his own trail (T probes, D units back): the way back closed D units back, at local X Y Z: steep (the ground); at PLACE
goto: done: failed: blocked: no way to TARGET within the local route's lattices (the widest 64 by 64 points 16 apart, 1008 units a side, searched to its end) round local X Y Z: ...; back-out 1 of at most 3 a run along his own trail: WHY
goto: done: failed: blocked: the local route's search budget spent: no way to TARGET found in T probes on its widest lattice (64 by 64 points 16 apart, 1008 units a side, E of its 4096 points expanded) round local X Y Z: ...
goto: done: failed: blocked: no way to TARGET within the local route's lattices (...): ...; the 3 back-outs a run along his own trail spent
```

Drops to a floor below (since v0.0.76). When no place on the player's floor can use the target and it lies below
him (a door or an object; with `dbg goto point`, a point on another floor below), the local route also takes drops:
a step whose floor probe finds no floor within a step's height is probed again further down, and a walkable floor
there, out of water, no deeper than the fall the player survives makes a drop step, one way, down only. That fall is
judged by the game's own fall damage (the original's settings, as the engine applies it on landing): nothing below
400 original units (100 map units); past that it grows with the height beyond 400 less 1.5 times Acrobatics and the
Jump effect, less for a high Acrobatics and for a rested character. The deepest fall whose landing leaves him at
least 1 health is the most a plan takes (no limit in god mode, which takes no fall damage). A drop costs its run, its height and 64 more, so a stair near by is taken instead. The plan ends on the
floor the target is used from (the eye heights where the view's tilt and the use reach meet its box), reached by a
drop or a stair. The walk follows the route to the drop's top, walks on toward its landing with the forward key until
the player leaves the ground, keeps the key held until he is over the landing, lets go (he falls straight down), and
plans on from where he lands, with his health then; never a teleport, a levitation or any move but the keys. A step
off that does not leave the ground (a rail, a lip) is remembered as a failed approach and planned again from there.
At most 4 drops a run. When every way down is a fall deeper than he survives, the shallowest is named with what its
landing would cost, and the run ends `blocked` or `out of reach` with that refusal. A waypoint walk (its points on
the ground) takes drops from its first plan to a point whose floor lies more than a step below the player and lower
than the steepest walkable slope reaches from where he stands, to within a step of that floor (since v0.0.77; up to
v0.0.77-dev3 such a walk never took them, and a point 90 under a raised floor's edge was never reached). In a plan
with drops a floor too steep to stand on (steeper than about 46 degrees) is slid down: a step onto it no higher than
the player, on down it, onto a walkable floor at its foot, the fall counted at the landing from where he last stood;
such a slope is never climbed, and a place on it ends no plan (nobody stands there). The floor probe also tries a lower top where the room above
the box is low (a beam 7 over the box closed such steps as `solid` up to v0.0.76-dev2, the main quest's Hall of Fyr
included, every plan). The lines:

```
goto: path: the stand band on this floor is empty: ...: the local route takes drops, stepping off a ledge as the player does, to the floor where the box's middle stands at LO to HI (he stands at Z); a fall of at most M (N of the original's): the deepest whose landing leaves him at least 1 health
goto: path: the drop: from local X Y Z to local X Y Z, D down (N of the original's), after K points of the route: its landing costs H of his HP health; then planned on from where he lands
goto: path: at the drop's top, local X Y Z (D from it on the level): walking off the ledge toward its landing at local X Y Z; at PLACE
goto: path: stepped off the ledge D from the drop's top on the level, H over its landing; at PLACE
goto: path: landed D below where he stepped off (N of the original's), E from the landing planned on the level and F above it, health H1 to H2; drop 1 of at most 4 a run; at PLACE; planned on from here
goto: done: failed: blocked: no way to ...; refused: the way down by a drop of D (N of the original's), the shallowest found: its landing would cost C of his H health, and a fall of M at most leaves him 1
```

Ledges beside the way (since v0.0.79). The steps of a plan are judged at the lattice's points, 8 or 16 units apart, so a
narrow strip between two good points was not seen. In Arkngthand's Hall of Centrifuge such a strip, 8 units wide and too
steep to stand on, runs along the ramp's edge with nothing under its far side: the route's turn crossed its corner and
the player slid off and fell. A plan's route is now looked at every 2 units, its turns with a margin, wherever a point
beside it was found too steep, for a ledge: a place with no floor within 64 units under it, or one too steep to stand on
with no floor beside it. A step over one is closed and the way searched again, at most 12 times a plan; when that leaves
no way, or a shorter one, the plan is the one there was, so a walk is never refused for a ledge. While he walks, a turn
that would be cut over a ledge is taken closer to the route instead; so is the way back to the route after a fight that
led him off it. A point (`dbg goto point`) on the floor under a landing is not walked to over the landing's edge: a
local plan that ends on another floor than the point loses to the grid route that ends on the point's own (planned again
from where he stands when none was waiting, at most twice a run), and a ledge on the straight last stretch to a point
ends that stretch, and the way is planned again with the point's height counted. A walk to a point below that finds itself
in a place with no way out on foot (every lattice searched to its end, none met its edge, and no way back along the
player's own trail) takes the way down by drops, within the fall he survives: a fight in that hall had taken him off the
ramp's side into such a pocket. Drops, slides and swims, taken on
purpose, are left as they are, and where nothing beside the way is too steep nothing is looked at.

Swims and the leg's corridor, for waypoint walks on the ground (since v0.0.77; [Waypoint paths](WAYPOINT_PATHS.md#following-the-ground)).
To a waypoint on the water, or while the player is in the water, the local route swims: a step whose floor probe
finds water where the player's box would stand, or no floor within a step, is swum when the box's middle and the point
of his feet (15.625 under it: the box's bottom plus one, where the game's water check looks first) are in water
(water or slime, never lava) at the swim height: one unit under the surface, his own height when the plan starts in
the water, or the bed's where it lies higher. The floor probe's own liquid (water, slime and lava alike) never swims a
step by itself: halfway along a swimmer's step it carries the step only where the same water check passes, at the
higher of that floor and the lower end's height. Swum steps rise and fall within a step, as the walk takes them; off a
dock or a ledge down into the water is one step, one way (the box swept off the edge at the dock's height, then down
the column the floor probe dropped it through), with no fall limit (a landing in water costs no health). A swum step
costs 1.5 times its run, the time it takes. A swum point is never a drop's top or landing, and the route keeps the
shore's points (it is not straightened from the land across into the water). Up to v0.0.77-dev5 those steps were
closed as `water` or `drop`, and the walks from a dock to the sea stopped at its edge. The search of a waypoint walk's
plan to its point is constrained to 64 (256 of the original's) either side of the leg's line as drawn, from the point
before to that one: a step to a place farther off, and no nearer than the place it is taken from, is closed as
`outside the corridor` without a probe. The band bounds the plan's points (the box's middle at each), not the walk
between them, and no other plan has it (a path grid's legs, the recovery's). With no way inside it, the blocked line
names first what is in the way at the plan's point nearest the target: the step from there most toward it that
something closed, an object first, else the kind of ground; then where that step ends, and the band. In an exterior
the object is the placement a ray along that step meets (its model's name, reference, model id and place), always
said `(a candidate)`: a placed model collides as the map, so the probe that closed the step names no placement, and the
ray picks among the placements alone, so the one it names may lie behind the land or another obstruction that stopped
the box. An entity the closing probe met (a door, a brush model) is named without it. The object's words come first so
that the read-back's cut to 200 characters keeps them. The plan line gives its swims and its corridor. The lines:

```
goto: path: local plan N (WHY), lattice S by S points P apart round local X Y Z, toward TARGET at local X Y Z, D away within R: found, K route points, L units of it checked; T probes in N frames, E points expanded, F stood on; steps closed: drop A; swims at Z: S steps open, 1 into the water
goto: path: local plan N (WHY), ...: no way, ...; steps closed: solid A corner B outside the corridor C; searched within 64 of the leg's drawn line; met: the map
goto: done: failed: blocked: point X Y Z (waypoint N of M) in the way: MODEL (reference R, model M) at local X Y Z, the step closed at local X Y Z (global X Y Z); the local route searched only within 64 of the leg's drawn line (from local X Y to X Y), N steps closed at that edge; no way to TARGET within the local route's lattices (the widest 64 by 64 points 16 apart, 1008 units a side, searched to its end) round local X Y Z: ...
```

Since v0.0.75 a hinged door that stops a walk is met as a player meets one, on a `path` walk or a straight one: it is
named by its name, reference, pose and lock, never as the map (a room's door is part of its map, with no entity of its
own). Shut or closing, when the player's use gets through its lock (not locked, or its key carried, god mode or vanish)
and it has no armed trap, the crosshair is moved over it until the use key's focus is that door (12 positions at most,
the view resting on each as for the face), the use key's own command is pressed, the back key is held while the door
holds against the player in its swing, and the walk goes on once it stands open; three uses at most (a trap or a
script may take one). Locked to the player, or trapped, the walk stops there with `blocked`, the door named with its
lock level and key; `auto` goes on to its teleport as for any stop. An open door in the way is gone round like
anything else, and the target itself is never taken for a door in the way. The rule is the one OpenMW's actors follow
for the doors on their way (a door that is still, with neither a trap nor a lock, or with its key carried).

`interact` then reads the focus, the one the title and the use key go by. Only when it is the target (that person or
creature; for an object or a door, that placed reference) is the use key's own command run, pressed and
released, so every lock, every refusal and the scripts' OnActivate act as they do for the key. For the next 4 seconds
the game is watched: another scene in play, a window (dialogue, container, book, message box), the target's item
count, the scripted objects that moved, and a hinged door's pose. A window ends the watch at once; another scene
and the other changes end it three quarters of a second after the first change.

Every line starts with `goto:` or `interact:`, and the run's last line is always the `done` line:

```
goto: start: KIND ID, reference R, LAYER, map M (Interior) at X Y Z; by WAY
goto: walk to ID from PLACE
goto: a step back from ID: from here the view to it tilts past 89 down or 89 up (D from it on the level, its aim point H below the eye); at PLACE
goto: path: planned to its use box's middle, D from its placed point: the door the use key takes
goto: path: grid route, N points over C cells from X,Y to X,Y (S seams between them), L units of grid from cell X,Y point P (D from the player) to cell X,Y point P (D from the target)
goto: point K of N (cell X,Y point P, over the cell border) at local X Y Z
goto: point K of N (the room's point P) D away, within reach, but the way on to the next point is not in sight from here: on to the point itself; at PLACE
goto: sanity: warning: the plan's first point (cell X,Y point P) is H above the player's feet, D away on the level, the player is SWIMMING: it counts only on its own floor
goto: sanity: warning: point K of N (cell X,Y point P) expects WALKABLE, the player is SWIMMING, in flat reach yes, at its height yes, on its surface not probed, credited no: the player swims, the point is above him: not out of the water yet: recover or replan; the point local X Y Z, the feet X Y Z, flat D, height H, window R; on the ground no (entity -1), water level 2 (type -3), support none 0 (upright 0 %), up speed 0, levitating no, water walking 0; frame F ms, S s without progress, 0 times round, 0 waits, 0 links left out; at PLACE
goto: done: failed: blocked: ID the link from the player's place to cell X,Y point P is blocked, in the way: WHAT; no other way over the path grid: ...; not counted at point K of N (cell X,Y point P): the player swims, the point is above him: no way out of the water here; at PLACE; ...
interact: done: failed: blocked: ID the link from the room's point P to the room's point Q is blocked, in the way: WHO; no other way over the path grid: the grid point nearest the target is reached only through it; held by a person who is not fighting and stays in the way: WHO (reference R), standing at local X Y Z, still there after W waits; the walk does not pass there; at PLACE; ...
goto: side step to the left round ID in the way; at PLACE
goto: no nearer for a second and a half, in the way: WHAT; once round it to the right (right open, left shut); at PLACE
goto: no nearer for a second and a half, in the way: WHO; again round it to the left (right shut, left open, by the walls; it stands on the left); at PLACE
goto: no nearer for a second and a half, in the way: WHO; a step back and a wait of at most 8 s for it to step off the way (wait K of 3 at this point); at PLACE
goto: it stepped off the way or moved after T s (it moved D); on; at PLACE
goto: no nearer for a second and a half, in the way: the hinged door NAME (reference R), shut, not locked; the crosshair on it and the use key; at PLACE
goto: use on the door in the way: the focus is it (a hinged door), crosshair position K of 12; the use key's command; at PLACE
goto: the door in the way holds against the player in its swing: the back key; at PLACE
goto: the door in the way stands open after T s (reference R); on; at PLACE
goto: done: failed: blocked: ID a locked door in the way, D short of the walk's next point: the hinged door NAME (reference R), shut, locked: lock L, its key KEY, not carried; at PLACE; ...
goto: the link from cell -2,-9 point 34 to cell -2,-9 point 24 is blocked, in the way: WHAT, after going round once: the route again without it (that way only), from cell -2,-9 point 34; at PLACE
goto: path: grid route, N points over ... (...; 1 blocked link left out, from the last link's first point), ...
goto: route walked, K of N points; straight to ID from PLACE
goto: cell X,Y to X,Y at local X Y Z
goto: ID is on another map of the open world (global X Y Z, D from the player); walking over the map borders along the path grid from PLACE
goto: path: grid route, N points over C cells from X,Y to X,Y (S seams between them), L units of grid from cell X,Y point P (D from the player) to cell X,Y point P (D from the target, on another map)
goto: map border: A to B by the engine's handoff, the player's place kept (D from where he stood); the walk goes on from PLACE
goto: route walked, K of N points, the end of its window; on from PLACE
goto: walk toward its map stopped D from ID after L units in T s: WHY, in the way: WHAT; at PLACE
goto: done: reached: ID (walked L units in T s; D from it on the level, within a route point's reach R, H above it, STATE; no map border crossed, MAP in play); at PLACE; full gameplay; route ...
goto: walk stopped D from ID after L units in T s: WHY, in the way: WHAT; at PLACE
goto: reached KIND ID: (walked L units in T s); D from the eye (use reach R), aimed at the person, 3/4 of its height: A of H above its feet (RACE SEX, race height F, scale S); PLACE
goto: reached KIND ID: (walked L units in T s); D from the eye (use reach R), aimed at the creature, the middle of its drawn body, A above its position; PLACE
goto: done: reached: ID faced, D from the eye (use reach R), disposition N; at PLACE; full gameplay; route straight
goto: done: reached: ID faced, ...; at PLACE; waypoint-assisted; route grid, K of N points walked, S seams, A side steps, R times round
goto: done: reached: ID faced, ...; at PLACE; waypoint-assisted; route grid, K of N points walked, S seams, A side steps, R times round, P plans, 2 map borders walked over (seyda to vf0930 to vf0939)
goto: done: failed: no route: the room "CELL" (map MAP) has no path grid; ...; at PLACE; full gameplay; route none
interact: use on ID: the focus is it (KIND), D from the eye; the use key's command
interact: use on ID: the focus is it (KIND), D from the eye, aimed at its near corner; the use key's command
interact: use on ID: the focus is it (a person or creature), D from the eye, looked at 0.83 of its height; the use key's command
interact: use on ID: the focus is it (a hinged door), D from the eye, the crosshair on the door at position N of 12; the use key's command
interact: reached KIND ID: (in reach where the player stands: no walk); D from the eye (use reach R), aimed at its measured middle; PLACE
interact: reached KIND ID: (in reach where the player stands, D from it, and the use key's focus is it from here: no walk); D from the eye (use reach R), aimed at its box's point nearest the eye, ...; PLACE
interact: orbit: the focus where the face stands is nothing, not it; round it on 2 rings (31, 22 from its middle; its use reach on this level 4 to 34), a stand every 30 degrees, the left first (from its first stand there the focus is not it), the crosshair on 9 positions at each, standing and crouched (it lies lower than the eye)
interact: orbit stand 1 of ring 1 (where the ring starts, 31 from its middle) reached, at PLACE
interact: orbit stand 1 of ring 1 (where the ring starts, 31 from its middle), standing, the crosshair on its top, facing NE 067 P:35: the focus is nothing, the line meets the map (a wall, a floor or a fixed shape) 11 short of it
interact: orbit stand 2 of ring 1 (30 degrees to the left of where the ring starts, 31 from its middle), standing, strafing, the crosshair on its middle, facing E 088 P:34: the focus is it
interact: use on ID: the focus is it (KIND), D from the eye, found by the orbit at stand 2 of ring 1, standing, strafing round it; the use key's command
interact: done: item taken: ID (ID carried 1, was 0); at PLACE; full gameplay; route straight, orbit: the focus at stand 2 of ring 1, standing, strafing round it after 9 crosshair positions
interact: done: dialogue opened: ID (with NAME, reference R, disposition N, was N); at PLACE; full gameplay; route straight
interact: proof: VERIFIED: ID (person, reference R): the dialogue window is its own
interact: proof: USED, not verified: ID (item, reference R): its placement is gone, but the count carried is not up (0, was 0)
interact: proof: READY, not used: ID (person, reference R): its focus was the target, but the use key was not sent
interact: proof: never READY: ID (container, reference R): the use key's focus was never it
interact: proof: VERIFIED: aw_gym_box (container, reference 16776960): its opens (2), its tokens (2) and the tokens carried (2) are each up by one
interact: done: failed: refused: aw_gym_box is locked (level 50): the use key was not sent (dbg gym box 0 none opens it); at PLACE; full gameplay; route straight
interact: done: failed: interrupted: ID had another's window come up in the use's watch: the dialogue window of NAME (reference R), not its own; at PLACE; full gameplay; route straight
interact: done: notice: You have been granted the gift of Erlendr's speed.: Act_BM_stone_erlendr (reference 2111068); also magic effect on the player: Fortify Speed 10 for 180 s; at PLACE; teleport-assisted; route teleport
interact: done: failed: REASON: ID DETAIL; at PLACE; teleport-assisted; route teleport fallback (WHY)
interact: at ID: its aim point 30 below the eye, 66 from the eye, within the use reach 72; not in view (the line from the eye meets the map (a wall, a floor or a fixed shape) 12 short of it); at PLACE
interact: UNREACHABLE: ID (thing, reference R): its aim point 30 below the eye, ...; tried: the crosshair on 5 points over its box; the view tilted to it within its range; no step back needed; the orbit: 3 rings, 36 stands, 324 crosshair positions, standing and crouched; no jump (it is not above the eye); the player's own magic: none of it serves here; at PLACE; never a pass
interact: UNREACHABLE: ID (thing, reference R): its aim point 130 above the eye, ...; tried: no place on this level within the use reach; the player's own magic (active): Levitate: does not run on him; at PLACE; never a pass
interact: half round: the use key's focus is not ID from here; round it at 56, 3 stands 30 degrees apart to the right, then to the left, the view held on it; at PLACE
interact: half round: 30 degrees to the right of where the face stood, the focus is a person or creature (NAME) after 4 crosshair positions; at PLACE
interact: half round: the strafe to the stand 60 degrees to the right stopped 21 short of it, 38 degrees to the right of where the face stood: no nearer for a second and a half, in the way: the map (a wall or a fixed shape); that side is given up; at PLACE
interact: use on ID: the focus is it (a person or creature), D from the eye, found on the half round, 60 degrees to the left of where the face stood; the use key's command
interact: jump 1 of 2: the use key's focus is not ID from here and it is 60 above the eye; the player's own jump key, the view held on it, 32 clear above the head, fatigue 152 of 200; at PLACE
interact: jump 1 of 2: the feet 38 up at the top, fatigue 152 -> 147 of 200, the focus at the top: nothing
interact: use on ID: the focus is it (KIND), D from the eye, found in the air by jump 2 of 2, the feet 31 up; the use key's command
interact: own magic (any): Levitate for ID, 150 from the eye (use reach 72), 130 above it
interact: own magic: the spell NAME (cost 15 of 60 magicka) cast, try 1 of it, magicka 60 -> 45
interact: own magic: he levitates (Levitate M for S s, V units/s): the flight to ID from PLACE
interact: own magic: Telekinesis: SPELL, ITEM OR WHY NOTHING OF IT IS USED
interact: done: item taken: ID (ID carried 1, was 0); at PLACE; full gameplay; route straight, own magic: Levitate: the spell NAME (cost 15 of 60 magicka) cast, try 1 of it, magicka 60 -> 45, 140 units flown by his own Levitate
interact: done: failed: refused: ID the use key was not sent: the use key's focus was no longer it when its command ran (something came between); the use key's focus then: a person or creature (NAME); at PLACE; full gameplay; route straight
goto: fly to ID from PLACE: Levitate M for S s, V units/s along the view; the route is chosen
goto: fly: route up and across by local X Y Z, R from it, H above it (the straight line blocked D short of its end by WHAT), 2 legs, K routes tried; at PLACE
goto: fly: route rise first by local X Y Z, R out from the start, H above it (the straight line blocked D short of its end by WHAT), 2 legs, K routes tried; at PLACE
goto: fly: route straight up first to local X Y Z, H above the start (the straight line blocked D short of its end by WHAT), 2 legs, K routes tried; at PLACE
goto: flying: leg 1 of 2, D from its point, H above the start, L units flown in T s, Levitate M for S s, V units/s; at PLACE
goto: leg flown: leg 1 of 2, ...; at PLACE
goto: reached KIND ID: (flew L units in T s, H above the start); D from the eye (use reach R), aimed at ...; PLACE
goto: done: reached: ID faced, ...; at PLACE; full gameplay; route flight up and across by local X Y Z, ..., L units flown in T s
goto: done: failed: refused: ID the player is not levitating: no Levitate effect on him; fly moves only by his own Levitate (...); at PLACE; full gameplay; route flight not started, 0 units flown in 0 s
goto: done: failed: interrupted: ID the Levitate ended in the air (no Levitate effect on him) after T s of flight, leg K of N, L units flown, D from it: he falls; at PLACE; full gameplay; route flight ...
```

PLACE is where the player stands, as the debug HUD writes it: the map, Interior or Exterior, the cell (and region
outdoors), the local and, outdoors, the global XYZ, and the facing with its tilt (`W 270 P:19`). A run ends `full
gameplay` when the player walked, `waypoint-assisted` when he walked a `path` route over the grid, and
`teleport-assisted` when the teleport took the player there. After it the route: `straight`, `grid` with the points
walked of the route's, the cell borders crossed, the side steps and the times gone round, `none` (a `path` run with no
route), `teleport`, `teleport fallback` with why the walk gave way, or `flight` with its route (`straight` or `up and
across by` its point), the way flown and its seconds; a run that waited for someone in the way adds its waits (`, 2
waits for someone in the way`), one that opened hinged doors on its way their number (`, 1 door opened on the
way`), one that left out blocked links their number (`, 1 blocked link left out`), a run over several plans adds
their number, and one over map borders the maps it
walked through. A `fly` run on the Levitate of `dbg levitate` ends
`debug-assisted (dbg levitate)` in place of `full gameplay`. A person's
disposition is named when the game holds one.

A link held by someone who never gives way. When a path run's link is still held after its waits and its ways round
it by a person or creature that is not fighting, and no other way over the room's grid is left, the blocked done line
names who holds it after the link's own words: `held by a person who is not fighting and stays in the way: WHO
(reference R), standing at local X Y Z, still there after W waits; the walk does not pass there` (`a creature that` for
a creature). This is always a failure. A walk or run never takes the teleport for it, and only the `auto` lane's
fallback does, said as `teleport-assisted`. A macro that meets such a holder takes the way a player takes round it: a
door to another room, or the way outside. The Hall of Wisdom's corridor in Vivec is one: the main quest's macros leave
it through the Canon Offices.

The proof of a use. Since v0.0.75 every `dbg interact` prints one more line just before its done line,
`interact: proof: WORD: ID (KIND, reference R): WHY`, which keeps three things apart that the done line's words do not:

| Word | What was seen |
|---|---|
| `never READY` | The use key's focus was never the target. Nothing was used |
| `READY, not used` | The focus was the target, and the use key's command did not go out (the send check above, or the run ended before) |
| `USED, not verified` | The key went out with the focus on the target, and the target's own result was not seen: the reason follows |
| `VERIFIED` | The key went out, and the target's own result was seen |

The target's own result is, for a person or a creature, the dialogue window of that very person, or the strip of its
own things; for a container, its own strip; for a book, scroll or note read where it lies, the reader open on that very
placement; for anything taken, its placement gone and the carried count up, both; for a hinged door, that its leaf rests
the other way than before, open at 90 degrees or shut (since v0.0.79; before, its use counted as soon as the leaf began to
turn, so a leaf stopped by the player read `door opened` and `VERIFIED`); for a load door, a load that this door started. An
activator (a lever, a shrine, a sign) has no
result of its own that could be expected of all of them, so it is never `VERIFIED`: the done line says what changed.
The done line's words stay as they are, since the quest ladder reads them, and they name only what changed. One case is
no longer an outcome at all: when another person's dialogue window, or another's strip, comes up while a talk or a
container's use is watched, the run ends `failed: interrupted: ID had another's window come up ...`; up to v0.0.75-dev12
it was told as `dialogue opened` with the target's name.

The outcomes of a use: `dialogue opened`, `door used` (another scene, or the same map loaded again: a load door whose
destination is in its own room, such as the St. Olms Haunted Manor's door to Dram Bero's rooms in Vivec, is used when
its load is seen after the use; since v0.0.75), `container opened`, `book opened`, `item
taken`, `lever moved` (one of the map's scripted objects left its place or came back), `door opened`, `door closed`,
`message box`, `rest window opened` (a bed's, since v0.0.77; before, a bed used this way read `nothing happened` with
its window up), `notice: TEXT` and `magic effect on the player`; when several came, the first in this order is the
outcome and the others follow it after `also`. Since v0.0.74 a notice counts: a line without a speaker shown after the
use (a script's message box without buttons, which the game shows as a fading notice rather than a window, a pick-up,
a key used on a lock) is told with its text, cut to 160 characters, and a magic effect new on the player (one cast on
him, the same spell cast again with its whole time, or a second one of the same kind beside it, such as a second
potion drunk while the first still runs) with its name as the spell windows write it, its magnitude and the seconds it
has left. Neither ends the watch: a use whose only result is a notice or an effect is told when the 4
seconds are over, and a window, another scene, an item or a door that comes within them is still the outcome, with the
notice and the effect after `also`. A locked door that stayed shut is still `refused`, any notice with it after
`also`. The Stone of Erlendr on Solstheim, for one, gives its gift this way:

```
dbg interact ref 2111068
waitfor line "interact: done" timeout 60
waitfor line "interact: done: notice: You have been granted the gift of Erlendr's speed." timeout 1
```

The sweep's entry for the stone (`tests/macros/sweep/stone_erlendr_brodir.session`) also reads the player's Speed
before and after the use and checks that it rose by the gift's 10 points.

The reasons a run fails: `not found` (no such id, placement or reference in the table), `missing reference`, `not
reached` (a room's target, or the player in a room, for a walk; a walk that took too long; a map border's handoff
that did not happen; a teleport that did not end in its scene), `no route` (a `path` run in a room without a path
grid, a grid whose points the player does not reach, or the table is missing), `blocked` (the straight walk stopped, a `path` stretch stalled again after going
round once, or the line from the eye meets something; all name what is in the way), `out of reach`,
`refused` (the focus is something else, or a locked door stayed shut; after the orbit the reason names how far it
went), `interrupted` (a window other than a script's message box, a message box left up 60 seconds, the console, a scene change that is not the map border's handoff or the player's
death during the walk, a stop, or a new run), `obstructed` (since v0.0.79: a hinged door's leaf turned part way and is
held there, 6 seconds after the use, by the player or by somebody else in its swing; the line says how far it is open.
While the leaf is held against him the player first steps back by his back key, once, unless an edge lies behind him; the
leaf then turns on by itself, and a second use would turn it back), and `nothing happened` (the use changed none of
the watched things within 4 seconds of the game's time after it; the line says how many frames that took and the
seconds by the clock). The watch counts each frame as at most a tenth of a second, the game's own longest step, so a
long frame (a script that runs for seconds in the frame of the use) does not end the watch before a door's load has
started; a load starts the watch again once the new scene is in play.

A macro waits for the done line and checks it:

```
dbg interact fargoth auto
waitfor line "interact: done" timeout 120
waitfor line "interact: done: dialogue opened" timeout 1
```

The first `waitfor` holds whatever the outcome; the second fails the step, and with it the batch, when the outcome was
another one. The lines print with the debug text switched off too, as the lines of `dbg events` do. While nothing
runs, the commands cost one test of a pointer in each frame's move; a `path` run reads the grids only when it
plans its route, and keeps only the route's points while it walks; a `fly` run traces the player's box along the legs of
at most four routes a frame while it chooses one (126 routes at most, about thirty-two frames; the first 49 in about a
dozen), then, while it flies, one line from the eye a frame once the target is within the stop.

### Routes that worked

`dbg route` keeps a way the player walked, by hand or with `dbg goto`, under a name, and walks it again with the
player's own movement. A test run then reuses a way that worked instead of searching for it again, and a way that no
longer works is a finding: something in the world or in the walk changed.

| Command | What it does |
|---|---|
| `dbg route record NAME` | From where the player stands, keeps the walk's points, each place it passes (the open world or a room) and the load door each place is left by. A name is 1 to 31 of A-Z, a-z, 0-9, `-` and `_` |
| `dbg route stop` | A recording: writes it as `awdbg/routes/NAME.route` in the game folder (a route of that name is replaced) and says how many points, places and doors it holds. A play: stops it, and its walk with it |
| `dbg route list` | One line for each route in that folder: its points, places, doors, the build that recorded it and where it starts |
| `dbg route play NAME [run] [path]` | Walks the route from here: each place's points with `dbg goto route` (16 points a leg; `run` with the run key; `path` each point over the path grid and the local route), each door with `dbg interact ref DOOR` (the player's own use key), then waits up to 60 seconds for the next place |
| `dbg route status` | What runs: a recording's points so far, or the place and leg a play is on |

**What is kept.** The walk is sampled every 16 units. A sample becomes a point when the straight line from the last
point to the newest sample passes more than 24 units beside, or more than 24 above or below, a place walked since, or
is longer than 512 units: a straight road keeps its two ends and one point every 512 units, a corner and the foot and
top of a stair are kept. Each place's last spot is a point too. A route holds at most 256 points and 16 places; past
that, the way after the last point is not kept, and the recording and `stop` say so.

**Places and doors.** A new place starts when the player goes from the open world into a room or back, into another
room, or jumps more than 512 units in one frame (a door into the same map). The door kept is the load door that was
under the crosshair in the last 3 seconds in play before the change. When none was, the change is a gap (a travel, a
script or a teleport), and a play stops there: nothing is guessed across it.

**The file.** Plain text, one line each: `aw-route 1`; `name NAME`; `build` (the version that recorded it); `units`
(open world points are in the original's global units, the debug HUD's global; room points in the room's own, its
local); then for each place `seg world` or `seg room MAP`, `at` with the debug HUD's words for where it begins, one
`p X Y Z f FACING` line a point (an open world point adds `cell X,Y`), and `door REFERENCE` or `gap` when the place is
left; last `end N points N segments N doors`. A file that breaks any of these rules is refused with its line number
and the rule.

**A play never teleports.** It starts only when the player is in the route's first place, and says where that is when
not. A leg counts only when its `goto` ends `reached`, a door only when its `interact` ends `door used`. It ends with
one line, `route: done: reached: NAME ...` or `route: done: failed: NAME REASON`, with the place where the player
stands, the debug HUD's words. It is waypoint-assisted, as `dbg goto` is: each leg's own goto line says how it was
walked. New Game ends a recording or a play.

**What it costs.** Off (the default), one test of a pointer each frame. A recording or a play holds one route, about
10 KB, from its start to its end, and the file's text, at most about 19 KB, only while it is written or read
([what the debug features cost](performance/DEBUG_COST.md)).

### Waypoint files

A waypoint file is a way to walk, written point by point. `dbg goto waypoint ROUTE` walks it with the player's own
movement, never a teleport, following the ground (on water at its surface), and a closing `FIND` walks on to a
person or a door. The format line by line, the commands and their words, the route index, what a walk prints,
where the routes ship and how to try one in a test session are on [Waypoint paths](WAYPOINT_PATHS.md); the
library of routes and their status is [tests/macros/waypoints/](../tests/macros/waypoints/README.md).

**What it costs.** Nothing a frame beyond the go-to row (the walk is a `dbg goto route`); its state is static,
nothing is allocated, and a file or the index is open only while it is read
([what the debug features cost](performance/DEBUG_COST.md)).

### The trail of a run

`dbg writemap on [NAME]` keeps where the player went and what happened on the way, for a reader after the run: a
page that draws it on the map, or someone asking where a walk went wrong. A macro session switches it on before its
script and off after it (`tools/macro_library.py session`).

| Command | What it does |
|---|---|
| `dbg writemap on [NAME]` | Starts the trail: `logs/writemap/NAME.csv` in the game folder (NAME 1 to 26 of A-Z, a-z, 0-9, `-` and `_`; without one, the first free of `trail0001` to `trail9999`); a file of that name is added to |
| `dbg writemap off` | Writes the rows waiting and ends the trail, with how many rows, points and events it kept |
| `dbg writemap`, `dbg writemap status` | Whether it runs, into which file, the rows so far |

**What is kept.** One CSV row each, `kind,t,game_time,map,type,cell,gx,gy,gz,lx,ly,lz,facing,tilt,detail` (t the
seconds since the trail began; type Exterior or Interior; g the original's global units outdoors, l the engine's
local; facing and tilt as the debug HUD shows them): a `point` every 64 units moved or every 2 seconds; a
`place-change` for each change of place that `dbg route record` sees (the open world and a room, another room, a jump
no walk makes), with the place before and after, how the scene was loaded and the load door aimed before it; `leg`,
`road-point` and `goto-fail` from every start, point and end of a `dbg goto` or `dbg interact`; `fight`, `talk`,
`take` and `drop` from the game's events (the hooks of `dbg events`); `on` and `off`. The rows wait in a 4 KB buffer
and are appended every 2 seconds. While the remote console is on, each row also goes into its log as a `wmap: ` line,
so a session's console.log holds the trail too. New Game and a load keep it on; quitting writes its end. A trail keeps
no waypoint note.

**Reading it.** `python3 tools/run_trail.py RUN [--out FILE]` turns a run folder into one JSON file, format
`aw-run-trail-1` (default `RUN/trail.json`): `run`, `macro`, `image`, `started`; `points`, each `t`, `map`, `type`,
`cell`, `global`, `local`, `facing`, `tilt`; `events`, each `t`, `kind`, `text`, the macro `file` and `line` that ran
it, `global`, `map`, and for a change of place `from` and `to`; `result` and `stop` (the step the run stopped at and
where). It reads the `wmap: ` rows; a run without them (before `dbg writemap`, or with it off) is read from the lines
every run has, each place a goto or event line names, with no times.

**Not a route.** The trail is what happened. A route (`dbg route`, above) keeps the points a walk is walked again by,
a waypoint file the points a walk is to take; each is a format of its own, and a trail is never walked.

**What it costs.** Off (the default): the route hook's one pointer test a frame, shared with `dbg route`, and one flag
test for each goto line; no event hook bound for it. On: about 300 bytes of state and the 4,096-byte buffer, allocated
from `on` to `off`; each frame in play the player's place and the aimed load door, as a recording reads them, and one
distance test; a file append every 2 seconds while rows wait ([what the debug features cost](performance/DEBUG_COST.md)).

### Talking by script

Since v0.0.74 `dbg autodialogue` holds a conversation the way a player does, by clicking the dialogue window's own
topics, highlighted words, Choice rows and Goodbye, so a test checks the window as well as what the conversation does:

- `dbg autodialogue guided STEP [STEP ...]`: the steps in turn, in the conversation that is open. A step is a target's
  id as the [screen report](DEBUG_SCREEN_REPORT.md) writes it: `topic:NAME` (a row of the topic list), `link:NAME` (a
  highlighted word in the text), `choice:N` (a Choice row, N its row on the page from 1, never the script's Choice
  number), `service:NAME` (a row above the topics: Barter, Travel, Training and the others, since v0.0.75;
  [Travelling by script](#travelling-by-script)), `persuade:ACTION`
  (tries on the Persuasion page, since v0.0.75; [Persuading by script](#persuading-by-script)),
  `row:NAME` (a row of the Training, Spells or Repair page, since v0.0.76;
  [Training, spells and repairs by script](#training-spells-and-repairs-by-script)) or `goodbye`; a bare
  word is a topic, and `_` in a name stands for a space (`topic:little_secret`). `=ENTRY` after a topic, word or
  Choice row is the INFO entry its answer must be (`ring=22579`, `topic:ring=22579`); a service or a row has no answer
  to check and takes none. A step is one word, read as it is typed at the console or
  written in a macro: a blank ends it, and the `:` and `'` inside it stay in it (the console's own word splitting
  makes them words of their own; up to v0.0.74-dev3 every step written with a colon was refused as `:`). A step
  left without its name (`topic: goodbye`) is refused, never joined to the next word. A `dbg` line holds at most 20
  of the console's words, a step with a colon counting three, so `dbg autodialogue guided` takes five such steps in
  one line; the quest macros give each step its own line.
- `dbg autodialogue explore`: every topic row the window shows now, in its order. An answer that opens a Choice ends
  it there, with the Choice's rows listed.
- `dbg autodialogue branch`: the Choice rows open now, listed, nothing clicked; each is a run of its own from the same
  save (`guided choice:N`).
- `id WORDS` before any of the three: first `dbg interact WORDS` (the speaker's record id or `ref REFERENCE`, then
  `walk`, `run`, `tp` or `auto`), then the steps once its conversation is open, as in `dbg autodialogue id fargoth
  walk guided ring`.
- `dbg autodialogue status`, `stop` (a button the run holds is let go) and `report` (the last run's steps: each
  target's id, where it was clicked, the topic asked and its answer's INFO entry).

A step takes four frames, through the mouse's own input. The target is read by its id from the window's report (the
rectangle a click tests) and the pointer is moved to its centre. On the next frame the pointer must be there, the
target lit under it and the window's layout unchanged since it was read: a layout that moved is read again, at most
three times, and never clicked where it was. Then the left button is pressed, and let go on the next frame, and what
the window asked must be that target, answered by an INFO entry (the one given, if one was).

The topic list draws only as many rows as fit above Goodbye. A `topic:`, `service:` or `row:` step whose row is not drawn scrolls the list
the way a player does: it clicks the list's scroll bar (`bar:list` in the report) at its down arrow, one line a click,
and reads the rows again after each click, until the row is drawn; at the list's end it scrolls up to its start. Each
click takes the same four frames and checks as a step. A `link:` or `choice:` step never scrolls: those are drawn in
the text. The first failure ends the run as exactly one of these:

- `TARGET NOT FOUND`: the id is not among the window's targets (a topic row: in no row of the whole list, scrolled
  down to its end and up to its start), it takes no click now (a topic while a Choice is open, a page's row greyed),
  or the layout kept changing.
- `HOVER FAILED`: the pointer did not reach the spot, or the target did not light up under it (a page's row: or the
  window's own hover named another row or none).
- `WRONG SELECTION`: the click asked another topic or Choice row, or chose another service, or picked another row, or
  nothing.
- `WRONG OUTCOME`: the right one was asked and got no answer or another INFO entry than the one given, a service was
  refused by the speaker's Service Refusal (its INFO entry is named), a page's row was refused by the page or paid at
  another price than its own, or Goodbye left the window open.

Every step prints its lines, with the layout's generation and the pointer, and the run ends with one `done` line:

```
Autodialogue: guided, 1 step: topic:ring=22579
Autodialogue: conversation open (Fargoth), generation 1
Autodialogue step 1/1 topic:ring: "ring" at 202 101 104 8, generation 1: pointer 160 100 to 254 105
Autodialogue step 1/1 topic:ring: lit under the pointer at 254 105, generation 1: press
Autodialogue step 1/1 topic:ring: release
Autodialogue step 1/1 topic:ring: OK: topic "ring", INFO entry 22579, generation 2
Autodialogue: done: OK (1 step, Fargoth)
Autodialogue: done: FAILED step 1/1 topic:duties: TARGET NOT FOUND: expected topic:duties, not in the conversation's targets (lit: nothing) (generation 1, pointer 160 100)
```

A topic below the rows drawn adds two lines, one when the scrolling starts and one when the row is drawn, and a topic
in no row of the list ends with the clicks it took:

```
Autodialogue step 1/1 topic:orders: not among the topic rows drawn: the list scrolled down by bar:list, a line a click
Autodialogue step 1/1 topic:orders: drawn after 5 clicks on bar:list
Autodialogue step 1/1 topic:orders: "orders" at 202 77 96 8, generation 6: pointer 304 83 to 250 81
Autodialogue: done: FAILED step 1/1 topic:dagoth ur: TARGET NOT FOUND: expected topic:dagoth ur, not in the whole topic list (scrolled down to its end and up to its start, 18 clicks on bar:list) (lit: bar:list) (generation 17, pointer 304 54)
```

A macro waits for the done line and checks it, as for `dbg interact`:

```
dbg autodialogue id fargoth walk guided ring=22579
waitfor line "Autodialogue: done" timeout 120
waitfor line "Autodialogue: done: OK" timeout 1
```

While the console or a box is over the conversation the run waits, and says so once. A step clicks the list's bar at
most 400 times; a list that still moves after that ends the run. The journal's notice, entry and quest status are the
lines of `dbg events journal`, which a macro waits for after the step that should change them. New Game ends a run.
While no run is on, the command costs one test of a pointer in each frame; a run holds its record and, while it goes
on, a copy of the window's targets.

### Persuading by script

Since v0.0.75 a guided step persuades the speaker the way a player does, on the conversation's Persuasion page:

```
dbg autodialogue guided persuade:ACTION [until N] [max N]
```

`ACTION` is one of the page's rows: `admire`, `intimidate`, `taunt`, `bribe10`, `bribe100` or `bribe1000` (case and
`_` do not matter: `persuade:Bribe_100`). `until N` is the goal, the disposition the window's bar shows: N or more,
for a taunt N or less. `max N` is the most tries (1 to 99): without a goal one try, with a goal 25. Both come after
the step, in either order, as words of their own; a persuasion has no `=ENTRY`, as its roll decides it.

The step clicks the list's Persuasion entry (scrolling the list to it as for `service:`), then the action's row, one
try after another; each click is the same move, lit check, press and release as any step, and nothing is set by the
command: the window's own persuasion decides each try (the game's rule and its roll, Speechcraft trained, Fight and
Flee changed, a bribe's gold paid to the speaker; with `dbg gym seed` the rolls repeat). Before each try it stops at
the goal, at the try limit, or when a bribe is more than the player's gold (its row greyed: before the first try that
fails the step as `TARGET NOT FOUND`); after a try it stops when the speaker attacks or the conversation ends. With a
goal only reaching it is OK, anything else fails the step as `WRONG OUTCOME`, saying why; without one each of those
stops is OK. Then the page's Back is clicked, unless the next step persuades too (the page stays open) or the
conversation is over. A try line gives the action, its result and the disposition before and after; a bribe's also
the player's gold and the speaker's own (`not known` while the speaker has no record of its own yet). The lines of
the native test's stand-in window (its own rolls and numbers, not the game's):

```
Autodialogue: guided, 1 step: persuade:admire until 70 max 12
Autodialogue step 1/1 persuade:admire (service:persuasion): "Persuasion" at 202 53 104 8, generation 1: pointer 160 100 to 254 57
Autodialogue step 1/1 persuade:admire (service:persuasion): the persuasion page open, generation 2
Autodialogue step 1/1 persuade:admire (row:admire): "Admire" at 202 53 104 8, generation 2: pointer 254 57 to 254 57
Autodialogue step 1/1 persuade:admire: try 1/12: Admire: failure, disposition 40 to 39
Autodialogue step 1/1 persuade:admire: try 2/12: Admire: success, disposition 39 to 44
Autodialogue step 1/1 persuade:admire: try 8/12: Admire: success, disposition 69 to 74
Autodialogue step 1/1 persuade:admire: stopped after 8 tries: the goal reached (until 70), disposition 40 to 74
Autodialogue step 1/1 persuade:admire: OK: the goal reached (until 70), disposition 40 to 74 in 8 tries, the persuasion page closed by its Back, generation 11
Autodialogue step 1/1 persuade:bribe100: try 1/2: Bribe 100 Gold: success, disposition 40 to 47, gold 1200 to 1100, theirs 15 to 115
Autodialogue: done: FAILED step 1/2 persuade:admire: WRONG OUTCOME: the goal 99 not reached: the try limit (max 3), disposition 40 to 49 in 3 tries (generation 5, pointer 254 57)
```

Each click's own lines (the target, lit, press, release) come between the try lines, as for any step. A macro raises a
vote's disposition this way, the conversation open:

```
dbg autodialogue guided persuade:admire until 70 max 25
waitfor line "Autodialogue: done" timeout 300
waitfor line "Autodialogue: done: OK" timeout 1
```

The debug gym's `gym/persuade_each_action` tries each action once on one person and prints the lines. The window keeps
a count of its persuasions and the last one (about 40 bytes); nothing more is done in a frame while no run is on.

### Training, spells and repairs by script

Since v0.0.76 a guided step picks a row of the conversation's Training, Spells or Repair page the way a player does:

```
dbg autodialogue guided row:NAME
```

`NAME` is the row as the page shows it, its price left off: the skill on the Training page (`row:axe`,
`row:long_blade`), the spell on the Spells page (`row:shield`), the weapon or armour piece on the Repair page
(`row:iron_war_axe`), and `row:back` for the page's Back. Case and `_` do not matter, and a row has no `=ENTRY`. The
page is opened first by its service row, as a player opens it: `dbg autodialogue guided service:training row:axe`.

The row is found by its name among the page's rows (the page's list scrolled to it as for a topic row) and clicked as
any step clicks its target: the move, the lit check, the press and the release. Before the press the window's own
hover must name that row: the row under the pointer as the window finds it when it lights the row, the same answer
the `Dial hover: list row N LABEL` line of `dbg dialrows` and `dbg pointer` prints. No pointer position is worked out
by the step: it aims at the rectangle the window reports for the row. The training, the sale or the repair is the
window's own (the game's rules: the player's gold, the trainer's skill against the player's, the governing attribute;
the price the page shows, from the original's formula and the barter offer), and nothing is set by the command.

The step's outcome is the pick the window recorded: that row, done, and the player's gold fallen by exactly the row's
price. A training must also be the original's (OpenMW's training window: the skill raised by one, then two hours
rested and the clock moved on): the skill's base value exactly one up and two of the game's hours passed, give or take
0.01 of an hour (the hours are read as a single-precision number of the whole game time, which holds that for the
first three years and nine months of game time). Its line gives the skill's base value, the gold before and after and the
hours that passed, and the conversation ends after it, as the original's does, so a training is a run's last step; a
spell bought or a piece mended leaves the page open, the row gone from it. A row the player cannot pay for is greyed
and fails as `TARGET NOT FOUND` with nothing clicked, as does a row the page does not offer or a conversation that shows
no such page (the Persuasion page's rows are `persuade:` steps); a hover that names another row or none is `HOVER
FAILED`; another row picked, or none, is `WRONG SELECTION`; the page's refusal (its reason named), a price paid that
is not the row's, a training whose skill did not go up by exactly one or whose hours were not two, and a training whose
hours could not be measured (the game's clock was not running before it) are `WRONG OUTCOME`, with the numbers.

Since v0.0.76-dev4 a spell bought and a piece mended are judged as the original's too, not by the player's gold alone.
The window records, while a run is on, the speaker's trading gold before and after, the spell or the piece by its record
id, whether the player knew the spell before and after, and the piece's slot (its worn copy's, or the kind's plain
copies) with its condition before and after and its maximum, in the whole points the page lists:

- A spell bought passes only when the speaker's trading gold rose by exactly the row's price, as the original adds the
  price to the merchant's gold. The spell must also not have been the player's before (the original's page lists none
  he knows) and must be among his spells after it.
- A piece mended passes only when the speaker's trading gold rose by the price, the same piece was below its maximum
  before (the original lists no other) and is at exactly its maximum after.

Anything else is `WRONG OUTCOME` with the numbers and the spell's or the piece's id. That covers the speaker's gold not
up by the price, a spell known before or missing after, and a piece already at its maximum, short of it or past it, or
gone. A field the window did not read is not measured, which is never a pass. The page's own behaviour is unchanged,
and in play (no run on) the window reads none of these fields.

The lines of the native test's stand-in page (its own numbers, not the game's):

```
Autodialogue: guided, 1 step: row:axe
Autodialogue step 1/1 row:axe: "Axe - 300gp" at 202 53 104 8, generation 1: pointer 160 100 to 254 57
Autodialogue step 1/1 row:axe: lit under the pointer at 254 57 (Dial hover: list row 0 Axe - 300gp), generation 1: press
Autodialogue step 1/1 row:axe: release
Autodialogue step 1/1 row:axe: OK: trained "Axe - 300gp": skill 30 to 31, gold 1000 to 700 (300 paid), 2.0 hours passed, the conversation closed, generation 2
Autodialogue step 1/2 row:shield: OK: bought "Shield - 30gp": the spell shield, the player's after it, gold 500 to 470 (30 paid), the speaker's gold 1000 to 1030, the conversation still open, generation 2
Autodialogue step 2/2 row:back: OK: "Back": the Spells page left, the conversation still open, generation 3
Autodialogue step 1/1 row:iron war axe: OK: mended "Iron War Axe - 12gp": iron war axe (worn in slot 16), condition 450 to 900 of 900, gold 100 to 88 (12 paid), the speaker's gold 1000 to 1012, the conversation still open, generation 2
Autodialogue: done: FAILED step 1/1 row:blunt weapon: TARGET NOT FOUND: expected row:blunt weapon, shown but greyed: "Blunt Weapon - 450gp" costs more than the player's gold (generation 1, pointer 160 100)
Autodialogue: done: FAILED step 1/1 row:axe: HOVER FAILED: expected row:axe, the window's hover: list row 1 Blunt Weapon - 450gp (generation 1, pointer 254 57)
Autodialogue: done: FAILED step 1/1 row:axe: WRONG SELECTION: expected row:axe, the click picked no row (lit: row:axe - 300gp) (generation 1, pointer 254 57)
Autodialogue: done: FAILED step 1/1 row:axe: WRONG OUTCOME: row:axe refused by the Training page: the trainer knows it no better than the player, gold 1000 to 1000 (generation 2, pointer 254 57)
Autodialogue: done: FAILED step 1/1 row:axe: WRONG OUTCOME: row:axe trained, the skill 30 to 30: the original raises it by one (gold 1000 to 700) (generation 2, pointer 254 57)
Autodialogue: done: FAILED step 1/1 row:axe: WRONG OUTCOME: row:axe trained, 0.00 hours passed: the original passes 2 (hours 100.00 to 100.00) (generation 2, pointer 254 57)
Autodialogue: done: FAILED step 1/1 row:axe: WRONG OUTCOME: row:axe trained, its hours not measured: the game's clock was not running before it (hours 0.0 to 11.0) (generation 2, pointer 254 57)
Autodialogue: done: FAILED step 1/1 row:shield: WRONG OUTCOME: row:shield bought shield: the speaker's gold 1000 to 1000 (0): the original gives it the row's price 30 (gold 500 to 470) (generation 2, pointer 254 73)
Autodialogue: done: FAILED step 1/1 row:shield: WRONG OUTCOME: row:shield: the spell shield was the player's before it: the original's page lists none he knows (gold 500 to 470) (generation 2, pointer 254 73)
Autodialogue: done: FAILED step 1/1 row:shield: WRONG OUTCOME: row:shield: the spell shield is not among the player's spells after it: the original adds it (gold 500 to 470) (generation 2, pointer 254 73)
Autodialogue: done: FAILED step 1/1 row:iron war axe: WRONG OUTCOME: row:iron war axe: the piece iron war axe (worn in slot 16) condition 450 to 899: the original sets it to its maximum 900 (generation 2, pointer 254 57)
Autodialogue: done: FAILED step 1/1 row:iron war axe: WRONG OUTCOME: row:iron war axe: the piece iron war axe (worn in slot 16) at its maximum before it, condition 900 of 900: the original lists only a piece below it (generation 2, pointer 254 57)
Autodialogue: done: FAILED step 1/1 row:iron war axe: WRONG OUTCOME: row:iron war axe mended, not measured: the window read no piece or its condition (piece "", the speaker's gold -1 to -1) (generation 2, pointer 254 57)
```

A macro trains with the trainer's conversation open, reading the purse around it (the quest ladder's paid-training
stage, tests/macros/README.md):

```
dbg autodialogue guided service:training row:axe
waitfor line "Autodialogue: done" timeout 120
waitfor line "Autodialogue: done: OK" timeout 1
```

The window keeps a count of the rows picked and the last one (its page, label and price, done or why not, the gold,
the skill and the hours before and after: about 180 bytes); nothing more is done in a frame while no run is on.

### Travelling by script

Since v0.0.75 a script rides a travel service the way a player does: the provider's Travel row is clicked in the
conversation, and the travel menu that opens is worked with its own keys. Nothing is teleported: the ride is the
menu's own, with its row, its price paid from the player's gold, the hours on the clock, the game's fade and the
arrival at the destination's landing spot.

- `dbg autodialogue guided service:travel` clicks the Travel row as any other step clicks its target. Its outcome is
  the service chosen and not refused by the speaker's Service Refusal (a refusal ends the run `WRONG OUTCOME`, with the
  refusal's INFO entry). Travel ends the conversation, so it is the run's last step; the menu opens on the next frame,
  once the window has gone. The other service rows (`service:barter`, `service:training` and the rest) are steps the
  same way; their own pages stay in the conversation.
- `dbg travel` (or `dbg travel status`) names the open menu, the player's gold and the selected row, and lists its rows
  as the menu draws them, each destination with its map, price and hours: `travel: open: Travel: Blatta Hateria, 1
  destination, gold 1210, row 1 selected`, `travel: row 1: "Azura's Coast Region" (map vf2419), 38 gold, 9 hours`,
  `travel: row 2: Cancel`. A closed menu is `travel: closed`.
- `dbg travel ride ROW` presses the menu's own keys, as the keyboard gives them: the Down arrow until ROW is selected
  (each press checked), then Enter. ROW is the row's number or its destination; the destination is compared by its
  letters and digits alone, without case, because the console splits a word at its quotes and colons. A refusal is
  the menu's own (not enough gold; a destination this build lacks) and leaves the menu open.
- `dbg travel close` presses Escape: the menu closes without a ride.
- The menu takes the mouse too (since v0.0.76): the row under the pointer is lit, a left click on a row chooses it as
  Enter on that row does, and a click beside the rows does nothing. Over the menu `dbg pointer` moves the menus'
  pointer through the mouse's own input path and names the row under it, numbered as `dbg travel` numbers them, with
  its rectangle (x y w h on the 320 x 200 screen), for example `Pointer at 160 88 (window travel, key_dest 3)`,
  then `Travel hover: row 2 "Gnisis" (40 79 240 18)`, or `Travel hover: none (the pointer is beside the rows)`.
  `dbg pointer down` and `dbg pointer up` click the row under it.

Each command prints one line a script waits for, `done:` or `FAILED:`, and the ride's arrival is waited for as any
other load:

```
dbg autodialogue guided service:travel
waitfor line "Autodialogue: done" timeout 120
waitfor line "Autodialogue: done: OK" timeout 1
waitfor screen menu timeout 10
dbg travel ride 1
waitfor line "travel: ride: done:" timeout 5
waitfor loaded
waitfor map vf2419 timeout 300
```

```
travel: ride: done: "Azura's Coast Region" (map vf2419), 38 gold paid, 9 hours: the arrival loads
travel: ride: FAILED: "Azura's Coast Region": You do not have enough gold.
travel: ride: FAILED: no row 3: the menu has 1 destination
```

While the console or another window is over the menu no key reaches it, and `ride` and `close` fail at once saying
so. The commands cost nothing while they are not typed: no frame work, no memory; the dialogue window keeps a count,
a flag, an entry and the last service's name for the service step.

### Buying by script

Since v0.0.75 a script buys from a merchant the way a player does, and since v0.0.75-dev8 through the Barter window
(docs/BARTER_WINDOW.md): in the open conversation the Barter row is chosen, then the thing's cell on the merchant's
grid, the count into the offer (the count box answered when he has more than one), then the window's Offer. Every
choice is a key of the window pressed as the keyboard gives it (the arrows to the row or cell, each press checked, then
Enter, the count's digits, O), so the purchase is the window's own: the speaker's Service Refusal is asked before the
window opens, the price is the one the window asks (the original's barter offer from disposition and Mercantile for
the COUNT together, the haggle at that price), the gold goes from the player into the merchant's purse and the things
come out of the merchant's stock; the window closes itself on the accepted offer, as the original's. Nothing is given
and no gold is set: the word reads what the presses did (the player's gold, the count carried, the merchant's gold,
before and after) and says so.

- `dbg barter buy ITEM [COUNT]`, with the merchant's conversation open (its topics, or its Barter window after `dbg
  autodialogue guided service:barter`): ITEM is the thing's record id (any case) or its name, COUNT 1 to 100 (1 by
  default), all of them in one offer at the window's price for them together. More than the merchant has is refused
  before anything moves. The window is closed after a refusal in it (its Cancel).
- `dbg barter buy ITEM COUNT offer N` types N into the window's offer before its Offer (its digits, as a player types
  them; the window's own + and - and the typed amount are the original's offer box). The haggle decides as it does for
  a player: an offer under the window's price may be refused (offer refused, the game's line sNotifyMessage9, the
  merchant's disposition one down), an accepted one costs N, and the done line names the offer made: `(offered N, the
  window asked A)` in place of `(each P)`.
- `dbg barter` (or `dbg barter status`) names the grid the keys are in, the speaker, both purses, the offer, the
  conversation's disposition (the one the haggle uses), the window's tab and the things that tab shows with their
  prices, or says what the conversation shows instead: `barter: open: Buy: Jobasha (reference R), 12 wares, gold 300,
  the merchant's gold 1000, the offer 0 (0 in it), disposition 40, the All tab`, `barter: ware 3: bk_progressoftruth
  "Progress of Truth" (1), 60 gold`.
- `dbg barter close` is the window's Cancel (Esc): the conversation's topics again, the offer dropped.

The offer prints its line, and the word ends with one line a script waits for: `done:`, `REFUSED:` (the game's own
refusal, by kind: no barter, service refusal, not sold here, not enough gold, offer refused) or `FAILED:` (the window
could not be worked: no conversation, a Choice open, the console, a count box or a box over it, a key that did not move
the selection, a press that did something else, an offer already holding things). The record id in the lines is in lower
case. The merchant's gold limits a sale only, as in the original, so a purchase has no such refusal.

```
dbg interact ref R walk
waitfor line "interact: done: dialogue opened" timeout 120
dbg barter buy bk_progressoftruth
waitfor line "barter: buy: done: 1 bk_progressoftruth " timeout 10
dbg autodialogue guided goodbye
waitfor line "Autodialogue: done: OK" timeout 60
```

```
barter: buy: offer: 1 bk_progressoftruth "Progress of Truth" for 60 gold (the window asks 60), gold 300 -> 240, carried 0 -> 1
barter: buy: done: 1 bk_progressoftruth ("Progress of Truth") from Jobasha (reference R) for 60 gold (each 60), gold 300 -> 240, carried 0 -> 1, the merchant's gold 1000 -> 1060; the Barter page closed
barter: buy: REFUSED: not enough gold: 1 bk_progressoftruth "Progress of Truth" cost 60 gold, the player has 50 (the window's own refusal); 0 of 1 bought for 0 gold, gold 50 -> 50, carried 0 -> 0; the Barter page closed
barter: buy: done: 1 ingred_scrib_jerky_01 ("Scrib Jerky") from Arrille (reference R) for 4 gold (offered 4, the window asked 5), gold 300 -> 296, carried 0 -> 1, the merchant's gold 800 -> 804; the Barter page closed
barter: buy: REFUSED: offer refused: 1 gold offered for 1 ingred_scrib_jerky_01 "Scrib Jerky", the window asks 5 (the haggle's own refusal, sNotifyMessage9); 0 of 1 bought for 0 gold, gold 300 -> 300, carried 0 -> 0; the Barter page closed
barter: buy: REFUSED: not sold here: Jobasha (reference R) offers no misc_skooma in the Barter window; the Barter page closed
barter: buy: REFUSED: service refusal: Jobasha (reference R) refused its Barter with its Service Refusal (INFO entry 42)
barter: buy: FAILED: the console or another window is over the conversation (it takes no key)
```

The lines above are a pattern (R the merchant's placed reference; the prices and purses an example's, not read from
the game). The quest verdict (`tools/quest_ladder.py`) reads such a
purchase as played: a buy stage holds the `done:` line, its gold paid and its count carried (tests/macros/README.md).
While the console or a message box is over the conversation no key reaches it, and the word fails at once saying so.
It costs nothing while it is not typed: no frame work, no memory; a word's state is on its stack while it runs
(docs/performance/DEBUG_COST.md).

### Selling by script

Since v0.0.75 a script sells to a merchant the way a player does, and since v0.0.75-dev8 through the Barter window: in
the open conversation the Barter row is chosen, then the player's grid (End and Right from the merchant's), the cell of
the player's thing, the count into the offer, then Offer. Every choice is a key of the window as in a purchase, so the
sale is the window's own: the speaker's Service Refusal is asked before the window opens, the price is the one the
window offers (the original's barter offer from disposition and Mercantile, the item's condition counted, the haggle at
that price), the merchant must have that much gold, a thing stolen from the merchant or its faction is taken back
instead, and the gold goes from the merchant's purse to the player with the trade's own sound. Nothing is taken or given
around the window: the word reads what the presses did (the player's gold, the count carried, the merchant's gold,
before and after) and says so.

- `dbg barter sell ITEM [COUNT]`, with the merchant's conversation open (its topics, or its Barter window): ITEM is the
  record id of a carried thing (any case) or its name, COUNT 1 to 100 (1 by default), all of them in one offer at the
  window's price for them together. A count above what is carried is refused before anything is sold. The window is
  closed after a refusal in it.
- `dbg barter sell ITEM COUNT offer N` types N into the offer, `dbg barter sell ITEM COUNT max` presses the window's
  Max Sale (the merchant's gold asked), before Offer. A merchant who holds less than the things' price can still buy
  them for all he has: Max Sale asks no more than his gold, an offer no worse for him than his own is taken without a
  roll. Asking more than the window offers may be refused by the haggle (offer refused). The done line names the offer
  made, as a purchase's.
- `dbg barter` (or `dbg barter status`) with the keys on the player's grid names the things it shows with the price
  offered for each; a thing the merchant does not take with `summoned (sBarterDialog9)` or `not bought here
  (sBarterDialog4)` in place of its price.

The word ends with one line a script waits for: `done:`, `REFUSED:` or `FAILED:` (as a purchase's). The refusals, by
kind: no barter, service refusal; summoned (the game's line sBarterDialog9) and not bought here (the merchant's Barter
flags leave its kind out, or it is a key or gold: sBarterDialog4), asked first: since
BARTER-PLAYER-GRID-LEAVES-OUT-UNBOUGHT-75 the player's grid lists such a thing as the original does, and the word
chooses its cell and presses Enter as a player does; the window refuses it (its line and the thing's put-down sound,
nothing into the offer, no count box) and the word closes it; not carried (none carried, or fewer than COUNT); not
offered (the player's grid does not show the thing for another reason: the werewolf robe, a full grid); then the
window's own at the Offer: merchant cannot pay (sBarterDialog2),
offer refused (an offer N above the window's price, refused by the haggle), stolen goods (the merchant's line
sNotifyMessage49 naming the thing, the thing taken back, the theft reported and the conversation ended, so nothing is
left to close).

Worn things are sold too (BARTER-SELL-PAGE-HIDES-WORN-KIND-75), as the original lists them: a kind
with copies worn shows them as a cell of their own, first in the player's grid, with the inventory's worn picture, and
its other copies as their own cell. The word takes the first cell of ITEM, so the worn one; the window takes a worn copy
off as it is offered (an arrow stack in its slot only when all of it is offered), and that copy, with its own
condition, is the one sold. A COUNT above that cell's is refused as not carried, the line naming what the cell holds.
`dbg barter status` marks such a cell `worn`, or `taken off` once all of it was taken off. The window's earlier
"equipped" refusal is gone with it.

```
dbg interact ref R walk
waitfor line "interact: done: dialogue opened" timeout 120
dbg barter sell ingred_diamond_01 2
waitfor line "barter: sell: done: 2 ingred_diamond_01 " timeout 10
dbg autodialogue guided goodbye
waitfor line "Autodialogue: done: OK" timeout 60
```

```
barter: sell: offer: 2 ingred_diamond_01 "Diamond" for 375 gold (the window offers 375), gold 300 -> 675, carried 2 -> 0, the merchant's gold 600 -> 225
barter: sell: done: 2 ingred_diamond_01 ("Diamond") to Ra'Virr (reference R) for 375 gold (375 for 2), gold 300 -> 675, carried 2 -> 0, the merchant's gold 600 -> 225; the Barter page closed
barter: sell: done: 3 ingred_diamond_01 ("Diamond") to Ra'Virr (reference R) for 225 gold (offered 225, the window asked 562), gold 300 -> 525, carried 3 -> 0, the merchant's gold 225 -> 0; the Barter page closed
barter: sell: REFUSED: offer refused: 400 gold offered for 2 ingred_diamond_01 "Diamond", the window offers 375 (the haggle's own refusal, sNotifyMessage9); 0 of 2 sold for 0 gold, gold 300 -> 300, carried 2 -> 2, the merchant's gold 600 -> 600; the Barter page closed
barter: sell: REFUSED: merchant cannot pay: 2 ingred_diamond_01 "Diamond" sell for 375 gold, Ra'Virr (reference R) has 40 (the window's own refusal, sBarterDialog2); 0 of 2 sold for 0 gold, gold 300 -> 300, carried 2 -> 2, the merchant's gold 40 -> 40; the Barter page closed
barter: sell: REFUSED: not carried: 2 iron dagger "Iron Dagger" asked, the player carries 2, its first cell holds 1 (worn copies are a cell of their own); the Barter page closed
barter: sell: REFUSED: not bought here: Jobasha (reference R) does not buy ingred_diamond_01 "Diamond": its Barter flags leave that kind out (the original's sBarterDialog4); the Barter page closed
barter: sell: REFUSED: summoned: bound_dagger "Bound Dagger" is a summoned thing, never sold (the original's sBarterDialog9); the Barter page closed
barter: sell: REFUSED: stolen goods: bk_guide_to_balmora "Guide to Balmora" offered to Jobasha (reference R), from whom or whose faction it was stolen: 2 taken back (the original's sNotifyMessage49 and the theft), the conversation ended; 0 of 2 sold for 0 gold, gold 300 -> 300, carried 2 -> 0
```

The lines above are a pattern (R the merchant's placed reference; the prices and purses an example's, not read from
the game). The quest verdict (`tools/quest_ladder.py`) reads such a sale as played: a sell stage holds the `done:`
line, its gold received and its count sold (tests/macros/README.md). The cost is a purchase's: nothing while it is not
typed; its state is on its stack while it runs (docs/performance/DEBUG_COST.md).

### The player's gold and its transactions

Since v0.0.75 a script reads the player's gold, and every change of what the player carries, from the console log, so
a trade, a fare, a reward or a hand-over is checked against what moved:

- `dbg gold` prints `Gold: N carried (gold_001)`: the count of `gold_001` in the inventory, the same number a script's
  `player->GetItemCount gold_001` reads.
- `dbg transactionlog on` prints, from then on, one line for every change of anything the player carries: the item's
  id and game name, the count before and after, the change and its cause, with the other side where the game knows it
  (the merchant, the container, the person, the script). A deal that moves several things at once (a barter offer
  accepted, a service paid, a dialogue result's reward or hand-over, a gift, potions brewed, an item enchanted) prints
  one more line when it ends: what the player gave and what he received. `dbg transactionlog off` stops it and gives the
  sums while it was on; `dbg transactionlog` alone (or `status`) says whether it is on and the sums since it went on:
  the changes, the deals, the gold gained and lost, the net, and the gold now.

```
Transaction: ID "NAME": 1 -> 0 (-1); cause: sold to REC (reference R)
Transaction: gold_001 "Gold": 300 -> 310 (+10); cause: barter with REC (reference R): the offer's balance (ID first); the merchant's gold 5000 -> 4990
Transaction: deal: barter with REC (reference R): 0 bought, 1 sold; the merchant's gold 5000 -> 4990; the player gave 1 ID "NAME"; received 10 gold_001 "Gold"
Transaction: gold_001 "Gold": 310 -> 280 (-30); cause: travel fare to Balmora from REC (reference R), 30 gold; the provider's gold 1000 -> 1030
Transaction: deal: travel fare to Balmora from REC (reference R), 30 gold; the provider's gold 1000 -> 1030; the player gave 30 gold_001 "Gold"; received no item
Transaction: ID "NAME": 1 -> 0 (-1); cause: RemoveItem 1 by script SCRIPT on reference R
Transaction: gold_001 "Gold": 280 -> 380 (+100); cause: AddItem 100 by script SCRIPT on reference R
Transaction: deal: dialogue result: REC (reference R), topic "TOPIC", entry N; the player gave 1 ID "NAME"; received 100 gold_001 "Gold"
Transaction: ID "NAME": 3 -> 2 (-1); cause: a potion drunk (OpenMW Actor::consume)
Transaction: ID "NAME": 20 -> 19 (-1); cause: a round shot (OpenMW weaponanimation.cpp releaseArrow)
Transaction: ID "NAME": 0 -> 1 (+1); cause: pick-up: ID, reference R, owned
Transaction: gold_001 "Gold": 380 -> 370 (-10); cause unknown, asked from 0x0012ab34 (tools/map_pc.py names it from the link map)
```

The lines above are a pattern (ID an item id, NAME its game name, left out when the record has none; R a placed
reference, REC a record id, SCRIPT a script id; the counts an example's). A path inside another adds its words after
the outer one's ("enchantment, ... from REC ...; enchanting: NAME made of ID with ID"), and a deal inside another is
part of it: one sum. A deal lists twelve kinds and counts the rest. The causes named: a barter's purchase, sale and
balance (the merchant and its gold before and after), the merchant taking back what was stolen from it, a bribe, a
service (a travel fare, training, a spell bought, a spell made, an enchantment, a repair: the speaker and its gold
before and after), a script's AddItem, RemoveItem, Drop, AddSoulGem, RemoveSoulGem and DropSoulGem (the script named:
a dialogue result's reward, hand-over or gift, a guard's fine; a line typed at the console runs as a script line too),
the console's AddItem and RemoveItem, a container's take or put (stolen from its owner when it was), a pick-up (owned
when it was) or a drop, a plant harvested, a companion's share and a body's search, stolen goods confiscated when a
fine is paid or in jail, a potion drunk, an ingredient eaten, ingredients used and potions made by alchemy, a scroll
read, a round shot or a weapon thrown, a light burnt out or put out in the water, a lockpick, probe or repair tool worn
out, a soul gem spent on an enchantment or a recharge, a bound item given or taken by its spell, the werewolf form's
robe, the opening's papers, the census captain's reward, the courtyard ring, the starting outfit, and the debug
commands that give or take things (`dbg give`, `dbg inventory grant` and `wear`, `dbg torch`, `dbg gym`,
`dbg cycleitems`, `dbg soulgem`, `dbg weapon`). A change made by any other path still prints its line, with the address
of the code that asked for it: `tools/map_pc.py` names the function from the build's link map. A test walks every call
in the engine that changes the player's things and fails on one without a cause (tests/test_goldlog.py).

All of them hang on the one place where an item count changes (`engine/aga/src/aw_state.c`), so no path is left out
by a missing copy of the rule. A load, New Game and the save's own rows set the counts without a line (the next line's
count before is the loaded one). The switch is not saved; New Game and a load keep it. The lines print with the debug
text switched off too, as the lines of `dbg events` do. While off it costs one pointer test per change of an item
count and nothing a frame (docs/performance/DEBUG_COST.md).

### Using, equipping and selecting by script

Since v0.0.75 a script uses a carried thing (a scroll too), puts one on, or selects a scroll or a spell to cast the way a player does:
through the game's own windows, opened with their own keys. `dbg consume` and `aw_inventory use` stay what they were,
the inventory's Use without its window (the `consume` shortcut of the macro checker), and `aw_magic select` the
selection without the Magic window.

- `dbg inventory use ITEM [COUNT]`: the inventory window opened with the key the player bound to it (I by default),
  pressed as the keyboard gives it, so the opening asks everything it asks of the player (in play, the story allowing
  the inventory, the player's controls, alive, not a werewolf); its All tab (Tab), ITEM's row (its record id, any case,
  or its name; Home and the Down arrow, each press checked), the window's use key (E by default) COUNT times (1 to 20),
  then Esc. A potion is drunk and an ingredient eaten by the window's own action, with its sound and its notice line.
  A scroll is cast by it, one a word: the use key closes the window and casts it at once, as for the player, with the
  same refusals, which the word prints (`REFUSED: not cast:` magic is off, the player is paralysed, a cast is still
  under way: about a second after the last one). Selected in the Magic window instead (below), a scroll waits for the
  attack. Since v0.0.76 a book, a note or a scroll to read is read by it, one a word: the use key closes the window
  and the reader opens it, as for the player (`done: ... carried 1 -> 1; the reader opened it`), and the reader's own
  words go on from there (`dbg reader status`, `view N`, `original`, `back`, `close`); its script taking the use or a
  fight keeps the window open with its line (`REFUSED: the window refused: ...: "You cannot read during battle."`).
- `dbg inventory equip ITEM`: the same with the use key once on a thing that is put on (a weapon, armour, clothing, a
  ring or amulet, a light, a lockpick or probe); the window's own equip, its refusal line (a beast race's boots), its
  sound and the item's script.
- `dbg magic select ITEM`: the Magic window opened with its own key (O by default; a character, the story allowing it,
  not a werewolf), the row of a scroll or another magic item (its record id or its name) or of a spell or power (its
  name), the Up and Down arrows to it, Enter, Esc. `dbg ready magic` and the player's attack then cast it.

Each word ends with one line a script waits for: `done:`, `REFUSED:` (the game's own refusal, by kind: window shut,
naming the check of the opening that kept it shut; not carried; not usable, naming the item's action; not cast, naming
why; not equippable; already worn; the window refused, with the window's own line; not listed; no casting) or `FAILED:` (the window could
not be worked: another window or the console has the keys, no key bound, a box over the list, a key that did not move
the selection, a window that did not close). The window is closed after a refusal in it, as a player closes it. The
record id in the lines is in lower case; a spell or power has none (`-`).

```
dbg inventory use p_restore_agility_s
waitfor line "inventory: use: done: 1 p_restore_agility_s " timeout 10
dbg magic select sc_ondusisunhinging
waitfor line "magic: select: done: sc_ondusisunhinging " timeout 10
dbg ready magic
```

```
inventory: use: done: 1 p_restore_agility_s ("Restore Agility") with the inventory window's own keys (row 4 of 12, All; E), carried 5 -> 4; the window said "Drank Restore Agility"; the inventory window closed
inventory: equip: done: 1 chitin_cuirass ("Chitin Cuirass") with the inventory window's own keys (row 2 of 12, All; E), worn 0 -> 1; the window said "Equipped Chitin Cuirass"; the inventory window closed
inventory: use: REFUSED: window shut: the inventory key (I) opened nothing: the player is a werewolf (the inventory stays shut)
inventory: use: done: 1 sc_ondusisunhinging ("Ondusi's Unhinging") with the inventory window's own keys (row 9 of 12, All; E), carried 1 -> 0; the scroll was cast; the inventory window closed
inventory: use: REFUSED: not cast: sc_ondusisunhinging ("Ondusi's Unhinging"): the player is paralysed (the use key E), carried 1 -> 1; the inventory window closed
inventory: use: REFUSED: not usable: iron_dagger ("Iron Dagger")'s action is Equip, not a drink, a meal, a scroll's cast or a read; the inventory window closed
magic: select: done: sc_ondusisunhinging ("Ondusi's Unhinging"), a magic item, with the Magic window's own keys (row 9 of 9; Enter); the window says "Ondusi's Unhinging: cast once, 1 carried"; the Magic window closed
```

The lines above are a pattern (the rows, counts and the footer an example's, not read from the game). The quest
verdict (`tools/quest_ladder.py`) reads a use or an equip as played: a use stage holds the `done:` line and its count
carried or worn (tests/macros/README.md), and a cast stage names the Magic window's selection with the cast. The words
cost nothing while they are not typed: no frame work, no memory; a word's state is on its stack while it runs
(docs/performance/DEBUG_COST.md).

### Repairing by script

Since v0.0.75 `dbg inventory repair` repairs every damaged weapon and armour piece the player carries with the repair
tools the player carries, as a player does it, until each piece is full or no tool has a use left. It takes no item:
the tools are the player's own (bought, found), never given by the word. Each tool is used from the inventory window
with its own keys, as `dbg inventory use` does (the window opened by its key, the All tab, the tool's row, the use key),
which closes the window and opens the tool's repair list; in the list each try is Home, the Down arrow to the piece's
row (each press checked) and Enter, and Esc closes the list when the tool still has uses. The list's own code does the
try, as for a player's click: a use of the tool spent first, win or lose; the roll 0 to 99 at or below (0.1 Strength
plus 0.1 Luck plus Armorer) times the fatigue term repairs the larger of 1 and fRepairAmountMult times the tool's
quality times the roll points, up to full, and trains Armorer; a failure changes nothing else. A copy used up goes and
the next copy of the same tool goes on in the same list; with none left the list closes (OpenMW 0.53
apps/openmw/mwmechanics/repair.cpp 20-113 and apps/openmw/mwgui/repair.cpp; the UESP Armorer and repair-tool pages
give the same tools and rule, with the fatigue term as a divisor, which OpenMW reads as a product).

The original leaves the choice of tool and piece to the player; the word's order is its own: the weapon in hand first,
then the other worn pieces, then the carried ones; the tool of the lowest quality first, then the one with the fewest
uses left. The chance does not depend on the tool and the quality only sets the points of a success, so the cheapest
tools restore fewer points per use, waste less at the top of the condition, make more successful tries (each an Armorer
use) and keep the better tools for later.

Before and after every try the word reads the piece's condition, the tool's copies and uses, the list's try and
success counts, the roll and the chance, and Armorer's value and progress, and checks the try against the rule: no box
over the list before a key; one try for one Enter; one use spent (at the last use the copy gone and the next one full);
repaired exactly when the roll is at or below the chance; a failure changes neither the piece nor Armorer; a success
adds the rule's points up to full (the piece's condition read from the inventory, and the list's row agreeing with it)
and gives Armorer progress (below 100); the list shut once the tool's last copy is used up. The tool's row is found by
its record id only. A try that breaks the rule is the word's `FAILED:`. A fight is no reason to refuse: the inventory
opens in one, and OpenMW 0.53's repair window and rule check for none. Its lines:

```
dbg inventory repair
waitfor line "inventory: repair: done: " timeout 30
```

```
inventory: repair: start: 3 damaged (1 in hand, 1 worn, 1 carried); tools repair_prongs 2x25 q 0.50, hammer_repair 1x20 q 0.80; Armorer 20+0.150
inventory: repair: tool: repair_prongs ("Repair Prongs") used with the inventory window's own keys (row 7 of 15, All; E), carried 2; the inventory window closed
inventory: repair: try 1: iron war axe in hand 31 -> 31/36, repair_prongs (quality 0.50) roll 71 at chance 37.50: failed; uses 2x25 -> 2x24; Armorer 20+0.150 -> 20+0.150
inventory: repair: try 2: iron war axe in hand 31 -> 36/36, repair_prongs (quality 0.50) roll 12 at chance 37.50: repaired (+5 of the rule's 18); uses 2x24 -> 2x23; Armorer 20+0.150 -> 20+0.174
inventory: repair: done: all full: 3 repaired to full; 9 tries, 4 repaired, 5 failed; tools repair_prongs 2x25 -> 2x16; Armorer 20+0.150 -> 20+0.245
inventory: repair: done: out of tools: 1 still damaged (nordic_ringmail_cuirass worn 120/200), no repair tool with a use left; ...
```

The lines above are a pattern (the counts and numbers an example's, not read from the game). `inventory: repair:
REFUSED:` is the game's refusal (not now: a window open, the console with the keys, no game; or the inventory window's
refusal of the tool, its line above); `FAILED:` a key that did not do what it should or a try that broke the rule. The
word costs nothing while it is not typed (docs/performance/DEBUG_COST.md). The reusable segment
`tests/macros/mechanics/repair/seg_repair_all` runs it with the reads around it (tests/macros/README.md).

### Scripted input at a set pace

Since v0.0.75 a test run's window input can be slowed down to be watched. `dbg menudelay MS` sets a pause of MS
milliseconds (0 to 10000) before each scripted key press in a window (the menus, a conversation, character creation,
the name entry) and the glide time of each scripted pointer move: the pointer travels to its target over MS
milliseconds through the mouse's own input path, in steps that add up to the move, and rests on its target for MS
milliseconds before a press; a release follows in the next frame. `dbg menudelay 0` or `dbg menudelay off` (the
default) gives every scripted input at once, as before. `dbg menudelay` alone prints the status line, `Menu delay: off
(...)` or `Menu delay: 400 ms before each scripted window key press and over each scripted pointer move (...)`, with
the count of inputs still waiting.

Only the timing of scripted input changes: what is pressed, clicked and moved, and the game's state, are the same as
at full speed. The setting is not saved: a load and New Game set it off and drop the inputs still waiting (a button
pressed by them is released), so a run is never left slow by accident. `dbg pointer`, `dbg autodialogue`, `dbg
charactermenu`, `dbg menu pick` and `dbg exitmenu` go through it; `dbg travel ride` still presses its keys at once. With a delay set, `dbg pointer move`
prints `Pointer move queued` at once and `Pointer glide done` with the pointer's place when the glide has ended; `dbg
pointer to` refuses while inputs still wait (the pointer's place is not known yet). While scripted input waits for the
delay, the running script step's clock and the batch's stand still, as they do while an event's handler runs: a
`waitfor` or `sleep` and the batch's timeout never run out because of the delay. `dbg autodialogue` waits for its last
move or click before it looks again, and its own waits leave the delay out too. Off, it costs one pointer test a frame
and nothing allocated; on, one look at the queue a frame (docs/performance/DEBUG_COST.md).

### A watchable pace

Since v0.0.75 an automated playthrough can be slowed to a pace a person can follow while it runs, for instance on the
Toolkit's Live Feed. `dbg watchpace on` turns it on, `dbg watchpace off` (the default) turns it off, and `dbg
watchpace` alone prints the status line, `Watch pace: off (...)` or `Watch pace: on: ...` with the turns and reading
pauses made since it went on. Off, the automated play runs as fast as the game's rules allow, as before.

With it on:

- The automated walk and aim (`dbg goto`, `dbg interact`, `dbg view walk`, `dbg aim YAW PITCH`, `dbg aim actor`,
  `dbg aim follow` and the fight helper of `dbg fightallhostiles`) turn the view at 120 degrees a second, round and up
  and down, instead of in one frame: a half turn takes 1.5 s. It is never faster than the game's own turn keys turn
  the view (`cl_yawspeed` 140 and `cl_pitchspeed` 150 by default). While the view turns, the walk waits: its move keys
  are up and its next decision comes when the turn has ended. A walk's own small steering turns, within one frame's
  share of the rate, pass as they are. If something else turns the view during a turn (a teleport, a door to another
  scene, the player's own mouse), the turn ends there.
- A scripted key or click that answers text not read yet waits a reading pause first: a message box, the new text of
  a conversation since the last scripted press, a book or scroll page, and a notice shown over them (the journal's
  "Your journal has been updated."). The pause is 1 s for each 3 words (180 words a minute), 1.5 s at least and 15 s
  at most, and the console says `Watch pace: a reading pause of 4.3 s for 13 words (the message box) before the
  scripted press`. The text counts as read once its pause was given, so the press after it goes at once. It waits in
  the same queue as `dbg menudelay` (`dbg pointer`, `dbg autodialogue` and `dbg charactermenu` go through it, and
  `dbg reader take` and `dbg reader close` print `reader: take: waits for the page's reading pause (dbg watchpace)`
  and their `done` line after it); a pointer move never waits to read.
- No script step starts while a turn or a reading pause is under way, so the command after a turn or a press comes
  after it, as a player's would. A running step's clock and the batch's stand still for that time, as for `dbg
  menudelay`: a `waitfor`, a `sleep` and the batch's timeout never run out because of the pace, and the walk's own
  waits and stall checks leave the turn out as well.

Only the timing changes: what is pressed, clicked and walked, and the game's state, are the same as at full speed. The
setting is not saved: a load and New Game set it off. Reading pauses already queued when it is turned off still run
out. The watch profile of `tools/engine_smoke.py` (`--watch`) turns it on together with `dbg menudelay 300`, which
paces the windows' own keys and the pointer's glides; the two stay separate commands, so a run can use either alone.
Off, it costs nothing: none of its hooks is set and nothing is allocated; on, one view compare a frame in the move hook
and a count of the shown words before each scripted press (docs/performance/DEBUG_COST.md).

### Am I stuck?

Since v0.0.75 an automated run that cannot move says so, where, and how hard it tried, instead of ending minutes later
as a timeout. `dbg stucktest` runs the test: the player's own movement keys, never a teleport, a noclip or a written
position, in this order: a short walk forward, then forward-right, right and on round the 8 directions of his facing
(the keys a player would hold, W and D together for forward-right), then the same 8 running (Shift), then the same 8
with a jump. Each try holds its keys for 1 s (a hop: until he has left the ground and landed again, 1.5 s at most),
then waits up to 1 s for him to stand, swim or float again. What counts is the furthest he got from where the try
began, measured only while his body is held (on the ground or a slope, wading, swimming, walking on water,
levitating): the top of a jump, a fall and a body inside a solid or fallen out of the world never count. The test ends
at the first try that moves him more than the threshold:

```
Stuck test: begins (auto: the move keys held 3 s without 8 units) at map vf2380, Exterior, cell 18,3 (Azura's Coast Region), local ..., global ..., facing W 270 P:19: walk, run and hop in 8 directions round the facing, more than 8 units counts, 40 s at most; body GROUND, fatigue 180 of 250
Stuck test: try 1 of 24, walk forward: 0.4 units, body GROUND, fatigue 180 -> 180
Stuck test: try 2 of 24, walk forward-right: 9.6 units, body GROUND, fatigue 180 -> 180
Stuck test: unstuck by try 2 of 24, walk forward-right: 9.6 units (more than 8) after 2.1 s; at ...; the run goes on
```

and the run goes on from where that try left him. When no try does within the time limit, or all 24 are made, it is
a failure of its own, never a pass or an intervention:

```
STUCK: no try moved him more than 8 units in 31.2 s (24 of 24 tries made; begun by auto: ...): at map M, Interior or Exterior, cell C (Region), local X Y Z, global X Y Z, facing W 270 P:19; feet local X Y Z; body STATE; fatigue F of M (F at the start); gains walk F 0.4 FR 0.0 R 0.2 ...; run F ...; hop F ...; the walker's last refusal: TEXT
```

The line carries what a report needs to find the spot again: the map, Interior or Exterior, the cell and region, the
local and global position, the facing and tilt (as the debug HUD shows them), the feet, the body's state (traced:
inside a solid, fallen through, outside the loaded collision), the fatigue (an exhausted runner jumps less), each try's
gain, and the walk's last refused point when a walk was under way. Then the walk under way ends `failed: stuck`, the
script step running fails with the line's place and body (`batch ID step K/N failed in ...: ... (STUCK: ...)`) and is
not tried again, and the batch stops even with `onerror continue`: a body that cannot move fails every step after it.
The playthrough ledger counts it as its own kind of failure, `stuck`. In the assisted lane (`dbg lane assisted`, [Go
to and use](#go-to-and-use)) a `dbg goto` or `dbg interact` walk, run, outdoor point or flight under way takes its
teleport instead, once: the STUCK line is printed the same, the run says `stuck (...); teleport-assisted from here`,
its done line says `after a STUCK (dbg stucktest)` and `teleport-assisted` with the STUCK's place in its route (an
intervention for the quest ladder, never a played pass), and the batch goes on. A STUCK with no such walk under way,
or after its teleport, still stops the batch.

- `dbg stucktest auto` (the default): the test begins by itself when a `dbg goto` or `dbg interact` walk has held the
  move keys for 3 s without gaining 8 units (longer than the walk's own 1.5 s stall checks, so its recoveries come
  first). It never begins for a script's own held keys (a collision test pushes into a wall on purpose) or the
  player's own hands.
- `dbg stucktest on`: the same, for any held move keys, the player's and a script's too.
- `dbg stucktest off`: never by itself (a test under way ends without a verdict).
- `dbg stucktest now`: the test at once, from where he stands.
- `UNITS` and `SECONDS` after any of them: the threshold (1 to 256 units, 8 by default, the walk's own stall gain)
  and the time limit (5 to 300 s, 40 by default). A gain of exactly the threshold does not count.
- `dbg stucktest` alone: the status line, with the tests made and their verdicts since the start.

While the test runs, it holds the frame: the walk, `dbg aim follow` and `dbg view walk` wait, their clocks and the
script's (a `waitfor`, a `sleep`, the batch's timeout) stand still, and no script step starts until its verdict. When
the game takes the keys for 2 s in a row (a script's DisablePlayerControls, the opening, a window, a knock-down), the
test ends without a verdict, `Stuck test: no verdict: the game took the movement keys ...`: that is not his body being
stuck. A load or New Game during a test ends it without a verdict too. Shift and the jump key are put back as the test
found them. The setting is not saved. Off, it costs two pointer tests a frame; in auto, one call a frame that looks
whether a walk runs, and a few compares while one does; during a test, the body's state a frame with two box traces
(docs/performance/DEBUG_COST.md).

### Landing check

Since v0.0.75 `dbg landing on` looks at where the player ends up after anything that moves him other than his own
step: a load (a door, travel, a teleport, a script's Position or PositionCell, Mark and Recall, Divine and Almsivi
Intervention, a saved game, a region crossing), a jump or a fall, going under to swimming depth or coming up from it,
and Levitate or Water Walking ending. In the game a player can land anywhere (a roof, a rock, the water, another
floor), so an unusual landing is never a failure: the check prints a warning with its evidence and the run goes on. It
never moves the player, puts him on a floor or teleports him, and it never ends a walk or fails a script step.

It waits until his body has settled: held by something (standing, a slope, wading, swimming, the water's surface,
Levitate) for 0.5 s in a row. A body still held by a load or an arrival (TRANSITION, not a failed landing), in the air,
or over ground whose collision is still loading is waited for, never judged on the spot; one that has not settled after
12 s is judged as it is. Noclip, `dbg vanish` and the debug flight are not judged. A newer change takes the place of a
check under way, except that a load's check runs on through the fall or the swim that follows it. Then one traced look
(the same body query the walker reads when it counts a point) decides, and only an anomaly prints a line:

```
Landing: WARNING: fallen through: his feet under the terrain's lowest height, nothing under him, after a load (door REF) into MAP (settled, 0.6 s after it began): at map M, Interior or Exterior, cell C (Region), local X Y Z, global X Y Z, facing W 270 P:19; feet local X Y Z; body EMBEDDED (traced); surface: no floor within a step under the box, ground entity -1; water level 0, contents -1; velocity 0 0 -40; Levitate off, Water Walking 0; the load asked (marker) X Y Z, the spawn placed him at X Y Z: reached; a warning only: nothing moved, the run goes on
```

The anomalies:

- his box inside a solid (STARTSOLID, or ALLSOLID when wholly inside one);
- fallen through (EMBEDDED: his feet under the terrain's lowest height with nothing under him);
- still outside the loaded collision (UNLOADED), still in the air (a fall that does not end) or still held after 12 s;
- after a load, the arrival it asked for missed: placed more than 48 units across from the asked point (the load's own
  "placed ... instead" line: the scene's spawn or another fallback); for a door, travel or a room's point, placed more
  than 32 units above its marker or settled more than 96 below it (its search stands him from 8 above to 88 below);
  for a teleport with a height (`dbg tp X Y Z`, a script's Position, Recall or an Intervention outdoors), his feet more
  than 32 above that height or more than 64 below it (the arrival hold's own line); for a door or a teleport without a
  height, settled more than 64 below where he was placed. A saved game asks for no point (it sets his place itself), a
  region crossing keeps the very place he had. The step of `dbg tp` to a being, beside it, is measured from where the
  load placed him, so it is no miss. Exactly on a line is no miss.

An ordinary jump, fall or swim gives no line, only a count. `dbg landing` alone gives the status: on or off, the
landings judged by kind, the warnings by kind, the last warning and the check under way. `dbg landing now` looks at the
body where he stands, traced, and prints the same evidence whatever it shows (in the air or held: not settled yet).
`dbg landing off` stops it. Off is the default and nothing of it is saved: off, it costs one pointer test a frame and
one at each load; on, the body's flags and two point lookups a frame, the load's arrival copied at each spawn, and one
traced look (two box traces) for each landing judged (docs/performance/DEBUG_COST.md).

### What the use key would take

Since v0.0.75 `dbg focus` prints, in one line, what the use key would take if it were pressed now, read in the use
key's own order: whether the game has the keys, whether the opening, a character window or death holds the key,
whether the player is knocked down or out or paralysed, whether a script's DisablePlayerControls is on, the opening's
own object, the census office's registration (people only), then the frame's one focus. The line names its kind (a
person or creature, an item, plant or object, a load door, a hinged door, or nothing), its name, its record id and
reference, how far along the view it is met against the use key's reach for it, what holds the key back if anything,
and the place:

```text
focus: a person or creature: Fargoth (record id fargoth, reference R), 52 along the view, the use reach 72; nothing holds the key: a press takes it; at PLACE
```

`dbg focus ID` and `dbg focus ref N` add whether that is it (`; record id fargoth: it`, `not it`, or `it, held back`).
A batch waits for the same reading with the condition `focus ID` or `focus ref N` (`waitfor focus "caius cosades"
timeout 10`): true only when the use key would take a copy of that record, or that one placement, and nothing holds
the key back. A record id is matched among its placements in the scene in play (read once for each id and scene, at
most 64 there and 512 in all; an id with more there is named by `ref N`); a person or creature by its own record id,
so one a script placed counts too. Before, the only reading was `target NAME`, a person's name under the crosshair:
no object, no door and no record id, and a key held back still counted. It costs nothing until it is asked; one pass
over the id table for `dbg focus`'s record id of an object.

### Character creation by script

Since v0.0.75 `dbg charactermenu` works the opening's character windows the way a player works them, with their own
keys, so that a test run can play the opening from New Game with the character it names:

- `dbg charactermenu name NAME`: the name entry on the prison ship (`_` for a space): a wrong text is taken off with
  Backspace, each letter typed (Shift for a capital), then Enter.
- `dbg charactermenu ok`: Enter on the guard's movement hint that follows.
- `dbg charactermenu race RACE`, `class CLASS`, `sign SIGN`: the race window on the pier, the class step and the
  birthsign window in the census office. Each is picked by its record id or its name, in any case, with `_` for a space
  (`Dark_Elf`, `The_Steed` or `steed`; `dbg charactermenu list race` lists them): the arrows go the short way to it,
  Enter takes it, and its "Really choose" box is answered Yes. The class is taken from the class list (the class
  choice's second way; a question or the own class form open is left with Escape first). The race window's other rows
  (the sex, the face and the hair) are left as they are.
- `dbg charactermenu review`: the review's OK and its box.
- `dbg charactermenu status`, `stop`.

A step waits up to 300 seconds for its window to open, then looks at the window after each key until the window has
taken the choice: its last line is `charactermenu: race Nord: done (the race window took it)`, or `charactermenu: race
Nord: FAILED: ...` with why (the window did not open, closed with another choice, the console, a book window or the
container strip over it, 96 keys pressed without effect). Nothing in the game is set directly: every key goes in where a real key does, and at `dbg menudelay`'s
pace when a delay is set. A macro waits for the done line: `waitfor line "charactermenu: race $2: done" timeout 330`.
Costs nothing untyped: no frame work while no step waits.

### The menus by script

Since v0.0.77 the title menu, the pause menu, their questions and the credits are worked by a script the way a
player works them, with the menu's own keys, so that a run can start from the very start: the title menu's New game
row, its question and the intro video.

- `dbg menurows` names the open menu and lists what it draws, each with the rectangle it is drawn in (x y w h on
  the 320 by 200 screen), enabled or greyed, and the selected one. Its first line says what is open and what has the
  keys: `Menu rows: the title menu, keys menu`, `the pause menu`, `the question "Start a new game?" (Cancel / New
  game)`, `the credits choice "View credits for" (Morrowind / AmiWind)`, `the credits page "AmiWind"`, `Options
  (Prefs)`, `a video plays`, `play has the keys`, or the window of the game that is open. Then the rows of the title or
  pause menu (`Menu row N: X Y W H enabled selected "New game"`; a title row scrolled out of the list is `not
  shown`) and the title list's scroll (`Menu scroll: rows A to B of N shown, bar X Y 10 H`), a question's buttons
  (`Menu button N: ...`), the four buttons of the Duel page and its greyed TCP/IP (`Menu button N: ...`), the credits
  pages' or Options' tabs (`Menu tab N: ...`) and their Back button. On the
  title menu two more lines give the box as drawn and the title menu's style (`Menu box: X Y W H, style 3`, or
  `custom`) and the version line (`Menu version: X Y W H console font "AmiWind v..."`, or `hidden`;
  [the title menu's style](KEYMAPS.md#the-title-menus-style)).
- `dbg menu pick LABEL` picks a row of the title or pause menu or of the Extras pages, a question's button or a credits page by its label,
  in any case, `_` or quotes for a space (on a question also `yes` and `no`). It presses Up or Down the shorter way
  round to the row, the title list scrolling as the keys scroll it, then Enter; on a question or the credits choice
  Right to the button, then Enter; on the Duel page Tab to the button, then Enter; on the credits pages Right to the
  page named, or Enter for `Back`. Its last line
  names what is open then: `menu pick: done: Options: Options (Prefs)`, `menu pick: done: New game: the question
  "Start a new game?" (Cancel / New game)`; after a question's New game or Yes it ends `(the new game starts)`,
  after Leave `(the game ends for the title menu)`, after Exit `(the game quits)`. Refused with nothing pressed: a
  greyed row (the Arena setup's speed during a duel: `menu pick: REFUSED: Serial speed: greyed (the speed cannot change during a duel)`; New game when the disk has no opening; Save Game where
  saving is not allowed), a label the screen does not have (`dbg menurows` names them), a video, Options, the save
  or load window or a window of the game. FAILED: the console has the keys, a key changed nothing, or 16 keys did not
  get there.
- `dbg exitmenu` presses Escape, as a player does, until play has the keys: the pause menu closes, Options and a
  question are left, the credits go back, a window of the game closes, a video is skipped. On the title menu it
  stops there (`exitmenu: done: the title menu, no game: dbg newgame starts one (Escape pressed 1 time)`); with
  nothing open it presses nothing (`exitmenu: done: play has the keys (nothing was open: no key pressed)`; Escape in
  play would open the pause menu), and on the title menu alone it is refused (`exitmenu: REFUSED: the title menu: no
  game: use dbg newgame`). Escape that changes nothing fails, naming what keeps the keys.

Every key goes in through the game's own key path and at `dbg menudelay`'s pace when a delay is set; one pick or
exitmenu runs at a time, and another is refused while its key waits. A macro waits for the done line: `waitfor line
"menu pick: done: Options: " timeout 30`. The reset commands have the other names a script reads best: `dbg newgame
[skipintro]` is `dbg completegamerestart`, `dbg backtomainmenu` and `dbg mainmenu` are `dbg restartgame`
([Game state reset](GAME_STATE_RESET.md)). The macros `mechanics/menus-options/newgame_from_title_menu` (the title
menu's New game, the intro video watched, the prison ship), `mechanics/menus-options/title_menu_round_trip` (New game,
back to the title menu, Options, the credits, Extras) and `quests/main/opening_from_title_menu` (the opening from the
title menu to the census office's door) use them; their steps are `mechanics/menus-options/seg_title_new_game INTRO`
(`play`, or `skipintro`: Escape once the video has started). Costs nothing untyped: no frame work, nothing allocated;
the goal of a pick (52 bytes) and the menu's open flag are static.

### The macro library

Since v0.0.73 the automated play tests are kept in one library, `tests/macros/`, each run by its name the same way
from the console, from this smoke and from a test farm ([tests/macros/README.md](../tests/macros/README.md); the
index of every entry is [MACROS.md](MACROS.md)). The first folder is the kind of test: `gym/`, `mechanics/` (by the
feature it tests), `sweep/`, `quests/`, `routes/`, `regression/` (by register entry) and `smoke/`. Every file starts
with a typed header of `#%` lines: what it tests, the feature and register entries, the kind of run (full gameplay or
with debug help), the evidence level it can reach, every debug shortcut its steps take, the start, the places with
their coordinates, the expected events, a time budget and its last pass. Three formats:

- `.awdbg`: a script the game runs itself (the steps above; the header is comments to the game). A recorded macro is
  one the game writes itself: `dbg recorder macro NAME` records play, and its stop writes `awdbg/NAME.awdbg` (kind
  `recorded`, its header and start place from the game) and the recording `awdbg/NAME.awr` beside it, which its steps
  replay ([GAME_RECORDER.md](GAME_RECORDER.md), "Macros: record, save, repeat"). `tools/macro_library.py import
  awdbg/NAME.awdbg` takes both into the library; `session NAME` carries the recording with `awrec` lines.
- `.session`: a session of this smoke, either its own lines or a pointer to an existing session file or look book page,
  which it runs as it stands (never a copy).
- `.stack`: other entries run one after another (`run NAME`, or `run NAME steps N ...` for some steps of a journey).

`tools/macro_library.py check` refuses a file without a valid header, a step the game would refuse, a reference to an
entry, file, save or look book page that does not exist, a shortcut the steps take but the header does not declare,
an evidence level the shortcuts rule out, a name or test that is there twice, and a recorded macro without its
recording, without the place rows the game wrote, or whose steps do not replay every frame of it; the gate runs it
(`tests/test_macro_library.py`). `session NAME` writes the session that runs an entry (an `.awdbg` entry's files go
into the remote folder with `awdbg` lines, then `script NAME`), `plan NAME` lists the runs of an entry or a stack as
commands for a farm, and `index write` renders [MACROS.md](MACROS.md). In the game, the same `.awdbg` files run with
`dbg script run NAME` from `awdbg/` of the remote folder or the game folder. Nothing of the library stays in the
game's memory: a script is read when it is run.

Since v0.0.74 a quest is played as one macro per stage of the quest on the same executor: `dbg goto` and `dbg
interact` for the way, `dbg autodialogue` for the conversation, `dbg fightallhostiles` and `dbg autoheal` for a fight
on the way, `on EVENT call` for what the run has no answer for, and assertions on the journal and the items. The first
is `quests/main/opening_seyda_to_caius`, the main quest's opening. `tools/quest_ladder.py RUN/logs/console.log` reads
the run's log and names the first rung of the quest failure ladder that failed (the NPC there, the approach, the
window, the topic, the answer picked, its script, the journal, its notice, the state over a save); how to run one and
the ladder itself: [tests/macros/README.md](../tests/macros/README.md), "Quest runs".

## Which interface does what?

| Interface | Useful work | Evidence and limits |
| --- | --- | --- |
| UAE console debugger | Guest CPU registers, memory, disassembly, breakpoints and watchpoints | Stock documented facility; command availability depends on build |
| Emulated serial port | Logs and, with the guest AUX driver, an AmigaDOS shell in a host terminal | Stock documented transport; it does not itself provide a memory RPC API |
| Save states | Return to a prepared point within the same build | Documented slots and startup loading; validate CPU/JIT/disk compatibility |
| Frame screenshots | Save full or cropped Amiga frames | Documented capture; unattended triggering is a separate integration task |
| Lua remote shell / remote debugger forks | Potential scripted control and memory access | Optional version-specific extensions; do not assume stock support |

The debugger addresses **guest 68k memory**. A guest address is not a pointer
into the host process. Reading guest RAM through an emulator is also distinct
from programming the Amiga's hardware DMA channels.

## Start with an isolated development configuration

Copy a complete, working configuration and its writable disks. Keep the normal
playtest configuration available. Use explicit output directories and record
the emulator version, machine settings, engine checksum and all disk hashes.
Do not edit a filesystem from the host while the guest may cache or write it.
The [FS-UAE hard-drive guide](https://fs-uae.net/docs/hard-drives/) explains the
mounted-directory caching issue.

Merge this fragment into that development configuration; it is not a complete
boot configuration and supplies neither ROM nor disk paths:

```ini
console_debugger = 1
initial_input_grab = 0
automatic_input_grab = 0
fullscreen = 0
screenshots_output_mask = 3
```

On a Linux terminal, start the existing emulator with the copied configuration:

```sh
fs-uae --stdout /absolute/path/AmiWind-debug.fs-uae
```

Keep the terminal attached. The official console-debugger option documents
F12+D in the emulator window; enter debugger commands and read their output in
the attached terminal. The emulator pauses while the debugger is active. Use the
actual debugger prompt as the synchronization boundary for a PTY controller,
not a fixed delay. Disabling input grab avoids capturing mouse/keyboard; it does
not promise that launching a window cannot receive focus. Hidden-window or
virtual-display execution needs its own capture/control verification.
Sources: [console option](https://fs-uae.net/docs/options/console_debugger/),
[debugging and input grab](https://fs-uae.net/docs/debugging/),
[keyboard shortcuts](https://fs-uae.net/docs/keyboard-shortcuts/).

## Inspect guest state before automating mutations

The v3.1.66 [debugger help and implementation](https://github.com/FrodeSolheim/fs-uae/blob/v3.1.66/src/debug.cpp)
provide these commands. Upper/lower case matters; replace placeholders with
addresses resolved for the current loaded program. Start with a small RAM range.

| Command | Purpose |
| --- | --- |
| `r` | CPU register state |
| `dm` | Guest address-space map |
| `m ADDRESS [LINES]` | Memory inspection |
| `d ADDRESS [LINES]` | Instruction disassembly |
| `f ADDRESS`, `fl` | Toggle a breakpoint; list breakpoints |
| `t [INSTRUCTIONS]`, `z` | Step one or more instructions; step over |
| `w SLOT ADDRESS LENGTH W` | Watch writes to a range |
| `S FILE ADDRESS LENGTH` | Export a memory block |
| `W ADDRESS VALUES` | Change guest memory; use only in a disposable experiment |
| `g [ADDRESS]` | Resume at the current program counter or start at the supplied address |
| `q` | Quit FS-UAE; use `g` to resume a paused inspection |

In that parser, `$` selects hexadecimal and `!` decimal; `m` and `d` counts
otherwise use hexadecimal. For example, use `!4` for four lines. The `S` filename
cannot contain whitespace. These are parser findings, not an exercised session.

These commands are source-confirmed for v3.1.66, not all runtime-verified. The exercised PTY smoke returned `r`, `dm`, `d` and one bounded `m` read; stepping, breakpoints and a known-write watchpoint remain pending. Entering the debugger pauses emulation while inspection runs; `g` resumes execution. This is a pause/inspect/resume loop, not a non-pausing live-memory API.

For stepping and write-watchpoint experiments, use a separate diagnostic profile
with JIT disabled and compare it with the ordinary profile. The JIT-off test
is recommended but has not been run; do not treat its timing as gameplay
performance. This debugger session does not identify C variables by itself:
resolve runtime addresses against the loaded segment map and matching build
symbols/debug information, and rediscover addresses after loading a new build.

For RAM interpretation, use 68k byte order and the exact target structure layout.
AmigaOS relocates loaded segments, and map changes rebuild pointers: rediscover
addresses after loading rather than retaining raw addresses across sessions.
Restrict early probes to verified RAM, avoiding memory-mapped device registers.
If a write is necessary to isolate a cause, record original bytes and discard
the experiment afterwards. The lasting correction belongs in source and tests.

A debugger stop pauses the emulated CPU and disrupts normal audio/timing. It
cannot establish soundtrack continuity or release frame rate. Test those during
ordinary execution; AmiWind's modal world-freeze deliberately keeps music live.

## Catching a bad write: next diagnostic acceptance

Use a small synthetic guest program with a known changing value and matching
build information. Resolve its current RAM address, capture `r` and a bounded
`m` read, set a narrow write watchpoint, then resume with `g`. At the hit, retain
the accessed address, PC, registers and nearby disassembly. Step the known write,
read the value again, remove the test watchpoint and verify execution resumes.
Synchronize every operation with the real PTY prompt. The command forms are
defined by the pinned [v3.1.66 debugger source](https://github.com/FrodeSolheim/fs-uae/blob/v3.1.66/src/debug.cpp).

Run this in a separate JIT-off diagnostic profile. This **known-write test is
still pending**; existing memory reads do not certify it. Once accepted, the
same method can watch an allocation guard or suspect field using that build's
actual pointers and structure layout. A debugger stop changes timing, so validate
the eventual fix during normal execution too. No cartridge ROM or remote service
is required for the built-in console route; keep all guest dumps private.

## Symbols and loaded segments

The v3.1.66 source conditionally provides SegmentTracker commands:
`Z` for status, `Ze 1` to enable, `Zl` for loaded segments,
`Zf 'hostfile'` for debug information, `Zy 'symbol'` and `Zc 'file' LINE`
for symbol/source lookup. Check for `WITH_SEGTRACKER` support in the actual
binary and verify the target debug-file format before relying on these.
`Zf` expects a matching tracked segment and HUNK debug information; this
version's string parser lowercases its path, so use a lowercase diagnostic
pathname on a case-sensitive filesystem. The
[SegmentTracker author's setup notes](https://lallafa.de/blog/2013/06/added-segtracker-in-fs-uaes-debugger/)
describe enabling tracking before reboot and its Kickstart limitations. Their
2013 fork-only description predates its presence in the upstream tag above.

AmiWind's [engine Makefile](../engine/aga/Makefile) currently links with `-s`.
Preserve a separate unstripped diagnostic build and matching linker map/object
files when pursuing symbolic debugging; do not expect names in the stripped
playtest executable. Keep the target's existing optimization workaround and
compare behavior before using diagnostic timings. This guide adds no debug-build
switch and does not claim our present compiler's debug format has been accepted
by SegmentTracker. Running host `gdb` on FS-UAE debugs the emulator itself;
guest C debugging requires guest symbols, relocation and a compatible interface.

## A terminal route through the guest serial port

FS-UAE documents this loopback example:

```ini
serial_port = tcp://127.0.0.1:1234
```

Connect a terminal or a bounded host client to that local endpoint. The optional
`/wait` suffix holds boot until a client connects; omit it for unattended runs
unless the harness guarantees a connection. With an available AmigaOS AUX
driver, the guest command `newshell aux:` can expose an AmigaDOS prompt.
Minimal boot images may lack that driver. Follow the
[official serial guide](https://fs-uae.net/docs/serial-port/) for setup.

An AmigaDOS shell can help launch programs and collect guest logs. It is not
AmiWind's F10 console, and sending `dbg` text to serial will not automatically
invoke game commands. A game-command/telemetry bridge would need explicit
implementation and tests. Likewise, bind only to loopback for a local harness;
there is no reason for this development endpoint to be publicly reachable.

## Repeated scenes, snapshots and frame capture

For a **newly compiled engine**, recreate the scene through
[`dbg tpscene headselection`](DEBUG_OVERLAYS.md#named-debug-scenes-and-character-ui-versions-v0029-candidate).
It starts a disposable character-creation session and resets unsaved progress;
it does not provide a general checkpoint loader. More named scenes can be added
with explicit prerequisites and acceptance checks.

For repeated observations of the **same engine**, FS-UAE can start from slots
1-9 using `load_state = N`. Keep each state with its exact disk snapshot and
emulator/configuration identity. Restoring state restores the old executable
in RAM; replacing the disk executable does not turn that state into a new-build
test. Do not restore an old state against disks modified since capture. State
support is configuration-dependent and the launcher can disable it for known
unsupported cases. Sources: [startup loading](https://fs-uae.net/docs/options/load_state/),
[save-state availability](https://fs-uae.net/docs/options/save_states/).

`screenshots_output_mask = 3` requests full and cropped frame files without the
OpenGL screenshot variant. Set `screenshots_output_dir` to an existing directory.
The documented capture shortcut is Mod+S or Print Screen. This saves the Amiga
frame directly, but a shortcut alone is not a focus-free automation API.
Sources: [capture modes](https://fs-uae.net/docs/options/screenshots_output_mask/),
[output directory](https://fs-uae.net/docs/options/screenshots_output_dir/).

Two debug commands help a session's stills and clips (since v0.0.73): `dbg cam fight` draws the picture from an
observer's place that keeps the player and his current enemy in frame while the player plays on
([CAMERA_MARKS.md](CAMERA_MARKS.md#fight)), and `dbg levitate` gives the player his own Levitate until it is switched
off, to reach a roof, a wall's top or a view from above by flying ([PLAYER_MOVEMENT.md](PLAYER_MOVEMENT.md#jumping-the-air-and-levitate)).
Neither is saved: a load ends both.

## Optional remote interfaces

The author of the 2015
[Lua-shell extension](https://lallafa.de/blog/2015/04/a-lua-shell-for-fs-uae/)
describes a patched build with `--enable-lua`, `lua_shell = 1`, and a localhost
shell. That is evidence for an extension, not proof that stock FS-UAE exports
that interface. Built-in Lua hooks and a remotely accessible Lua shell are
different capabilities. Remote GDB/HTTP examples from other forks likewise need
their exact source/version and protocol reviewed. No remote service is enabled
by this guide, and none is required for ordinary AmiWind playtesting.
For a concrete optional alternative, [UAE-DAP's own documentation](https://github.com/grahambates/uae-dap)
requires patched emulator binaries; its remote interface is not a stock FS-UAE
service. This study has not installed or validated that backend.

## Proposed AmiWind development loop

1. Keep build/tests reproducible in the isolated Linux build environment; retain
   the matching engine, symbols when available, configuration and content hashes.
2. Launch an owned development instance on a separate display/terminal, then
   reach the scene through game-level setup or a same-build snapshot.
3. Read a small, structured record around the event: region, position/yaw,
   equipment state and timer age, torch light admission, and voice-tail count.
   Resolve fields from symbols or explicit diagnostics, never guessed offsets.
4. Pair that record with frame captures before/after the event. Preserve camera,
   clock and input sequence so comparisons isolate the change.
5. Fix source, rebuild and recreate the scene. Verify at normal speed and on
   the intended emulator/hardware configuration before accepting a regression.

A future automation adapter should identify its backend/version, use bounded
requests and timeouts, distinguish pause/read/step/write operations, and return
capture files plus state receipts. A console adapter must synchronize with the
actual debugger prompt; a serial adapter must speak to an implemented guest
endpoint. Successful TCP connection alone proves neither protocol nor test
completion. These adapters and the telemetry record above are proposals, not
implemented AmiWind features.

Emulator snapshots, RAM dumps, writable disks and captures can contain owned
game content or ROM data. Keep them outside the distributable source archive;
share asset-free scripts and small synthetic regression fixtures instead.
