# AmiWind v0.0.76-dev1 (in development)

_Last updated with AmiWind v0.0.76-dev1 (22 December 2026)._

Development snapshot, 22 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.75: Waiting For The Nerevarine](RELEASE-v0.0.75.md).

The first development snapshot of v0.0.76, made after the v0.0.75 release. It is about the end of the main quest in
Akulakhan's Chamber, scripts that watch for a change of place, the map of a room, the battle music, and memory over a
long game.

- **The blow finds the Heart of Lorkhan,** and Dagoth Ur's fight in the Heart chamber goes on when the player drops below
  his balcony.
- **Scripts see a change of place** on every step from one outdoor cell to the next, and a loaded save no longer counts as
  one.
- **The map of a room is a picture of the room from above,** textured, with a soft edge to the unexplored part, in
  place of a grid of lines.
- **The battle music ends when the fight is over:** a fighter far away no longer counts, and one that fled holds it
  for 10 seconds at most.
- **Animation tables no model uses are given back at every map change,** so the free Fast RAM no longer falls with every
  new kind of creature or person met.

Its emulator presets, `AmiWind-v0.0.76-dev1-FS-UAE.fs-uae` and `AmiWind-v0.0.76-dev1-WinUAE.uae`, both start with 32 MB
of Fast RAM, which the game needs.

## New since v0.0.75

Checked by the native and Python tests and not yet seen in play.

- **The Heart of Lorkhan takes the player's blow.** A strike at the Heart from the bridge before it reaches the Heart
  ([HEART-TAKES-NO-BLOW-75](../../bugs/HEART-TAKES-NO-BLOW-75.md)).
- **Dagoth Ur keeps fighting from his balcony.** A fighter's harmful spell that lands on the player now counts as its
  attempt to hit, as in the original, so Dagoth Ur's fight no longer ends when the player stands on the bridge straight
  below him ([DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75](../../bugs/DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75.md)).
- **A large room's fog and draw distance can be chosen in play.** `dbg fog room density` (off by default) fogs a large
  room by its own fog density as the original does, so Akulakhan's Chamber fades into its own red; `dbg fog room floor`
  sets the chamber's draw distance without a new image. At their defaults the game draws as before
  ([HEART-CHAMBER-FPS-NO-FOG-75](../../bugs/HEART-CHAMBER-FPS-NO-FOG-75.md)).
- **CellChanged on an outdoor step and after a load.** A script that asks whether the player changed place sees it on
  every step from one outdoor cell to the next, with the original's margin at the edge
  ([MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68](../../bugs/MWSCRIPT-CELLCHANGED-OUTDOOR-STEP-68.md)), and a loaded save no longer
  counts as a change of place, so a script that runs once on arrival does not run again on a reload
  ([MWSCRIPT-CELLCHANGED-ON-LOAD-75](../../bugs/MWSCRIPT-CELLCHANGED-ON-LOAD-75.md)).
- **The map of a room is a picture from above.** The local map inside a room drew every cut of the room's floor and
  models as a line, which split the room into squares. It is now a picture of the room from above, made when the map
  opens: every surface that faces up is drawn with its own texture under a fixed light, the highest one on top, water
  is seen through, and the explored part fades into the fog in steps. The parts placed in a room are on it too, where
  most rooms showed none before. It takes about 88 KB while the map is open and nothing in play; `dbg map picture 0`
  brings back the outline plan ([INTERIOR-MAP-SPLIT-INTO-GRID-75](../../bugs/INTERIOR-MAP-SPLIT-INTO-GRID-75.md)).
- **The battle music ends when the fight is over.** A fighter counts for the battle music, and for the other things
  that wait for the end of a fight (reading, soul gems, the autosave, the wait key), only within 7,168 units of the
  player, as in OpenMW. A fighter that fled because it cannot reach the player stops holding the battle music 10
  seconds after its flight, until it attacks, is hit or comes nearer again. `dbg combat music` shows each fighter, and
  `dbg combat music hold 0` keeps the music for every fighter in range
  ([COMBAT-MUSIC-NEVER-ENDS-65](../../bugs/COMBAT-MUSIC-NEVER-ENDS-65.md)).
- **A room's floor holds under its rocks and boulders.** The box a room keeps for each placed model now holds the
  model's whole collision, so the ground under a rock that reaches past its drawn shape is found, mostly in the ice
  caves of Solstheim.
- **Memory over a long game.** The animation table of every kind of creature or person met was kept to the end of the
  game, each with its own file buffer. The tables no model uses are now given back at every map change, so the free Fast
  RAM no longer falls with every new kind met ([FAST-RAM-FALLS-ON-REPEATED-VISITS-75](../../bugs/FAST-RAM-FALLS-ON-REPEATED-VISITS-75.md)).
  The renderer's row and column tables are sized for the game's 320 x 256 screen (51,200 bytes less), and the start reads
  its settings without an 8 KiB buffer (8,192 bytes less).
- **Each view keeps its own list of still objects.** While a window held the world still, every picture added the same
  still objects to the list of things to draw again, up to its limit, where others were left out and the game slowed down
  ([VISEDICT-LIMIT-ULUMMUSA-DEATH-71](../../bugs/VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md)).
- **Less work a frame.** A model's face wholly off one side of the view is left out before its edges are clipped; the
  renderer's edge search and span tests skip work that cannot change the picture; the passes over every actor and over
  the active magic effects stop at the last one in use; the opening's three officials are looked up once a query. Each
  is a saved setting, on by default, and draws the same picture. `dbg flame pixels` sets the largest side of a placed
  flame's particles (64 by default, as before).
- **The automated main quest reaches the end.** Rungs 80 to 83 take the player on foot from Ghostgate into Dagoth Ur's
  citadel, down through the Facility, to the Heart, and out of Akulakhan's Chamber to Azura
  ([the main quest's page](../../macros/quest-main.md)). They are written and tested, not yet run on an image.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The checklist of [v0.0.75](RELEASE-v0.0.75.md#in-game-checklist-for-this-release) stands. Also:

- **The Heart chamber.** Cross the bridge to the Heart of Lorkhan, stand still below Dagoth Ur's balcony: his spells keep
  coming. Strike the Heart with Keening and Sunder: each blow lands.
- **A room's map.** Open the local map in the Census and Excise Office in Seyda Neen and in the prison ship's hold: a
  picture of the room from above, textured, with no grid lines; the console line `Local map: ...` gives its time.
- **The battle music.** In Solstheim's forest, near grey wolves that cannot reach the player and run: the battle music
  ends 10 seconds after they flee, and comes back when one attacks.
- **A long walk.** Visit several places with different creatures, then type `dbg memcensus`: the free Fast RAM stays near
  where it was after the first visits.

## Known in this build

The Known list of [v0.0.75](RELEASE-v0.0.75.md#known-in-this-build) stands. Also open:

- The character and creature models still ship as an exception to the model shape check, as in v0.0.75
  ([ACTOR-BAKE-GATE-WARN-ONLY-72](../../bugs/ACTOR-BAKE-GATE-WARN-ONLY-72.md)).
- The changes of this snapshot are not seen in play yet.
- A room's map is drawn with north up; the original turns some rooms' maps by the room's north marker
  ([INTERIOR-MAP-SPLIT-INTO-GRID-75](../../bugs/INTERIOR-MAP-SPLIT-INTO-GRID-75.md)).
