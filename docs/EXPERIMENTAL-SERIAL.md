# Experimental serial debug channel

_Last updated with AmiWind v0.0.78-dev6 (31 December 2026)._

<!-- contents start -->
## Contents

- [Switching it on](#switching-it-on)
- [Closed by default: what it costs](#closed-by-default-what-it-costs)
- [The client: tools/aw_serial.py](#the-client-toolsaw_serialpy)
- [Toolkit Serial](#toolkit-serial)
- [Keys sent to the game](#keys-sent-to-the-game)
- [The play readout](#the-play-readout)
  - [The fight in one line](#the-fight-in-one-line)
  - [What the readout leaves alone](#what-the-readout-leaves-alone)
- [Receiving is not running](#receiving-is-not-running)
- [The log stream and lost lines](#the-log-stream-and-lost-lines)
- [Full log dumps, read back](#full-log-dumps-read-back)
- [Wire](#wire)
- [Live walk on the Toolkit map](#live-walk-on-the-toolkit-map)
- [Verification](#verification)
- [Linux regression runner](#linux-regression-runner)

<!-- contents end -->

EXPERIMENTAL (SERIAL-DEBUG-BRIDGE-77, SERIAL-LOG-STREAM-77, SERIAL-LINK-IN-DEFAULT-BUILD-77). Compiled into the
default engine and closed until you open it; the minimal engine leaves it out. It is for local testing in normal
single-player play: nothing the game ships opens it, it takes requests only over the serial port it opens, for itself
alone, and it never opens again or retries by itself. Keep AWCTL for ordinary runs. There is no authentication. Commands have the
power of the debug console. For FS-UAE, use a trusted disposable emulator container with no port publishing or
forwarding. Use one controller and a fresh guest. Never expose this listener to another machine.

## Switching it on

The link is compiled into the default engine since v0.0.77. The minimal engine leaves it out: the builder's
`--serial-link out` (in engine/aga, `make SERIAL_LINK=out`), every unit then compiled as before the link existed
(the measures below). The builder's `--engine-experiment
serialdebug`, which compiled the link in before, is kept so older commands still run and changes nothing (with
`--serial-link out` it is refused). A change of choice rebuilds every object of the engine and its link; the
builder's engine step always compiles from scratch. The builder passes its choice on every make it runs
(`SERIAL_LINK=in` or `SERIAL_LINK=out`, the default included), so a `SERIAL_LINK` set in the environment changes
neither what it builds nor what its receipt and static memory check say; a `make` run by hand in engine/aga takes
the choice from its command line or, without one there, from the environment.

It stays closed until the level `aw_serial_debug` asks for it. The default is 0 and the level is not saved in
config.cfg. Nothing the game ships sets it: no launcher, emulator configuration, boot file or file the builder
writes into an image passes `-awserial` or names the level. These are the steps that set it, each one of your own on
the machine:

- the console: `aw_serial_debug 1` (or 2, 3);
- a file of your own that you run from the console with `exec`, or a test drive's test.cfg (a local test set-up);
- the start option `-awserial`, which sets level 2.

A level set while the game starts is not used. The configuration files quake.rc runs before its last line,
`aw_startup` (default.cfg, config.cfg, autoexec.cfg and the keymap files), cannot open the link without
`-awserial`, and `aw_startup` sets such a level back to 0 and prints "Serial debug level 2 from a start-up file not
used: set it in the console, or start with -awserial". A level line left in an autoexec.cfg from an earlier test, or
in a configuration restored from another installation, therefore never opens the port. With `-awserial` the start
option is the step, and a level the start-up files set is used.

A closed port is never probed: another device on it (a modem, a MIDI interface) is left alone. At level 0 the link
does nothing beyond its checks: no memory, no call of serial.device, no file, no command and no console capture, at
start-up, in a frame, at a console print, when config.cfg is written and read again or at shutdown (see
Verification); only a level set by one of the steps above opens it, at the next frame.

AmigaOS must be able to open `serial.device` unit 0: the link opens it at 38400 baud, 8 data bits, 1 stop bit, no
XON/XOFF. We tested in FS-UAE with the stock A1200 Kickstart 3.1 ROM. That ROM does not contain serial.device. The
AmiWind boot image has no Devs folder, so on the plain AmiWind boot the device cannot be opened and the console
prints "Serial debug unavailable". Supply `serial.device` from your own Workbench 3.x: on a private play copy of the
image, create a Devs folder at the root of its boot drive if there is none and put serial.device in it, or start
AmiWind from a Workbench environment where DEVS:serial.device is present. AmiWind does not include the driver: it
is part of AmigaOS. "Serial debug unavailable" is printed for every failure while opening, not only a missing
device; among them: memory for the link, the message port, the I/O request, the device itself, setting the line's
parameters, or registering the link's exit handler. When the link opens, the console prints "Serial debug level N
ready, exclusive with aw_remote". After a failure, set the level to 0 for a frame before you set it again.

| Level | Access |
| --- | --- |
| 0 | Closed |
| 1 | Read state, console output and named logs |
| 2 | Also allow commands, batches and scripts (what `-awserial` sets) |
| 3 | Also capture Con_Printf messages suppressed by screen verbosity |

**Adjusting the debug link during play**

The debug link starts in mode 2. Type `aw_serial_poll 3` to try a larger budget. Use
`aw_serial_poll 1` to restore the previous timing immediately. Type
`aw_serial_poll` alone to inspect the setting. You can set it before opening
the port or while connected. The game prints the effective mode when the link
opens and when the mode changes. There is no need to reconnect.

| Console setting | When the game services serial I/O | Maximum ready completions |
| --- | --- | ---: |
| `aw_serial_poll 0` | Every other frame | 1 |
| `aw_serial_poll 1` | Every frame | 1 |
| `aw_serial_poll 2` | Every frame (default) | 3 |
| `aw_serial_poll 3` | Every frame | 6 |
| `aw_serial_poll 4` | Every frame | 12 |

Use one digit from 0 through 4. Other values use mode 1. The setting lasts
for this session. Mode 0 slows service. To close the port, use
`aw_serial_debug 0`. Changing the polling mode alone cannot open the port.
Permissions, shutdown and timeouts are checked every frame in all modes.

One completion is a finished device query, read or write. Faster modes can
handle several in one frame when the device is ready. They stop on unfinished
I/O or a fresh empty query and process at most 512 input bytes per frame.
If the game stutters, step down to 2 or 1. The setting leaves the 38400 baud
line, the PC client's polling interval and Vivec Arena's duel link unchanged.

For comparison, keep the same scene and host connection. Run the same short
command several times in modes 1, 2 and 1 with the bridge timeline enabled.
Compare time to acceptance, time to matching output and game frame times
separately. A debug command involves several exchanges. Measure duel input
delay separately in a duel.

It opens only in normal single-player play. These close it and cancel a batch or script it started:

- a dedicated server, the remote console (`aw_remote` above 0),
- level 0,
- a device error: a request that fails, a write shorter than the frame (the reply to a run request included), a read
  past its buffer. The console prints "Serial debug stopped after I/O error".

A duel between two machines over the cable (`aw_pit`) starts only with the link at level 0 and shut, and while it lasts
no level opens it. New in v0.0.78-dev4: a practice fight against the computer (`dbgmode arenapit`) keeps the link open,
takes `dbg sendkeycombo` and `dbg sendmouse`, and is read with `dbg playstate`, so a PC can play it over the cable.

After one of these, it stays closed until it is armed again: set 0, wait one frame, then set the level. It is never
opened again by itself, also not after a device error while the level stays. Changing the level between 1 and 3
closes it, cancels a batch or script it started and opens it again at the new level. A server
with room for more than one player (-listen, -dedicated, maxplayers), a connection to another machine's server or a
demo closes it for the rest of the run, whatever the level says afterwards; when the link was asked for, the game
prints "Serial debug off for the rest of the run: a multiplayer game or a demo". That is checked in every frame
before the command buffer runs, so commands a server stuffs into the client's buffer cannot arm it again. A demo is
caught where it starts: `playdemo`, `timedemo` and the start-up demo loop close the link for the rest of the run
once the demo file is open, before playback begins and before any of the demo is read, whatever the level and the
remote log say; a link that is open is closed there and its own batch or script cancelled. A demo can start and end
within one frame (the client reads every message it has until it is fully connected), and its commands run in the
same buffer and, with `wait` lines, go on after the demo has ended, so the check in the frame alone could miss it.
The frame's check of a demo stays as a second guard.

Only the batch or script the link started is cancelled. The game keeps its name apart from the link and, when the
link closes, compares it with the batch the executor runs (a script by the name its parts share): a batch or script
started from the console or a command file goes on, also one that starts in the frame the link's batch ends. The
cancellation's lines are not sent over the closed link.

Keep aw_remote 0 and do not start a second serial consumer. Setting aw_remote_log 0 stops new console capture; it
does not erase buffered bytes or disable file reads. The device prints its status on an attempted open. Use a clean
connection after a mode change. Cancellation cannot undo commands. No automatic failover or retry.

Use this FS-UAE option without /wait (https://fs-uae.net/docs/3/serial-port/).

    serial_port = tcp://127.0.0.1:1234

The option gives the emulated Amiga its serial port and the connection to it; AmigaOS inside the emulator must still
be able to open serial.device (above). Keep aw_remote 0 and play a normal single-player game while the link is in use.

## Closed by default: what it costs

Measured on the c profile engines built by the builder's engine step (`--jobs 24`, its own make command) from one
source tree, the default, `--serial-link out` and the default with `SERIAL_LINK=out` in the builder's environment,
and on the base commit's default engine (d22fb173). These are the figures of that source tree; the release's own
engines, with the link and without it, are compared again from one tree before they ship. Resident means
what the executable's hunk header asks the system to allocate when it is loaded (code, initialised data and static
state together), read from the executable itself; the per-file shares come from the link map.

- The minimal engine (`--serial-link out`): the 68040 executable, its link map (with the build folder's name taken
  out) and the 68060 executable are the same bytes as the base commit's default engine.
- The default engine, the link compiled in, against the minimal one: 8,516 bytes more resident (code +8,340,
  initialised data +36, static state +140); the executable file is 9,356 bytes larger (4,657,756 to 4,667,112), the
  68060 one 9,140 bytes. By file: aw_remote.c, which holds the link, +8,628 code, +24 data, +124 static state;
  aw_script.c -360 code, +12 data, +16 static state (its script reader reads a serial upload too); console.c +56
  code (the capture call); aw_movie.c +8 code (the start-up call); cl_demo.c +8 code (the demo's start). Of these,
  352 bytes are the start-up rule and the demo latches added in v0.0.77 (against the earlier build with the link
  compiled in on request), 104 of them the latch where a demo starts. The level adds one console variable (24 bytes
  of structure, counted above, and 32 bytes of the zone for its value at registration). No static reservation of
  4,096 bytes or more is added: the default engine passes the static memory check. The same default built with
  `SERIAL_LINK=out` in the builder's environment is the same bytes (68040 and 68060 executables and the link map),
  its receipt records the link compiled in and its static memory is judged.
- Level 0: nothing is allocated and no device is opened. Each frame the hook reads the level and the multiplayer
  latch (a few compares and two calls); a console print makes one call that returns at a null pointer; a demo's
  start makes one call that sets the latch.
- Open (level 1 to 3): 26,650 bytes asked for: the link's own block 22,438 (its 16 KiB console ring, the 4 KiB batch
  slot and the frame buffers; the size the m68k compiler gives it), the serial request 82 and its port 34, and the
  4,096-byte read buffer the link asks serial.device to keep. Not counted: the C library's allocator serves the
  link's block from its own 32,760-byte blocks, so opening may take one more such block from the system, and
  serial.device's own unit memory. A script upload holds up to 65,537 bytes more until the script ends. At level 3
  every console message the screen does not show is formatted for the ring.
- Frame time: not measured yet; nor the start-up time, or the free memory of an engine on a real machine or an
  emulator with the link open.

The row in [what the debug features cost](performance/DEBUG_COST.md) has the details.

## The client: tools/aw_serial.py

One request at a time over one connection: `--port N` for an emulator's loopback port (default 1234) or
`--device /dev/ttyUSB0` for a dedicated Linux tty at 38400 8N1. `python3 tools/aw_serial.py --help` and
`python3 tools/aw_serial.py COMMAND --help` list the options.

| Command | What it does |
| --- | --- |
| `state` | Prints the guest's state: ticks, screen, scene, eye, health, the last batch, free Fast and Chip bytes, frame intervals, and the global position and heading in exterior play |
| `log` | Prints the latest 448 console bytes, after an eight-digit cumulative hex byte count. A snapshot: gaps are possible |
| `log --follow FILE` | Follows the console stream into a new raw FILE and its FILE.lines index until interrupted or `--seconds N` |
| `bridge` | A single local Raw or Telnet client, with optional game log, line index and session transcript |
| `console` | An interactive console: game commands one per line, the stream printed as it comes; `/state`, `/history`, `/script FILE`, `/quit` locally; with `--follow FILE` it also records the stream |
| `cmd "TEXT"` | Wraps one console command in a one-step awbatch, uploads it, reads it back, then runs it |
| `put FILE`, `get`, `run TOKEN` | The step by step awbatch path: upload (prints the token), read back, run |
| `script-put FILE` | Stage up to 65536 bytes in guest RAM and verify by reading back. No execution. |
| `script-get -o NEW.awdbg` | Read the complete staged script into a new local file before its 30-second idle timeout. |
| `script-get --macro TYPE/NAME -o NEW.awdbg` | Read one guest script authorized at game launch. Requires level 2 or 3. |
| `script FILE` | Uploads a whole .awdbg script (up to 65536 bytes), reads it back, then runs it through the game's script reader |
| `dump --enable-dump NAME -o FILE` | Held back unless asked for in that run: downloads one known guest log with CRC verification; without `--enable-dump` it is refused before any connection and writes no file (see below) |
| `watch --session ID --track FILE` | Samples the position four times a second into a new .jsonl file |

**Local two-way terminal (experimental).** One player can use a terminal on the same computer as the
bridge. Use a private, trusted machine. Telnet and Raw carry plain text. Never forward this port.
For a real Amiga, switch both computers off before connecting or disconnecting the null-modem cable.
Start both machines only after connecting it. AmigaOS needs `DEVS:serial.device`. Close other serial
clients, leave a cable duel, start an ordinary single-player game, enter `aw_serial_debug 2` locally
and wait for `Serial debug level 2 ready`. A failed open must be resolved on the Amiga first.

On the host, pick **one** of these commands. The first connects to the emulator's serial socket on
the same host. The second uses a dedicated Linux serial adapter at 38400 8N1.

    python3 tools/aw_serial.py --port 1234 bridge --follow play.log --version-report
    python3 tools/aw_serial.py --device /dev/ttyUSB0 bridge --follow play.log --version-report

Connect within 90 seconds in another window using `telnet 127.0.0.1 2323` or PuTTY **Raw** at
`127.0.0.1`, port `2323`. Enable local echo and local line editing if needed. Enter the single-use code
printed in the host window. Only that terminal is admitted. The game still speaks the checked serial
protocol on its own port. No Amiga TCP/IP stack is required. To change the local terminal port use
`--listen 127.0.0.1:2324` or `--listen [::1]:2324`. Other addresses are refused.

The terminal and the session transcript report the fixed game settings (38400 baud, 8 data
bits, no parity, one stop bit), host transport and elapsed time to open the link and receive
the first valid serial handshake. For a Linux tty the bridge reads back the local speed,
framing and disabled flow control before contacting the game. A loopback socket has no UART
to check. A successful handshake confirms a reply from the game protocol. It cannot measure
the far end's line settings. Type `/link` to repeat the original report locally, or `/state`
to request a fresh answer from the game.

The session transcript also records the UTC end time, duration and reason (including a failed
handshake, operator interrupt or terminal EOF). `/quit` closes the PC session. It leaves the
game's own debug setting alone. Use `aw_serial_debug 0` at the game console to close its port.
Closing a window does not confirm a command finished or that the game released its device.

Try `/state`, then `dbg status`. Use one printable ASCII command per line, up to 255 characters.
`/history` lists recent commands. `/version` requests `dbg ver`, as does the optional
`--version-report` on connection. The session header records PC local time and UTC. The image build
date is separate. The current serial protocol has no AmigaOS clock field.
To enable one trusted script, start the bridge with `--allow-script walk.awdbg`, then type
`/script walk.awdbg`. The terminal cannot choose other host files. Use the existing client for transfers.

An acceptance confirms submission. Wait until the matching game output arrives before typing `/quit`.
A disconnect ends the bridge. It never retries commands. Set `aw_serial_debug 0` on the Amiga afterwards.
With `bridge --follow play.log` choose four new paths. Keep them private. The raw guest bytes
go to `play.log`, line offsets to `play.log.lines`, and the readable transcript to `play.log.session`.
The display escapes control bytes and non-ASCII bytes. Check the index for incomplete output.
The bridge also writes `play.log.timeline` automatically. The ordinary `log` and `console` modes
keep their existing formats. A reconnect starts a new capture with a new name.

**Finding a delay.** Open the timeline as text. Each line is a JSON object with the PC's UTC
time to six fractional digits and monotonic milliseconds since the bridge began opening the
game link. Subtract `elapsed_ms` values even if the PC clock changes. For example, if `INPUT`
is at 200 ms, `ACCEPTED` at 365 ms and the matching output at 520 ms, submission took 165 ms
and you waited another 155 ms for that output. Check the text or batch name to identify the
response. Unrelated console lines can appear first.

- `OPEN` and `READY` cover connecting and the handshake. `INPUT` marks dispatch of each
  terminal command, including local commands and an automatic version request.
- Match `TX` and `ACK` or `REFUSED` by `seq`. The send stamp is taken just before the PC
  attempts the write. The response stamp is taken when the final read of the frame returns.
  The bridge writes the pair after validation. `rtt_ms` measures that exchange. The operations
  are `?` for handshake, `B` or `U` for beginning a command or script, `P` for upload,
  `G` for readback, `R` or `X` for submission and `S` for state.
- `ACCEPTED.command_ms` covers dispatch through the final acceptance reply, including upload
  and readback. Wait for the game output to verify execution.
- `POLL` summarizes history header requests through the next nonempty read. Check `polls`
  and `max_poll_ms` for repeated polls or a slow request. `RX` gives each console fragment
  the receive time of its own checked data frame. Several lines can share a stamp. Ignore
  `initial: true` when timing fresh output. Each fragment names its line and raw byte range
  from `start` inclusive to `end` exclusive. `complete: true` marks the line ending.
  JSON text maps bytes one to one using Latin-1. The raw file remains authoritative.
- `GAP` marks output that never reached the PC. `start` is where the raw file goes on and `reason` says whether
  the game printed too much or a range expired during the read. See
  [the log stream and lost lines](#the-log-stream-and-lost-lines).
- `ERROR` and `CLOSE` record the stop reason. An unanswered transmission can appear without
  an acknowledgement. The bridge never retries automatically.

The game supplies history on request. The PC polls again after submission and otherwise waits
about 100 ms between checks. An upload, a slow link or a busy host can extend that wait.
A line may have been buffered in the game before the PC asked for it. These times measure what
the PC observed. They cannot isolate the Amiga's execution time or the instant a bit crossed the
cable. In an offline Linux socket-pair check with 30 data replies, the bridge sampled its clock
within 0.030 ms of the final host read returning. This sample gives no accuracy guarantee for
another PC, a live emulator or a physical cable. No extra game requests are made for timing.

Examples, each command on its own connection (every invocation opens a new one; `console` keeps one):

    python3 tools/aw_serial.py --port 1234 state
    python3 tools/aw_serial.py --port 1234 cmd "dbg status"
    python3 tools/aw_serial.py --port 1234 put route.batch
    python3 tools/aw_serial.py --port 1234 get
    python3 tools/aw_serial.py --port 1234 run TOKEN
    python3 tools/aw_serial.py --port 1234 script walk.awdbg
    python3 tools/aw_serial.py --port 1234 log --follow full.log
    python3 tools/aw_serial.py --port 1234 dump --enable-dump qconsole -o qconsole.log
    python3 tools/aw_serial.py --port 1234 dump --enable-dump log:walk01 -o walk01.log
    python3 tools/aw_serial.py --port 1234 dump --enable-dump walk:walk01 -o trail.csv
    python3 tools/aw_serial.py --port 1234 watch --session walk01 --track walk.jsonl

Compare the bytes `get` prints with the original before `run` with the eight hex digits `put` printed. The eye
coordinates in `state` are local to the scene. The console's history lives in memory only.

`console` reads what is typed or piped in as it comes, not a line at a time: every line is handled once, in order,
as soon as its line feed has come, also when several come in one write, and the stream is still polled while a line
is only partly typed. A line is sent only once its line feed has come: input that ends inside a line is not sent,
and a line longer than 8192 bytes is refused with a message as soon as it passes that length, its rest dropped up to
its line feed. With `--seconds N` no line is started at or after the end, also one typed before it. `/quit` ends the
console at once; the lines after it are not sent.

`log`, `console` and `watch` take `--track FILE --session ID` (and `--build`, `--route`, `--save`, all operator
supplied) to write the position samples while they run. Every output file is new (created exclusively, mode 0600):
an existing file is never overwritten.

A command is one printable ASCII line of 1 to 255 characters without `;`, `|` or `>>`. Acceptance only confirms
submission: check state and the stream for completion. A missing reply may mean the command ran: never replay
automatically after a lost reply. A disconnect can lose an acknowledgement after submission: reconnect and read the
state. After a guest restart, discard old tokens and pending traffic. Check reconnection under FS-UAE before relying
on it.

**Exchange a script without executing it**

Use a dedicated trusted serial cable with a second Linux machine at 38400 8N1.
In a normal single-player game leave `aw_remote 0` and enter `aw_serial_debug 2`
locally. For guest-file export only, include the literal argument
`-awserialexport=routes/lap01` at game launch. This grants read permission solely
for `awdbg/routes/lap01.awdbg` under the game folder. It does not open the port.
Keep that folder local, trusted and free of links. Finish the recording first.
For example, arm `dbg recorder macro routes/lap01`, start and stop with F7,
then wait for the saved message. Use the same case for the option and request.
The transfer only copies the script text. Its companion .awr recording, called
scripts and other parts remain separate. Treat received commands as untrusted.

From the Linux project folder choose your actual serial tty and local paths.
Use a single controller, one action at a time. Choose new names for outputs.

    python3 tools/aw_serial.py --device /dev/ttyUSB0 script-put walk.awdbg
    python3 tools/aw_serial.py --device /dev/ttyUSB0 script-get -o check.awdbg
    python3 tools/aw_serial.py --device /dev/ttyUSB0 script-get --macro routes/lap01 -o lap01.awdbg
    python3 tools/aw_serial.py --device /dev/ttyUSB0 console --follow play.log

For a log-only capture replace the last action with `log --follow play.log`.
Enable `aw_remote_log 1` locally for log capture. Read the .lines index and
report gaps. Stop the interactive client with `/quit` and set
`aw_serial_debug 0` on the game. Never use this link for multiplayer.
The game refuses export during recording or an active batch. Do not change
the source during a transfer. A CRC detects transfer corruption and cannot
authenticate the sender. Local output needs a new .awdbg name on a filesystem
supporting hard links. `script FILE` deliberately uploads and runs a script.

The receiver requires the updated guest. H returns the size and CRC32 of a
complete U draft as two eight-digit hex fields. G still reads 256-byte slices.
M takes the exact ASCII macro key without an extension (up to 57 bytes), which
must match a local launch argument. It returns the eight-digit hex size.
J and K then return ordered 512-byte slices and the CRC32 as for log reads.
Both paths accept 1 through 65536 bytes and reject NUL. Neither issues R or X.

## Toolkit Serial

The [Serial tab](AMIWIND_TOOLKIT.md#serial) uses the same bridge, command checks, transcript
and timing files as the local terminal. Run a single controller. Close other serial clients first.

1. For a real Amiga, turn off both computers before connecting or disconnecting the cable.
   Connect the cable first, turn both computers on and restart the game.
2. In normal single-player play, set `aw_remote 0` and enter `aw_serial_debug 1` for observation
   or `aw_serial_debug 2` to allow commands. Wait for the game to confirm that the link is ready.
3. Start the Toolkit with its [serial options](AMIWIND_TOOLKIT.md#serial). Choose **Serial**,
   enter the 90-second code printed on the PC and choose **Connect**. The game first receives a
   handshake. A successful connection reports the link settings. The initial console text can
   include output from before the connection.
4. Other local tabs can read the same session. Only the paired tab can send a command.
   Try **State** or **Version**, or type `dbg status` and press Enter. Use one printable ASCII
   command at a time, up to 255 characters. Wait for the response. A queued command still needs
   the game's acceptance and output. After an interrupted request check the transcript before
   deciding whether to send it again.
5. Choose **Disconnect**, wait for the session to close, then use `aw_serial_debug 0` on the
   Amiga. Closing the PC session leaves the game's setting alone. Reloading or closing the paired
   tab does not end the session. After 10 seconds without contact the PC prints a new code when
   an open Serial page next asks for the status. Enter it in the reloaded page, or in another tab,
   to control the same session. The old tab then can only watch. Until the code is entered, the old
   tab may still come back. After two minutes without contact the session ends. A late poll,
   command or new code cannot revive it, even during a long console read. A command that is still queued when the session ends is cancelled
   before it is sent and never replayed: the page says so, and the transcript and the timeline
   (`CANCELLED`) record it. A command the bridge has already taken is never reported as
   cancelled: look for its reply in the transcript.
   If the link failed in the first console read after a command was accepted, the terminal reports
   incomplete capture. Do not resend the command. Check the game state before continuing.
   A burst of output that the link could not keep up with is only marked as a gap. The session goes on.

The helper listens on `127.0.0.1:2381` and accepts one local Toolkit origin. The emulator
target is also on loopback. Keep both ports private. Use a dedicated private folder outside
the checkout. Local viewers on this trusted computer can read its `.session` and `.timeline`
files. Use simple names made of letters, digits, dots, underscores and dashes. Do not put
unrelated logs or links there. Credentials stay out of the capture. Commands and their output
are recorded, so keep secrets out of commands.

To [exchange a complete script](#the-client-toolsaw_serialpy), disconnect the Toolkit first
and use `script-put` or `script-get` with the same endpoint. Uploading to RAM and running
a script are separate actions. The Toolkit command field accepts game commands and the
bridge shortcuts `/state`, `/version`, `/history` and `/link`. It cannot choose files on the host.

## Keys sent to the game

`dbg sendkeycombo COMBO [MS]` holds keys down together for a set time, as a player at the keyboard does.
`dbg sendkeycombo SHIFT+W 1500` makes him run forward for a second and a half. It is a console command like any other:
the client's `cmd`, `console` and `bridge`, the Toolkit's Serial page, a batch and a script all send it, and it works
without the serial link too. Two more commands work the windows: `dbg sendkey KEY` taps one named key and
`dbg sendkeys TEXT` types into the player's or a potion's name field.

| Command | What it does |
| --- | --- |
| `dbg sendkeycombo SHIFT+W 1500` | Holds both keys for 1500 ms (1 to 10000), then lets go of them |
| `dbg sendkeycombo SPACE` | No time: a tap, down for one whole frame of the game |
| `dbg sendmouse LMB 600` | Holds the left mouse button for 600 ms: a blow. `MMB` and `RMB` are the middle and the right one |
| `dbg sendmouse move 680 0` | Moves the mouse once, 680 pixels to the right: about a right angle at the default settings |
| `dbg sendkeycombo release` | Lets go of everything either command holds; `dbg sendmouse release` is the same |

A combo is one to eight keys joined by `+`, in any case: SHIFT, CTRL and ALT, the letters, the digits, the names of
`dbg sendkey` (ESC, ENTER, TAB, SPACE, BACKSPACE, DELETE, LEFT, RIGHT, UP, DOWN, HOME, END, PAGEUP, PAGEDOWN), F1 to
F12, and the mouse buttons (below). The keys go down in the
order written and come up in the reverse order through the game's own key handler, so the player's bindings and settings
decide what they do. The whole line is checked first: a wrong one presses nothing.

**The mouse buttons have two names each**, and they differ while the debug HUD is on (`dbg hud on`). LMB, MMB and RMB
are the game's: the left button strikes and pins nothing, and the middle and right ones do what they are bound to and
leave the HUD open. They work in a combo too: `dbg sendkeycombo SHIFT+LMB 600`. MOUSE1, MOUSE2 (the middle button on the
Amiga) and MOUSE3 (the right one) are the player's own click: with the HUD on the first pins what he aims at and gives
no blow, and the other two close the HUD. With the HUD off the two names do the same.

**The mouse is moved by `dbg sendmouse move X Y`**, X to the right and Y down, each from -2000 to 2000 pixels: the view turns
as under the player's hand, by his own mouse sensitivity, and in a window the pointer moves. What a combo holds stays
held, so he can turn while he walks. The line `sendmouse: moved 680 0` answers it; `hdg` and `pitch` of the play readout
say where he looks now.

A second combo adds to what is held (`W 3000`, then `LMB 300`: a blow while walking), each with its own time. A key
the command holds already takes the time of the new combo, with no gap, so a walk can be renewed before it ends. Eight
keys at most are held at once.

**Ctrl is the sneak key** by default, and it does what it does under a player's finger. With the option Sneak key: Toggle
(`aw_sneak_toggle 1`, the default) each press changes the stance: `CTRL+W 2000` starts sneaking, walks for two seconds
and leaves him sneaking; `dbg sendkeycombo CTRL` stands him up again, and `CTRL+W` sent to a sneaking player stands him
up and walks. With Sneak key: Hold (`aw_sneak_toggle 0`) he sneaks exactly while the keys are down.

The console prints a line when the keys go down and one when they come up, with the reason, so a script can wait for it:

    dbg sendkeycombo SHIFT+W 1500
    waitfor line "let go SHIFT+W" timeout 5

    sendkeycombo: pressed SHIFT+W for 1500 ms
    sendkeycombo: let go SHIFT+W (time)

The lines of `dbg sendmouse` start with `sendkeycombo:` as well (`sendkeycombo: let go LMB (time)`).

**No key stays down.** The game keeps the time, not the PC, so a hold ends by itself whatever becomes of the cable: in
the first frame the game serves after its time, ten seconds at most. That is not an exact clock: a slow frame or a pause
of the game ends it as much later. It ends at once, for every key the command holds, with one of these reasons:

- `release`; `serial link closed` (level 0, a new level, a device error, any other reason the link closes for) and
  `serial link silent` (the 30-second limit of an upload or a file read);
- `map change` (a border of the outdoor map is one), `load`, `New Game`, `death`, `the game ended`;
- `window opened: NAME`, `window closed` (for keys sent into a window), `console opened`, `a message line has the keys`;
- `a demo plays`, `the recorder records or plays`, `a cable duel has the keys`,
  `another scripted input is running`, `a multiplayer game`;
- `a key was bound` (any key) and `the game let every key go` (its window lost the focus, or a video started).

Nothing tells the game that a cable was pulled between two commands: then the hold's own time ends it, ten seconds at
most.

What a key gave the game ends with it, also when a window takes the key's release or the key is bound to something else
by then: a guard held with `MOUSE3` is down after the inventory opened. Nothing else ends with it: a Shift bound to the
guard in the meantime ends the run it started and leaves a guard the player holds with another button up. The end goes
through the game's command buffer.
When that is full (a long configuration file is running), the line says `keys up MOUSE3 (REASON), an end waits for room in
the command buffer`; the first frame with room ends it, and a second line says so, with the reason
`room in the command buffer again`. Until then the guard stays up. The player's other keys and buttons are not touched
for it.

The player's own keys stay his. A key he holds already is not pressed again and not let go (the line says so), and one he
presses while the command holds it is his from then on: what it gave the game ends when he lets go. Shift, Ctrl and Alt
count as his while the last key or mouse button reported them down, so one whose release the game never got does not stay
down after the hold.

It is refused, with one line and nothing pressed, while any of the states above has the keys, while the console is open
(`the console has the keys`: the command is for the link, a script or a bound key, not for typing in the game's own
console) and while the game is loading. A key bound to a button command of over 22 letters (the game's own have at most ten) and a
nearly full command buffer are refused too. In a script or a batch a refusal cancels the run.

What it costs is in [what the debug features cost](performance/DEBUG_COST.md).

## The play readout

`dbg playstate on` prints the game as text, a few short lines once a second, for whoever plays it over the link without
seeing the picture: where the player is, what he faces, how he is, whom he fights, who fights him and from where, and what the last hit did. With
[the keys above](#keys-sent-to-the-game) the game can be played from the other end of the cable. It is a console command
like any other, and its lines are console lines: `log --follow`, `console` and `bridge` show them, a script's
`waitfor line` sees them, and it works without the serial link too.

| Command | What it does |
| --- | --- |
| `dbg playstate on` | A sample in each second of real time, until `off` or until the link closes |
| `dbg playstate off` | Ends it; `dbg all off` does too |
| `dbg playstate once` | One sample now, also while the readout is off |
| `dbg playstate line` | [The fight in one line](#the-fight-in-one-line), now |
| `dbg playstate line 4` | That line 4 times a second (1 to 5), in place of the sample, until `on`, `off` or the link's end |

One sample:

    P1 n=42 tick=812 scene=seyda local=0,-48,72 hdg=90 pitch=-8 win=game hp=42/60 mp=23/50 ft=89/120
    C1 n=42 aim=17 hp=19/45 enemy=18 hit=7 src=18 dst=me kind=blow dmg=4 age_ms=160 foes=1
    E1 n=42 ref=18 hp=31/55 dist=128 brg=45 dz=-6 id=mudcrab

The fields keep their order. `-` is none and `?` is not known: a number is only ever what the game itself holds.

| Line P1, the player | What it is |
| --- | --- |
| `n` | The sample's number, the same in all its lines. A gap is samples left out (below) |
| `tick` | The game's `ticks`, as `state` prints them |
| `scene` | The scene he stands in, as `state` prints it |
| `local` | His place on that map, whole units, as `dbg pos` counts them |
| `hdg`, `pitch` | The way he looks: compass degrees (0 north, 90 east) and the tilt, down positive |
| `win` | The window open, by the names of `waitfor screen`; `game` in play |
| `hp`, `mp`, `ft` | Health, magicka and fatigue, now and at most, in whole points; `?` before there is a character |

| Line C1, the fight | What it is |
| --- | --- |
| `aim`, `hp` | The person, creature or body in the view's middle, by its reference number as `dbg actorstate` takes it, and its health. `?` for the health of one nothing has changed since the game data |
| `enemy` | The actor of the enemy health bar: the one the player last struck at, while the bar shows. One that attacks first is not here before he strikes back; its hits are, as `src` |
| `hit` | How many hits the readout has seen |
| `src`, `dst` | Who struck whom in the last one: a reference number, or `me` for the player |
| `kind` | `blow`, `shot`, or `fatigue` for one that took fatigue alone |
| `dmg` | What it took, in points; one decimal when it is not whole |
| `age_ms` | How long ago it landed, in milliseconds of real time |
| `foes` | How many persons and creatures fight the player now, however far away: alive, and he is the one they fight |

Each of the nearest four of them has a line E1, the nearest first. There is none while nobody fights him.

| Line E1, one who fights him | What it is |
| --- | --- |
| `ref`, `hp` | Its reference number (`e` and a number for one without: below), and its health now and at most |
| `dist` | How far away it stands on the ground, from the middle of one to the middle of the other, in the map's units |
| `brg` | Which way it is from where he looks, in degrees to the right: 0 ahead, 90 right, 180 behind, 270 left |
| `dz` | How much higher it stands, in the same units; negative is lower |
| `id` | Its name in the game data, at most 31 letters, always the last field: it can hold spaces |

An actor the game data did not place, such as an opponent of the Vivec Arena, has no reference number. It is named by
`e` and its entity number, as in `e57`, the same in `aim`, `enemy`, `src`, `dst` and `ref` for as long as it stands on
this map. `dbg actorstate` does not take that name.

A hit is a blow or a shot that landed, given or taken by the player. A miss and a block are none
(`dbg combat readout on` tells those), and the blows of two other actors are not told. A spell, a fall, lava and drowning
show in `hp` alone. The last hit is forgotten on a new map, on a load and at New Game, and its fields are `-` until the
next one; `once` with the readout off prints `?` for them, as nothing was counted.

**No old samples.** While the PC has not read the last sample from the link, the next one is left out and only its
number goes on. A reader that stops finds that one old sample and then a new one, never a queue. While a map loads there
is no sample. The lines P1 and C1 are about 190 bytes together, and each line E1 about 65 more.

**It ends with the link**: at level 0, a new level, a device error or any other reason the link closes for, the game
prints `playstate: off (serial link closed)`. Without a link it goes on until `off`. A new map, a load and New Game leave
it on. It is not saved.

### The fight in one line

`dbg playstate line` is the same fight for a player that is a program: everything it decides by in one line, as often as
five times a second, with what stands in its way.

    S n=42 t=812 win=game me=42/60 ft=89/120 op=31/55 at=0,-48,72 face=90 op@=45 d=128 dz=-6 gap=113 can=0 opface=315 opdo=wind wall=F36:wall,L--,R80:actor,B-- hit=0 ref=18 foes=1

The opponent is the nearest of those that fight him, the first E1 above. Without one its fields are `-`. Every direction
is a whole number of degrees to the right of a facing, 0 to 359: 0 ahead, 90 right, 180 behind, 270 left.

| Field | What it is |
| --- | --- |
| `n`, `t`, `win` | The line's number, the game's ticks and the window open, as `n`, `tick` and `win` above |
| `me`, `ft` | The player's health and fatigue, now and at most |
| `op` | The opponent's health, now and at most |
| `at`, `face` | His place on the map and the compass heading he looks along, as `local` and `hdg` above |
| `op@` | Where the opponent is from where he looks |
| `d`, `dz` | How far it stands on the ground, middle to middle, and how much higher |
| `gap` | The room between their two bodies on the ground, never below 0 |
| `can` | 1 when a blow with the weapon in his hand would land on this opponent now, by the rule a swing's own hit uses: its reach, the aim, and nobody nearer in the way. 0 with a lockpick or a probe in his hand and while he is vanished (`dbg vanish`), which strike no one. `-` when the attack key is no blow: with a weapon that shoots, or a spell ready |
| `opface` | Where he is from where the opponent looks: 0 when it faces him, 180 when its back is to him |
| `opdo` | What it does: `idle`, `move`, `wind` (a swing whose blow has not come yet), `swing` (the rest of it), `cast`, `block`, `dodge`, `hurt`, `down`, `flee` or `dead` |
| `wall` | What stops him ahead (F), left (L), right (R) and behind (B) of where he looks: how far his body can go that way and what is there, `--` when nothing stops him within 128 units. It goes by the walk's own rules, those in force (`aw_step_rules`, `sv_nostep`): a step he can climb and a slope he can walk up do not count and what stands behind them does; a creature as low as a step does count, for a walk never climbs one. Eight things on the way are looked at; with more of them, on long stairs, the side reads `F60:?`: nothing stopped him for 60 units and what comes after is not known. The edge of a drop is not told, nor a low creature on lower ground behind a kerb until he has come down to it |
| `hit` | 1 while the move he asks for goes nowhere (below) |
| `ref` | The opponent's reference number, as in E1 |
| `foes` | How many fight him |

What is there has five words: `wall` (the map, a building, a rock, furniture that is part of the scenery), `door`, `actor`,
`object` (any other thing that stands by itself) and `bounds` (an edge that stops the player alone, such as the end of the land).

**A move that goes nowhere answers back.** While the line runs, a move asked for by the keys or the link that has gone
nowhere for a quarter of a second prints one line of its own:

    BLOCKED (collision: wall) at=0,-48,72 face=90 move=180 by=- t=812 count=1

`at`, `face` and `t` are as above, at the moment he was stopped, `move` is the way he tried to go from where he looks (180
is back), and `by` names an actor or a thing by its number. `(collision: none found)` means he does not move though
nothing is in the way: he is held, knocked down or carries too much. It comes once; it comes again after he has moved, let
the keys go or tried another way.

While the PC has not read the last line it waits, also when he has let go or moved on by then: it is told as it was. One
waits at a time. Stopped again before it is read, the newer one takes its place, and `count`, which goes up by one for
each, shows the gap. A new map and New Game forget the one that waits; New Game starts `count` anew.

A line is about 200 bytes. When the PC reads slower than the lines come, lines are left out and never queued, as above.

### What the readout leaves alone

The lines never show over the view, and they come with the console stream off too (`dbg consolestream off`), as the reply
to a command does. Nothing in the game changes for them: no actor's record is made, and nothing the game keeps is
written.

What it costs is in [what the debug features cost](performance/DEBUG_COST.md).

## Receiving is not running

Uploading and running are separate requests. A batch (`put`, at most 4096 bytes, a complete awbatch with a unique
name, matching step count and footer) or a script (`script`, at most 65536 non-NUL bytes) is first staged in RAM
and read back byte for byte; it runs only on the explicit run request with its token, once. Example batch:

    awbatch begin check_01 steps 1
    dbg status
    awbatch end check_01

Put and get never execute the staged bytes. Run consumes the slot on an attempt to parse it. A new upload replaces
the previous slot. Guest uploads stay in RAM. The host saves a download only on request. A script goes through the normal script preflight,
part boundaries, macros and handlers, as a file would; the macro and recorder files it calls must already be
installed. A late syntax error refuses the whole script before any step runs. A batch command can itself change
game state.

## The log stream and lost lines

The guest keeps the last 16 KiB of console output in a ring and counts the bytes and the line endings it has seen,
both modulo 2^32. `log --follow` and `console --follow` read the ring from where they last stopped and write:

- FILE: the console bytes as the guest printed them, unchanged;
- FILE.lines: `first N discarded M partial P` (the first line received, how many were gone before attaching,
  whether the first line was cut), then one `LINE OFFSET` row per line ending, and `stopped`, `stopped by operator`
  or `incomplete REASON` at the end.

Sequence loss is detected, never hidden:

- Each request carries a sequence number; the guest refuses a repeated, skipped or wrapped one ("sequence").
  The client never resends: a request or reply lost on the line stops it when the answer does not come (8
  seconds on the emulator port), and a missing reply may mean the request was carried out.
- When the client falls more than the ring behind, it stops with "log gap: N bytes, M line endings lost or guest
  restarted"; a range the ring no longer holds is refused as "log range expired".
- The `bridge` and the Toolkit's Serial page go on after such a gap. The transcript says once that output is missing
  and shows the newest whole lines the guest still holds, 4 KiB at most. It gives no number of lost bytes: after a
  restart the guest counts from zero again. FILE.lines gets `gap OFFSET`, where the raw FILE goes on, then
  `resumed N partial P`, the number of the first line after the gap and whether that line was cut. A lost link, a
  broken frame or any other refusal still ends the session. A command is never sent again.
- The line endings received must add up to the guest's own count, or it stops with "log line sequence mismatch".
  This also holds for the read after a gap when it takes everything the guest still holds. When it takes only the
  newest part, the count before that part is not known.
- An overrun before attaching is reported as INCOMPLETE with the discarded count.

Capture before reproducing a fault. The live stream never writes to the game disk. Use a closed disk log to
recover missing bytes.

## Full log dumps, read back

The dump is held back unless one run asks for it. Without `--enable-dump`, the client's `dump` command is refused
before it opens the port or the device, whatever else follows it: it prints that the log dump is held back, exits
with an error and writes no file. Only that exact word on the command line of that run, before or after `dump`,
turns it on, for that run only: not an abbreviation, a value given to it, the word after `--`, an environment
variable, a setting or anything the guest sends. Any other command refuses the word. The module's own dump function and command dispatch refuse it the same way when called directly, before
any request, file or folder, unless they are given the opt-in itself (`enabled=True`, `enable_dump=True`; a value that
is only true, such as 1, is refused). The link's low-level reader (`Link.dump`, which reads one named log into a
buffer its caller gives) checks no opt-in of its own: in the client only `save_dump` calls it, after that check. Use
`log` for a snapshot or `log --follow FILE` to keep the console stream (see above); neither fetches a whole existing
file.

The hold is the client's, not the guest's. A serial-debug build at any open level, the read-only level 1 included,
still serves these predefined logs over the file requests (F, J and K below) to whatever client is on the link,
never a path a peer names. Holding the dump back in this client does not stop another client from reading them;
close the link (level 0) to refuse the reads. `dump --enable-dump` downloads one of them:

| NAME | Guest file |
| --- | --- |
| `qconsole` | qconsole.log in the game folder (-condebug) |
| `profile` | walk-profile.csv |
| `log:NAME` | logs/NAME.log (`dbg logtofile NAME`) |
| `combat:NAME`, `frames:NAME` | logs/NAME/combat.csv, logs/NAME/frames.csv |
| `walk:NAME` | logs/writemap/NAME.csv (`dbg writemap on NAME`) |

NAME is 1 to 26 letters, digits, `-` or `_`. Stop the writer first (`dbg logtofile off`, `dbg writemap off`): a
log they still have open is refused. The guest sends the file in 512-byte pieces up to its size when opened,
and the CRC32 of what it sent. The client writes it into a new private folder beside FILE (named by the system,
open to the user only), never under a name another program could know, and keeps the file open for reading until it
is done: whatever becomes of the names, its bytes stay reachable through that handle. It checks the guest's CRC,
reads its own closed staging file back and checks its length and CRC again, and only then publishes it under the
given name with a hard link, which never replaces a file (a filesystem supporting hard links is needed). Then it
opens the given name and reads it back: the same file, its length and CRC, and after the read, with the file still
open, the given name (looked up again, never followed through a link) still that same regular file, and its length
and its modification and change times what they were before the read and since the staging file was read back. Only
then are the size and the CRC printed. Each name the client opens again, the staging name for its own handle and the
given name for its read back, is looked up first and must show the dump's own regular file. It is then opened
read-only with `O_NOFOLLOW`, `O_NONBLOCK` and `O_NOCTTY` where the system has them (no link followed, no controlling
terminal taken), and the file opened is used only when it is that same regular file. A named pipe put on the name
is refused by the lookup, or, when it is put there between the lookup and the open, opens at once with no writer
and is refused as another file: either way the failure says what was seen, and the name is left as it is. Another
kind of device put there between the lookup and the open is never read, but how long its open takes is up to its
driver.

- A FILE or FILE.partial that exists when the dump starts is refused before any request. Neither name is ever
  removed or replaced, also not a file another program puts there while the dump runs.
- The bytes received are counted as they arrive, their length and CRC, apart from any file. A name or a copy is
  called the bytes received only when it reads back as that count, through the dump's open handle or the copy's own
  name, with no change seen across the read (the same checks as for FILE). A name that holds the dump's file but
  reads back otherwise, shows a write during the read, or cannot be read is named as the dump's file, unverified,
  with a line that says which (a read error is never reported as a change). A copy that reads back otherwise is
  named as an unverified copy of the dump's file as it remained.
- Before a kept name (the staging name or FILE.partial) is named, its read back ends with that name looked up again,
  with the dump's handle still open, whatever the read showed: other bytes, a longer file, a write or an error. A
  name that holds another file by then, is gone or cannot be looked up is never named for the dump, also when its
  bytes were seen to differ (for FILE.partial the message says what is on it): the dump's file is named under
  another of its names that is seen to hold it, or a copy is made from the open handle and named as what it reads
  back as. The read back of FILE itself looks FILE up again after every read that completes, whatever bytes it read,
  and the failure then says when the name was given to another file. A read or a lookup of FILE that fails with an
  error is passed on as that error, without another lookup of FILE: FILE is left as it is, never reported as
  published, and the dump is kept in the staging folder as for any failure after the link.
- A failure before the publication leaves nothing under FILE (unless its link reported an error, see below). The
  dump's file is kept as FILE.partial when that name
  is free and, looked up again, holds it, and the staging folder is left beside it (see below). Otherwise it stays
  in the staging folder, and the message names the place, and
  FILE.partial when it holds another file. The staging name is named only when it is looked up again at that moment
  and holds it; when it holds another file, or the lookup itself fails, a copy is made there from the open handle.
- After the link, until the publication is confirmed, a failure (the given name holds another file or other bytes,
  or shows a change across its read) prints nothing as published. The given name is left as it is,
  never removed or replaced, and the dump is kept in the staging folder, named as unverified: "the dump is kept,
  unverified, in PATH" when it still reads back as the bytes received, "the dump's file is kept, unverified, in PATH"
  when it does not or that is not known. The staging name is named only when it is looked up both before and after
  the open handle is read back and holds the dump's file both times; otherwise, or when a lookup fails, a copy is
  made there from the open handle. The next line says whether it still reads back as the bytes received (the same
  length and CRC), was changed in place, was written to while it was read back, or could not be read.
- A hard link can be made and still report an error. When the link to FILE or FILE.partial reports one, that name
  is looked up: the message says when it holds the dump's file all the same, or when the lookup fails and whether it
  does is not known. Such a FILE is never reported as published: the message says it is not confirmed as published,
  and it is left as it is. When FILE holds the dump's file, the failure is handled as one after the link (the dump
  kept in the staging folder, no FILE.partial); otherwise as one before the publication. A FILE.partial that holds
  the dump's file is checked and named as any kept name; one that cannot be looked up is left, and the dump's file is
  named in the staging folder or copied.
- A copy from the open handle has a short name of its own, `rescued-` and a few random characters, so it can be made
  wherever FILE.partial fits, also for the longest FILE. It is named only after it is read back through that name,
  while its own handle and the dump's are still open: the same file, the bytes copied, no change across the read. A
  name that holds anything else by then is left as it is and said so, and a fresh copy is made, three at most. When a
  check of the kept files itself fails, the message says so, leaves the staging folder as it is and still names such
  a copy. The copy holds what the dump's file held when it was copied: it is called the bytes received only when it
  reads back as their count. Only when the handle cannot give one, or no copy can be verified, does the message say
  that the bytes received could not be kept.
- No name is removed once the dump's file is in the staging folder, on success or on failure: a name can only be
  removed by name, and another program could put a file on it between any look and the removal. After a correct
  publication the dump is published, checked and reported as such, with a warning on the error output that names
  the private folder; with FILE.partial the same lines follow it. The folder may still hold a second name (a hard
  link) of FILE or FILE.partial, one file under two names, open to the user only. A hard link is no independent
  backup: a write through either name changes both, the bytes stay readable through the folder after FILE is
  removed (sensitive data too), and they use space until every name is gone. The client never removes it and has no
  cleanup of its own; look at what the folder holds before removing anything from it. Only a folder that is still
  empty, before the dump's file is made in it, is removed, and left when even that fails.

What the checks can see. The last look is the end of what the client observes: a change made to FILE after it, or
made in place within the resolution of the file system's clock without changing the length, is not seen. The
staging file and FILE are one file under two names (a hard link): the staging copy cannot keep the bytes apart from
a change made in place, so a program that writes into FILE writes into the kept dump too; the line after the kept
path says whether its bytes are still the ones received. That comparison is by length and CRC32: it finds a change,
not a program that writes other bytes with the same length and CRC32 on purpose.

Buffered or growing files may omit final lines. Disk reads can stall a frame, so use an idle guest.
For a full record, start the game with `-condebug`, or run `dbg logtofile walk01` and `dbg writemap on walk01`,
before testing, and stop each before the download.

## Wire

One outstanding request. Each frame is @, eight lower-case hex sequence digits, one operation letter, hex payload,
*, eight hex CRC32 digits, LF. The CRC covers the bytes between @ and *. @ always resynchronizes. Drop malformed
frames. Query ? with sequence zero for the next sequence. Start at one. Every in-order framed request consumes its
sequence even on refusal. Refuse duplicates, gaps and wrap. Sequence history lasts for this game only. A
acknowledges, E refuses.

| Request | Payload | Reply |
| --- | --- | --- |
| B | length and CRC32 of an awbatch (8 hex digits each); its sequence is the token | |
| U | the same for a whole script, up to 65536 bytes | |
| P | 1 to 256 bytes appended | total length |
| G | an eight-digit offset | up to 256 staged bytes |
| R | the batch token | `accepted ID` |
| X | the script token | `accepted serial-TOKEN.awdbg` |
| S | | the state lines, `end` |
| L | | the byte count and the latest 448 console bytes |
| D | none | byte count, retained bytes, total and evicted line endings (8 hex digits each), lost-prefix and partial-first-line flags |
| D | cursor and length (8 hex digits each) | up to 512 bytes of the ring from that cursor |
| F | a log key | the file's size |
| J | the next offset | up to 512 bytes of the file |
| K | | the CRC32 of the bytes sent |

At level 1 only S, L, D, F, J and K are answered; the rest are refused as "read only". Stop before restarting a
guest.

## Live walk on the Toolkit map

`console`, `log` and `watch` (and the runner) write the player's position with `--track FILE.jsonl --session ID`
(`--build`, `--route` and `--save` are operator supplied), for example:

    python3 tools/aw_serial.py --port 1234 console --follow walk.log --track walk.jsonl --session walk01 --build IMAGE_ID --route r001 --save start01

Each line is one `aw-live-position-1` sample: the session, the time, the game's ticks, the scene and screen, the
heading, the batch state, the health and, in exterior play, the global position. In the Toolkit's Map page choose
Live walk and select the growing .jsonl file, in a browser with local file access on localhost, from a shared folder
it can see. The map reads it twice a second, draws up to 512 recent exterior points with the heading, and breaks the
line across interiors, scene changes and large jumps. Every sample more than five seconds older (or newer) than the
page's clock is dropped, not only the newest, so keep the clocks in step; with none left the status says "stale",
or "clock skew" when the newest is ahead. Every value the status shows (the scene, the position, the health) is the
newest kept sample's, the one the line ends at and the marker stands on; when newer samples ahead of the clock were
left out, it says "clock skew" and shows nothing of them. The health is shown as `HP CURRENT/MAXIMUM`, as the
guest sends the pair (each to one decimal; a maximum not known stays `?`, as in `HP 90.0/?`); with the current value
not known, or no health in the sample, no HP is shown, never a made-up one.
The map follows the session and build of the first sample it reads: when the file later holds another session or
build, or its newest sample goes back in ticks or time, the walk stops and says why, and you choose Live walk again
to follow the new one. A sample rewritten within the same millisecond is drawn as it now is. It refuses a file that
mixes sessions or has a malformed position. The map only reads the file.

## Verification

Run `python3 -B -m unittest discover -s tests -p 'test_aw_serial*.py' -v` and `python3 -B -m unittest
tests.test_serial_debug_off tests.test_serial_link_choice tests.test_serial_lifecycle` in a Linux checkout of the
repository. They use socket pairs, a pseudo-terminal, the
real wire codec, batch parser, script reader and executor, and mocked device completion; tests/test_aw_serial_cancel.py
runs the adapter itself on simulated frames with a scripted serial.device (a reply write made short or failed after
a run request, then level 0 or a dedicated server, and runs started from the console) and counts every call of the device:
none at level 0 through start-up, 400 frames, console prints and a simulated archive round (the archived variables'
text built in memory and their values set again; no config file is written or read), one open for a level or
`-awserial`; each of six deliberately broken adapters must fail that check. tests/test_aw_serial_quiet.py runs the
same adapter through quake.rc and its start-up files with a counter of its own on every call the link makes: its
memory, the port, the request, the device and each I/O, the exit list, files, the command buffer and the executor,
console prints, console captures and variables. At level 0 it finds none through start-up, 400 frames, 2,000
console prints with the stream and the remote log on and off, config.cfg written and read again, a load, a practice
fight, a cable duel, a dedicated server, the remote console, a listen server, a network game, a demo and shutdown. It then follows
each level, `-awserial`, a level from a start-up file and from a test drive's test.cfg, the demo and multiplayer
latches, a device error and its rearming, and a return to 0 (the close, the free and the cancel of the link's own
run, then nothing). Demos are played through the game's own demo code (cl_demo.c, linked beside the fixture) and
read after the command buffer as the frame reads the client: a demo that starts and ends in one frame at level 0,
with `playdemo` and the remote log on and with `timedemo` and the log off, whose stuffed level and a later level
from the console open nothing (not one device call or allocation in the run); and a demo started while the link is
open with the remote log off and its own batch running, which closes the link and cancels that batch before the
demo is read. Each of 35 deliberately broken links (a level check left out, an open before the check, a start-up
level kept, the demo latch dropped, a demo's start not latched or latched only at a level or only with the remote
log on, among others) must fail its case, and the counter itself must refuse broken samples of what it counts.
tests/test_serial_debug_off.py also checks that the demo's call sits right before playback is set in the one place
it is set, and that timedemo goes through it. tests/test_serial_link_choice.py runs make with a stand-in compiler:
the default defines the link on every compile, `SERIAL_LINK=out` leaves only that define out, any other value is
refused, and a change of choice rebuilds every object and the link while the same choice rebuilds none; a direct
make takes the choice from the environment too, and the builder's own make commands, taken from builder runs with
the opposite `SERIAL_LINK` in the environment (and none), carry its choice on every make and, run on objects built
with that inherited value, build every object, the choice file and the executable with the choice the receipt
records. tests/test_aw_serial_publication.py checks that the dump without the opt-in, as a command and called
directly, sends nothing on a loopback port or a pseudo-terminal and writes nothing; that only the exact opt-in runs
it, against a guest on a loopback port; and the publication cases with it. tests/test_serial_lifecycle.py runs the
adapter over a serial.device that logs every call in order and refuses one out of order: switched on, off and on again
in play, each opening is closed whole; a device that is missing, in use by another program or refuses the parameters,
at a level or with `-awserial`, gives `Serial debug unavailable`, gives back the port and the request (the device is
closed only when it was opened), is not tried again each frame, and the game goes on; set to 0 for a frame and to a
level again once the device is free, the link opens. When the game ends with a request in flight, by `quit` or by an
error, the exit list aborts the request and waits for it, then closes the device and gives back the request and the
port; a link already closed by level 0 calls nothing at the end. These held before v0.0.78 too; the test pins them, and
each of six deliberately broken adapters must fail its case. The tests cannot prove actual
Amiga device timing or FS-UAE behaviour. Before enabling any harness, check startup without a client, reconnect
after a partial upload and lost acknowledgement, and stalled output and shutdown. Check the submitted ID against
the final game state. Compare median and p95 round trip and frame times against the same disposable AWCTL run with
500 ms and 50 ms polling. Measure memory, including the serial driver buffer.

## Linux regression runner

Use tools/aw_serial_run.py on the Linux side of an approved, isolated hardware session. The same runner can
connect to FS-UAE on loopback. `python3 tools/aw_serial_run.py --help` lists the options. The guest needs both the
serial adapter and the telemetry addition. Use a dedicated, correctly wired RS-232 null modem with a compatible
serial adapter. Keep any serial console and other owners off the port. A firmware setting, terminal driver or
adapter may change modem signals when opening a port. Verify the cable and the setup before using hardware.

One connection serves the entire test. The serial profile is 38400 baud, 8 data bits, no parity, one stop bit and
no flow control. No additional Python packages are required. The runner takes an advisory lock on the tty, checks
for pending input and restores the tty settings on exit. Choose the device explicitly. Linux device links under
/dev/serial/by-id are supported. For FS-UAE use `--port 1234` in place of `--device ...` inside the emulator
container. No port forwarding is required.

First probe the guest. This sends a handshake and a state request only.

    python3 tools/aw_serial_run.py --device /dev/ttyUSB0 --build IMAGE_ID --report probe.json

For the first disposable trial, use a trusted one-step file named probe.batch. Give every run a fresh batch ID,
including the footer.

    awbatch begin serial_probe_001 steps 1
    sleep 1
    awbatch end serial_probe_001

To explicitly submit it, provide a new private output path.

    python3 tools/aw_serial_run.py --device /dev/ttyUSB0 --build IMAGE_ID --run probe.batch --report probe-001.json

A successful sleep tests transport and completion. Gameplay regressions need assertions in the batch. The runner
accepts complete awbatch files up to 4096 bytes. It cannot run a raw editor document. Check the uploaded bytes
against the original before execution. A dedicated controller must own the connection, staging slot and guest for
the duration. `--track FILE --session ID` (with `--route`, `--save`) also writes the position samples.

The runner checks the guest's receipts before it believes them:

- The state reply must be written as the guest writes it: `KEY VALUE` lines, each ended by a line feed (LF), the
  last one `end`. Its bytes are checked before they are read as text: a carriage return, a vertical tab, a form
  feed, one of the bytes 0x1C to 0x1E or 0x85 in place of a line feed, any other control byte anywhere in it (0x00
  to 0x1F but LF, 0x7F, 0x80 to 0x9F), or a last line without its line feed is not a state reply. Each line's key
  starts at its first byte and is never `end`: a line that starts with a space (an empty key, so ` batch ...` cannot
  stand in for a second batch line), a line of one space, a key holding any other space (such as the byte 0xA0, so
  neither `\xA0batch ...` nor `batch\xA0 ...` passes as a key the runner does not read) or an `end ` line before the
  last one is not a state reply either; keys the runner does not read, empty values and Latin-1 values are allowed. Before the run that refuses the run (exit 2,
  no upload, no run request); after the run request the result is inconclusive.
- Every number must be one the guest can write: plain ASCII decimal digits, no sign, no leading zero, no digit
  separator, one space between the numbers of a line, and at most 4,294,967,295 (an unsigned long on the guest is
  32 bits). `1_000`, `+5`, `01000`, two spaces and `4294967296` are not readings. This holds for the ticks, the batch
  line's step counts, both free memory readings and the three numbers of the frame intervals, whether or not the
  position samples are tracked.
- The batch line is the executor's own: empty before the first batch (and only the empty value means none), or
  `ID STATE ENDED COUNT`, the four fields one ASCII space apart, none before or after. Two spaces, a tab, the byte
  0xA0 or a trailing space between or after the fields is not a batch line.
- Before the run: the guest's last batch must be none, or a finished batch with another ID: `ID STATE ENDED COUNT`
  with an ID of 1 to 31 of `A-Z a-z 0-9 _ - .`, a final state (completed, failed, cancelled, timed-out, hang,
  refused) and every step ended (the executor marks all of a finished batch's steps ended), with 1 to 64 steps (the
  executor refuses a batch without steps before it runs, so `old completed 0 0` is not a batch it reports). Anything
  else, a busy batch, an unknown state, a count such as `-2 1`, `01 1` or `0 0` or a line not written as above,
  refuses the run before anything is uploaded (exit 2, no upload, no run request).
- Frame intervals (`intervals ID COUNT ELAPSED MAX`, milliseconds) must be readings the guest's meter can make: at
  least one interval, an elapsed time above zero and at most the meter's limit of 4,000,000 s, a maximum no larger
  than the elapsed time and no smaller than the mean. Each reading is rounded to the millisecond once, so
  `COUNT x (2 x MAX + 1) + 1 >= 2 x ELAPSED` is the test: `2 50 25` and `2 3 1` pass, `2 50 1`, `2 0 0` and
  `2 4 1` do not. With one interval the elapsed time and the maximum are the same sample rounded the same way, so
  they must be equal: `1 7 7` passes, `1 7 6` does not. This holds in every state reply that has the line. Before
  the run it is an earlier batch's meter (its ID a batch ID): a reading the meter cannot make refuses the run before
  anything is uploaded, and a valid one is never counted for the new batch.
- The readings of one run must also agree with each other from poll to poll. The meter starts again when the run
  is accepted and then only adds intervals of zero or more, so between two readings of the run the count, the
  elapsed time and the maximum never go down, and while the count stays the same the other two do not change:
  `4 80 30` then `5 110 30`, `5 80 30` or `4 80 30` again is a run's progress; `4 80 30` then `2 100 60`,
  `5 70 30`, `5 90 25` or `4 85 30` is not. The time added is also bounded by the frames added, and that bound is
  carried across every poll of the run, never taken afresh from each rounded reading. In half milliseconds, a
  reading of `T` ms over `N` frames with a maximum of `MAX` is a true time from `2 x T - 1` to the smaller of
  `2 x T + 1` and `N x (2 x MAX + 1)` (its frames are each at most the maximum, the first reading's too). With `K`
  more frames and a maximum of `MAX` at
  the next reading, the range the earlier readings leave grows by `0` to `K x (2 x MAX + 1)` (each new interval is
  at most the maximum), its lower end by `2 x MAX - 1` when the maximum grew (the new longest interval is one of the
  new ones), and it must meet the next reading's own range; what is left is carried on. After `4 80 30`,
  `5 111 30` and `5 130 50` pass, while `5 130 30`, `6 150 30` and `5 81 50` do not. `4 80 30`, `5 111 30`,
  `6 141 30`, `7 171 30` passes, while `4 80 30`, `5 111 30`, `6 142 30`, `7 173 30` does not: three intervals of at
  most 30.5 ms cannot add 93 ms. `4 80 30`, `5 120 40`, `6 170 50`, `7 230 60` passes, while `4 80 30`, `5 119 40`,
  `6 168 50`, `7 227 60` does not: three new maxima need at least 148.5 ms where 147 came. `2 61 30`, `4 142 40`
  passes, while `2 61 30`, `4 143 40` does not: two intervals of at most 30.5 ms and two of at most 40.5 ms hold
  142 ms. A receipt that passes
  keeps the run's readings with their polls and the range left (`frame_meter`). After the run's first reading every
  state reply must carry the meter line: the meter writes it whenever it holds a frame and loses its frames only to
  the next run's start, or past its limit, after which the line does not come back. A reading that breaks any of
  this, or a reply that lost the line, is contradictory timing: the result is inconclusive (exit 2), and the receipt
  keeps the evidence under `frame_intervals_conflict`: the run's readings before it with their polls, the last of
  them, the later one with its poll (`later` null for a lost line) and, when the carried range missed it, both
  ranges. None of them is reported as the run's `frame_intervals`. An earlier batch's reading before the run is
  never compared with the run's.
- After the run request a receipt that is malformed or does not add up (a batch line not written as above, another
  batch, another step count, a final state with steps left, an impossible interval or memory reading, two interval
  readings that contradict each other, an unexpected error) makes the result inconclusive (exit 2), never passed or failed. The runner never resubmits a batch, whatever
  happened: there is exactly one run request.

- Exit 0 means a successful probe or a matching completed run. Require `result=passed` in the JSON before counting
  a regression pass. The guest must report the requested step count and terminal telemetry.
- Exit 1 means the guest reports a failed or interrupted batch with a consistent receipt.
- Exit 2 covers setup errors, a refused run and inconclusive results. Inspect the game before intervening. An
  overall timeout (default 90 seconds, controlled by --timeout) closes the link. A guest already running may
  continue. Never resubmit by hand either if an acknowledgement or report is lost: check the game first.

- Output uses a fresh mode-0600 file. Keep reports private. The build ID is operator supplied. The file hash
  covers the exact uploaded bytes. The log tail is at most 448 bytes and has a truncation indicator.
- The guest reports free Fast and Chip bytes from Exec at each state request. The lowest sample can miss a
  transient allocation. Frame intervals run from submission to the first remote frame poll after execution ends,
  measured with Sys_FloatTime. They include stalls and polling overhead. The first interval starts partway through
  a frame. Host elapsed times include transfer and polling delays. Do not use those times as renderer benchmarks.

The pseudo-terminal tests (tests/test_aw_serial_run.py, tests/test_aw_serial_run_receipts.py) exercise tty setup,
the real wire codec and batch parser, and the receipt checks above with a guest that answers each kind of bad
receipt and counts its submissions; a synthetic guest on the real wire codec also drives the runner's own main and
records every request, so a refused run shows no upload and no run request, and an inconclusive one exactly one run
request; it also sends state replies with another line break or control byte in frames with valid checksums.
Game execution, clock and
memory numbers are simulated. Compare a real guest's results with its on-screen state and log before accepting
hardware support. Check reconnects and a cable removal during a throwaway test.
