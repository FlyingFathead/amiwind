# AmiWind v0.0.76-dev3 (in development)

_Last updated with AmiWind v0.0.76-dev3 (23 December 2026)._

Development snapshot, 23 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.75: Waiting For The Nerevarine](RELEASE-v0.0.75.md). Previous snapshot: [v0.0.76-dev2](RELEASE-v0.0.76-dev2.md).

The third development snapshot of v0.0.76. It is about fighting and magic that follow the original's rules, first-person
attack swings that follow the attack type, dead bodies that lie on a slope, Red Mountain's weather, followers that keep
up with the player, a larger set of debug tools and macros for the automated playthrough, and a Toolkit page for the
bug register.

- **First-person arms play the chosen chop, slash or thrust,** as the third-person body does.
- **Magic follows the original more closely:** Command Creature and Command Humanoid, Cure Corprus Disease, Reflect,
  Disintegrate Weapon and Armor, and the burst of an area effect around a hit.
- **Every fighter weighs its weapons, its flight and its load by its own stats.**
- **A follower walks the player's trail** and keeps the level; a blocked traveller side-steps as in the original.
- **A dead body lies along the ground on a slope,** and Red Mountain keeps its blight.
- **The automated play drops to a lower floor by the fall rule** and reaches the last road point through Ghostgate on
  the ground.
- **The debug tools record and play routes, the mouse and chains of macros,** and a script browser lists the macros by
  title.
- **The Toolkit has a Dev Tracker page:** the bug register as one table.

Its emulator presets, `AmiWind-v0.0.76-dev3-FS-UAE.fs-uae` and `AmiWind-v0.0.76-dev3-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.76-dev2

Checked by the native and Python tests and not yet seen in play.

### In the game

- **First-person attack swings by attack type.** The arms play the chop, slash or thrust the player's move chooses, for
  each class of weapon, where one swing was played for every attack before; a spear thrusts
  ([ATTACK-TYPE-ANIMS-62](../../bugs/ATTACK-TYPE-ANIMS-62.md)).
- **Combat by each fighter's own stats.** Every fighter weighs its weapons, its flight and its load by its own stats, as
  OpenMW does, and the Burden and Feather effects are read through the fighter's load sum.
- **Magic.**
  - Command Creature and Command Humanoid take their target as a follower.
  - An area effect of a strike, a round or a Touch spell bursts around the hit.
  - Cure Corprus Disease takes away what Corprus does and keeps the spell in the list.
  - Reflect sends a spell's effects back onto their caster.
  - Disintegrate Weapon and Disintegrate Armor wear the gear they land on.
  - A vampire is no crime's victim.
  - The player's starting spells are guarded
    ([PLAYER-START-SPELLS-NOT-KNOWN-61](../../bugs/PLAYER-START-SPELLS-NOT-KNOWN-61.md)).
- **Mark, Recall and both Interventions** are checked by seven played macros, judged by the game's own verdict line.
- **Followers.** A follower walks the player's trail, evades obstacles as OpenMW does and keeps to the player's level
  ([FOLLOWER-FALLS-BEHIND-ON-WALK-74](../../bugs/FOLLOWER-FALLS-BEHIND-ON-WALK-74.md)).
- **Travel orders.** A blocked AiTravel side-steps as OpenMW's does; how it ends is selectable. The walk's local route
  keeps to the land and goes round rocks that are off the path grid.
- **Dead bodies on a slope.** A body's lie is read from the ground under its root, so it lies along a slope and no
  longer sinks into it ([CORPSE-SINKS-INTO-GROUND-70](../../bugs/CORPSE-SINKS-INTO-GROUND-70.md)).
- **Red Mountain's weather.** Red Mountain keeps its blight: no queued weather is left behind and the weather does not
  switch hourly ([SKY-REDMOUNTAIN-BLUE-44](../../bugs/SKY-REDMOUNTAIN-BLUE-44.md)).
- **Trees with a rock or a plant at the foot.** A placed rock or plant at a marked tree card's foot is ground for the
  tree's base.
- **Ground that stood off the walkable land.** The terrain is laid on the original land where the coarse tiles stood off
  walkable ground, and a frame that still does so is refused in the build.
- **The ship's and the dock's people** show their name, greet and are checked like anyone, and an actor that a script
  places takes its record's package
  ([OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69](../../bugs/OPENING-SHIP-DOCK-ACTORS-ROLE-EXCLUDED-69.md)).
- **The opening's quest stages.** The ring, the papers and the dagger of the opening are judged by the game's own script
  lines after each use.
- **Steam and smoke puffs.** Their width is a saved setting, `aw_puff_width`: 1 as before (the default), 2 as the
  original draws a particle ([SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72](../../bugs/SMOKE-PUFFS-OPAQUE-ONE-COLOUR-72.md)).
- **The alchemy window** has a picture layout beside the text layout, chosen in the preferences.
- **Scrolls and books.** The scroll buttons are legible and no name is drawn above a book's or a scroll's text.
- **Animations.** The animation tables of the actors keep moving after the player, and every animation mode of the
  original is checked against the creatures' and characters' own files.

### The automated playthrough and the debug tools

- **Routes and recording.** `dbg route` records and plays a route; the recorder keeps the mouse in its order among the
  keys and records in segments; a save makes its character's folder when it is missing.
- **Teleport and spawn.** `dbg tp` knows every named place and region of the selected games, stands a door by the use
  key's own reach, measures a hinged door by its leaf, and goes to a far person or creature of the loaded exterior;
  `dbg spawn` says where the id table puts a refused record
  ([DBG-TP-DOOR-REACH-MISMATCH-74](../../bugs/DBG-TP-DOOR-REACH-MISMATCH-74.md),
  [DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74](../../bugs/DBG-INTERACT-HINGED-DOOR-HINGE-BOX-74.md),
  [DBG-TP-ID-NO-FLOOR-STAIRS-73](../../bugs/DBG-TP-ID-NO-FLOOR-STAIRS-73.md),
  [DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74](../../bugs/DBG-SPAWN-ROOM-RESIDENTS-NOT-FOUND-74.md)).
- **Scripts.** A debug script chains recorded macros and names each macro as it runs; the word `usable` ends a walk on
  the use key's focus; a debug kill reaches the actor record at once and is counted.
- **Readouts.** `dbg soundlog` prints one line for every sound the game starts; `dbg mwscript global` lists the
  compiled scripts' globals by name, value, type and start; `dbg mark spell` reports the last travel spell with a
  verdict on where the player stands; `dbg savecheck list` lists the game's state entry by entry; `dbg screenshot`
  writes the picture in the palette shown.
- **Long frames.** The console sums up a run of long frames instead of printing every one
  ([CONSOLE-LONG-FRAME-FLOOD-76](../../bugs/CONSOLE-LONG-FRAME-FLOOD-76.md)).
- **Save and load equivalence.** A comparison of the game's state before a save and after its load, with its allowances
  and a harness that plays it.
- **Script browser.** `dbg scriptmenu` lists the macros by title in a list box, with the whole main quest as one
  session; the image carries the browser's catalogue and its scripts.
- **Macros.** The macro library has a batch that tries every untried entry by its runner; weather macros (Red Mountain
  across the border, people in a blizzard); three Seyda Neen spot checks played from the census exit save; the first
  person attack macros over every melee weapon kind; and the checker classes `dbg route play` as a scripted walk.
- **Walks.** A path run's local route to a measured box ends within the use reach, which opens the Lower Waistworks
  door again; a world test stands at the main quest's leg 6 road point, and every macro road point is checked against
  the ground.
- **The last road point through Ghostgate** is walked on the ground.
- **The walk drops to a lower floor by the fall rule,** with keys only, and the floor probe reads under low ceilings.

### The builder and the Toolkit

- **Dev Tracker.** The Toolkit's Dev Tracker page shows the bug register as one table: last updated, type, persisting
  marks, status chips and a copy line; an entry panel with a read-only mode and the fixes on the way; comments,
  flags and reactions; a view of the entries with comments; filing a new issue with attachments; proposing a priority,
  marking a duplicate and accepting or rejecting a closing; the work done so far, the gallery's stills and clips, and
  earlier notes.
- **Build monitor.** A steps view of the step-time ledger, one strip for each measure, stage reads and writes, and rates
  for each job; the build profile reads and writes at every sample.
- **Build estimate.** The estimate follows what the plan rebuilds, a running stage's speed comes from at most its newest
  half hour, and the estimate is checked against the real time.
- **Fewer rebuilds.** Unit keys follow the engine files their readers read, each area's source catalogue is keyed on the
  code that collects it, and the actor models are units on the stage pool, kept by their input bytes.
- **The bug register is faster:** a write renders and checks only what it changed.
- **The surface route is experimental and off by default:** big or much repeated faces are kept whole for the listed
  models only, with `--surface-route own`.
- **A findings page for the actor polygon reduction,** with every number and its source, linked from the model reduction
  page.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75](RELEASE-v0.0.75.md#in-game-checklist-for-this-release),
[v0.0.76-dev1](RELEASE-v0.0.76-dev1.md#in-game-checklist-for-this-snapshot) and
[v0.0.76-dev2](RELEASE-v0.0.76-dev2.md#in-game-checklist-for-this-snapshot) stand. Also:

- **First-person swings.** Hold a spear, then a long blade, and attack standing, forward and sideways: the arms play a
  chop, a thrust and a slash, as the third-person body does.
- **Dead bodies.** Kill a creature on a hillside: its body lies along the slope and not partly under the ground.
- **Red Mountain.** Walk across the Red Mountain border before the main quest's end: the sky stays red and ashen, with
  no change at the top of the hour.
- **Followers.** Hire a follower and walk a long way, up a hill and through a door: it keeps up and stays on the
  player's floor.
- **Magic.** Cast Reflect on yourself and be hit by a spell; cast Command Creature on a wild creature: it follows;
  cast a spell with an area effect at a wall: it bursts around the hit.
- **Alchemy.** Open the alchemy window with the picture layout chosen in the preferences.
- **Smoke and steam.** Set `aw_puff_width` to 2 and look at a chimney's smoke.
- **The automated walk.** Play the macro of the main quest's leg through Ghostgate and the macro that drops to a lower
  floor: neither uses a teleport or a debug step.

## Known in this build

The Known lists of [v0.0.75](RELEASE-v0.0.75.md#known-in-this-build),
[v0.0.76-dev1](RELEASE-v0.0.76-dev1.md#known-in-this-build) and
[v0.0.76-dev2](RELEASE-v0.0.76-dev2.md#known-in-this-build) stand, except that the body that lay partly under the
ground and the sky on Red Mountain are changes of this snapshot to test. Also open:

- The creature and character models are not repaired yet: they still ship as an exception to the model shape check, as
  in v0.0.75
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The changes of this snapshot are not seen in play yet.
