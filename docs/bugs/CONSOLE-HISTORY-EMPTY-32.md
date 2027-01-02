# CONSOLE-HISTORY-EMPTY-32: Console Up past the oldest command shows an empty line and stays there

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 8 October 2026, in v0.0.32-dev1, a report (time not recorded) |
| Status reason | Fixed in v0.0.32; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the developer, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | Console history (keys.c Key_Console, console.c) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev1 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.32 |
| Severity | low: Up past the oldest command shows an empty line; looks like Up does nothing. |
| Family | Console, keyboard and mouse input (`console-input`) |
| Playtest version | v0.0.32-dev1 |
| From commit | source and engine 978475d |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev1
- 2026-10-08: CONSOLE-HISTORY-ARROWS-32: the maintainer trace shows the arrows arriving: The maintainer's `aw_input_trace 1` on dev1: Up and Down reach the game as raw 76 and 77 with qualifier 32768 (mouse grabbed).
- 2026-10-08: CONSOLE-HISTORY-EMPTY-32: Up past the oldest command sticks on an empty line

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

## Status: 8 October 2026

Open: fixed in source on the console-history branch, not yet packaged. Present
in every AmiWind version (inherited from Quake's `Key_Console`). Found while
investigating [CONSOLE-HISTORY-ARROWS-32](CONSOLE-HISTORY-ARROWS-32.md).

## Symptom

In the console, after a few commands:

- Pressing Up more times than there are commands shows an empty line, and
  every further Up keeps it empty; only Down brings the history back. It looks
  as if Up does nothing.
- Closing the console after walking the history and opening it again, the
  next Up continues from where the walk stopped instead of the newest command
  (seen in FS-UAE on dev1: reopened, Up showed the third-newest command).

## Where

`engine/aga/src/keys.c` (`Key_Console`, `K_UPARROW`) and
`engine/aga/src/console.c` (`Con_ToggleConsole_f`). Typing, Enter, Down, Tab
completion and Shift+Up/Down scrollback are unaffected.

## How it happened

The history is a ring of 32 lines. Up searched backwards for a non-empty line;
when it came back round to the edit line it jumped to slot `edit_line+1`, the
oldest slot of a full ring. Until all 32 slots have been used that slot is
empty, so the edit line became empty; the next Up searched from there, came
round again and landed on the same empty slot. The search position
(`history_line`) was reset only by Enter, so it survived closing and reopening
the console.

## Why it was not caught

The console history had no test.

## Reproduction

Native: `tests/aga_console_history_test.c` with the old `keys.c` fails with
`edit line ']', expected ']echo one'` at the fourth Up after three commands;
`tests/aga_console_cycle_test.c` with the old `console.c` fails because the
search position is not reset when the console opens.

## Repair

- Up searches from a copy of the position and, when there is no older
  command, keeps the oldest one on the line (nothing is lost; a full ring
  behaves as before).
- Opening or closing the console (`Con_ToggleConsole_f`, also reached by the
  F10 cycle) sets the search position to the newest command.

## Verification

Both native tests pass with the repair and fail without it. Not yet built into
an image or played.

## Prevention

`tests/aga_console_history_test.c` (native raw keys `0x4C`/`0x4D` with
qualifiers through `Key_Event`: recall order, Up past the oldest, Down back to
the empty line, Shift scrollback, re-running a recalled line, keypad digits)
and the open/close reset in `tests/aga_console_cycle_test.c`.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.32 (30d31a7): Up stays on the oldest command, each open starts from the newest; native raw-key tests.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Console, keyboard and mouse input (`console-input`). The console line editor, qualifier keys and the emulator key path. See [families](README.md#families).

- [AW25-04](AW25-04.md): M/N switched to the desktop, including while typing in the console
- [AW25-05](AW25-05.md): Console typed only uppercase letters and shifted digits
- [CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74](CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74.md): The console's AddItem on a person refuses an item that no actor carries and no script names
- [CONSOLE-ARGS-CAP-ROUTE-77](CONSOLE-ARGS-CAP-ROUTE-77.md): A long debug console line, such as a walked route with ten points, is refused with "Too many arguments: use debughelp" and nothing runs
- [CONSOLE-CAPS-29](CONSOLE-CAPS-29.md): FS-UAE F10 Caps Lock appears stuck
- [CONSOLE-HISTORY-ARROWS-32](CONSOLE-HISTORY-ARROWS-32.md): Console Up/Down arrows recall nothing on the maintainer's FS-UAE (Ubuntu)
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

<!-- END GENERATED CATEGORY -->
