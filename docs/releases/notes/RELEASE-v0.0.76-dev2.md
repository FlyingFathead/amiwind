# AmiWind v0.0.76-dev2 (in development)

_Last updated with AmiWind v0.0.76-dev2 (22 December 2026)._

Development snapshot, 22 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.75: Waiting For The Nerevarine](RELEASE-v0.0.75.md). Previous snapshot: [v0.0.76-dev1](RELEASE-v0.0.76-dev1.md).

The second development snapshot of v0.0.76. It is about the loot window, magic that changes attributes and skills,
creatures and people that keep their size and their orders, wild creatures that attack instead of running, the sprite
trees in the fog, and a builder that makes the same picture on every machine.

- **The loot window has Dispose of Corpse and a count box,** and its buttons sit in one row with each label inside its
  frame.
- **Raised and lowered attributes and skills count in play,** potions of one kind add up, a spell cast again renews,
  and a Fortify effect that ends leaves the stat as it was.
- **Creatures and people keep their size and their orders:** a record's scale reaches the drawn model and the collision
  box, and travel, follow, escort and activate orders are carried out.
- **Hostile creatures in the wild attack** when the ground between them and the player is open, instead of fleeing.
- **A sprite tree fades into the fog as one, down to the ground.**
- **A build makes the same scene palette on every machine,** whatever the image library's version, and a clean-room
  palette is a second choice.

Its emulator presets, `AmiWind-v0.0.76-dev2-FS-UAE.fs-uae` and `AmiWind-v0.0.76-dev2-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.76-dev1

Checked by the native and Python tests and not yet seen in play.

### In the game

- **Dispose of Corpse.** A dead body's loot window has the original's Dispose of Corpse button; a body that must stay
  (a persistent one) refuses it ([CORPSE-DISPOSE-MISSING-65](../../bugs/CORPSE-DISPOSE-MISSING-65.md)).
- **A count box for stacks.** Taking a stack of more than one opens a box that asks how many, as in the original,
  instead of taking them one at a time ([LOOT-STACK-TAKEN-ONE-BY-ONE-76](../../bugs/LOOT-STACK-TAKEN-ONE-BY-ONE-76.md)).
- **The loot window's buttons.** Close, Take All and Dispose of Corpse are laid out together in one row, each as tall as
  the original's buttons, with its label inside its frame; on a narrow screen the buttons get their own row
  ([LOOT-WINDOW-LAYOUT-60](../../bugs/LOOT-WINDOW-LAYOUT-60.md)).
- **Magic that changes attributes and skills counts in play.** Raised and lowered attributes and skills feed the rules
  that read them (training, fighting, the skill rules); a spell cast again renews its effect instead of adding to it,
  and potions of one kind add up. When a Fortify effect ends the stat goes back to where it was, and the character sheet
  no longer keeps it as a raised modifier with the drop counted as damage
  ([PLAYER-FORTIFY-END-AS-DAMAGE-61](../../bugs/PLAYER-FORTIFY-END-AS-DAMAGE-61.md)).
- **Creatures and people keep their size.** The scale of a creature's or person's record, and a race's height, reach the
  drawn model and the collision box ([CREATURE-SCALE-NOT-HELD-66](../../bugs/CREATURE-SCALE-NOT-HELD-66.md)).
- **Creatures and people follow their orders.** The AI package lists of their records are carried out as OpenMW runs
  them: travel, follow, escort and activate, with a wander's duration counted from when it starts
  ([ACTOR-PACKAGES-NOT-HELD-66](../../bugs/ACTOR-PACKAGES-NOT-HELD-66.md),
  [AIWANDER-DURATION-COUNTED-FROM-SLOT-76](../../bugs/AIWANDER-DURATION-COUNTED-FROM-SLOT-76.md)).
- **Hostile creatures in the wild attack.** A hostile walker that is out of reach of the collision but has open ground
  to the player chases and attacks, instead of running away
  ([CREATURE-HOSTILE-FLEES-67](../../bugs/CREATURE-HOSTILE-FLEES-67.md)).
- **Levelled lists give the people they name.** A levelled list that names people places them where the original does:
  the Dark Brotherhood in Old Mournhold, and the smugglers, reavers, berserkers and other people of Solstheim's lists
  ([LEVELLED-LISTS-NPC-ENTRIES-GIVE-NOTHING-76](../../bugs/LEVELLED-LISTS-NPC-ENTRIES-GIVE-NOTHING-76.md)).
- **Resting and waiting.** A rest or a wait is refused for an enemy within the range where actors are processed, as in
  the original, and no longer for one anywhere in the area
  ([REST-REFUSED-AT-ANY-DISTANCE-76](../../bugs/REST-REFUSED-AT-ANY-DISTANCE-76.md)).
- **A room's map is turned by its north marker,** with the picture, the fog, the arrow and the doors, and the room fog
  reaches as far as in OpenMW.
- **Sprite trees in the fog.** A sprite tree whose base is pushed so that a wall in front can hide its trunk now fades
  into the fog as one, down to the ground, where a straight cut crossed its trunk before
  ([TREE-VIEW-FLOAT-38](../../bugs/TREE-VIEW-FLOAT-38.md)).
- **Animation tables.** A freed animation table slot takes the next kind of creature or person met, with 64 slots, so a
  long game no longer runs out of them ([ANIM-TABLE-SLOTS-RUN-OUT-76](../../bugs/ANIM-TABLE-SLOTS-RUN-OUT-76.md)).

### The builder

- **The same scene palette on every machine.** The builder reads the game's compressed textures with its own decoder
  and picks the palette's colours with its own median cut, matched to the frozen palette byte for byte, so the result no
  longer depends on the version of the image library, and a palette without its ice and red ramps stops the build in
  its first minutes instead of hours later
  ([BUILD-PALETTE-RAMP-PILLOW-VERSION-75](../../bugs/BUILD-PALETTE-RAMP-PILLOW-VERSION-75.md)). The scenery
  thumbnails and ground copies are made by the builder's own resampling too.
- **A clean-room scene palette as a second choice.** `--scene-palette clean-room` makes the palette from a formula of
  the project, with no colour read from the game files; the default, `--scene-palette originals`, is unchanged
  ([the two choices](../../PALETTE_PER_AREA.md#two-choices-of-scene-palette)).
- **A fault in a build stage names itself.** Every stage has a fault handler, and the maths library is checked early,
  where a matrix product could crash a stage's worker on some processors.
- **The flora and fauna census is a build check.** Every plant, tree and creature the original places, region by
  region, is counted in the built world, and a build without its census stops
  ([FLORA-FAUNA-PARITY-SWEEP-76](../../bugs/FLORA-FAUNA-PARITY-SWEEP-76.md)).
- **The public tools bootstrap in about a minute again,** and a hang in that check fails in minutes, naming its step.

### The automated playthrough

- **The main quest's opening rungs** and new macro entries for the Dreamer talkers, the Sleepers' attack in Balmora and
  Gindrala's strange man, with their door legs ([the main quest's page](../../macros/quest-main.md)).
- **A rung that rests or reads may stand in for the player only within reach.** `dbg rest N bed REF` and
  `dbg levelup bed` or `read` act only within the use key's own reach, and the macro checker classes every debug line
  that stands in for the player, so a rung that sets state is never counted as played
  ([MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76](../../bugs/MACRO-SHORTCUT-RULE-MISSES-DBG-KILL-76.md)).

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklists of [v0.0.75](RELEASE-v0.0.75.md#in-game-checklist-for-this-release) and
[v0.0.76-dev1](RELEASE-v0.0.76-dev1.md#in-game-checklist-for-this-snapshot) stand. Also:

- **The loot window.** Kill Nels Llendo in Seyda Neen's surroundings (cell 0,-9) and search him: Close, Take All and
  Dispose of Corpse in one row, each label inside its frame; take a stack: the count box asks how many; Dispose of
  Corpse removes the body.
- **Wild creatures.** In Hirstaang Forest on Solstheim (cell -22,18), grey wolves on open ground attack instead of
  running off.
- **Sprite trees.** On the Bitter Coast near Seyda Neen, walk toward a tree in the fog: it fades as one, down to its
  roots.
- **Magic.** Drink two potions of the same Fortify kind: both count; cast a Fortify spell twice: it renews; when it
  ends, the character sheet shows the stat as it was.
- **Resting.** Rest with a hostile creature far off in the same area: the rest is allowed; with one close by: refused.

## Known in this build

The Known lists of [v0.0.75](RELEASE-v0.0.75.md#known-in-this-build) and
[v0.0.76-dev1](RELEASE-v0.0.76-dev1.md#known-in-this-build) stand. Also open:

- The changes of this snapshot are not seen in play yet.
- A dead body can still lie partly under the ground on a slope
  ([CORPSE-SINKS-INTO-GROUND-70](../../bugs/CORPSE-SINKS-INTO-GROUND-70.md)).
- On Red Mountain the sky can be clear before the main quest's end, where the original keeps it red and ashen
  ([SKY-REDMOUNTAIN-BLUE-44](../../bugs/SKY-REDMOUNTAIN-BLUE-44.md)).
- In a slow place the console prints two lines for every frame over half a second
  ([CONSOLE-LONG-FRAME-FLOOD-76](../../bugs/CONSOLE-LONG-FRAME-FLOOD-76.md)).
