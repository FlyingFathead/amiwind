# Experimental serial debug channel

_Last updated with AmiWind v0.0.77-dev6 (28 December 2026)._

<!-- contents start -->
## Contents

- [Switching it on](#switching-it-on)
- [Off by default](#off-by-default)
- [The client: tools/aw_serial.py](#the-client-toolsaw_serialpy)
- [Receiving is not running](#receiving-is-not-running)
- [The log stream and lost lines](#the-log-stream-and-lost-lines)
- [Full log dumps, read back](#full-log-dumps-read-back)
- [Wire](#wire)
- [Live walk on the Toolkit map](#live-walk-on-the-toolkit-map)
- [Verification](#verification)
- [Linux regression runner](#linux-regression-runner)

<!-- contents end -->

EXPERIMENTAL, off by default (SERIAL-DEBUG-BRIDGE-77, SERIAL-LOG-STREAM-77). Isolated acceptance candidate for an
Amiga debug image only. Keep AWCTL for ordinary runs. There is no authentication. Commands have the power of the
debug console. For FS-UAE, use a trusted disposable emulator container with no port publishing or forwarding. Use
one controller and a fresh guest. Never expose this listener to another machine.

## Switching it on

The link is compiled in only on request: rebuild clean with EXTRA_DEFINES including `-DAW_SERIAL_DEBUG=1` (the
builder's `--engine-experiment serialdebug`). A default build has none of it.

Compiled in, it stays closed until the level `aw_serial_debug` asks for it. The default is 0. The level is not
saved in config.cfg; set it in the console or a configuration file of the debug image, or start the game with
`-awserial`, which sets level 2. A closed port is never probed: another device on it (a modem, a MIDI interface) is
left alone. At level 0 nothing of serial.device is called, not at start-up, in a frame, by a console print or by
setting the archived variables again as loading config.cfg does (checked on a simulated round in memory, not on the
file itself); only setting a level or `-awserial` opens it, at the next frame.

| Level | Access |
| --- | --- |
| 0 | Closed |
| 1 | Read state, console output and named logs |
| 2 | Also allow commands, batches and scripts (what `-awserial` sets) |
| 3 | Also capture Con_Printf messages suppressed by screen verbosity |

It opens only in normal single-player play. These close it and cancel a batch or script it started:

- an arena fight (any arena mode; a later duel mode must count as one),
- a dedicated server, a demo playing, the remote console (`aw_remote` above 0),
- level 0,
- a device error: a request that fails, a write shorter than the frame (the reply to a run request included), a read
  past its buffer. The console prints "Serial debug stopped after I/O error".

After one of these, it stays closed until it is armed again: set 0, wait one frame, then set the level. It is never
opened again by itself, also not after a device error while the level stays. Changing the level between 1 and 3
closes it, cancels a batch or script it started and opens it again at the new level. A server
with room for more than one player (-listen, -dedicated, maxplayers) or a connection to another machine's server
closes it for the rest of the run, whatever the level says afterwards; the game prints
"Serial debug off for the rest of the run: a multiplayer game". That is checked in every frame before the command
buffer runs, so commands a server stuffs into the client's buffer cannot arm it again.

Only the batch or script the link started is cancelled. The game keeps its name apart from the link and, when the
link closes, compares it with the batch the executor runs (a script by the name its parts share): a batch or script
started from the console or a command file goes on, also one that starts in the frame the link's batch ends. The
cancellation's lines are not sent over the closed link.

Keep aw_remote 0 and do not start a second serial consumer. Setting aw_remote_log 0 stops new console capture; it
does not erase buffered bytes or disable file reads. The device prints its status on an attempted open. Use a clean
connection after a mode change. Cancellation cannot undo commands. No automatic failover or retry.

Use this FS-UAE option without /wait (https://fs-uae.net/docs/3/serial-port/).

    serial_port = tcp://127.0.0.1:1234

## Off by default

Measured on the c profile 68040 engine, linked three ways with the builder's make command:

- Not compiled in (every default build): nothing. The executable and its link map are the same bytes as without
  the link.
- Compiled in: 8,168 bytes resident (code +7,996, initialised data +36, static state +136); the executable file is
  8,940 bytes larger.
- Compiled in, level 0: nothing is allocated and no device is opened. Each frame the hook reads the level and the
  multiplayer latch (a few compares and two calls); a console print makes one call that returns at a null pointer.
- Open (level 1 to 3): 26,650 bytes allocated: the link 22,438 (its 16 KiB console ring, the 4 KiB batch slot and
  the frame buffers), the serial request and port 116, and serial.device's 4,096-byte read buffer; the device's own
  unit memory is not counted. A script upload holds up to 65,537 bytes more until the script ends. At level 3 every
  console message the screen does not show is formatted for the ring.
- Frame time: not measured yet.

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
| `console` | An interactive console: game commands one per line, the stream printed as it comes; `/state`, `/history`, `/script FILE`, `/quit` locally; with `--follow FILE` it also records the stream |
| `cmd "TEXT"` | Wraps one console command in a one-step awbatch, uploads it, reads it back, then runs it |
| `put FILE`, `get`, `run TOKEN` | The step by step awbatch path: upload (prints the token), read back, run |
| `script FILE` | Uploads a whole .awdbg script (up to 65536 bytes), reads it back, then runs it through the game's script reader |
| `dump` | Held back in this build: refused before any connection, it prints that the dump is held back, exits with an error and writes no file (see below) |
| `watch --session ID --track FILE` | Samples the position four times a second into a new .jsonl file |

Examples, each command on its own connection (every invocation opens a new one; `console` keeps one):

    python3 tools/aw_serial.py --port 1234 state
    python3 tools/aw_serial.py --port 1234 cmd "dbg status"
    python3 tools/aw_serial.py --port 1234 put route.batch
    python3 tools/aw_serial.py --port 1234 get
    python3 tools/aw_serial.py --port 1234 run TOKEN
    python3 tools/aw_serial.py --port 1234 script walk.awdbg
    python3 tools/aw_serial.py --port 1234 log --follow full.log
    python3 tools/aw_serial.py --port 1234 watch --session walk01 --track walk.jsonl

Compare the bytes `get` prints with the original before `run` with the eight hex digits `put` printed. The eye
coordinates in `state` are local to the scene. The console's history lives in memory only.

`log`, `console` and `watch` take `--track FILE --session ID` (and `--build`, `--route`, `--save`, all operator
supplied) to write the position samples while they run. Every output file is new (created exclusively, mode 0600):
an existing file is never overwritten.

A command is one printable ASCII line of 1 to 255 characters without `;`, `|` or `>>`. Acceptance only confirms
submission: check state and the stream for completion. A missing reply may mean the command ran: never replay
automatically after a lost reply. A disconnect can lose an acknowledgement after submission: reconnect and read the
state. After a guest restart, discard old tokens and pending traffic. Check reconnection under FS-UAE before relying
on it.

## Receiving is not running

Uploading and running are separate requests. A batch (`put`, at most 4096 bytes, a complete awbatch with a unique
name, matching step count and footer) or a script (`script`, at most 65536 non-NUL bytes) is first staged in RAM
and read back byte for byte; it runs only on the explicit run request with its token, once. Example batch:

    awbatch begin check_01 steps 1
    dbg status
    awbatch end check_01

Put and get never execute the staged bytes. Run consumes the slot on an attempt to parse it. A new upload replaces
the previous slot. The transfer code writes nothing to disk. A script goes through the normal script preflight,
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
- The line endings received must add up to the guest's own count, or it stops with "log line sequence mismatch".
- An overrun before attaching is reported as INCOMPLETE with the discarded count.

Capture before reproducing a fault. The live stream never writes to the game disk. Use a closed disk log to
recover missing bytes.

## Full log dumps, read back

Held back in this build: the client's `dump` command is refused before it opens the port or the device, whatever
follows it. It prints that the log dump is held back, exits with an error and writes no file. The module's
`save_dump` and its command dispatch refuse it the same way when called directly: before any request, file or
folder. The link's low-level reader (`Link.dump`, which reads one named log into a buffer its caller gives) is
unchanged; nothing in the client calls it. Use `log` for a snapshot or `log --follow FILE` to keep the console
stream (see above); neither fetches a whole existing file.

The hold is the client's, not the guest's. A serial-debug build at any open level, the read-only level 1 included,
still serves these predefined logs over the file requests (F, J and K below) to whatever client is on the link,
never a path a peer names. Holding the dump back in this client does not stop another client from reading them;
close the link (level 0) to refuse the reads:

| NAME | Guest file |
| --- | --- |
| `qconsole` | qconsole.log in the game folder (-condebug) |
| `profile` | walk-profile.csv |
| `log:NAME` | logs/NAME.log (`dbg logtofile NAME`) |
| `combat:NAME`, `frames:NAME` | logs/NAME/combat.csv, logs/NAME/frames.csv |
| `walk:NAME` | logs/writemap/NAME.csv (`dbg writemap on NAME`) |

NAME is 1 to 26 letters, digits, `-` or `_`. A log its writer still has open (`dbg logtofile`, `dbg writemap`) is
refused. The guest sends the file in 512-byte pieces up to its size when opened, and the CRC32 of what it sent.

For a full record, start the game with `-condebug`, or run `dbg logtofile walk01` and `dbg writemap on walk01`,
before testing, and stop each when done (`dbg logtofile off`, `dbg writemap off`): the logs stay in the game
folder under the names in the table.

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
tests.test_serial_debug_off` in a Linux checkout of the repository. They use socket pairs, a pseudo-terminal, the
real wire codec, batch parser, script reader and executor, and mocked device completion; tests/test_aw_serial_cancel.py
runs the adapter itself on simulated frames with a scripted serial.device (a reply write made short or failed after
a run request, then level 0 or an arena fight, and runs started from the console) and counts every call of the device:
none at level 0 through start-up, 400 frames, console prints and a simulated archive round (the archived variables'
text built in memory and their values set again; no config file is written or read), one open for a level or
`-awserial`; each of six deliberately broken adapters must fail that check. In this build
tests/test_aw_serial_publication.py checks that the held-back dump, as a command and called directly, sends nothing
on a loopback port or a pseudo-terminal and writes nothing. The dump's publication cases are not in this build: they
live on the branch v0.0.77-serialr3 with the dump code. The tests cannot prove actual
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
- Known limitation in this snapshot: the runner checks each frame-interval reading on its own, not against the reading
  before it for the same run. A reading that goes backwards between two polls (fewer intervals, a shorter elapsed time
  or a smaller maximum), one that grows by more than its added intervals can account for, one that changes while the
  count stays the same, or a meter that is missing from one reply and back in the next can still end a run as passed.
  Until that is fixed, a passed result from the runner is no evidence of frame time, performance or a finished run.
- After the run request a receipt that is malformed or does not add up (a batch line not written as above, another
  batch, another step count, a final state with steps left, an impossible interval or memory reading, an unexpected
  error) makes the result inconclusive (exit 2), never passed or failed. The runner never resubmits a batch, whatever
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
