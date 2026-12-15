# The macro library

_Last updated with AmiWind v0.0.74-dev2 (14 December 2026)._

<!-- contents start -->
## Contents

- [The layout](#the-layout)
- [The header](#the-header)
- [Running one](#running-one)
- [Quest runs](#quest-runs)
- [The seen-in-play sweep](#the-seen-in-play-sweep)
- [Adding one](#adding-one)

<!-- contents end -->

Every automated play test of AmiWind in one place, each run by its name the same way from the game's console, from
the test harness and from a test farm. The index of every entry, by type, feature, quest, register entry and last
pass, is [docs/MACROS.md](../../docs/MACROS.md) (generated). The step language is the game's own
([docs/FS-UAE-DEVELOPMENT.md](../../docs/FS-UAE-DEVELOPMENT.md), "Scripts"); the header's schema is
[macro.schema.json](macro.schema.json).

## The layout

An entry's name is its path under `tests/macros/` without the suffix, for example `smoke/in_play`. The first folder
is its type:

| Folder | What it holds |
| --- | --- |
| `gym/` | stats gym workouts and the macros they call |
| `mechanics/FEATURE/` | one mechanic each; FEATURE is the row of `docs/complete-game.json` it tests |
| `sweep/` | runs over many places or objects (a whole region, every door of a town), and the seen-in-play sweep's entries (below) |
| `quests/main/`, `quests/tribunal/`, `quests/bloodmoon/`, `quests/guilds/`, `quests/side/` | quest play, by quest line (guilds and great houses under `guilds/`) |
| `routes/` | journeys: long routes played through many mechanics |
| `regression/` | one stack per fixed regression of the register, named by its register id |
| `smoke/` | short checks and the stacks a build runs first |

A name has letters, digits, `_` and `-` between the folders, no dot, at most 57 characters, and no two entries share
their last part, so the short name of an entry is unique too.

Three formats:

- `NAME.awdbg`: a script the game runs itself: one step a line, the steps of `dbgscript` (console commands, `sleep`,
  `waitfor`, `assert`, `if` / `else` / `end`, `until`, `retry`, `call` and `on`). The header lines are comments to
  the game.
- `NAME.session`: a session of the test harness (`tools/engine_smoke.py`): either a pointer, whose header names an
  existing session file (`file:`) and, for a look book page, the page (`page:`), and which runs that file as it stands
  (never a copy of it); or the session's own lines.
- `NAME.stack`: other entries run one after another: `run NAME`, or `run NAME steps N [N ...]` for some steps of a
  journey (the run's verdict is then those steps' checks).

A macro is an `.awdbg` entry with an `args:` row: it is called by other scripts (`call gym/security_both 20 200`, its
words taking the places of `$1` to `$9`) and never run alone.

A recorded macro is an `.awdbg` entry the game wrote itself (kind `recorded`, below): its `NAME.awr` lies beside it,
the recording its steps replay. The `.awr` is text too: a line `AWR2 BYTES`, then the recording's bytes in base64,
76 characters a line. It is not an entry of its own; the checker refuses one without its macro.

## The header

Every file starts with the header: its first line is `#% macro 1`, then one `#% KEY: VALUE` a line, and it ends with
`#% end`. The keys:

| Key | Value |
| --- | --- |
| `what` | what it tests, in one plain line |
| `feature` | the row key of `docs/complete-game.json` |
| `register` | the register entries it checks (`docs/bugs/bugs.json`), or `none`; a long list may go on more lines |
| `todo` | the work items it belongs to (optional) |
| `kind` | `full-gameplay`, `waypoint-assisted`, `teleport-assisted`, `forced-target`, `debug-intervention` or `recorded` (play recorded by the game and replayed from its recording) |
| `recording` | a recorded macro's recording, `NAME.awr` beside it (the `recorded` kind only, and always there) |
| `level` | the evidence level it can reach: `A`, `B` or `C` (below) |
| `shortcuts` | every debug shortcut its steps take, or `none` (below) |
| `start` | `map ID` (the harness starts on that map), `save NAME from ENTRY` (a save another entry leaves), `title` (the title menu) or `in-play` (wherever the player stands) |
| `place` | where it acts, one line each: `map ID`, `cell "NAME"`, `region "NAME"`, `interior` or `exterior`, `base`, `tribunal` or `bloodmoon`, `local X Y Z`, `global X Y Z`, `facing DEG`, `tilt DEG`, `ref N`, `object ID`; or `anywhere` |
| `expect` | `target` (a pointer's or a stack's own checks decide), `in-play`, or conditions separated by `;` that the harness asserts after the run (`loaded; health > 0`) |
| `budget` | the time budget in seconds: the harness's limit for the run |
| `last-pass` | `unrecorded`, or the version, commit, date and run of its last pass, written by `macro_library.py record` only |
| `file`, `page` | a pointer's session file and look book page |
| `args` | a macro's words, by name (`LEVEL TRIES`) |
| `saves` | the saves it leaves for other entries |
| `status` | `draft`: listed, never run by a stack |

The places are copied from the debug HUD (`dbg hud on`), the register entry or the session's own lines, never
guessed. A first budget is the session's own wait limits plus a margin; a measured run replaces it.

### Evidence levels and shortcuts

- A: the game's internal state verified (the console's answers, the state file).
- B: actual gameplay verified: the player does it as a player would.
- C: an end-to-end playthrough verified, from the title menu; from a loaded save it is "C from that save".

The shortcuts: `teleport`, `god`, `noclip`, `vanish`, `give-items`, `set-stats`, `character-preset`, `consume`,
`mark-recall`, `kill-hostiles`, `kill`, `checkpoint` (a save loaded that the entry did not make), `journal-set`,
`force-target` (the aim or the talk forced), `waypoint` (a scripted walk), `time-set`, `fault-inject`, `calm`,
`force-cast`, `gym-workout`, `console-equip` and `unlock`. The checker finds them in the steps and refuses one that
is not declared. `dbg goto` and `dbg interact` walk by script (`waypoint`), with `tp` or `auto` also `teleport`;
`dbg interact` and `dbg autodialogue id` also turn to the target and use it (`force-target`). `dbg autodialogue` in a
conversation that is open clicks the window as a player does and is no shortcut. A shortcut on the mechanic under
test caps the entry at A (a teleport cannot prove the doors, given items cannot prove the barter), and C needs full
gameplay from the title menu or a save.

## Running one

- In the game: copy the `.awdbg` files it calls with it into `awdbg/` of the game folder (or of the remote console's
  folder) and type `dbg script run NAME` (also `dbgscript run NAME`).
- With the harness: `python3 tools/engine_smoke.py --macro NAME --out RUN ...`; or write the session with
  `python3 tools/macro_library.py session NAME --out FILE` for any tool that takes a session file (`--script FILE`).
- On a farm: `python3 tools/macro_library.py plan NAME` lists the runs of an entry or a stack as commands, with
  `{out}` for the run's folder and `{harness}` for the emulator's arguments; a run passes when every command does.

After a pass: `python3 tools/macro_library.py record NAME --version V --commit SHA --run RUN` writes its last-pass
row, and `python3 tools/macro_library.py index write` renders the index again.

## Quest runs

A quest is played as one macro per stage of the quest, on the game's own executor: the way there (`dbg goto` and
`dbg interact`), the conversation clicked as a player clicks it (`dbg autodialogue`), a fight on the way
(`dbg fightallhostiles`, `dbg autoheal`) and assertions on the journal, the items and the player's health. The first
is `quests/main/opening_seyda_to_caius`: from the census office in Seyda Neen with the package and the orders
(`dbg aw hors`), by road to Caius Cosades in Balmora, the package handed over and the Blades joined, the first orders
and the orders to see Hasphat Antabolis, all of it kept over a quicksave and its load.

Run it with the harness, then read its log with the verdict:

```
python3 tools/engine_smoke.py --macro quests/main/opening_seyda_to_caius --map seyda --out RUN [the emulator's arguments]
python3 tools/quest_ladder.py RUN/logs/console.log
```

(`python3 tools/macro_library.py plan quests/main/opening_seyda_to_caius` prints the first command for a farm.) The
verdict ends with one line, `QUEST RESULT PASS ...` (exit 0) or `QUEST RESULT FAIL rung N NAME (stage S): what
failed` (exit 1); `--json` writes the same as JSON. Above it: each stage's step time, each road leg's outcome, way
(full gameplay, waypoint-assisted or teleport-assisted), place, time, tries and fights, the dialogue entries picked,
the events the run met, and the evidence of every rung.

The quest failure ladder, in order; the first rung without its evidence is the failure's kind:

| Rung | Holds when |
| --- | --- |
| 0 | the start state is there: the character (its command's line), and the journal index and the items the stage begins with, each a completed check after the load |
| 1 | the NPC is present, enabled and in the expected cell (alive, on its map) |
| 2 | the approach is possible: every road leg reached, and the last steps up to the speaker |
| 3 | the dialogue window is open |
| 4 | the topic is offered (the topic row is there to click) |
| 5 | the INFO is picked: the topic asked and its answer's entry, every Choice row clicked |
| 6 | its script ran: the items and factions its answers change (`dbg events` lines) |
| 7 | the journal index changed to the one the master gives |
| 8 | the Journal Updated notice was shown after it |
| 9 | the state is kept over a save and its load |

How the run marks it for the verdict:

- Each stage starts with a step `echo ladder STAGE: what it does`; the road's legs with `echo ladder road: leg N of
  M, ...`. The stages and what each must show (the topics, the effects, the journal index, with the master's dialogue
  records they come from) are the quest's row in `QUESTS` of `tools/quest_ladder.py`, read from the master's data.
- `dbg events on journal quest topic item faction death` at its start, so the log holds the changes as lines.
- `on death`, `on arrest`, `on messagebox` and `on levelup` call `quests/main/stop_on_event EVENT`: a screen report
  into the log, then the run stops with the event named, read as the step it interrupted failing.
- Each command whose outcome matters is followed by a `waitfor line` on its done line and a second one, `timeout 1`,
  on the outcome wanted, so the step that fails is the one that names the outcome.

A road leg walks along the path grid within a map and teleports where the walk cannot go on (the next map, no route,
blocked); its done line says which, so a run's kind is `teleport-assisted` until a walk can cross from one map to the
next. A conversation the run did not open (a greeting forced on the player on the way) has no handler yet: the
`dialogue` event cannot have one, since the run's own `dbg interact` opens a conversation too.
`tests/test_quest_ladder.py` plays the macro's own steps against a model of the game's lines: one run passes, and the
broken ones fail at each rung.

## The seen-in-play sweep

The rows of the complete game's table (`docs/complete-game.json`) that are built but not yet seen in play are listed
in [sweep.json](sweep.json) (its schema: [sweep.schema.json](sweep.schema.json)). A row there names its entry in
`sweep/`, the place it is run at and the steps that prove it; a row without an entry yet is under `left`, with the
reason. Each entry is a harness session that:

1. starts the released test character at Seyda Neen (`dbg aw hors 0`);
2. goes to a real place of the thing from the game's data with `dbg tp id RECORD N` (the record id and its placement,
   the same reference the place row names): the view faces it and is tilted to its middle, and the console says
   where, with the map, the cell, the position and the facing;
3. starts a clip (`rec`), does the thing as a player does (`dbg interact ref REFERENCE` for the use key, a
   conversation through `dbg autodialogue`, a scroll cast with the cast button), and waits for what proves it
   (`waitfor line` on the use's outcome, the journal, an item count, a skill, the screen);
4. takes a still (`shot`) and stops the clip.

Every entry's shortcuts are declared, so each stays at evidence level A until a play without them confirms it.

To run one (32 MB of Fast RAM, as every session):

```
python3 tools/macro_library.py sweep list
python3 tools/engine_smoke.py --macro sweep/NAME --out RUN ...
python3 tools/macro_library.py sweep verdict sweep/NAME RUN
```

`python3 tools/macro_library.py plan sweep/NAME` gives both commands. The verdict reads the run folder: the listed
place, the run's own place lines (`dbg tp id: at`, `dbg tp id: facing`, the `interact: done` line), each proof step's
end in the batch traces (a `waitfor line` also needs its line in the console log), the still and the clip; its last
line is `SWEEP RESULT SEEN row ROW entry NAME` or `SWEEP RESULT NOT SEEN ...: missing ...` (exit 0 or 1). A row seen
this way is moved to seen in play with its still and clip in the gallery (`tools/complete_game.py move ROW --to seen
--gallery ID ...`), and then it leaves the list: the checker refuses a row that has moved to seen in play, a row of
the table not checked in play that is not on the list, an entry that does not exist or tests another row, a place
that is not one of the entry's place rows (the type, the game, the cell, a point, the reference and the object), a
proof that is not one of its `waitfor` or `assert` steps, and a batch step the game's executor would refuse.

## Adding one

1. Choose the folder and a name that says what it tests; read `python3 tools/macro_library.py list` first, so the
   same test is never added under a second name.
2. Write the header and the steps. To make an existing session file runnable by name, write a pointer to it. A
   strike is aimed first, at the target's centre of mass (a person's chest, so the head stays in view; a creature's
   body middle, a small one below the view looked down at), turned and tilted: `dbg aim follow NAME` keeps the view on
   it every frame, the automated fight (`dbg fight`, `dbg fightallhostiles`) and the stats gym's ring aim by
   themselves, and the harness's `face X Y Z` turns to a fixed point. The check refuses the attack pressed with no aim
   before it.
3. `python3 tools/macro_library.py check` and `python3 tools/macro_library.py index write`, then list the new file in
   `tools/release-files.json`.

### From a recording

Play is recorded as a macro in the game ([docs/GAME_RECORDER.md](../../docs/GAME_RECORDER.md), "Macros: record,
save, repeat"): `dbg recorder macro [TYPE/]NAME [feature KEY] [what TEXT]`, Ctrl+R, play (console commands typed
during it become steps where they were typed), Ctrl+R. The stop writes `awdbg/TYPE/NAME.awdbg` and
`awdbg/TYPE/NAME.awr` in the game folder. Then:

```
python3 tools/macro_library.py import GAME/awdbg/TYPE/NAME.awdbg [--type T] [--name NAME] [--feature KEY] [--replace]
```

takes both into `tests/macros/` (a mechanic into `mechanics/<feature>/`), renames the macro's own steps when the
name changes, sets its feature, its shortcuts (found in the console commands it keeps) and its level (A when a
shortcut is on its feature), checks it as every entry is checked, lists both files in `tools/release-files.json` and
writes the index again. It refuses a file that is not a recorded macro, one without its recording or its feature,
and a name already taken (`--replace` replaces an earlier import of the same name).

The game writes the header and the place rows; they are never typed. The checker holds a recorded macro to its
recording: the `recording` row names the `.awr` beside it, the `.awr` is there, readable and within the release's
1 MiB for a text file, the place rows (map, local position, facing and tilt at least) are those the recording holds
for its start, and its steps are the recorder's: `dbg recorder begin`, the stretches `dbg recorder frames NAME A B`
one after another from frame 0 to the recording's last, `dbg recorder end`, each with its `waitfor` line, and the
console commands between them, which may be edited. `mechanics/tooling/recorded_sample` is a format sample written by
the recorder's own code from a test fixture (`tests/aga_macro_test.c`); it holds no save, so it runs only as
`dbg recorder repeat mechanics/tooling/recorded_sample here`.

The checker refuses a file without a valid header, a step the game would refuse (the executor's own rules, the
parts of 64 steps and the blocks included), a console line no command, debug word or Morrowind console function of
the tree knows, a reference to an entry, file, save or look book page that does not exist, a load of a save made
nowhere before it, an undeclared shortcut, a level the shortcuts rule out, a name or short name twice, and two
entries that run the same test. Every session file of `tests/sessions/` and every look book session page has its
entry. `tests/test_macro_library.py` runs the check in the gate.
