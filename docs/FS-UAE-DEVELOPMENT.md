# FS-UAE development access

_Last updated with AmiWind v0.0.71-dev2 (30 November 2026)._

<!-- contents start -->
## Contents

- [Engine boot and map-load smoke](#engine-boot-and-map-load-smoke)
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
- `emu KEY=VALUE`: an extra line for the emulator's configuration, as `--emu-option` gives one (below), so that a
  session script asks for the emulator setting it needs itself. It is read before the emulator starts, checked in
  the emulator's start-up log, and refused for a key the smoke sets itself (warp among them, below).

Any other line is a comment. The run passes if the game survives the whole script. When the examination of a stop
fails, its error is kept in `logs/stall-errors.txt` and the emulator is resumed all the same. The `until` steps wait
only as long as the game needs: a fixed `wait` counts the host's seconds, which are too many on a quiet machine and too
few on a loaded one.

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
