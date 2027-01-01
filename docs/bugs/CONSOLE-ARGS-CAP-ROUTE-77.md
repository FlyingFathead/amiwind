# CONSOLE-ARGS-CAP-ROUTE-77: A long debug console line, such as a walked route with ten points, is refused with "Too many arguments: use debughelp" and nothing runs

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Open, since 27 December 2026, in v0.0.77-dev4 |
| Last checked | 27 December 2026, in v0.0.77-dev4, a report (time not recorded) |
| Status reason | Seen within the last 3 releases: last seen 27 December 2026, in v0.0.77-dev4. |
| Filed | By the developer, on 27 December 2026 at 13:25 UTC, in v0.0.77-dev4 |
| Closed | Not closed |
| Where | the debug console (dbg goto route) |
| Map | `bmmages` (interior, the base game) |
| Coordinates | local 59 -6 -66; facing S 172; cell Balmora, Guild of Mages; from a session report |
| First noticed | 27 December 2026, in v0.0.77-dev4 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.77-dev4 (last seen) |
| Severity | medium: a scripted walk has to be split into many short lines, each waited on, which stalls automated play |
| Family | Console, keyboard and mouse input (`console-input`) |
| Feature | The Toolkit and the project's tools (`tooling`) |
| Playtest version | v0.0.77-dev4 |
| From commit | source 38497c6, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM unknown, engine unknown, world format unknown |
| Unknown because | the stick image's build.json was not read; the source commit is the dev4 build commit |
| Platform or emulator | Raspberry Pi 4B emulator stick (the dev4 stick image) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Console, keyboard and mouse input (`console-input`). The console line editor, qualifier keys and the emulator key path. See [families](README.md#families).

- AW25-04 (no report page): M/N switched to the desktop, including while typing in the console
- [AW25-05](AW25-05.md): Console typed only uppercase letters and shifted digits
- [CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74](CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74.md): The console's AddItem on a person refuses an item that no actor carries and no script names
- CONSOLE-CAPS-29 (no report page): FS-UAE F10 Caps Lock appears stuck
- [CONSOLE-HISTORY-ARROWS-32](CONSOLE-HISTORY-ARROWS-32.md): Console Up/Down arrows recall nothing on the maintainer's FS-UAE (Ubuntu)
- [CONSOLE-HISTORY-EMPTY-32](CONSOLE-HISTORY-EMPTY-32.md): Console Up past the oldest command shows an empty line and stays there
- [CONSOLE-PAGER-KEYS-TERMINAL-73](CONSOLE-PAGER-KEYS-TERMINAL-73.md): In the default console mode the help window does not scroll and a paged listing ignores Enter and q (q is typed into the input line)
- [CONSOLE-QUEST-READS-MISSING-64](CONSOLE-QUEST-READS-MISSING-64.md): The console does not take the original journal and faction commands, so quest endings and expulsion cannot be read back
- [CONSOLE-SET-UNKNOWN-69](CONSOLE-SET-UNKNOWN-69.md): The console refuses the original's Set line (Set NAME to VALUE) as an unknown command
- [CONSOLE-WHEEL-29](CONSOLE-WHEEL-29.md): FS-UAE console wheel starts working then reports unbound
- [ENGINE-CBUF-OVERFLOW-35](ENGINE-CBUF-OVERFLOW-35.md): Command text larger than the command buffer or a line over 1023 characters overflowed
- [ENGINE-COM-TOKEN-UNBOUNDED-35](ENGINE-COM-TOKEN-UNBOUNDED-35.md): COM_Parse wrote tokens of any length into the 1 KiB com_token
- [ENGINE-LOADGAME-SYSERROR-35](ENGINE-LOADGAME-SYSERROR-35.md): A damaged Quake save stopped the program (Sys_Error) and its strings were read without a width
- [ENGINE-MAP-NAME-OVERFLOW-35](ENGINE-MAP-NAME-OVERFLOW-35.md): map, changelevel, connect and load copied a name of any length into fixed buffers
- [ENGINE-WRITE-OPEN-SYSERROR-35](ENGINE-WRITE-OPEN-SYSERROR-35.md): A write to a full or write-protected disk (screenshot) stopped the program
- [KEYS-AMIGA-EDIT-32](KEYS-AMIGA-EDIT-32.md): Amiga Del arrived as F11; FS-UAE sent Home/End as keypad ( and Help
- [MAP-VIEW-SWITCH-28](MAP-VIEW-SWITCH-28.md): Mouse cannot switch DEBUG / IN-GAME map views
- [NAME-ENTRY-KEYS-SLOW-LOW-FPS-79](NAME-ENTRY-KEYS-SLOW-LOW-FPS-79.md): On a slow machine each letter of the character's name takes most of a second to appear
- [UI-MAP-CLICK-DRAGS-SCREEN-36](UI-MAP-CLICK-DRAGS-SCREEN-36.md): A click on the game screen with the Amiga qualifier (held, or latched by a crashed program) drags the game screen down and reveals the AmigaDOS screen behind it
- [VIEW-PITCH-CENTER-29](VIEW-PITCH-CENTER-29.md): Legacy automatic pitch centering during free-look

Related bugs in other categories:

- [GOTO-LOCAL-SEARCH-PROBE-CAP-77](GOTO-LOCAL-SEARCH-PROBE-CAP-77.md): The automated walk stops as blocked when its local search runs out of probes, even next to the target point
- [MSQ-CAIUS-PROGRESSION-REGRESSED-77](MSQ-CAIUS-PROGRESSION-REGRESSED-77.md): The automated main quest playthrough stopped reaching Caius Cosades in v0.0.76: earlier versions got there with declared teleports, while the newer walk failed at a road point on the way

<!-- END GENERATED CATEGORY -->
