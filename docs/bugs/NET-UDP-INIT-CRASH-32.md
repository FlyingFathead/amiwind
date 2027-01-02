# NET-UDP-INIT-CRASH-32: UDP network start-up can stop the game at boot when bsdsocket.library is present

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 2 January 2027, in v0.0.79 |
| Last checked | 24 December 2026 07:49 UTC, in v0.0.76-dev4, a report |
| Status reason | Not seen or checked since v0.0.76-dev4 (3 releases); the last look: a sighting, 24 December 2026. Its last fix step: shipped, v0.0.78-dev1 (e65df2cf7, build 2026_12_30_v0.0.78-dev1_full-v0.0.78-dev1_e65df2c), 30 December 2026. |
| Filed | By the developer, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | Not closed |
| Where | UDP network start-up (net_amigaudp.c) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.32-dev (last seen) |
| Severity | medium: Possible stop at boot when bsdsocket.library opens; never run. |
| Family | Boot and engine start-up (`boot-startup`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.78-dev1 (48690cc7, after v0.0.77) | 2026-12-29 | gate 18545 | The TCP/IP driver opens only when a network command asks for it (connect, search, listen, a dedicated server), never at boot or on a map load, and a failed start prints a console line instead of stopping the game |
| fixed in source | a gated commit | v0.0.78-dev1 (c904f00d64) | 2026-12-29 | gate 18554 on f5c460d8c5; the network tests of netfix2 (red on the old sources, green on the new) | the network stack stays closed at a normal start and opens once on an explicit request; discovery follows a port change and a failed address lookup sends nothing; not yet seen on a real stack |
| shipped | the v0.0.78-dev1 snapshot build | v0.0.78-dev1 (e65df2cf7, build 2026_12_30_v0.0.78-dev1_full-v0.0.78-dev1_e65df2c) | 2026-12-30 06:15 +0200 | the delivered build's commit e65df2cf7 holds the fix commits 48690cc7, c904f00d6 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-08 | v0.0.32-dev1 | filed | - | - | - | - | the developer | - |
| 2026-10-08 | v0.0.32-dev | noticed | - | - | - | - | developer | - |
| 2026-12-24 09:49 +0200 | v0.0.76-dev4 | seen again | - | - | - | - | test | Seen again on the v0.0.76-dev4 line: the network start-up still uses the host lookup result without a null test (`net_amigaudp.c` lines 79-80) and stops the game when its control socket cannot be opened (lines 89-90); it is compiled in and ... |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev
- 2026-10-08: NET-UDP-INIT-CRASH-32: The UDP start-up inherited from AmiQuake can end the game at boot when bsdsocket.library opens (unchecked lookup, `Sys_Error`); untested so far.
- 2026-12-24 09:49 +0200: seen again in v0.0.76-dev4: Seen again on the v0.0.76-dev4 line: the network start-up still uses the host lookup result without a null test (`net_amigaudp.c` lines 79-80) and stops the game when its control socket cannot be opened (lines 89-90); it is compiled in and ...
- 2026-12-29: fixed in source: a gated commit, v0.0.78-dev1 (48690cc7, after v0.0.77); gate 18545: The TCP/IP driver opens only when a network command asks for it (connect, search, listen, a dedicated server), never at boot or on a map load, and a failed start prints a console line instead of stopping the game
- 2026-12-29: fixed in source: a gated commit, v0.0.78-dev1 (c904f00d64); gate 18554 on f5c460d8c5; the network tests of netfix2 (red on the old sources, green on the new): the network stack stays closed at a normal start and opens once on an explicit request; discovery follows a port change and a failed address lookup sends nothing; not yet seen on a real stack
- 2026-12-30 06:15 +0200: shipped: the v0.0.78-dev1 snapshot build, v0.0.78-dev1 (e65df2cf7, build 2026_12_30_v0.0.78-dev1_full-v0.0.78-dev1_e65df2c); the delivered build's commit e65df2cf7 holds the fix commits 48690cc7, c904f00d6 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.36 (11 October 2026)._

## Status: 8 October 2026

Open; runtime impact unverified. Found by the source study for a two-Amiga duel mode.

## Symptom

`engine/aga/src/net_amigaudp.c` uses the `gethostbyname` result without a NULL check (lines
78-80), and two later failures call `Sys_Error` (lines 90 and 135), which ends the game. This code
runs at boot in single-player whenever `bsdsocket.library` opens: a real Amiga TCP/IP stack, or an
emulator's bsdsocket emulation (an option some WinUAE and FS-UAE users enable). No playtest
configuration enables it, so the path has never run.

## Where

`engine/aga/src/net_amigaudp.c` (upstream AmiQuake code, unchanged by AmiWind).

## How it happened

Inherited from upstream; AmiWind never needed networking, so the start-up path was not exercised.

## Why it was not caught

Every test configuration runs without bsdsocket.library.

## Reproduction

To verify: boot with `bsdsocket_library = 1` in FS-UAE (or WinUAE's bsdsocket emulation) and with
no host name resolvable.

## Repair

Not yet: network start-up only when a network game is requested, and failures report and
continue in single-player instead of `Sys_Error`.

## Verification

Pending: an FS-UAE boot with bsdsocket emulation on.

## Prevention

A boot test with bsdsocket emulation in the emulator smoke set.

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Boot and engine start-up (`boot-startup`). The boot check and engine start-up report problems clearly and never stop the game silently. See [families](README.md#families).

- [BOOT-68060-FPU-FAIL-32](BOOT-68060-FPU-FAIL-32.md): On a 68060 with Kickstart 3.1 and no 68060.library the boot check fails the FPU line and stops
- [BOOT-CONFIG-READ-CUT-8K-75](BOOT-CONFIG-READ-CUT-8K-75.md): The start-up reads only the first 8,191 bytes of config.cfg for the Extra RAM setting: Extra RAM: Off further down a long file is missed
- [BOOT-CONSOLE-WIDTH-32](BOOT-CONSOLE-WIDTH-32.md): Boot check lines wrap on the 64-column boot console
- [BOOT-VOLUME-NOT-VALIDATED-33](BOOT-VOLUME-NOT-VALIDATED-33.md): At boot AmigaOS asks Volume AMIWIND is not validated (Retry/Cancel) while the game starts
- [CFG-01](CFG-01.md): Semicolons in default-config comments ran as console commands
- [CONFIG-COMMENT-29](CONFIG-COMMENT-29.md): Semicolons split default-config comments into commands
- [CRASH-REPORT-02](CRASH-REPORT-02.md): Fatal engine exit returned to AmigaDOS without a visible reason
- [ENGINE-ARGS-32](ENGINE-ARGS-32.md): The C start-up passes no arguments from the boot shell
- [ENGINE-CRASH-EXIT-KEYBOARD-36](ENGINE-CRASH-EXIT-KEYBOARD-36.md): After AmiWind crashes, the AmigaDOS shell mangles typing: shift/caps latched, M and N never appear
- [ENGINE-STACK-UNCHECKED-35](ENGINE-STACK-UNCHECKED-35.md): The engine never checked the stack it was started with; the pak directory alone needs 128 KiB
- [HORS-AFTER-HALLOWEEN-CRASH-58](HORS-AFTER-HALLOWEEN-CRASH-58.md): dbg aw hors 0 after the Halloween benchmark crashes the game: NUM_FOR_EDICT: bad pointer
- [LAUNCHER-GL-CONTEXT-FALLBACK-36](LAUNCHER-GL-CONTEXT-FALLBACK-36.md): When FS-UAE cannot create an OpenGL context, the Linux launcher ends in a raw X error instead of explaining it and offering software rendering
- [MINIWIND-NO-WINUAE-PROFILE-33](MINIWIND-NO-WINUAE-PROFILE-33.md): MiniWind playtest packages ship only an FS-UAE profile: no WinUAE profile and no launcher
- [NET-SHUTDOWN-SKIPS-ACTIVE-SOCKET-77](NET-SHUTDOWN-SKIPS-ACTIVE-SOCKET-77.md): At shutdown the network code closes only the first open connection and skips the others
- [STARTUP-THEME-TIMING-23](STARTUP-THEME-TIMING-23.md): The startup logo faded too quickly and the theme started late
- [VIDEO-NTSC-NO-PAL-MODE-58](VIDEO-NTSC-NO-PAL-MODE-58.md): On an NTSC machine the game stops at start: it asks for a PAL screen mode by name
- [VIDEO-P96-MODEID-LOOKUP-FAILS-69](VIDEO-P96-MODEID-LOOKUP-FAILS-69.md): On some Picasso96 setups, such as one on PiStorm, the game cannot find its screen mode at start

<!-- END GENERATED CATEGORY -->
