# CONFIG-COMMENT-29: Semicolons split default-config comments into commands

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 5 October 2026, in v0.0.29-dev2, a report (time not recorded) |
| Status reason | Fixed in v0.0.29; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By a build check, on a date not recorded, in a version not recorded |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | default config comments (engine command parser) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 5 October 2026, in v0.0.29-dev2 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.29 |
| Severity | low: Semicolons in five default comments could run their second clause as a command while loading defaults. |
| Family | Boot and engine start-up (`boot-startup`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-05: reported in v0.0.29-dev2
- 2026-10-05: CONFIG-COMMENT-29: semicolon splits a default comment (repair candidate): First observed in the v0.0.29-dev2 Linux source suite on 5 October 2026 at 17:36 EEST.
- 2026-10-06: Post-RC1 combined gate: The next candidate passes 1,046 Linux Docker checks, zero failures/errors, and four documented skips: three Windows-only checks and the JavaScript inspector check requiring Node.js.
- 2026-10-14: Renewed RC2 gameplay reports: 12 October 2026 — CONFIG-COMMENT-29: the unshipped dev3 LAND-fill comment reintroduced a semicolon, caught by the existing loading-delay source regression.

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.29: semicolons removed from the five default-config comments; regression test in test_diagnostic_logs.py (CFG-01); later boot smokes start cleanly.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Boot and engine start-up (`boot-startup`). The boot check and engine start-up report problems clearly and never stop the game silently. See [families](README.md#families).

- [BOOT-68060-FPU-FAIL-32](BOOT-68060-FPU-FAIL-32.md): On a 68060 with Kickstart 3.1 and no 68060.library the boot check fails the FPU line and stops
- [BOOT-CONFIG-READ-CUT-8K-75](BOOT-CONFIG-READ-CUT-8K-75.md): The start-up reads only the first 8,191 bytes of config.cfg for the Extra RAM setting: Extra RAM: Off further down a long file is missed
- [BOOT-CONSOLE-WIDTH-32](BOOT-CONSOLE-WIDTH-32.md): Boot check lines wrap on the 64-column boot console
- [BOOT-VOLUME-NOT-VALIDATED-33](BOOT-VOLUME-NOT-VALIDATED-33.md): At boot AmigaOS asks Volume AMIWIND is not validated (Retry/Cancel) while the game starts
- [CFG-01](CFG-01.md): Semicolons in default-config comments ran as console commands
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
- [VIDEO-NTSC-NO-PAL-MODE-58](VIDEO-NTSC-NO-PAL-MODE-58.md): On an NTSC machine the game stops at start: it asks for a PAL screen mode by name
- [VIDEO-P96-MODEID-LOOKUP-FAILS-69](VIDEO-P96-MODEID-LOOKUP-FAILS-69.md): On some Picasso96 setups, such as one on PiStorm, the game cannot find its screen mode at start

<!-- END GENERATED CATEGORY -->
