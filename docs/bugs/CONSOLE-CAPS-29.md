# CONSOLE-CAPS-29: FS-UAE F10 Caps Lock appears stuck

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Closed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 5 October 2026, in v0.0.29-dev1, a report (time not recorded) |
| Status reason | Closed: a duplicate of [ENGINE-CRASH-EXIT-KEYBOARD-36](ENGINE-CRASH-EXIT-KEYBOARD-36.md). |
| Filed | By the maintainer, on a date not recorded, in a version not recorded |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; a duplicate of [ENGINE-CRASH-EXIT-KEYBOARD-36](ENGINE-CRASH-EXIT-KEYBOARD-36.md) |
| Where | FS-UAE F10 debug console, Caps Lock state |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 5 October 2026, in v0.0.29-dev1 |
| Reproduction | unknown |
| Duplicate of | [ENGINE-CRASH-EXIT-KEYBOARD-36](ENGINE-CRASH-EXIT-KEYBOARD-36.md) |
| Persists in | v0.0.29-dev1 (last seen) |
| Severity | low: Debug console Caps Lock appears stuck; toggling is a workaround. |
| Family | Console, keyboard and mouse input (`console-input`) |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-05: reported in v0.0.29-dev1
- 2026-10-05: CONSOLE-CAPS-29: FS-UAE console Caps Lock state reported (OPEN): Reported 5 October 2026 at 12:07:08 Europe/Helsinki in v0.0.29-dev1 on FS-UAE.

<!-- END GENERATED TIMELINE -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Console, keyboard and mouse input (`console-input`). The console line editor, qualifier keys and the emulator key path. See [families](README.md#families).

- [AW25-04](AW25-04.md): M/N switched to the desktop, including while typing in the console
- [AW25-05](AW25-05.md): Console typed only uppercase letters and shifted digits
- [CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74](CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74.md): The console's AddItem on a person refuses an item that no actor carries and no script names
- [CONSOLE-ARGS-CAP-ROUTE-77](CONSOLE-ARGS-CAP-ROUTE-77.md): A long debug console line, such as a walked route with ten points, is refused with "Too many arguments: use debughelp" and nothing runs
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

- [ENGINE-CRASH-EXIT-KEYBOARD-36](ENGINE-CRASH-EXIT-KEYBOARD-36.md): After AmiWind crashes, the AmigaDOS shell mangles typing: shift/caps latched, M and N never appear

<!-- END GENERATED CATEGORY -->
