# AmiWind v0.0.78-dev1 (in development)

_Last updated with AmiWind v0.0.78-dev1 (30 December 2026)._

Development snapshot, 30 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.77: And The Seventh Brings Return](RELEASE-v0.0.77.md).

The first development snapshot of v0.0.78, "Vivec Arena Is Open". It brings a first test of a two-player Vivec Arena duel over a
null-modem serial cable, built into the game and off until the player asks for it, with taunts on T, no pause while the
inventory, stats or magic windows are open, and the Always use best attack setting left out of the duel. The inventory
gets sort buttons and can mark stolen items, Always use best attack is off by default again, a drop says what was done
and plays no use sound, Exit game is the last row of the title menu, a body can be searched for as long as it lies there,
the journal's topic pages list topics from earlier entries too, and TCP/IP starts only when it is asked for. The duel is
experimental and not yet played on two real Amigas.

- **The Vivec Arena cable duel (experimental, off by default):** `aw_pit host` on one machine and `aw_pit join` on the
  other, the cable warning first; taunts on T; the inventory, stats and magic windows open without pausing the fight;
  the journal, the map, Wait, Rest, New, Save and Load are refused with a box; Always use best attack is left out of the
  duel.
- **The inventory:** sort buttons, and stolen items marked (Options, Additional AmiWind settings, Quality of Life).
- **Combat:** Always use best attack is off by default again, so a swing follows the direction of movement.
- **Dropping items:** a drop says what was dropped and plays no use sound; potions and ingredients drop silently.
- **The title menu:** Exit game is the last row, Extras above it.
- **Bodies:** a body is searched as long as its actor is dead, not only while a fight remembers it.
- **The journal:** a topic page lists the topics of earlier entries too, and the stats window shows a custom class name.
- **Networking:** TCP/IP starts only on request, a failed network start or server lookup no longer ends the game, and
  quitting closes every connection.
- **The serial debug link (experimental, off by default):** a script can be staged on the Amiga and read back without
  being run, and an approved macro can be copied off it; a local two-way terminal on the PC (Telnet or Raw on the same
  computer) types game commands and shows the console as it comes; how often the game serves the link each frame is a
  console setting, `aw_serial_poll 0` to `4` (2 by default, 1 is the earlier timing), changeable while connected.
  `dbg help` now lists the link's two settings as `dbg serial` and `dbg serial poll`, and the cable duel as
  `dbg duel host` / `dbg duel join` (the same as `aw_pit host` / `aw_pit join`), on the
  [console commands page](../../AMIWIND_CONSOLE_COMMANDS.md) too.
- **The Toolkit's Serial page (experimental):** a Serial tab beside the Build Monitor shows the serial debug link of an
  emulated Amiga or of one on a Linux serial adapter, with the live console, the session's transcript and timeline and
  recent logs; it opens read-only, and one paired tab can type commands.

Its emulator presets, `AmiWind-v0.0.78-dev1-FS-UAE.fs-uae` and `AmiWind-v0.0.78-dev1-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.77

Checked by the native and Python tests and not yet seen in play. Nothing in this snapshot is called fixed or working
until it has been seen in play.

### The Vivec Arena cable duel (experimental)

A first test of the two-player duel of [the roadmap](../../ROADMAP.md), described in
[the experimental flags](../../EXPERIMENTAL_FLAGS.md) and [combat](../../COMBAT.md).

- **Off until asked for.** It is part of every game and does nothing until the player types `aw_pit host` on one machine
  and `aw_pit join` on the other, in an ordinary local single-player game with the serial debug link, remote control and
  the recorder off. The serial cable warning comes first, with Cancel selected; only Cable connected changes the scene,
  takes the duel's memory and opens the serial port. While it waits for the other machine, and after the fight, Esc
  leaves the duel; during the fight Esc opens the menu (below). Like the serial debug link, it needs AmigaOS
  to be able to open `serial.device` ([the serial link](../../EXPERIMENTAL-SERIAL.md)).
- **The warning box.** The key that closes a warning which has run out is used up there and goes to nothing else: not to
  a script's question box behind it and not to the game.
- **Taunts on T.** In an Arena fight T does nothing but taunt: a line from the player's own race and sex Attack voices,
  from the game's voice table, played with its subtitle, at most once every three seconds. In the cable duel the taunt
  travels as a short cue, and the other machine plays its own copy of the line. The subtitle stays visible in the
  full-screen view.
- **No pause.** In the duel the inventory, the equipment, the stats and the magic windows open while the fight goes on:
  they pause nothing, and the controls held when a window opens are let go. Esc opens the menu, which says that the duel
  continues; Options stay, Leave Arena asks first with Cancel selected.
- **What is refused.** Wait and Rest are refused in the Arena. In the duel the journal is refused with the game's own
  box, "Journal is disabled in the Vivec Arena mode.", and the map, Wait (from a bed, its own key or the console),
  Rest, New, Save and Load the same way; the quick save and
  quick load keys and the console's load and save commands do nothing to the campaign while the duel runs.
- **Always use best attack is left out of the duel.** Both players swing by their movement at the moment of the attack,
  and a small stick drift no longer counts as a direction. In the Preferences the row is greyed while the duel runs, with
  "Can't be enabled in Vivec Arena mode" under it; the saved setting is kept and applies again after the duel. The debug
  Arena keeps its own options.
- **A quick attack tap counts.** When the other player presses and releases attack between two steps of the host's
  game, the host still swings once for it, on the next step; an older press is never replayed, and one that waits when
  the link is lost or the duel pauses is dropped.
- **A PC test guest.** `tools/pit_client.py` plays the other side of the cable from a PC, offline from a recording or
  live on a serial port, and logs the taunt cues.
- **Not yet checked.** The duel's two ends are tested against each other only in native test fixtures, with stand-ins
  for the rest of the game, not as two complete game sessions. The duel is not yet played on two real Amigas or over a
  real cable, and its memory and frame time are not measured yet.

### The inventory

- **Sort buttons.** Buttons at the top of the item list sort it.
- **Stolen items.** A stolen item can be marked in the list and in its tip. The mark is switched in Options, Additional
  AmiWind settings, Quality of Life, Mark stolen items; switched off, the mark goes at once.

### Combat

Always use best attack is off by default again, as in the original: a swing follows the direction of movement (slash,
chop or thrust). A setting saved with an earlier version is set to off once; the row in the Preferences and
`dbg combat bestattack` still switch it on.

### Dropping items

A drop from the inventory says what was dropped and plays no use sound for any item; potions and ingredients drop
silently, and the sound table gives the inventory's drop the put-down sound only.

### The title menu

Exit game is the last row of the title menu, with Extras above it.

### Bodies

A body is searched as long as its actor is dead, not only while a fight slot remembers it, so a body that was searched
once can be opened again.

### The journal and the stats window

- **Topic pages.** A topic page lists the topics of earlier journal entries too, not only of the newest ones.
- **A custom class.** The stats window shows the name of a custom class instead of a dash.

### Networking

TCP/IP starts only when a network game asks for it, a failure to start the network or to look up a server no longer
ends the game, and quitting closes every connection. A connection lost during a network game still ends it with an
error, as before. The server list follows a port change, and a lookup that fails sends nothing
([networking](../../NETWORKING.md)).

### The serial debug link (experimental)

A script can be staged in the Amiga's memory and read back without being run, and a macro the player approved when the
game started can be copied off it (`tools/aw_serial.py script-put` and `script-get`,
[the serial link](../../EXPERIMENTAL-SERIAL.md)).

A local two-way terminal: `tools/aw_serial.py --port 1234 bridge --follow play.log --version-report` (or `--device` for
a Linux serial adapter) admits one Telnet or Raw terminal on the same computer, at `127.0.0.1` port 2323, after a
single-use code printed in the host window. Game commands are typed one per line. `/link` repeats the link report,
`/history` lists the commands typed and `/quit` closes the PC session; `/state` asks the game for a fresh state and
`/version` sends it `dbg ver`; one script named when the bridge starts can be run. The console stream is
shown as it comes and, with `--follow`, kept in new files: the raw stream, its line index and a readable session with
the PC's local time and UTC, the link's settings (38400 baud, 8N1), how long the link took to answer, and when and why
the session ended. A fourth file, the timeline, gives every step the PC's UTC time to the microsecond and the
milliseconds since the link opened: each command typed, each request sent and answered with its round trip, when the
game accepted the command and when its output arrived, so a slow or stuck step shows where it is. Only local addresses
are accepted, commands are never retried, and the game still speaks the same checked serial protocol.
Tried live in the emulator with the earlier release's game image (same protocol, and the earlier one-step-per-frame
timing): each request was answered in about 75 to 110 ms, a typed command was accepted after about 0.4 s and its output
arrived about 0.6 s after it was typed. Not yet tried over a real cable ([the serial link](../../EXPERIMENTAL-SERIAL.md)).

**How often the game serves the link.** The game used to finish one serial step per frame, and a typed command needs
four exchanges before it is accepted, so most of that 0.4 s was frames spent waiting. The new console setting
`aw_serial_poll` sets how many finished steps one frame takes:

| Console setting | When the game serves the link | Finished steps per frame, at most |
| --- | --- | ---: |
| `aw_serial_poll 0` | Every other frame | 1 |
| `aw_serial_poll 1` | Every frame (the earlier timing) | 1 |
| `aw_serial_poll 2` | Every frame (the default) | 3 |
| `aw_serial_poll 3` | Every frame | 6 |
| `aw_serial_poll 4` | Every frame | 12 |

`aw_serial_poll` alone shows the setting; it can be changed before the link opens or while it is connected, without
reconnecting, and the game prints the mode in use when the link opens and when it changes. Mode 1 is the fallback if a
faster mode causes trouble. The port stays closed until the player opens it (`aw_serial_debug`); the setting changes
only how often an open link is served, and the input read per frame stays capped. In the native tests with a simulated
device, a short command was accepted after 4 frames in modes 2 to 4, 12 frames in mode 1 and 24 in mode 0, with its
readback check kept and the command run once. Live times with the new modes are not measured yet; over a real cable at
38400 baud the bytes themselves take a large share of each command
([the serial link](../../EXPERIMENTAL-SERIAL.md#switching-it-on)). The Vivec Arena duel has its
own link and is not changed by this setting.

**The Toolkit's Serial page.** The AmiWind Toolkit has a Serial tab beside the Build Monitor, for watching the serial
debug link of an emulated Amiga (the emulator's TCP serial port on the same computer) or of one on a Linux serial
adapter. It shows the live console, the session's transcript and timeline, and the recent logs and their files, through
the same terminal and logs as the bridge above. The page opens read-only, sends nothing over the link when it loads, and
one paired tab at a time can type commands. A Toolkit started with `--serial-logs DIR` and `--serial-port PORT` (or
`--serial-device TTY`) serves it; beside a Toolkit that is already running, `tools/toolkit_serial.py --logs DIR --port
1234` starts the page's helper on `127.0.0.1` port 2381, on the same computer as the browser. Whole scripts are sent and
read back with `tools/aw_serial.py` as before; the page gives no general file access. Tried with a simulated game over
an emulator-style TCP port and a Linux pseudo-terminal; not yet with a running emulator or a real Amiga
([the Toolkit](../../AMIWIND_TOOLKIT.md), [the serial link](../../EXPERIMENTAL-SERIAL.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.77](RELEASE-v0.0.77.md#in-game-checklist-for-this-release) stands. Also:

- **Melee swings.** Ready a melee weapon and attack while moving forward, sideways and back: the swing follows the
  direction (thrust, slash, chop), in first and third person.
- **The inventory.** Sort the list with its buttons; take an owned item, open the inventory and watch it marked; switch
  Mark stolen items off and watch the mark go.
- **A drop.** Drop a weapon, a potion and an ingredient and listen: no use sound.
- **The title menu.** Exit game is the last row, Extras above it.
- **A body.** Search a body, close it and search it again.
- **The cable duel, on two machines.** `aw_pit host` and `aw_pit join`; watch the warning, then fight. Press T; open the
  inventory (I), the stats and the magic windows and watch the fight go on; press J and M and watch the box; press F9
  and watch that nothing loads; press Esc and watch the menu; open the Preferences and watch the greyed Always use best
  attack row.
- **The local terminal (emulator).** Give the emulator a serial socket (`serial_port = tcp://127.0.0.1:1234`) and the
  Amiga a `DEVS:serial.device` (from Workbench), start a single-player game, enter `aw_serial_debug 2` at its console
  and wait for the link to be ready. Run the bridge on the PC, connect with `telnet 127.0.0.1 2323`, enter the code,
  type `dbg status` and watch a fresh reply arrive before `/quit`. Closing the PC side does not close the Amiga's
  port: enter `aw_serial_debug 0` there.
- **The serial poll setting.** With the terminal connected, enter `aw_serial_poll` and read the mode (2); type
  `dbg status` in modes 1, 2 and 3 in the same place and compare the timeline's acceptance and output times; watch that
  each command runs once and the frame rate holds.
- **The Toolkit's Serial page.** With the emulator's serial port on TCP, open the Serial tab: it starts read-only and
  shows the console; pair one tab, send `dbg status`, see it accepted and its output, then disconnect and open the
  session's files.

## Known in this build

The Known list of [v0.0.77](RELEASE-v0.0.77.md#known-in-this-build) stands, except for the changes of this snapshot to
test. Also open:

- The cable duel is a first test: not yet played on two real Amigas or over a real cable; its memory, frame time and
  input delay are not measured.
- The serial debug link's new poll modes are timed only in native tests; their live times in the emulator and over a
  real cable are not measured yet, and short commands still send more bytes than they need
  ([SERIAL-CONSOLE-ROUNDTRIP-SLOW-78](../../bugs/SERIAL-CONSOLE-ROUNDTRIP-SLOW-78.md)).
- `dbg ver` shows no build line yet: the image does not record its commit and date
  ([DBG-VER-BUILD-LINE-NEVER-WRITTEN-78](../../bugs/DBG-VER-BUILD-LINE-NEVER-WRITTEN-78.md)).
- The game's converted world still stores much of its data twice; v0.0.79, "Slim Fit", is about that, and nothing of it
  is in this snapshot. The growth of the outdoor world's sector stores in v0.0.76 is still unexplained
  ([CHIM-SECTOR-STORES-GROWTH-016GIB-76](../../bugs/CHIM-SECTOR-STORES-GROWTH-016GIB-76.md)).
- The creature and character models are not repaired yet: they still ship as an exception to the model shape check,
  as in v0.0.77 ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The changes of this snapshot are not seen in play yet.
