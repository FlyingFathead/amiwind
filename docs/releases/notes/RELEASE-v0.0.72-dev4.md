# AmiWind v0.0.72-dev4 (in development)

_Last updated with AmiWind v0.0.72-dev4 (4 December 2026)._

Development snapshot, 4 December 2026, in development. Running on CHIM Engine v0.2.2. Previous release:
[v0.0.71: The Wolf Is Loose](RELEASE-v0.0.71.md); previous snapshot: [v0.0.72-dev3](RELEASE-v0.0.72-dev3.md).

The fourth snapshot of v0.0.72 (title to come). The game and the builder are the same as in the third snapshot: no game
code changed, and the changes of [v0.0.72-dev3](RELEASE-v0.0.72-dev3.md) (the first-person arms through map changes, the
dock guard and the speakers of the opening, the hot oil pools, the prison ship's hold and the seam method gallery) are
this snapshot's game as well. What this snapshot adds is documentation that the third snapshot's hand-over lacked, and
the image is rebuilt only because it shows the version. Its emulator presets,
`AmiWind-v0.0.72-dev4-FS-UAE.fs-uae` and `AmiWind-v0.0.72-dev4-WinUAE.uae`, both start with 32 MB of Fast RAM, which
the game needs. None of it has been seen in a played game on this snapshot's image yet, and the checklist lists what to
look at.

## New since v0.0.72-dev3

### Documentation

- **The bug register is brought up to date.** The third snapshot's source hand-over was built with an older copy of the
  register and without a finished docs page
  ([DEV-KIT-REGISTER-DOCS-STALE-72](../../bugs/DEV-KIT-REGISTER-DOCS-STALE-72.md)). The register now carries the entries
  and sightings since that copy: the findings of the end of the main quest in v0.0.72-dev1, and the findings of the
  v0.0.72-dev3 build. The main new entries:
  - Dagoth Ur moves past the player and disappears from the Facility Cavern after his greeting
    ([DAGOTH-UR-CAVERN-VANISHES-72](../../bugs/DAGOTH-UR-CAVERN-VANISHES-72.md)), and the game stops with "no edges in
    bmodel" when he is struck down there
    ([CRASH-BMODEL-NO-EDGES-CAVERN-72](../../bugs/CRASH-BMODEL-NO-EDGES-CAVERN-72.md)).
  - The Heart of Lorkhan hears a weapon swing and pushes the player aside after Dagoth Ur is killed
    ([HEART-SWINGS-AFTER-DAGOTH-DEAD-72](../../bugs/HEART-SWINGS-AFTER-DAGOTH-DEAD-72.md)), shrinks and vanishes without
    its light burst ([HEART-DEATH-LIGHT-BURST-MISSING-72](../../bugs/HEART-DEATH-LIGHT-BURST-MISSING-72.md)), and
    Akulakhan's Chamber turns brown-grey instead of red during the end fight
    ([HEART-CHAMBER-COLOURS-TURN-BROWN-72](../../bugs/HEART-CHAMBER-COLOURS-TURN-BROWN-72.md)).
  - With god mode on, the player's carry capacity keeps falling near Dagoth Ur
    ([CARRY-CAPACITY-DROPS-GODMODE-72](../../bugs/CARRY-CAPACITY-DROPS-GODMODE-72.md)); the carried load rises while
    items are dropped ([INVENTORY-LOAD-RISES-ON-DROP-72](../../bugs/INVENTORY-LOAD-RISES-ON-DROP-72.md)); the item
    "FOR SPELL CASTING" cannot be dropped
    ([ITEM-SPELL-CASTING-NO-DROP-72](../../bugs/ITEM-SPELL-CASTING-NO-DROP-72.md)).
  - A sharp ring shows around the right hand where a common robe's sleeve ends
    ([ROBE-RING-RIGHT-HAND-72](../../bugs/ROBE-RING-RIGHT-HAND-72.md)), and a put-out light stays in the hand until the
    inventory puts it away ([LIGHT-NOT-PUT-AWAY-BY-KEY-72](../../bugs/LIGHT-NOT-PUT-AWAY-BY-KEY-72.md)).
  - The Vivec room batch runs on one core for about five minutes
    ([ROOM-BATCH-VIVEC-ONE-CORE-72](../../bugs/ROOM-BATCH-VIVEC-ONE-CORE-72.md)).
- **The scripted actors page describes the end of the main quest as the game data has it:** Dagoth Ur's two forms, the
  Heart of Lorkhan, the collapse and Azura ([the scripted actors](../../SCRIPTED_ACTORS.md)).

### Builder changes

- The actor reduction methods count in the unit key of a person's appearance, a creature model or a room resident only
  when that model uses a method other than method 1, the default; this is the change of v0.0.72-dev3's notes, listed
  there (BUILD-UNIT-KEYS-REACH-64, BUILD-ROOM-ACTOR-REKEY-67; docs/BUILD_CACHE.md).
- This version's emulator presets and the Toolkit's own version line follow the version.
- No stage key changes: the files changed in this snapshot are documentation only.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM. At 16 MB parts run and over-limit interiors show the warning box.

## In-game checklist for this snapshot

The [checklist of v0.0.72-dev3](RELEASE-v0.0.72-dev3.md#in-game-checklist-for-this-snapshot) stands in full, with the
[checklist of v0.0.72-dev2](RELEASE-v0.0.72-dev2.md#in-game-checklist-for-this-snapshot),
the [checklist of v0.0.72-dev1](RELEASE-v0.0.72-dev1.md#in-game-checklist-for-this-snapshot) and those of earlier
snapshots. Switch on the developer commands first (`developer 1`). Nothing in this list has been seen in play on this
snapshot's image:

- **The register and the scripted actors page.** Read the entries named above against what you see at the end of the main
  quest, and the [scripted actors page](../../SCRIPTED_ACTORS.md) against Dagoth Ur's two forms, the Heart of Lorkhan,
  the collapse and Azura; report a place where the page and the game differ.
- **Report.** For each part: what happened, in which place, and the build's name.

## Known in this build

The [Known list of v0.0.72-dev3](RELEASE-v0.0.72-dev3.md#known-in-this-build) and the lists it names stand. Still open
from them, among others:

- **Mournhold's districts give no light from their lamps, lanterns and light sources**
  ([DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72](../../bugs/DISTRICT-LIGHTS-NOT-IN-LIGHT-TABLE-72.md)).
- **A waterfall, mist, bubble, particle or lava vent effect that no table of the build carries is not drawn**
  ([EFFECT-ACTIVATORS-NOT-DRAWN-72](../../bugs/EFFECT-ACTIVATORS-NOT-DRAWN-72.md)).
- Every other open entry is in the [bug tracker](../../BUGS.md).
