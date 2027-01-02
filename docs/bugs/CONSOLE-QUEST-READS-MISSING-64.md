# CONSOLE-QUEST-READS-MISSING-64: The console does not take the original journal and faction commands, so quest endings and expulsion cannot be read back

<!-- BEGIN GENERATED FACTS: edit docs/bugs/bugs.json, then run tools/bug_register.py render -->

| Fact | Value |
| --- | --- |
| Status | Unknown (stale), since 19 November 2026, in v0.0.67 |
| Last checked | 11 November 2026, in v0.0.64-dev4, a report (time not recorded) |
| Status reason | Not seen or checked since v0.0.64-dev4 (15 releases); the last look: first noticed, 11 November 2026. Its last fix step: shipped, v0.0.66 (8c6bbc2ac2), 17 November 2026. |
| Filed | By a build check, on 11 November 2026, time not recorded, in v0.0.64 |
| Closed | Not closed |
| Where | the console command table and the dbg mwscript call list |
| Map | not recorded |
| Coordinates | not recorded |
| First noticed | 11 November 2026, in v0.0.64-dev4 |
| Reproduction | always |
| Duplicate of | no |
| Persists in | v0.0.64-dev4 (last seen) |
| Severity | medium: Quest and faction states can be set through the scripting call route, but not read back, so the in-game checks of quest endings and expulsion cannot be measured |
| Family | Console, keyboard and mouse input (`console-input`) |
| Feature | MWScript functions (`mwscript-functions`) |
| Playtest version | v0.0.64-dev4 |
| From commit | source unknown, engine unknown, CHIM world unknown |
| CHIM engine version | CHIM 0.2.2, engine unknown, world format 0.11 |
| Unknown because | the build receipt does not record source commit, engine commit, world commit |

<!-- END GENERATED FACTS -->

<!-- BEGIN GENERATED TIMELINE: edit docs/bugs/bugs.json (bug_register.py step, note, report), then run tools/bug_register.py render -->

## Timeline

Closure steps (how this bug was closed, [the schema](README.md#closure)):

| Stage | Who | Where | When | How | Why |
| --- | --- | --- | --- | --- | --- |
| fixed in source | a commit | v0.0.66 (b685ca0ee4) | 2026-11-11 | commit b685ca0ee4 of 2026-11-11, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.66 | the commit that carries the fix of this entry (its message names the entry) |
| shipped | the v0.0.66 release | v0.0.66 (8c6bbc2ac2) | 2026-11-17 | the pushed v0.0.66 release is the tree of 8c6bbc2ac2, which holds the fix commit b685ca0ee4 (git merge-base --is-ancestor) | A pushed release holds the fix; it stays open until a check in play confirms it. |

Dated events, oldest first, from the entry's own data (first noticed, reports, history, closure steps, returns, the fix, a deferral):

- 2026-11-11: reported in v0.0.64-dev4
- 2026-11-11: fixed in source: a commit, v0.0.66 (b685ca0ee4); commit b685ca0ee4 of 2026-11-11, in the history of the development line at a52ca365c6; the first pushed snapshot that holds it is v0.0.66: the commit that carries the fix of this entry (its message names the entry)
- 2026-11-17: shipped: the v0.0.66 release, v0.0.66 (8c6bbc2ac2); the pushed v0.0.66 release is the tree of 8c6bbc2ac2, which holds the fix commit b685ca0ee4 (git merge-base --is-ancestor): A pushed release holds the fix; it stays open until a check in play confirms it.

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
- [CONSOLE-PAGER-KEYS-TERMINAL-73](CONSOLE-PAGER-KEYS-TERMINAL-73.md): In the default console mode the help window does not scroll and a paged listing ignores Enter and q (q is typed into the input line)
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

- [FACTION-STATS-PAGE-64](FACTION-STATS-PAGE-64.md): The stats page shows no factions, ranks, reputation or bounty

<!-- END GENERATED CATEGORY -->
