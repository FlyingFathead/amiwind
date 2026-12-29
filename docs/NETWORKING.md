# Networking notes: the two-Amiga arena and future transports

_Last updated with AmiWind v0.0.77 (29 December 2026)._

<!-- contents start -->
## Contents

- [What the engine already has](#what-the-engine-already-has)
- [The arena duel](#the-arena-duel)
- [One socket interface for TCP/IP](#one-socket-interface-for-tcpip)
- [TCP/IP stacks to evaluate](#tcpip-stacks-to-evaluate)
- [What would be measured before choosing](#what-would-be-measured-before-choosing)
- [The test channel](#the-test-channel)
- [Licensing](#licensing)

<!-- contents end -->

Vivec Arena multiplayer is planned. Normal single-player play needs no network stack. The following
connection options and acceptance tests describe the proposed work.

**Not yet tested.** The engine's network start-up has never been run. It runs at every boot in which a TCP/IP stack
answers (when `bsdsocket.library` opens), and three failure paths in `net_amigaudp.c` (an unchecked host-name lookup and
two start-up errors) end the game instead of carrying on without networking. It needs testing before any arena work
starts: first with an emulator's `bsdsocket.library`, then with a real stack, then repaired so that the game carries on.
See [NET-UDP-INIT-CRASH-32](bugs/NET-UDP-INIT-CRASH-32.md).

## What the engine already has

The engine still carries the network code it inherited from Quake and its Amiga port, AmiQuake:

- Quake's datagram layer (`net_dgrm.c`): reliable messages are acknowledged and resent, unreliable ones are sequenced.
- The loopback driver (`net_loop.c`), the driver list (`net_bsd.c`) and UDP over `bsdsocket.library`
  (`net_amigaudp.c`).
- Quake's serial driver is not kept: only its header (`net_ser.h`) is in the source and the build does not compile a
  serial driver. A null-modem link therefore means SLIP or PPP through a stack, or a new serial driver under the same
  datagram layer.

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

1. NET-UDP-INIT-CRASH-32 repaired, and the kept network code audited.
2. Two AmiWind instances exchange one packet through the existing code, with no game involved.
3. Reliable messages through the datagram layer.
4. Two players kept in step.
5. Only then the arena's combat.

### Starting an Arena trial on both machines

For a trial of the duel between two machines, build the Arena Pit on both and start the same way on both.

- The plain `--miniwind-vivec-arena-pit` preset starts at the quick character screen (it gives the image
  `--skip-census`, as every MiniWind build without a character of its own does), so a machine can stop in character
  creation instead of standing in the Pit.
- For a ready-made character, add `--no-skip-census` (the Hors character) or a character of your own, for example
  `--quick-character Nord,Barbarian,Arena` (race, class and an optional name, all of them in your game files).
- Before measuring any link delay, check on both machines that the map resolved (`vai000`, the only cell
  `Vivec, Arena Pit`) and that the character start completed. A start that did not happen is not a network timeout.
- The [serial debug link](EXPERIMENTAL-SERIAL.md) is closed during any arena fight, so it does
  not share the line with the duel.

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
bridge that forwards duel messages. Keep debug access off in every Arena mode and in network, dedicated and demo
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
AmiWind Arena server still needs implementation and testing. Resolve [NET-UDP-INIT-CRASH-32](bugs/NET-UDP-INIT-CRASH-32.md)
before the network trial and verify that a machine without networking can still play locally.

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
on failure. Keep solo play available and let the user retry. This would change the inherited UDP startup
behaviour described below.

### Before relying on a stack

The inherited [Amiga UDP driver](../engine/aga/src/net_amigaudp.c) already opens the library at run time
and uses nonblocking datagrams. If the library is missing, its startup message just means UDP is unavailable.
For an offline run, `-noudp` skips this driver's library check. An installed but poorly configured stack
can still trigger [NET-UDP-INIT-CRASH-32](bugs/NET-UDP-INIT-CRASH-32.md). First verify that these failures
disable only the affected IP option and leave solo play and any independent cable path available.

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
chosen.

| Stack | Licence | CPU and OS | Provides | Its own stated status |
| --- | --- | --- | --- | --- |
| [AmiNetXDuo](https://github.com/tinic/AmiNetXDuo) | MIT, with file-scoped exceptions for bundled third-party parts | any 68000 or better; AmigaOS 2.04 or newer | `bsdsocket.library` on ThreadX NetX Duo; IPv4 and IPv6, DHCP, DNS, TCP and UDP; four stack profiles (the smallest, Micro, uses about 243 KB of RAM); SANA-II drivers; the page reports 142 of 142 on the `bsdsocktest` suite | no overall status label; its Wi-Fi driver for the Raspberry Pi is called experimental |
| [Riptide](https://github.com/farsonic/riptide) | GPL-2.0-only | 68020 or better; AmigaOS 3.x | `bsdsocket.library` 4, `miami.library` and `usergroup.library` with the same library layouts as MiamiDx; Roadshow extensions; TCP with CUBIC, NewReno, SACK and ECN; SANA-II devices; IPv6 | calls itself a hobby project; real-hardware SANA-II receive is listed as still to verify |
| [AmiTCP_NG](https://github.com/MW0MWZ/AmiTCP_NG) | GPL-2.0 | one 68000 archive for every 68k Amiga; tested on emulated AmigaOS 3.2 and on a PiStorm | `bsdsocket.library` with a Roadshow-compatible interface; any SANA-II device; DHCP; a DNS resolver with cache; TCP window scaling and SACK; descended from AmiTCP/IP | no release version stated; reports hardware validation on a PiStorm over Wi-Fi |
| Roadshow | | | the established stack and the comparison point; the pages of the three stacks above and of warpSOCKET below describe themselves relative to it | |
| warpSOCKET, in the [CS-Lab Warp firmware pack 3.076](https://amiga-news.de/en/news/AN-2026-11-00145-EN.html) | the vendor's firmware | Warp accelerators; the page names a Warp560 | runs the TCP/IP stack on the board's Wi-Fi module and replaces `bsdsocket.library`, so the 68k does no TCP/IP work; Wi-Fi only; added in firmware 3.074; the vendor reports 20.5 Mbit/s at 44 % CPU on a Warp560 at 100 MHz, against 10 to 18 Mbit/s at 65 to 90 % CPU for Roadshow | marked new on the page; no stability label |

Blank cells are facts not checked here. The throughput figures are the vendor's and were not reproduced.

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
- **Distribution proposal.** Use the published socket interface. The player or emulator supplies the stack.
  Keep third-party stack binaries out of the repository, HDF and release kit. Check the terms of the exact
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
