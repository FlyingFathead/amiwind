# CONSOLE-SET-UNKNOWN-69: The console refuses the original's Set line (Set NAME to VALUE) as an unknown command

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 9 December 2026, in v0.0.72 |
| Last checked | 27 November 2026, in v0.0.69-dev7, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.69-dev7 (10 releases); the last look: first noticed, 27 November 2026. |
| Filed | By someone not recorded, on 27 November 2026, time not recorded, in v0.0.69-dev7 |
| Closed | Not closed |
| Where | The console's original-game command route |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 27 November 2026, in v0.0.69-dev7 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.69-dev7 (last seen) |
| Severity | low: A check or a tester cannot set a quest variable or the time of day by the original's console line; a debug command does the same. |
| Family | Console, keyboard and mouse input (`console-input`) |
| Feature | MWScript functions (`mwscript-functions`) |
| Playtest version | v0.0.69-dev7 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED CATEGORY: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

## Possibly related

Entries that are probably the same fault seen another way, or that may share its cause; each keeps its own timeline. One listed here as fixed or closed may have come back: read its history and check its guard before calling this one new.

- Possibly related: [CONSOLE-ADDITEM-PLACED-CONTAINER-69](CONSOLE-ADDITEM-PLACED-CONTAINER-69.md) (open): The console's AddItem on a placed container named by its id adds nothing, so a container such as Fargoth's hiding place cannot be filled by hand for a check. Why: Both are console commands of the original that do not work yet; both were found while stepping the Fargoth hiding place quest from the console.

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

- [MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69](MWSCRIPT-TIME-GLOBALS-NOT-CLOCK-69.md): The scripts' time of day and date never follow the game clock, so night events such as Fargoth's walk to his hiding place never start

<!-- END GENERATED CATEGORY -->
