# CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74: The console's AddItem on a person refuses an item that no actor carries and no script names

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 29 December 2026, in v0.0.77 |
| Last checked | 16 December 2026, in v0.0.74-dev9, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.74-dev9 (5 releases); the last look: first noticed, 16 December 2026. |
| Filed | By a worker, on 16 December 2026 at 23:07 UTC, in v0.0.74-dev9 |
| Closed | Not closed |
| Where | the console, AddItem on a person other than the player; reproduced by the automated run of the macro mechanics/casting/fighter_casts_ring (tests/macros/mechanics/casting/fighter_casts_ring.awdbg, the step at line 33; page docs/MACROS.md) |
| Map | `gym` (interior, the base game) |
| Coordinates | local -60 80 17; facing E 090; cell the stats gym, the ring; from a session report |
| Clicked on | `vodunius nuccius`, Vodunius Nuccius, reference 14745600 |
| First noticed | 16 December 2026, in v0.0.74-dev9 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.74-dev9 (last seen) |
| Severity | low: a console and test route only: an item carried by nobody and named by no script cannot be given to a person from the console |
| Family | Console, keyboard and mouse input (`console-input`) |
| Feature | MWScript functions (`mwscript-functions`) |
| Playtest version | v0.0.74-dev9 |
| From commit | source and engine d80b1a4 |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Console, keyboard and mouse input (`console-input`). The console line editor, qualifier keys and the emulator key path. See [families](README.md#families).

- [AW25-04](AW25-04.md): M/N switched to the desktop, including while typing in the console
- [AW25-05](AW25-05.md): Console typed only uppercase letters and shifted digits
- [CONSOLE-ARGS-CAP-ROUTE-77](CONSOLE-ARGS-CAP-ROUTE-77.md): A long debug console line, such as a walked route with ten points, is refused with "Too many arguments: use debughelp" and nothing runs
- [CONSOLE-CAPS-29](CONSOLE-CAPS-29.md): FS-UAE F10 Caps Lock appears stuck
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

- [CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66](CONSOLE-GETITEMCOUNT-UNNAMED-ITEM-66.md): The console's player->getitemcount answers "no such item id" for an item the player carries when no script and no actor names it (the census iron dagger)

<!-- END GENERATED CATEGORY -->
