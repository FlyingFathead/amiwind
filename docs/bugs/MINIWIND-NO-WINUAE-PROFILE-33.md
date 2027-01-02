# MINIWIND-NO-WINUAE-PROFILE-33: MiniWind playtest packages ship only an FS-UAE profile

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Closed, since 20 October 2026, in v0.0.46 |
| Last checked | 9 October 2026, in v0.0.33-dev, a report (time not recorded) |
| Status reason | Not recorded when it was closed. |
| Filed | By the maintainer, on 9 October 2026, time not recorded, in v0.0.33 |
| Closed | By someone not recorded, on 20 October 2026, time not recorded, in v0.0.46; the maintainer's approval not recorded; explanation not recorded |
| Where | Private playtest packaging of MiniWind builds (the package step after the builder's image) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 9 October 2026, in v0.0.33-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.33-dev (last seen) |
| Severity | low: The package boots in FS-UAE; WinUAE users must write their own configuration |
| Family | Boot and engine start-up (`boot-startup`) |
| CHIM | Builder ([CHIM Engine tracker](CHIM_TRACKER.md)) |
| Playtest version | v0.0.33-dev1 MiniWind #3 |
| From commit | source c4e14ab, engine c4e14ab, CHIM world c4e14ab |
| CHIM engine version | CHIM 0.1.0, engine c4e14ab, world format 0.5 |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-09: reported in v0.0.33-dev
- 2026-10-09: MINIWIND-NO-WINUAE-PROFILE-33: MINIWIND-NO-WINUAE-PROFILE-33: MiniWind playtest packages had an FS-UAE profile only, no WinUAE profile and no launcher, unlike the v0.0.32 playtests.

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

## Status: 9 October 2026

Open. The package step is being changed to write the WinUAE profile and the launcher for every build
type (MiniWind, development, release candidate, final).

## Symptom

The maintainer unpacked a MiniWind playtest package to play it in WinUAE and found only an FS-UAE profile.
The v0.0.32 playtest packages had a launcher and a WinUAE configuration generated for the build.

## Where

The playtest package step that runs after the builder has written and read back the image. The
MiniWind variant of it was written for FS-UAE only.

## How it happened

The MiniWind package step was written from scratch for the first MiniWind build, with the headless
FS-UAE smoke test as its only user, instead of reusing the package step of full builds.

## Why it was not caught

The delivery check compares the unpacked folder with its manifest; nothing checks that every package
type carries the same set of emulator profiles.

## Reproduction

Unpack any MiniWind package up to MiniWind #3 and look for a `.uae` file: there is none.

## Repair

One package step for every build type writes the FS-UAE and WinUAE profiles from the builder's own
emulator templates (`tools/emulator_configs.py`) plus the launcher, and refuses to finish when one is
missing.

## Verification

Pending: the next package (v0.0.33-rc1) must contain both profiles and the launcher, listed in its
manifest.

## Prevention

The package step checks the profile set of every package it writes.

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
- [NET-SHUTDOWN-SKIPS-ACTIVE-SOCKET-77](NET-SHUTDOWN-SKIPS-ACTIVE-SOCKET-77.md): At shutdown the network code closes only the first open connection and skips the others
- [NET-UDP-INIT-CRASH-32](NET-UDP-INIT-CRASH-32.md): UDP network start-up can stop the game at boot when bsdsocket.library is present
- [STARTUP-THEME-TIMING-23](STARTUP-THEME-TIMING-23.md): The startup logo faded too quickly and the theme started late
- [VIDEO-NTSC-NO-PAL-MODE-58](VIDEO-NTSC-NO-PAL-MODE-58.md): On an NTSC machine the game stops at start: it asks for a PAL screen mode by name
- [VIDEO-P96-MODEID-LOOKUP-FAILS-69](VIDEO-P96-MODEID-LOOKUP-FAILS-69.md): On some Picasso96 setups, such as one on PiStorm, the game cannot find its screen mode at start

<!-- END GENERATED CATEGORY -->
