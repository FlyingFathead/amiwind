# VIDEO-NTSC-NO-PAL-MODE-58: On an NTSC machine the game stops at start: it asks for a PAL screen mode by name

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 1 November 2026, in v0.0.58 |
| Last checked | 31 October 2026, in v0.0.58-dev2, a report (time not recorded) |
| Status reason | Fixed in v0.0.58; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on 1 November 2026, time not recorded, in v0.0.58 |
| Closed | By someone not recorded, on 1 November 2026, time not recorded, in v0.0.58; the maintainer's approval not recorded; fixed |
| Where | engine/aga/src/vid_amiga.c screen open |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 31 October 2026, in v0.0.58-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.58 |
| Severity | high: the game cannot start on an NTSC Amiga without the PAL monitor driver |
| Family | Boot and engine start-up (`boot-startup`) |
| Playtest version | 2026_10_31_v0.0.58-dev2_full-v0.0.58-dev2_25a8ddb |
| From commit | source 25a8ddb, engine 25a8ddb, CHIM world 25a8ddb |
| CHIM engine version | CHIM 0.2.2, engine 25a8ddb, world format unknown |
| Unknown because | seen on the Pi stick from the dev2 image |
| Platform or emulator | Amiberry on the Pi 4B, NTSC chipset |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in source on v0.0.58-dev: when the PAL screen-mode request finds no mode (an NTSC machine, INVALID_ID), the engine asks again without naming a monitor and takes the default monitor's mode, with a console line saying so. Source test in tests/test_engine_review_native.py. To confirm on the Pi 4B stick with ntsc=true and in WinUAE on the next dev image; the PAL/NTSC choice itself stays SCREEN-MODE-59.
<!-- END GENERATED ACCOUNT -->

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
- [NET-UDP-INIT-CRASH-32](NET-UDP-INIT-CRASH-32.md): UDP network start-up can stop the game at boot when bsdsocket.library is present
- [STARTUP-THEME-TIMING-23](STARTUP-THEME-TIMING-23.md): The startup logo faded too quickly and the theme started late
- [VIDEO-P96-MODEID-LOOKUP-FAILS-69](VIDEO-P96-MODEID-LOOKUP-FAILS-69.md): On some Picasso96 setups, such as one on PiStorm, the game cannot find its screen mode at start

<!-- END GENERATED CATEGORY -->
