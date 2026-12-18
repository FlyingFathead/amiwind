# The macro library

_Last updated with AmiWind v0.0.74 (18 December 2026)._

<!-- contents start -->
## Contents

- [The layout](#the-layout)
- [The header](#the-header)
  - [Evidence levels and shortcuts](#evidence-levels-and-shortcuts)
- [Running one](#running-one)
  - [Pictures and a log from the run itself](#pictures-and-a-log-from-the-run-itself)
  - [Reading a batch of runs](#reading-a-batch-of-runs)
- [Quest runs](#quest-runs)
- [Tries and outcomes](#tries-and-outcomes)
- [The seen-in-play sweep](#the-seen-in-play-sweep)
- [The claims list and the checks of each row](#the-claims-list-and-the-checks-of-each-row)
- [Adding one](#adding-one)
  - [From a recording](#from-a-recording)

<!-- contents end -->

Every automated play test of AmiWind in one place, each run by its name the same way from the game's console, from
the test harness and from a test farm. The index of every entry, by type, feature, quest, register entry, last try
and last pass, is [docs/MACROS.md](../../docs/MACROS.md) (generated); each quest's tries and outcome tree are in
[docs/macros/](../../docs/macros/README.md). The step language is the game's own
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
| `place` | where it acts, one line each: `map ID`, `cell "NAME"`, `region "NAME"`, `interior` or `exterior`, `base`, `tribunal` or `bloodmoon`, `local X Y Z`, `global X Y Z`, `facing DEG`, `tilt DEG`, `ref N`, `object ID`; or `anywhere`. The map ID is the name the build ships the place under: a room's is the builder's own name for it (`tools/mwscript/rooms.py`, the name the image's `cell-numbers.json` lists; a room a town lists keeps the town's name, `vpi011` for the Library of Vivec), never the batch name `config/room-batches.json` gives it; `tests/test_quest_macro_maps.py` checks every quest macro's |
| `expect` | `target` (a pointer's or a stack's own checks decide), `in-play`, or conditions separated by `;` that the harness asserts after the run (`loaded; health > 0`) |
| `budget` | the time budget in seconds: the harness's limit for the run |
| `last-pass` | `unrecorded`, or the version, commit, date and run of its last pass: its last PASS try of the tries ledger, written by `macro_library.py try` only (below) |
| `file`, `page` | a pointer's session file and look book page |
| `args` | a macro's words, by name (`LEVEL TRIES`) |
| `saves` | the saves it leaves for other entries |
| `status` | `draft`: listed, never run by a stack |
| `notify` | `done`, `stuck` or both (`done, stuck`): when the session ends, the harness sends the maintainer a notice of the run (each batch's and script's end line, the `dbg screenshot` lines with their places, the shots and logs the game wrote, the last still); `stuck` alone only when a step timed out or hung. Optional; it changes nothing in play |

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
- From a waypoint save: an entry with `start: save NAME from ENTRY` runs on the saves a run of ENTRY kept. ENTRY's
  run keeps them with `--saves-out` (the plan adds it to an entry with a `saves` row): the game's `id1/saves` as the
  run left it, in `RUN/saves`. The next run takes them with `--saves-in RUN/saves` (the plan writes `{saves}` for that
  folder): they go into the play copy before the boot, and the session loads the quicksave (slot 0) of the character
  whose folder has the highest number, as the Load game menu picks one (`aw_quickload pXXXXXXXX 0`, then `Game
  restored` and the load awaited) before the script runs. `macro_library.py session NAME --saves DIR` writes that
  session. A run of ENTRY that wrote no quicksave leaves no waypoint: the session refuses it.

After every run, passed or not: `python3 tools/macro_library.py try NAME RUN --version V --commit SHA` records the
try from the run folder (below, "Tries and outcomes"); after a pass it also writes the entry's last-pass row, and it
renders the index and the quest pages again.

### Pictures and a log from the run itself

A macro can take its own pictures and keep its own console log, without the harness: `dbg screenshot [NAME]` writes the
frame as `shots/NAME.pcx` (or the next free `shots/shotNNNN.pcx`) in the game folder and prints one line with the
file and its place (map id, interior or exterior, base game, Tribunal or Bloodmoon, cell, region, global and local XYZ,
facing, tilt, game time and the clicked object); `dbg logtofile NAME` keeps the console's lines in `logs/NAME.log` and
puts the shots in `shots/NAME/`, and a second NAME starts the next segment
([Shots and console logs](../../docs/FS-UAE-DEVELOPMENT.md#shots-and-console-logs)). Neither is a shortcut: they change
nothing in play. For example, a picture at each stage of a walk, one log a stage:

```
dbg logtofile stage-1
dbg goto fargoth walk path
waitfor line "goto: done" timeout 600
dbg screenshot at-fargoth
dbg logtofile stage-2
dbg interact fargoth
waitfor screen dialogue timeout 30
dbg screenshot
dbg logtofile off
```

### Reading a batch of runs

`python3 tools/playthrough_report.py RUN [RUN ...] --out SUMMARY.txt` reads any number of run folders (or a folder
that holds them) into one summary, and writes a CSV of the same rows beside it (`--csv FILE` names it; `--json` prints
the rows). Each macro a run played is one row: passed, failed or stalled (it never ended, or a step hung). For each one
that did not pass, the row names the step (its number, its batch, the entry's line it came from), the line it waited
for, what the game saw instead, the last place the game printed before it (map, cell, local point, facing and tilt),
the place rows of the macro that step belongs to, the still nearest in time and the game's own lines around the step.
Every row, passed or not, also lists what happened during it (the column `happened`, one line each): what ended each
rest (its `rest: ended:` line, [RESTING.md](../../docs/RESTING.md#how-each-rest-ended)) and, with `dbg events on box
dialogue attack`, every message box or notice with who raised it and the button pressed, every dialogue window with
its opener, greeting, topics and choices, and every fight started on the player with its cause and placer. The quest
ladder lists the same for each stage (`happened in stage S: ...`, and `happened` in its JSON), and a level-up stage
that fails counts its rests by what ended them; a try keeps them in its `happened` field.
A gym end line that breaks its station's rule fails the row even when the script completed: Marksman's uses equal
the hits, one Acrobatics use per jump and per landing that cost health without a knockdown, one use of the spell's
school per success. The summary also names the gym logs a run wrote (for `tools/gym_reference.py check`) and, for a
quest entry, the quest ladder's verdict. It exits 0 when every row passed, 1 otherwise, 2 when no run was found.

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
verdict ends with one line, `QUEST RESULT PASS ...` (exit 0), `QUEST RESULT FAIL rung N NAME (stage S): what
failed` (exit 1) or `QUEST RESULT INTERVENED (not a played pass): ...` (exit 3: every rung has its evidence, but some
only through a declared intervention inside the ladder, each row of them marked `INTERVENED`, never `yes`); `--json`
writes the same as JSON. Above it: each stage's step time, each road leg's outcome, way
(full gameplay, waypoint-assisted or teleport-assisted), place, time, tries and fights, the dialogue entries picked,
the events the run met, and the evidence of every rung.

The quest failure ladder, in order; the first rung without its evidence is the failure's kind:

| Rung | Holds when |
| --- | --- |
| 0 | the start state is there: the character (its command's line), and the journal index and the items the stage begins with, each a completed check after the load |
| 1 | the NPC (or the item) is present, enabled and in the expected cell (alive, on its map) |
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
- `dbg events on journal quest topic item faction death box dialogue attack` at its start, so the log holds the
  changes as lines, and every message box, dialogue window and attack on the player with who or what caused it.
- `on death`, `on arrest`, `on messagebox` and `on levelup` call `quests/main/stop_on_event EVENT`: a screen report
  into the log, then the run stops with the event named, read as the step it interrupted failing.
- Each command whose outcome matters is followed by a `waitfor line` on its done line and a second one, `timeout 1`,
  on the outcome wanted, so the step that fails is the one that names the outcome. The two stay in one part: the
  executor runs a script in parts of 64 steps, and a line wait sees only the lines printed while the step before it
  and itself ran, in its own part, so a second wait that opened the next part would never see its line. Where the cut
  falls between them, the step waits once, on the outcome (the checker refuses a line wait that opens a part after a
  command or a line wait).

A road leg walks along the path grid within a map and teleports where the walk cannot go on (the next map, no route,
blocked); its done line says which, so a run's kind is `teleport-assisted` until a walk can cross from one map to the
next. A leg through a load door ends by its scene: `until map M tries 4` round the walk and the use, each try
waiting `sleep 1` and `waitfor loaded` after the use's done line, then `waitfor loaded` and `waitfor map M` after
the block. A single use of a load door (an arrival through it) waits the same `sleep 1` and `waitfor loaded` after
its done line, then asserts the map. A use whose watch ended before the door's load began says `nothing happened`
while the door took the player through; ended by that line alone, the next try used the door again from the other
side. The ladder's road and arrival judges count such a use as the door used, seen by the scene, and name it in
their evidence.
A conversation the run did not open (a greeting forced on the player on the way) has no handler yet: the
`dialogue` event cannot have one, since the run's own `dbg interact` opens a conversation too.
`tests/test_quest_ladder.py` plays the macro's own steps against a model of the game's lines: one run passes, and the
broken ones fail at each rung.

The same opening, cut at its rungs, is `quests/main/opening_chain_to_hasphat`: a chain of `call`s to segments of at
most 64 steps each (`seg_start`, `seg_road_leg` once a leg with its number, post and words, `seg_caius_door`,
`seg_caius_report`, `seg_caius_orders`, `seg_kept`), each holding the opening's own lines, so a failure names the
segment as well as the rung. It goes one rung further: `seg_hasphat_favor` goes from Caius's house to Hasphat
Antabolis in the Balmora Fighters Guild (stage `guild`, a road of one leg), asks his favor and waits for the
journal's index 5 of `A1_2_AntabolisInformant` (stage `favor`); `seg_end` closes the run. `tools/quest_ladder.py`
judges the chain as it judges the opening (`--quest quests/main/opening_chain_to_hasphat`, or the last quest run in
the log). The next rungs are added as segments in the same way, with their stages in the chain's entry of `QUESTS`.

`quests/main/chain_to_puzzle_box` is that chain one rung further: `seg_ark_box` takes the road into Arkngthand, Cells
of Hollow Hand (stage `ark`, one leg, the bandits there fought when they fight the player) and uses the Dwemer puzzle
box with the player's use key (stage `box`, a take stage: its script sets `A1_2_AntabolisInformant` to 7 and the box
is carried); `seg_kept_box` then checks the journal over a quicksave and its load (stage `boxkept`): every stage set
so far, the items, and each quest's status as `dbg quest ID` reads it (`stage N now, finished` or `active`). A take
stage has rungs 1, 2 and 6 to 8 (the item in its room, the approach, the item taken with its script's lines, the
journal index, the notice); the conversation's rungs have no place in it. That quicksave is the chain's waypoint save
`puzzle_box` (its `saves` row): slot 0 of the run's character. Not checked from a macro yet: the journal book's own
quest list and dated pages (the book opens with `aw_journal` and only a key closes it again).

`seg_ark_box` carries one declared intervention inside the ladder (shortcut `force-target`), for a fault of the game
(ARK-PUZZLE-BOX-NO-FOCUS-74: the use key cannot focus the box from where the player stands, the line from the eye
meets the room's shape before it). Only when the use ends `failed: blocked`, `misc_dwrv_ark_cube00->activate` uses the
box from the console, so its own script still sets the journal and takes the box; any other end of the use has no
fallback. The verdict then marks the box's rungs 2 and 6 (the approach and the use) `INTERVENED`, still checks the
script's lines, the journal index and the notice, and ends `QUEST RESULT INTERVENED`, never a played pass. The entry
of `QUESTS` declares it as the stage's `fallback` (when, the step, the shortcut, the fault). It comes out once the box
can be taken with the use key.

Before the box, `seg_arm_axe` is a declared debug intervention (stage `arm`, shortcuts `give-items` and
`console-equip`): an iron battle axe and Restore Health potions given, the axe equipped and readied, because the
character the opening makes cannot win the fight beside the box bare-handed. It is not played gameplay and no pass
counts that stretch as played: the verdict's PASS line names it (`debug interventions: arm`), and a failing step of it
fails the run outside the ladder. Its full-gameplay replacement is the axe and the potions bought in Balmora with the
gold of Caius's first orders. A stage of that kind in `QUESTS` is a `prep` stage.

`quests/main/from_puzzle_box_to_hasphat_notes` is the next rung as a waypoint entry: it starts from the save
`puzzle_box` (start `save puzzle_box from quests/main/chain_to_puzzle_box`), checks after the load what that save holds
(stage `start`), takes the box back to Hasphat Antabolis (stage `back`, one leg), gives it under favor (stage
`boxgiven`, journal 10, the box taken) and asks him about the Sixth House (stage `notes`, journal 15, his notes for
Caius carried), then keeps the journal over the waypoint save `hasphat_notes` (stage `noteskept`).

`quests/main/from_hasphat_notes_to_sharn_orders` is the rung after it: from the save `hasphat_notes` it checks the
save's state (stage `start`), goes back to Caius Cosades (stage `caius`, one leg), hands him the notes under orders
(stage `notesgiven`, journal A1_2_AntabolisInformant 20, the notes taken), asks for orders again (stage `sharn`,
A1_4_MuzgobInformant 1: Sharn gra-Muzgob at the Balmora Mages Guild) and keeps the journal over the waypoint save
`sharn_orders` (stage `sharnkept`), reading each quest's status back with `dbg quest`.

`quests/main/from_sharn_orders_to_sharn_errand` follows from the save `sharn_orders`: the save's state (stage
`start`), the way to Sharn gra-Muzgob in the Balmora Mages Guild (stage `mages`, one leg), her errand (stage `errand`,
A1_4_MuzgobInformant 10: the skull of Llevule Andrano), her directions to Andrano Ancestral Tomb with Fireblade and two
kinds of scrolls (stage `tomb`, 12), and the journal over the waypoint save `sharn_errand` (stage `errandkept`).

`quests/main/from_sharn_errand_to_llevule_skull` follows from the save `sharn_errand`: the road into Andrano Ancestral
Tomb (stage `tombroad`, one leg), the undead beside the skull fought and the skull of Llevule Andrano taken (stage
`skull`, a take stage of an item without a script: no journal index of its own), and the state over the waypoint save
`llevule_skull` (stage `skullkept`).

`quests/main/from_llevule_skull_to_sharn_notes` follows from the save `llevule_skull`: back to Sharn gra-Muzgob (stage
`sharnback`, one leg), the skull given under errand (stage `skullgiven`, A1_4_MuzgobInformant 15, the skull taken), her
notes on the Nerevarine cult (stage `cult`, 20, the notes carried) and the journal over the waypoint save
`sharn_notes` (stage `cultkept`).

`quests/main/tomb_walk_to_llevule_skull` plays the tomb that rung leaves to the teleport fallback: from the same
save `sharn_errand`, six Restore Health potions and a silver war axe are given and the axe is equipped and readied
(stage `tombkit`, a declared intervention: the character is at level 1 there; the tomb's ancestor ghost resists normal
weapons, which a silver, magical or enchanted weapon is not; and Fireblade, which Sharn's errand gave, is a short
blade, a skill this Barbarian has at 5, so against the ghost's evasion and Chameleon its hit chance is -10, while
Axe is a major skill of the class), then the road (stage `tombroad`, five legs) goes to the tomb's door outside (leg 1, a teleport,
declared), through it (leg 2, a straight walk: that cell has no path grid), opens the two hinged doors on the tomb's
path grid route down (legs 3 and 4, `seg_tomb_door`) and reaches the skull (leg 5, `seg_tomb_skull`). The walks inside
fight back while they go: every 2 s, while someone fights the player, the walk is stopped (`dbg goto stop`), the
attackers are fought and the walk starts again, until `dbg goto status` says nothing runs. Before each door's use the
player walks with the forward key to a point in front of the door's leaf (`dbg view walk X Y`, map local units, the
walk stopping within 12 of it) and faces it level (`dbg aim 270 0`): a hinged door's room keeps a square round its
hinge that holds every pose, the use measures the door by that square, and from beside the doorway inside it its aim
points missed the leaf (DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74). After the use the player walks out of the leaf's
swing to a point on the route beside the door and waits two seconds: the leaf turns a quarter turn into the side the
route comes from and stops while the player stands in its way, so from inside its swing it stays across the doorway
and the next walk is blocked there. Its verdict fails a leg
from 2 on that teleported, and a walk on which none of the tomb's eight undead (their references from the master) was
fought; it names the ones fought. Then the same take and kept stages, and the same waypoint save `llevule_skull`.

`quests/main/from_sharn_notes_to_blades_apprentice` follows from the save `sharn_notes`: back to Caius Cosades (stage
`caiusagain`, one leg), Sharn's notes handed over under orders (stage `promoted`, A1_4_MuzgobInformant 25 below level 3,
the notes taken and the rank of Blades Apprentice), his two intervention scrolls under Blades Apprentice (stage
`apprentice`, 55) and the journal over the waypoint save `blades_apprentice` (stage `apprenticekept`). Caius's next
orders need the character at level 3, so the rung after it starts with a declared gym segment.

`quests/main/from_blades_apprentice_to_vivec_informants` follows from the save `blades_apprentice`, with the character
at level 1 (stage `start` reads the level after the load). Caius's next orders need level 3, so two declared gym visits
(`seg_gym_level`, stages `gymtwo` and `gymthree`: the stats gym by teleport, the gym's axe kit as give-items, a mudcrab
at the ring as gym-workout; Axe trained by blows struck at the ring until `dbg levelup` reads a level-up due), each
followed by the level-up played (stages `boxtwo` and `boxthree`: `seg_levelup_box`, rests in Caius's bed, which has no
owner, by the rest window's own rules with `dbg rest 8 bed 57329` until a full night passes, then `seg_levelup_coins`,
the level-up box's coins on Strength, Endurance and Agility and its OK, each a press and a release of the left button
through `dbg pointer`). The gym stages are interventions; the level-up stages are played and named apart in the verdict
("level-ups played"). A woken rest gives no level-up and is counted. `seg_rest_bed` takes the rest again after any
wake, in one loop with a cap of six rests: an assassin from Tribunal's attack on a sleeper (below level 4 at most
three in all, each with a timed notice and no box) is fought on the next try, and a dream's box (the main quest's four
dreams, each once, a single Ok button) is pressed by the chain's handler, `on messagebox call
quests/main/seg_box_ok`, while the rest's wait waits: the box's height follows its text, so the pointer goes down the
screen's middle column in steps smaller than a button, `dbg screen` after each, and the button is pressed at the step
where the report shows the Ok button under the pointer (`"hover":true`). A run that reaches the cap fails at the loop's
end, and the verdict names the rests and what woke them. Then Caius's orders at level 3 (stage `informants`:
A1_V_VivecInformants 1, 200 gold and his note naming three informants in Vivec) and the journal over the waypoint save
`vivec_informants` (stage `informantskept`, the level read back too).

`quests/main/from_vivec_informants_to_mehra_milo` is rung 9, the first of the three Vivec informants, from the save
`vivec_informants`: the road to Mehra Milo in the Library of Vivec (stage `library`, one leg: the teleport fallback,
declared, as a travel menu's destination cannot be chosen from a script yet); her first greeting (stage `milo`: she
asks the player to follow her and walks off to the back of the library); her greeting there once her walk is done
(stage `backroom`, `seg_mehra_backroom`: a short wait, then she is used again until that greeting answers); Progress
of Truth and the Nerevarine cult (stages `truth` and `milocult`, A1_10_MehraMilo 30 and 50); the journal over the
waypoint save `mehra_milo`. The two greeting stages ask no topic: the game picks a greeting as the window opens and
runs its result, so their evidence is the journal index set between the use's start line and its `dialogue opened`
line (`tools/quest_ladder.py`, a talk stage with `greeting`).

`quests/main/from_mehra_milo_to_huleeya` is rung 10, the second of the three Vivec informants, from the save
`mehra_milo`: the road to Huleeya in the Black Shalk Cornerclub (stage `cornerclub`, one leg: the teleport fallback,
declared); her friend's bookstore, the troublesome fools and travel together with its first answer (stages `huleeya`,
`fools` and `travel`, A1_7HuleeyaInformant 1, 2 and 18: she follows the player, and three thugs in the club attack).
The thugs are fought (stage `thugs`, `seg_huleeya_thugs`): a fight stage, outside the ladder like a level-up and
played, named in the verdict ("fights played: ..."); its evidence is a thug engaged by `dbg fightallhostiles`, by
reference, and all three read dead with `waitfor dead`. Talking them round instead needs their disposition at 60 and
the persuasion window, which `dbg autodialogue` has no step for yet, so the fight is the path played. Then the walk
with her following (stage `escort`, two legs on foot, never the teleport, which would leave her behind: the club's
door, then the Lower Waistworks to the door of Jobasha's Rare Books), a few seconds at each door for her to come up.
Through that door (stage `arrival`, `seg_huleeya_jobasha`) her script sets 20 and greets the player: an arrive stage,
whose evidence is the index set after the door in the room it leads to (her script runs on her entity, which is there
only when she came along) and then the window her greeting opens. Then the Nerevarine cult (stage `cult`, 50, her
notes for Caius) and the journal over the waypoint save `huleeya`.

`quests/main/from_huleeya_to_addhiranirr` is rung 11, the third of the three Vivec informants, from the save
`huleeya`: Addhiranirr in the St. Olms Underworks (stage `underworks`, one leg, and stage `addhiranirr`: her talk
about the Census and Excise agent who hunts her, A1_6_AddhiranirrInformant 12); Duvianus Platorius in the St. Olms
Waistworks (stage `duvianus`, one leg, and stage `lie`: asked about her, the first answer of his Choice, that she took
a gondola to the mainland, 15; the third answer sends him to her, the path that angers her); back to her (stage
`back`, one leg), her greeting's thanks for Duvianus gone (stage `thanks`, a greeting stage, 30); the Sixth House
cult (stage `sixth`, 45, the index Caius's report checks for exactly); the journal over the waypoint save
`addhiranirr`. Each leg goes to another map, so each is the teleport fallback, declared.

`quests/main/from_addhiranirr_to_caius_report` is rung 12, the report on the three Vivec informants, from the save
`addhiranirr`: a copy of Progress of Truth given (stage `truthbook`, a declared give-items prep: Caius's answer that
sends the player for a copy comes before the report in the master's order, so without the book the report never
fires; buying it is the played path once a barter has a console word); one leg to Caius in Balmora (stage
`caiusreport`, the teleport fallback, declared); the report under orders (stage `report`: A1_V_VivecInformants 50,
the rank of Blades Journeyman and 200 gold, after the book and Huleeya's notes are checked carried); the journal over
the waypoint save `caius_report`. The expansions mark A1_V_VivecInformants 50 finished, and the kept stage reads it
so.

`quests/main/from_caius_report_to_zainsubani` is rung 13, the Ashlander informant, from the save `caius_report`:
Caius's next orders (stage `zainsubani`: A1_11_ZainsubaniInformant 1 and 100 gold; his script counts a day from the
report, and the first frame after it already counts one); one leg to Hassour Zainsubani in the Ald Skar Inn in
Ald'ruhn (stage `aldskar`, the teleport fallback, declared); his business, the gift customs and a thoughtful gift
(stage `customs`, 20: he loves poetry); a copy of Words of the Wind given (stage `giftbook`, a declared give-items
prep: of the three books of Ashlander poetry his answers take, it is the one he does not own, placed only in a
bookseller's shop in Ald'ruhn; buying it is the played path once a barter has a console word); the gift taken (stage
`gift`, 32) and his notes on the Ashlanders (stage `hassournotes`, 50); the journal over the waypoint save
`zainsubani`.

`quests/main/from_zainsubani_to_urshilaku_orders` is rung 14, from the save `zainsubani`: one leg back to Caius in
Balmora (stage `caiusurshilaku`, the teleport fallback, declared) and his answer to orders with the notes reported
(stage `urshilaku`): three Continue choices, each the window's only button, then a promotion, 200 gold, the decoded
package and A2_1_MeetSulMatuul 1; the journal over the waypoint save `urshilaku_orders`, where A2_1_MeetSulMatuul 1
reads active (the expansions mark its 60 finished) and A1_11_ZainsubaniInformant 50 finished.

`quests/main/from_urshilaku_orders_to_bonebiter_orders` is rung 15, Meet Sul-Matuul in the Urshilaku camp, from the
save `urshilaku_orders` (stage `start` also checks the 200 gold the tribute needs): one leg to Zabamund in his yurt
(stage `zabamund`, the teleport fallback, declared) and his Nerevarine prophecies, whose fourth Choice row is the
tribute of 200 gold (stage `tribute`, A2_1_MeetSulMatuul 35: the gold taken; the other rows need level 6, reputation
20 or Speechcraft 30); three legs to Sul-Matuul in the Ashkhan's yurt, all walked (stage `ashkhan`): out of
Zabamund's yurt by its door into the camp (`seg_urshilaku_door_out`: the door's arrival line names the camp's cell
-4,18, and the camp's map is then checked on a step of its own), across the camp to the Ashkhan's yurt and in by its
door (`seg_walked_door_leg`), and to Sul-Matuul inside; the Nerevarine prophecies by the link in his greeting, then his initiation rite by the link in that answer
(stage `rite`, 40: fetch his father's Bonebiter Bow from the Urshilaku Burial Caverns) and the caverns by the link in
the rite's answer (stage `caverns`, 42); the journal over the waypoint save `bonebiter_orders`, where
A2_1_MeetSulMatuul 42 reads active.

`quests/main/from_bonebiter_orders_to_bonebiter` is rung 16, the Bonebiter Bow, from the save `bonebiter_orders`. The
bow is placed nowhere in the world: the wraith of Sul-Senipul carries it, at the end of Urshilaku, Juno Burial (level
10, 200 health, attacks on sight, immune to normal weapons). A silver war axe and ten Restore Health potions are given
and the axe equipped (stage `bowkit`, a declared intervention: the character's iron battle axe is a normal weapon);
one leg into Juno Burial (stage `juno`, the teleport fallback, declared; the walk through the caverns' four burials
is the played way to come); the wraith fought by `dbg fightallhostiles` until no one fights the player, read dead and
its body searched for the bow with `dbg npcloot` (stage `wraith`, a fight stage whose verdict also needs the search's
OK line and the bow's Event line); the state over the waypoint save `bonebiter`, the wraith still dead after the
load. Taking the bow sets no journal index, so the chart names this rung on the Meet Sul-Matuul row itself.

`quests/main/from_bonebiter_to_nibani_test` is rung 17, the end of Meet Sul-Matuul, from the save `bonebiter`: one leg
back to Sul-Matuul (stage `ashkhanback`, the teleport fallback, declared) and the bow shown under initiation rite by
the link in his greeting (stage `clanfriend`, A2_1_MeetSulMatuul 45: Clanfriend of the Ashlanders, the bow kept);
three legs to Nibani Maesa in the wise woman's yurt, all walked (stage `wisewoman`): out of the Ashkhan's yurt by its
door into the camp, across the camp to the wise woman's yurt and in by its door, and to her inside; her Nerevarine
prophecies by the link in her greeting, its Continue, and then each part of the prophecies she names, asked from the
topic list, each with its own index: aspect and uncertain parents (stage `aspect`, 51), the moon-and-star (`moonstar`,
52), the Sleepers (`sleepers`, 53), the Stranger and the Seven Visions recited with their Continue buttons
(`stranger`, 54; `visions`, 55), the lost prophecies (`lost`, 56); then her test (stage `test`, 60, her copies of
the Stranger and the Seven Visions). The parts come before the test, so every index rises: an index below the
quest's own is a question of its own (JOURNAL-LOWER-INDEX-ENTRY-64). The journal over the waypoint save `nibani_test`,
where A2_1_MeetSulMatuul 60 reads finished.

`quests/main/from_nibani_test_to_sixth_house_orders` is rung 18, the start of the Sixth House Base, from the save
`nibani_test` (stage `start` also checks level 3: the cautious answers below need a level under 6): one leg back to
Caius in Balmora (stage `caiussixth`, the teleport fallback, declared). Caius asks whether the player is ready for a
very tough assignment, and the rung takes the cautious way, each answer in a conversation of its own, orders asked by
the link in his greeting: willing but cautious (stage `cautious`, A2_2_6thHouse 1: 400 gold to train with first);
asked again, still cautious (stage `freelance`, 2: more freelance work first, no gold); asked a third time, ready for
anything, and its Continue (stage `sixthhouse`, 5: the Sixth House base near Gnaar Mok, Dagoth Gares to kill, 400
gold); the Sixth House base asked by the link in that answer (stage `basetold`, 7: Raesa Pullia at Fort Buckmoth has
the details). Choosing ready at once sets 5 without 1 and 2. The journal over the waypoint save `sixth_house_orders`,
where A2_2_6thHouse 7 reads active and the 800 gold is carried.

`quests/main/from_sixth_house_orders_to_raesa_report` is rung 19, from the save `sixth_house_orders`: one leg to
Raesa Pullia, Champion of Buckmoth Legion Fort (stage `buckmoth`, the teleport fallback, declared); the Sixth House
base asked by the link in her first greeting, then its Continue (stage `raesa`, A2_2_6thHouse 10: the patrol's one
survivor died of corprus, the cave he called Ilunibi is not on the maps, ask the locals of Gnaar Mok). The journal over
the waypoint save `raesa_report`, where A2_2_6thHouse 10 reads active. Index 20 of the quest (a Gnaar Mok scout's
directions) is written by no entry or script of the three masters: the locals' answers about Ilunibi only mark
Khartag Point on the map.

`quests/main/from_raesa_report_to_ilunibi_mouth` is rung 20, from the save `raesa_report`: one leg to Balan, a scout
of Gnaar Mok in Druegh-jigger's Rest (stage `gnaarmok`, the teleport fallback, declared); the topic Ilunibi (stage
`scout`: an answer that marks Khartag Point on the map and sets no index, so the stage's rung 7 is the journal read at
10 after it, and it has no rung 8); the cave's door on Khartag Point reached by a declared teleport and used as the
player uses it, into Ilunibi, Carcass of the Saint (stage `ilunibi`, two legs). The journal over the waypoint save
`ilunibi_mouth`, where A2_2_6thHouse 10 reads active. A talk stage of the ladder whose answer moves no index names the
index it holds at (`holds`).

Rung 21, `quests/main/from_ilunibi_mouth_to_souls_rattle`, starts from `ilunibi_mouth` and walks the caves of Ilunibi
down to Soul's Rattle, where Dagoth Gares waits: three legs on foot through the rooms' load doors (the Carcass of the
Saint to Marowak's Spine, then to the Blackened Heart, then to Soul's Rattle), each with `seg_walked_door_leg`: the walk
over the room's path grid fights back while it goes, as the tomb walk's does (stopped while someone fights the player,
the attackers fought, walked on), then the door used, its room waited for. The stage `caves` is a played walk (no
teleport from leg 1) and must fight at least one of the rooms' own sleepers or levelled creatures, which
`dbg fightallhostiles` names by the placed reference (a levelled point's creature keeps the list reference's id). The
run leaves `souls_rattle`, saved with no one fighting the player, A2_2_6thHouse still active at 10.

Rung 22, `quests/main/from_souls_rattle_to_dagoth_gares`, starts from `souls_rattle` and ends Sixth House Base. Dagoth
Gares is a creature whose own script greets the player once, the first time the player is within 1000 units of him,
so the player is never sent to talk to him: the stage `gares` walks to him on foot over the room's path grid, fighting
back as rung 21's walks do, until his window opens (the walk stops there). Its approach is `greeted`: rung 2 is that
walk (never a teleport), rung 3 the Event line of `dbg events dialogue` naming his script's ForceGreeting as the
window's opener. When the window opens in the middle of a fight, the fight holds for the game's keys and ends after
60 s with its summary line, which the waiting step reads; the window needs no handler. His answers follow in that one
window in the order of their indexes: Dagoth Ur (40), Sixth House (42), Sixth House servants (44), our enemy (46, the
link in the answer before), Ilunibi shrine (48), Lord's friendship and its Continue (49). Then the stage `slay`, a
kind of its own: he is fought to his death with the player's keys (`dbg npcattack`), and his death's script gives the
player corprus, shows a box with one button (answered by `seg_box_ok`) and sets 50, the quest's end. Its rungs are a
place, an approach (the fight's result line: OK, killed), a script (his death read and the script's Event lines), the
journal index and its notice. The run leaves `dagoth_gares`, where A2_2_6thHouse 50 reads finished.

`quests/main/from_dagoth_gares_to_corprus_orders` is rung 23, from the save `dagoth_gares`: one leg to Caius Cosades in
Balmora (stage `caiuscure`, the teleport fallback, declared); orders asked by the link in his greeting and its two
Continues (stage `traveler`, A2_3_CorprusCure 1: Dagoth Gares dead, the promotion to Traveller, the cure at Divayth
Fyr's tower, with a Dwemer artifact, 1000 gold and three Levitation potions); Tel Fyr asked by its link in that answer
(stage `telfyr`, 5: the tower marked on the map with Sadrith Mora). The journal over the waypoint save
`corprus_orders`, where A2_2_6thHouse reads finished at 50 and A2_3_CorprusCure active at 5.

`quests/main/from_corprus_orders_to_divayth_fyr` is rung 24, from the save `corprus_orders`: one leg to Divayth Fyr in
the Hall of Fyr at Tel Fyr (stage `fyrroad`, the teleport fallback, declared); his greeting asks about the Dwemer
artifact and its first button gives it to him (stage `gift`, A2_3_CorprusCure 15, the artifact gone); corprus disease
from the topic list (stage `corprus`, 20); the Nerevarine prophecies explained and its Continue (stage `offer`, 25: his
potion for a pair of boots from Yagrum Bagarn in the Corprusarium). No fight step follows the arrival: a killed inmate
of the Corprusarium costs his disposition the potion needs. The journal over the waypoint save `divayth_fyr`, where
A2_3_CorprusCure reads active at 25.

`quests/main/from_divayth_fyr_to_yagrum_boots` is rung 25, from the save `divayth_fyr`: down through two load doors
(stage `tower`, `seg_spared_door_leg`): the Hall of Fyr's door, reached by the teleport fallback, declared, since
Divayth Fyr's upper floor joins the door's floor only by levitation, then the Onyx Hall's door, walked; Vistha-Kai's
greeting at the Corprusarium's entrance (stage `vistha`, A2_3_Corprus_Vistha 1: the warning); the door down to the
Bowels and the walk to Yagrum Bagarn (stage `bowels`, both walked); his greeting names the Dwemer boots, asked by that
link (stage `yagrum`, A2_3_CorprusCure 40, the boots carried). No step fights: the inmates attack on sight and the walks
go on through it with the debug heal on, and the verdict refuses a fight or a spared actor's death on those roads (the
stage's `spared`). The journal over the waypoint save `yagrum_boots`, where A2_3_CorprusCure reads active at 40 and
A2_3_CorprusKiller at 0.

`quests/main/from_yagrum_boots_to_corprus_cured` is rung 26, from the save `yagrum_boots`: back up through the
Corprusarium's three load doors, all walked and nothing fought (stage `climb`, spared as on the way down); Divayth Fyr
on the Hall of Fyr's upper floor, reached by the teleport fallback, declared, levitation's place (stage `upstairs`); the
boots given and his potion taken before his eyes, its two Continues each the window's only button (stage `potion`:
A2_3_CorprusCure 50, the three immunities given and the disease's signs removed). The journal over the waypoint save
`corprus_cured`, where A2_3_CorprusCure reads finished at 50.

`quests/main/from_corprus_cured_to_caius_recalled` is rung 27, from the save `corprus_cured`: the road back to Caius
Cosades in Balmora (stage `caiusback`, the teleport fallback, declared); his greeting tells of his recall to the
Imperial City and names the promotion to Operative, asked by its link (stage `operative`: 750 gold, his clothes and his
ring, A2_4_MiloCaiusGone 5); his orders from the topic list (stage `recalled`: A2_4_MiloGone 1, the Blades rank raised
to Operative). The journal over the waypoint save `caius_recalled`, where A2_3_CorprusCure reads finished and
A2_4_MiloGone active at 1.

`quests/main/from_caius_recalled_to_ministry_key` is rung 28, from the save `caius_recalled`: the road to the Hall of
Wisdom in Vivec's Temple canton (stage `wisdomroad`, the teleport fallback, declared); the key to Mehra Milo's quarters
taken from behind the drape beside her door (stage `milokey`); her door walked to and opened with it, nothing fought
(stage `quarters`); her note to Amaya read where it lies on her dresser, its script moving the journal as it opens in the
reader, then taken with the reader's own Take, `dbg reader take` (stage `note`: A2_4_MiloGone 10); the two Levitation
potions she left beside it (stage `potions`); back through her door and out of the Hall by its south door into the
canton, the arrival line naming cell 4,-13 and the canton's map checked on a step of its own (stage `hallout`, walked);
a potion drunk with `aw_inventory use`, then up to the Ministry of Truth's top entrance, which floats over the canton,
by the teleport fallback, declared: no walk reaches it (stage `ascent`); Alvela Saram told the player is there to visit
someone, and its Continue (stage `alvela`: the key to the Ministry's entrance, A2_4_MiloGone 15). The journal over the
waypoint save `ministry_key`, where A2_4_MiloGone reads active at 15 and the note, a potion and both keys are carried.

`quests/main/from_ministry_key_to_milo_freed` is rung 29, from the save `ministry_key`: two Scrolls of Ondusi's
Unhinging, two Exclusive Invisibility potions and a second Scroll of Divine Intervention given, declared (stage `kit`:
the Prison Keep's door and Mehra Milo's cell door are locked, the second door's key lies in a desk its guard owns, and
the guards attack on sight); the walk across the top to the upper back door Alvela Saram names as the best, a potion
drunk at it with `aw_inventory use`, and the door used with her key (stage `backdoor`); the Hall of Processing's ramp
walked unseen to the Prison Keep's door (stage `hall`); an Open scroll selected with `aw_magic select` and cast with
`dbg cast now`, the lock opened with the game's notice (stage `hallopen`); a second potion and the door used (stage
`keepdoor`); the Prison Keep walked unseen to her cell's door (stage `keep`); the second scroll (stage `keepopen`); her
door used (stage `cells`); her topic about the scrolls asked by its link, and its Continue (stage `mehra`: a scroll
given to her for her escape, A2_4_MiloGone 20); where Divine Intervention leads read with `dbg mark spell`, then the
player's own scroll cast out to the Imperial cult's marker at Ebonheart (stage `divine`). No one is fought on any leg.
The verdict names each cast in its result line ("magic items cast"). The journal over the waypoint save `milo_freed`,
where A2_4_MiloGone reads active at 20 and both scrolls and both potions are gone.

`quests/main/from_milo_freed_to_holamayan` is rung 30, from the save `milo_freed`: the road to Blatta Hateria on the
East Docks of Ebonheart (stage `docks`, the teleport fallback, declared); her greeting asks whether she knows the
player, and her topics, asked by their links, bring the player to the question of going fishing, answered Yes (stage
`blatta`: A2_4_Milo_hola_go 1, which lifts her refusal of her service); her boat by her Travel service, still in her
window: its Travel row clicked with `dbg autodialogue guided service:travel`, the travel menu listed with `dbg travel
status` and its row ridden with `dbg travel ride 1`, the menu's own fare, hours and arrival at the island's dock (stage
`boat`); Vevrana Aryon's greeting at the dock, which tells of the portal that opens only at dusk and dawn (stage
`vevrana`: A2_4_MiloGone 22); the way up to the head of the path at the portal (stage `path`, the teleport fallback,
declared: the island has no path grid); rests of an hour each by the rest window's own rules with `dbg rest 1` until
the hour before dawn, then the clock to 07:00 with `waitfor clock`, when the portal's shield stands open (stage
`twilight`: a fight with `dbg fightallhostiles` when something attacks between the rests, and a level-up box the rests
open played by the run's `on levelup` handler, `quests/main/seg_levelup_due`); the portal's door used while it stands
open (stage `portal`, walked). The verdict names the ride ("services used") and the rests ("hours passed by rests") in
its result line. The journal over the waypoint save `holamayan` inside the monastery, where A2_4_MiloGone reads active
at 22.

`quests/main/from_holamayan_to_prophecies` is rung 31, from the save `holamayan` inside the monastery: Gilvas Barelo,
its abbot, walked to with the use key; his greeting names no topic, so the lost prophecies are asked from the topic
list, and its Continue gives the copies of The Lost Prophecy, The Seven Curses and Kagrenac's Tools (stage `gilvas`:
A2_4_MiloGone 50, then a dated entry 49 that leaves the stage at 50). The journal over the waypoint save `prophecies`,
where A2_4_MiloGone reads active at 50 and the three copies are carried.

`quests/main/from_prophecies_to_ebonheart_back` is rung 32, from the save `prophecies`: waits of an hour each by the
rest window's own Wait with `dbg wait 1` (the monastery forbids sleep, so the window offers only Wait) until the hour
before dusk, then the clock to 19:00 with `waitfor clock`, when the portal stands open (stage `dusk`); out by the
monastery's door (stage `exit`, walked); down to Vevrana Aryon on the dock (stage `dock`, the teleport fallback,
declared: the island has no path grid); her return to Vivec asked by its link and answered Yes (stage `vevrana`: no
journal index); her boat back by her Travel service, the travel menu's own row, fare, hours and arrival at Ebonheart
(stage `boat`). The verdict names the ride and the waits ("hours passed by waits") in its result line. The journal over
the waypoint save `ebonheart_back`, where A2_4_MiloGone reads active at 50 and the three copies are carried. The
way back sets no journal index, so the chart names this rung on the Mehra Milo and the Lost Prophecies row itself.

The rungs from 16 on keep their own record in the game folder ("Shots and console logs" in
[FS-UAE-DEVELOPMENT.md](../../docs/FS-UAE-DEVELOPMENT.md)): `dbg logtofile rNN-STAGE` opens a console log at each road
leg, start, kit, fight, conversation and kept stage (a talk stage that goes on in an open conversation keeps its log),
and `dbg screenshot` takes a named still at each look point: `start`, `arrived`, `talk-opened`, `journal-N` after each
index waited for, `dead` after the wraith and after Dagoth Gares, `bow-taken` after the wraith, `note-open` while a
note is in the reader, `after-load` after the kept stage's reload, `travel-menu` while the travel menu is open,
`portal-shut` and `portal-open` before and after the hours at the portal. The harness
brings them out as the run's `game-logs/` and `game-shots/`.

## Tries and outcomes

Every run of an entry is a try, and every try is kept: [tries.json](tries.json), the tries ledger (its schema:
[tries.schema.json](tries.schema.json)), one row a try, FAILED tries as well as passes. A row is never typed, edited or
removed; the tool reads it from the run folder and appends it:

```
python3 tools/macro_library.py try NAME RUN --version V --commit SHA [--date YYYY-MM-DD]
```

`RUN` is the folder the harness wrote (`--out RUN`): its console log `logs/console.log`, `logs/steps.log`,
`script.txt`, `SESSION-REPORT.json` and the stills and clips in `shots/`. The row holds:

- the entry, its feature row and the quest row of `docs/complete-game.json` it belongs to;
- the run folder's name, the build run of the image it played (when the run's report names it), the version, the
  commit, and the date and time the run ended;
- PASS or FAILED, read as `tools/playthrough_report.py` reads the run (and, for a quest `tools/quest_ladder.py`
  knows, its `QUEST RESULT` line: the try passes only when the ladder holds too);
- for a FAILED try: the kind (the failing step's state: `refused`, `failed`, `timed-out`, `hang` or `cancelled`; or
  `no end`, `station`, `harness`, `ladder`), the step and its line in the entry, for a wait on the autodialogue the
  `dbg autodialogue` call before it and the autodialogue's own line (its refusal, or its `done: FAILED` line), the
  quest ladder's rung and stage, and the still of the failure;
- the branch path the run took: each autodialogue step that ended, with the speaker, the topic, the Choice rows taken
  before it in that topic, the label clicked, the answer's INFO entry and OK or the step's failure;
- the Choice rows an explore or branch run listed (`Autodialogue choice:` and `Autodialogue branch:` lines), at the
  point of the conversation where it listed them;
- the journal indexes the run's Event lines set;
- the place as the run printed it (map, Interior or Exterior, the cell, local and global X Y Z, facing and tilt): the
  last place before the failure, or the run's last;
- the stills and the clips, by their names in the run folder;
- the SHA-256 of the console log (one try a run) and the row's seal, the SHA-256 of its other fields.

`try` refuses a folder whose `script.txt` names another entry or that holds no run of the entry, a version or commit
the run's image contradicts, and a run already recorded. After a PASS it writes the entry's `last-pass` row (its
last PASS try, by version, date and order); a FAILED try leaves it as it was. The checker holds the ledger to its
schema and its form, refuses a row whose seal does not match its fields, and refuses a `last-pass` row that is not
the entry's last PASS try (a row from before the ledger began, 15 December 2026, stands without one).

The tries are rendered per quest: [docs/macros/](../../docs/macros/README.md) has a page for each quest row with an
entry or a try (`python3 tools/macro_library.py index write` writes them with [docs/MACROS.md](../../docs/MACROS.md),
`index check` refuses a stale one). A quest's page shows its entries with their last try and last pass, its outcome
tree (each conversation its tries reached: the topics and the Choice rows, each tried and passed, tried and failed with
where and why, or not tried yet), the journal indexes its tries reached, and every try, newest first. A branch is not
tried when a run listed it and no try took it; an ending no run listed is not on the page (the endings are in the
game's data, which the page does not read).

The main quest's page (`quest-main`) begins with the chart: every quest of the main quest's chart is a row of
`CHART` in [tools/quest_ladder.py](../../tools/quest_ladder.py), with the journals the master writes for it and
their indexes (104 journals with 366 indexes, read from Morrowind.esm), its place in the chart's order, its
reference by page title and revision only, the rungs that cover it (the entries of `QUESTS` with a stage that sets
one of its journals, and the rungs it names itself) and its status: PASSED (every rung passed in play, with its
version, build and run), WRITTEN (a rung is written and not every rung has passed yet) or MISSING (no rung covers
it). A row may hold checks, the parts a journal index alone does not show (Sleepers Awake's dreams, placements
and attacks; the Dark Brotherhood's attacks at night), each with its own rungs and status. The quest ladder's
tests (`ChartTests` in tests/test_quest_ladder.py) fail when a journal of the master is in no row or in two, an
index a rung sets is not one the master has, a rung covers no row, or a row or a check has no status.

```
python3 tools/macro_library.py untried QUEST|NAME [--json]
```

lists the Choice rows of a quest row (`quest-main`) or an entry that a run listed and no try took, each with the
guided steps that take it from the start of the conversation (`dbg autodialogue id ref REFERENCE guided topic:NAME
choice:N ...`), so each run of a farm can take one, from a save at that point.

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
proof that is not one of its `waitfor` or `assert` steps, a batch step the game's executor would refuse, and a
`waitfor line` first in a batch that follows the harness's own `key` or `xdo`: the key acts between two batches, so a
line it brings (a box's text, an event) is printed before the batch starts and never seen there. After a key, the
batch reads what holds now: the screen (`waitfor screen`, a report asked for with `dbg screen` and its text waited
for) or the game's state (an item count, the journal).

## The claims list and the checks of each row

The changes not yet seen in play are listed in [claims.json](claims.json) (its schema:
[claims.schema.json](claims.schema.json)): first each change a release's notes call made and tested and not seen in
play, then each register entry of a row of the game that is fixed in source and not yet confirmed in play. A claim
names the file that makes it, what must be seen, its row of `docs/complete-game.json`, its register entries and TODO
items, and the entry whose run shows it with the steps of that entry (or of an entry it calls) that prove it: a
`waitfor` or `assert` step, or a session's `shot`. A claim with no entry yet has `macro` null and says why. The
checker refuses a claim whose file, row, register entry or entry does not exist, a proof that is not a step of its
entry, and a claim with no entry and no reason.

`tools/macro_library.py index write` counts the checks of every row that has one: the entry of its sweep row, every
entry whose feature it is and each claim on it (a claim with no entry counts as one check by its id). Each check is
PASSED (its last pass in play, with its version, build and run, from the tries ledger or a pass recorded before it),
WRITTEN (an entry with no pass yet, or a pass only through a declared intervention) or MISSING (no entry), as the
main quest chart counts its rungs. Each row's checks with their state are on
[docs/macros/features.md](../../docs/macros/features.md), and the table of all rows with the total line (`N checks: P
passed in play, W written, M missing`) on [docs/macros/README.md](../../docs/macros/README.md#checks-per-feature-row).
Both are generated; a pass counts only once `tools/macro_library.py try` has written its try into the ledger.

## Adding one

1. Choose the folder and a name that says what it tests; read `python3 tools/macro_library.py list` first, so the
   same test is never added under a second name.
2. Write the header and the steps. To make an existing session file runnable by name, write a pointer to it. A
   strike is aimed first, at the target's centre of mass (a person at three quarters of its drawn height, so the head
   stays in view; a creature's body middle, a small one below the view looked down at), turned and tilted: `dbg aim follow NAME` keeps the view on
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
`dbg recorder repeat mechanics/tooling/recorded_sample here`, and that is how `macro_library.py session` runs a
recorded macro without a save: one pass from where the player stands, judged by the repeat's `RECORDER RESULT` line.

The checker refuses a file without a valid header, a step the game would refuse (the executor's own rules, the
parts of 64 steps and the blocks included, and a line wait that opens a part after a command or a line wait), a
console line no command, debug word or Morrowind console function of the tree knows, a dbg line with a word its
route refuses (a character other than letters, digits, `- + . _` and, in a command's word, a space, `'`, `,` and
`:`, beyond what that route takes of its own: `=` for `dbg autodialogue`, `/` for `dbg recorder`; the console
answers such a line "Unknown debug command"), god mode turned on before a New Game (`dbg aw hors`, `dbg aw
nerevarine`) and never after it (the New Game reset turns it off), a reference to an entry, file, save or look book
page that does not exist, a load of a save made nowhere before it, an undeclared shortcut, a level the shortcuts rule
out, a name or short name twice, and two entries that run the same test. Every session file of `tests/sessions/` and every look book session page has its
entry. `tests/test_macro_library.py` runs the check in the gate.
