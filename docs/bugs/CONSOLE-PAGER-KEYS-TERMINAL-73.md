# CONSOLE-PAGER-KEYS-TERMINAL-73: In the default console mode the help window does not scroll and a paged listing ignores Enter and q (q is typed into the input line)

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Fixed, since 18 December 2026, in v0.0.75-dev2 |
| Last checked | 13 December 2026, in v0.0.73-dev9, in play, the fault not seen (time not recorded) |
| Status reason | The fix is confirmed: confirmed in play, v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e), 13 December 2026. |
| Filed | By a worker, on 11 December 2026 at 03:39 UTC, in v0.0.73-dev3 |
| Closed | By the developer, on 18 December 2026 at 12:14 UTC, in v0.0.75-dev2; approved by the maintainer; fixed (11e434e, gate 17781) |
| Where | the debug console with the terminal line editor on (aw_console_mode 1, the default): the help window (dbg help win) and the paged command list |
| Map | `balmora` (exterior, the base game; map file `maps/balmora-chim.chim`) |
| Coordinates | global -21319 -18232 1214; local -210 -1486 303; facing E 090, tilt P:0; cell Balmora; from a session report |
| First noticed | 11 December 2026, in v0.0.73-dev3 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | fixed in v0.0.73-dev4 |
| Severity | medium: the help window cannot be scrolled past its first screen and a long listing cannot be paged or stopped from the keyboard |
| Family | Console, keyboard and mouse input (`console-input`) |
| Feature | The Toolkit and the project's tools (`tooling`) |
| Fix commit | `909ef313` |
| Planning item | `DBG-HELP-WINDOW-73` |
| Playtest version | v0.0.73-helpwin gate 17780 engine |
| From commit | source e03c44b, engine e03c44b, CHIM world 6cd8f28 |
| CHIM engine version | CHIM unknown, engine e03c44b, world format unknown |
| Unknown because | a gate-built engine run in place of the image's own; the image's CHIM fields were not read |
| Platform or emulator | fs-uae |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a gated commit | v0.0.73-dev4 (909ef313, after v0.0.73-dev3) | 2026-12-11 | gate 17781 | The console help window and a paged listing now take their keys before the line editor in both console editing modes, and Shift, Ctrl or Alt alone no longer end a waiting listing. |
| shipped | the v0.0.73-dev4 snapshot build | v0.0.73-dev4 (3cbaec7ae, build 2026_12_11_v0.0.73-dev4_full-v0.0.73-dev4_3cbaec7) | 2026-12-11 15:32 +0200 | the delivered build's commit 3cbaec7ae holds the fix commit 909ef313 (in its git history); it is the first delivered build that does | a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it |
| confirmed in play | a test session in the emulator | v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e) | 2026-12-13 | A session in the default console mode opened the help window and scrolled it: Down moved one row, Shift+Down one page, the mouse wheel two rows, and Esc closed it; then the paged command list advanced a page on each Enter and q stopped it with its stopped line, leaving the input line empty. | In the default console mode the help window now scrolls and a paged listing takes Enter and q, with q no longer typed into the input line. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-12-11: reported in v0.0.73-dev3
- 2026-12-11: fixed in source: a gated commit, v0.0.73-dev4 (909ef313, after v0.0.73-dev3); gate 17781: The console help window and a paged listing now take their keys before the line editor in both console editing modes, and Shift, Ctrl or Alt alone no longer end a waiting listing.
- 2026-12-11 15:32 +0200: shipped: the v0.0.73-dev4 snapshot build, v0.0.73-dev4 (3cbaec7ae, build 2026_12_11_v0.0.73-dev4_full-v0.0.73-dev4_3cbaec7); the delivered build's commit 3cbaec7ae holds the fix commit 909ef313 (in its git history); it is the first delivered build that does: a numbered build that the master builder passed and the delivery checked holds the fix; it stays fixed internally until a check in play, by the maintainer or by a test confirms it
- 2026-12-13: confirmed in play: a test session in the emulator, v0.0.73-dev9 (11e434eda, build 2026_12_13_v0.0.73-dev9_full-v0.0.73-dev9_11e434e); A session in the default console mode opened the help window and scrolled it: Down moved one row, Shift+Down one page, the mouse wheel two rows, and Esc closed it; then the paged command list advanced a page on each Enter and q stopped it with its stopped line, leaving the input line empty.: In the default console mode the help window now scrolls and a paged listing takes Enter and q, with q no longer typed into the input line.

<!-- END GENERATED TIMELINE -->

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

- [CONSOLE-UP-FRAME-RATE-LOW-73](CONSOLE-UP-FRAME-RATE-LOW-73.md): With the console open over the game every sampled frame time is at its 100 ms limit, against 14 to 28 ms in play
- [DBG-HELP-PAGER-TITLE-SPLIT-67](DBG-HELP-PAGER-TITLE-SPLIT-67.md): The debug command list can end a page on a group's title, its separator line opening the next page

<!-- END GENERATED CATEGORY -->
