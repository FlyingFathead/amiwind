# FS-UAE development access

_Last updated with AmiWind v0.0.75-dev8 (20 December 2026)._

<!-- contents start -->
## Contents

- [Engine boot and map-load smoke](#engine-boot-and-map-load-smoke)
  - [Batches](#batches)
  - [Scripts](#scripts)
  - [Shots and console logs](#shots-and-console-logs)
  - [Saves from the console](#saves-from-the-console)
  - [Go to and use](#go-to-and-use)
  - [Talking by script](#talking-by-script)
  - [Persuading by script](#persuading-by-script)
  - [Travelling by script](#travelling-by-script)
  - [Buying by script](#buying-by-script)
  - [Selling by script](#selling-by-script)
  - [Using, equipping and selecting by script](#using-equipping-and-selecting-by-script)
  - [Scripted input at a set pace](#scripted-input-at-a-set-pace)
  - [A watchable pace](#a-watchable-pace)
  - [Character creation by script](#character-creation-by-script)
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

For the persistent headless Linux setup, see [FS-UAE in Docker](history/superseded/FS-UAE-DOCKER.md). For proposed headless automation and throughput measurement, see [FS-UAE headless development throughput](FS-UAE-HEADLESS-THROUGHPUT.md).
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
  - `screen NAME` reads the same screen names as the state file.
  - `line TEXT` finds TEXT in the console's lines printed while the step before it and this one ran, so the reply of
    the command just before it counts, however much that command printed after it (a map load prints dozens of lines
    after the reply of the command that started it). A line two steps back is not seen. TEXT is found within one line,
    also when the game printed that line in parts, never across two lines. Every line the console prints counts,
    whatever the console stream's level (`dbgscript --quiet` and `--silent` included). The lines are matched as they
    are printed, against the texts the batch's line conditions name; no copy of the console is kept.
  - `clock HH:MM` holds once the game's clock has reached that time.
  - The game's state, only what a player can see or learn in the game: `health OP N`, `magicka OP N` and `fatigue OP N`
    (the character's current bars), `bounty OP N`, `item ID OP N` (how many the player carries), `journal QUEST OP N`
    (the quest's stage), `skill NAME OP N` and `attribute NAME OP N` (the character's, by the stats window's name, its
    words as written, letter case, spaces, `-` and `_` not counted: `skill light armor >= 30`, `attribute strength > 50`),
    with OP one of `<`, `<=`, `=`, `!=`, `>=`, `>`; `dead ID` and `alive ID` (an actor by its
    record id), `hostile` (someone fights the player) and `target NAME` (the actor under the crosshair, whose name
    holds NAME). An id with spaces is written in quotes. The step's line names the value it saw (`health 40 of 100`).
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
with the reason in the console's lines and the trace.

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
- `dbgscript status`, `dbgscript list` (the script files of both folders) and `dbgscript stop` (or `cancel`).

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
it ends before the block's first step, and a block longer than one part is refused by its line.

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

A script file's name is relative to the script folders: letters, digits, `_`, `-`, `.` and `/` between folder names,
with no device, no absolute path and no `..`. It is looked for first in `awdbg/` of the remote folder (only while the
remote console is on, since a player's game has no such folder), then in the game folder's own `awdbg/` (the image
ships none yet). A file holds at most 64 KiB and a line at most 255 characters. The whole file is checked before
anything of it runs, and a bad line refuses it, named by its line number. It then runs in parts of up to 64 steps (the
batch limit), each part read from where the last one stopped, and the console line of each step ends with
`at NAME:LINE`. One script or batch runs at a time. A step that does not complete stops the script unless `--continue`
was given, and nothing is ever sent again.

With the remote console on, `NAME.result` in the remote folder (a `/` in the name written as `-`) gets the script's
start line, the line of every step whatever the console's level, the end line of each part, the script's end line
`dbgscript NAME done: STATE (K of N steps ended, M not completed) in T s`, and `end`. It is appended once a part, as the
part ends. The console's level from before the script is put back when the script ends, fails or is stopped.

With no script running the command costs nothing: no work on the frames, one test in the console's Enter key.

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
  view.
- `dbg logtofile NAME` writes the console's lines, at the level the console prints them (`dbg consolestream`), also
  into `logs/NAME.log` of the game folder, appended to what is there. A second `dbg logtofile NAME2` closes the first
  (its lines written) and opens the next, so one run gives one log and one shot folder a segment. Each segment starts
  with `=== Console log NAME opened (AmiWind vX[; after OLD]): PLACE` and ends with `=== Console log NAME closed (WHY;
  N lines): PLACE`, the place as in the shot's line with the game time. `dbg logtofile off` closes it, `dbg logtofile`
  alone says which segment is open. Quitting closes it, and a fatal error writes what was collected and the error.
- NAME: letters, digits, `-` and `_`, at most 26, so that `NAME.pcx` and `NAME.log` keep to the 30 characters a name may
  have on the Amiga's own file system; any other name is refused with the reason. The folders `shots/`, `logs/` and
  `shots/NAME/` are made when missing (dos.library's CreateDir on the Amiga, `mkdir` in a host build).
- The log is off by default and never saved; a load or New Game leaves it as it is. Off it costs one pointer test a
  console print and one flag test a frame. On, it holds an 8 KiB buffer and writes it in one append about twice a
  second, when it is full, at a segment's close and at quit, so no print waits on the disk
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

### Go to and use

Since v0.0.73 two console commands take the player to one placed person, creature or object and use it the way a
player does, for a test script or a quest macro: `dbg goto` and `dbg interact`. They read the same id table as
`dbg tp id`.

- `dbg goto ID [N] [walk|run|tp|auto|fly] [path]`: the record id's placement. With several placements, N picks one (`dbg
  tp id ID` lists them); without N, the one in the scene in play nearest the player, and none there ends the run.
- `dbg goto ref REFERENCE [walk|run|tp|auto|fly] [path]`: the placed reference itself, by the number the debug HUD shows
  as its source reference.
- `dbg goto point X Y Z [walk|run] [path]` (since v0.0.75): a place on the way, no object, as a player picks a point
  along a road. Outdoors X Y Z are the original's global units (the debug HUD's `global`), in a room the room's own
  (its `local`); the numbers as the HUD or the master writes them (a sign, at most 7 digits, at most 3 after the
  point). The walk is the one to a target (the forward key, `path` over the path grid, over the map borders
  outdoors), and the point is reached when the player stands within a route point's reach of it on the level (1.2
  times his half width plus two frames of his step, at least 8 units): `goto: done: reached: point X Y Z (walked N
  units in S s; D from it on the level, within a route point's reach R)`. A point is never faced and never used:
  `tp`, `auto`, `fly` and `noorbit` are refused with it and `dbg interact` refuses a point, so a run to a point is
  always a real walk, never a teleport. A stall is met as on the way to a target: a hinged door opened, with `path`
  once round and a wait for a person or creature in the way, then `blocked` and what is in the way. A macro walks a
  road by its points where the original's cells have no path grid: up to v0.0.75-dev8 the straight walk from Seyda
  Neen to the Balmora signpost east of it (cell -1,-9, no path grid) went into the rocks north of the road and ended
  `blocked`, where the road bends south round them.
  The points are planned offline, not in the game (the game spends no memory on a navigator for a debug walk):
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
  counts as a wall, and the ends are taken at the floors nearest their heights.
- `dbg interact ...`: the same words, then the use.
- `noorbit`, after the target among those words: no orbit round an object (below), for a test of one spot.
- `dbg goto stop` and `dbg goto status` (and the same with `interact`).

The target must be in the game now: a person or creature alive in its scene (one that has not joined the scene within
3 seconds counts as gone), an object that was not taken or disabled. Otherwise the run ends with `missing reference`.
A person or creature that a script moved to another place (PositionCell, as Caius Cosades' orders move Mehra Milo
into the Ministry of Truth's Holding Cells) is looked for where it stands now, never at its placement: in the scene in
play it is the target where it stands; moved to any other place, the run ends with `not reached`, whatever the way,
and nothing teleports.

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
  then straight to the target. Outdoors the route covers the cells from the player's to the target's (at most 4 by
  4) and crosses a cell border where the two cells' grid points meet (within 256 units of the original's measure,
  and 128 in height). When the target is nearer than the grid point at either end, the walk goes straight, as the
  original rules do; when the player already stands past the first point toward the second and the way to the
  second is clear, the first is left out. A load door is planned to by the middle of its use box, the box the use key
  tests for it (`path: planned to its use box's middle, D from its placed point: the door the use key takes`), not by
  its placed point: up to v0.0.75-dev5 the walk to an Ashlander yurt's door, placed at the yurt's middle with its flap
  on the yurt's side, ended at the grid point on the far side and met the yurt's hide. A cell or room without a path
  grid is never walked through by a guess.
  Outdoors such a cell is passed over, the player's and the target's as the cells between (since v0.0.75: the
  original leaves most of its wild cells without one, among them the road cells between Seyda Neen and Balmora):
  the route runs over the grids of the cells that have one, and when none of the cells from the player's to the
  target's has one, the walk goes straight toward the target (`path: no route in MAP toward it (none of the cells
  ... has a path grid); straight toward it`). A room without one ends the run with `no route` and names it (`auto`
  teleports instead).
  The grids are the base game's: an expansion's cell or room has none yet. A target more than 4 cells away is walked
  to one window of 4 by 4 cells at a time: the route goes to where the line to the target leaves the window, and the
  next one is planned from there.
- `fly` (since v0.0.75) is a levitating player's own flight: he must already be levitating by the game's own means (a
  Levitate spell cast, a potion of Rising Force drunk with `aw_inventory use`, a scroll read, an enchanted item used or
  the blessing of the Shrine to Stop the Moon), and the run checks it the way the move itself does: a Levitate effect
  on him, levitation not disabled by a script (`DisableLevitation`) and nothing paralysing him. Otherwise it ends at
  once with `refused` and why (`the player is not levitating: no Levitate effect on him; ...`). Never a fly cheat and
  never a teleport: the flight is the game's own (a levitating player flies along the view, turned and tilted, at the
  fly speed his Speed and the effect's magnitude give him), and the run only turns and tilts the view toward the way
  and holds the forward key. The way is straight to the target when that line is open for the player's box and no
  steeper than 65 degrees up or 75 down (the view's own 70 and 80, less a margin, so a leg is never flown at the
  view's limit past its point); otherwise up and across by one point beside the target, 2, 4 or 8 stop distances out,
  first on the way back toward the player and then 45 degrees either side and round, level with the target and then
  one stop distance above it, the first whose two legs are open and within that tilt (a few are traced each frame; a
  person or creature moving does not count as in the way). The flight's end is the target's aim point, raised to a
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
original's measure from where he stood (a teleport or a load); a handoff that did not happen (the next map refused)
ends it with `not reached`. A plan after a window's or a border's is made only when the last one brought the player
at least 256 units nearer, and at most 64 times in a run; otherwise he walks straight toward the target. Such a walk
can take minutes: it is never too long while it still gets nearer, and it ends when it stops getting nearer (gone round
once on a `path` run first). Only `tp` and `auto` ever teleport.

A walk ends at a good place to use the target from, with a clear line to it: the eye within the use reach less 8 units
(the talk reach of 72 for a person or creature; 56 for a door, as the use key reaches a door, up to v0.0.75-dev5 taken
as 48; an object's own use reach, 48 for most), on the level at most 48 units
from a person's or creature's box and 16 less than the use reach from an object's (32 for most, at most 56), and the
view to the aim point tilted at most 80 degrees down or 70 up, the player's own range (up to v0.0.74-dev5 the walk
kept to 70 down and 60 up, and stepped back from a shelf over the head that a player looks up at). A target low on the
floor is thus used from beside it, never from on top of
it: the eye stands some 32 units over the floor, as far as such an object's stop. When the player already stands at
such a place with a clear line, nothing is walked (`reached ...: (in reach where the player stands: no walk)`). Over
the target or right under it, where the view would tilt further, he takes a step back with the back key until the
place is good (`a step back from ...`; a wall behind ends the run with `blocked`). When no place on the player's level
is within the reach (the target more than about the reach below or above the eye), the run ends with `out of reach`
once the view would tilt past its limit, before he walks onto it (`auto` teleports instead). Stopped against something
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
the walk with `interrupted`. While he walks the view stays level: turned
to the point he walks to, never tilted. Then the target is faced, turned and tilted, by the one aim rule of the automated aims (the automated
fight and `dbg aim actor` aim the same way, `engine/aga/src/aw_aimpoint.h`): a person at three quarters of its drawn
height above its feet (33.25 units times its race and sex's height times its own scale: the upper chest, with the
head in the frame; a male wood elf 22.4 units up, a high elf 27.4), a creature at the middle of its drawn body (a
mudcrab low, a cliff racer in flight high), an object at the point of its box nearest the eye, kept 12 units in from
its faces, so a small object at its middle, a tall stone at the eye's height and a stump
sunk in the ground at its rim. The box is measured as `dbg tp id` measures it, indoors and outdoors alike: first the
box the use key's focus itself tests (a named activator's, such as a sign board, a shrine or a bar's hinged flap, and
an outdoor container's), then a load door's use box (its door bank row's box, the one the use key tests for it), then
the room's own placement, then the model the placed list draws for an item. Only an object with none of these is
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

A `path` walk reaches each grid point within 1.2 times the player's half width and two frames of his step, by the
same keys with the view turned to the point. Short of the point itself (more than 8 units from it), it counts only
when the player's box can go straight on to the next point from where he stands; otherwise he walks on to the
point (the original's points stand round counters, tables and corners, and from a slow frame's reach the straight
line on can cross them), and it counts once he gets no nearer to it. A person or creature that is not fighting the player and would meet
him within 2 seconds (looked for within 50 units, the full turn within 25; the original game's rule for its own
people) is passed by turning the move aside with the strafe key, never backward, at the same speed; a body is
passed with half the turn, and the target itself is never stepped round. A stretch that gets no 8 units nearer for
1.5 seconds is gone round once, forward and to the side the player's box can move to (the right first) for a
second; when it stalls again, the route is planned again without that link, that way only (a wall can be met from one
side alone), from the link's first grid point, as a player takes another way (four such links in a run at most). When
no other way is left, when the new plan no longer reaches the grid point nearest the target (which the plan before it
reached: the left-out link was the only way there), or the stall is on the way to the route's first point, the run ends with `blocked`, naming the
link (its two grid points), what is in the way and the place (`auto` teleports from there). When what stands in the way is a person or creature that is not
fighting the player (a wanderer whose spot lies on the only link on, as in the Hall of Wisdom in Vivec), the sides
are judged past it, by the walls and fixed shapes, away from it first, and a stall after going round is waited out
as a player would: a step back with the back key for half a second, then no key, until it is off the way or has
moved 8 units, for 8 seconds at most; then the walk goes on and may go round it again. Three such waits at one
point at most, then `blocked` by name as before. Each stretch ends after 90 seconds.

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
goto: a step back from ID: from here the view to it tilts past 80 down or 70 up (D from it on the level, its aim point H below the eye); at PLACE
goto: path: planned to its use box's middle, D from its placed point: the door the use key takes
goto: path: grid route, N points over C cells from X,Y to X,Y (S seams between them), L units of grid from cell X,Y point P (D from the player) to cell X,Y point P (D from the target)
goto: point K of N (cell X,Y point P, over the cell border) at local X Y Z
goto: point K of N (the room's point P) D away, within reach, but the way on to the next point is not in sight from here: on to the point itself; at PLACE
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
goto: walk stopped D from ID after L units in T s: WHY, in the way: WHAT; at PLACE
goto: reached KIND ID: (walked L units in T s); D from the eye (use reach R), aimed at the person, 3/4 of its height: A of H above its feet (RACE SEX, race height F, scale S); PLACE
goto: reached KIND ID: (walked L units in T s); D from the eye (use reach R), aimed at the creature, the middle of its drawn body, A above its position; PLACE
goto: done: reached: ID faced, D from the eye (use reach R), disposition N; at PLACE; full gameplay; route straight
goto: done: reached: ID faced, ...; at PLACE; waypoint-assisted; route grid, K of N points walked, S seams, A side steps, R times round
goto: done: reached: ID faced, ...; at PLACE; waypoint-assisted; route grid, K of N points walked, S seams, A side steps, R times round, P plans, 2 map borders walked over (seyda to vf0930 to vf0939)
goto: done: failed: no route: the room "CELL" (map MAP) has no path grid; ...; at PLACE; full gameplay; route none
interact: use on ID: the focus is it (KIND), D from the eye; the use key's command
interact: use on ID: the focus is it (KIND), D from the eye, aimed at its near corner; the use key's command
interact: use on ID: the focus is it (a hinged door), D from the eye, the crosshair on the door at position N of 12; the use key's command
interact: reached KIND ID: (in reach where the player stands: no walk); D from the eye (use reach R), aimed at its measured middle; PLACE
interact: orbit: the focus where the face stands is nothing, not it; round it on 2 rings (31, 22 from its middle; its use reach on this level 4 to 34), a stand every 30 degrees, the left first (from its first stand there the focus is not it), the crosshair on 9 positions at each, standing and crouched (it lies lower than the eye)
interact: orbit stand 1 of ring 1 (where the ring starts, 31 from its middle) reached, at PLACE
interact: orbit stand 1 of ring 1 (where the ring starts, 31 from its middle), standing, the crosshair on its top, facing NE 067 P:35: the focus is nothing, the line meets the map (a wall, a floor or a fixed shape) 11 short of it
interact: orbit stand 2 of ring 1 (30 degrees to the left of where the ring starts, 31 from its middle), standing, strafing, the crosshair on its middle, facing E 088 P:34: the focus is it
interact: use on ID: the focus is it (KIND), D from the eye, found by the orbit at stand 2 of ring 1, standing, strafing round it; the use key's command
interact: done: item taken: ID (ID carried 1, was 0); at PLACE; full gameplay; route straight, orbit: the focus at stand 2 of ring 1, standing, strafing round it after 9 crosshair positions
interact: done: dialogue opened: ID (with NAME, reference R, disposition N, was N); at PLACE; full gameplay; route straight
interact: done: notice: You have been granted the gift of Erlendr's speed.: Act_BM_stone_erlendr (reference 2111068); also magic effect on the player: Fortify Speed 10 for 180 s; at PLACE; teleport-assisted; route teleport
interact: done: failed: REASON: ID DETAIL; at PLACE; teleport-assisted; route teleport fallback (WHY)
goto: fly to ID from PLACE: Levitate M for S s, V units/s along the view; the route is chosen
goto: fly: route up and across by local X Y Z, R from it, H above it (the straight line blocked D short of its end by WHAT), 2 legs, K routes tried; at PLACE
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

The outcomes of a use: `dialogue opened`, `door used` (another scene, or the same map loaded again: a load door whose
destination is in its own room, such as the St. Olms Haunted Manor's door to Dram Bero's rooms in Vivec, is used when
its load is seen after the use; since v0.0.75), `container opened`, `book opened`, `item
taken`, `lever moved` (one of the map's scripted objects left its place or came back), `door opened`, `door closed`,
`message box`, `notice: TEXT` and `magic effect on the player`; when several came, the first in this order is the
outcome and the others follow it after `also`. Since v0.0.74 a notice counts: a line without a speaker shown after the
use (a script's message box without buttons, which the game shows as a fading notice rather than a window, a pick-up,
a key used on a lock) is told with its text, cut to 160 characters, and a magic effect new on the player (one cast on
him, or the same spell cast again with its whole time) with its name as the spell windows write it, its magnitude and
the seconds it has left. Neither ends the watch: a use whose only result is a notice or an effect is told when the 4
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
death during the walk, a stop, or a new run), and `nothing happened` (the use changed none of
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
at most four routes a frame while it chooses one (49 routes at most, about a dozen frames), then, while it flies, one
line from the eye a frame once the target is within the stop.

### Talking by script

Since v0.0.74 `dbg autodialogue` holds a conversation the way a player does, by clicking the dialogue window's own
topics, highlighted words, Choice rows and Goodbye, so a test checks the window as well as what the conversation does:

- `dbg autodialogue guided STEP [STEP ...]`: the steps in turn, in the conversation that is open. A step is a target's
  id as the [screen report](DEBUG_SCREEN_REPORT.md) writes it: `topic:NAME` (a row of the topic list), `link:NAME` (a
  highlighted word in the text), `choice:N` (a Choice row, from 1), `service:NAME` (a row above the topics: Barter,
  Travel, Training and the others, since v0.0.75; [Travelling by script](#travelling-by-script)), `persuade:ACTION`
  (tries on the Persuasion page, since v0.0.75; [Persuading by script](#persuading-by-script)) or `goodbye`; a bare
  word is a topic, and `_` in a name stands for a space (`topic:little_secret`). `=ENTRY` after a topic, word or
  Choice row is the INFO entry its answer must be (`ring=22579`, `topic:ring=22579`); a service has no answer to
  check and takes none. A step is one word, read as it is typed at the console or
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

The topic list draws only as many rows as fit above Goodbye. A `topic:` or `service:` step whose row is not drawn scrolls the list
the way a player does: it clicks the list's scroll bar (`bar:list` in the report) at its down arrow, one line a click,
and reads the rows again after each click, until the row is drawn; at the list's end it scrolls up to its start. Each
click takes the same four frames and checks as a step. A `link:` or `choice:` step never scrolls: those are drawn in
the text. The first failure ends the run as exactly one of these:

- `TARGET NOT FOUND`: the id is not among the window's targets (a topic row: in no row of the whole list, scrolled
  down to its end and up to its start), it takes no click now (a topic while a Choice is open), or the layout kept
  changing.
- `HOVER FAILED`: the pointer did not reach the spot, or the target did not light up under it.
- `WRONG SELECTION`: the click asked another topic or Choice row, or chose another service, or nothing.
- `WRONG OUTCOME`: the right one was asked and got no answer or another INFO entry than the one given, a service was
  refused by the speaker's Service Refusal (its INFO entry is named), or Goodbye left the window open.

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
  offered for each.

The word ends with one line a script waits for: `done:`, `REFUSED:` or `FAILED:` (as a purchase's). The refusals, by
kind: no barter, service refusal; not carried (none carried, or fewer than COUNT); and, when the player's grid does not
show the thing, why: summoned (the game's line sBarterDialog9), not bought here (the merchant's Barter flags leave its
kind out: sBarterDialog4), not offered (another reason: gold, the werewolf robe, a full grid); then the window's own at
the Offer: merchant cannot pay (sBarterDialog2),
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
barter: sell: REFUSED: stolen goods: bk_guide_to_balmora "Guide to Balmora" offered to Jobasha (reference R), from whom or whose faction it was stolen: 2 taken back (the original's sNotifyMessage49 and the theft), the conversation ended; 0 of 2 sold for 0 gold, gold 300 -> 300, carried 2 -> 0
```

The lines above are a pattern (R the merchant's placed reference; the prices and purses an example's, not read from
the game). The quest verdict (`tools/quest_ladder.py`) reads such a sale as played: a sell stage holds the `done:`
line, its gold received and its count sold (tests/macros/README.md). The cost is a purchase's: nothing while it is not
typed; its state is on its stack while it runs (docs/performance/DEBUG_COST.md).

### Using, equipping and selecting by script

Since v0.0.75 a script uses a carried thing, puts one on, or selects a scroll or a spell to cast the way a player does:
through the game's own windows, opened with their own keys. `dbg consume` and `aw_inventory use` stay what they were,
the inventory's Use without its window (the `consume` shortcut of the macro checker), and `aw_magic select` the
selection without the Magic window.

- `dbg inventory use ITEM [COUNT]`: the inventory window opened with the key the player bound to it (I by default),
  pressed as the keyboard gives it, so the opening asks everything it asks of the player (in play, the story allowing
  the inventory, the player's controls, alive, not a werewolf); its All tab (Tab), ITEM's row (its record id, any case,
  or its name; Home and the Down arrow, each press checked), the window's use key (E by default) COUNT times (1 to 20),
  then Esc. A potion is drunk and an ingredient eaten by the window's own action, with its sound and its notice line.
- `dbg inventory equip ITEM`: the same with the use key once on a thing that is put on (a weapon, armour, clothing, a
  ring or amulet, a light, a lockpick or probe); the window's own equip, its refusal line (a beast race's boots), its
  sound and the item's script.
- `dbg magic select ITEM`: the Magic window opened with its own key (O by default; a character, the story allowing it,
  not a werewolf), the row of a scroll or another magic item (its record id or its name) or of a spell or power (its
  name), the Up and Down arrows to it, Enter, Esc. `dbg ready magic` and the player's attack then cast it.

Each word ends with one line a script waits for: `done:`, `REFUSED:` (the game's own refusal, by kind: window shut,
naming the check of the opening that kept it shut; not carried; not usable, naming the item's action; not equippable;
already worn; the window refused, with the window's own line; not listed; no casting) or `FAILED:` (the window could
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
inventory: use: REFUSED: not usable: sc_ondusisunhinging ("Ondusi's Unhinging")'s action is a scroll's cast (dbg magic select selects it to cast, as the original does), not a drink or a meal; the inventory window closed
magic: select: done: sc_ondusisunhinging ("Ondusi's Unhinging"), a magic item, with the Magic window's own keys (row 9 of 9; Enter); the window says "Ondusi's Unhinging: cast once, 1 carried"; the Magic window closed
```

The lines above are a pattern (the rows, counts and the footer an example's, not read from the game). The quest
verdict (`tools/quest_ladder.py`) reads a use or an equip as played: a use stage holds the `done:` line and its count
carried or worn (tests/macros/README.md), and a cast stage names the Magic window's selection with the cast. The words
cost nothing while they are not typed: no frame work, no memory; a word's state is on its stack while it runs
(docs/performance/DEBUG_COST.md).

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
pressed by them is released), so a run is never left slow by accident. `dbg pointer`, `dbg autodialogue` and `dbg
charactermenu` go through it; `dbg travel ride` still presses its keys at once. With a delay set, `dbg pointer move`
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
