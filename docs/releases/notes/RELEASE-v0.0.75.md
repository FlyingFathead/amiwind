# AmiWind v0.0.75: Waiting For The Nerevarine

_Last updated with AmiWind v0.0.75 (21 December 2026)._

Release, 21 December 2026. Running on CHIM Engine v0.2.2. Previous release: [v0.0.74: In Good Company](RELEASE-v0.0.74.md). Made from the thirteenth
snapshot of the version with the version, the documents and one change added: the floor in front of the Heart of Lorkhan
(see [Changed after the thirteenth snapshot](#changed-after-the-thirteenth-snapshot)). The thirteen snapshots are
[v0.0.75-dev1](RELEASE-v0.0.75-dev1.md), [dev2](RELEASE-v0.0.75-dev2.md), [dev3](RELEASE-v0.0.75-dev3.md),
[dev4](RELEASE-v0.0.75-dev4.md), [dev5](RELEASE-v0.0.75-dev5.md), [dev6](RELEASE-v0.0.75-dev6.md),
[dev7](RELEASE-v0.0.75-dev7.md), [dev8](RELEASE-v0.0.75-dev8.md), [dev9](RELEASE-v0.0.75-dev9.md),
[dev10](RELEASE-v0.0.75-dev10.md), [dev11](RELEASE-v0.0.75-dev11.md), [dev12](RELEASE-v0.0.75-dev12.md) and
[dev13](RELEASE-v0.0.75-dev13.md). The emulator presets are `AmiWind-v0.0.75-FS-UAE.fs-uae` and
`AmiWind-v0.0.75-WinUAE.uae`, both with 32 MB of Fast RAM.

The version is titled Waiting For The Nerevarine.

## What v0.0.75 is

The version is about trade and the main quest. Trading, silt strider fares and paid services follow the original's rules,
and the main quest's automated playthrough is written to rung 79. Written is not played: of the 28 rungs up to Caius
Cosades' recall, two have passed in play with no teleport and no debug step, and eighteen more passed only with a declared
intervention on earlier snapshots. The [roadmap](../../ROADMAP.md) follows it.

## Changed after the thirteenth snapshot

- In Akulakhan's Chamber the floor should no longer end where the rope bridge meets the platform in front of the Heart of
  Lorkhan, so the player walks on to the Heart instead of falling into the lava below. The room's collision box was cut to
  the size of its drawn model and left out the parts of the moving platform that reach past it; the box now takes in the
  platform's collision. Broken since v0.0.72-dev6. The change is in this release; its entry stays open until it is seen
  holding in play ([HEART-CHAMBER-FLOOR-FALL-THROUGH-75](../../bugs/HEART-CHAMBER-FLOOR-FALL-THROUGH-75.md)).

## New

### Trade, travel and services

- Trading has a window of its own, as in the original: the merchant's wares and the player's as item pictures, with tabs.
- A merchant buys only the kinds the original's rule lets him buy, and his owned containers and shelf items are for sale.
- Wares marked as restocking stay on sale after they are bought.
- Travel fares, prices and paid services follow disposition and Mercantile. Personality and Luck count at their modified
  values.
- The silt striders of Seyda Neen and Balmora offer their own destinations with the fare and the hours.
- Repair works out its amount as the original does.

### Books, the journal and the screen

- Books, scrolls, notes and the journal use a new reading font by default, on the original's paper with its margins.
- The journal draws day headings, topic names and quest names in the original's red.
- Pictures in books are shown again.
- The lockpick and the probe are drawn in the hand, and the action line says `E: Open` or `E: Unlock`.
- The loading bar is thinner, in shaded gold.

### Magic

- Up to 64 active effects on the player and 96 in all.
- Levitate's rings are drawn under the feet while it lasts.
- Water Walking holds every person and creature on the water.

### Playing by script

- The automated walk plans its own way round what stands in it.
- `dbg gold` prints the player's gold, and `dbg transactionlog on` prints a line for every change of it.
- The Toolkit has a Playtest page, which starts an automated playtest and follows it with its log, and its Live Feed shows
  a scripted session as video.

## Fixed

- A save is no longer refused for a value the game itself made.
- A load keeps the save's actor changes and gives back the creatures of the save's levelled points.
- Every activation ends the player's Invisibility, as in the original.
- A rest is refused while an aggressive actor is near.
- Azura's spirit is drawn only from her fade-in to her fade-out.
- Tel Aruhn's arch floor above its ramp is solid, and the passage through Ghostgate's gate building is open again.

## Seen in play, and not yet

On the v0.0.75-dev11 image, 18 of the 19 automated trade, travel and service checks passed in the game. The changes made
after it are tested outside the game, and the release image goes through the automatic start, map, journey and look book
checks. These have not been seen in play on this version yet:

- merchants restocking after a purchase;
- the repair amount, and training after the fix that followed the v0.0.75-dev11 checks;
- a saved game with many active effects;
- the main quest's later rungs, and the quest played from its first step to its last in one game.

## Changed

- The outdoor fog is drawn by rows by default, with the same picture and less work. The old way stays in Options > Video >
  Fog pass.
- The program is 246,760 bytes smaller than in v0.0.75-dev12 and reserves 312,516 bytes less while it runs.
- The model cache keeps the models on the screen before those nobody sees, and every area change frees the old area's models.

## Builder and tools

- The builder checks every dependency it knows first, and says which Python it runs on.
- The build checks every lock, key, trap and owner against the original game's masters.
- This release reuses the world of its last snapshot; it was not built again from nothing.

## Needs 32 MB Fast RAM

The game needs 32 MB of Fast RAM, and both emulator presets are set to it. With less memory parts of the game run, but
that is below the requirement.

## In-game checklist for this release

- Buy a restocking ware from a merchant, leave the Barter window, and open it again: the ware is still for sale.
- Ride a silt strider before and after raising the driver's disposition: the fare changes.
- Read a book, a scroll and the journal: the text stays inside the paper's margins.
- Open and close Options > Video > Fog pass outdoors: the picture stays the same.

## Known in this build

- While a container's window, the console or the question after the player's death stays open outdoors, the frames get longer
  and longer within about ten seconds, and some objects may not be drawn. Closing the window ends it. The cause is found
  and its fix is made for v0.0.76 ([VISEDICT-LIMIT-ULUMMUSA-DEATH-71](../../bugs/VISEDICT-LIMIT-ULUMMUSA-DEATH-71.md)).
- The character and creature models do not pass the model shape check yet and ship as an exception, as in v0.0.74.
- In Akulakhan's Chamber a blow from beside the Heart of Lorkhan does not reach it unless it is already in the fight, so the
  last step of the main quest may not be done in play yet; its fix is made for v0.0.76
  ([HEART-TAKES-NO-BLOW-75](../../bugs/HEART-TAKES-NO-BLOW-75.md)).
- In Akulakhan's Chamber Dagoth Ur may neither follow nor attack the player who stands still where he enters; he does once
  the player moves. Its fix is made for v0.0.76
  ([DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75](../../bugs/DAGOTH-UR-NO-ATTACK-NO-FOLLOW-75.md)).
- The frame rate drops on the opening ship and at the docks on the Raspberry Pi 4B
  ([PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73](../../bugs/PI4-OPENING-SHIP-DOCKS-FRAME-RATE-DROP-73.md)).
- The Known list of [v0.0.75-dev13](RELEASE-v0.0.75-dev13.md) stands, and so do those of the snapshots before it.
