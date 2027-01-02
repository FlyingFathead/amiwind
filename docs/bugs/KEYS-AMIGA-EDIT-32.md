# KEYS-AMIGA-EDIT-32: Amiga Del arrived as F11; FS-UAE sent Home/End as keypad ( and Help

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 17 October 2026, in v0.0.42-dev1 |
| Last checked | 8 October 2026, in v0.0.32-dev, a report (time not recorded) |
| Status reason | Fixed in v0.0.32; no check of the fix is recorded as a step of its own. The account written at the time stands in the status text, on this page. |
| Filed | By the developer, on 8 October 2026, time not recorded, in v0.0.32-dev1 |
| Closed | By someone not recorded, on 17 October 2026, time not recorded, in v0.0.42-dev1; the maintainer's approval not recorded; fixed |
| Where | engine raw-key table (keys.c) and FS-UAE presets: Del, Home, End |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 8 October 2026, in v0.0.32-dev |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.32 |
| Severity | medium: Delete never worked and Home or End did nothing in FS-UAE; present in every earlier version. |
| Family | Console, keyboard and mouse input (`console-input`) |

<!-- END GENERATED FACTS -->

_Last updated with AmiWind v0.0.42-dev1 (17 October 2026)._

## Status: 8 October 2026

Open: fixed in source on the console-terminal branch, not yet packaged. Present
in every earlier version. The FS-UAE Insert key (below) is not changed.

## Symptom

Found while adding terminal line editing to the console:

- The Amiga Del key (raw 0x46) reached the game as F11. The controls menu,
  which documents "Delete or Backspace clears the action's keys", and anything
  else that waits for Delete never saw it.
- In FS-UAE 3.1.66 (Linux, AmiWind preset, `aw_input_trace 1`), a PC keyboard's
  Home arrives as raw 90 (0x5A, keypad `(`, qualifier 256) and End as raw 95
  (0x5F, Help, read as Pause: "PAUSE is unbound"). The Home/End actions of the
  world map, gallery, fog and audio sliders and the console therefore never
  received them in FS-UAE.
- Insert arrives as raw 43 (0x2B, the key left of Return), which the game reads
  as Enter: pressing Insert in the console runs the line.

## Where

`engine/aga/src/keys.c` (`Key_AmigaRaw`) and the FS-UAE presets
(`resources/emulators/AmiWind-v<version>-FS-UAE.fs-uae`,
`tools/AmiWind-FS-UAE-launcher.py`). WinUAE's mapping of PC Home/End/Insert
has not been measured.

## How it happened

The raw-key table put K_F11 at 0x46 (there is no F11 on an Amiga keyboard and
nothing is bound to it). Home/End were read only from raw 0x70/0x71, the codes
of PC-style Amiga keyboards; FS-UAE has no action that sends those codes and
maps the PC keys to keypad `(` and Help.

## Why it was not caught

No test or emulator run pressed Del, Home or End.

## Reproduction

FS-UAE, AmiWind dev1 preset, console, `aw_input_trace 1`, then Home, End,
Delete, Insert: raw 90/218, 95/223, 70/198, 43/171.

## Repair

- `Key_AmigaRaw`: 0x46 is K_DEL.
- FS-UAE presets: `keyboard_key_home = action_key_6a` and
  `keyboard_key_end = action_key_6c` (FS-UAE's unused-key actions, as
  already done for Page Up/Down with 0x68/0x69); `Key_AmigaRaw` reads
  0x6A/0x6C as Home/End. Raw 0x70/0x71 still work.
- Insert: not changed (0x2B as Enter is kept); documented in KEYMAPS.

## Verification

Native: `tests/aga_console_history_test.c` checks the table entries and
drives Del, Home and End through `Key_Event`; `tests/test_fsuae_keyboard_ports.py`
checks the preset lines. FS-UAE with the rebuilt engine: see the journal.

## Prevention

The two tests above.

<!-- BEGIN GENERATED ACCOUNT: edit docs/bugs/bugs.json or its archive file, then run tools/bug_register.py render -->
**The account written at the time** (the status text, in full):

Fixed in v0.0.32 (c2c0a3e): Amiga Del is Delete, FS-UAE presets send Home/End; tests/aga_console_history_test.c, tests/test_fsuae_keyboard_ports.py; FS-UAE checked.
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
- [MAP-VIEW-SWITCH-28](MAP-VIEW-SWITCH-28.md): Mouse cannot switch DEBUG / IN-GAME map views
- [NAME-ENTRY-KEYS-SLOW-LOW-FPS-79](NAME-ENTRY-KEYS-SLOW-LOW-FPS-79.md): On a slow machine each letter of the character's name takes most of a second to appear
- [UI-MAP-CLICK-DRAGS-SCREEN-36](UI-MAP-CLICK-DRAGS-SCREEN-36.md): A click on the game screen with the Amiga qualifier (held, or latched by a crashed program) drags the game screen down and reveals the AmigaDOS screen behind it
- [VIEW-PITCH-CENTER-29](VIEW-PITCH-CENTER-29.md): Legacy automatic pitch centering during free-look

<!-- END GENERATED CATEGORY -->
