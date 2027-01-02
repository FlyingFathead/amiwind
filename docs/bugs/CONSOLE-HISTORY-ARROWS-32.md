# CONSOLE-HISTORY-ARROWS-32: Console Up/Down arrows recall nothing on the maintainer's FS-UAE (Ubuntu)

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 10 November 2026, in v0.0.64-dev3 |
| Last checked | 7 November 2026, in v0.0.61, a report (time not recorded) |
| Status reason | Fixed in v0.0.63; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the maintainer, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | By someone not recorded, on 10 November 2026, time not recorded, in v0.0.64-dev3; the maintainer's approval not recorded; fixed |
| Reopened | &bull; 7 November 2026, time not recorded, version v0.0.61 |
| Where | Console Up/Down history on the maintainer's FS-UAE (Ubuntu) |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev1 |
| Reproduction | unknown |
| Duplicate of | no |
| Persists in | fixed in v0.0.63 |
| Severity | medium: Regressed in v0.0.61 (was low): Console history recall seems dead for one owner setup; not reproduced. |
| Family | Console, keyboard and mouse input (`console-input`) |
| Regression guard | No guard recorded: no look book page and no REGRESSION marker names it |
| Regression window | Came back between v0.0.53 (commit not recorded) and v0.0.61 (commit not recorded) |
| Playtest version | v0.0.32-dev1 |
| From commit | source and engine 978475d |
| CHIM engine version | none: legacy engine |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Sightings, oldest first (filed, noticed, seen again, closed, came back; the place as the debug HUD showed it and what was clicked on):

| When | Version | Kind | Build or commit | Map | Coordinates | Clicked on | Who | Note |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-10-08 | v0.0.32-dev1 | filed | - | - | - | - | the maintainer | - |
| 2026-10-08 | v0.0.32-dev1 | noticed | v0.0.32-dev1 | - | - | - | maintainer | - |
| 2026-10-19 15:30 +0300 | v0.0.44-dev1 | seen again | - | - | - | - | - | maintainer: still no Up/Down console history; wants at least 10 previous commands like bash, least memory possible |
| 2026-11-07 | v0.0.61 | came back | not recorded | - | - | - | someone not recorded | Came back between v0.0.53 (commit not recorded) and v0.0.61 (commit not recorded). |
| 2026-11-10 | v0.0.64-dev3 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |
| unknown | v0.0.53 | fixed | - | - | - | - | someone not recorded | fixed; the maintainer's approval not recorded |

Reopened, oldest first (each return, with its regression window: the cause lies between the closing's commit and the commit it was seen at):

| n | When | Version | Window | Where | What |
| --- | --- | --- | --- | --- | --- |
| 1 | 7 November 2026, time not recorded | v0.0.61 | Came back between v0.0.53 (commit not recorded) and v0.0.61 (commit not recorded) | not recorded | Seen again on the v0.0.61 release image in FS-UAE: the arrow keys only move the mouse pointer, in every menu, the main menu included; they used to browse the menus (INVENTORY-ARROWS-SCROLL-62). |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-10-08: reported in v0.0.32-dev1
- 2026-10-08: CONSOLE-HISTORY-ARROWS-32: the maintainer trace shows the arrows arriving: The maintainer's `aw_input_trace 1` on dev1: Up and Down reach the game as raw 76 and 77 with qualifier 32768 (mouse grabbed).
- 2026-10-08: CONSOLE-HISTORY-EMPTY-32: Up past the oldest command sticks on an empty line: Found during CONSOLE-HISTORY-ARROWS-32, inherited from Quake's `Key_Console`: Up past the oldest command jumped to an empty slot and stayed there until Down, and ...
- 2026-10-19 15:30 +0300: seen again in v0.0.44-dev1: maintainer: still no Up/Down console history; wants at least 10 previous commands like bash, least memory possible
- 2026-11-07: came back in v0.0.61 (fixed in v0.0.53 before): Seen again on the v0.0.61 release image in FS-UAE: the arrow keys only move the mouse pointer, in every menu, the main menu included; they used to browse the menus (INVENTORY-ARROWS-SCROLL-62).

<!-- END GENERATED TIMELINE -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

<!-- contents start -->
## Contents

- [Timeline](#timeline)
- [Status: 8 October 2026](#status-8-october-2026)
- [Symptom](#symptom)
- [Where](#where)
- [How it happened](#how-it-happened)
- [Why it was not caught](#why-it-was-not-caught)
- [Reproduction](#reproduction)
- [Repair](#repair)
- [Verification](#verification)
- [Prevention](#prevention)
- [Bugs in the same category](#bugs-in-the-same-category)

<!-- contents end -->

## Status: 8 October 2026

Open. Reported on v0.0.32-dev1. The arrows reach the game on the maintainer's
machine; the most likely cause is the engine defect
[CONSOLE-HISTORY-EMPTY-32](CONSOLE-HISTORY-EMPTY-32.md), fixed in source and
not yet in a build the maintainer has played.

## Symptom

Maintainer, v0.0.32-dev1, FS-UAE on Ubuntu 24.04 with a real keyboard: in the
console, the Up and Down arrows do nothing (no history recall, nothing else
visible). Keypad 8 and 2 type digits with Num Lock on or off. The maintainer
remembers the history working a few versions earlier, when playing in WinUAE.

## Where

Unknown. Candidates: the emulator or host input path (the arrows never reach
the Amiga as raw keys), or a console state not covered below.

Ruled out by reading and by test:

- The engine's key path is unchanged since v0.0.31: `keys.c`, `in_amiga.c`,
  `sys_amiga.c` and `vid_amiga.c` are identical between v0.0.31 and the dev1
  source; `console.c` differs only by the REMOTE-CONSOLE-APPEND-31 seek.
- The shipped FS-UAE preset and both launchers are identical between v0.0.31
  and dev1 apart from the version and image name; the preset sets
  `joystick_port_1 = none` (no keyboard joystick) and maps only Page Up and
  Page Down.
- The Amiga keypad has no cursor keys: raw `0x3E` and `0x1E` are the digits 8
  and 2 in every version, so keypad digits are expected.

## How it happened

Not proven. The maintainer's `aw_input_trace 1` on dev1 (FS-UAE, mouse grabbed)
shows the keys arriving: `Input raw 77 qualifier 32768` / `205` for Down and
`76` / `204` for Up, after the `196` release of the Return that enabled the
trace. Qualifier 32768 is `IEQUALIFIER_RELATIVEMOUSE`; the engine reads only
the Shift, Caps Lock, Ctrl and Alt bits, so it does not change the key.

With the code in dev1, one Up too many (more Ups than commands typed in this
session) leaves an empty line, and from then on every Up stays empty, also
after closing and reopening the console, until a command is entered
(CONSOLE-HISTORY-EMPTY-32). With a few commands and a quick double Up this
looks exactly like "the arrows do nothing".

A keyboard joystick gives the same complaint by another route: with
`joystick_port_1 = keyboard`, or the line missing (FS-UAE's `auto` then falls
back to keyboard emulation), FS-UAE uses the cursor keys and Right Ctrl/Right
Alt as the joystick and the game never sees them (no trace line). The maintainer's
trace rules this out for his machine.

## Why it was not caught

The console history had no test; the dev1 smoke route did not press the
arrows in the console.

## Reproduction

Tried on 8 October 2026 in FS-UAE 3.1.66 on Linux (Docker, Xvfb, keys sent
through the X server), JIT on, fresh writable copies of the delivered dev1
disks:

- With the exact preset the playtest launcher writes (template plus ROM and
  disks): main-menu console, `aw_input_trace 1`, `echo alpha`, Up, Up:
  `Input raw 76 qualifier 0` and `204` (release) are logged, and the line
  shows `aw_input_trace 1`, then `echo alpha`.
- In the ship after a new game and in Vivec Arena after `dbg tp vivec_arena`,
  half and full console: Up recalls the last and the previous command.
- The dev2 smoke test (same emulator) also recalled history with Up and Down.

Second round, same day:

- The maintainer's key order (Return, Down x4 with one repeated press, Up, Down)
  with qualifier 32768, made by clicking into the window and moving the mouse
  first: the trace matches the maintainer's line for line, and Up recalls the last
  command.
- Same disks with the FS-UAE preset changed, one change each: without the
  `joystick_port_1` line (log: `configuring joystick port 1 (auto)`, `could
  not auto-configure joystick,using keyboard emulation`) and with
  `joystick_port_1 = keyboard`: Up and Down produce no trace line and the
  line stays empty. The FS-UAE F12 menu then shows `[J] KEYBOARD` under
  Input options instead of `[X] NO HOST DEVICE`.
- A `Host.fs-uae` with `joystick_port_1 = keyboard` next to the shipped
  preset: the log marks it `(ignored)`; the preset's `none` wins.

Seen on the way: closing the console after a history walk
and reopening it continued the walk from where it stopped, and Up past the
oldest command showed an empty line that stayed empty; both are
[CONSOLE-HISTORY-EMPTY-32](CONSOLE-HISTORY-EMPTY-32.md).

## Repair

The engine repair is CONSOLE-HISTORY-EMPTY-32 (Up keeps the oldest command;
each opening of the console starts from the newest). Nothing else changed for
this report. Diagnostic already in the engine (see [KEYMAPS](../KEYMAPS.md)):
in the console, `aw_input_trace 1`, press Up and Down, then
`aw_input_trace 0`.

- `Input raw 76` (Up) and `Input raw 77` (Down) lines appear: the keys reach
  the game; report the qualifier numbers and what the edit line shows.
- No such line: the emulator or host takes the arrows before the Amiga sees
  them. Check the FS-UAE version, that the game was started with the AmiWind
  preset (`RUN-FS-UAE.sh` or the launcher), and that no FS-UAE host settings
  file or FS-UAE Launcher input setting puts a keyboard joystick (cursor keys)
  on a joystick port.

## Verification

Maintainer trace received (keys arrive). Pending: the maintainer checks Up and Down on
the next build that contains the CONSOLE-HISTORY-EMPTY-32 repair.

## Prevention

`tests/aga_console_history_test.c` drives Up and Down as native raw keys and
qualifiers through `Key_Event` into the console history, with the default
`+forward`/`+back` bindings on the arrows, and replays the maintainer's trace
with qualifier 32768. `tests/test_fsuae_keyboard_ports.py` keeps
`joystick_port_1 = none` in every shipped FS-UAE configuration.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.63. Seen working in play in the v0.0.63 release check (round two, FS-UAE at 32 MB Fast, the released image): Up and Down recall the typed commands and run them again.
<!-- END GENERATED ACCOUNT -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Bugs in the same category

Family: Console, keyboard and mouse input (`console-input`). The console line editor, qualifier keys and the emulator key path. See [families](README.md#families).

- [AW25-04](AW25-04.md): M/N switched to the desktop, including while typing in the console
- [AW25-05](AW25-05.md): Console typed only uppercase letters and shifted digits
- [CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74](CONSOLE-ADDITEM-ACTOR-UNLISTED-ITEM-74.md): The console's AddItem on a person refuses an item that no actor carries and no script names
- [CONSOLE-ARGS-CAP-ROUTE-77](CONSOLE-ARGS-CAP-ROUTE-77.md): A long debug console line, such as a walked route with ten points, is refused with "Too many arguments: use debughelp" and nothing runs
- [CONSOLE-CAPS-29](CONSOLE-CAPS-29.md): FS-UAE F10 Caps Lock appears stuck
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

- [INVENTORY-ARROWS-SCROLL-62](INVENTORY-ARROWS-SCROLL-62.md): The arrow keys do not move through any list window: dialogue topics, bartering, the inventory, containers and spells

<!-- END GENERATED CATEGORY -->
