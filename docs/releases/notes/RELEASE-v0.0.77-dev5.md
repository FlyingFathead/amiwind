# AmiWind v0.0.77-dev5 (in development)

_Last updated with AmiWind v0.0.77-dev5 (27 December 2026)._

Development snapshot, 27 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.76: Groove Is In The Heart Chamber](RELEASE-v0.0.76.md); previous snapshot:
[v0.0.77-dev4](RELEASE-v0.0.77-dev4.md).

The fifth development snapshot of v0.0.77. The Save game and Load game lists show each slot's title, the character and
level, the place and the game time, and a save to a manual slot asks for its title. The gameplay recorder no longer stops
when a recording grows past one file: it goes on in numbered parts that replay in order, and its keys are F7 and F3, with
no Ctrl combination. The automated runs can rest until healed after each fight and walk a route that fights back when
attacked, and the melee hit rule has an optional larger area for very small creatures.

- **The save and load lists:** each slot's title (or Empty), the character and level, the place and the game time; a
  manual save asks for its title; the save format is not changed.
- **The gameplay recorder:** long recordings go on in numbered parts that replay in order; F7 starts and stops and F3
  marks a place, so the recorder no longer uses a Ctrl combination.
- **Rest after a fight (debug automation):** a switch that rests until healed after each fight, a rest-until-healed
  command, and a route walk that fights back when attacked, rests and goes on. These are debug commands: a run that
  uses them is a path check, not a played run.
- **A larger melee hit area:** an option for very small creatures, off by default.
- **The register:** the pages of the findings filed during v0.0.77-dev4 are drawn again.

Its emulator presets, `AmiWind-v0.0.77-dev5-FS-UAE.fs-uae` and `AmiWind-v0.0.77-dev5-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.77-dev4

Checked by the native and Python tests and not yet seen in play. Nothing in this snapshot is called fixed or working
until it has been seen in play.

### The save and load lists

- **The rows.** Before this snapshot a row of the lists named only its slot, such as Quicksave or Manual 1, and the
  selected row's character name, map and level stood under the list. Now each row shows the slot with the save's title,
  or Empty, and under it the character and level, the place (the cell or the region outdoors, otherwise the map's
  title) and the game time. The selected save's health and day are on the line below the list. A save without a title of
  its own is shown by its character, place and time.
- **A manual save asks for a title.** Choosing a manual slot opens a title field in its row, offered as the slot's own
  title or the default one. The first key typed replaces the offer, Enter saves and Escape goes back to the list; a slot
  that holds a save is asked about first, with the new title shown. The list is read again after the save and shows the
  title. A save queued inside a script step keeps its title. The console lines keep naming the slot.
- **The save format is not changed.** The title is kept in the save's existing 32-byte label, at most 29 characters: no
  new field, section or feature bit, so saves made before load in this build and saves made now load in earlier builds,
  and a save is no larger for it.
- **Cost.** The rows are read when the list opens, from the first 2,936 bytes of each file, never the whole save; a
  2,936-byte buffer is used while the list opens where a 262,144-byte one was taken for every file read whole. The
  change adds 6,676 bytes of code and 1,608 bytes of static data (measured on the build of the c variant at -O1)
  ([the key reference](../../KEYMAPS.md), [the save plan](../../SAVEGAME_PLAN.md)).

### The gameplay recorder

- **Long recordings go on in parts.** A macro recording used to stop when a part was full. Now, at the next frame in play,
  the part is saved and the recording goes on in the next numbered part from a save of the game as it is, with one
  console line a part. A part is full at 150 console commands, at 40 minutes of game time, when its script nears the 64
  KiB a script file holds, or when the recording's text nears the 1 MB the macro library takes. Each part's script ends
  with a line that goes on to the next part, so one run replays the parts in order as one script, and a repeat runs a
  part alone. Each command's share of the script is counted as it is kept, so a part of long commands can no longer
  pass the script file's limit and fail to save. A stop during the next part's load makes the part before it the last
  again. The macro library checks a part's next step and renames it on import.
- **A command is no longer cut from its wait.** The step executor's 64-step part used to end between a console command
  and the wait right after it, and the wait, which read only its own batch's lines, timed out. A part now ends after
  the wait.
- **The keys are settings, with no Ctrl.** `aw_recorder_key` (F7 by default) starts and stops a recording, a playback or
  a macro's run, and `aw_recorder_mark_key` (F3 by default) marks a benchmark segment while recording. The earlier keys
  were Ctrl+R and Ctrl+B, and the Ctrl of them reached the game as the sneak key, so starting or stopping a recording
  toggled sneak; with no modifier it no longer does, and a plain Ctrl still sneaks. Every recorder text names the key
  from its setting.
- **Cost.** The five changed units, compiled for the 68040 at -O1 with the gate's own commands against the base, are
  7,104 bytes more code and 188 bytes more static state; the cost rows are in the
  [debug cost](../../performance/DEBUG_COST.md) page ([the recorder](../../GAME_RECORDER.md),
  [the macro library](../../MACROS.md)).

### Rest after a fight (debug automation)

An automated playthrough used to walk on hurt after its fights, and a route walk that a creature attacked went on
without fighting back. These are debug commands for the automated runs; a run that uses them is a path check and never a
played run.

- **`dbg autorest on / off / status`.** After each fight of the player's, the rest window's own Until Healed is opened
  from code, with its refusals and lines (the water or the air, enemies near, rest not unlocked yet), its hours begun as
  the window's own key begins them, the wilderness roll and the level-up kept, reported the frame after it ends. Nothing
  is restored by the command itself. Where the window offers only Wait, no wait is made in its place; with enemies near
  it asks again once none is near (300 seconds at most); a short rest is asked again, three times a fight at most. One
  console line a step. It is off by default and after New Game; off, it costs one more flag test in the fights' frame
  hook; on, one pass over the 16 fight slots a frame.
- **`dbg rest healed [bed REF]`.** The same Until Healed by hand. With health and magicka full, nothing passes.
- **A walk that fights back.** A `dbg goto` or `dbg interact` walk attacked by an actor within the actors' processing
  range holds, starts the player's own fight (`dbg fightallhostiles`, once, with the player's own keys, view and swings),
  holds for the rest when autorest is on, then goes on from where the player stands with its clocks and the step
  executor's moved on by the time held. A fighter left fighting after the fight back is not fought again on that walk.
  `dbg stucktest`'s automatic watch leaves the fight's frames alone. Each step is one line, and the done line counts the
  fights and the rests.
- **Documents.** The catalogue rows, the [console command list](../../AMIWIND_CONSOLE_COMMANDS.md),
  [resting](../../RESTING.md), [combat](../../COMBAT.md), [waypoint paths](../../WAYPOINT_PATHS.md) and the
  [debug cost](../../performance/DEBUG_COST.md) page say so. The route walk's own help row is unchanged; the autorest row
  says that a walk attacked fights back, then holds for the rest.

### Melee hits

- **Larger hitboxes.** The Melee hits setting (Options, Controls) has a third choice besides Exact and Morrowind cone,
  `dbg combat melee large` in the console. Exact stays the default and the larger area is off by default. With it set,
  a blow uses Exact first; if that finds nobody, the blow gets up to 3 units of aim tolerance on either side, and 10
  above a creature with a box of its own up to 22 units tall below eye level. A dagger reaches 32 units, and the real
  body must still be in sight and in reach. Hit chance, damage, walking collision and ranged attacks are unchanged
  ([combat](../../COMBAT.md), [the key reference](../../KEYMAPS.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.76](RELEASE-v0.0.76.md#in-game-checklist-for-this-release) and the checklists of
[v0.0.77-dev1](RELEASE-v0.0.77-dev1.md#in-game-checklist-for-this-snapshot),
[v0.0.77-dev2](RELEASE-v0.0.77-dev2.md#in-game-checklist-for-this-snapshot),
[v0.0.77-dev3](RELEASE-v0.0.77-dev3.md#in-game-checklist-for-this-snapshot) and
[v0.0.77-dev4](RELEASE-v0.0.77-dev4.md#in-game-checklist-for-this-snapshot) stand. Also:

- **The save list.** Open Save game, then Load game. Each row shows its slot, the title or Empty, the character and
  level, the place and the game time. Choose a manual slot, type a title, press Enter, open Load game and read the
  title in the row. Press Escape in the field and watch that nothing is saved. Load the save and watch that it loads.
- **A save from an earlier build.** Open the lists with a save made by an earlier snapshot: its row reads and it loads
  as before.
- **The recorder's keys.** Press F7 to start a recording and F7 again to stop it; press F3 while recording to mark a
  place. Watch that sneak is not toggled by either, and that a plain Ctrl still sneaks.
- **A long recording.** Record a macro past 150 console commands and watch the console name the next part; play the
  macro and watch that the parts run in order as one.
- **Rest after a fight.** Type `dbg autorest on`, win a fight and watch the console name the rest and the health restored
  by the rest window; `dbg rest healed` rests by hand.
- **A walk that fights back.** Start a `dbg goto` walk where a creature attacks and watch that the walk holds, the player
  fights, and the walk goes on from where the player stands.
- **Melee hits.** Set Melee hits to Larger hitboxes and strike a very small creature, such as a rat or a mudcrab, from a
  little to the side of the crosshair; set it back to Exact and watch that the default is as before.

## Known in this build

The Known list of [v0.0.76](RELEASE-v0.0.76.md#known-in-this-build),
[v0.0.77-dev2](RELEASE-v0.0.77-dev2.md#known-in-this-build),
[v0.0.77-dev3](RELEASE-v0.0.77-dev3.md#known-in-this-build) and
[v0.0.77-dev4](RELEASE-v0.0.77-dev4.md#known-in-this-build) stands, except for the changes of this snapshot to test.
Also open:

- The creature and character models are not repaired yet: they still ship as an exception to the model shape check, and
  their shape checks still only warn, as since v0.0.72
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The local route search can still stop at its probe limit in places; its widest lattice is searched to its end
  ([GOTO-LOCAL-SEARCH-PROBE-CAP-77](../../bugs/GOTO-LOCAL-SEARCH-PROBE-CAP-77.md)).
- A walked route whose saved point lies under a deck is walked on the deck only through the walked copy that carries the
  measured deck heights ([ROUTE-WALK-START-UNDER-DECK-77](../../bugs/ROUTE-WALK-START-UNDER-DECK-77.md)).
- A main quest step walked with the waypoint segment can start an automatic debug fight when a walk fails with an
  attacker near, and the step does not declare it; a walk that fights back and rests is a debug walk too. Such a step
  is not a played step yet.
- Debug help that is on when a New Game starts is not yet carried into the new game's debug-use mark.
- Some windows on Seyda Neen's houses are not drawn from mid distance while the house is
  ([SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76](../../bugs/SEYDA-HOUSE-WINDOWS-LOST-IN-REDUCTION-76.md)).
- The in-game script editor's new key bindings and the script drive transfer are not in this snapshot.
- The main quest is not yet played to its end in the honest automated run.
- The changes of this snapshot are not seen in play yet.
