# Networking notes: the two-Amiga arena and future transports

_Last updated with AmiWind v0.0.73-dev3 (11 December 2026)._

These are planning notes, not a feature. No networked mode exists in AmiWind today, and normal play never needs a
network stack. Nothing here has been measured by AmiWind yet.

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
- The protocol kept apart from the backend. `bsdsocket.library` is the first backend and the design is not tied to one
  stack; serial over a null-modem cable is another backend of the same protocol.
- Fast-changing state (positions, view angles) is sent often and may be dropped. The events that matter (match start
  and end, a hit that kills) are sent reliably.
- The other player's movement is smoothed between updates.
- One machine decides each roll and sends the result, as the roadmap states. The duel is hosted by one of the two
  Amigas, as in Quake's listen server: that player's machine is the authority and the other is the client, over a
  null-modem cable or TCP/IP. A dedicated server program is only a possible later deployment of the same messages and
  rules.

The data volume is small (a few hundred bytes a second per player, as the roadmap states). The open questions are
latency, loss, CPU time per message and keeping both simulations in agreement.

The order of work:

1. NET-UDP-INIT-CRASH-32 repaired, and the kept network code audited.
2. Two AmiWind instances exchange one packet through the existing code, with no game involved.
3. Reliable messages through the datagram layer.
4. Two players kept in step.
5. Only then the arena's combat.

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

Today the developer's remote console uses a shared folder (see the remote console part of
[FS-UAE development](FS-UAE-DEVELOPMENT.md#optional-remote-interfaces)). Batching comes first. A serial or socket
channel is considered only if measurements show the folder is the bottleneck. A native TCP/IP stack is mainly of
interest for running the same automated tests on real Amigas over Ethernet, not for the emulator.

## Licensing

- **AmiWind's own licences, as the repository states them.** The tools that run on a PC (the converter and the builder)
  and the original 68000 runtime are under GPL-3.0-only. The Amiga engine additions in `engine/aga/` and the QuakeC game
  code are under GPL-2.0-or-later, and the AmiQuake port they build on is built and distributed under GPLv2. The
  [licence file](../LICENSE) is the GPLv3 text; the split is described in
  [Licensing, provenance and credits](LICENSING_AND_CREDITS.md).
- **The plan.** AmiWind talks to the network only through the standard `bsdsocket.library` interface. It bundles no
  TCP/IP stack and carries no stack's source. The player installs whichever compatible stack suits their machine: an
  established one, or AmiNetXDuo, Riptide or AmiTCP_NG once they have been tested. Normal play needs none.
- **If that changed.** If a stack or any of its files were ever shipped with AmiWind, each file's licence and notices
  would be checked first.
- **For reference, AmiNetXDuo.** Its page states MIT for the project, with exceptions confined to the files it names:
  ThreadX and NetX Duo (MIT), the NE2000 core of its network driver (BSD-2-Clause), Dropbear (MIT-style), a bundled
  Installer (original Commodore-Amiga and Sylvan Technical Arts copyrights retained, separate from the MIT licence),
  a certificate root set (MPL 2.0), WirelessManager (three-clause BSD) and its Wi-Fi driver for the Raspberry Pi
  (MPL 2.0, with other notices inside it).

This section states what the project does and plans; it is not legal advice.
