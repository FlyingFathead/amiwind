# NET-SHUTDOWN-SKIPS-ACTIVE-SOCKET-77: At shutdown the network code closes only the first open connection and skips the others

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 29 December 2026, in v0.0.77 |
| Last checked | 29 December 2026, in v0.0.77, a report (time not recorded) |
| Status reason | The fix shipped in v0.0.78-dev1 (e65df2cf7, build 2026_12_30_v0.0.78-dev1_full-v0.0.78-dev1_e65df2c), 30 December 2026; not confirmed in play yet. |
| Filed | By the developer, on 29 December 2026 at 14:20 UTC, in v0.0.77 |
| Closed | Not closed |
| Where | engine network layer, shutdown (inherited code) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 29 December 2026, in v0.0.77 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | v0.0.77 (last seen) |
| Severity | low: only reached with two or more open network connections at quit; no network game exists yet, so single-player play is not affected |
| Family | Boot and engine start-up (`boot-startup`) |
| Feature | Emulators, real Amigas and the Raspberry Pi (`platform`) |
| Playtest version | v0.0.77 release candidate |
| From commit | source 7d968d0, engine 34bb721, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine 34bb721, world format unknown |
| Unknown because | found by reading the engine source; no build or run involved |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.78-dev1 (48690cc7, after v0.0.77) | 2026-12-29 | gate 18545 | Shutting the network down closes the open connection and the test sockets before the drivers stop |
| shipped | the v0.0.78-dev1 snapshot build | v0.0.78-dev1 (e65df2cf7, build 2026_12_30_v0.0.78-dev1_full-v0.0.78-dev1_e65df2c) | 2026-12-30 06:15 +0200 | the delivered build's commit e65df2cf7 holds the fix commit 48690cc7 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-29: reported in v0.0.77
- 2026-12-29: fixed in source: a gated commit, v0.0.78-dev1 (48690cc7, after v0.0.77); gate 18545: Shutting the network down closes the open connection and the test sockets before the drivers stop
- 2026-12-30 06:15 +0200: shipped: the v0.0.78-dev1 snapshot build, v0.0.78-dev1 (e65df2cf7, build 2026_12_30_v0.0.78-dev1_full-v0.0.78-dev1_e65df2c); the delivered build's commit e65df2cf7 holds the fix commit 48690cc7 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it

<!-- END GENERATED TIMELINE -->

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
- [NET-UDP-INIT-CRASH-32](NET-UDP-INIT-CRASH-32.md): UDP network start-up can stop the game at boot when bsdsocket.library is present
- [STARTUP-THEME-TIMING-23](STARTUP-THEME-TIMING-23.md): The startup logo faded too quickly and the theme started late
- [VIDEO-NTSC-NO-PAL-MODE-58](VIDEO-NTSC-NO-PAL-MODE-58.md): On an NTSC machine the game stops at start: it asks for a PAL screen mode by name
- [VIDEO-P96-MODEID-LOOKUP-FAILS-69](VIDEO-P96-MODEID-LOOKUP-FAILS-69.md): On some Picasso96 setups, such as one on PiStorm, the game cannot find its screen mode at start

<!-- END GENERATED CATEGORY -->
