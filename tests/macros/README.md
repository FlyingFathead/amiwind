# The macro library

_Last updated with AmiWind v0.0.77-dev4 (27 December 2026)._

<!-- contents start -->
## Contents

- [The layout](#the-layout)
- [The header](#the-header)
  - [Evidence levels and shortcuts](#evidence-levels-and-shortcuts)
- [Running one](#running-one)
  - [The script browser](#the-script-browser)
  - [Pictures and a log from the run itself](#pictures-and-a-log-from-the-run-itself)
  - [Saves from the console](#saves-from-the-console)
  - [Save and load equivalence](#save-and-load-equivalence)
  - [Reading a batch of runs](#reading-a-batch-of-runs)
  - [Save ancestry](#save-ancestry)
  - [Trying a batch](#trying-a-batch)
- [Quest runs](#quest-runs)
  - [The Tribunal main quest](#the-tribunal-main-quest)
- [The videos](#the-videos)
- [Tries and outcomes](#tries-and-outcomes)
- [The seen-in-play sweep](#the-seen-in-play-sweep)
- [The claims list and the checks of each row](#the-claims-list-and-the-checks-of-each-row)
- [Proof levels](#proof-levels)
- [Adding one](#adding-one)
  - [From a recording](#from-a-recording)

<!-- contents end -->

Every automated play test of AmiWind in one place, each run by its name the same way from the game's console, from
the test harness and from a test farm. The index of every entry, by type, feature, quest, register entry, last try
and proof in play, is [docs/MACROS.md](../../docs/MACROS.md) (generated); each quest's tries and outcome tree are in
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
| `title` | its name in the game's script browser (`dbg scriptmenu`): a short plain line taken from its `what` row, 3 to 30 characters of printable ASCII without `\|`, no two alike; every entry the browser lists has one: each `.awdbg` entry with no `args` row, no `seg_` name, no `draft` status and no `menu: no` |
| `menu` | `no` leaves a runnable entry out of the script browser (a helper the others call, such as `mechanics/saves/console_quicksave`); `yes` is the default |
| `feature` | the row key of `docs/complete-game.json` |
| `register` | the register entries it checks (`docs/bugs/bugs.json`), or `none`; a long list may go on more lines |
| `todo` | the work items it belongs to (optional) |
| `kind` | `full-gameplay`, `waypoint-assisted`, `teleport-assisted`, `forced-target`, `debug-intervention`, `gym-assisted` (a side run whose character the stats gym levelled, or one from such a run's save) or `recorded` (play recorded by the game and replayed from its recording) |
| `recording` | a recorded macro's recording, `NAME.awr` beside it (the `recorded` kind only, and always there) |
| `level` | the evidence level it can reach: `A`, `B` or `C` (below) |
| `shortcuts` | every debug shortcut its steps take, or `none` (below) |
| `start` | `map ID` (the harness starts on that map), `save NAME from ENTRY` (a save another entry leaves: its character's quicksave), `save file NAME from ENTRY` (the named save file `saves/files/NAME.aws` another entry leaves), `title` (the title menu) or `in-play` (wherever the player stands) |
| `place` | where it acts, one line each: `map ID`, `cell "NAME"`, `region "NAME"`, `interior` or `exterior`, `base`, `tribunal` or `bloodmoon`, `local X Y Z`, `global X Y Z`, `facing DEG`, `tilt DEG`, `ref N`, `object ID`; or `anywhere`. The map ID is the name the build ships the place under: a room's is the builder's own name for it (`tools/mwscript/rooms.py`, the name the image's `cell-numbers.json` lists; a room a town lists keeps the town's name, `vpi011` for the Library of Vivec), never the batch name `config/room-batches.json` gives it; `tests/test_quest_macro_maps.py` checks every quest macro's. The local XYZ is in the game's own units, as its HUD and console print them: an interior row's is its reference's position in the master, less its room's recentre, divided by 4 (Arrille, placed at -257.1 -261.0 135.1 in his tradehouse, prints at -64 -65 34); a person a script moves into the row's room with PositionCell takes that position. An exterior row's local is its point at a quarter less its map's origin, z included, on every outdoor map (the engine's one rule): a town's origin is its centre at a quarter, z 0 (Balmora's is -5120 -3072 0), an open-world frame's its row of the image's world directory; the point is the row's reference where the masters place it (for a door placed in a room, its destination outside), else the row's global; a `cell "X,Y"` is the cell that holds the point. Neither the cell's own frame nor the global's z is a local: Selvil Sareloth, placed at -21226.6 -18292.2 1097.3 in Balmora, is at local -186.6 -1501.1 274.3. A spot near a reference (a sighting, a path grid point, a door's arrival beside another door) names no `ref`; the reference gets its own row. A recorded macro's rows are its recording's. [place-refs.json](place-refs.json), written by `tools/place_refs.py --data-files DIR --regions WORLD/regions.awr --write` from the masters and an image's world directory, holds the reference of every row with a ref and the origin of every map an exterior row's local is in, and `tests/test_macro_library.py` holds every row to it (`tools/place_refs.py --check` reads only the repo); a new row's reference or map goes in with the same command, `--fix` writes a refused row's local and cell from the masters and the rule, and `--spot FILE:LINE` splits a spot from its reference |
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

A value that must change in the run (a health read again after a fight) is checked the other way round: the step
reads it, a wait takes its line, and `if line "THE VALUE BEFORE"`, an `echo` naming what went wrong, `assert map NAME`
(a map no run stands on, named for the fault) and `end` fail the entry when it did not change. The weapon entries of
`mechanics/melee-ranged/` (since v0.0.76) do it so: `silver_blade_hurts_ghost` reads an ancestor ghost's health after
a Redoran guard's silver longsword has fought it, `silver_arrow_plain_bow_ghost` after the player's silver arrows from
a plain long bow, both at the gym's ring (map gym, Interior of the base game, local -60 80 17, facing east 090, tilt
0), and `actor_shield_breaks` waits for the readout's line of a person's shield that breaks there.

### Evidence levels and shortcuts

- A: the game's internal state verified (the console's answers, the state file).
- B: actual gameplay verified: the player does it as a player would.
- C: an end-to-end playthrough verified, from the title menu; from a loaded save it is "C from that save".

The shortcuts: `teleport`, `god`, `noclip`, `vanish`, `give-items`, `set-stats`, `character-preset`, `consume`,
`mark-recall`, `kill-hostiles`, `kill`, `checkpoint` (a save loaded that the entry did not make), `journal-set`,
`force-target` (the aim or the talk forced), `waypoint` (a scripted walk), `time-set`, `fault-inject`, `calm`,
`force-cast`, `gym-workout`, `console-equip`, `unlock` and `state-set` (since v0.0.76: the world's or the player's
state set as no play sets it). The checker finds them in the steps and refuses one that
is not declared, and (since v0.0.75) one declared that no step runs, since the row and the kind say what stood in
for the player: in an .awdbg script with its calls in place and its handlers' macros, and in a macro with an args
row by its own lines with any words, the rows of the macros it calls and its lines as every call in the library runs
them. A session's row is not refused that way, as the checker reads its harness words only in part (the look book's
`spot`, the probes). `dbg tp id ID [N] god` and `vanish` are `god` and `vanish` too, and the script host's summon
(`dbg mwscript summon`, a summoning effect landed with no cast) is `force-cast`. `dbg consume` and `aw_inventory use` are both `consume` (since v0.0.75): each calls the hook the
inventory window's Use calls without the window, so neither asks what opening it asks (the Inventory window allowed,
the werewolf form, the player's controls). The played way is the window itself: `dbg inventory use ITEM [COUNT]`
and `dbg inventory equip ITEM` open the inventory window with its own key and press its use key on the item's row (a
scroll's use casts it at once, as the player's does),
`dbg magic select ITEM` selects a scroll, a magic item or a spell in the Magic window with its own keys (then `dbg
ready magic` and the attack cast it), and `dbg autoheal` drinks its potion the same way as `dbg inventory use`
(since v0.0.75; its window lines are logged as its own); none of them is a shortcut ([Using, equipping and selecting by
script](../../docs/FS-UAE-DEVELOPMENT.md#using-equipping-and-selecting-by-script)), and a use stage of the quest
verdict holds the `inventory: use: done:` or `inventory: equip: done:` line ("items used played: ...").
`dbg inventory repair` (since v0.0.75) repairs every damaged weapon and armour piece with the repair tools carried,
each tool used from the inventory window with its keys and its repair list worked with Home, Down and Enter, and is
no shortcut either ([Repairing by script](../../docs/FS-UAE-DEVELOPMENT.md#repairing-by-script));
`call mechanics/repair/seg_repair_all TAG` runs it with the condition and Armorer read before and after. `dbg goto` and `dbg interact` walk by script (`waypoint`), with `tp` or `auto` also `teleport`.
`dbg interact` presses the use key only when the game's own focus (the one the key itself takes) is the target, and
fails otherwise, so it forces no target; `dbg autodialogue id`, `aw_aim`, `dbg npcs talk`, an aim set by `aw_placed`
and a console activate (`->activate`) do (`force-target`), and an interact after such an aim counts with it.
`dbg autodialogue` in a conversation that is open clicks the window as a player does and is no shortcut. A shortcut
on the mechanic under test caps the entry at A (a teleport cannot prove the doors, given items cannot prove the
barter), and C needs full gameplay from the title menu or a save.

Since v0.0.76 each row of the debug command list (`config/debug-commands.txt`) is found in both forms the console
takes: its `dbg` words and the command its route runs when typed straight (`dbg kill REF` and `chim actors kill REF`,
`dbg give` and `aw_inventory give`, `dbg maxstats` and `aw_levelup max`). `tests/test_macro_shortcut_catalogue.py`
walks the list and holds every row to its class, a shortcut or one word why it is none, so a new row fails it until it
is classed. `dbg kill` (a reference, the pick or `crime`) and `dbg despawn` alone are `kill`; `dbg view X Y Z YAW
PITCH` is `noclip` (it runs in noclip only) and `dbg view walk` a `waypoint`; `dbg cast spell` alone or with `list`,
and `dbg cast start`, only list and are no shortcut. A line that stands in for the player is a shortcut, `state-set`
where no other kind fits: a person or creature spawned (`dbg spawn`), a follower made, chosen or sent home without
its conversation (`dbg companion pick`, `test`, `choose`, `off` and their other names), a piece's condition set
(`dbg condition PIECE PERCENT`), the Tribunal assassin's attack made sure (`dbg dbattack`), a dialogue answer's
result script run without the conversation (`dbg mwscript result`), a script function that sets a rank, a faction, a
topic, a follower or a script (`dbg mwscript call pcraiserank`, `pcjoinfaction` and the like; a `get` function and
`pcexpelled` only read), the carried weight out of its rule (`dbg noburden`, `noweight`, `unburdened`), the weather
held (`dbg weather NAME` or `off`), the werewolf form without what brings it (`dbg werewolf on` or `off`) and the
sea current at the edge of the world taken away (`dbg worldbounds off`). `dbg cycleitems` gives and equips each item
it holds (`give-items`, `console-equip`), and `dbg levelup rest` moves the clock with no bed (`time-set`). A line is
left unclassed only with a reason that shows it reads and changes nothing. `dbg repair "TOOL"` is no shortcut: it
opens the repair window of a tool the player carries, and each try spends one of its uses as the window's own Enter
does (it does skip the inventory window's own checks, the Inventory allowed and the werewolf form). `dbg rest N bed
REF`, `dbg levelup bed REF` and `dbg levelup read REF` are no shortcut either: each is refused unless the player
stands within the use key's reach of that bed or book (the activate distance, more with Telekinesis), with a line
naming the distance, so the macro walks there first (`dbg goto ref REF walk path`).

Played and assisted (since v0.0.75). The kinds `full-gameplay`, `waypoint-assisted` and `recorded` are played: the
player's own keys and windows do it, on a route a script chooses for `waypoint-assisted`. The kinds
`teleport-assisted`, `forced-target`, `debug-intervention` and `gym-assisted` are assisted: a teleport, a forced
target, another debug shortcut or the stats gym's levels stand in for the player. The main quest chart shows each rung's
kind with its class and counts both.
`gym-assisted` (since v0.0.76) is a side run beside the played ladder: its character is levelled in the stats gym (the
level, attributes and skills set there) so that it reaches the later rungs early and finds their faults before the
played ladder's own levelling gets there. Such an entry visits the gym in its run (`gym/gym_enter` among the macros it
calls) or starts from the save of another gym-assisted entry; an entry that starts from such a save is gym-assisted
too, whatever it plays, as the save holds the gym's levels (the check refuses either otherwise). Its verdict names the
gym stage as `stage S by gym-levelled (needs: ...)` and ends `QUEST RESULT INTERVENED`; it is reported apart and never
counted as played. The played ladder levels only by real means: real fights, paid training with gold earned in play,
and the jump loop.
A run that took any of these never makes a played pass: a goto or interact run whose done line says
`teleport-assisted` (a `tp`, or an `auto` where the walk did not go on), and every step that ran `teleport`,
`give-items`, `set-stats`, `journal-set`, `god`, `noclip`, `kill`, `kill-hostiles`, `force-cast`, `console-equip`,
`unlock`, `consume`, `checkpoint`, `character-preset`, `mark-recall`, `time-set`, `calm`, `vanish`, `gym-workout` or
`state-set`.
The quest verdict (`tools/quest_ladder.py`) names each one by its stage and ends `QUEST RESULT INTERVENED`, never
`PASS`: a teleported leg or approach as `stage S evidence step 2 by teleport (needs: CAPABILITY)`, the capability the stage's
`needs` names (the walk across map borders, a silt strider ride, a boat ride, a guild guide, Levitate, a walk off the
path grid; "no capability named" without it), the others as `stage S by SHORTCUT` (rung 0 in the start stage). A
travel service ridden through the conversation's Travel row and the travel window, its fare paid from the player's
gold, is played; a ride with no fare taken is not: a row priced at nothing, or the town table a silt strider opens in
place of his own rows (`travel: open: Silt Strider: ...`, BALMORA-STRIDER-TOWN-TABLE-ONLY-75), holds its travel stage
only as `stage S by teleport (needs: ...)`. A ware bought on a merchant's Barter page with `dbg barter buy ITEM
[COUNT]` (the conversation's Barter row and the ware's row chosen with the window's own keys, the page's own trade
taking the gold at its price; [Buying by script](../../docs/FS-UAE-DEVELOPMENT.md#buying-by-script)) is played: its buy
stage holds the word's `barter: buy: done:` line for each ware it names, the gold paid taken from the player's and the
count carried up by the count bought, and the verdict names it ("purchases played: ..."); a ware given (`give-items`)
stays an intervention, in a buy stage too. A thing of the player's sold on the same page with `dbg barter sell ITEM
[COUNT]` (the Barter row, the Buy page's Sell row and the thing's row chosen with the window's own keys, the page's own
trade paying the price it offers; [Selling by script](../../docs/FS-UAE-DEVELOPMENT.md#selling-by-script)) is played
the same way: its sell stage holds the word's `barter: sell: done:` line for each thing it names, the gold received
added to the player's and taken from the merchant's and the count carried down by the count sold, and the verdict names
it ("sales played: ..."); gold given instead stays an intervention. A shortcut a rung still needs stays declared in its header and
its verdict says INTERVENED. The main quest's shared road segments (`seg_spared_door_leg`, `seg_walked_door_leg`,
`seg_urshilaku_door_out`, `seg_walk_to_door`) walk with `walk path` and never teleport: where the walk does not get
there, the leg fails by name. Where a cell of the way has no path grid and the straight line to a leg's target meets
rocks or a slope the road goes round, the leg runs the road's own points first with `seg_road_point X Y Z` (`dbg goto
point X Y Z run path`, since v0.0.75: a place with no object, reached within a route point's reach, a real walk with no
teleport and no forced position), as rung 1's legs 2, 6 and 7 do (east of Seyda Neen, and north of Pelagiad past Fort
Moonmoth) and the road from Balmora to Arkngthand and back. The points are computed, never guessed:
`tools/walk_route.py` plans them on the standing hull of a build's world (the collision the engine traces the
player's box through) from the master's land, the path grids where they
exist and the walk's slope and step limits, and prints the lines for the macro (`--macro`; `--compare` judges a
hand-written way by the same measures; `--swim` only where no dry way exists, each swim named with its length and the
creatures near it; `--levels`, or an end with its height, for the floors above the ground: a ramp round a tower, a
deck or a balcony over the land). `tools/road_point_check.py --world BUILD` judges every
`seg_road_point` line of the library against a build's ground as the engine judges a player standing on the point,
and lists the ones that would not count, the ones more than a step from their floor and the ones in the water
(`tests/test_road_point_world.py`). A point typed off the master's land record is checked so too: on a slope the
build's ground (the floor the player's box rests on) often stands over the record's height, and the last point of the walk
through Ghostgate (rungs 76 and 80) lay 40 under it until v0.0.76-dev3. A leg that still needs the teleport keeps `auto path` in a road stage whose `needs`
names the capability (`seg_assisted_door_leg`, or the leg written out in its rung).

The main quest's gold is one ledger over the whole ladder (since v0.0.75, `tests/test_quest_ladder_hortator.py`
`GoldLedgerTests`): from the census office's 87 (the master's answer adds it) through every reward and tribute the
rungs' stages name, every purchase at the price the merchant's page asks and every ride at the fare the menu asks
(the engine's own rules for the preset character: the record's terms, the same race, Personality, and the faction term
with the ranks the player holds at that rung, the Blades' promotions and the Ashlanders' clanfriend counted), and
every sale at what the page offers for the thing's record value. A buy or sell stage is one conversation, and each
accepted trade in it raises the merchant's disposition by one for the rest of it (iBarterSuccessDisposition; the
goodbye gives the old one back), so ten potions in one go cost a little less than ten times the first. The purse is
never set back to nothing: where it runs short, the shortfall is a named gap with the ledger's own size, to be covered
by gold the run earns on its road (a counted sale of loot it picked up), never by gold given. Every gold check in the
main quest's macros (`assert item gold_001 >= N`, or a wait for it) and every gold row of the verdict's start states
holds the purse the ledger carries at that stage (in rung 10 and from rung 53 on, the floor its next purchases need,
below), never a typed figure; a model run's purchase and sale lines are
checked against the same prices. There is no gap at the asked prices: rung 10 sells its three thugs' gear to Miun-Gei
for 99 gold (rung 10's sale asks 251 in the purse after it, which leaves 60 once rung 11's Progress of Truth is paid
at Jobasha's highest price), rung 15 the
iron battle axe and two unread scrolls to Ra'Virr for 63 gold, and rung 49 the Bonebiter Bow and the two Scrolls of
Vitality to Heifnir in Dagon Fel for 121 gold, before its second ship, and rung 50 the four Standard Restore Agility
and the Corprus weepings to Daynali Dren in Tel Mora for 68 gold, which pays her Standard Potion of Invisibility and
both boats and leaves the rung with more gold than it came with, for the bribes at Ald Daedroth, and rung 53 the four
Scrolls of Ondusi's Unhinging, Progress of Truth, the House Dagoth cup and the Ring of the Hortator to Berwen in Tel
Mora for 554 gold and the Madstone to Elegnan there for 662 gold, once the price of three of her wares is in her own
gold (the Barter page refuses an offer the merchant cannot pay, and the ledger refuses such a sale by name), which pay
the Zainab bride's clothes and the shoes for her chief. The bribes a persuasion pays are counted too: each success takes
the row's gold, and the ledger counts the model's run's successes (rung 51's five Bribe 10 for Hlireni Indavel, 50
gold) where in play the game's rolls decide them, so the rungs that spend read the player's own gold from the console
at their start and end, beside the ledger's figure, and from rung 53 on each gold check asks only what the rung's next
purchases cost up to its next sale (a floor), with the ledger's figure echoed beside the console's real purse, so it
fails only where the purse cannot pay what comes next; the purse is lowest after
rung 49's first ship, at 34, before its sale, and
up to rung 48 after rung 18's two rides back to Caius, at 46, before his orders' 800; after rung 12's ride back to
Caius, at 119, before his 200, it was lowest up to v0.0.79-dev2 (at 20, and in play too low for the fare), when the
thugs' gear was still carried to rung 15; rung 20 leaves Folvys Andalor's
two Exclusive Restore Health on her page.

## Running one

- In the game: type `dbg script run NAME` (also `dbgscript run NAME`). The image carries every entry the script
  browser lists and every file those entries run in `awdbg/` of the game folder (below, "The script browser"); any
  other entry: copy the `.awdbg` files it calls with it into `awdbg/` of the game folder (or of the remote console's
  folder). A file of the remote console's folder is found first.
- With the harness: `python3 tools/engine_smoke.py --macro NAME --out RUN ...`; or write the session with
  `python3 tools/macro_library.py session NAME --out FILE` for any tool that takes a session file (`--script FILE`).
  The harness loads the start map and waits until it is in play before the first step. Since v0.0.76 that wait goes
  on while the load moves, up to 150 s; a load that stands still for 30 s is stopped and examined as before, and a
  stop whose examination finds the map in play passes
  ([the smoke's in-play wait](../../docs/FS-UAE-DEVELOPMENT.md#engine-boot-and-map-load-smoke)).
- On a farm: `python3 tools/macro_library.py plan NAME` lists the runs of an entry or a stack as commands, with
  `{out}` for the run's folder and `{harness}` for the emulator's arguments; a run passes when every command does.
- From a waypoint save: an entry with `start: save NAME from ENTRY` runs on the saves a run of ENTRY kept. ENTRY's
  run keeps them with `--saves-out` (the plan adds it to an entry with a `saves` row): the game's `id1/saves` as the
  run left it, in `RUN/saves`. The next run takes them with `--saves-in RUN/saves` (the plan writes `{saves}` for that
  folder): they go into the play copy before the boot, and the session loads the quicksave (slot 0) of the character
  whose folder has the highest number, as the Load game menu picks one (`aw_quickload pXXXXXXXX 0`, then `Game
  restored` and the load awaited) before the script runs. `macro_library.py session NAME --saves DIR` writes that
  session. A run of ENTRY that wrote no quicksave leaves no waypoint: the session refuses it.
- From a named waypoint save: an entry with `start: save file NAME from ENTRY` runs on the same kept saves, and the
  session loads the file `saves/files/NAME.aws` by its name (`dbg loadgame file NAME`, then `Game restored` and the
  load awaited) before the script runs; `--saves-in` writes the kept `files` folder into the play copy with the
  character folders. The form decides: the quicksave form never loads a file that happens to be there, and the file
  form never loads the quicksave. ENTRY writes the file with `call mechanics/saves/console_named_save NAME` (the save,
  its line, the load of the same file and `Game restored`; an image without the console's saves quick saves and loads
  instead, and leaves no file), and its `saves` row names exactly the files it writes; a start whose ENTRY writes no
  such file is a broken save reference. The session's load of a named file has not yet been seen in play.

After every run, passed or not: `python3 tools/macro_library.py try NAME RUN --version V --commit SHA` records the
try from the run folder (below, "Tries and outcomes"); after a pass it also writes the entry's last-pass row, and it
renders the index and the quest pages again.

### The script browser

The game lists the library's runnable entries by their titles (`dbg scriptmenu`): every `.awdbg` entry that runs
alone (no `args` row, no `seg_` name, not a `draft`, no `menu: no`), and one more row, the whole main quest, which
plays the chain's rungs ([main-chain.json](main-chain.json)) one after another in one session. Its catalogue is
written from this folder by `python3 tools/macro_library.py catalogue` (on the output; `catalogue write DIR` writes it
and the files into DIR), and the image step (`tools/build_aga.py`, `stage_script_catalogue`, before the payload
preflight, so the layout plan counts it) writes it into `id1/awdbg/` beside every file those entries run (each
entry, the macros it and its handlers call, a recorded macro's recording), byte for byte, and records it in
`build.json` as `script_catalogue`. A library that does not check stops the image step.

The image stores each of these files under a name its disk holds (`macro_library.image_name`): the image's
filesystem holds 30 bytes per name, while a library name may be longer, and the image step knows `.txt` and `.awr`
files but not `.awdbg` or `.idx`. So in the image a script and `menu.idx` end in `.txt` (`menu.txt`,
`gym/kit_give.txt`), a recording keeps `.awr`, and a name that is still over 30 bytes is stored as `h` and the FNV-1a
32 hash of its whole name under `awdbg/` (in lower case) in 8 hex digits, with that extension
(`quests/main/h1a2b3c4d.txt`). The game asks for every script by its library name and finds the stored file by the
same rule (`engine/aga/src/aw_script.c`, `image_name`); the remote folder and the game's own scripts keep their names.
The staging step checks the names and the formats as the payload preflight does, and a test does the same in the
gate (`tests/test_script_catalogue.py`). On 23 December 2026: 191 entries, the main quest in 85 steps (84 rungs and
one bridge), `menu.idx` 23,094 bytes, 733 library files of 2,476,088 bytes.

`menu.idx` is text, one row a line, the fields between `|`:

| Row | Fields | What it is |
|---|---|---|
| `AWSM1` | | the first line |
| `#` | a comment | |
| `e` | `NAME`, `TITLE`, `CATEGORY`, `RUNG`, `START`, `LEAVES`, `KIND` | an entry the browser lists |
| `m` | `TITLE`, `FROM`, `TO` | the whole main quest: the `c` rows from rung FROM to TO |
| `c` | `RUNG`, `NAME`, `ROLE` | the main quest in one session, in order |

`CATEGORY` is 1 for the main quest, 2 the other quests, 3 the tests (mechanics, smoke, routes, sweep, regression) and
4 the gym. `RUNG` is the chain's number or `-`. `START` is `m:MAP`, `s:SAVE` (its character's quicksave), `f:SAVE` (the
named save file), `t` (the title menu) or `p` (in play). `LEAVES` is the `saves` row or `-`. `KIND` is one letter:
`f` full-gameplay, `w` waypoint-assisted, `r` recorded, `t` teleport-assisted, `x` forced-target, `d`
debug-intervention or gym-assisted (the browser shows both as a debug shortcut). `ROLE` is `r` for the rung's entry, `v` for a variant played in its place (the rung's entry takes
a shortcut and the variant, which starts from the same save, does not) and `b` for a bridge played after the rung
(the part one session plays on to the save the next rung starts from). The chain ends before the first rung whose
entry is not written yet.

A rung of [main-chain.json](main-chain.json) whose save another entry keeps (`keeps_in`) may name a `"bridge"`,
`{"entry": NAME, "why": ...}`: an entry that starts from a save the rung's own entry keeps (`start: save NAME from`
that entry) and keeps the save the next rung starts from, so one session plays on from where the rung ends
(`tools/main_chain.py check` refuses one that does not join both ends). Rung 1's is
`quests/main/from_caius_orders_to_puzzle_box`: rung 1's entry ends at Caius Cosades's orders and keeps
`caius_orders`, and the entry that keeps rung 2's `puzzle_box` (`chain_to_puzzle_box`) is a debug intervention, so the
bridge plays the same road (`seg_from_caius_orders` checks the place, the journal and the package first) and the
whole main quest takes no shortcut. The game's chain (`dbg scripts chain FROM TO`, in
[FS-UAE-DEVELOPMENT.md](../../docs/FS-UAE-DEVELOPMENT.md), "The whole main quest in one session") prints one line a
rung, counting a rung that took a shortcut as INTERVENED, never as a pass.

### Pictures and a log from the run itself

A macro can take its own pictures and keep its own console log, without the harness: `dbg screenshot [NAME]` writes the
frame as `shots/NAME.pcx` (or the next free `shots/shotNNNN.pcx`) in the game folder and prints one line with the
file and its place (map id, interior or exterior, base game, Tribunal or Bloodmoon, cell, region, global and local XYZ,
facing, tilt, game time and the clicked object); `dbg logtofile NAME` keeps the console's lines in `logs/NAME.log` and
puts the shots in `shots/NAME/`, and a second NAME starts the next segment
([Shots and console logs](../../docs/FS-UAE-DEVELOPMENT.md#shots-and-console-logs)). Neither is a shortcut: they change
nothing in play. A picture carries the palette shown on the screen, so a book or a scroll comes out in its paper's
colours; `tools/pcx_to_png.py` turns the pictures into PNG files. For example, a picture at each stage of a walk, one
log a stage:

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

### Saves from the console

A macro saves and loads with `dbg quicksave`, `dbg savegame [SLOT]`, `dbg quickload [SLOT]` and `dbg loadgame [SLOT]`
(SLOT: 0 to 20 or the slot's label, `Quicksave`, `Manual 1` to `Manual 4`, `Autosave 1` to `Autosave 16`), each
answering with one fixed line that names the slot, its file, the game time and the place, or why it was refused
([Saves from the console](../../docs/FS-UAE-DEVELOPMENT.md#saves-from-the-console)). `dbg savegame` never writes over
a manual save whose slot it was not given. `dbg savegame file NAME` and `dbg loadgame file NAME` write and load the same
save as a file of the game folder, `saves/files/NAME.aws` (NAME: 1 to 24 letters, digits, `-` and `_`), whose line ends
with the file's full path, to fetch from the emulator's disk. An image from before these commands has none of them: its
`dbg save status` lacks the line `Console saves:`, so a macro that must run there too asks for that line (`if line
"Console saves:"`) and takes `aw_quicksave` and `aw_quickload` otherwise. The library's macros do it through two
wrappers, `call mechanics/saves/console_quicksave` (waits 120 s for the save's line) and `call
mechanics/saves/console_quickload` (waits 300 s for `Game restored`), so a run on an older image still passes; the
save's `Saved Quicksave` line, which the quest ladder reads, is printed either way.
`mechanics/saves/save_walk_load_back` saves to a manual slot, walks, loads it back and checks the map, the place in
the slot's line and the journal.
`dbg savecheck` prints the game's state part by part with a hash (place, bars, character, inventory, journal, globals,
objects, actors, levelled, packages, spells, effects, standing, clock) and compares it with the mark the last console save took:
`mechanics/saves/save_load_all_parts` saves, loads and waits for `all 14 parts equal to the save of slot 1`;
`save_load_all_parts_map_change` does it across a change of map, after the check has named the place as changed. A
part the load did not bring back is named in the verdict line (`K of 14 parts differ from ...: NAMES`).
`mechanics/saves/other_build_kill_part1` and `_part2` keep a death over a load on a later build's image (since
v0.0.76, [Saves of another actor table](../../docs/SAVEGAME_PLAN.md#saves-of-another-actor-table-v0076)): part 1,
from the opening rung's save `seyda_released` outside the census office (map `seyda`, exterior, cell -2,-9, local
266.3 36.5 58.0, the exit door's destination, facing 45), walks to the shore mudcrab of Seyda Neen (reference 341046, placed at -15217.7 -67712.4
94.7), kills it in a fight, reads its record dead and keeps the named save `other_build_kill`; part 2 is run from that
run's saves folder on a later build's image whose actor table differs, and reads the mudcrab's record and dead count
dead after the load. At that load the console names what was kept and left out (`Actor records matched by reference
and record id: ...`).

### Save and load equivalence

The same play, run straight and run with a save and its load in the middle, must end in the same state. A rung marks
a stage boundary where a player could save with `call mechanics/saves/equiv_point LABEL`, and near its end `call
mechanics/saves/equiv_final LABEL` (LABEL: 1 to 17 of `a-z 0-9 - _`). In a run of the library each prints one echo
line and does nothing else. Its two sessions run the same entry with those two files' bodies replaced:

```
python3 tools/engine_smoke.py --macro NAME --equiv straight --out RUN-A [--saves-in DIR] ...
python3 tools/engine_smoke.py --macro NAME --equiv reload --out RUN-B [--saves-in DIR] ...
python3 tools/save_equivalence.py compare RUN-A RUN-B --point LABEL [--final]
```

(`tools/macro_library.py session NAME --equiv straight|reload` writes the session text alone.) Both sessions list the
game's state entry by entry with `dbg savecheck list LABEL [PART ...]`
([FS-UAE-DEVELOPMENT.md](../../docs/FS-UAE-DEVELOPMENT.md#saves-from-the-console)): one `sc|PART|KEY|FIELDS` line an
entry, between `dbg savecheck list LABEL: begin` and `dbg savecheck list LABEL: end, N entries`, the 14 parts of `dbg
savecheck` and `locals`, read from the game as it is now (the scripts' globals, quest indices, known topics and locals
from the interpreter itself, the actors of the place as they stand, every owner's effects with the time left).

| List | straight (`mechanics/saves/equiv_point_straight`) | reload (`mechanics/saves/equiv_point_reload`) |
| --- | --- | --- |
| `LABEL-before` | at the point | the save written into `saves/files/equiv-LABEL.aws`, then listed (it holds what the save itself writes, as `dbg savecheck`'s mark does) |
| `LABEL-at` | once the place has settled | the same file loaded, the place settled; `dbg savecheck` prints the save's own verdict before it |
| `LABEL-later` | ten seconds later | ten seconds later |
| `LABEL-final` | at `equiv_final` (`mechanics/saves/equiv_final_list`) | the same |

`tools/save_equivalence.py compare` judges, field by field:

- `load`: the reloaded run's `LABEL-before` against its `LABEL-at`, what the load gave back against what was saved;
- `at`, `later`, `final`: the straight run against the reloaded run; a field that already differed between the two
  runs' `LABEL-before` (each run's own pace, a roll before the point) is printed as `NOT JUDGED` and never judged
  across them, since the save cannot have caused it.

A difference is a `DIFF` line with its stage, part, entry and field and both values (`DIFF load objects ref:481184
fields: 01 before the save, 03 after the load`): the quest by its id, the item by its id, the actor by its reference,
a script's local by its object's reference, its script and the variable's slot in the script's declared order. The
differences the game makes by itself (the clock and `GameHour` running on, fatigue coming back, the people of the
place walking, an effect's time counting down) are allowed only by name in
[save-equivalence.json](save-equivalence.json): each allowance names one part, its entries by their key (a pattern
only for the actors of a place and the active effects; a script's locals by the script), each field it allows with a
tolerance, the stages where it holds and its reason. `tools/save_equivalence.py check` refuses one that would take a
whole part or a whole entry. `CONTROL` lines show what the straight run changed by itself between its own
`LABEL-before` and `LABEL-at`, the reading for a new allowance. The last line is `SAVE EQUIVALENCE RESULT PASS|FAIL
point LABEL: ...`; a list that is missing or cut (fewer lines than its end line counts) is a FAIL, never a pass.

`tools/macro_library.py check` checks each entry with a point in both forms, with the variants' bodies in place: the
executor's parts of 64 steps fall elsewhere then, and a line wait must still never open a part after the line it
waits for. The first entries with a point: `quests/main/opening_restart_to_seyda` (`released`: the first place a save
is allowed, the stage the game's scripts and dialogue set in the census office), `quests/main/opening_seyda_to_caius`
(`caius`: the arrival in Caius Cosades' house through its door, before his dialogue sets the quest's stages) and
`quests/main/from_heart_to_the_end` (`azura`: the Ring of Azura enabled by her script before the kept save, where a
reload that let the ring's own script run its cell-change branch again disabled it).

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
quest entry, the quest ladder's verdict. Each run's rows also carry its frame and combat figures, read from the
tables every `dbg logtofile` segment of the run wrote (`RUN/game-logs/NAME/frames.csv` and `combat.csv`): `fps_mean`
(all the frames over all their time), `fps_min` (the slowest second), `worst_frame_ms` and `slowest_second` (the
longest frame, its second, its segment and the place it was drawn at), `blows`, `hits` (the blows that landed),
`damage_dealt` (the player's blows on health) and `damage_taken` (the blows on the player's health); the summary prints
them under the run, or says the run wrote no tables. It exits 0 when every row passed, 1 otherwise, 2 when no run was
found.

### Save ancestry

A run that starts from the saves an earlier run kept judges only itself: its rung can pass in play from a save that an
earlier rung made with a teleport or a given item. `tools/save_ancestry.py` keeps the history of every kept save, back
to a new game, so a chain of rungs counts as played only when every rung in it was.

    python3 tools/save_ancestry.py write RUN --entry NAME [--start-saves DIR | --new-game] [--ladder LINE] [--commit SHA]
    python3 tools/save_ancestry.py check RUN/saves
    python3 tools/save_ancestry.py chart RUN/saves [RUN/saves ...]
    python3 tools/save_ancestry.py inspect SAVE.aws [...]

`write` puts `ANCESTRY.json` (schema `aw-save-ancestry 1`) beside the saves the run kept (`RUN/saves`, written by
`tools/engine_smoke.py --saves-out`). It holds:

- every save file with its size and SHA-256;
- the build and image of the run, the entry, its file's SHA-256 and the commit;
- the start: a new game (the entry starts at the title, or a `dbg completegamerestart` step and its "new game started"
  line), a map start, or the saves of an earlier run, with that run's record and its SHA-256;
- the quest ladder's result line for a quest entry, else the script's done line, and the run's kind (played or
  assisted, as the tries ledger reads it);
- every completed step that stood in for the player, by the macro checker's own shortcut rules (a teleport, a given
  item, set stats, god mode, noclip and the rest of the bypasses), with its line;
- the lane (honest, or the assisted lane of `dbg lane assisted`);
- the gym witnesses: a `dbg gym` step that went there or changed anything there (its listing words do not count), and
  any `aw_gym_` item id in the bytes of a kept save. The item check is an extra witness, never proof: the game takes
  the gym's copies away when the player leaves the gym;
- the debug-use mark of every kept save (`marks`: its path, state, word and kinds). The engine keeps it in the save
  itself ([the debug-use mark](../../docs/SAVEGAME_PLAN.md#the-debug-use-mark-v0076)): one bit for each kind of debug
  command that stood in for play (a gym visit, a teleport, items given, god mode, no-clip, stats set, a quest set, the
  world changed, the clock set, vanish), set where the command took effect and carried by every later save. New Game
  starts it clean and nothing in the game clears it. A save's mark is `clean`, `marked` (its kinds by name),
  `unknown` (a save of a build that keeps no mark, or a game loaded from one, never counted as clean) or `unreadable`.

`check` walks the chain from a record back to its origin and judges every record again by its own run, never by the
verdict written in it. It ends with `ANCESTRY RESULT UNINTERRUPTED`, `INTERRUPTED` (the rungs that were not played,
the oldest first) or `UNKNOWN`, and exits 0, 1 or 2. The chain is unknown, never uninterrupted, when a start save has no
record, when a record names a start record that is gone or was changed after it, or when a start save was changed
after its record was written. A map start is not a new game. Each record names its start record by its place beside
it, so the chain still reads when the run folders are moved together. A kept save whose debug-use mark has a kind set
makes its rung not played, even when the run's own lines show no shortcut (a command typed before the run, or in an
earlier session of that save); each run's line shows its saves' marks (`debug-use marks: 1 clean`).

`inspect` reads the kept save's own witnesses: for each file its debug-use mark (`debug-use mark CLEAN 0x8000`, or
`MARKED` with each kind by name and the commands that set it) and the `aw_gym_` item ids in its bytes. It exits 0 when
every save is clean and holds no gym item, 1 when a save carries a mark or a gym item, and 2 when it found none but a
mark is unknown or a file is not a readable save. The macro `mechanics/saves/debug_use_mark` makes the two cases in
play: from the opening rung's save `seyda_released`, outside the census office (map `seyda`, exterior, cell -2,-9,
local 266.3 36.5 58.0, the exit door's destination, facing 45), the named save `dbgmark_clean`, then `dbg god on` and the named save
`dbgmark_marked`; `dbg save status` reads the mark the next save carries before each save and after the second load.
Its two files are then read with `python3 tools/save_ancestry.py inspect RUN/saves/files/dbgmark_clean.aws
RUN/saves/files/dbgmark_marked.aws`.

`chart` gives two counts, kept apart: the rungs passed in play (each run judged by itself), and the longest
uninterrupted played chain from a new game.

### Trying a batch

```
python3 tools/macro_library.py batch --untried [--lanes N] [--json]
python3 tools/macro_library.py batch NAME [NAME ...] [--lanes N] [--json]
```

lists the batch that tries every entry with no try in the tries ledger (or the entries named; a stack, its entries),
each by the runner its plan names: `session` for an `.awdbg` entry or a plain session (one harness session,
`macro_library.py session`), `journey` for a journey (its parts, as the plan's commands run them) and `lookbook` for a
look book page (the book's session of that page). The runs are in chains: an entry that starts from a save comes
after the entry that keeps that save, in the same chain; an entry the batch would not run for its own try is put in
for its saves when an entry after it needs them (marked so, and tried again by the same run). The chains do not depend
on each other and can run side by side (`--lanes`, 4 by default); they are listed longest first.

An entry is not run alone, and the batch lists it under `LEFT` with the reason, when it is a stack (its entries are
run, each tried by its own name), a macro with an `args` row (it runs when an entry calls it), an entry that starts
`in-play` and is called by another entry (it runs inside them, from where they stand), or an entry whose start save
comes from no entry that runs alone. Named on the command line, an entry called by others is run all the same.

A runner of the batch keeps the ledger to the runs that ran:

- a try is read only from a run folder that holds the console log `try` reads (`logs/console.log`; for a journey a
  part's, for a look book run a session's);
- a run that starts from a save runs only after the run that keeps it passed; when a rung of a chain fails or does not
  run, every run after it that needs its saves is not run, and the batch's own summary says so, `not run (the chain
  stopped at rung N, NAME)`, with no try: the entry keeps no try and the next `--untried` batch lists it again.

The batch's time comes from the run times the ledger recorded (`took`, the median of an entry's tries). An entry
with none is counted at its budget, the run's timeout, without the session's start: the line says how many runs are
measured and how many are only budgeted, and a time with budgeted runs in it is an upper bound, never a measured one.

## Quest runs

A quest is played as one macro per stage of the quest, on the game's own executor: the way there (`dbg goto` and
`dbg interact`), the conversation clicked as a player clicks it (`dbg autodialogue`), a fight on the way
(`dbg fightallhostiles`, `dbg autoheal`) and assertions on the journal, the items and the player's health. The first
is `quests/main/opening_seyda_to_caius`: from the census office in Seyda Neen with the package and the orders (rung
0's waypoint save `seyda_released`, since v0.0.75), by road to Caius Cosades in Balmora, the package handed over and the Blades joined, the first orders
and the orders to see Hasphat Antabolis, all of it kept over a quicksave and its load. Its road is walked, every leg
(stage `road`, `walk_from` 1): the eight Balmora signposts by `dbg goto ref R run path` over the open world's map
borders (four: from the map of Seyda Neen to those west of Pelagiad, south of Fort Moonmoth, of Fort Moonmoth and of
Balmora), the door of Caius's house and Caius himself by `walk path`, the same road as `routes/walk_seyda_to_balmora`;
none teleports. Its start is rung 0's save (`quests/main/opening_restart_to_seyda`, the ship, the docks and the census
office played there), so nothing stands in for the player in it; up to v0.0.74 it started from the preset character
(`dbg aw hors`), which the chains of segments (`opening_chain_to_hasphat`, `chain_to_puzzle_box`) still do, declared
(stage `start`, its need: the ship, the docks and the census office played). Before the road, rung 1 and both chains
put on and ready the dagger the census office's back room gave (stage `armdagger`, `seg_arm_dagger`: `dbg inventory
equip`, a use stage, played), as the game's box there asks: the game leaves it carried, not worn, and a creature on
the road was fought bare-handed.

Run it with the harness, then read its log with the verdict:

```
python3 tools/engine_smoke.py --macro quests/main/opening_seyda_to_caius --map seyda --out RUN [the emulator's arguments]
python3 tools/quest_ladder.py RUN/logs/console.log
```

(`python3 tools/macro_library.py plan quests/main/opening_seyda_to_caius` prints the first command for a farm.) The
verdict ends with one line, `QUEST RESULT PASS ...` (exit 0), `QUEST RESULT FAIL evidence step N NAME (stage S): what
failed` (exit 1) or `QUEST RESULT INTERVENED (not a played pass): ...` (exit 3: every evidence step has its evidence, but some
only through a declared intervention inside the ladder, each row of them marked `INTERVENED`, never `yes`); `--json`
writes the same as JSON. Above it: each stage's step time, each road leg's outcome, way
(full gameplay, waypoint-assisted or teleport-assisted), place, time, tries and fights, the dialogue entries picked,
the events the run met, and the evidence of every evidence step.

The quest failure ladder, in order; the first evidence step without its evidence is the failure's kind. These are the
**evidence steps** of one entry; a **rung** is a different thing: one entry of the main quest's chain, from one kept
save to the next, numbered 0 to the end in `tests/macros/main-chain.json` and drawn rung by rung, with its files and how
to reproduce it, in [the main quest's page](../../docs/macros/quest-main.md#the-chain-rung-by-rung) (`python3 tools/main_chain.py check`
holds the chain closed, `list` prints it). The same check holds each hand-over: what a rung's start reads of the save
it loads (the map, a journal, an item, a death or a life, the health, the bounty, a global), the rung before reads in
its kept stage, after the save's load, at least as strictly, and so does each variant of it that writes that save; so
a save that lacks what the next rung needs stops the rung that kept it. After rung 51 a keep's gold read is the floor
the next start asks, never the ledger's figure (the bribes' rolls make the purse in play differ from it):

| Evidence step | Holds when |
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
  into the log, then the run stops with the event named, read as the step it interrupted failing. A skill raised on
  the road, and a level-up it makes due, show only as a held notice line ("You should rest and meditate on what you've
  learned."): no box and no event, so a walked rung goes on through them as the player does. The `levelup` event is
  the level-up box, which opens after a full rest asleep, by a script's EnableLevelupMenu or by `dbg levelup`.
  For a death the handler first waits, at most 30 s, for the death box (`waitfor screen death`), which the game
  draws once the death animation has run; a death whose box never comes fails the handler at that wait, its line
  naming the screen it read. The bound comes from the engine's numbers: the fall is the body's death group, 1.667 s
  for the assembled body, 1.042 s or 1.667 s for the baked bodies and 1.5 s with no body. The fall counts game time,
  at most 0.1 s a frame, and the wait counts real time, so 30 s covers frames of up to 1.76 s. The run's verdict
  names the outcome after "interrupted by death, which the run has no answer for": "died, the death box up" (with its
  buttons), "died, the death box did not appear within 30 s" (with the screen read, for example "menu" when there
  was no save to load) or "died, the screen read with no wait for the death box", which is what a handler without
  the wait gives (tests/test_quest_ladder_death.py).
- A box or window that stands when a save has loaded came before the script, so no handler sees it: the start
  segment of every rung that starts from a save reads the screen after the load (`assert screen game`) and fails
  at once, naming the screen, instead of walking behind it. Such a box is never clicked away by the macro.
- Each command whose outcome matters is followed by a `waitfor line` on its done line and a second one, `timeout 1`,
  on the outcome wanted, so the step that fails is the one that names the outcome. The two stay in one part: the
  executor runs a script in parts of 64 steps, and a line wait sees only the lines printed while the step before it
  and itself ran, in its own part, so a second wait that opened the next part would never see its line. Where the cut
  falls between them, the step waits once, on the outcome (the checker refuses a line wait that opens a part after a
  command or a line wait).

A road leg walks by the player's keys, along the path grid where the cells have one, and since v0.0.75 over the
borders between the open world's maps as a player does (the game's handoff loads the next map; the done line names the
borders walked over). With `auto` it teleports where the walk cannot go on (no route, blocked, a room); with `walk` or
`run` it never teleports and ends there by name. Its done line says which. A leg through a load door ends by its scene: `until map M tries 4` round the walk and the use, each try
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
Antabolis in the Balmora Fighters Guild (stage `guild`, a road of three legs, all walked: the door out of Caius's
house, the guild's ground floor door in cell -3,-2, then Hasphat on the guild's lower floor), asks his favor and
waits for the journal's index 5 of `A1_2_AntabolisInformant` (stage `favor`); `seg_end` closes the run.
`tools/quest_ladder.py` judges the chain as it judges the opening (`--quest quests/main/opening_chain_to_hasphat`, or
the last quest run in the log). The next rungs are added as segments in the same way, with their stages in the
chain's entry of `QUESTS`.

The same opening from the very start, as a player starts the game, is `quests/main/opening_from_title_menu`: the
running game ended to the title menu as at boot, its New game row and question picked with the menu's own keys
and the intro video watched (`mechanics/menus-options/seg_title_new_game play`, also run alone as
`mechanics/menus-options/newgame_from_title_menu`), then `seg_ship_hatch` and the other three segments with the
same character, to the census office's door. It keeps no save.

Rung 0, before the census office's door, is `quests/main/opening_restart_to_seyda`: a new game from its very start
played as a player plays it, in four segments whose words are the character. `seg_restart_ship NAME`: `dbg
completegamerestart skipintro` (every reset New Game makes, then the prison ship; stage `start`), then
`seg_ship_hatch NAME`: the name typed at Jiub's question and the guard's movement hint closed (stage `name`),
after the guard up the hold's stairs by walks to him until he has said his second line, and up through the hatch
(stage `hatch`, a road of one leg). `seg_restart_pier RACE`: down the plank to the dock guard and the race window (stage
`race`), then up the pier once he stands at his post (stage `office`). `seg_restart_register CLASS SIGN`: the clerk's
class (from the list), birthsign and review windows (stage `register`), the papers read and taken with the reader's
Take (stage `papers`), the hall door (stage `hall`), the dagger (stage `dagger`). `seg_restart_release`: the yard, the
ring, the captain's door, Sellus Gravius's Morrowind and duties topics (stage `duties`: A1_1_FindSpymaster 1, the
package) and the census office's door (stage `release`). The run plays Hors, a Nord Barbarian under the Steed; another
character is the same segments with other words (a race, class or birthsign by its id or its name, `_` for a space).
The character windows are worked with their own keys by `dbg charactermenu` (docs/FS-UAE-DEVELOPMENT.md, "Character
creation by script"); the verdict judges them as `chargen` stages, outside the ladder and played: each step's done
line, in order, with no FAILED line. Its quicksave is the waypoint save `seyda_released`. `tests/test_quest_ladder_restart.py`
plays its steps against a model of the game's lines: two characters pass, and a failing window, a missing greeting
and a run cut off on the ship fail at their stage. The papers, the dagger and the ring are judged by what their own
scripts do in the master, each effect after the use itself (`interact: use on ...`): the papers taken with the
reader's Take, then CharGenStatsSheet's box; CharGenDagger's box, then the dagger carried; the ring carried, then
CharGen_ring_keley's box. The courtyard barrel's use is the opening's own rule, which takes the ring at the use, so its
outcome is `message box` (the ring's script's box) or `item taken`. The same file keeps the v0.0.76-dev2 run's log,
cut to the lines the verdict reads, as a fixture: the whole opening passes on it, and the same log without one of
those lines, or with them before the use, fails the stage.

`quests/main/chain_to_puzzle_box` is that chain one rung further: the road into Arkngthand, Cells of Hollow Hand
(stage `ark`, five legs, all walked: out of the guild, then over the map borders by the points `tools/walk_route.py`
planned to the crank of Arkngthand's gate in cell 0,-2, both in the macro's own lines; `seg_ark_road`, the gate opened
with that crank and the door behind it used in one loop: the crank only when its script's own value says that the
gate is at rest, the run round to the door only when the same value then says that it turns, the door only from a
front that was reached, and a try short of any of them starts over with the crank; then the Hall of Centrifuge crossed by `seg_walked_door_leg` with its bandits fought back; then `seg_ark_box`,
the walk to the box, the bandits there fought when they fight the player), and the Dwemer puzzle
box used with the player's use key (stage `box`, a take stage: its script sets `A1_2_AntabolisInformant` to 7 and the
box is carried); `seg_kept_box` then checks the journal over a quicksave and its load (stage `boxkept`): every stage set
so far, the items, and each quest's status as `dbg quest ID` reads it (`stage N now, finished` or `active`). A take
stage has rungs 1, 2 and 6 to 8 (the item in its room, the approach, the item taken with its script's lines, the
journal index, the notice); the conversation's rungs have no place in it. That quicksave is the chain's waypoint save
`puzzle_box` (its `saves` row): slot 0 of the run's character. Not checked from a macro yet: the journal book's own
quest list and dated pages (the book opens with `aw_journal` and only a key closes it again).

`seg_ark_box` uses the box with the player's use key on the game's own focus only (since v0.0.75,
MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75). Up to v0.0.74 it carried a declared intervention for a fault of the game
(ARK-PUZZLE-BOX-NO-FOCUS-74, open: the use key could not focus the box from where the player stood, the line from the
eye meeting the Dwemer bookshelf it lies on): where the use ended `failed: blocked`, `misc_dwrv_ark_cube00->activate`
took the box from the console. That forced target is gone: a blocked use now fails the box's stage there by name, as
every other end of the use does, until the engine's focus reaches the box as a player's does.

Before the box the character arms, because the character the opening makes cannot win the fight beside the box
bare-handed. Since v0.0.75 (MSQ-FULL-GAMEPLAY-NO-SHORTCUTS-75) it buys what it needs with the gold it carries (87
from the census office and Caius's 200), as a player does: out of the Fighters Guild and into The Razor Hole (stage
`shoproad`, two legs of `seg_walked_door_leg`), the iron battle axe off Thorek's shelf on his Barter page (stage
`axebuy`, `seg_buy_razor_axe`), out and into the Guild of Mages (stage `healroad`), a Standard Restore Health
potion from Sharn gra-Muzgob's chest on hers (stage `healbuy`, `seg_buy_mages_heal`), then the axe put on with the
inventory window's own keys and readied (stage `arm`, `seg_arm_axe`: `dbg inventory equip`, a use stage, played),
and the road to Arkngthand leaves from the Guild of Mages' door. Up to v0.0.74 the axe and four potions were given
and the axe put on by the console (`give-items`, `console-equip`), a declared debug intervention (a `prep` stage in
`QUESTS`). One potion, not four: the gold has to last to rung 8's orders, and rung 7 buys a silver war axe; with
one the pages' asked prices (58 for the axe, 38 for the potion, 141 for rung 7's axe, from the gold ledger above)
leave 50 of the 287 gold, with a second potion 12. Selling
loot first would raise it: `dbg barter sell` does that since v0.0.75 (a sell stage), and this rung does not use it
yet.

`quests/main/from_puzzle_box_to_hasphat_notes` is the next rung as a waypoint entry: it starts from the save
`puzzle_box` (start `save puzzle_box from quests/main/chain_to_puzzle_box`), checks after the load what that save holds
(stage `start`), takes the box back to Hasphat Antabolis (stage `back`, five legs, all walked: `seg_walked_door_leg`
out of the cells, `seg_ark_out` out of Arkngthand, each door reached over the room's path grid with the bandits fought back on the way;
then the run over the map borders west to the guild's door in cell -3,-2 by the points `tools/walk_route.py` planned,
in the entry's own lines, the door used, and Hasphat on the guild's
lower floor; the open world outside Arkngthand is the map `vf1025`, cell 0,-2, as the build's door tables name
it), gives it under favor (stage
`boxgiven`, journal 10, the box taken) and asks him about the Sixth House (stage `notes`, journal 15, his notes for
Caius carried), then keeps the journal over the waypoint save `hasphat_notes` (stage `noteskept`).

`quests/main/from_hasphat_notes_to_sharn_orders` is the rung after it: from the save `hasphat_notes` it checks the
save's state (stage `start`), goes back to Caius Cosades (stage `caius`, three legs, all walked: the guild's ground
floor door, the door of his house across Balmora, Caius), hands him the notes under orders
(stage `notesgiven`, journal A1_2_AntabolisInformant 20, the notes taken), asks for orders again (stage `sharn`,
A1_4_MuzgobInformant 1: Sharn gra-Muzgob at the Balmora Mages Guild) and keeps the journal over the waypoint save
`sharn_orders` (stage `sharnkept`), reading each quest's status back with `dbg quest`.

`quests/main/from_sharn_orders_to_sharn_errand` follows from the save `sharn_orders`: the save's state (stage
`start`), the way to Sharn gra-Muzgob in the Balmora Mages Guild (stage `mages`, three legs, all walked: the door out
of Caius's house, the guild's street door in cell -3,-2, then down the guild to Sharn), her errand (stage `errand`,
A1_4_MuzgobInformant 10: the skull of Llevule Andrano), her directions to Andrano Ancestral Tomb with Fireblade and two
kinds of scrolls (stage `tomb`, 12), and the journal over the waypoint save `sharn_errand` (stage `errandkept`).

`quests/main/from_sharn_errand_to_llevule_skull` follows from the save `sharn_errand`: the road into Andrano Ancestral
Tomb (stage `tombroad`, one leg), the undead beside the skull fought and the skull of Llevule Andrano taken (stage
`skull`, a take stage of an item without a script: no journal index of its own), and the state over the waypoint save
`llevule_skull` (stage `skullkept`).

`quests/main/from_llevule_skull_to_sharn_notes` follows from the save `llevule_skull`: back to Sharn gra-Muzgob (stage
`sharnback`, ten legs, every one walked or run since v0.0.75: up the tomb's path grid to its way out, rung 1's
signposts by the run key over the map borders to Balmora, the door of Caius's house, the guild's street door, then
Sharn), the skull given under errand (stage `skullgiven`, A1_4_MuzgobInformant 15, the skull taken), her notes on the
Nerevarine cult (stage `cult`, 20, the notes carried) and the journal over the waypoint save `sharn_notes` (stage
`cultkept`).

`quests/main/tomb_walk_to_llevule_skull` plays the tomb that rung leaves to the teleport fallback: from the same save
`sharn_errand`. The tomb needs a weapon its ancestor ghost does not resist (a silver, magical or enchanted one): the
character is at level 1 there, and Fireblade, which Sharn's errand gave, is a short blade, a skill this Barbarian has
at 5, so against the ghost's evasion and Chameleon its hit chance is -10, while Axe is a major skill of the class.
Since v0.0.75 the road to the tomb is played (stage `tombway`, seven legs, none teleported): out of the guild by its
street door (leg 1, `seg_walked_door_leg`), across Balmora to Caius Cosades' house door (leg 2), then the signposts
of rung 1's road the other way, by the run key over the map borders, to the one west of Pelagiad (legs 3 to 7,
`seg_run_leg`). There the character buys the axe with the gold it carries: the run to the street door of Mebestien
Ence: Trader in Pelagiad and the door used (stage `shoproad`), the silver war axe from his chest on his Barter page
(stage `axebuy`, `seg_buy_silver_axe`), the axe put on with the inventory window's own keys and readied (stage
`tombkit`, `seg_tomb_kit`, a use stage, played), out of the shop and the run to the crossroads east of Seyda Neen
(stage `crossroads`). Its Restore Health potion is the one rung 2 bought, if the fights since left it. Up to v0.0.74 the
axe and six potions were given and the axe put on by the console (`give-items`, `console-equip`). Then the tomb (stage `tombroad`, five legs, every one on
foot) is run to from there (leg 1: neither that cell nor the tomb's has a path grid, so the run is straight), entered
(leg 2, a straight walk), its two hinged doors on the tomb's path grid route down opened (legs 3 and 4,
`seg_tomb_door`) and the skull reached (leg 5, `seg_tomb_skull`); the uses and the last steps walk, never the auto
way's teleport. The walks inside fight back while they go: every 2 s, while someone fights the player, the walk is
stopped (`dbg goto stop`), the attackers are fought and the walk starts again, until `dbg goto status` says nothing
runs. When the fight brought nobody down, as with someone behind a wall or a shut door, the walk is sent and waited for
to its end instead (`seg_tomb_fight_on`): it fights an attacker once itself and goes on. Before each door's use the player walks with the forward key to a point in front of the door's leaf (`dbg view
walk X Y`, map local units, the walk stopping within 12 of it); the use turns the view to the leaf itself, as the
mouse does (since v0.0.75, with no console facing before it, `dbg aim`, a forced target up to v0.0.74): a hinged
door's room keeps a square round its hinge that holds every pose, the use measures the door by that square, and from
beside the doorway inside it its aim points missed the leaf (DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74). After the use the
player walks out of the leaf's swing to a point on the route beside the door and waits two seconds: the leaf turns a
quarter turn into the side the route comes from and stops while the player stands in its way, so from inside its swing
it stays across the doorway and the next walk is blocked there. A door that stands open already, as `dbg door list`
says, is not used: the use would close it. Its verdict fails a leg of either road that
teleported, and a walk on which none of the tomb's eight undead (their references from the master) was fought; it
names the ones fought. Then the same take and kept stages, and the same waypoint save `llevule_skull`. The kit keeps
the result INTERVENED (given and equipped by the console) until the potions and the axe can be bought with the gold
carried.

`quests/main/from_sharn_notes_to_blades_apprentice` follows from the save `sharn_notes`: back to Caius Cosades (stage
`caiusagain`, three legs, all walked since v0.0.75: the guild's street door, the door of his house, Caius), Sharn's
notes handed over under orders (stage `promoted`, A1_4_MuzgobInformant 25 below level 3, the notes taken and the rank of
Blades Apprentice), his two intervention scrolls under Blades Apprentice (stage `apprentice`, 55) and the journal over
the waypoint save `blades_apprentice` (stage `apprenticekept`). Caius's next orders need the character at level 3, so
the rung after it starts by earning two levels in play.

`quests/main/from_blades_apprentice_to_vivec_informants` follows from the save `blades_apprentice`, with the character
at level 1 (stage `start` reads the level after the load). Caius's next orders need level 3. Since v0.0.75 the levels
are earned by the player's own jump key in Caius's house (`seg_jump_level`, stages `jumptwo` and `jumpthree`):
Acrobatics is a minor skill of the preset Nord Barbarian and each jump is one use of it, so the jump key is held for
forty seconds a try and let go, and `dbg levelup` reads the progress after each try until it reads a level-up due. The
loop ends on the game's own level progress, so whatever the roads before already earned counts and only the rest is
jumped; from nothing earned the two levels take about 1367 and 2033 jumps (Acrobatics 15 to 25, then 25 to 35). `dbg
jump` before and after the loop gives the jumps the game's rules made, and the verdict names the skill's value before
and after, the jumps and the stage's minutes ("skills trained in play"). Up to v0.0.74 two declared visits to the stats
gym trained Axe at its ring (a teleport, the gym's axe kit given, a mudcrab spawned), and the result was INTERVENED; a
trainer is no way here, as the gold carried into the rung is below one session of the cheapest skill. Each level is
followed by the level-up played (stages `boxtwo` and `boxthree`: `seg_levelup_box`, rests in Caius's bed, which has no
owner, by the rest window's own rules with `dbg rest 8 bed 57329` until a full night passes (from within the use
key's reach of the bed, walked to on the house's path grid first and again after a fight; since v0.0.76 the rest is
refused farther away), then `seg_levelup_coins`,
the level-up box's coins on Strength, Endurance and Agility and its OK, each a press and a release of the left button
through `dbg pointer`). The training and the level-up stages are played and named apart in the verdict ("skills
trained in play", "level-ups played"). A woken rest gives no level-up and is counted. `seg_rest_bed` takes the rest again after any
wake, in one loop with a cap of six rests: an assassin from Tribunal's attack on a sleeper (below level 4 at most
three in all, each with a timed notice and no box) is fought on the next try, and a dream's box (the main quest's four
dreams, each once, a single Ok button) is pressed by the chain's handler, `on messagebox call
quests/main/seg_box_ok`, while the rest's wait waits: the box's height follows its text, so the pointer goes down the
screen's middle column in steps smaller than a button, `dbg screen` after each, and the button is pressed at the step
where the report shows the Ok button under the pointer (`"hover":true`). Since v0.0.75 the handler is one loop that
ends only when the game screen is back: a script may show its next box as the last one closes (Fargoth's ring in
the opening shows two), each is answered the same way, a second after each press lets the next box open, and the
column is walked round from its bottom back to its top, since each new box puts the pointer in the screen's middle;
nothing is moved or pressed once the box is gone, and a box that never closes runs the loop out of its 99 tries. A run that reaches the cap fails at the loop's
end, and the verdict names the rests and what woke them. Then Caius's orders at level 3 (stage `informants`:
A1_V_VivecInformants 1, 200 gold and his note naming three informants in Vivec) and the journal over the waypoint save
`vivec_informants` (stage `informantskept`, the level read back too). Nothing in the rung stands in for the player:
its kind is waypoint-assisted for the walks to the bed and to Caius.

`quests/main/from_vivec_informants_to_mehra_milo` is rung 9, the first of the three Vivec informants, from the save
`vivec_informants`, played from Caius's house to her, no stage held by an intervention (since v0.0.75; up to v0.0.74
one teleported leg from Balmora). The way out (stage `portroad`, `seg_strider_to_vivec`, two legs walked: Caius's
door, then across Balmora to the silt strider's caravaner Selvil Sareloth); the ride (stage `strider`, a travel stage:
his window opened by the use key, his Travel row chosen with `dbg autodialogue guided service:travel`, the menu's
Vivec row ridden with `dbg travel ride vivec`, and the player's gold read with `player->getitemcount gold_001` before
the ride and after the arrival: the verdict needs the two reads to differ by exactly the fare paid); the way to her
(stage `library`, `seg_mehra_milo`, three legs walked from the strider port: over the canal walkways to the Hall of
Wisdom's north door, the Hall's door to the Library, then Mehra Milo); her first greeting (stage `milo`: she asks the
player to follow her and walks off to the back of the library); her greeting there once her walk is done (stage
`backroom`, `seg_mehra_backroom`: a short wait, then she is used again until that greeting answers); Progress of Truth
and the Nerevarine cult (stages `truth` and `milocult`, A1_10_MehraMilo 30 and 50); the journal over the waypoint save
`mehra_milo`. The two greeting stages ask no topic: the game picks a greeting as the window opens and runs its result,
so their evidence is the journal index set between the use's start line and its `dialogue opened` line
(`tools/quest_ladder.py`, a talk stage with `greeting`). Every leg is `walk path`: a leg the walk cannot finish is
tried four times, a fight first when someone fights the player, and then the run stops there and the verdict names the
leg.

`quests/main/from_mehra_milo_to_huleeya` is rung 10, the second of the three Vivec informants, from the save
`mehra_milo`: the road to Huleeya in the Black Shalk Cornerclub (stage `cornerclub`, five legs walked door by door from
the Library, never the teleport); her friend's bookstore, the troublesome fools and travel together with its first answer (stages `huleeya`,
`fools` and `travel`, A1_7HuleeyaInformant 1, 2 and 18: she follows the player, and three thugs in the club attack).
The thugs are fought (stage `thugs`, `seg_huleeya_thugs`): a fight stage, outside the ladder like a level-up and
played, named in the verdict ("fights played: ..."); its evidence is a thug engaged by `dbg fightallhostiles`, by
reference, and all three read dead with `waitfor dead`. Talking them round instead needs their disposition at 60 and
the persuasion window, which `dbg autodialogue` has no step for yet, so the fight is the path played. Since v0.0.75
their gear is then taken from their bodies (`seg_huleeya_gear`; the stage also needs each body's OK line): armour,
clothes and their swords, for the sale later in the rung; their records carry no gold. Since v0.0.79 each body is searched and
disposed of (`dbg npcloot REF dispose`: the window's own Dispose of Corpse takes all that is on it and removes the
body), in up to three rounds (`seg_huleeya_bodies`): bodies fall on one another, and the use key finds the upper one
only. Their throwing knives and stars come along; the fight may have spent some, so nothing counts on them. Then
the walk with her following (stage `escort`, two legs on foot, never the teleport, which would leave her behind: the
club's door, then the Lower Waistworks to the door of Jobasha's Rare Books), a few seconds at each door for her to come
up.
Through that door (stage `arrival`, `seg_huleeya_jobasha`) her script sets 20 and greets the player: an arrive stage,
whose evidence is the index set after the door in the room it leads to (her script runs on her entity, which is there
only when she came along) and then the window her greeting opens. Then the Nerevarine cult (stage `cult`, 50, her
notes for Caius). Since v0.0.79 the thugs' gear is then sold in the same waistworks: on foot to Miun-Gei's shop
(stage `saleroad`, two legs) and a sale on his Barter page (stage `thugsale`, `seg_sell_miungei_gear`, a sell stage,
played: the weapon put away, the cheapest first, each sale waiting for its done line, then the throwing knives and
stars by tens as far as they go; the purse read before the first sale and after the last, higher by what the sales
paid, and at least 251 then). It comes after the delivery, since every door on the way is a place where a follower can
be left behind. Then on foot back to Jobasha's (stage `shopback`, two legs) and the journal over the waypoint save
`huleeya`.

`quests/main/from_huleeya_to_addhiranirr` is rung 11, the third of the three Vivec informants, from the save
`huleeya`, which leaves the player in Jobasha's Rare Books: a copy of Progress of Truth bought on Jobasha's Barter
page (stage `truthbook`, `seg_buy_truth_book`, a buy stage, played since v0.0.75: the book Caius asks for before the
report of rung 12; no merchant carries it in its record or a container, Jobasha owns the copy on his shelf, and a
Barter page offers what its merchant owns in the cell; the verdict checks the purchase's done line, its gold taken
from the purse and the count carried up by one); Addhiranirr in the St. Olms Underworks (stage `underworks`, one leg,
and stage `addhiranirr`: her talk about the Census and Excise agent who hunts her, A1_6_AddhiranirrInformant 12);
Duvianus Platorius in the St. Olms Waistworks (stage `duvianus`, one leg, and stage `lie`: asked about her, the first
answer of his Choice, that she took a gondola to the mainland, 15; the third answer sends him to her, the path that
angers her); back to her (stage `back`, one leg), her greeting's thanks for Duvianus gone (stage `thanks`, a greeting
stage, 30); the Sixth House cult (stage `sixth`, 45, the index Caius's report checks for exactly); the journal over
the waypoint save `addhiranirr`, the book carried. The three roads are walked door by door (`seg_door_leg`, `walk
path`), never the teleport: a leg the walk cannot finish stops the run there by name.

`quests/main/from_addhiranirr_to_caius_report` is rung 12, the report on the three Vivec informants, from the save
`addhiranirr`, the copy of Progress of Truth bought in rung 11 checked carried at the start (Caius's answer that sends
the player for a copy comes before the report in the master's order, so without the book the report never fires); the
way up and out (stage `portway`, `seg_vivec_portway`, four legs walked: the Underworks' door to the Canalworks, the
Canalworks' door to the Waistworks, the Waistworks' door out to the waist walkway, then over the canal walkways to the
silt strider's caravaner Adondasi Sadalvel); the ride (stage `striderback`, `seg_strider_to_balmora`, a travel stage:
his Travel row, the menu's Balmora row ridden by its keys, the gold read before and after, lower by the fare); the way
to Caius (stage `caiusreport`, two legs walked: across Balmora to his door, then Caius); the report under orders
(stage `report`: A1_V_VivecInformants 50, the rank of Blades Journeyman and 200 gold, after the book and Huleeya's
notes are checked carried); the journal over the waypoint save `caius_report`. The expansions mark
A1_V_VivecInformants 50 finished, and the kept stage reads it so. Up to v0.0.74 one teleported leg from Vivec stood in
for the way back and the book was given by the console here; since v0.0.75 the rung is played, no stage held by an
intervention.

`quests/main/from_caius_report_to_zainsubani` is rung 13, the Ashlander informant, from the save `caius_report`:
Caius's next orders (stage `zainsubani`: A1_11_ZainsubaniInformant 1 and 100 gold; his script counts a day from the
report, and the first frame after it already counts one); the way out (stage `portroad`, `seg_strider_to_aldruhn`, two
legs walked: Caius's door, then across Balmora to the silt strider's caravaner Selvil Sareloth); the ride (stage
`strider`, a travel stage: his Travel row, the menu's Ald-ruhn row ridden by its keys, the gold read before and after,
lower by the fare); the way to Codus Callonus's bookshop (stage `bookshop`, `seg_codus_bookshop`, two legs: a run over
the map border into Ald-ruhn to his door, then the door); a copy of Words of the Wind bought on his Barter page (stage
`giftbook`, `seg_buy_gift_book`, a buy stage, played since v0.0.75: of the three books of Ashlander poetry Hassour's
answers take, it is the one he does not own; no merchant carries it in its record or a container, Codus Callonus owns
the copy on his shelf); his door back out (stage `bookout`, one leg); the way to Hassour Zainsubani (stage `aldskar`,
`seg_aldskar_road`, three legs: across Ald-ruhn to the Ald Skar Inn's door, the door, then him, walked); his business,
the gift customs and a thoughtful gift (stage `customs`, 20: he loves poetry); the gift taken (stage `gift`, 32) and
his notes on the Ashlanders (stage `hassournotes`, 50); the journal over the waypoint save `zainsubani`. Up to v0.0.74
one teleported leg from Balmora stood in for the way and the book was given by the console; since v0.0.75 the rung is
played, no stage held by an intervention.

`quests/main/from_zainsubani_to_urshilaku_orders` is rung 14, from the save `zainsubani`, played from the inn to
Caius, no stage held by an intervention (since v0.0.75; up to v0.0.74 one teleported leg): the way out (stage
`portway`, `seg_aldruhn_portway`, two legs: the inn's door, then a run over the map border to Ald-ruhn's silt strider
and its caravaner Navam Veran); the ride (stage `striderback`, `seg_strider_navam_to_balmora`: his Travel row, the
menu's Balmora row, the gold read before and after); the way to Caius (stage `caiusurshilaku`, two legs walked: his
door, then Caius) and his answer to orders with the notes reported (stage `urshilaku`): three Continue choices, each
the window's only button, then a promotion, 200 gold, the decoded package and A2_1_MeetSulMatuul 1; the journal over
the waypoint save `urshilaku_orders`, where A2_1_MeetSulMatuul 1 reads active (the expansions mark its 60 finished)
and A1_11_ZainsubaniInformant 50 finished.

`quests/main/from_urshilaku_orders_to_bonebiter_orders` is rung 15, Meet Sul-Matuul in the Urshilaku camp, from the
save `urshilaku_orders` (stage `start` also checks the 524 gold the ledger carries there, the tribute's 200 in it),
played from Caius's house to Sul-Matuul, no stage held by an intervention (since v0.0.75; up to v0.0.74 one teleported leg from Balmora), the way
the game's own directions give it ("many footsteps east of the village of Khuul"). Out of the house into the Balmora
Guild of Mages, walked (stage `guildroad`), and the four Restore Agility potions its merchants own bought on their
Barter pages, one from Ajira's chest and three from Sharn gra-Muzgob's (stages `ajirabuy` and `sharnbuy`,
`seg_buy_guild_agility`, played since v0.0.75: rung 16 drinks them after the Bonebiter Bow's wraith); out of the guild
and down the street in by Ra'Virr's lower door, walked (stage `traderoad`), and a sale on his Barter page (stage
`gearsale`, `seg_sell_ravirr_gear`, a sell stage, played since v0.0.75: the iron battle
axe and the two Scrolls of Taldam's Scorcher no rung reads, the cheapest first, each sale waiting for its done line,
371 gold before and 434 after, the gold the healing of rung 16 and the rides of rung 18 need); out by his own door
and across Balmora to the silt strider, walked (stage `portroad`), the ride to Ald-ruhn (stage `strider`,
`seg_ride_selvil_to_aldruhn`); Ald-ruhn's caravaner Navam Veran walked to (stage `navamroad`,
`seg_strider_navam_to_khuul`) and the ride to Khuul (stage `striderkhuul`), each ride with the gold read before and
after, lower by the fare; then stage `zabamund`, three legs: a run east from Khuul over the open world's map borders
to Zabamund's yurt door (`seg_khuul_to_camp`; the cells between Khuul and the camp have no path grid and are crossed
straight, over a ridge that is not yet seen climbed in play: a ridge the run cannot climb stops it there by name), the
door, and Zabamund inside (`seg_zabamund_tribute`). His Nerevarine prophecies, whose fourth Choice row is the tribute
of 200 gold (stage `tribute`, A2_1_MeetSulMatuul 35: the gold taken; the other rows need level 6, reputation 20 or
Speechcraft 30); three legs to Sul-Matuul in the Ashkhan's yurt, all walked (stage `ashkhan`): out of Zabamund's yurt
by its door into the camp (`seg_urshilaku_door_out`: the leg ends by its scene, the camp's map `vf0747`, as a door leg
does; a loop on the door's arrival line never ends, as an until's end reads a line over its body's last two steps
only), across the camp to the Ashkhan's yurt and in by its door (`seg_walked_door_leg`), and to Sul-Matuul inside; the
Nerevarine prophecies by the link in his greeting, then his initiation rite by the link in that answer (stage `rite`,
40: fetch his father's Bonebiter Bow from the Urshilaku Burial Caverns) and the caverns by the link in the rite's
answer (stage `caverns`, 42); the journal over the waypoint save `bonebiter_orders`, where A2_1_MeetSulMatuul 42 reads
active.

`quests/main/from_bonebiter_orders_to_bonebiter` is rung 16, the Bonebiter Bow, from the save `bonebiter_orders`. The
bow is placed nowhere in the world: the wraith of Sul-Senipul carries it, at the end of Urshilaku, Juno Burial (level
10, 200 health, attacks on sight, immune to normal weapons). Out of the Ashkhan's yurt and across the camp into the
Wise Woman's yurt, walked (stage `healroad`, two legs); all the Restore Health Nibani Maesa has, three Cheap and one
Standard, bought on her Barter page, and the silver war axe readied that rung 7's kit gave and equipped, the wraith
resisting the iron battle axe of rung 2 (stage `bowkit`, `seg_buy_nibani_heal`, a buy stage, played since v0.0.75; up
to v0.0.74 an axe and ten potions given and the axe equipped by the console); seven legs into Juno Burial, walked
(stage `juno`, since v0.0.75; up to v0.0.74 one teleported leg): out of the Wise Woman's yurt into the camp, a run
over the map borders to the caverns' door (`seg_juno_road`), and door by door through Astral, Karma and Laterus Burial
(`seg_walked_door_leg`, their undead fought on the way) to the wraith; Astral and Karma Burial's path grids are in
parts, so a walk goes over a grid as far as it joins and straight from there, a try that stops short starting again
from where it stopped (not yet seen in play); the wraith fought by `dbg fightallhostiles` until no one fights the
player, read dead and its body searched for the bow with `dbg npcloot` (stage `wraith`, a fight stage whose verdict
also needs the search's OK line and the bow's Event line); the four Restore Agility potions bought in rung 15 drunk
with the inventory window's own use (`dbg inventory use`), for the Damage Agility the wraith casts with the bow (stage
`restorekit`, a use stage, played since v0.0.75; before it `aw_inventory use`, the `consume` shortcut, and up to then
five given here); the state over the waypoint save `bonebiter`, the wraith still dead after the load. Taking the bow sets no
journal index, so the chart names this rung on the Meet Sul-Matuul row itself.

`quests/main/from_bonebiter_to_nibani_test` is rung 17, the end of Meet Sul-Matuul, from the save `bonebiter`, played
from Juno Burial to Nibani Maesa's test, no stage held by an intervention (since v0.0.75; up to v0.0.74 one teleported
leg): seven legs back to Sul-Matuul, walked (stage `ashkhanback`: door by door down through Laterus and Karma Burial
and up through Astral Burial to its door out, a run over the map borders to the camp and in by the Ashkhan's yurt's
door, `seg_caverns_to_camp`, then him) and the bow shown under initiation rite by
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
`nibani_test` (stage `start` also checks level 3: the cautious answers below need a level under 6): the way back to
Caius in Balmora, played (since v0.0.75; up to v0.0.74 one teleported leg): out of the wise woman's yurt and a run
west over the map borders to Khuul's silt strider (stage `campout`; the run east of rung 15 the other way, over the
same ridge), Seldus Nerendus's ride to Ald-ruhn (stage `striderald`), Navam Veran walked to (stage `navamroad`) and
his ride to Balmora (stage `striderback`), each ride with the gold read before and after, then Caius's door and Caius,
walked (stage `caiussixth`). Caius asks whether the player is ready for a very tough assignment, and the rung takes
the cautious way, each answer in a conversation of its own, orders asked by the link in his greeting: willing but
cautious (stage `cautious`, A2_2_6thHouse 1: 400 gold to train with first); asked again, still cautious (stage
`freelance`, 2: more freelance work first, no gold); asked a third time, ready for anything, and its Continue (stage
`sixthhouse`, 5: the Sixth House base near Gnaar Mok, Dagoth Gares to kill, 400 gold); the Sixth House base asked by
the link in that answer (stage `basetold`, 7: Raesa Pullia at Fort Buckmoth has the details). Choosing ready at once
sets 5 without 1 and 2. The journal over the waypoint save `sixth_house_orders`, where A2_2_6thHouse 7 reads active
and the 800 gold is carried.

`quests/main/from_sixth_house_orders_to_raesa_report` is rung 19, from the save `sixth_house_orders`: the way to Raesa
Pullia, Champion of Buckmoth Legion Fort, played (since v0.0.75; up to v0.0.74 one teleported leg): Caius's door and
across Balmora to the silt strider, walked (stage `portroad`), the ride to Ald-ruhn with the gold read before and
after (stage `strider`), a run over the map borders to the fort's gate, the gate and Raesa, walked (stage `buckmoth`);
the Sixth House base asked by the link in her first greeting, then its Continue (stage `raesa`, A2_2_6thHouse 10: the
patrol's one survivor died of corprus, the cave he called Ilunibi is not on the maps, ask the locals of Gnaar Mok).
The journal over the waypoint save `raesa_report`, where A2_2_6thHouse 10 reads active. Index 20 of the quest (a Gnaar
Mok scout's directions) is written by no entry or script of the three masters: the locals' answers about Ilunibi only
mark Khartag Point on the map.

`quests/main/from_raesa_report_to_ilunibi_mouth` is rung 20, from the save `raesa_report`: the way to Balan, a scout
of Gnaar Mok in Druegh-jigger's Rest, played (since v0.0.75; up to v0.0.74 one teleported leg): out of the fort (stage
`fortout`); a run over the map border into Ald-ruhn to the Temple's door and the door (stage `templeroad`); the
Restore Health for the caves of Ilunibi bought on the Temple healers' Barter pages (stages `healbuy` and `priestbuy`,
`seg_buy_temple_heal`, buy stages, played since v0.0.75: her five Cheap from her record and five Standard and two
Quality from her chest, Lloros Sarano's five Cheap and five Bargain, 549 gold and 575 points of healing, all that
rung 21 has, nothing given; her chest's two Exclusive stay on her page, beyond the gold ledger; the 800 gold of
Caius's orders goes on them, so the checks after it ask for the purse the gold ledger carries, not that gold);
the Temple's door back out and a run over the map border to Ald-ruhn's silt strider (stage `templeout`), the ride to
Khuul (stage `striderkhuul`), a run to Khuul's dock (stage `khuulport`) and Talmeni Drethan's ship to Gnaar Mok (stage
`ship`), each ride with the gold read before and after, then the shack's door and Balan, walked (stage `gnaarmok`);
the topic Ilunibi (stage `scout`: an answer that marks Khartag Point on the map and sets no index, so the stage's rung
7 is the journal read at 10 after it, and it has no rung 8); out of the shack, a run over the shallows to the cave's
door on Khartag Point (no dry land joins Gnaar Mok to it, so the run wades and swims; not yet seen in play) and the
door used as the player uses it, a straight walk, into Ilunibi, Carcass of the Saint (stage `ilunibi`, three legs; up
to v0.0.74 a teleport to the door). The journal over the waypoint save `ilunibi_mouth`, where A2_2_6thHouse 10 reads
active. A talk stage of the ladder whose answer moves no index names the index it holds at (`holds`).

Rung 21, `quests/main/from_ilunibi_mouth_to_souls_rattle`, starts from `ilunibi_mouth`, the Restore Health bought in
rung 20 carried, and walks the caves of Ilunibi down to Soul's Rattle, where Dagoth Gares waits. No kit since v0.0.75
(up to then thirty Standard Restore Health given, `seg_ilunibi_kit`, no longer called and since v0.0.75 giving
nothing: it reads the Restore Health carried, 575 points bought in rung 20, where the thirty gave 1500; the v0.0.75-dev2
run died in Marowak's Spine after drinking eight of the ten Standard rung 16's kit gave then, 400 points, before rung
16 restored the Agility). Then three legs on foot through the rooms' load doors (the Carcass of the Saint to
Marowak's Spine, then to the Blackened Heart, then to
Soul's Rattle), each with `seg_walked_door_leg`: the walk over the room's path grid fights back while it goes, as the
tomb walk's does (stopped while someone fights the player, the attackers fought, walked on; an attacker that the
fight cannot reach stops the walk once, and the next walk goes to its end), then the door used, its
room waited for. The stage `caves` is a played walk (no teleport from leg 1) and must fight at least one of the rooms'
own sleepers or levelled creatures, which `dbg fightallhostiles` names by the placed reference (a levelled point's
creature keeps the list reference's id). The run leaves `souls_rattle`, saved with no one fighting the player,
A2_2_6thHouse still active at 10.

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

`quests/main/from_dagoth_gares_to_corprus_orders` is rung 23, from the save `dagoth_gares`: the way back to Caius
Cosades in Balmora, played (since v0.0.75; up to v0.0.74 one teleported leg): up through the caves of Ilunibi door by
door and out, then over the shallows to Gnaar Mok's dock (stage `caveout`; waded and swum, not yet seen in play),
Valveli Arelas's ship to Khuul (stage `shipkhuul`), a run to Khuul's silt strider (stage `khuulport`), the striders to
Ald-ruhn and on to Balmora (stages `striderald`, `navamroad` and `striderback`), each ride with the gold read before
and after, then Caius's door and Caius, walked (stage `caiuscure`); orders asked by the link in his greeting and its
two Continues (stage `traveler`, A2_3_CorprusCure 1: Dagoth Gares dead, the promotion to Traveller, the cure at
Divayth Fyr's tower, with a Dwemer artifact, 1000 gold and three Levitation potions); Tel Fyr asked by its link in
that answer (stage `telfyr`, 5: the tower marked on the map with Sadrith Mora). The journal over the waypoint save
`corprus_orders`, where A2_2_6thHouse reads finished at 50 and A2_3_CorprusCure active at 5.

`quests/main/from_corprus_orders_to_divayth_fyr` is rung 24, from the save `corprus_orders`: the way to Divayth Fyr in
the Hall of Fyr at Tel Fyr, played (since v0.0.75; up to v0.0.74 one teleported leg): Caius's door, the Mages Guild's
street door and its guide Masalinie Merian, walked (stage `guildroad`), her Travel row to the guild hall of Wolverine
Hall in Sadrith Mora with the gold read before and after (stage `guide`), then stage `fyrroad`, six legs: out of the
guild and Wolverine Hall by their doors, a run and a swim over Zafirbel Bay to Tel Fyr's door (no dry land joins
Sadrith Mora to the island; not yet seen in play), the door and the Onyx Hall's door up to the Hall of Fyr, then one
of the three Levitation potions Caius gave drunk as the inventory's Use drinks it and the player's own flight up to
Divayth Fyr's floor, which the hall's path grid does not join to the floor of its door (`seg_levitate_to`); the other
two potions are for the way down to the Corprusarium and back up (rungs 25 and 26); his greeting asks about the Dwemer
artifact and its first button gives it to him (stage `gift`, A2_3_CorprusCure 15, the artifact gone); corprus disease
from the topic list (stage `corprus`, 20); the Nerevarine prophecies explained and its Continue (stage `offer`, 25:
his potion for a pair of boots from Yagrum Bagarn in the Corprusarium). No fight step follows the arrival: a killed
inmate of the Corprusarium costs his disposition the potion needs. The journal over the waypoint save `divayth_fyr`,
where A2_3_CorprusCure reads active at 25.

`quests/main/from_divayth_fyr_to_yagrum_boots` is rung 25, from the save `divayth_fyr`: down through two load doors
(stage `tower`): the Hall of Fyr's door, flown down to, since Divayth Fyr's upper floor joins the door's floor only by
levitation: the second of the three Levitation potions Caius gave drunk as the inventory's Use drinks it and the
player's own flight (`seg_levitate_to`; since v0.0.75, up to v0.0.74 the teleport fallback), then the Onyx Hall's
door, walked (`seg_spared_door_leg`); Vistha-Kai's greeting at the Corprusarium's entrance (stage `vistha`,
A2_3_Corprus_Vistha 1: the warning); the door down to the Bowels and the walk to Yagrum Bagarn (stage `bowels`, both
walked); his greeting names the Dwemer boots, asked by that link (stage `yagrum`, A2_3_CorprusCure 40, the boots
carried). No step fights: the inmates attack on sight and the walks go on through it with the debug heal on, and the
verdict refuses a fight or a spared actor's death on those roads (the stage's `spared`). The journal over the waypoint
save `yagrum_boots`, where A2_3_CorprusCure reads active at 40 and A2_3_CorprusKiller at 0.

`quests/main/from_yagrum_boots_to_corprus_cured` is rung 26, from the save `yagrum_boots`: back up through the
Corprusarium's three load doors, all walked and nothing fought (stage `climb`, spared as on the way down); Divayth Fyr
on the Hall of Fyr's upper floor, flown up to with the last of Caius's Levitation potions (stage `upstairs`; since
v0.0.75, up to v0.0.74 the teleport fallback); the boots given and his potion taken before his eyes, its two Continues
each the window's only button (stage `potion`: A2_3_CorprusCure 50, the three immunities given and the disease's signs
removed). The journal over the waypoint save `corprus_cured`, where A2_3_CorprusCure reads finished at 50.

`quests/main/from_corprus_cured_to_caius_recalled` is rung 27, from the save `corprus_cured`: the way back to Caius
Cosades in Balmora, played (since v0.0.75; up to v0.0.74 one teleported leg): down from Divayth Fyr's floor by a drop
of about 500 units to the door (Caius's three Levitation potions are spent at Tel Fyr), out of the tower, a run and a
swim back over Zafirbel Bay to Wolverine Hall and up to its Mages Guild (stage `towerout`; the drop and the swim not
yet seen in play), the guild guide Iniel walked to (stage `guideroad`) and her Travel row to the guild hall of Balmora
with the gold read before and after (stage `guideback`), then out of the guild, Caius's door and Caius, walked (stage
`caiusback`); his greeting tells of his recall to the Imperial City and names the promotion to Operative, asked by its
link (stage `operative`: 750 gold, his clothes and his ring, A2_4_MiloCaiusGone 5); his orders from the topic list
(stage `recalled`: A2_4_MiloGone 1, the Blades rank raised to Operative). The journal over the waypoint save
`caius_recalled`, where A2_3_CorprusCure reads finished and A2_4_MiloGone active at 1.

`quests/main/from_caius_recalled_to_ministry_key` is rung 28, from the save `caius_recalled`: what the Ministry of
Truth will need, bought in Balmora on the way to the silt strider (buy stages, played since v0.0.75; up to v0.0.74 one
Open scroll given here and the rest in rung 29's kit): out of Caius's house into the Temple, walked (stage
`templeroad`), a Scroll of Ondusi's Unhinging on Ilen Faveran's page (stage `templescroll`); into the Guild of Mages
(stage `guildroad`), two more and a Scroll of Divine Intervention on Galbedir's (stage `scrollbuy`), all the Open
scrolls their records carry; into Nalcarya of White Haven's shop (stage `alchemistroad`), the Exclusive Invisibility
on her shelf and the Standard in her chest, which no merchant carries in its record (stage `invisbuy`): Mehra Milo's
door is locked, 20, and its key is disabled for the whole game, the masters' Startup disabling it and nothing enabling
it again; out of her shop and across Balmora to the silt strider, walked (stage `portroad`); Selvil Sareloth's strider
to Vivec, his Travel row and the menu's Vivec row ridden by its keys, the gold read before and after (stage `strider`,
`seg_ride_selvil_to_vivec`); over Vivec's canal walkways to the Hall of Wisdom's door in the Temple canton and through
the Hall to her door, walked (stage `wisdomroad`; since v0.0.75, up to v0.0.74 the teleport fallback from Balmora);
the scroll read at its lock as the player reads it, the magic readied (`dbg ready magic`) and the attack key pressed
and held until its notice (`+attack`, `-attack`; since v0.0.75, `dbg cast now` up to v0.0.74), once the game's own
witness test, `aw_placed crime watch`, names no one who would see the trespass (the lock is the Hall's Ordinator's),
the bounty read 0 before and after (stage `quartersopen`, `seg_unseen_open`); her door used, nothing fought (stage
`quarters`); her note to Amaya read where it lies on her dresser, its script moving the journal as it opens in the
reader, then taken with the reader's own Take, `dbg reader take` (stage `note`: A2_4_MiloGone 10); the two Levitation
potions she left beside it (stage `potions`); back through her door and out of the Hall by its south door into the
canton, cell 4,-13, the leg ending by its scene, the canton's map (stage `hallout`, walked); a potion drunk with
the inventory window's own use (`dbg inventory use`; the `consume` shortcut before v0.0.75) on the open walkway 144
units south of the Hall's door, walked to first because the canton's entrance over the door leaves the flight no route
from under it (`seg_ministry_ascent`), then up to the Ministry of Truth's top entrance, which floats over the
canton, by the player's own Levitate (stage `ascent`, `seg_levitate_to`: the view turned and tilted to the way, the
forward key held; since v0.0.75, up to v0.0.74 the teleport fallback); Alvela Saram told the player is there to visit
someone, and its Continue (stage `alvela`: the key to the Ministry's entrance, A2_4_MiloGone 15). The journal over the
waypoint save `ministry_key`, where A2_4_MiloGone reads active at 15 and the note, a potion and the Ministry's key are
carried.

`quests/main/from_ministry_key_to_milo_freed` is rung 29, from the save `ministry_key`: the two Open scrolls, the two
Invisibility potions and the second Divine Intervention scroll carried from rung 28's purchases (since v0.0.75; up to
then a kit gave them: the Prison Keep's door and Mehra Milo's cell door are locked, the second door's key lies in a
desk its guard owns, and the guards attack on sight); the walk across the top to the upper back door Alvela Saram
names as the best, a potion drunk at it with the inventory window's own use (`dbg inventory use`; the `consume`
shortcut before v0.0.75), and the door used with her
key (stage `backdoor`); the Hall of Processing's ramp walked unseen to the Prison Keep's door (stage `hall`); an Open
scroll selected in the Magic window with `dbg magic select` and cast with the magic readied and the attack key pressed (`dbg ready magic`,
`+attack`; `dbg cast now` up to v0.0.74), the lock opened with the game's notice (stage `hallopen`); a second potion,
the Standard one, and the door used (stage `keepdoor`); the Prison Keep walked unseen to her cell's door (stage
`keep`); the second scroll (stage `keepopen`); her door used (stage `cells`); her topic about the scrolls asked by its
link, and its Continue (stage `mehra`: a scroll given to her for her escape, A2_4_MiloGone 20); where Divine
Intervention leads read with `dbg mark spell`, then the player's own scroll cast out to the Imperial cult's marker at
Ebonheart (stage `divine`). No one is fought on any leg. The verdict names each cast in its result line ("magic items
cast"). The journal over the waypoint save `milo_freed`, where A2_4_MiloGone reads active at 20 and both scrolls and
both potions are gone.

`quests/main/from_milo_freed_to_holamayan` is rung 30, from the save `milo_freed`: the road to Blatta Hateria on the
East Docks of Ebonheart (stage `docks`, walked: where Ebonheart's path grid is not joined to the docks', the last
stretch is walked straight; up to v0.0.74 the teleport fallback); her greeting asks whether she knows the
player, and her topics, asked by their links, bring the player to the question of going fishing, answered Yes (stage
`blatta`: A2_4_Milo_hola_go 1, which lifts her refusal of her service); her boat by her Travel service, still in her
window: its Travel row clicked with `dbg autodialogue guided service:travel`, the travel menu listed with `dbg travel
status` and its row ridden with `dbg travel ride 1`, the menu's own fare, hours and arrival at the island's dock (stage
`boat`); Vevrana Aryon's greeting at the dock, which tells of the portal that opens only at dusk and dawn (stage
`vevrana`: A2_4_MiloGone 22); the way up to the head of the path below the portal's shield (stage `path`, three legs
by the run key: along the water to the saltrice on the island's west shore, up the west slope by the coastal stones to
the stoneflower, over the map border from cell 19,-5 into 19,-4 by the game's own handoff, and on to the kreshweed at
the plateau's edge; the island has no path grid, and the straight way from the dock is too steep to walk; up to
v0.0.74 the teleport fallback); rests of an hour each by the rest window's own rules with `dbg rest 1` until
the hour before dawn, then the clock to 07:00 with `waitfor clock`, when the portal's shield stands open (stage
`twilight`: a fight with `dbg fightallhostiles` when something attacks between the rests, and a level-up box the rests
open played by the run's `on levelup` handler, `quests/main/seg_levelup_due`); the portal's door used while it stands
open (stage `portal`, walked). No leg teleports and nothing is handed over. The verdict names the ride ("services
used") and the rests ("hours passed by rests") in its result line. The journal over the waypoint save `holamayan`
inside the monastery, where A2_4_MiloGone reads active at 22.

`quests/main/from_holamayan_to_prophecies` is rung 31, from the save `holamayan` inside the monastery: Gilvas Barelo,
its abbot, walked to with the use key; his greeting names no topic, so the lost prophecies are asked from the topic
list, and its Continue gives the copies of The Lost Prophecy, The Seven Curses and Kagrenac's Tools (stage `gilvas`:
A2_4_MiloGone 50, then a dated entry 49 that leaves the stage at 50). The journal over the waypoint save `prophecies`,
where A2_4_MiloGone reads active at 50 and the three copies are carried.

`quests/main/from_prophecies_to_ebonheart_back` is rung 32, from the save `prophecies`: waits of an hour each by the
rest window's own Wait with `dbg wait 1` (the monastery forbids sleep, so the window offers only Wait) until the hour
before dusk, then the clock to 19:00 with `waitfor clock`, when the portal stands open (stage `dusk`); out by the
monastery's door (stage `exit`, walked); down to Vevrana Aryon on the dock (stage `dock`, four legs by the run key,
rung 30's way up run back: out through the open shield to the kreshweed at the plateau's edge, down to the
stoneflower, down the west slope over the map border from cell 19,-4 into 19,-5 to the saltrice on the west shore,
and along the water to the dock; the island has no path grid; up to v0.0.74 the teleport fallback); her return to
Vivec asked by its link and answered Yes (stage `vevrana`: no
journal index); her boat back by her Travel service, the travel menu's own row, fare, hours and arrival at Ebonheart
(stage `boat`). The verdict names the ride and the waits ("hours passed by waits") in its result line. The journal over
the waypoint save `ebonheart_back`, where A2_4_MiloGone reads active at 50 and the three copies are carried. The
way back sets no journal index, so the chart names this rung on the Mehra Milo and the Lost Prophecies row itself.

`quests/main/from_ebonheart_back_to_prophecies_told` is rung 33, from the save `ebonheart_back`: up to the Foreign
Quarter's canton top and its door to the Plaza (stage `canton`, three legs since v0.0.75: Vivec's path grid joins
neither Ebonheart nor the docks to the canton's top, so a run out of Ebonheart over its north bridge to a willow
flower in the meadow, a run along the shore to a gold kanet by the land end of the Foreign Quarter's bridge, where
Vivec's path grid starts, and the walk over the bridge and up to the door); across the Plaza to the
Mages Guild's door (stage `plaza`, walked); the guild guide walked to with the use key and her Travel service to the Mages Guild of Ald-ruhn, the menu's
row named by its destination (`dbg travel ride ald-ruhn guild of mages`), its fare and the instant arrival (stage
`guide`); out of the Ald-ruhn guild by its door (stage `guildexit`, walked); a run to the caravaner in the next cell,
over the map border between the two cells' frames (stage `port`, since v0.0.75); his silt strider to Khuul by his
Travel service (stage `strider`); from Khuul a run east over the open world's map borders to the Wise Woman's yurt of
the Urshilaku camp, and in by its door (stage `camp`, since v0.0.75; up to v0.0.74 the canton, the port and the camp
took the teleport fallback, declared); Nibani Maesa told of the lost prophecies by the
link in her greeting (stage `nibani`: A2_6_Incarnate 1, the reputation raised by one). A guide or caravaner with
nothing to say before the ride is walked up to in the travel stage itself, which then holds the walk and the window
the use opened. The journal over the waypoint save `prophecies_told`, where A2_6_Incarnate reads active at 1.

`quests/main/from_prophecies_told_to_kogoruhn_orders` is rung 34, from the save `prophecies_told`: two days waited out
in the Wise Woman's yurt with `dbg wait 24`, twice (the yurt forbids sleep, so the window offers only Wait; stage
`moons`). Nibani Maesa's judgement waits for her own script to count two new days, and that count cannot be read on
the console, so the stage reads her script's first local (the day it last saw) with `dbg mwscript call getlocal`
before the waits and after each: it must change after each, which shows the script ran in the hours. The verdict
checks the dates the waits print, two day changes or more, and names them in its result line ("2 waits over 2 day
changes"). Her judgement follows by the link in her greeting and its two Choices (stage `judgement`: A2_6_Incarnate 5;
with fewer days her greeting turns the player away and names no judgement). Out of her yurt by its door, across the
camp to the Ashkhan's yurt and in, and to Sul-Matuul inside, every leg walked (stage `ashkhan`); his third trial by the
link in his greeting and its two Choices (stage `trial`: A2_6_Incarnate 10, the three tokens of Kogoruhn). The journal
over the waypoint save `kogoruhn_orders`, where A2_6_Incarnate reads active at 10.

`quests/main/from_kogoruhn_orders_to_kogoruhn_cup` is rung 35, from the save `kogoruhn_orders`: out of the Ashkhan's
yurt by its door and across the camp to the Wise Woman's yurt (stage `campout`, both legs walked); ten Standard Restore
Health potions bought one by one on Nibani Maesa's Barter page for the next rung's Dagoth Ulen (stage `ulenbuy`, a buy
stage, played, since v0.0.75: her record's entry restocks and her page holds one at a time, so each buy waits for its
own done line; the ten at the price her page asks fit the gold the ladder carries into the rung, a model test; up to
v0.0.74 rung 36 gave them by the console); out of her yurt and from the camp to the ruins of Kogoruhn (cell 0,14) and
in by the door of the Dome of Pollock's Eve (stage `kogoruhn`, ten legs since v0.0.75: her yurt's door out, then, as
the wilderness between has no path grid and the line straight to the door crosses a ridge too steep to climb, runs
over the open world's map borders to seven plants and roots picked from the master's land heights and the shapes on
each line, at most 35 degrees up or down, the last run over the ridge north of the ruins and their path grid to the
door, and the door used on foot; up to v0.0.74 the teleport fallback, declared); the ash ghoul Dagoth Girer inside
walked to and
fought to his death (stage `girer`, a fight stage holding the whole fight, also when he attacks at once on arrival: the
foe engaged by reference and read dead after it); the House Dagoth cup and
the corprus weepings beside him taken with the use key (stages `cup` and `weepings`: two of the three tokens of
Sul-Matuul's test, neither owned nor scripted, so no journal index moves and the chart names this rung on the Path of
the Incarnate row itself). The journal, both tokens and the bought potions (at least one: the fight may drink some) over the
waypoint save `kogoruhn_cup`. The third token, the
Shadow Shield, lies deeper in the ruins behind a door whose key Dagoth Ulen carries: rungs 36 and 37.

`quests/main/from_kogoruhn_cup_to_kogoruhn_key` is rung 36, from the save `kogoruhn_cup`: the silver war axe of rung 16
readied and read (the halls hold creatures that resist normal weapons) and the Restore Health potions bought in rung
35 read as carried, both in the start (since v0.0.75; up to v0.0.74 ten were given here, stage `ulenkit`, a declared
debug intervention); out of the Dome of Pollock's Eve by its door, walked, and across the ruins to the door of the Hall
of Phisto (stage `ruins`, walked, never a teleport, its creatures fought on the way); through
the Hall of Phisto and the Hall of Maki to the Vault of Aerode (stage `halls`, both legs walked over the rooms' path
grids, fighting back); Dagoth Ulen walked to and fought to his death and his body searched for the Lower Kogoruhn Key
(stage `ulen`, a fight stage holding the whole fight and the search; since v0.0.79 a search without the key disposes of
the bonelord's body, which may lie on his, and searches once more). The key moves no journal index; it opens the Hall
of Maki's locked door to Nabith Waterway, the way down to the Shadow Shield. The journal, both tokens and the key over
the waypoint save `kogoruhn_key`.

`quests/main/from_kogoruhn_key_to_shadow_shield` is rung 37, from the save `kogoruhn_key`: the axe readied and the key,
the cup and the weepings read as carried (stage `start`); down through Kogoruhn's lower halls, seven legs on foot,
never a teleport (stage `down`). The path grids of the Vault of Aerode and of the Hall of Maki are each two parts that
a hinged door alone joins, so the walk over the grid is not taken through it: there the door is walked to, opened with
the use key and walked through with the forward key along the doorway's middle line, from a point out of the leaf's
swing to a point the far part of the grid is nearest (`seg_hinged_crossing`). The legs: the Vault's door between Dagoth
Ulen's room and its way out, the Vault's door back up to the Hall of Maki, the Hall of Maki's door to its lower
crossing, its locked door to Nabith Waterway (the Lower Kogoruhn Key opens it), along the waterway's west sewer where
its grid has no points to a light half way along it (`seg_fought_walk_leg`), on to its door to Charma's Breath, and
through Charma's Breath to the Bleeding Heart. Dagoth Elam walked to and fought to his death (stage `elam`, a fight
stage), and the Shadow Shield taken from the Tomb of Dagoth Morin with the use key (stage `shield`: the third token,
neither owned nor scripted, so no journal index moves). The journal, the three tokens and the key over the waypoint
save `kogoruhn_shield`. Sul-Matuul's Third trial, which asks for the three tokens, is the next rung.

`quests/main/from_kogoruhn_shield_to_cavern_orders` is rung 38, from the save `kogoruhn_shield`: the axe readied and
the three tokens read as carried (stage `start`); back up through Kogoruhn's halls the way rung 37 came down, seven legs
on foot, never a teleport (stage `up`): the Bleeding Heart's door back to Charma's Breath, its door back to Nabith
Waterway, the waterway's sewer back east to a light at the east end of its stretch with no grid points, its door up to
the Hall of Maki, the Hall of Maki's hinged door from below (`seg_hinged_crossing` with rung 37's two points the other
way round), its door up to the Hall of Phisto and the Hall of Phisto's door out to the ruins. Charma's Breath's own door
out is not taken: it leads to cell 1,11, far south of the ruins and farther from the camp. Then rung 35's road the other
way round, nine legs (stage `back`): seven runs over the open world's map borders to the same plants and roots, the
Ashkhan's yurt's door and Sul-Matuul inside. The three tokens shown by the Third trial's link in his greeting and its
two Continue choices (stage `tokens`: he lets the player keep them, gives Malipu-Ataman's Belt and the riddle of the
Third Trial, A2_6_Incarnate 15). The journal, the tokens and the belt over the waypoint save `cavern_orders`. The way to
the Cavern of the Incarnate, Wisdom's Test, is the next rung.

`quests/main/from_cavern_orders_to_moon_and_star` is rung 39, from the save `cavern_orders`: the axe readied and the
belt read as carried (stage `start`); out of the Ashkhan's yurt and east over the Ashlands to the Needle at the end of
the Valley of the Wind, 23 legs on foot, never a teleport (stage `needle`): the yurt's door out, rung 35's road to the
scathecraw north of the ruins of Kogoruhn, then fifteen runs over the open world's map borders to plants and roots
picked from the master's land, up the valley and its long slope to the plateau, and to a bittergreen below the Needle.
No ride lands near the Cavern, and the walk needs no Levitation. Rests of an hour by the rest window's own rules until
the hour before dawn, then the clock to 07:00 (stage `dawn`): the Cavern's door opens only at dawn and dusk. The door
used (stage `cavern`: its script holds the player a few seconds before the Cavern loads, so the leg ends by the scene).
The Moon-and-Star taken from above Azura's hand with the use key (stage `ring`: its film, the ring carried,
A2_6_Incarnate 50), and Peakstar's ghost asked by the link Moon-and-Star in his greeting (stage `peakstar`,
A2_6_Incarnate 52). The journal, the ring and the tokens over the waypoint save `moon_and_star`. The Fourth and Fifth
Trials, Hortator and Nerevarine, start from it.

`quests/main/from_moon_and_star_to_trials_orders` is rung 40, from the save `moon_and_star`: the axe readied and the
Moon-and-Star read as carried (stage `start`); out of the Cavern of the Incarnate by its door and back over the
Ashlands to the Urshilaku camp, 24 legs on foot, never a teleport (stage `homeward`): the door out to the foot of the
Needle, rung 39's runs the other way down the plateau and the Valley of the Wind and west to the scathecraw north of
the ruins of Kogoruhn, rung 35's road the other way to the camp's east edge, a run over the camp's path grid to the
Wise Woman's yurt's door, and that door used. Nibani Maesa asked by her topic rows, as a player asks: the Seven trials,
whose answer names the trials, Hortator and Nerevarine, then the Fourth trial (stage `fourth`, A2_6_Incarnate 60, the
three houses' Hortator topics added), Hortator (stage `hortator`, 62), the Fifth trial (stage `fifth`, 64) and
Nerevarine (stage `nerevarine`, 66, the four tribes' Nerevarine topics added). Topic rows rather than links: a disease
caught on the road changes her greeting, and a link far up a long answer can be off the text's screen. The journal,
the ring and the tokens over the waypoint save `trials_orders`. The Fourth Trial, Hortator of the three Great Houses,
starts from it.

`quests/main/from_trials_orders_to_sarethi_orders` is rung 41, the first of the Redoran Hortator, from the save
`trials_orders`: the axe readied and the ring read as carried (stage `start`); out of the Wise Woman's yurt and rung
18's run west over the map borders to Khuul (stage `campout`); Seldus Nerendus's silt strider to Ald-ruhn, the gold read
before and after the ride (stage `striderald`); a run from the strider's port over the town's streets to the Manor
District's door in the Skar's shell, that door used, and the District walked to the door of Sarethi Manor (stage
`manorroad`, 3 legs on foot). Athyn Sarethi asked by his topic row Redoran Hortator and the choice "Tell your story and
ask to be confirmed as Hortator": he believes the story and asks a favour first, his son Varvur brought back from Venim
Manor (stage `sarethiorders`, HR_RescueSarethi 10). The journal, the ring and the tokens over the waypoint save
`sarethi_orders`. The rescue, the councilors, Bolvyn Venim's duel and the ring of the Hortator follow from it.

`quests/main/from_sarethi_orders_to_sarethi_vote` is rung 42, the rescue of Athyn Sarethi's son, from the save
`sarethi_orders`: the ring read as carried, no key to Venim Manor yet and no bounty, the axe readied (stage `start`);
out of Sarethi Manor by its door, over the Manor District to Venim Manor's door and through its Entrance to the door of
the Right Wing, every leg on foot (stage `venimroad`). The key to Varvur's room lies on the Right Wing's bench, Malsa
Ules's: taken where it lies with the use key, a theft under the crime rules, with the game's own witness test asked
before it (`aw_placed crime watch`, nothing taken) and its report of the theft read after it (`aw_placed crime`: who saw
it, reported or not), the bounty read 0 before and after (stage `keytake`; the people of that room report nothing, none
of them with Alarm 100). The door behind the tapestry (lock 50) opened with the key from in front of its leaf, and the
walk through the doorway to Varvur (stage `vaultroad`, 2 legs); Varvur asked by his topic row travel together, his first
answer: he follows the player (stage `varvur`, HR_RescueSarethi 50). Back with him past Venim's guards, who attack once
they see him with the player, through the Right Wing's and the Entrance's doors and over the District to Sarethi Manor's
door (stage `escort`, 3 legs, each fighting back); that door used with him following and the walk to his father, where
his own script sets HR_RescueSarethi 70 (stage `home`: an arrival whose follower opens no window). Athyn Sarethi asked
by his topic row Redoran Hortator: his vote (stage `sarethivote`, B5_SarethiHort 50, HR_RescueSarethi 100); his topic
Varvur Sarethi, which would raise the player's rank in House Redoran, is not asked, and Bolvyn Venim is never on the
route. The journals, the ring, the key and the tokens over the waypoint save `sarethi_vote`.

`quests/main/from_sarethi_vote_to_councilor_votes` is rung 43, three of the Redoran councilors after Athyn Sarethi's
vote, from the save `sarethi_vote`: the ring read as carried, none of the three asked yet and no bounty, the axe readied
(stage `start`). On foot out of Sarethi Manor and over the Manor District to Ramoran Manor, down through it to its
Private Quarters (stage `ramoranroad`, 3 legs); Hlaren Ramoran asked by his topic row Redoran Hortator (stage
`ramoranvote`, B5_RamoranHort 50). Back out to the District, to Llethri Manor and through its Entrance to its Private
Quarters (stage `llethriroad`, 4 legs); Garisa Llethri the same (stage `llethrivote`, B5_LlethriHort 50). Back out
again, to the Redoran Council's door, through the Council Entrance to the Council Hall and down it to Brara Morvayn's
Quarters (stage `morvaynroad`, 5 legs); Brara Morvayn the same (stage `morvaynvote`, B5_MorvaynHort 50). Each answers
the topic row alone once Athyn Sarethi has voted, with no choice row and no persuasion; every room on the way is one
part of its path grid, with no hinged door on the walk's route. The three journals over the waypoint save
`councilor_votes`. Miner Arobar and Bolvyn Venim's challenge follow from it.

`quests/main/from_councilor_votes_to_venim_challenge` is rung 44, the fourth councilor and Bolvyn Venim's challenge,
from the save `councilor_votes`: four votes read at 50, Miner Arobar and Bolvyn Venim not asked yet, no bounty, the axe
readied (stage `start`). On foot out of Brara Morvayn's Quarters, up the Council Hall and out through the Council
Entrance, over the Manor District to Arobar Manor and through its Entrance, Guard Quarters and Private Quarters to its
Bedrooms (stage `arobarroad`, 8 legs). In the Bedrooms the walk's route to Miner Arobar runs through a hinged door, so
the last leg crosses it as a player does: walked to, opened with the use key, then the forward key along the doorway's
middle line from a point out of the leaf's swing to a point past it. Miner Arobar asked by his topic row Redoran
Hortator (stage `arobarvote`, B5_ArobarHort 50). Back through the hinged door the same way (it is used again when it
still stands open), out through Arobar Manor to the District, to Venim Manor and through its Entrance to its Private
Quarters (stage `venimroad`, 7 legs); Bolvyn Venim asked by the same topic row with the five other councilors at 50: he
challenges the player to a duel at the Arena in Vivec (stage `venimchallenge`, B5_VenimHort 30). The two journals over
the waypoint save `venim_challenge`. The duel follows from it: Venim is moved to the Arena Pit on the player's next
arrival in the Pit while the journal stands at 30.

`quests/main/from_venim_challenge_to_venim_duel` is rung 45, Bolvyn Venim's duel, from the save `venim_challenge`: the
six councilors' journals read, the ring and the key carried, no bounty, the axe readied (stage `start`). On foot out of
Venim Manor and the Manor District to the Skar's shell, then a run over Ald-ruhn's streets to the silt strider (stage
`portroad`, 4 legs); Navam Veran's ride to Balmora and Selvil Sareloth's on to Vivec, each by the caravaner's Travel row
with the gold read before and after (stages `striderback` and `stridervivec`). Over Vivec's canal walkways to the Arena
canton's north door and through the Arena Waistworks to the door down to the Arena Pit (stage `arenaroad`, 2 legs). As
the player arrives, the script on a ring under the Pit moves Venim there and sets him on the player; he is fought to
his death with the player's own keys, and his own script sets the journal (stage `duel`, B5_VenimHort 50). The
journals over the waypoint save `venim_duel`.

`quests/main/from_venim_duel_to_redoran_hortator` is rung 46, the Redoran Hortator named, from the save `venim_duel`:
the six councilors' journals read, the Hortator not yet named (stage `start`). On foot up from the Arena Pit and round
the Arena Waistworks to its north door, then a run over Vivec's canal walkways to the silt strider (stage `arenaout`, 3
legs); Adondasi Sadalvel's ride to Balmora and Selvil Sareloth's on to Ald-ruhn, the gold read before and after each
(stages `striderback` and `strider`); the run over Ald-ruhn's streets to the Manor District and on to Sarethi Manor
(stage `manorroad`, 3 legs). Athyn Sarethi is asked by his topic row: with the council in agreement he names the player
Hortator, and its one row, Continue, gives the Ring of the Hortator, a public notice and the Archcanon's sealed note
(stage `hortator`, B5_RedoranHort 70 with its entries 50 and 60, B8_MeetVivec 1). The journals over the waypoint save
`redoran_hortator`.

`quests/main/from_redoran_hortator_to_bero_vote` is rung 47, the Hlaalu Hortator's first vote, from the save
`redoran_hortator`: the Redoran Hortator named, Dram Bero not yet asked, no Open scroll left (stage `start`). On foot out
of Sarethi Manor and over the Manor District to Llether Vari's shop (stage `enchroad`, 2 legs); six Scrolls of Ondusi's
Unhinging bought on his Barter page, two at a time as his restocking two allow (stage `scrollbuy`). Out of his shop and
the Manor District, then a run over Ald-ruhn's streets to the silt strider (stage `portroad`, 3 legs); Navam Veran's
ride to Balmora and Selvil Sareloth's on to Vivec, the gold read before and after each (stages `striderback` and
`stridervivec`). Over Vivec's canal walkways to St. Olms' upper canton door, through the Plaza to the door down to the
Haunted Manor, and on foot to the manor's inner door, locked at 50 with no key (stage `olmsroad`, 3 legs). A scroll is
selected in the Magic window and cast at the door with the attack key, and the lock under the crosshair is read after
each cast (`dbg door security`, read only), until it reads 0, six casts at most (`seg_open_scroll_tries`, stage
`beroopen`): a cast opens a lock of 50 at 11 of its 21 magnitudes. The door, a load door into the same room, is used
(`seg_room_door_leg`: its leg ends on the use's own outcome, `door used`, not on a map change), and the hinged door
before Dram Bero crossed (stage `berodoor`, 2 legs). Dram Bero is asked by his topic row Hlaalu Hortator and its second
row, the player's story and the request to be confirmed: his vote (stage `bero`, B6_BeroHort 50). The journals over the
waypoint save `bero_vote`.

`quests/main/from_bero_vote_to_urshilaku_nerevarine` is rung 48, the Urshilaku Nerevarine, the first of the four Ashlander
tribes, from the save `bero_vote`: Dram Bero's vote read, Sul-Matuul's naming not begun (stage `start`). The other
Hlaalu and Telvanni Hortator votes wait for a persuasion step in automatic dialogue. Back through the hinged door (open
or shut after the load: the use repeats until it opens), on foot to the back rooms' door, a load door into the same room,
used, and on through the front of the Haunted Manor to its door up to St. Olms Plaza (stage `manorout`, 4 legs). The
Plaza's west door out to the canton's top, and a run over Vivec's canal walkways to the silt strider (stage `olmsout`, 2
legs). Adondasi Sadalvel's ride to Balmora, Selvil Sareloth's to Ald-ruhn and Navam Veran's to Khuul, the gold read
before and after each (stages `striderback`, `strider` and `striderkhuul`). From Khuul a run east over the map borders
to the Ashkhan's yurt in the Urshilaku camp, its door used, and Sul-Matuul walked to (stage `camp`, 3 legs). Sul-Matuul
is asked for his counsel and its Continue (stage `counsel`, B1_UnifyUrshilaku 1), then, each topic as his answers name
it, for the Urshilaku Nerevarine and the need (stage `need`, 5), the curse of Dagoth Ur (`curse`, 10), the False Gods
(`gods`, 15), the Moon-and-Star (`sign`, 20) and the duty (`duty`, 25), and for the Urshilaku Nerevarine again: he
names the player and gives the Teeth (stage `named`, 50). The journals and the Teeth over the waypoint save `urshilaku_nerevarine`; the quest reads back finished.

`quests/main/from_urshilaku_nerevarine_to_sinnammu_asked` is rung 49, the Ahemmusa Nerevarine begun, from the save
`urshilaku_nerevarine`: Sul-Matuul's naming read, the Ahemmusa not yet asked (stage `start`). No silt strider goes to the
Ahemmusa camp on Azura's Coast, so the way is by sea along the north coast. Out of the Ashkhan's yurt and a run west over
the map borders to Khuul's dock (stage `yurtout`, 2 legs). Talmeni Drethan's ship to Dagon Fel, the gold read before
and after (stage `shipdagon`). Up through Dagon Fel to Heifnir's shop, its door used (stage `shop`), and on his Barter
page the Bonebiter Bow and the two Scrolls of Vitality sold, which no later rung and no quest of the masters reads, before
the second ship, whose fare is haggled like any price; the House Dagoth cup is kept, as Sul-Matuul's third trial names
it (stage `sale`, the gold check after it is the gold ledger's). Out by his door and a run back down to the dock (stage
`shopout`, 2 legs), Haema Farseer's ship to Tel Mora and Tonas Telvani's boat over the strait to Vos, the gold read
before and after each (stages `shipmora` and `boatvos`), and a run up from Vos' dock to its signpost on the road north, then north over the map
borders to the Ahemmusa camp, the way round the bay rather than through it, to the gulakhan Dutadalk's yurt (stage
`camp`, 4 legs). Sinnammu Mirpal will not speak of the Nerevarine until a gulakhan has been shown courtesy: Dutadalk is
asked on the Nerevarine (stage `courtesy`, B2b_Dutadalk 1). Across the camp to the Wise Woman's yurt (stage
`wisewoman`, 3 legs); Sinnammu Mirpal is asked on the Nerevarine, its second row and the safe place (stage `safeplace`,
B2_AhemmusaSafe 1), and to make it safe (stage `makesafe`, 5). The journals and the tokens over the waypoint save
`sinnammu_asked`, the first rung kept as a named save file (`mechanics/saves/console_named_save`: `saves/files/
sinnammu_asked.aws` written and loaded by its name, which the next rung's session loads with `start: save file
sinnammu_asked from ...`); the quest reads back active. On an image without the console's saves no file is written,
and the stage fails for want of the named file's line. Not yet seen in play: the named file written and loaded here,
and its load by a session before any game is in play.

The rungs from 16 on keep their own record in the game folder ("Shots and console logs" in
[FS-UAE-DEVELOPMENT.md](../../docs/FS-UAE-DEVELOPMENT.md)): `dbg logtofile rNN-STAGE` opens a console log at each road
leg, start, kit, fight, conversation and kept stage (a talk stage that goes on in an open conversation keeps its log),
and `dbg screenshot` takes a named still at each look point: `start`, `arrived`, `talk-opened`, `journal-N` after each
index waited for, `dead` after the wraith and after Dagoth Gares, `bow-taken` after the wraith, `note-open` while a
note is in the reader, `after-load` after the kept stage's reload, `travel-menu` while the travel menu is open,
`portal-shut` and `portal-open` before and after the hours at the portal, `dawn` after the hours below the Needle,
`ring-taken` after the Moon-and-Star, `seven-trials` after Nibani Maesa's answer on the Seven Trials,
`redoran-hortator` after Athyn Sarethi's answer on the Redoran Hortator, `key-taken` after a key taken where it lies,
`door-open` after a locked door opened with its key, `travel-together` after Varvur Sarethi's answer on travel
together, `journal-sarethihort-50` after Athyn Sarethi's vote, `journal-ramoranhort-50`, `journal-llethrihort-50` and
`journal-morvaynhort-50` and `journal-arobarhort-50` after each councilor's, `past-door` after a hinged door walked
through, `journal-venimhort-30` after Bolvyn Venim's challenge, `journal-venimhort-50` after his duel, `journal-redoranhort-70` after Athyn Sarethi names the player Hortator, `scrollbuy-talk` and `scrollbuy-bought` before
and after a purchase, `unlocked` after a lock opened by scrolls, `hlaalu-hortator` and `journal-berohort-50` after Dram
Bero's answer and his vote, `counsel` after Sul-Matuul's counsel, `journal-unifyurshilaku-1` to
`journal-unifyurshilaku-50` after each of his answers that moves his quest, `sale-talk` and `sale-sold` before and after
the sale in Dagon Fel, `journal-dutadalk-1` after Dutadalk's answer, `sinnammu-price` after Sinnammu Mirpal's answer on
the name, `journal-ahemmusasafe-1` and `journal-ahemmusasafe-5` after her answers that move her quest. The harness
brings them out as the run's `game-logs/` and `game-shots/`.

### The Tribunal main quest

The Tribunal main quest has its own ladder under `tests/macros/quests/tribunal/` (feature row `quest-tribunal-main`),
judged by the same verdict (`tools/quest_ladder.py`, its Tribunal section). Each rung starts from the save the rung
before keeps; the first starts from a save of the base game's ladder. `tools/quest_ladder.py` `TRIBUNAL_CHART` holds
the quest's journals with every index Tribunal.esm writes, in the quest's order, and the rungs that play them.

| Rung | Entry | Starts from | Stages | Keeps |
| --- | --- | --- | --- | --- |
| 0 | `quests/tribunal/from_blades_apprentice_to_db_attacked` | `blades_apprentice` (base game rung 7: Caius's house, level 1, `TR_DBAttack` 0) | `start`, `ambush`, `assassin`, `dart`, `attackkept`, `end` | `db_attacked` |
| 1 | `quests/tribunal/from_db_attacked_to_guard_word` | `db_attacked` (rung 0: Caius's house, `TR_DBAttack` 10 or 20) | `start`, `guardroad`, `guard`, `guardkept`, `end` | `db_guard_word` |
| 2 | `quests/tribunal/from_db_guard_word_to_mournhold` | `db_guard_word` (rung 1: The Razor Hole, `TR_DBAttack` 30) | `start`, `portroad`, `strider`, `dockroad`, `boat`, `ebonroad`, `apelles`, `chambers`, `asciene`, `transport`, `royalguard`, `mhkept`, `end` | `mournhold_arrived` |
| 3 | `quests/tribunal/from_mournhold_arrived_to_db_hideout` | `mournhold_arrived` (rung 2: the Royal Palace's Reception Area, `TR_DBAttack` 100) | `start`, `sewerroad`, `hideout`, `dbhkept`, `end` | `db_hideout` |
| 4, side run (gym-assisted) | `quests/tribunal/gym_from_db_hideout_to_db_contract` | `db_hideout` (rung 3: the Manor District, `TR_DBHunt` 1, level 1) | `start`, `gym`, `manorroad`, `dandras`, `contract`, `dbckept`, `end` | `db_contract_gym` |

Rung 0 plays the Dark Brotherhood's first attack. The quest begins with no conversation: Tribunal's global script
`dbattackScript` rolls once a sleep, anywhere but the Census and Excise Office, while `TR_dbAttack` is below 50. Below
level 4 the chance is 20 in 100, less 10 for each attack before. When the roll succeeds, the script wakes the sleeper,
shows a notice with no buttons and places the assassin `db_assassin1b` beside the player, who attacks at once.

- `ambush`: Caius's bed (reference 57329) is walked to on the house's path grid, then rested in by the rest window's
  own rules (`dbg rest 8 bed 57329`). The rest is taken again after every rest that does not end in the attack (a full
  night, or the first dream's box, which the run's handler answers), at most 30 times.
- `ambush` verdict: the journal before the first rest, the room, and every rest's report and OK line. On the last
  rest it also needs the roll's line (`the assassin comes`) and the rest's end line naming `db_assassin1b`, placed by
  `PlaceAtPC from global script dbattackScript`.
- `assassin`: a fight stage whose foe a script placed (spec `placed`, read by the record id on `dbg fightallhostiles`'
  enemy line and by `waitfor dead "db_assassin1b"`). His death's script writes `TR_DBAttack` 10.
- `dart`: the body is emptied by its window's Take All (`dbg npcloot db_assassin1b`). The record leaves two outcomes,
  and both pass:
  - the dart (`ebony dart_db_unique`) was still on the body: its Item added line, then `TR_DBAttack` 20 written by the
    dart's own script and waited for;
  - the dart was thrown in the fight: the index read at 10.

  The guards' greeting that follows writes 30 either way.
- `attackkept`: the quicksave and its load, with `TR_DBAttack` read back at 10 or 20.

The start is `blades_apprentice` because no rung before it rests. Rung 8 of the base game's ladder levels up in the
same bed, so the attack can already have come by the time `vivec_informants` is kept.

| Wakes before the attack | Verdict | Why |
| --- | --- | --- |
| A full night (the roll over the chance) | the rest taken again | `seg_db_ambush` loops until the roll's line |
| The first dream's box | answered by `seg_box_ok`, the rest taken again | the box is a message box over the game |
| 30 rests without the attack | FAIL, evidence step 6 (`ambush`) | about one run in 800 at 20 in 100 a sleep |
| A refused rest (out of the bed's reach) | FAIL, evidence step 2 (`ambush`) | the wait for the OK line times out |

Rung 1 takes the news of the attack from a guard. After the attack, every guard's first greeting (Greeting 0, speaker
class Guard) names the attackers and sends the player to Ebonheart: `TR_DBAttack` 30, with or without the dart.

- `guardroad`: two legs, both walked. Out of Caius's house by its door (reference 57327), then across Balmora over the
  town's path grid to The Razor Hole's door (reference 32815), fought back on the way as the base game's legs are.
- `guard`: a greeting's talk stage. The Razor Hole's guard (reference 440509, no wander) is walked to and used; no
  topic is asked. Its verdict needs the index 30 between the use's start line and its `dialogue opened` line, the
  greeting the game picks as the window opens.
- `guardkept`: the quicksave and its load, with `TR_DBAttack` read back at 30.

Rung 2 takes the player to Mournhold. Ebonheart's Imperial agent Apelles Matius names Asciene Rane (`TR_DBAttack` 50);
her answer on the transport to Mournhold (60) starts `MHTransportScript`, whose `PositionCell` puts the player in the
Royal Palace's Reception Area; a guard of Mournhold then answers on the Dark Brotherhood (100, the quest finished).

- `portroad` and `strider`: out of The Razor Hole by its door (reference 56457) and across Balmora to Selvil Sareloth
  (reference 270749), walked; his Travel row to Vivec, the gold read before and after the ride (as the base game's
  `seg_strider_to_vivec` plays it).
- `dockroad` and `boat`: from the strider's arrival down the shore to the Foreign Quarter's docks, then the shipmaster
  Ano Andaram (reference 470781) and her Travel row to Ebonheart (7 gold before the barter, 1 hour). The dock road's 13
  points were planned offline by `tools/walk_route.py` on the standing hull of a build's world: Vivec's path grid does
  not reach the docks, and the planner found no way over land to Ebonheart without swimming.
- `ebonroad` and `apelles`: up from Ebonheart's docks to Apelles Matius (Tribunal.esm reference 7294, the game's
  4201598) by 25 planned points; his greeting's link "Dark Brotherhood", then "the mainland", then "Asciene Rane", whose
  answer writes 50.
- `chambers`: the Grand Council Chambers' door (reference 125670), walked over the town's path grid. The planner found
  no way to that door within its lattice, while the cell's path grid joins the two places; this leg is the engine's own
  walk and is not checked in play.
- `asciene`: Asciene Rane (Tribunal.esm reference 7404) asked "transport to Mournhold"; the first of her two answers
  writes 60, starts the script and ends the conversation by itself.
- `transport`, a stage of kind `moved` (`Verdict.stage_moved`): the script's move, rung 6. Its steps only wait and
  read: a completed `assert journal TR_DBAttack = 60`, then `waitfor map` of the Reception Area and its load. A step
  that moves the player or uses something (a goto, an interact, a travel ride, a `coc`, the movement keys) or a door's
  use line in the stage fails it: the arrival must be the script's, never the run's.
- `royalguard`: a Royal Guard of the Reception Area (`guard_helseth`, Tribunal.esm reference 25593). The answer that
  writes 100 needs disposition 40; his toward the character works out at 39 from the records (34 with a weapon drawn),
  so the weapon is put away and one Bribe 10 on the Persuasion window raises it (59 rolls in 100 succeed; a failure
  takes no gold). The purse is read before and after (spec `paid` `bribes`), and the ledger counts the one success.
- `mhkept`: the quicksave and its load, with `TR_DBAttack` read back at 100; the waypoint save `mournhold_arrived`.

| What goes wrong in `transport` | Verdict |
| --- | --- |
| The script never moves the player | FAIL, evidence step 6: the wait for the Reception Area times out |
| A door's use line in the stage | FAIL, evidence step 6: a door was used in a script's move |
| A goto or interact of the run in the stage | FAIL, evidence step 6: a step of the run moves the player |

Rung 3 finds the Dark Brotherhood's hideout. Three markers in Old Mournhold's Manor District (`active_dbhideout`,
references 24793, 24794 and 24795) carry `dbHideoutScript`, which writes `TR_DBHunt` 1 once, with `TR_DBAttack` at 100
or more, when the player comes within 512 units of one.

- `sewerroad`: four door legs, each walked over its room's path grid (`quests/main/seg_door_leg`, a fight on the way
  fought first). The doors are the fewest between the Reception Area and the Manor District in the masters: the
  Reception Area's door to the Royal Palace's Basement (reference 17879), the Basement's trapdoor into the Palace
  Sewers (20967), their door to the Bazaar Sewers (10809), and that one's door to the Manor District (9693). Each
  room's path grid joins its arrival to its next door.
- `hideout`, a stage of kind `near` (`Verdict.stage_near`): the walk over the Manor District's grid to its point
  beside the marker 24794 (217 units from it), then the index waited for. Its verdict needs the room, the player's own
  walk (reached, never taken over by a teleport), the index's Event line and its wait, and no step of the run's
  writing a journal itself (a console `Journal` or `SetJournalIndex`, `dbg quest` with an index).
- `dbhkept`: the quicksave and its load, with `TR_DBHunt` read back at 1; the waypoint save `db_hideout`.

| What goes wrong in `hideout` | Verdict |
| --- | --- |
| The marker's script never writes the index | FAIL, evidence step 6: the wait for `TR_DBHunt` 1 times out |
| A step of the run writes the journal | FAIL, evidence step 6: a step of the run writes the journal itself |
| The walk is taken over by a teleport | FAIL, evidence step 2 |

Not checked in play: what lives on the way against a character of level 1 (diseased rats, a wild durzog of level 10
and leveled goblins in the Palace Sewers, the leveled undead of the Bazaar Sewers, the Manor District's eleven leveled
Dark Brotherhood assassins).

Rung 4, from `db_hideout`, is the hideout itself: Moril Manor's North Building by its door (reference 10316), its
assassins, and Dandras Vules (Tribunal.esm reference 18050: level 55, 402 health, Fight 90), whose script
`dandrasScript` holds him at 50 health or less (below 1 it resurrects him) and greets the player from his deathbed
(`TR_DBHunt` 100) before the contract on his body (110). The ladder's character is still at level 1 there. A duel
model of the combat rules (not a game run; face to face, no spells or potions) puts the lowest level winning nine
fights in ten against him at 30 with the iron battle axe and no armour worn, 25 with the Dark Brotherhood armour worn.
The rung is written first as a gym-assisted side run; the played rung follows the played ladder's levelling block.

The side run `quests/tribunal/gym_from_db_hideout_to_db_contract` (kind `gym-assisted`):

- `start`: the save `db_hideout`, `TR_DBHunt` 1, no bounty, level 1.
- `gym`: the character levelled in the stats gym (`seg_gym_levels`): Axe 88, Block 78, Athletics 78 and Unarmored 44
  raised one by one, the attributes and the level set to a Nord Barbarian's level-30 sheet by the original's
  autocalculation, back where the visit began. The stage reads the gym's lines, the level and each skill, and is
  named `stage gym by gym-levelled (needs: ...)`: the run ends `QUEST RESULT INTERVENED`, never a played pass.
- `manorroad`: three legs on foot: the Manor District's door into the North Building (reference 10316); over the
  first part of its path grid to the hall's hinged door (reference 10779, no lock), opened with the use key from in
  front of its leaf; and the straight walk through it to the first point of the grid's second part, 110 map units
  on, where no grid joins the two parts (GOTO-GRIDLESS-STRAIGHT-OFF-ROAD-75). A teleported leg fails the stage.
- `dandras`: Dandras Vules walked to and fought until his script holds him; his deathbed greeting opens in the fight
  and writes `TR_DBHunt` 100, its Goodbye ends it and his death is read.
- `contract`: his body emptied (`dbg npcloot`), the contract `bk_dbcontract` among it, whose script writes 110.
- `dbckept`: the quicksave and its load, `TR_DBHunt` read back at 110; the waypoint save `db_contract_gym`.

| What goes wrong in the side run | Verdict |
| --- | --- |
| The gym does not set the level | FAIL in `gym`: the wait for the level's line times out |
| His greeting writes no index | FAIL in `dandras`: the wait for `TR_DBHunt` 100 times out |
| The contract is not on his body | FAIL in `contract`: the wait for `TR_DBHunt` 110 times out |
| A leg of the walk is taken over by a teleport | FAIL, evidence step 2 |

Not checked in play: the North Building's assassins against the levelled character, the hinged door's opening side,
and the straight walk between the grid's two parts.

The levelling target is measured, never played, by four spar entries (kind `debug-intervention`, `tools/quest_ladder.py`
`TR_SPARS`): `quests/tribunal/spar_dandras`, `spar_warchief`, `spar_armion` and `spar_yarnar`. Each starts from
`db_hideout`, puts on the character's own weapon and the Dark Brotherhood armour with the inventory window's keys
(`seg_tr_gear`), sets in the stats gym the sheet of the duel model's line (`seg_spar_sheet_25`, `_30`, `_35`: a Nord
Barbarian's sheet by the original's autocalculation, Axe, Block, Athletics and Light Armor raised one at a time, the
attributes and the level set), and spars ten rounds at the ring (`seg_spar`) with the bounty read before and after the
spar. A spar's partner has its script off and a round ends when a side falls under a third of its health, so a spar
bounds the real fight from both sides and is never counted as a fight of the ladder; the spars have no verdict, no stage
and no row.

| Spar | Foe (record) | Sheet | Weapon | The duel model at that sheet |
| --- | --- | --- | --- | --- |
| `spar_dandras` | Dandras Vules (`dandras vules`) | level 25 | iron battle axe | 100 % of 200 fights to his hold at 50 health |
| `spar_warchief` | Warchief Durgoc (`goblin_warchief1`) | level 35 | silver war axe | 92 % of 200 fights to the death |
| `spar_armion` | Armion (`armion`) | level 30 | iron battle axe | 92 % of 200 fights to the death |
| `spar_yarnar` | Yarnar (`yarnar`) | level 30 | iron battle axe | 98 % of 200 fights to the death |

The goblins row's weapon (`TR_GOBLIN_WEAPON`): the warchiefs resist normal weapons, so iron and steel never hurt them.
The played ladder already carries one that does: the silver war axe bought from Mebestian Ence's chest in Pelagiad
(Morrowind.esm reference 368276) in the base ladder's played rung `quests/main/tomb_walk_to_llevule_skull`, stage
`axebuy`, and kept through every rung since (no rung sells it). It is put on with the inventory window's keys
(`seg_tr_gear`) before the warchiefs. A dwarven battle axe would lower the line to level 30, but none is sold on the
route and the free ones lie off it (Zebabi, reference 402308) or past the goblins (Bamz-Amschend, Tribunal.esm reference
23467).

The played levelling block stands between rung 3 and the played rung 4: the played ladder levels by real means only
(real fights, paid training with gold earned in play, the jump loop), never in the stats gym. Its first rung,
`quests/tribunal/from_db_hideout_to_hideout_jumps` (kind `full-gameplay`, `TR_JUMPS`, the dbhunt row's `levelling`),
starts from `db_hideout` at the Manor District's arrival, where sleeping is legal (the cell's flags 0x3), and plays
levels 2 to 9:

- `start`: the save `db_hideout`, `TR_DBHunt` 1, no bounty, level 1.
- `jumptwo` to `jumpnine` (kind `train`): Acrobatics by the player's own jump key held eighty seconds a try
  (`seg_tr_jump_level`, at most 99 tries a level), the district's assassins (the levelled list `db_assassins`,
  references 24553 to 24562 and 24792) fought with the player's own attacks before a try when one is in sight, until
  `dbg levelup` reads the level-up due. Acrobatics is a minor skill of a Nord Barbarian and a jump is one use of 0.15,
  so a point at V takes (V + 1) / 0.15 jumps: 15 to 95 is about 29600 jumps, some eight hours of jumping.
- `boxtwo` to `boxnine` (kind `levelup`): the rest on the spot by the rest window's rules until a full night passes
  (`seg_tr_rest_here`: an attacker fought first, a woken or refused rest taken again, at most six), then the box's
  coins and OK with the pointer (`quests/main/seg_levelup_coins`).
- `jumpskept`: the quicksave and its load, level 9 read back; the waypoint save `hideout_jumps`.

| What goes wrong in the block | Verdict |
| --- | --- |
| The jumps make no level progress | FAIL in `jumptwo`: the loop's 99 tries end without the level-up due |
| A rest is woken by an attacker | the attacker is fought and the rest taken again; still PASS |

Level 9 is short of the line (25 against Dandras Vules with the armour worn). The block's next rungs start from
`hideout_jumps`: the gold of the district's assassins' gear sold (the second rung, below), paid training with it (the
third rung, below: a row of the Training page picked by its name, `dbg autodialogue guided service:training row:NAME`,
since v0.0.76), and the real fights by the Khuul boat (S'virr, Bloodmoon.esm reference 8368 at Khuul, to Fort Frostmoth), where every creature placed
within three cells of the arrival is a levelled list, which the Solstheim exterior defers to a run-time roll
(SOL-ACTORS-860-DEFERRED-76).

Not checked in play: the district's assassins against a level-1 character between the tries, the rest on the spot with
them alive elsewhere in the district, and the hours of jumping.

The block's second rung, `quests/tribunal/from_hideout_jumps_to_db_gear_sold` (kind `waypoint-assisted`,
`TR_GEAR_SOLD`, the dbhunt row's `levelling`), earns the training's gold in play from `hideout_jumps`:

- `start`: the save `hideout_jumps` at the arrival, `TR_DBHunt` 1, no bounty, level 9.
- `bodies` (kind `bodies`): three of the district's assassins, references 24561 and 24562 on the terrace by the grid's
  point 27 and 24792 below by point 7 (`seg_tr_db_body`): each walked to over the grid, an attacker on the way fought
  first; then `dbg npcloot`, which empties a body lying dead already (fought on the way, or in the jumps) with the
  window's Take All. One still alive is refused (`not dead`); after his own attack (Fight 100, so the player never
  strikes first) `dbg npcattack` fights him with the player's keys and empties his body. The stage holds, for each
  reference, an OK line of either word with the body looted, the eight armour pieces' Item added lines three times
  over, and the bounty read at 0 after each body.
- `bazaarroad` (kind `road`, five legs, all walked): the district's door down to the Bazaar Sewers (10315), their
  trapdoor up into the Great Bazaar (25557), its gate to Plaza Brindisi Dorom (25107), the plaza's gate to Godsreach
  (24400) and its door into the Craftsmen's Hall (20839); each room's grid joins its arrival to the next door.
- `gearsale` (kind `sell`, spec `purse`): the smith Bols Indalen (reference 25691, 8000 gold, who buys armour), the
  eight kinds sold three at a time, the cheapest first (each accepted trade raises his disposition by one for the
  rest of the conversation), the copies carried before the set worn (the page lists a kind's worn copies as a row of
  their own). The purse is read by `player->getitemcount gold_001` before the first sale and after the last, and the
  stage holds its rise to the sum of the done lines' gold.
- `gearkept`: the quicksave and its load, `TR_DBHunt` 1 and the purse read back; the waypoint save `db_gear_sold`.

| What goes wrong in the rung | Verdict |
| --- | --- |
| A body not emptied (no OK line names its reference) | FAIL in `bodies` |
| The bodies give fewer than three of a piece | FAIL in `bodies`, the piece and its count named |
| A leg teleported | FAIL in `bazaarroad`: teleported where the walk is played |
| The purse not read after the sales, or risen by another sum | FAIL in `gearsale` |

Not checked in play: which entry of `db_assassins` each placement holds (rolled once, at the room's first load), the
fights at level 9, where the three stand by the time the walk comes, and the pieces' condition after the fights (the
page's offer is the condition's share of the value).

The block's third rung, `quests/tribunal/from_db_gear_sold_to_light_armor_trained` (kind `waypoint-assisted`,
`TR_TRAINED`, the dbhunt row's `levelling`), is the paid training, with the gold of the second:

- `start`: the save `db_gear_sold` by Bols Indalen, `TR_DBHunt` 1, no bounty, level 9, the purse read.
- `guarroad` (kind `road`, four legs, all walked): the Craftsmen's Hall's door out to Godsreach (25695); Godsreach's
  grid to its point 79, the nearest of its main part to The Winged Guar's door, whose own nearest points are a part of
  their own (`seg_tr_guar_walk`); the straight walk from there to the landing where that door puts a player coming out
  (the inn's door's arrival); and the door (20840), whose arrival the inn's one grid joins to the trainer.
- `lessons` (kind `paidtrain`): five lessons of Light Armor from Bakh gro-Sham (reference 18048, an Orc "agent" who offers
  Training only; his page offers Sneak, Acrobatics and Light Armor, 86 each), one conversation a lesson as the
  original ends it (`seg_tr_lesson`): the use key opens it, the purse (`player->getitemcount gold_001`) and the clock
  (`dbg time`) are read, `dbg autodialogue guided service:training row:light_armor` picks the Training row and the
  skill's row by its name, and both are read again. The stage holds, for each lesson, the trained OK line for Light
  Armor with the row's price paid and the skill up by one from where the lesson before left it, the price the
  original's (iTrainingMod 10 times the base through his barter offer: 15 gold a point of base toward the preset
  character), the conversation ended, the purse down by the price and the clock two hours on.
- `trainkept`: the quicksave and its load, `TR_DBHunt` 1, the purse and the level's progress read back; the waypoint
  save `light_armor_trained`.

| What goes wrong in the rung | Verdict |
| --- | --- |
| A price that is not 15 times the base | FAIL in `lessons`, the lesson, the price and the original's named |
| The purse not read around a lesson, or down by another sum | FAIL in `lessons` |
| The clock not two hours on (up to an hour more for the steps) | FAIL in `lessons` |
| Another row trained, or the row not found (greyed, not offered) | FAIL in `lessons` |

Not checked in play: the straight walk up to the landing, a Service Refusal at his disposition toward the player (40),
and the player's base Light Armor at the save (the price follows it; the rate assumes the preset character's
Mercantile 5, Luck 40 and Personality 30 at full fatigue, which the block's level-ups and sales leave as they are).

## The videos

Since v0.0.76 each of the 17 videos of the catalogue (`intro/videos.awl`, [the intro video](../../docs/INTRO_VIDEO.md))
has an entry that plays it the way the original starts it, and waits for its start and end lines (`PlayBink: video
NAME starts (...)` and `... ended (...); the game goes on.` for a script's video, `Credits: video mw_credits ...` and
`Intro movie: video mw_intro starts (...)` for the title menu's): the game holds while a script's video plays, so
the start line is waited for by the step right after the command that leads to it, and the end line right after
that. Every one of them is skippable in the masters (the second word of each `PlayBink` line is 1); none is skipped
here.

| ID | Video | What plays it in the original | The entry | How it gets there |
| --- | --- | --- | --- | --- |
| 1 | bethesda_logo | the game's start | `mechanics/menus-options/video_catalogue_rest` | the debug video player: AmiWind shows its own logo at the start instead |
| 2 | bm_bearhunt1 | WereChangeScript, the night after BM_Ceremony2 100 | `quests/bloodmoon/video_werewolf_dreams` | the nights and the stages between set (debug intervention) |
| 3 | bm_bearhunt2 | WereChangeScript, the night at BM_BearHunt2 50 | `quests/bloodmoon/video_werewolf_dreams` | the same |
| 4 | bm_ceremony1 | WereChangeScript, the first night from BM_SkaalAttack 30 | `quests/bloodmoon/video_werewolf_dreams` | the same |
| 5 | bm_ceremony2 | WereChangeScript, the night at BM_Ceremony2 50 | `quests/bloodmoon/video_werewolf_dreams` | the same |
| 6 | bm_endgame | mazegate3Script, the last gate of Hircine's hunt (reference 32240) | `quests/bloodmoon/video_hircine_endgame` | BM_WildHunt 92 and the key given (debug intervention), the gate used |
| 7 | bm_frostgiant1 | WereChangeScript, the night after BM_BearHunt2 100 | `quests/bloodmoon/video_werewolf_dreams` | the nights and the stages between set |
| 8 | bm_frostgiant2 | WereChangeScript, the night at BM_FrostGiant2 70 | `quests/bloodmoon/video_werewolf_dreams` | the same |
| 9 | bm_wereend | WereChangeScript, the night after BM_FrostGiant2 100 | `quests/bloodmoon/video_werewolf_dreams` | the same |
| 10 | bm_werewolf1 | WereChangeScript, the first night as a werewolf | `quests/bloodmoon/video_werewolf_dreams` | the disease given and three days by the global Day (debug intervention) |
| 11 | bm_werewolf2 | WereChangeScript, a later night | `quests/bloodmoon/video_werewolf_dreams` | the nights set |
| 12 | mw_cavern | MoonAndStar, the Moon-and-Star used (reference 251179) | `quests/main/video_moon_and_star`; the main quest's run is `quests/main/seg_moon_and_star` (rung 39) | walked to and used (waypoint) |
| 13 | mw_credits | the title menu's Credits | `mechanics/menus-options/video_title_menu` | the row clicked, then Morrowind in its choice of credits |
| 14 | mw_end | AzuraEnd, Azura's spirit (reference 425529) | `quests/main/video_azura_end`; the main quest's run is `quests/main/seg_azura_end` (rung 83) | C3_DestroyDagoth 20 set (debug intervention), walked to |
| 15 | mw_intro | the title menu's New Game | `mechanics/menus-options/video_title_menu` | the row clicked and its question answered |
| 16 | mw_logo | nothing in the masters | `mechanics/menus-options/video_catalogue_rest` | the debug video player |
| 17 | mw_menu | nothing (OpenMW plays it nowhere either) | `mechanics/menus-options/video_catalogue_rest` | the debug video player |

The two main quest rungs (`seg_moon_and_star`, `seg_azura_end`) keep their steps: the second walks in a loop of
commands while the video may start, so a line wait there would not see its start line, and on a build made without
the videos the game prints its quick build line instead of a PlayBink line; the entries above wait for the lines on
their own. Bloodmoon's
WereChange2Script and wereDreamScript1 to 3 also hold PlayBink lines, but nothing in the masters starts them, and
the Skaal's ringviewScript replays nine of the videos from a box of buttons once BM_WildHunt is 100.

## Tries and outcomes

Every run of an entry is a try, and every try is kept: [tries.json](tries.json), the tries ledger (its schema:
[tries.schema.json](tries.schema.json)), one row a try, FAILED tries as well as passes. A row is never typed, edited or
removed; the tool reads it from the run folder and appends it:

```
python3 tools/macro_library.py try NAME RUN --version V --commit SHA [--date YYYY-MM-DD]
```

`RUN` is the folder the harness wrote (`--out RUN`): its console log `logs/console.log`, `logs/steps.log`,
`script.txt`, `SESSION-REPORT.json` and the stills and clips in `shots/`.

A journey or a look book page runs more than one session, and its `RUN` is the folder the plan's commands wrote
(`macro_library.py plan NAME`, `{out}`): for a journey `scripts/` (`tools/journey_smoke.py scripts`) and one folder a
part (`A/`, `B/`, ...); for a look book page `scripts/` and `run/`, or, for a book run in several sessions, `s1/` and
`run1/`, `s2/` and `run2/`. `try` judges the run again from those sessions with the same judge the plan runs
(`tools/journey_smoke.py judge` on the run's own `scripts/journey.json`, `tools/lookbook.py judge` on the page), so no
saved verdict is taken on trust. It refuses a folder whose part scripts were made from another journey file, a book
run that holds no session of the entry's page, and a folder with no console log in any session. The row's verdict is
the journey's (`JOURNEY RESULT`) or the page's state (PASS only for PASS; a known gap, a page not reached, a stop or a
failed check or still is FAILED); a failed journey keeps the first stop of a part (`failed`) or the first failed check
(`harness`), its step as STEP/STEPS and its line in the journey file; the build, version and date come from every
session's `SESSION-REPORT.json`; the stills and clips are named by their path in the folder (`A/shots/NAME.png`), a
page's own stills only when it named them; the console is the SHA-256 of the sessions' console logs one after the
other in order. The row holds:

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
- the seconds the run took (`took`: its sessions' `SESSION-REPORT.json` `host_s_whole`, summed for a journey or a
  look book run), when every session says it; a batch's time is estimated from it ([Trying a batch](#trying-a-batch));
- the SHA-256 of the console log (one try a run) and the row's seal, the SHA-256 of its other fields.

`try` refuses a folder whose `script.txt` names another entry or that holds no run of the entry, a version or commit
the run's image contradicts, and a run already recorded. After a PASS it writes the entry's `last-pass` row (its
last PASS try, by version, date and order); a FAILED try leaves it as it was. The checker holds the ledger to its
schema and its form, refuses a row whose seal does not match its fields, and refuses a `last-pass` row that is not
the entry's last PASS try (a row from before the ledger began, 15 December 2026, stands without one).

The tries are rendered per quest: [docs/macros/](../../docs/macros/README.md) has a page for each quest row with an
entry or a try (`python3 tools/macro_library.py index write` writes them with [docs/MACROS.md](../../docs/MACROS.md),
`index check` refuses a stale one). A quest's page shows its entries with their last try and proof in play
([Proof levels](#proof-levels)), its outcome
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
tests (`ChartTests` in tests/test_quest_ladder_hortator.py) fail when a journal of the master is in no row or in two, an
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

## Proof levels

Every claim that something was seen in play carries a proof level. The level is computed from typed records and is
never typed into a page:

| Level | Name | The record it rests on |
| --- | --- | --- |
| 0 | not seen in play | none |
| 1 | seen in play by an automated run | a PASS try of the tries ledger: its entry, run, version, build and commit, and the stills and clips of the run |
| 2 | confirmed by a reviewer | a review of that try: the reviewer's role, when, what was seen in one plain line, and the stills, clips and log lines read |
| 3 | approved by the maintainer | an approval of that review: the date, the version and one plain line |

A pass only through a declared intervention (the quest ladder's `INTERVENED`) is not a played pass: it raises no
level and cannot be reviewed. An entry with no PASS try whose `last-pass` row was written before the ledger began
(15 December 2026) is at level 1 with that row; it has no try, so no review can rest on it until a try passes again.

The reviews and approvals are kept in [reviews.json](reviews.json), beside the ledger and in its form: its head, one
record a line in the order written, its end line, each record sealed with the SHA-256 of its fields (the schema:
[config/schemas/amiwind-proof-levels-1.json](../../config/schemas/amiwind-proof-levels-1.json)). The ledger keeps its
one writer, `try`, and the records have theirs:

```
python3 tools/macro_library.py review NAME RUN --by ROLE --saw "what was seen" --read FILE [FILE ...] [--try SEAL]
python3 tools/macro_library.py approve NAME RUN --date YYYY-MM-DD --version V --what "what was approved" [--try SEAL]
python3 tools/macro_library.py level NAME|claim:ID [--json]
```

`RUN` is the run folder's name as the try holds it; `--try` gives the start of the try's seal when that name is more
than one try. `review` writes the date and time itself and refuses a run that is not a recorded PASS try of `NAME`, a
role outside `worker`, `coordinator`, `developer` and `tester` (a role, never a name), an empty `--saw` or one of fewer
than three words or more than one line, and a `--read` that names a file that is not the run's (a still or clip by its
name in the run folder, `logs/console.log`, `logs/steps.log`, `script.txt` or `SESSION-REPORT.json`, a log with
`:LINE` or `:FIRST-LAST`) or none of its stills and clips when the run has any. `approve` refuses a try with no
review, a review approved already, a date before the review's, a date or version not of its form, and a `--what` that
is empty or holds a quote mark: it says what was approved in its own words. Both write only `reviews.json`, then
the index and the pages again.

The checker refuses a record whose seal does not match its fields, a record outside the schema, a review that names
no PASS try of the ledger (or names another entry's or run's), reads a file that is not the run's, an approval with no
review above it or dated before it, a second approval of one review, and a file not in the form the tools write. A
refused record raises no level. `level` prints an entry's or a claim's level with the try, review and approval it
rests on; with `--json`, the object the schema's `level` describes.

An entry's level is the highest its PASS tries reach, the newest of equals, shown with that try's version, date and
run, the reviewer's role and date or the maintainer's version and date, and a FAILED try after it when there is one.
A claim's level is the level of the entry that shows it; a claim with no entry is at level 0. The levels are on
[docs/MACROS.md](../../docs/MACROS.md) (each entry and the count of each level), each quest's page in
[docs/macros/](../../docs/macros/README.md), each row's checks on
[docs/macros/features.md](../../docs/macros/features.md) and every claim of the claims list on
[docs/macros/claims.md](../../docs/macros/claims.md), all generated by `tools/macro_library.py index write`.

## Adding one

1. Choose the folder and a name that says what it tests; read `python3 tools/macro_library.py list` first, so the same
test is never added under a second name. 2. Write the header and the steps. To make an existing session file runnable
by name, write a pointer to it. A strike is aimed first (the attack key pressed with the magic readied is a cast of
the selected spell or item, not a strike: a Self cast has no target and a Touch cast takes what the view faces), at
the target's centre of mass (a person at three quarters of its drawn height, so the head stays in view; a creature's
body middle, a small one below the view looked down at), turned and tilted: `dbg aim follow NAME` keeps the view on it
every frame, the automated fight (`dbg fight`, `dbg fightallhostiles`) and the stats gym's ring aim by themselves, and
the harness's `face X Y Z` turns to a fixed point. The check refuses the attack pressed with no aim before it. 3.
`python3 tools/macro_library.py check` and `python3 tools/macro_library.py index write`, then list the new file in
`tools/release-files.json`.

### From a recording

Play is recorded as a macro in the game ([docs/GAME_RECORDER.md](../../docs/GAME_RECORDER.md), "Macros: record,
save, repeat"): `dbg recorder macro [TYPE/]NAME [feature KEY] [what TEXT]`, F7 (the recorder's key,
`aw_recorder_key`), play (console commands typed during it become steps where they were typed), F7. The stop writes
`awdbg/TYPE/NAME.awdbg` and `awdbg/TYPE/NAME.awr` in the game folder. A long recording goes on by itself in parts
(`NAME-002`, `NAME-003`, ...; each part's script ends with `dbg recorder next NAME NEXT`, so a run of the first
replays them all in order; the page's "A long recording in parts"); each part is imported on its own. Then:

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

A noclip line says the state it wants: `noclip on` or `noclip off` (`cmd noclip on` in a session, `dbg noclip on`
too). The checker refuses a bare `noclip` or `dbg noclip`, and `tcl` or `togglecollision` with or without words, in an
entry and in the session file a pointer runs: each turns noclip the other way whatever it was, so what it does hangs
on every line before it. `dbg unstuck` leaves noclip only when it finds a standing spot, and `aw_view x y z yaw
pitch` places the player only in noclip, so after a failed unstuck a bare toggle turns noclip off and every placement
after it is refused (the end of the main quest's whole run, `quests/main/endgame_whole`, in the v0.0.75-dev11 run).
The journey check (`tools/journey_smoke.py check`) and the harness (`tools/engine_smoke.py --script` or `--macro`)
refuse the same lines, and `tests/test_noclip_use.py` holds every placement of the sessions to noclip on.
