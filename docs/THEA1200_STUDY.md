# Study: the THEA1200 as an AmiWind target

_Last updated with AmiWind v0.0.79-dev2 (1 January 2027)._

<!-- contents start -->
## Contents

- [What it is, as announced](#what-it-is-as-announced)
- [Why it is a plausible target](#why-it-is-a-plausible-target)
- [Open questions](#open-questions)
- [The plan, once a unit is available](#the-plan-once-a-unit-is-available)
- [USB serial on THEA1200](#usb-serial-on-thea1200)

<!-- contents end -->

The original target study below dates from November 2026. The [USB serial trial](#usb-serial-on-thea1200)
adds two reports from other projects and a test plan for AmiWind.

**Since 1 January 2027 AmiWind runs on a real THEA1200**, slowly: [AmiWind on the THEA1200](THEA1200.md) has the steps,
the settings file and what was seen. It answers the first two open questions below: the disk image starts from the
machine's own menu, and the settings give a 68040 with FPU and enough Fast RAM. The third, the speed, is only partly
answered. The study is kept as it was written.

## What it is, as announced

The THEA1200 is a full-size recreation of the Amiga 1200 by its makers, announced to launch on 4 December 2026. The
makers' pages (read 13 November 2026) describe emulation of the A1200 with its AGA chipset as well as the OCS and ECS
machines, an included Workbench installation, games loaded from a USB stick with WHDLoad support, HDMI and USB
connections, and newly developed RTG support so that software can use higher-resolution screen modes. Press coverage
also describes it as built on the Amiberry emulator, with a JIT switch, selectable CPU speeds and configurable Fast RAM;
the makers' pages read for this study do not state those details, so they are treated as unconfirmed here.

Sources: [the makers' product page](https://plaionreplai.com/en-gb/products/the-a1200) and
[the Retro Games product page](https://retrogames.biz/products/thea1200/).

## Why it is a plausible target

AmiWind already runs under Amiberry: the project's Raspberry Pi 4B reference machine runs the game in Amiberry as an
AGA Amiga with a 68040, its FPU, JIT and 32 MB of Fast RAM, and the speed work is measured there
([real hardware](REAL_HARDWARE.md#raspberry-pi-with-amiberry)). A machine built on the same emulator family, with AGA
and a JIT, has the right shape. Whether it offers everything the game needs is open.

## Open questions

1. **Starting the game.** AmiWind ships as hard-disk images with their own boot, and its first partition can also be
   started from Workbench ([storage](STORAGE.md#the-boot-volume-seen-from-workbench)). A reviewer's report says the
   machine loads hard-disk images from a USB stick ([roadmap](ROADMAP.md#test-on-amiberry-21-october-2026)); the makers'
   pages read for this study do not say so, and whether AmiWind's own boot image starts that way is to be tried. If only
   Workbench and WHDLoad launching work, AmiWind would need a Workbench-launchable package of the same files: a
   packaging task, not an engine change.
2. **The emulated machine.** AmiWind needs a 68040 or 68060 class CPU with its FPU, Kickstart 3.1 or newer and 32 MB of
   Fast RAM ([requirements](REAL_HARDWARE.md)). Whether the THEA1200's settings offer those CPU models, the FPU and
   that much Fast RAM is not known yet.
3. **The speed.** The processor inside has not been named by the makers. Until it is known or measured, nothing is
   said here about frame rates, and no synthetic figures are used as a stand-in: AmiWind's frame depends on its
   software renderer, the world streaming and the FPU path, not on integer speed alone.

## The plan, once a unit is available

1. **The current AGA build as it is**, with 32 MB of Fast RAM, the fastest CPU setting, the JIT and the FPU on: read the
   start-up check's report (chipset, Chip and Fast RAM, CPU and FPU) and play the opening. Results are recorded with
   the outcome labels of the [PiStorm study](PISTORM_RTG_STUDY.md#outcome-labels).
2. **The same benchmark scenes as on the Raspberry Pi 4B**, with the same settings (`aw bench halloween` and the frame
   counters), plus the time of a cell change, so the two machines compare like for like.
3. **RTG only if the screen matters.** If the measurements show that the copy to the AGA screen takes a real share of
   the frame, the RTG display backend concept in the [PiStorm study](PISTORM_RTG_STUDY.md#a-concept-for-the-rtg-backend)
   would serve the THEA1200's RTG mode too, once its programming interface is known.

## USB serial on THEA1200

**Proposed hardware trial.** Can a THEA1200 and a Commodore A1200 exchange bytes through the A1200's
physical serial port? Two independent projects show that AmigaOS software can use USB serial on THEA1200.
Neither tested this DB25 connection or an AmiWind duel.

| Project | What the author reports |
| --- | --- |
| [bendat78's C6 bridge](https://github.com/bendat78/thea1200-c6-bridge/blob/main/docs/setup.md) | On firmware 1.0.5 with Amiberry 5.8.10, a Workbench program sends keyboard and mouse input through `serial.device` unit 0 to a CH343-equipped ESP32-C6 at 115,200 baud. The firmware stayed stock. |
| [DIYTechnologist's Wi-Fi bridge](https://github.com/DIYTechnologist/thea1200_esp_wifi/blob/main/docs/HARDWARE-TESTS.md) | An ESP32-S3 carries PPP over USB serial to Wi-Fi. The operator reports successful MiamiDX and Roadshow use on THEA1200. The detailed packet results in the report are from the Fedora tests. |

### A direct cable to a Commodore A1200

For the first trial, use an FTDI USB-to-RS-232 adapter with a standard PC-style DE9 port and a three-wire
null-modem cable. No ESP32, PPP session or network stack is needed for this path.

```text
THEA1200                                            Commodore A1200
AmigaOS serial.device unit 0                        serial.device unit 0
          |                                                   |
       Amiberry                                               |
          |                                                   |
     USB adapter (DE9) -------- RS-232 null modem -------- SERIAL (DB25)
```

Check **both** parts of the adapter specification.

1. **USB driver.** The [stock kernel notes](https://github.com/DIYTechnologist/thea1200_esp_wifi/blob/main/docs/hardware.md)
   list FTDI and CDC-ACM support, including the tested CH343 interface. They list no drivers for CH340,
   CP210x or PL2303. Confirm that the exact adapter appears on this firmware before choosing its device path.
2. **Electrical interface.** The adapter must provide RS-232 levels. Never connect a bare 3.3 V or 5 V
   USB-to-TTL lead or ESP32 GPIO pins directly to the Amiga. A USB chip name alone tells you nothing about
   the voltage at the other end.

Power down both machines before connecting the cable. Use the port marked **SERIAL**. The table assumes
a standard DE9 DTE adapter such as the pinout in the [FTDI US232R data sheet, §3.1](https://ftdichip.com/wp-content/uploads/2023/07/DS_US232R-10_R-100-500.pdf#page=11)
and the [Commodore A1200 serial port, Appendix B](https://www.valoroso.it/file-share/documenti-manuali/Commodore-Amiga-1200-service-addendum-schematics.pdf#page=63).
Check the connector numbers on the disconnected cable. The signal names cross even though the data pin
numbers match on these two different connectors.

| Commodore A1200 DB25 | Direction | Adapter DE9 |
| --- | :---: | --- |
| 2 TXD | → | 2 RXD |
| 3 RXD | ← | 3 TXD |
| 7 signal ground | ↔ | 5 signal ground |

Leave all other pins disconnected. **DB25 pins 9 and 10 supply +12 V and −12 V.** Keep signal ground
separate from shield pin 1. For two standard DE9 DTE adapters, use a DE9 null modem instead (2 to 3,
3 to 2, 5 to 5). Use only one crossover in the whole cable path.

### Bring up the line before testing the game

1. Save the working Workbench configuration. Plug in the adapter before starting Amiberry. In a copy of the
   active configuration, map the external adapter to `serial.device` unit 0. The following example follows the
   [Wi-Fi bridge's UAE settings](https://github.com/DIYTechnologist/thea1200_esp_wifi#thea1200--miamidx-configuration).
   Replace the device path with the one actually assigned on THEA1200. A CDC-ACM adapter might be
   `/dev/ttyACM0`. Firmware and launchers can differ in which settings they honour.

   ```ini
   serial_port=/dev/ttyUSB0
   serial_hardware_ctsrts=false
   serial_translate=false
   ```

2. Close any PPP session and other serial clients. Run a terminal on each Amiga at **38,400 baud, 8 data bits,
   no parity, 1 stop bit**, local echo off, no RTS/CTS or XON/XOFF. Send different short numbered lines in
   each direction. Check them on the opposite screen. If either direction fails, stop here and check the
   selected port, crossover and settings.
3. For a binary check, send a known file containing every byte value in both directions with a raw transfer
   tool. Compare byte counts and checksums at the receivers. Include `00`, `0A`, `0D`, `11`, `13` and
   `FF` to catch translation and flow control. Record missing bytes and repeat after closing and reopening.
4. Record firmware, emulator, adapter ID, wiring, settings and the two results. Close both terminals before
   handing the port to another program. A terminal pass establishes the cable path only.

### Which program owns the port?

- **Single-player debugging.** Use one serial-enabled AmiWind and one trusted Linux computer. Replace the
  second Amiga with the Linux peer and use a suitable null modem between their RS-232 ports. In normal
  single-player play set `aw_remote 0`, then `aw_serial_debug 1`. Wait for the ready message. From the
  project root on Linux, request state twice and check the scene and advancing ticks while playing.

  ```sh
  python3 tools/aw_serial.py --device /dev/ttyUSB0 state
  ```

  This device path belongs to the **Linux peer**. From v0.0.77 the default game has the link compiled in and closed
  until it is switched on; v0.0.77-dev6 and earlier need a serial debug build.
  See [serial debug builds and levels](EXPERIMENTAL-SERIAL.md#switching-it-on). The protocol has no
  authentication. Keep it local and return to `aw_serial_debug 0` before reusing the port.
- **Null Modem.** A future Arena driver would own the raw line on both Amigas. It must exchange game
  packets directly. The debug link closes during Arena fights. The 38,400 setting comes from the
  [debug driver](../engine/aga/src/aw_serial_amiga.h) and is a starting point for tests.
- **TCP/IP over PPP.** The Amiga stack owns the serial port and talks to its PPP peer. The game uses the
  [socket interface](NETWORKING.md#one-socket-interface-for-tcpip). This route can reach a network through
  the PPP peer's router. A successful ping still leaves the game's two-way socket tests to do.
