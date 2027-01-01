# Networking notes: the two-Amiga arena and future transports

_Last updated with AmiWind v0.0.79-dev1 (31 December 2026)._

<!-- contents start -->
## Contents

- [What the engine already has](#what-the-engine-already-has)
- [The arena duel](#the-arena-duel)
  - [The cable duel in v0.0.78-dev1](#the-cable-duel-in-v0078-dev1)
  - [Starting an Arena trial on both machines](#starting-an-arena-trial-on-both-machines)
  - [Dedicated Vivec Arena matches](#dedicated-vivec-arena-matches)
- [One socket interface for TCP/IP](#one-socket-interface-for-tcpip)
  - [A proposed startup check](#a-proposed-startup-check)
  - [Before relying on a stack](#before-relying-on-a-stack)
- [TCP/IP stacks to evaluate](#tcpip-stacks-to-evaluate)
- [What would be measured before choosing](#what-would-be-measured-before-choosing)
- [The test channel](#the-test-channel)
- [Licensing](#licensing)

<!-- contents end -->

A first two-player Vivec Arena duel over a null-modem serial cable is in v0.0.78-dev1 as an experimental test, off
until a player starts it ([below](#the-cable-duel-in-v0078-dev1)). Multiplayer over TCP/IP is planned. Normal
single-player play needs no network stack and no serial driver. The following connection options and acceptance tests
describe the proposed work.

**Repaired in the source, not yet run on a stack.** Since v0.0.78 the engine opens nothing of the network at start-up:
no `bsdsocket.library`, no name lookup and no socket through boot, a map load and the game's own local connection. The
UDP driver starts on the first request for the network: `connect` to another machine, `listen 1` (or `maxplayers`
above 1), a server search (`slist`), `test` or `test2`, and `-listen` or a dedicated server at start-up. Nothing in it
ends the game any more: no stack, a machine name the stack gives no address, a socket it will not open and a port
already in use are each a console line, and the same request can be made again later, for example once an emulator's
socket emulation is switched on. At quit every open connection is closed before the drivers and the library go. A
host-side test (`tests/test_net_start.py`) runs the real network code over a stand-in `bsdsocket.library` that counts
every call. The new start-up has not yet been run against an emulator's `bsdsocket.library` or a real stack, and
TCP/IP multiplayer itself is not implemented. See [NET-UDP-INIT-CRASH-32](bugs/NET-UDP-INIT-CRASH-32.md).

## What the engine already has

The engine still carries the network code it inherited from Quake and its Amiga port, AmiQuake:

- Quake's datagram layer (`net_dgrm.c`): reliable messages are acknowledged and resent, unreliable ones are sequenced.
- The loopback driver (`net_loop.c`), the driver list (`net_bsd.c`) and UDP over `bsdsocket.library`
  (`net_amigaudp.c`).
- Quake's serial driver is not kept: only its header (`net_ser.h`) is in the source and the build does not compile a
  serial driver. The cable duel of v0.0.78-dev1 has its own serial path instead
  ([below](#the-cable-duel-in-v0078-dev1)): the duel's messages go straight over `serial.device`, with no network
  stack.

The existing reliable and unreliable layer is audited and reused before anything new is designed.

## The arena duel

The plan for two Amigas fighting each other in Vivec's Arena is in the roadmap section
[From Quake Arena to Vivec Arena: two-Amiga 1v1 duels](ROADMAP.md#from-quake-arena-to-vivec-arena-two-amiga-1v1-duels).
It lists the link options: a null-modem serial cable, TCP/IP over a network (for example a PCMCIA card on an A1200),
TCP/IP over the same serial cable (SLIP or PPP), or a raw serial path for the lowest latency.

The shape of the protocol to keep, whichever link is chosen:

- The game's own compact binary messages: fixed-width fields, one stated byte order, little parsing on the 68k.
- The protocol kept apart from the backend. `bsdsocket.library` is the proposed network backend and the design is not tied to one
  stack. A direct null-modem cable can carry the same duel messages without a network stack.
- Fast-changing state (positions, view angles) is sent often and may be dropped. The events that matter (match start
  and end, a hit that kills) are sent reliably.
- The other player's movement is smoothed between updates.
- One machine decides each roll and sends the result. For a direct duel the player choosing **Host Duel** runs
  the match on their Amiga. For a dedicated match a third machine runs the same rules and both Amigas are clients.

Measure traffic in both directions, including framing and retries. The open questions are latency, loss, CPU time
per message and how closely each player's view tracks the match.

The order of work:

1. NET-UDP-INIT-CRASH-32 repaired (in the source since v0.0.78: nothing at start-up, no failure that ends the game, a
   shutdown that closes every connection), run against an emulator's `bsdsocket.library` and a real stack, and the
   kept network code audited.
2. Two AmiWind instances exchange one packet through the existing code, with no game involved.
3. Reliable messages through the datagram layer.
4. Two players kept in step.
5. Only then the arena's combat.

### The cable duel in v0.0.78-dev1

**Experimental. Since v0.0.78-dev3 two complete games have fought it to its end, on two emulated Amigas with their
serial ports joined: the win, the loss and the return to the campaign. Not yet played on two real Amigas or over a real
cable, and its memory and timing are not measured.**

- **Starting it.** Join two Amigas with a null-modem cable, both with the same version of AmiWind and the same game
  data, each with a game in progress. Since v0.0.79 the duel is in the menu: **Extras > Vivec Arena**, then **Host duel**
  on one and **Join duel** on the other, and the same button on the Duel page that opens. The console's `aw_pit host` and
  `aw_pit join` do the same without the page. Each first shows a
  warning about the cable, with Cancel selected; **Cable connected** opens `serial.device` unit 0. Nothing of the link
  opens before that. When the port cannot be opened, the game says so and stays as it was.
- **The serial speed.** 38400 baud at first, or 19200, chosen on **Extras > Vivec Arena > Setup** and saved as
  `aw_arena_baud`; 8 data bits, no parity, 1 stop bit. Both players must select the same speed: the two games cannot find
  it out from each other. A duel takes the speed when Cable connected is chosen and keeps it to its end. While a game
  waits for the other one, and after the link is lost, it shows its own speed, so the two can be compared. 9600 can only
  be typed in the console and is for debugging: the host's messages do not fit into the time between two steps at that
  speed. Only 38400 has been fought to the end, on two emulated Amigas; an emulated line may not show what a wrong or a
  slow speed does on a real one.
- **The serial driver.** AmigaOS must be able to open `serial.device`. AmiWind does not include it. Put it in `DEVS:`
  from your own AmigaOS 3.x installation, as described in [the serial debug link](EXPERIMENTAL-SERIAL.md).
- **The fight.** Both fighters use the fixed duel loadout. The inventory, equipment, stats and magic windows pause
  nothing: the fight goes on while they are open, and controls held when a window opens are let go. T throws a
  taunt from the voice lines of your own race and sex, shown in the subtitle box. New in v0.0.78-dev4: you can taunt once
  every 5 seconds, and the console variable `aw_arena_taunt_seconds` sets the wait on your own machine, 5 to 60. A taunt is
  sent once: when the line loses it, the other player does not hear it. Both screens show and sound the fight
  since v0.0.78-dev3: swings, hits, the health bars and the fall. Always use best attack is left out of the duel and
  shown greyed in the Preferences; the solo debug Arena keeps its options.
- **What the duel refuses.** The journal, the map, Wait, Rest, New, Save and Load are each refused with the game's
  own box, for example "Journal is disabled in the Vivec Arena mode." The quick save and quick load keys and the
  console's load and save commands do nothing to the campaign. The Esc menu says the duel goes on; Leave Arena asks
  first, with Cancel selected. A game without the duel pauses as before.
- **When the link is lost.** A game that hears nothing from the other one says "Waiting for cable". During the fight each
  machine keeps its own time: 2 seconds without a valid message from the other end the duel there, with "Lost peer" and
  "Esc to return", and neither player has won or lost. The two need not end in the same moment. A result that was already
  decided stays as it was. The duel does not go on when the link comes back. Esc takes each player back to their own
  campaign, as it was before the duel. Before a fight has started, the wait for the other machine is 30 seconds.
- **The cable itself.** Plug it in and pull it out only while both Amigas are switched off.
- **Not yet in it.** No inventory or spell effects are kept in step between the two machines, and the duel uses only
  the cable. The duel starts only with the serial debug link already off and its port closed, so the two never share
  the line.

### Starting an Arena trial on both machines

For a trial of the duel between two machines, build the Arena Pit on both and start the same way on both.

- The plain `--miniwind-vivec-arena-pit` preset starts at the quick character screen (it gives the image
  `--skip-census`, as every MiniWind build without a character of its own does), so a machine can stop in character
  creation instead of standing in the Pit.
- For a ready-made character, add `--no-skip-census` (the Hors character) or a character of your own, for example
  `--quick-character Nord,Barbarian,Arena` (race, class and an optional name, all of them in your game files).
- Before measuring any link delay, check on both machines that the map resolved (`vai000`, the only cell
  `Vivec, Arena Pit`) and that the character start completed. A start that did not happen is not a network timeout.
- The [serial debug link](EXPERIMENTAL-SERIAL.md) stays closed during a duel between two machines, so it does
  not share the line with it. A practice fight against the computer keeps it open.

### Dedicated Vivec Arena matches

**Proposal for the second stage.** First get the two-Amiga direct duel working. Then let two Amigas join one
headless match server over a LAN. A Linux machine such as a Raspberry Pi is a candidate. Its performance still
needs measuring. Each player runs their own copy of AmiWind and renders the fight locally.

**Keep the debug arena as the framework.** The existing [Arena Pit](COMBAT.md) in
[`aw_arena.c`](../engine/aga/src/aw_arena.c) already sets up fighters, runs a local fight and shows a result.
Keep `dbgmode arenapit` available for solo practice and regression checks. Share the round logic and
[`aw_combat.c`](../engine/aga/src/aw_combat.c) rules across solo, direct and dedicated play. Separate simulation
from drawing, local input and the debugger's world capture and restore. For multiplayer require the Vivec pit
(`vai000`) on both ends. Refuse a missing or incompatible map before the round starts, even though the debug
room can fall back to another scene.

**Joining a match.** Both players use **Extras → Vivec Arena → Join Duel**, select the same server and mark
themselves ready. The four Arena commands stay the same. `connect` joins the selected match, `host` opens a
direct duel, `disconnect` leaves and `combatlog` reads the local history. The dedicated process runs separately.
With network cards both clients can connect directly. A serial-only Amiga could instead use a local serial-to-network
bridge that forwards duel messages. Keep debug access off in every duel between two players and in network, dedicated and demo
sessions, and keep file transfers and campaign saves outside the match.

**Running a round.** The server accepts two compatible fighters. It checks the game version, arena data, rules
and agreed loadouts before starting. Clients send numbered movement, aim and action inputs. The server handles
movement, collision, combat rolls, damage and the winner. It needs the matching collision and rules data, but
can run without graphics or audio. Send current positions frequently and number the confirmed combat events
within each round so that retransmission cannot count a hit twice. Both combat logs use those same events.

**First acceptance run.** On a private LAN, run one server and two clients. Check a rejected map mismatch and
a refused third fighter. Play a round with a block, a hit and a finishing blow. Compare both logs and final health
with the server's record. Repeat with delayed and duplicate messages. Disconnect one client mid-round, then try
losing the server. Both players must be able to return to the menu with no invented winner or campaign changes.
Repeat on two physical Amigas and record round-trip times, frame times, traffic and server load.

The inherited `-dedicated` switch in [`host.c`](../engine/aga/src/host.c) selects a Quake server mode. A working
AmiWind Arena server still needs implementation and testing. A dedicated server opens the network at start-up, as it
is asked to; a port already in use leaves it running without accepting players, and `listen 1` tries again. Before the
network trial, run the repaired start-up of [NET-UDP-INIT-CRASH-32](bugs/NET-UDP-INIT-CRASH-32.md) on an emulator's
library and a real stack, and verify that a machine without networking can still play locally.

## One socket interface for TCP/IP

The proposed expansion for Vivec Arena is to use the Amiga `bsdsocket.library` API across all IP
connections. One 68k executable should be able to use either an emulator's implementation or a compatible
stack on an Amiga. The menu label is **TCP/IP** because the underlying connection could be Ethernet,
Wi-Fi or even PPP over a serial link. **Null Modem** means a direct cable with a separate game protocol.

| Path | Who handles TCP/IP? | What to configure |
| --- | --- | --- |
| Emulated `bsdsocket.library` | The emulator passes the Amiga application's socket calls to the host stack. | Enable socket emulation. No separate Amiga stack or downloaded library file is needed. |
| Emulated network card | A stack such as Roadshow or MiamiDX runs inside AmigaOS. | Disable socket emulation for this test. Select a virtual card such as the A2065 with its guest driver, or a SANA-II interface such as `uaenet.device`. Configure the guest stack and IP address. |
| Physical Amiga | The installed Amiga stack provides the library. | Use a supported card and driver, or a PPP link. Check the interface before starting the game. |

Choose one provider per test. Record the exact emulator build, host OS, stack, driver and address. These
are configuration references for 68k guests. No entry certifies a working duel.

| Emulator | Host sockets | Guest stack |
| --- | --- | --- |
| FS-UAE 3 | [`bsdsocket_library = 1`](https://fs-uae.net/docs/3/options/bsdsocket_library/) | [`network_card = a2065`](https://fs-uae.net/docs/3/options/network_card/) |
| WinUAE | [Socket emulation](https://github.com/tonioni/WinUAE/blob/master/cfgfile.cpp) (`bsdsocket_emu`) | A2065. The [Unix port](https://github.com/tonioni/WinUAE/blob/master/README_unix.md) also describes `uaenet.device` and host backends. |
| Amiberry | [Expansions → bsdsocket.library](https://github.com/BlitterStudio/amiberry/wiki/GUI-Expansions#bsdsocketlibrary) | [Expansions → uaenet.device](https://github.com/BlitterStudio/amiberry/wiki/GUI-Expansions#uaenetdevice) where available. Check the settings exposed by the particular firmware. |

The [THEA1200 cable trial](THEA1200_STUDY.md#usb-serial-on-thea1200) explains which program owns
`serial.device`. With PPP the stack owns it. With a raw cable the future duel driver owns it. Never run
PPP, the serial debugger and a direct duel on the same port at once.

### A proposed startup check

Show what the build includes without probing the serial port or opening a listener. For example, a
serial-enabled build could report **Serial debug off**. A minimal build could say **Serial debug omitted**.
Show **TCP/IP unchecked** until a user requests it, or **UDP disabled** with `-noudp`. Never infer a
connected cable, a working network or a reachable opponent from a compiled option or an open library.

On request, try the selected transport and report the first failed step. Release the device or socket
on failure. Keep solo play available and let the user retry. Since v0.0.78 the inherited UDP start-up works
this way, with console lines (described below); the status line itself is not implemented.

### Before relying on a stack

The inherited [Amiga UDP driver](../engine/aga/src/net_amigaudp.c) opens the library at the first request
for the network and uses nonblocking datagrams. Each failure is one console line, and solo play goes on:

| What fails | The line |
| --- | --- |
| No `bsdsocket.library` | `OpenLibrary("bsdsocket.library") failed, no networking available` |
| The stack gives the machine no name, or no IPv4 address for it | `UDP disabled: ...`, naming the step |
| The control socket cannot be opened, or its address read | `UDP disabled: ...`, naming the step; the library is closed again |
| The listening port is in use | `UDP: cannot listen on port 26000 (in use?); listen 1 tries again` and `Not accepting players over the network; listen 1 tries again`; connecting out still works |
| `-noudp` | `UDP disabled with -noudp`; the library is never opened |

`-nolan` leaves the whole LAN layer out, UDP included. `listen` with no value shows what was asked and, when the port
could not be had, that no players are accepted. These lines come from the host-side test; an installed but poorly
configured stack can still behave in ways it does not model ([NET-UDP-INIT-CRASH-32](bugs/NET-UDP-INIT-CRASH-32.md)).
First verify on each provider that these failures disable only TCP/IP and leave solo play and any independent cable
path available.

1. Start with two isolated emulator instances on a private network. Use explicit peer addresses and distinct
   ports. Each container's `127.0.0.1` reaches itself. Verify that the guest can receive traffic as well as
   send it. A NAT setup that allows browsing may still prevent a peer from joining.
2. On each provider, exchange numbered UDP datagrams both ways while both instances keep drawing frames.
   Count gaps, duplicates and reordering. Check nonblocking reads with no data, rebind after a clean close
   and recover from a missing peer. Swap host and joiner.
3. Separately try nonblocking TCP connect, accept, partial reads and writes, timeout, disconnect and
   reconnect. Check that neither end stalls. TCP is useful for an ordered debug stream. The first candidate
   for movement is UDP. The menu label does not require a TCP stream for every message.
4. Repeat with mixed providers and a physical Amiga. Record round-trip times, worst frame time, packet
   loss and memory use against the same scene offline. Verify the Pit start on both machines before
   measuring gameplay.

Older [Amiberry](https://github.com/BlitterStudio/amiberry/issues/1359) and
[FS-UAE](https://github.com/FrodeSolheim/fs-uae/issues/327) reports are reasons to test the installed
versions. A successful library open alone says little about a game exchanging data in both directions.

## TCP/IP stacks to evaluate

Several Amiga TCP/IP stacks are in active development. The table lists them as each project describes itself on its
own page (read on 11 December 2026). **As each project describes itself; not yet measured by AmiWind.** Nothing is
chosen yet; the order of the trial is below the table.

| Stack | Licence | CPU and OS | Provides | Its own stated status |
| --- | --- | --- | --- | --- |
| [AmiNetXDuo](https://github.com/tinic/AmiNetXDuo) | MIT, with file-scoped exceptions for bundled third-party parts | any 68000 or better; AmigaOS 2.04 or newer | `bsdsocket.library` on ThreadX NetX Duo; IPv4 and IPv6, DHCP, DNS, TCP and UDP; four stack profiles (the smallest, Micro, uses about 243 KB of RAM); SANA-II drivers; the page reports 142 of 142 on the `bsdsocktest` suite | no overall status label; its Wi-Fi driver for the Raspberry Pi is called experimental |
| [Riptide](https://github.com/farsonic/riptide) | GPL-2.0-only | 68020 or better; AmigaOS 3.x | `bsdsocket.library` 4, `miami.library` and `usergroup.library` with the same library layouts as MiamiDx; Roadshow extensions; TCP with CUBIC, NewReno, SACK and ECN; SANA-II devices; IPv6 | calls itself a hobby project; real-hardware SANA-II receive is listed as still to verify |
| [AmiTCP_NG](https://github.com/MW0MWZ/AmiTCP_NG) | GPL-2.0 | one 68000 archive for every 68k Amiga; tested on emulated AmigaOS 3.2 and on a PiStorm | `bsdsocket.library` with a Roadshow-compatible interface; any SANA-II device; DHCP; a DNS resolver with cache; TCP window scaling and SACK; descended from AmiTCP/IP | no release version stated; reports hardware validation on a PiStorm over Wi-Fi |
| Roadshow | | | the established stack and the comparison point; the pages of the three stacks above and of warpSOCKET below describe themselves relative to it | |
| warpSOCKET, in the [CS-Lab Warp firmware pack 3.076](https://amiga-news.de/en/news/AN-2026-11-00145-EN.html) | the vendor's firmware | Warp accelerators; the page names a Warp560 | runs the TCP/IP stack on the board's Wi-Fi module and replaces `bsdsocket.library`, so the 68k does no TCP/IP work; Wi-Fi only; added in firmware 3.074; the vendor reports 20.5 Mbit/s at 44 % CPU on a Warp560 at 100 MHz, against 10 to 18 Mbit/s at 65 to 90 % CPU for Roadshow | marked new on the page; no stability label |

Blank cells are facts not checked here. The throughput figures are the vendor's and were not reproduced.

**The order of the trial (proposed, 29 December 2026).** On an emulator, try its own `bsdsocket.library` emulation
first: it needs no Amiga stack at all. For a stack inside AmigaOS, AmiNetXDuo is the first to try: its licence allows
redistribution with its notices, it runs on any 68000, and its project page reports measurements on A1200
accelerators, PCMCIA network cards and 68030 and 68060 machines, and UDP tests under Amiberry. Its small profiles
(Micro and the slightly larger Minimal, which covers more of the socket interface) are measured against each other on
the 32 MB Fast RAM target before one is picked. AmiTCP_NG, a mature BSD-derived stack with a Roadshow-compatible
interface, is the alternative. Riptide's TCP algorithms matter little to a duel and it is less proven on real
hardware, so it is tried last. AmiNetXDuo has no SLIP or PPP, and none is needed: those carry IP over a serial line
(a modem, or a cable to another machine), while the cable duel sends its own messages straight over the serial port
and TCP/IP runs over Ethernet or Wi-Fi. IP over a serial line or a modem could come later; it is not planned now.

## What would be measured before choosing

On the reference A1200 with a 68040 and on the Raspberry Pi test machine under Amiberry, with the established stack as
the baseline:

- CPU time per message at the duel's message rate;
- latency and its variation (jitter) for the message types above;
- memory used by the stack at the 32 MB Fast RAM target.

At a few kilobytes a second, throughput figures matter little; CPU per message, latency, jitter and memory matter. A
stack is chosen only after these numbers exist.

## The test channel

Use the [shared-folder console](FS-UAE-DEVELOPMENT.md#optional-remote-interfaces) or, on a build
that includes it, the [serial debug link](EXPERIMENTAL-SERIAL.md). FS-UAE can carry serial bytes over
a host TCP connection while the Amiga still opens `serial.device`. A proposed native TCP debug connection
would open a socket through `bsdsocket.library` inside AmigaOS. Keep debug commands out of all
multiplayer packets and close the debugger during a fight. A working debugger cannot establish that
the Arena protocol works.

## Licensing

- **AmiWind's own licences, as the repository states them.** The tools that run on a PC (the converter and the builder)
  and the original 68000 runtime are under GPL-3.0-only. The Amiga engine additions in `engine/aga/` and the QuakeC game
  code are under GPL-2.0-or-later, and the AmiQuake port they build on is built and distributed under GPLv2. The
  [licence file](../LICENSE) is the GPLv3 text; the split is described in
  [Licensing, provenance and credits](LICENSING_AND_CREDITS.md).
- **What ships with AmiWind.** A driver or library the game needs but does not contain (`serial.device`, a TCP/IP
  stack and its `bsdsocket.library`) is put in the AmiWind package only when the licence of that exact release allows
  it, with its notices and, for a GPL component, its matching source. Otherwise the documentation links to where to
  get it and says where to put it. `serial.device` is part of AmigaOS and is not shipped. The licence is checked file
  by file and written down before anything is bundled; a working driver in a test copy proves nothing about the right
  to ship it.
- **Distribution proposal.** Use the published socket interface. Until a stack is cleared for the package, the player
  or emulator supplies it, and third-party stack binaries stay out of the repository, HDF and release kit. Check the terms of the exact
  SDK headers, inline code and link libraries used to build the engine. The [Roadshow SDK](https://roadshow.apc-tcp.de/index-en.php)
  documents the interface. Its availability does not grant permission to redistribute Roadshow or MiamiDX.
- **If a stack is ever bundled**, review that exact implementation, its dependencies and the
  [engine licence](../engine/aga/COPYING) together. For example, [AmiTCP NG](https://github.com/MW0MWZ/AmiTCP_NG#license)
  declares GPLv2 and retains original AmiTCP and BSD notices. Check corresponding source, build scripts,
  written notices and any extra terms for that distribution. Do not assume runtime loading alone settles
  GPL compatibility or that an optional third-party stack qualifies for the system library exception.
- **For reference, AmiNetXDuo.** Its page states MIT for the project, with exceptions confined to the files it names:
  ThreadX and NetX Duo (MIT), the NE2000 core of its network driver (BSD-2-Clause), Dropbear (MIT-style), a bundled
  Installer (original Commodore-Amiga and Sylvan Technical Arts copyrights retained, separate from the MIT licence),
  a certificate root set (MPL 2.0), WirelessManager (three-clause BSD) and its Wi-Fi driver for the Raspberry Pi
  (MPL 2.0, with other notices inside it).

This section states what the project does and plans; it is not legal advice.
