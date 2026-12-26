# AmiWind v0.0.77-dev2 (in development)

_Last updated with AmiWind v0.0.77-dev2 (26 December 2026)._

Development snapshot, 26 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.76: Groove Is In The Heart Chamber](RELEASE-v0.0.76.md); previous snapshot:
[v0.0.77-dev1](RELEASE-v0.0.77-dev1.md).

The second development snapshot of v0.0.77. It adds a map in the Toolkit that is drawn from the player's own game files,
with routes drawn on it and saved as waypoint files that the game walks; console commands that print the character and
the inventory so that a save and its load can be compared line by line; an entity table that turns an actor away
instead of ending the session, and a build that checks each map's room in it; creatures that are made, summoned or
placed each on a spot of their own; a title menu with three styles and a choice of credits; and unit caches keyed by
the code their units run.

- **The Toolkit's Map page** shows Vvardenfell and Solstheim made at build time from the player's own game files, from
  the whole island down to a single texture square, and draws paths on it that the game walks.
- **Waypoint paths:** `dbg goto waypoint` walks a saved route with the player's own movement, `dbg writemap` records
  where a run went, and the routes drawn on the map ship in the game image.
- **`dbg printstats` and `dbg printinventory`** print the whole character and the whole inventory, and mark and compare
  them across a save and its load.
- **The entity table:** an actor's spawn that would leave too few free entity slots is turned away, and the build checks
  each map's room for play and refuses a map that would run out.
- **Spawned, summoned and placed creatures** each get a free spot of their own.
- **The title menu** has a saved style setting (three styles, the centred scrolling box by default), a greyed Extras
  row, and a Credits row that opens a choice between the Morrowind credits video and AmiWind's own credits pages.
- **A failed automated run** keeps short videos of its first stall and of its final failure.
- **Unit caches** are keyed by the code their units run, so the first build after this snapshot makes the CHIM and
  expansion stages again once.

Its emulator presets, `AmiWind-v0.0.77-dev2-FS-UAE.fs-uae` and `AmiWind-v0.0.77-dev2-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.77-dev1

Checked by the native and Python tests and not yet seen in play.

### In the game

- **The title menu's style.** A saved setting picks how the title menu is laid out: every row in a list at the left, the
  scrolling box of four rows at the left, or the scrolling box centred with the version line smaller in the lower right
  corner, which is the default. It is a row of Options > Prefs, or `dbg ui titlemenu 1`, `2` or `3`; each part of the
  layout is a flag of its own that a style sets, and every part stays on the screen and clear of the others
  ([the title menu's style](../../KEYMAPS.md#the-title-menus-style)).
- **The Extras row and the Credits choice.** The title menu has a greyed Extras row below the others. Credits opens a
  choice, View credits for Morrowind or AmiWind: Morrowind plays the original game's credits video, and AmiWind shows
  two pages of its own credits that scroll, with the project, its home page, its licence and notices, and its thanks
  ([the title menu's Credits](../../INTRO_VIDEO.md#the-title-menus-credits-and-the-script-videos-v0076),
  [the credits' text](../../ABOUT.md#credits-in-the-game)).
- **A spot of their own.** A person or creature made in front of the player with `dbg spawn`, a creature summoned by a
  spell or a scroll, a creature that interrupts a rest and an actor a script places each get a free spot: a spot where
  someone already stands counts as taken, and with the four directions taken the next free spot of a ring around the
  caster or the reference is used, on walkable ground and reached without a wall in the way. Actors placed inside one
  another are pushed apart ([MWScript bytecode](../../MWSCRIPT_BYTECODE.md), [Magic effects](../../MAGIC_EFFECTS.md),
  [Resting](../../RESTING.md), [the stats gym](../../STATS_GYM.md#spawning)).
- **A full entity table.** Every map holds a fixed number of entities, and a creature spawned into a table with too few
  free slots ended the session. The engine now turns the spawn away when it would leave fewer free slots than the
  reserve play needs, naming the spawn and the map on the console, and `dbg edicts` reads the table (the map's high-water mark, the live entities, the slots to
  spare, the session's peak).

### The automated playthrough and the debug tools

- **Printing the character and the inventory.** `dbg printstats` prints the character in sections (attributes, skills,
  health, magicka and fatigue, stance, active effects, spells with the selected one marked, powers, factions, crime, the
  Mark, the werewolf and vampire forms), and `dbg printinventory` prints what is worn, in hand and carried, each copy
  with its own condition and charge, the gold and the totals. Beside the readable lines every fact goes into the debug
  log as one key line. `mark` keeps the lines and `compare` says what differs after a save and its load, leaving out
  what a load changes by itself; a macro marks both prints, quick saves, loads and compares them. The prints cost
  nothing while they are not typed ([printing the character and the inventory](../../FS-UAE-DEVELOPMENT.md#printing-the-character-and-the-inventory),
  [the save plan](../../SAVEGAME_PLAN.md)).
- **Waypoint paths.** `dbg goto waypoint ROUTE` checks a waypoint file and walks its points with the player's own
  movement, following the ground (a point under water is a swim point), then finds the person or door the file
  names; it takes `from`, `to`, `reverse` and `resume`, `dbg goto waypoint list` lists the routes, and `dbg goto status`
  and `dbg goto stop` read and end a walk. `dbg writemap on` keeps a run's trail with its stops and failures, so a
  test walk's way can be drawn on the Toolkit's map ([waypoint paths](../../WAYPOINT_PATHS.md)).
- **The menus by script.** `dbg menurows` lists the open menu's rows, `dbg menu pick LABEL` picks one with the menu's own
  keys, and `dbg exitmenu` closes the open menu; `dbg newgame` starts a new game from the very beginning and `dbg
  backtomainmenu` returns to the main menu, so that a run can start from the title menu.
- **The console command list** has room for new commands again, with a check that warns before it fills up, and `dbg
  spawn` has a row and a help text of its own beside `dbg creatures`.
- **Failure clips.** A failed automated run keeps two short videos, one from its first stall and one from its final
  failure, a notice that says what failed and where, and a map of the intended and the walked route, and the Playtest
  page offers a retry from each saved part ([failure clips](../../FAILURE_CLIPS.md)).
- **The Playtest page** has a Type row: all runs, those played only as a player can, or those with debug help, with
  whole-story runs in both kinds ([the Playtest page](../../PLAYTEST_PAGE.md)).
- **Macros.** One plays the entity table through a long fight in Vivec, one prints and compares the character around a
  save, and one takes stills of the title menu's styles and the credits; the finished runs are recorded in the tries
  ledger and the macro pages are drawn again from it.

### The builder and the Toolkit

- **The Map page** is made at build time by a stage of its own, `game-map`, from the game files the builder is given; no
  tile, height or name of the game is in the repository, and a build without the game files goes on without a map. The
  page has layers for the land's textures and heights, the water, roads, trees, every placed building, the place names,
  doors, the cell grid, recorded runs, the bug register's entries and the waypoint library, and a path editor: Draw and
  a freehand pen, follow ground that takes a bridge's deck and puts a point under water on the surface, notes and
  comments on points, a crossing check that flags a leg that runs into a building or enters steps from the side, Drawn,
  Planned and Walked as layers apart, and New path, which asks first when the path you are on is not saved. A path is
  saved as a waypoint file, committed with a note, or saved as an example; each folder keeps its index and a list that
  says which route a walk in the game verified ([the Toolkit's Map](../../TOOLKIT_MAP.md)).
- **The waypoint library** is in the repository, with five routes drawn on the map page among them, and ships in the
  game image under `awdbg/waypoints/` with its index: the image step reads each file as the game reads it and stops the
  build on a file that does not read.
- **The entity headroom check.** The image step measures each map's room in the entity table, counting a room's levelled
  creatures, the creatures the window of an outdoor map spawns and the play reserve (summons, scripted placements,
  followers, a rest's creature), and refuses a map that would run out, with its numbers.
- **Unit caches keyed by their code.** Five caches are keyed by the code their units run and no longer by their module
  paths, and the room keys carry the roof table rows their rooms place, not the whole table. The keys changed, so the
  first build after this snapshot makes the CHIM and expansion stages again once.
- **The Toolkit's Machine panel** says what each job does, with its tickets as links and who started it, and marks a job
  that has been idle in red.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.76](RELEASE-v0.0.76.md#in-game-checklist-for-this-release) and the
[checklist of v0.0.77-dev1](RELEASE-v0.0.77-dev1.md#in-game-checklist-for-this-snapshot) stand. Also:

- **The title menu.** In Options > Prefs, step the Title menu row through its three styles: the list, the box at the
  left, the box centred with the version line in the corner. Each shows the whole menu on the screen. A greyed Extras
  row sits below Exit game. Choose Credits: a choice appears; Morrowind plays the credits video and Esc returns to the
  choice, AmiWind shows two pages that scroll, and Esc on the choice returns to the menu with Credits still selected.
- **Spots.** Type `dbg spawn` and spawn the same creature four times in a row, then cast a summon twice: each one stands
  apart from the others, none inside another, and none behind a wall or off a ledge.
- **The entity table.** Type `dbg edicts` and read the table. In a crowded fight, spawn creatures until the map has no
  room: a spawn that has none is turned away with a line on the console and the game goes on.
- **The prints.** Type `dbg printstats mark` and `dbg printinventory mark`, quick save, load, then `dbg printstats compare`
  and `dbg printinventory compare`: each says equal, or lists the lines that differ.
- **A waypoint walk.** Type `dbg goto waypoint list`, then walk one route in Seyda Neen or on the road to Balmora: the
  player walks it with the usual movement and the console names the point reached; `dbg goto stop` ends it.
- **The Toolkit.** With a build that made the game map, open the Map tab: the map shows, a path can be drawn and saved,
  and the library's routes show green, blue or red.

## Known in this build

The Known list of [v0.0.76](RELEASE-v0.0.76.md#known-in-this-build) stands, except for the changes of this snapshot to
test. Also open:

- The creature and character models are not repaired yet: they still ship as an exception to the model shape check, and
  their shape checks still only warn, as since v0.0.72
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The Map page needs a build that made the game map, and its crossing check does not read the walking surface of a roof
  or a canton's top yet.
- The save comparison with the original's is not finished: the rest of the fields not kept yet are the next work
  ([the save plan](../../SAVEGAME_PLAN.md)).
- The main quest is not yet played to its end in the honest automated run.
- The changes of this snapshot are not seen in play yet.
